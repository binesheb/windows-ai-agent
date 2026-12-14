from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def test_local_stdio_mcp_server_initializes_and_lists_tools():
    async def exercise() -> set[str]:
        environment = os.environ.copy()
        environment["BNSH_MCP_TRANSPORT"] = "stdio"
        parameters = StdioServerParameters(
            command=sys.executable,
            args=["-m", "agent.mcp_server"],
            env=environment,
            cwd=str(Path(__file__).resolve().parents[1]),
        )
        async with stdio_client(parameters) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await asyncio.wait_for(session.initialize(), timeout=15)
                response = await asyncio.wait_for(session.list_tools(), timeout=15)
                return {tool.name for tool in response.tools}

    tool_names = asyncio.run(exercise())
    assert "get_system" in tool_names
    assert "list_workspaces" in tool_names
    assert "request_build_job_approval" in tool_names
    assert "start_approved_build_job" in tool_names
    assert "cancel_job" in tool_names
