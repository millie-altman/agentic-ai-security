
"""Security regression and integration tests for CI evidence validation."""

import json
import runpy
from pathlib import Path

import pytest

from scripts import validate_ci_evidence as evidence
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


# ============================================================
# Test helpers
# ============================================================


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


def build_pytest_report(application_count, ci_count=0):
    """Generate deterministic synthetic JUnit evidence."""
    application_cases = "".join(
        f'<testcase classname="tests.functional.test_example" '
        f'name="test_application_{index}"/>'
        for index in range(application_count)
    )

    ci_cases = "".join(
        f'<testcase classname="tests.security.test_ci_evidence" '
        f'name="test_ci_{index}"/>'
        for index in range(ci_count)
    )

    total = application_count + ci_count

    return (
        "<testsuites>"
        f'<testsuite tests="{total}" failures="0" '
        'errors="0" skipped="0">'
        f"{application_cases}{ci_cases}"
        "</testsuite>"
        "</testsuites>"
    )


# ============================================================
# Dependency inventory validation
# ============================================================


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


# ============================================================
# Dependency extras validation
# ============================================================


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


# ============================================================
# JSON evidence validation
# ============================================================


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


# ============================================================
# Software composition analysis validation
# ============================================================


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


# ============================================================
# Static security analysis validation
# ============================================================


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


# ============================================================
# Hardened XML validation
# ============================================================


@pytest.mark.parametrize(
    "content",
    [
        "",
        "<invalid",
        '<!DOCTYPE test><test/>',
        '<!DOCTYPE test [<!ENTITY x "test">]><test/>',
        '<!DOCTYPE test ['
        '<!ENTITY external SYSTEM "file:///nonexistent">'
        ']><test>&external;</test>',
    ],
)
def test_reject_invalid_xml(tmp_path, content):
    with pytest.raises(EvidenceValidationError):
        load_xml(write_xml(tmp_path, content))


# ============================================================
# Pytest evidence validation
# ============================================================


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


# ============================================================
# Coverage evidence validation
# ============================================================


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


# ============================================================
# Complete synthetic CI evidence fixture
# ============================================================


@pytest.fixture
def complete_ci_evidence(tmp_path):
    """Create an isolated, valid synthetic CI evidence bundle."""
    project = tmp_path / "project"
    artifacts = project / "ci-artifacts"

    artifacts.mkdir(parents=True)

    bootstrap = {"pip": "26.3"}
    runtime = {"httpx": "0.28.1"}

    development = {
        "httpx": "0.28.1",
        "pytest": "9.2.0",
        "pip": "26.3",
    }

    locks = {
        "requirements-bootstrap-lock.txt": bootstrap,
        "requirements-lock.txt": runtime,
        "requirements-dev-lock.txt": development,
    }

    (project / "docs").mkdir()
    for filename, inventory in locks.items():
        content = "\n".join(
            f"{name}=={version}"
            for name, version in inventory.items()
        )

        (project / "docs" / filename).write_text(
            content,
            encoding="utf-8",
        )

    audits = {
        "bootstrap-audit.json": bootstrap,
        "runtime-lock-audit.json": runtime,
        "development-lock-audit.json": development,
        "runtime-environment-audit.json": {
            **bootstrap,
            **runtime,
        },
        "development-environment-audit.json": {
            **bootstrap,
            **development,
        },
    }

    for filename, inventory in audits.items():
        report = {
            "dependencies": [
                dependency(name, version)
                for name, version in inventory.items()
            ],
            "fixes": [],
        }

        (artifacts / filename).write_text(
            json.dumps(report),
            encoding="utf-8",
        )

    (artifacts / "bandit-report.json").write_text(
        json.dumps(bandit_report()),
        encoding="utf-8",
    )

    (artifacts / "pytest-results.xml").write_text(
        build_pytest_report(application_count=231),
        encoding="utf-8",
    )

    coverage_report = (
        '<coverage lines-valid="100" '
        'lines-covered="100" branches-valid="20" '
        'branches-covered="20"/>'
    )

    for filename in (
        "coverage.xml",
        "ci-module-coverage.xml",
    ):
        (artifacts / filename).write_text(
            coverage_report,
            encoding="utf-8",
        )

    return project, artifacts


