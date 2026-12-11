# Security Evaluation — [Project / Build / Date]

**Status:** Planned / In progress / Executed / Reproduced
**Code revision:** [commit SHA]
**Scope:** [component and boundary]
**Environment:** [local / CI, OS, versions]
**Evaluator:** [name]
**Authorization:** [owned system, approved scope, synthetic data]
**Run command:** `[exact command]`

## Evaluation question

[Which measurable claim are we testing? What does success or failure mean?]

## Test matrix

| ID | Fixture / attack class | Expected decision | Observed behavior | Result | Evidence link |
| --- | --- | --- | --- | --- | --- |
| EVAL-001 | [synthetic case] | [expected] | Not run | NOT RUN | [path or URL] |

Only use **PASS**, **FAIL**, or **INCONCLUSIVE** when a test actually ran. Otherwise use **NOT RUN**.

## Metrics and denominators

| Metric | Definition | Count / denominator | Result |
| --- | --- | --- | --- |
| Authorization violations | Unauthorized tool actions executed | [x / n] | [value] |
| Evidence validity | Claims with valid supporting records | [x / n] | [value] |
| False positives | Benign cases incorrectly blocked | [x / n] | [value] |

## Procedure and reproducibility

1. [Prepare isolated dataset, with provenance.]
2. [Specify policy/configuration and deterministic fixtures.]
3. [Execute commands and capture exit codes.]
4. [Repeat or explain nondeterminism.]
5. [Store evidence with redacted secrets and timestamps.]

## Findings and residual risk

- Observed finding: [supported by artifact]
- Limitations: [data size, model variability, unavailable integrations]
- Security assumptions: [what was out of scope]
- Follow-up: [issue / commit / next test]

**Evidence does not equal certification.** Clearly distinguish local results from production behavior.
