MINIMUM_CI_MODULE_COVERAGE = 98.0
"""Validate ThreatLens CI security evidence before accepting a run."""

import json
import re
import sys
from defusedxml import ElementTree as ET
from defusedxml.common import DefusedXmlException
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
ARTIFACT_DIRECTORY = PROJECT_ROOT / "ci-artifacts"

MINIMUM_COVERAGE = 98.0
MINIMUM_APPLICATION_TESTS = 231
MAX_REPORT_SIZE = 20 * 1024 * 1024


class EvidenceValidationError(Exception):
    """Raised when CI security evidence fails validation."""


def require(condition, message):
    """Reject evidence that does not meet an acceptance criterion."""
    if not condition:
        raise EvidenceValidationError(message)


def canonical_name(name):
    """Normalize Python distribution names."""
    require(
        isinstance(name, str) and bool(name.strip()),
        "Invalid dependency name.",
    )
    return re.sub(r"[-_.]+", "-", name).lower()


def reject_duplicate_keys(pairs):
    """Reject ambiguous JSON objects containing duplicate keys."""
    result = {}

    for key, value in pairs:
        require(
            key not in result,
            "Duplicate JSON key detected.",
        )
        result[key] = value

    return result


def reject_json_constant(value):
    """Reject nonstandard JSON constants."""
    raise EvidenceValidationError(
        "Invalid JSON numeric constant."
    )


def read_evidence(path):
    """Read a bounded evidence file."""
    require(path.is_file(), f"Missing evidence: {path.name}")

    with path.open("rb") as file:
        content = file.read(MAX_REPORT_SIZE + 1)

    require(
        0 < len(content) <= MAX_REPORT_SIZE,
        f"Invalid evidence size: {path.name}",
    )

    return content


def load_json(path):
    """Load and validate a JSON evidence document."""
    try:
        data = json.loads(
            read_evidence(path),
            object_pairs_hook=reject_duplicate_keys,
            parse_constant=reject_json_constant,
        )
    except (ValueError, UnicodeError) as exc:
        raise EvidenceValidationError(
            f"Invalid JSON evidence: {path.name}"
        ) from exc

    require(
        isinstance(data, dict),
        f"Invalid JSON structure: {path.name}",
    )

    return data


def load_xml(path):
    """Securely load bounded XML evidence."""

    content = read_evidence(path)

    try:
        text = content.decode("utf-8-sig")

        return ET.fromstring(
            text,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )

    except (
        UnicodeError,
        ET.ParseError,
        DefusedXmlException,
    ) as exc:
        raise EvidenceValidationError(
            f"Invalid or unsafe XML evidence: {path.name}"
        ) from exc


def read_lock_inventory(path):
    """Extract exact package pins from a ThreatLens lock file."""
    inventory = {}

    pattern = re.compile(
        r"^([A-Za-z0-9][A-Za-z0-9._-]*)"
        r"(?:\[[A-Za-z0-9][A-Za-z0-9._-]*"
        r"(?:\s*,\s*[A-Za-z0-9][A-Za-z0-9._-]*)*\])?"
        r"==([A-Za-z0-9][A-Za-z0-9.!+_-]*)"
        r"(?:\s+\\)?$"
    )

    for raw_line in path.read_text(
        encoding="utf-8-sig"
    ).splitlines():
        line = raw_line.strip()

        if not line or line.startswith("#"):
            continue

        if line.startswith("--hash="):
            continue

        match = pattern.fullmatch(line)

        require(
            match is not None,
            f"Unsupported lock entry: {path.name}",
        )

        name = canonical_name(match.group(1))
        version = match.group(2)

        require(
            name not in inventory,
            f"Duplicate dependency in lock: {path.name}",
        )

        inventory[name] = version

    require(
        bool(inventory),
        f"Empty dependency lock: {path.name}",
    )

    return inventory


def merge_inventories(*inventories):
    """Merge compatible dependency inventories."""
    merged = {}

    for inventory in inventories:
        for name, version in inventory.items():
            require(
                name not in merged or merged[name] == version,
                "Conflicting dependency versions.",
            )
            merged[name] = version

    return merged