# ============================================================
# End-to-end evidence acceptance
# ============================================================


def test_accept_complete_ci_evidence(
    complete_ci_evidence,
    capsys,
):
    project, artifacts = complete_ci_evidence

    evidence.validate_all_evidence(
        project_root=project,
        artifact_directory=artifacts,
    )

    output = capsys.readouterr().out

    assert "PASS: bootstrap-audit.json" in output
    assert "PASS: runtime-lock-audit.json" in output
    assert "PASS: development-lock-audit.json" in output
    assert "PASS: runtime-environment-audit.json" in output
    assert "PASS: development-environment-audit.json" in output
    assert "PASS: Bandit" in output
    assert "PASS: Pytest" in output
    assert "PASS: Application regression baseline" in output
    assert "PASS: Application coverage" in output
    assert "PASS: CI module coverage" in output
    assert "All required CI security evidence verified." in output


# ============================================================
# Missing and incomplete evidence rejection
# ============================================================


@pytest.mark.parametrize(
    "filename",
    [
        "bootstrap-audit.json",
        "runtime-lock-audit.json",
        "development-lock-audit.json",
        "runtime-environment-audit.json",
        "development-environment-audit.json",
        "bandit-report.json",
        "pytest-results.xml",
        "coverage.xml",
        "ci-module-coverage.xml",
    ],
)
def test_reject_missing_ci_evidence(
    complete_ci_evidence,
    filename,
):
    project, artifacts = complete_ci_evidence

    (artifacts / filename).unlink()

    with pytest.raises(EvidenceValidationError):
        evidence.validate_all_evidence(
            project_root=project,
            artifact_directory=artifacts,
        )


@pytest.mark.parametrize(
    "filename",
    [
        "requirements-bootstrap-lock.txt",
        "requirements-lock.txt",
        "requirements-dev-lock.txt",
    ],
)
def test_reject_missing_dependency_lock(
    complete_ci_evidence,
    filename,
):
    project, artifacts = complete_ci_evidence

    (project / "docs" / filename).unlink()

    with pytest.raises(
        (EvidenceValidationError, OSError)
    ):
        evidence.validate_all_evidence(
            project_root=project,
            artifact_directory=artifacts,
        )


def test_reject_unexpected_bootstrap_inventory(
    complete_ci_evidence,
):
    project, artifacts = complete_ci_evidence

    (project / "docs" / "requirements-bootstrap-lock.txt").write_text(
        "pip==26.3\nunexpected-package==1.0.0",
        encoding="utf-8",
    )

    with pytest.raises(
        EvidenceValidationError,
        match="Unexpected bootstrap dependency inventory",
    ):
        evidence.validate_all_evidence(
            project_root=project,
            artifact_directory=artifacts,
        )


def test_reject_empty_bootstrap_assessment(
    complete_ci_evidence,
):
    project, artifacts = complete_ci_evidence

    (artifacts / "bootstrap-audit.json").write_text(
        json.dumps({"dependencies": [], "fixes": []}),
        encoding="utf-8",
    )

    with pytest.raises(EvidenceValidationError):
        evidence.validate_all_evidence(
            project_root=project,
            artifact_directory=artifacts,
        )


def test_reject_conflicting_bootstrap_version(
    complete_ci_evidence,
):
    project, artifacts = complete_ci_evidence

    (project / "docs" / "requirements-dev-lock.txt").write_text(
        "httpx==0.28.1\npytest==9.2.0\npip==25.0.1",
        encoding="utf-8",
    )

    with pytest.raises(EvidenceValidationError):
        evidence.validate_all_evidence(
            project_root=project,
            artifact_directory=artifacts,
        )


