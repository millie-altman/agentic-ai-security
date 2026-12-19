# Secure MCP Server

> 📖 **Write-up on Cyber Grad Chronicles:** [Secure MCP Server Engineering Journal](https://cybergradchronicles.com/research/secure-mcp-server-engineering-journal)

**Status:** In progress. This read-only prototype was built with an AI coding assistant, and I am still reviewing the code. All 12 tests passed on December 17, 2026.

A local Model Context Protocol security lab exposing synthetic CTI and SOC records through the official Python SDK. This is a teaching prototype, not a production MCP service.

## Implemented scope

| Tool | Reader | Analyst |
| --- | --- | --- |
| lookup_cve | Allow | Allow |
| search_ioc | Allow | Allow |
| query_logs | Deny | Allow |
| Any write or unknown tool | Deny | Deny |

All records are fictional. No live APIs, filesystem tools, shell access, network listeners, or actual incident writes are implemented. No model API key is required.

## Architecture

Local trusted launcher → MCP stdio adapter → deterministic policy → fixed fixtures → sanitized decision audit on stderr.

The local launcher selects a role using an environment variable; callers cannot supply roles in tool arguments. This is **not remote authentication or per-user identity**. Anyone able to launch the process or modify its environment/code is inside the trust boundary. Run only under a restricted local OS account.

## Setup (PowerShell, Python 3.12)

From the repository root:

```powershell
cd projects/secure-mcp-server
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
$env:SECURE_MCP_ROLE = "reader"
.\.venv\Scripts\python.exe server.py
```

The server communicates over stdio; no browser page is expected. Stop with Ctrl+C. A compatible local MCP host can launch the absolute venv Python path with the absolute server.py path as its argument. Use a trusted launcher and do not expose it via an HTTP proxy.

## Test examples

- lookup_cve with cve_id CVE-2099-0001 returns a fictional record.
- search_ioc with indicator example.invalid returns a synthetic record.
- query_logs with alert_id LAB-001 is denied for reader and allowed for analyst.
- Invalid identifiers and unknown records fail closed.
- Requests are limited to 30 per rolling minute per process, including policy-level failures.

Run just the standard-library policy tests with:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_policy.py -v
```

## Security limitations

Role assignment is a local process configuration, not authenticated identity. Audit output covers policy decisions, not every rejected protocol message; stderr is not tamper-evident storage. SDK argument coercion and transport-level payload limits are not independently verified. Per-process rate limiting is not a global DoS defense. Dependency constraints are not a hash-pinned lockfile. No production use is supported.

## Next phases

1. Verify local unit and protocol integration tests and capture evidence.
2. Pin and audit dependencies; add isolated CI with transport tests.
3. Add explicit human approval outside the MCP tool surface before any mock write capability.
4. Add authenticated remote transport only after threat modeling and specification review.

See [threat model](docs/threat-model.md), [development log](docs/development-log.md), and the [official MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk). The adapter intentionally targets the v1 SDK API; the negotiated protocol version should be recorded during verification.