def validate_dependency_audit(path, expected):
    """Verify dependency assessment scope and findings."""
    report = load_json(path)
    dependencies = report.get("dependencies")

    require(
        isinstance(dependencies, list) and bool(dependencies),
        f"Empty or invalid dependency assessment: {path.name}",
    )

    observed = {}

    for dependency in dependencies:
        require(
            isinstance(dependency, dict),
            f"Invalid dependency record: {path.name}",
        )

        require(
            "skip_reason" not in dependency,
            f"Skipped dependency detected: {path.name}",
        )

        name = canonical_name(dependency.get("name"))
        version = dependency.get("version")
        vulnerabilities = dependency.get("vulns")

        require(
            isinstance(version, str) and bool(version),
            f"Missing dependency version: {path.name}",
        )

        require(
            name not in observed,
            f"Duplicate audited dependency: {path.name}",
        )

        require(
            isinstance(vulnerabilities, list),
            f"Missing vulnerability assessment: {path.name}",
        )

        require(
            not vulnerabilities,
            f"Dependency vulnerabilities detected: {path.name}",
        )

        observed[name] = version

    missing = sorted(expected.keys() - observed.keys())
    unexpected = sorted(observed.keys() - expected.keys())

    require(
        not missing,
        f"Missing audited dependencies: {', '.join(missing)}",
    )

    require(
        not unexpected,
        f"Unexpected audited dependencies: {', '.join(unexpected)}",
    )

    for name, version in expected.items():
        require(
            observed[name] == version,
            f"Audited dependency version mismatch: {name}",
        )

    return len(observed)


def validate_bandit(path):
    """Verify that static security analysis completed cleanly."""
    report = load_json(path)

    require(
        report.get("results") == [],
        "Bandit findings detected or results missing.",
    )

    require(
        report.get("errors") == [],
        "Bandit analysis errors detected or errors missing.",
    )

    metrics = report.get("metrics")

    require(
        isinstance(metrics, dict),
        "Bandit metrics missing.",
    )

    totals = metrics.get("_totals")

    require(
        isinstance(totals, dict),
        "Bandit aggregate metrics missing.",
    )

    loc = totals.get("loc")

    require(
        type(loc) is int and loc > 0,
        "Bandit did not analyze application code.",
    )

    for field in (
        "SEVERITY.HIGH",
        "SEVERITY.MEDIUM",
        "SEVERITY.LOW",
        "SEVERITY.UNDEFINED",
        "nosec",
        "skipped_tests",
    ):
        require(
            type(totals.get(field)) is int
            and totals[field] == 0,
            f"Bandit metric failed validation: {field}",
        )

    return loc


def integer_attribute(element, name):
    """Read a required nonnegative integer XML attribute."""
    value = element.get(name)

    require(
        isinstance(value, str)
        and re.fullmatch(r"[0-9]+", value) is not None,
        f"Invalid XML metric: {name}",
    )

    return int(value)


def validate_pytest(path, minimum_tests=MINIMUM_APPLICATION_TESTS):
    """Verify regression test execution and results."""
    root = load_xml(path)

    require(
        root.tag in {"testsuites", "testsuite"},
        "Invalid Pytest report structure.",
    )

    suites = (
        [root]
        if root.tag == "testsuite"
        else root.findall("testsuite")
    )

    require(bool(suites), "No test suites found.")

    total = 0

    for suite in suites:
        count = integer_attribute(suite, "tests")

        for field in ("failures", "errors", "skipped"):
            require(
                integer_attribute(suite, field) == 0,
                f"Pytest reported unsuccessful tests: {field}",
            )

        cases = suite.findall("testcase")

        require(
            len(cases) == count,
            "Pytest test count mismatch.",
        )

        for case in cases:
            require(
                not any(
                    child.tag in {"failure", "error", "skipped"}
                    for child in case
                ),
                "Unsuccessful test case detected.",
            )

        total += count

    require(
        total >= minimum_tests,
        "Regression test count below required baseline.",
    )

    return total