# ============================================================
# End-to-end security assessment rejection
# ============================================================


def test_reject_vulnerable_dependency_bundle(
    complete_ci_evidence,
):
    project, artifacts = complete_ci_evidence

    report = {
        "dependencies": [
            {
                **dependency(),
                "vulns": [
                    {"id": "TEST-VULNERABILITY"}
                ],
            }
        ],
        "fixes": [],
    }

    (artifacts / "bootstrap-audit.json").write_text(
        json.dumps(report),
        encoding="utf-8",
    )

    with pytest.raises(EvidenceValidationError):
        evidence.validate_all_evidence(
            project_root=project,
            artifact_directory=artifacts,
        )


def test_reject_bandit_failure_in_bundle(
    complete_ci_evidence,
):
    project, artifacts = complete_ci_evidence

    report = bandit_report()
    report["results"] = [{"message": "Synthetic finding"}]
    report["metrics"]["_totals"]["SEVERITY.HIGH"] = 1

    (artifacts / "bandit-report.json").write_text(
        json.dumps(report),
        encoding="utf-8",
    )

    with pytest.raises(EvidenceValidationError):
        evidence.validate_all_evidence(
            project_root=project,
            artifact_directory=artifacts,
        )


def test_reject_pytest_failure_in_bundle(
    complete_ci_evidence,
):
    project, artifacts = complete_ci_evidence

    report = build_pytest_report(application_count=231)
    report = report.replace('failures="0"', 'failures="1"')

    (artifacts / "pytest-results.xml").write_text(
        report,
        encoding="utf-8",
    )

    with pytest.raises(EvidenceValidationError):
        evidence.validate_all_evidence(
            project_root=project,
            artifact_directory=artifacts,
        )


# ============================================================
# Independent application regression baseline
# ============================================================


def test_application_baseline_accepts_required_count(
    complete_ci_evidence,
):
    _, artifacts = complete_ci_evidence

    assert evidence.validate_application_test_count(
        artifacts / "pytest-results.xml"
    ) == 231


def test_application_baseline_excludes_ci_module_tests(
    complete_ci_evidence,
):
    _, artifacts = complete_ci_evidence

    report = artifacts / "pytest-results.xml"

    report.write_text(
        build_pytest_report(
            application_count=230,
            ci_count=100,
        ),
        encoding="utf-8",
    )

    assert evidence.validate_pytest(report) == 330

    with pytest.raises(
        EvidenceValidationError,
        match="Application regression test count below",
    ):
        evidence.validate_application_test_count(report)


def test_application_baseline_accepts_additional_ci_tests(
    complete_ci_evidence,
):
    _, artifacts = complete_ci_evidence

    report = artifacts / "pytest-results.xml"

    report.write_text(
        build_pytest_report(
            application_count=231,
            ci_count=100,
        ),
        encoding="utf-8",
    )

    assert evidence.validate_pytest(report) == 331

    assert evidence.validate_application_test_count(
        report
    ) == 231


def test_reject_application_baseline_in_complete_bundle(
    complete_ci_evidence,
):
    project, artifacts = complete_ci_evidence

    (artifacts / "pytest-results.xml").write_text(
        build_pytest_report(
            application_count=230,
            ci_count=100,
        ),
        encoding="utf-8",
    )

    with pytest.raises(
        EvidenceValidationError,
        match="Application regression test count below",
    ):
        evidence.validate_all_evidence(
            project_root=project,
            artifact_directory=artifacts,
        )


# ============================================================
# Independent coverage threshold enforcement
# ============================================================


