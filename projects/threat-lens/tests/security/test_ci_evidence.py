
"""Security regression tests for CI evidence validation."""

import json

import pytest

from scripts.validate_ci_evidence import (
    EvidenceValidationError,
    canonical_name,
    load_json,
    load_xml,
    merge_inventories,
    read_lock_inventory,
    validate_bandit,
    validate_coverage,
    validate_dependency_audit,
    validate_pytest,
)


def write_json(tmp_path, data):
    path = tmp_path / "report.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def write_xml(tmp_path, content):
    path = tmp_path / "report.xml"
    path.write_text(content, encoding="utf-8")
    return path


def dependency(name="pip", version="26.3"):
    return {
        "name": name,
        "version": version,
        "vulns": [],
    }


def bandit_report():
    return {
        "results": [],
        "errors": [],
        "metrics": {
            "_totals": {
                "loc": 1260,
                "SEVERITY.HIGH": 0,
                "SEVERITY.MEDIUM": 0,
                "SEVERITY.LOW": 0,
                "SEVERITY.UNDEFINED": 0,
                "nosec": 0,
                "skipped_tests": 0,
            }
        },
    }


def test_package_name_normalization():
    assert canonical_name("Pip_Audit") == "pip-audit"


def test_valid_lock_inventory(tmp_path):
    path = tmp_path / "requirements-lock.txt"

    path.write_text(
        "# Example lock\n"
        "pip==26.3 \\\n"
        "    --hash=sha256:example\n",
        encoding="utf-8",
    )

    assert read_lock_inventory(path) == {"pip": "26.3"}


@pytest.mark.parametrize(
    "content",
    [
        "",
        "# Empty lock",
        "pip>=26.3",
        "pip==26.3\npip==26.3",
        "pip==26.3\nPIP==26.3",
        "-r another-file.txt",
        "pip==26.3; python_version >= '3.12'",
    ],
)
def test_invalid_lock_inventory(tmp_path, content):
    path = tmp_path / "requirements-lock.txt"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(EvidenceValidationError):
        read_lock_inventory(path)


def test_merge_compatible_inventories():
    assert merge_inventories(
        {"pip": "26.3"},
        {"pip": "26.3", "httpx": "0.28.1"},
    ) == {
        "pip": "26.3",
        "httpx": "0.28.1",
    }


def test_merge_conflicting_inventories():
    with pytest.raises(EvidenceValidationError):
        merge_inventories(
            {"pip": "26.3"},
            {"pip": "25.0.1"},
        )


def test_missing_report(tmp_path):
    with pytest.raises(EvidenceValidationError):
        load_json(tmp_path / "missing.json")


@pytest.mark.parametrize(
    "content",
    [
        "",
        "{invalid",
        "[]",
        '{"dependencies": [], "dependencies": []}',
        '{"value": NaN}',
        '{"value": Infinity}',
    ],
)
def test_invalid_json(tmp_path, content):
    path = tmp_path / "report.json"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(EvidenceValidationError):
        load_json(path)


def test_valid_dependency_audit(tmp_path):
    path = write_json(
        tmp_path,
        {"dependencies": [dependency()]},
    )

    assert validate_dependency_audit(
        path, {"pip": "26.3"}
    ) == 1


@pytest.mark.parametrize(
    "dependencies",
    [
        [],
        None,
        {},
        [None],
        [dependency("httpx", "0.28.1")],
        [dependency("pip", "25.0.1")],
        [dependency(), dependency()],
        [dependency(), dependency("PIP")],
        [dependency(), dependency("httpx", "0.28.1")],
        [{"name": "pip", "version": "26.3"}],
        [{"name": "pip", "vulns": []}],
        [{"name": "", "version": "26.3", "vulns": []}],
        [
            {
                **dependency(),
                "skip_reason": "Package not assessed",
            }
        ],
        [
            {
                **dependency(),
                "vulns": [{"id": "TEST-VULNERABILITY"}],
            }
        ],
    ],
)
def test_reject_incomplete_or_unsafe_audit(
    tmp_path, dependencies
):
    path = write_json(
        tmp_path,
        {"dependencies": dependencies},
    )

    with pytest.raises(EvidenceValidationError):
        validate_dependency_audit(
            path, {"pip": "26.3"}
        )


def test_valid_bandit_report(tmp_path):
    path = write_json(tmp_path, bandit_report())

    assert validate_bandit(path) == 1260


@pytest.mark.parametrize(
    "field,value",
    [
        ("loc", 0),
        ("loc", -1),
        ("SEVERITY.HIGH", 1),
        ("SEVERITY.MEDIUM", 1),
        ("SEVERITY.LOW", 1),
        ("SEVERITY.UNDEFINED", 1),
        ("nosec", 1),
        ("skipped_tests", 1),
    ],
)
def test_reject_bandit_metrics(tmp_path, field, value):
    report = bandit_report()
    report["metrics"]["_totals"][field] = value

    with pytest.raises(EvidenceValidationError):
        validate_bandit(write_json(tmp_path, report))


@pytest.mark.parametrize("field", ["results", "errors"])
def test_reject_bandit_findings_or_errors(tmp_path, field):
    report = bandit_report()
    report[field] = [{"message": "Test finding"}]

    with pytest.raises(EvidenceValidationError):
        validate_bandit(write_json(tmp_path, report))


