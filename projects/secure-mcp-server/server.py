"""Local stdio MCP adapter using the official Python SDK v1 API."""
import os
from mcp.server.fastmcp import FastMCP
from policy import Policy

def build_server(role: str):
    policy = Policy(role)
    server = FastMCP("Secure MCP Security Lab")

    @server.tool()
    def lookup_cve(cve_id: str) -> dict:
        """Look up an explicitly fictional vulnerability in the local fixture."""
        return policy.call("lookup_cve", cve_id)

    @server.tool()
    def search_ioc(indicator: str) -> dict:
        """Look up a synthetic indicator in the local fixture."""
        return policy.call("search_ioc", indicator)

    @server.tool()
    def query_logs(alert_id: str) -> dict:
        """Retrieve one synthetic alert; analyst role required."""
        return policy.call("query_logs", alert_id)

    return server

if __name__ == "__main__":
    # Role is supplied by the trusted local launcher, never by a tool argument.
    build_server(os.environ.get("SECURE_MCP_ROLE", "reader")).run(transport="stdio")