def validate_coverage(path, minimum=MINIMUM_COVERAGE):
    """Independently calculate combined statement and branch coverage."""
    root = load_xml(path)

    require(
        root.tag == "coverage",
        "Invalid coverage report structure.",
    )

    lines_valid = integer_attribute(root, "lines-valid")
    lines_covered = integer_attribute(root, "lines-covered")
    branches_valid = integer_attribute(root, "branches-valid")
    branches_covered = integer_attribute(root, "branches-covered")

    require(
        lines_valid > 0 and branches_valid > 0,
        "Missing statement or branch coverage.",
    )

    require(
        lines_covered <= lines_valid
        and branches_covered <= branches_valid,
        "Inconsistent coverage metrics.",
    )

    combined = (
        (lines_covered + branches_covered)
        / (lines_valid + branches_valid)
        * 100
    )

    require(
        combined >= minimum,
        "Combined coverage below required threshold.",
    )

    return combined



def validate_application_test_count(
    path,
    minimum=MINIMUM_APPLICATION_TESTS,
):
    """Verify the original application regression test baseline."""
    root = load_xml(path)

    application_tests = 0

    for testcase in root.iter("testcase"):
        classname = testcase.get("classname", "")

        if classname.startswith(
            (
                "tests.functional.",
                "tests.security.",
            )
        ) and classname != "tests.security.test_ci_evidence":
            application_tests += 1

    require(
        application_tests >= minimum,
        "Application regression test count below required baseline.",
    )

    return application_tests


def validate_all_evidence(
    project_root=PROJECT_ROOT,
    artifact_directory=ARTIFACT_DIRECTORY,
):
    """Validate all required CI evidence reports."""
    bootstrap = read_lock_inventory(
        project_root / "docs" / "requirements-bootstrap-lock.txt"
    )

    runtime = read_lock_inventory(
        project_root / "docs" / "requirements-lock.txt"
    )

    development = read_lock_inventory(
        project_root / "docs" / "requirements-dev-lock.txt"
    )

    require(
        set(bootstrap) == {"pip"},
        "Unexpected bootstrap dependency inventory.",
    )

    audits = {
        "bootstrap-audit.json": bootstrap,
        "runtime-lock-audit.json": runtime,
        "development-lock-audit.json": development,
        "runtime-environment-audit.json": merge_inventories(
            bootstrap, runtime
        ),
        "development-environment-audit.json": merge_inventories(
            bootstrap, development
        ),
    }

    for filename, expected in audits.items():
        count = validate_dependency_audit(
            artifact_directory / filename,
            expected,
        )
        print(f"PASS: {filename} ({count} packages)")

    loc = validate_bandit(
        artifact_directory / "bandit-report.json"
    )
    print(f"PASS: Bandit ({loc} lines analyzed)")

    pytest_report = artifact_directory / "pytest-results.xml"

    tests = validate_pytest(pytest_report)
    print(f"PASS: Pytest ({tests} tests)")

    application_tests = validate_application_test_count(
        pytest_report
    )
    print(
        f"PASS: Application regression baseline "
        f"({application_tests} tests)"
    )

    coverage = validate_coverage(
        artifact_directory / "coverage.xml"
    )
    print(f"PASS: Application coverage ({coverage:.2f}%)")

    ci_coverage = validate_coverage(
        artifact_directory / "ci-module-coverage.xml",
        minimum=MINIMUM_CI_MODULE_COVERAGE,
    )
    print(f"PASS: CI module coverage ({ci_coverage:.2f}%)")

    print("All required CI security evidence verified.")


def main():
    """Return a nonzero exit code for incomplete security evidence."""
    try:
        validate_all_evidence()
    except (EvidenceValidationError, OSError, UnicodeError) as exc:
        print(
            f"CI evidence validation failed: {exc}",
            file=sys.stderr,
        )
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())

def main():
    """Return a nonzero exit code for incomplete security evidence."""
    try:
        validate_all_evidence()
    except (EvidenceValidationError, OSError, UnicodeError) as exc:
        print(
            f"CI evidence validation failed: {exc}",
            file=sys.stderr,
        )
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
