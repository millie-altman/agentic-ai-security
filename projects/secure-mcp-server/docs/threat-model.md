# Threat model — initial local MVP

Scope: trusted local launcher, one stdio connection, synthetic in-memory records. No remote network or production data. The client and all tool inputs are untrusted. Local OS administrator, Python runtime, dependency supply chain and launcher configuration are trusted assumptions, not protections supplied by this server.

| Threat | Control in code | Residual risk |
| --- | --- | --- |
| Unauthorized tool call | Role/tool allowlist, no write handlers | Launcher can select analyst role |
| Path traversal or command injection | Fixed identifier patterns and in-memory lookups | SDK parsing precedes policy |
| Tool-output instruction manipulation | Fixed synthetic records, no policy mutation tool | Client may still misinterpret output |
| Resource exhaustion | Per-process rolling request limit; bounded identifiers | Transport parser and stderr flood not bounded here |
| Sensitive log disclosure | Fixed event fields, no raw arguments | SDK/host may separately log protocol traffic |
| Dependency compromise | Restricted SDK major version | Lockfile, scans and supply-chain controls pending |
| Audit tampering | Structured stderr decisions | No durable integrity or external collector |

No privileged write endpoint exists. Approval flow, resource-level multi-tenant authorization, TLS, OAuth and remote deployment are future designs, not implemented controls. Unit and transport tests are authored but results must be recorded from actual runs.
