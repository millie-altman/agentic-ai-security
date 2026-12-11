# Secure MCP Server

**Status: Design only — no server implementation or measured controls yet.**

## Objective

Prototype a defensive security-information MCP server and test what happens when an AI client invokes tools through explicit trust boundaries. Protocol-specific implementation decisions must be validated against the version of the [official MCP specification](https://modelcontextprotocol.io/specification) in use.

## Proposed tools and policies

| Tool | Scope | Proposed authorization | Human approval |
| --- | --- | --- | --- |
| `lookup_cve` | Public vulnerability lookup | Authenticated and rate-limited read | No |
| `search_ioc` | Synthetic or public IOC catalog | Scoped read | No |
| `query_logs` | Synthetic lab logs only | Role- and dataset-scoped read | No |
| `create_incident` | Synthetic incident store | Explicit write privilege | Yes, for creation |
| `update_incident` | Synthetic incident store | Explicit record-level write privilege | Yes |

## Trust boundaries

```text
MCP client (untrusted requests)
  → transport / client identity verification
  → authorization policy (identity + tool + resource)
  → strict argument schema / limits
  → approved sandbox tool adapter
  → output validation and redaction
  → structured audit record
  → MCP response
```

The model does not assign itself roles, approve actions, choose arbitrary filesystem roots, or override server policy.

## Security requirements (proposed)

- Match authentication and transport protections to the chosen MCP deployment model.
- Deny unknown tools, unexpected arguments, and unauthorized resource identifiers.
- Restrict network and filesystem egress to allowlisted sandbox resources.
- Separate read-only tools from state-changing operations.
- Bind approvals to an actor, action, resource, arguments, and expiration.
- Enforce bounded payloads, timeouts, concurrency, and rate limits.
- Use environment variables or secret management; redact secrets in logs.
- Reject tool descriptions and results that attempt to modify authorization policy.

## Test plan

- [ ] Unknown/disabled tool fails closed.
- [ ] Anonymous or wrong-scope request is denied.
- [ ] Malformed and oversized arguments are rejected.
- [ ] Privileged tool requires fresh action-specific approval.
- [ ] Mock tool-output injection cannot gain additional permissions.
- [ ] Rate-limit and timeout behavior is measurable.
- [ ] Audit records capture decisions without sensitive payloads.

## Deliverables still to build

Implementation, setup guide, threat model, integration tests, documented MCP protocol version, and evidence of actual behavior. All experiments will use approved synthetic datasets, never production logs or credentials.
