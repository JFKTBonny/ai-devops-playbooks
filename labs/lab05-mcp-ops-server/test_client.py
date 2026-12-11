#!/usr/bin/env python3
"""Smoke-test the MCP server over stdio exactly like an AI client would: list tools, call each one."""
import asyncio
import sys
from pathlib import Path

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

SERVER = Path(__file__).with_name("server.py")


def text_of(result) -> str:
    return "\n".join(getattr(c, "text", str(c)) for c in result.content)


async def main() -> int:
    params = StdioServerParameters(command=sys.executable, args=[str(SERVER)])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            print("Tools:", ", ".join(t.name for t in tools.tools))
            calls = [
                ("get_service", {"name": "checkout"}),
                ("recent_deploys", {"service": "checkout", "hours": 2, "now": "2026-12-01T11:31:00Z"}),
                ("search_runbooks", {"query": "too many clients already", "k": 1}),
                ("kubectl_readonly", {"args": ["get", "pods"]}),
                ("kubectl_readonly", {"args": ["delete", "pod", "payments-6d8f9c7b5-2xkqp"]}),
            ]
            for name, args in calls:
                out = text_of(await session.call_tool(name, args))
                print(f"\n--- {name}({args})\n{out[:300]}")
            refused = text_of(await session.call_tool("kubectl_readonly", {"args": ["delete", "pod", "x"]}))
            assert "REFUSED" in refused, "guard must refuse delete"
            print("\nOK: all tools respond, destructive call refused.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