@pytest.mark.parametrize(
    "content",
    [
        "",
        "<invalid",
        '<!DOCTYPE test><test/>',
        '<!DOCTYPE test [<!ENTITY x "test">]><test/>',
    ],
)
def test_reject_invalid_xml(tmp_path, content):
    with pytest.raises(EvidenceValidationError):
        load_xml(write_xml(tmp_path, content))


def test_valid_pytest_report(tmp_path):
    path = write_xml(
        tmp_path,
        '<testsuites>'
        '<testsuite tests="1" failures="0" '
        'errors="0" skipped="0">'
        '<testcase name="test_example"/>'
        '</testsuite>'
        '</testsuites>',
    )

    assert validate_pytest(path, minimum_tests=1) == 1


@pytest.mark.parametrize(
    "content",
    [
        "<testsuites/>",
        "<invalid/>",
        '<testsuite tests="0" failures="0" '
        'errors="0" skipped="0"/>',
        '<testsuite tests="2" failures="0" '
        'errors="0" skipped="0"><testcase/></testsuite>',
        '<testsuite tests="1" failures="1" '
        'errors="0" skipped="0"><testcase/></testsuite>',
        '<testsuite tests="1" failures="0" '
        'errors="1" skipped="0"><testcase/></testsuite>',
        '<testsuite tests="1" failures="0" '
        'errors="0" skipped="1"><testcase/></testsuite>',
        '<testsuite tests="1" failures="0" '
        'errors="0" skipped="0">'
        '<testcase><failure/></testcase></testsuite>',
        '<testsuite tests="1"><testcase/></testsuite>',
    ],
)
def test_reject_unsuccessful_pytest_report(
    tmp_path, content
):
    with pytest.raises(EvidenceValidationError):
        validate_pytest(
            write_xml(tmp_path, content),
            minimum_tests=1,
        )


def test_valid_combined_coverage(tmp_path):
    path = write_xml(
        tmp_path,
        '<coverage lines-valid="574" lines-covered="570" '
        'branches-valid="136" branches-covered="135"/>',
    )

    assert validate_coverage(path) == pytest.approx(
        99.29577464788733
    )


@pytest.mark.parametrize(
    "content",
    [
        "<invalid/>",
        "<coverage/>",
        '<coverage lines-valid="0" lines-covered="0" '
        'branches-valid="0" branches-covered="0"/>',
        '<coverage lines-valid="100" lines-covered="101" '
        'branches-valid="10" branches-covered="10"/>',
        '<coverage lines-valid="100" lines-covered="100" '
        'branches-valid="10" branches-covered="11"/>',
        '<coverage lines-valid="100" lines-covered="90" '
        'branches-valid="10" branches-covered="8"/>',
        '<coverage lines-valid="100" lines-covered="-1" '
        'branches-valid="10" branches-covered="10"/>',
    ],
)
def test_reject_invalid_or_insufficient_coverage(
    tmp_path, content
):
    with pytest.raises(EvidenceValidationError):
        validate_coverage(write_xml(tmp_path, content))


@pytest.mark.parametrize(
    "requirement,expected",
    [
        (
            "cachecontrol[filecache]==0.15.0",
            {"cachecontrol": "0.15.0"},
        ),
        (
            "coverage[toml]==7.17.5",
            {"coverage": "7.17.5"},
        ),
        (
            "package[extra1,extra2]==1.0.0",
            {"package": "1.0.0"},
        ),
        (
            "package[extra1, extra2]==1.0.0",
            {"package": "1.0.0"},
        ),
        (
            "Example_Package[extra-name]==1.0.0",
            {"example-package": "1.0.0"},
        ),
        (
            "coverage[toml]==7.17.5 \\\n"
            "    --hash=sha256:example\n",
            {"coverage": "7.17.5"},
        ),
    ],
)
def test_lock_inventory_with_extras(
    tmp_path, requirement, expected
):
    path = tmp_path / "requirements-lock.txt"
    path.write_text(requirement, encoding="utf-8")

    assert read_lock_inventory(path) == expected


@pytest.mark.parametrize(
    "requirement",
    [
        "package[]==1.0.0",
        "package[extra,]==1.0.0",
        "package[,extra]==1.0.0",
        "package[extra,,other]==1.0.0",
        "package[extra==1.0.0",
        "packageextra]==1.0.0",
        "package[extra]>=1.0.0",
        "package[extra]",
        "package[extra] @ https://example.com/package",
        "package[extra]==1.0.0; python_version >= '3.12'",
    ],
)
def test_reject_invalid_dependency_extras(
    tmp_path, requirement
):
    path = tmp_path / "requirements-lock.txt"
    path.write_text(requirement, encoding="utf-8")

    with pytest.raises(EvidenceValidationError):
        read_lock_inventory(path)


@pytest.mark.parametrize(
    "content",
    [
        "coverage==7.17.5\ncoverage[toml]==7.17.5",
        "coverage[toml]==7.17.5\ncoverage[other]==7.17.5",
        "coverage[toml]==7.17.5\nCoverage==7.17.5",
        "coverage[toml]==7.17.5\ncoverage==7.0.0",
    ],
)
def test_reject_duplicate_distributions_with_extras(
    tmp_path, content
):
    path = tmp_path / "requirements-lock.txt"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(EvidenceValidationError):
        read_lock_inventory(path)
