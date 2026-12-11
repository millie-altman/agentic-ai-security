# Portfolio Evidence Guide

## What hiring managers should be able to verify

A useful technical portfolio shows not only a screenshot, but the engineering claim behind it. For each project link to:

1. **Problem and scope:** who benefits and what is intentionally excluded.
2. **Architecture:** data flow, interfaces, identities, and trust boundaries.
3. **Implementation:** actual source paths and reproducible setup.
4. **Security:** attack assumptions, controls, and known weaknesses.
5. **Evaluation:** command, commit SHA, input fixture, expected/observed outcome.
6. **Demo:** labeled screenshots or short recordings using non-sensitive data.
7. **Reflection:** tradeoffs and next concrete engineering step.

## Proof labels

- **Planned:** idea, design, or specification; no implementation.
- **Implemented:** code exists; feature behavior must still be demonstrated.
- **Tested:** named tests ran against a stated revision and environment.
- **Released:** version/tag with explicit supported use and known limitations.

Do not turn a proposed capability into a completed resume bullet. Historical CI snapshots may describe a past revision; check the actual run before claiming a current passing build.

## Screenshot guidance

Use descriptive, stable paths (for example `projects/threat-lens/images/citations-human-review.png`). Blur tokens, personal data, and internal systems. Label each image with context and the version it illustrates; do not imply that a mock feature is a live deployment.

## Cross-linking

The root README should link to the project README, which links to architecture, threat model, run instructions, testing, and evidence. Research should point to the controlled experiment it motivates. Governance documents should point to actual control evidence where available.

## Release checklist

- [ ] Reproducible clean-environment instructions
- [ ] Tests passing on the release commit
- [ ] No hardcoded secrets or sensitive data
- [ ] Versioned dependencies and security checks
- [ ] Known limitations documented
- [ ] Relevant accessible citations and licenses
- [ ] Human review of external publications
- [ ] Screenshots match the release and use synthetic data
