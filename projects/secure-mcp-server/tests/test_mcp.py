"""End-to-end local MCP transport smoke test; requires official SDK."""
import asyncio
import sys
import unittest
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

class TransportTests(unittest.TestCase):
    def test_discover_and_invoke(self):
        async def run():
            server = Path(__file__).resolve().parents[1] / "server.py"
            params = StdioServerParameters(command=sys.executable, args=[str(server)],
                                           env={"SECURE_MCP_ROLE": "reader"})
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools = await session.list_tools()
                    self.assertEqual({t.name for t in tools.tools},
                                     {"lookup_cve", "search_ioc", "query_logs"})
                    result = await session.call_tool("lookup_cve", {"cve_id": "CVE-2099-0001"})
                    self.assertFalse(result.isError)
                    self.assertIn("Fictional lab vulnerability", str(result))
                    denied = await session.call_tool("query_logs", {"alert_id": "LAB-001"})
                    self.assertIn("denied", str(denied))
        asyncio.run(asyncio.wait_for(run(), timeout=30))
