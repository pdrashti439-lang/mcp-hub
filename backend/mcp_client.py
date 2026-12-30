
import asyncio
from pathlib import Path

from mcp import Client, StdioServerParameters


PROJECT_ROOT = Path(__file__).resolve().parents[1]


MCP_SERVERS = {
    "calculator": "servers/calculator/server.py",
    "docs": "servers/docs_server/server.py",
    "database": "servers/db_server/server.py",
    "github": "servers/github_server/server.py",
    "files": "servers/files_server/server.py",
}


def create_server_parameters(server_path: str):
    """Create settings to launch an MCP server."""

    return StdioServerParameters(
        command="uv",
        args=[
            "run",
            "--directory",
            str(PROJECT_ROOT),
            "python",
            server_path,
        ],
    )


async def discover_server_tools(server_name: str, allowed_tools=None):
    """Discover MCP tools, descriptions and input schemas."""

    if server_name not in MCP_SERVERS:
        raise ValueError(f"Unknown MCP server: {server_name}")

    server_path = MCP_SERVERS[server_name]
    parameters = create_server_parameters(server_path)

    async with Client(parameters) as client:
        result = await client.list_tools()

        discovered_tools = []

        for tool in result.tools:

            # Apply the API allowlist.
            if allowed_tools is not None and tool.name not in allowed_tools:
                continue

            schema = getattr(tool, "inputSchema", None)

            if schema is None:
                schema = getattr(tool, "input_schema", None)

            if not isinstance(schema, dict):
                schema = {
                    "type": "object",
                    "properties": {},
                }

            discovered_tools.append({
                "name": tool.name,
                "description": tool.description or tool.name,
                "input_schema": schema,
            })

        return discovered_tools


async def call_mcp_tool(
    server_name: str,
    tool_name: str,
    arguments: dict
) -> str:
    """Connect to an MCP server and execute one of its tools."""

    if server_name not in MCP_SERVERS:
        raise ValueError(f"Unknown MCP server: {server_name}")

    server_path = MCP_SERVERS[server_name]
    parameters = create_server_parameters(server_path)

    async with Client(parameters) as client:

        # Check whether the requested tool exists.
        available_tools = await client.list_tools()

        tool_names = [
            tool.name for tool in available_tools.tools
        ]

        if tool_name not in tool_names:
            raise ValueError(
                f"Tool '{tool_name}' is not available "
                f"on the {server_name} server."
            )

        # Execute the requested MCP tool.
        result = await client.call_tool(
            tool_name,
            arguments
        )

        if result.is_error:
            error_messages = [
                item.text
                for item in result.content
                if hasattr(item, "text")
            ]

            return "Tool execution failed: " + "\n".join(
                error_messages
            )

        # Extract text from the tool response.
        text_parts = [
            item.text
            for item in result.content
            if hasattr(item, "text")
        ]

        if text_parts:
            return "\n".join(text_parts)

        if result.structured_content is not None:
            return str(result.structured_content)

        return "Tool executed successfully, but returned no text."


async def main():
    """Test actual tool execution on different MCP servers."""

    print("=" * 55)
    print("MCP HUB - TOOL EXECUTION TEST")
    print("=" * 55)

    test_cases = [
        {
            "server": "calculator",
            "tool": "add",
            "arguments": {
                "a": 25,
                "b": 15
            },
        },
        {
            "server": "database",
            "tool": "list_tables",
            "arguments": {},
        },
        {
            "server": "files",
            "tool": "list_files",
            "arguments": {},
        },
    ]

    successful = 0
    failed = 0

    for test in test_cases:

        print(
            f"\nServer: {test['server']}"
            f"\nTool: {test['tool']}"
        )

        try:
            output = await call_mcp_tool(
                test["server"],
                test["tool"],
                test["arguments"]
            )

            print("Result:")
            print(output)

            if output.startswith("Tool execution failed:"):
                failed += 1
            else:
                successful += 1

        except Exception as error:
            failed += 1
            print("Execution error:", error)

    print("\n" + "=" * 55)
    print("TOOL EXECUTION SUMMARY")
    print("=" * 55)
    print("Successful executions:", successful)
    print("Failed executions:", failed)
    print("=" * 55)


if __name__ == "__main__":
    asyncio.run(main())