@pytest.mark.parametrize(
    "filename",
    [
        "coverage.xml",
        "ci-module-coverage.xml",
    ],
)
def test_reject_insufficient_combined_coverage(
    complete_ci_evidence,
    filename,
):
    project, artifacts = complete_ci_evidence

    (artifacts / filename).write_text(
        '<coverage lines-valid="100" '
        'lines-covered="80" branches-valid="20" '
        'branches-covered="15"/>',
        encoding="utf-8",
    )

    with pytest.raises(
        EvidenceValidationError,
        match="Combined coverage below required threshold",
    ):
        evidence.validate_all_evidence(
            project_root=project,
            artifact_directory=artifacts,
        )


def test_accept_exact_coverage_threshold(tmp_path):
    path = write_xml(
        tmp_path,
        '<coverage lines-valid="80" lines-covered="79" '
        'branches-valid="20" branches-covered="19"/>',
    )

    assert validate_coverage(
        path,
        minimum=98.0,
    ) == pytest.approx(98.0)


def test_reject_below_exact_coverage_threshold(tmp_path):
    path = write_xml(
        tmp_path,
        '<coverage lines-valid="80" lines-covered="78" '
        'branches-valid="20" branches-covered="19"/>',
    )

    with pytest.raises(EvidenceValidationError):
        validate_coverage(
            path,
            minimum=98.0,
        )


# ============================================================
# CLI success and failure handling
# ============================================================


def test_main_returns_success(
    complete_ci_evidence,
    monkeypatch,
    capsys,
):
    project, artifacts = complete_ci_evidence

    original_validator = evidence.validate_all_evidence

    monkeypatch.setattr(
        evidence,
        "validate_all_evidence",
        lambda: original_validator(
            project_root=project,
            artifact_directory=artifacts,
        ),
    )

    assert evidence.main() == 0

    output = capsys.readouterr()

    assert (
        "All required CI security evidence verified."
        in output.out
    )
    assert output.err == ""


@pytest.mark.parametrize(
    "exception",
    [
        EvidenceValidationError("Invalid evidence"),
        OSError("Unable to read evidence"),
        UnicodeError("Invalid evidence encoding"),
    ],
)
def test_main_returns_failure(
    monkeypatch,
    capsys,
    exception,
):
    def fail():
        raise exception

    monkeypatch.setattr(
        evidence,
        "validate_all_evidence",
        fail,
    )

    assert evidence.main() == 1

    output = capsys.readouterr()

    assert "CI evidence validation failed:" in output.err
    assert str(exception) in output.err


def test_main_rejects_incomplete_evidence(
    complete_ci_evidence,
    monkeypatch,
    capsys,
):
    project, artifacts = complete_ci_evidence

    (artifacts / "bootstrap-audit.json").unlink()

    original_validator = evidence.validate_all_evidence

    monkeypatch.setattr(
        evidence,
        "validate_all_evidence",
        lambda: original_validator(
            project_root=project,
            artifact_directory=artifacts,
        ),
    )

    assert evidence.main() == 1

    output = capsys.readouterr()

    assert "CI evidence validation failed:" in output.err


# ============================================================
# Module entry-point verification
# ============================================================


def test_module_entrypoint_returns_failure(
    tmp_path,
    monkeypatch,
    capsys,
):
    """Execute the real module entry point with isolated paths."""
    source = Path(evidence.__file__).resolve()

    original_resolve = Path.resolve

    isolated_source = (
        tmp_path
        / "project"
        / "scripts"
        / "validate_ci_evidence.py"
    )

    isolated_source.parent.mkdir(parents=True)

    def isolated_resolve(self, *args, **kwargs):
        resolved = original_resolve(
            self, *args, **kwargs
        )

        if resolved == source:
            return isolated_source

        return resolved

    monkeypatch.setattr(
        Path,
        "resolve",
        isolated_resolve,
    )

    with pytest.raises(SystemExit) as exc:
        runpy.run_path(
            str(source),
            run_name="__main__",
        )

    assert exc.value.code == 1

    output = capsys.readouterr()

    assert "CI evidence validation failed:" in output.err
