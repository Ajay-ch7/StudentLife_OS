"""MCP server that gives OpenClaw the StudentLife OS tools.

OpenClaw starts this script and talks to it over stdin and stdout. Each tool call becomes a request to
the running StudentLife OS API, so validation, the audit log and human approval apply to OpenClaw too.
"""
import asyncio
import json
import os
from typing import Any

import httpx
from mcp import types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

API_URL = os.getenv("STUDENTLIFE_API_URL", "http://127.0.0.1:8000/api/v1")
WORKSPACE = os.getenv("STUDENTLIFE_WORKSPACE", "openclaw-local-workspace")
OFFLINE = "StudentLife OS is not running. Ask the student to start it with: python start.py"

# Only what a planning assistant needs. There is no tool for approving a request.
ALLOWED_TOOLS = {
    "get_student_profile", "get_tasks", "create_task", "update_task", "get_calendar", "create_calendar_event",
    "reschedule_event", "get_deadlines", "detect_conflicts", "search_opportunities", "analyze_skill_gap",
    "get_dsa_progress", "list_gmail_messages", "scan_gmail_inbox", "create_email_draft",
}


async def call_api(method: str, path: str, **options: Any) -> Any:
    # trust_env=False keeps local traffic away from any system proxy.
    async with httpx.AsyncClient(timeout=60, trust_env=False) as client:
        response = await client.request(method, f"{API_URL}{path}", headers={"X-Demo-Session": WORKSPACE}, **options)
        response.raise_for_status()
        return response.json()


async def list_tools(_context: Any, _params: Any) -> types.ListToolsResult:
    return types.ListToolsResult(tools=[
        types.Tool(
            name=tool["name"],
            description=tool["description"],
            input_schema=tool["parameters"],
            annotations=types.ToolAnnotations(read_only_hint=tool["access_level"] == "read_local"),
        )
        for tool in await call_api("GET", "/tools/schema")
        if tool["name"] in ALLOWED_TOOLS
    ])


def reply(text: str, is_error: bool = False) -> types.CallToolResult:
    return types.CallToolResult(content=[types.TextContent(type="text", text=text)], is_error=is_error)


async def call_tool(_context: Any, params: types.CallToolRequestParams) -> types.CallToolResult:
    if params.name not in ALLOWED_TOOLS:
        return reply(f"Unknown tool: {params.name}", is_error=True)
    try:
        outcome = await call_api("POST", "/tools/run", json={"tool_name": params.name, "parameters": params.arguments or {}})
    except httpx.TransportError:
        return reply(OFFLINE, is_error=True)
    except httpx.HTTPStatusError as error:
        return reply(f"StudentLife OS refused the request ({error.response.status_code}).", is_error=True)
    if outcome["status"] == "approval_required":
        return reply("Not done yet. The request is waiting on the Approvals page, and only the student can approve it.")
    if outcome["status"] == "error":
        return reply(outcome["error"] or "The tool failed.", is_error=True)
    return reply(json.dumps(outcome["result"], ensure_ascii=False))


async def main() -> None:
    server = Server("studentlife", on_list_tools=list_tools, on_call_tool=call_tool)
    async with stdio_server() as (reader, writer):
        await server.run(reader, writer, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
