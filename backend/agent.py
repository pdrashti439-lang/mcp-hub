
import json
import os
import httpx

from mcp import Client
from backend.mcp_client import (
    MCP_SERVERS,
    create_server_parameters,
    call_mcp_tool,
)

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/chat")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")

SAFE_TOOLS = {
    "calculator": [
        "add",
        "subtract",
        "multiply",
        "divide",
    ],
    "docs": [
        "list_documents",
        "read_document",
        "search_documents",
        "semantic_search",
    ],
    "database": [
        "list_tables",
        "describe_table",
        "get_table_data",
        "read_query",
    ],
    "github": [
        "get_repository",
        "list_issues",
        "list_branches",
        "read_file",
    ],
    "files": [
        "list_files",
        "read_file",
        "search_files",
    ],
}

SYSTEM_PROMPT = """
You are the AI assistant inside MCP Hub.

Important facts:
- MCP means Model Context Protocol.
- MCP connects AI applications to external tools and data.
- An MCP server provides tools that an AI application can discover and execute.

Your responsibilities:
1. Understand the user's question.
2. Use available tools when actual data or an action is required.
3. Never invent tool results, database records, repository details, or file contents.
4. Use the exact argument names and types defined in each tool schema.
5. If a tool returns an error, explain it clearly.
6. If you do not know something, say so honestly.
7. Explain technical topics in simple language.
8. Do not claim an operation succeeded unless the tool confirms it.
"""


def get_tool_schema(tool):
    """Read the MCP input schema across supported attribute names."""

    schema = getattr(tool, "inputSchema", None)

    if not isinstance(schema, dict):
        schema = getattr(tool, "input_schema", None)

    if not isinstance(schema, dict):
        schema = {
            "type": "object",
            "properties": {},
        }

    return schema


async def discover_agent_tools():
    """Discover safe MCP tools and their complete input schemas."""

    ollama_tools = []
    tool_mapping = {}

    for server_name, server_path in MCP_SERVERS.items():

        allowed_names = SAFE_TOOLS.get(server_name, [])

        if not allowed_names:
            continue

        parameters = create_server_parameters(server_path)

        async with Client(parameters) as client:

            result = await client.list_tools()

            for tool in result.tools:

                if tool.name not in allowed_names:
                    continue

                function_name = f"{server_name}__{tool.name}"

                input_schema = get_tool_schema(tool)

                ollama_tools.append({
                    "type": "function",
                    "function": {
                        "name": function_name,
                        "description": tool.description or tool.name,
                        "parameters": input_schema,
                    },
                })

                tool_mapping[function_name] = {
                    "server": server_name,
                    "tool": tool.name,
                }

    return ollama_tools, tool_mapping


def parse_tool_arguments(arguments):
    """Normalize Ollama tool arguments into a Python dictionary."""

    if isinstance(arguments, str):
        arguments = json.loads(arguments)

    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be a JSON object.")

    return arguments


async def run_agent(user_message: str):
    """Run the AI agent and execute MCP tools when required."""

    if not user_message or not user_message.strip():
        raise ValueError("Please enter a message.")

    ollama_tools, tool_mapping = await discover_agent_tools()

    messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT,
        },
        {
            "role": "user",
            "content": user_message.strip(),
        },
    ]

    executed_tools = []

    async with httpx.AsyncClient(timeout=180.0) as http_client:

        for round_number in range(5):

            payload = {
                "model": OLLAMA_MODEL,
                "messages": messages,
                "tools": ollama_tools,
                "stream": False,
            }

            response = await http_client.post(
                OLLAMA_URL,
                json=payload,
            )

            response.raise_for_status()

            response_data = response.json()

            assistant_message = response_data.get("message", {})

            messages.append(assistant_message)

            tool_calls = assistant_message.get("tool_calls", [])

            if not tool_calls:

                answer = assistant_message.get(
                    "content",
                    "I could not generate an answer.",
                )

                if not answer:
                    answer = "The AI assistant returned an empty response."

                return {
                    "success": True,
                    "answer": answer,
                    "tools_used": executed_tools,
                }

            for tool_call in tool_calls:

                function_data = tool_call.get("function", {})

                function_name = function_data.get("name", "")

                arguments = function_data.get("arguments", {})

                tool_info = tool_mapping.get(function_name)

                if not tool_info:

                    tool_result = "Error: This tool is not allowed."

                else:

                    try:

                        arguments = parse_tool_arguments(arguments)

                        result = await call_mcp_tool(
                            tool_info["server"],
                            tool_info["tool"],
                            arguments,
                        )

                        tool_result = str(result)

                        if not tool_result.startswith(
                            "Tool execution failed:"
                        ):
                            executed_tools.append({
                                "server": tool_info["server"],
                                "tool": tool_info["tool"],
                                "arguments": arguments,
                            })

                    except Exception as error:

                        tool_result = (
                            f"Tool execution error: {error}"
                        )

                messages.append({
                    "role": "tool",
                    "tool_name": function_name,
                    "content": tool_result,
                })

        return {
            "success": True,
            "answer": (
                "I reached the maximum number of tool-execution rounds. "
                "Please try asking a more specific question."
            ),
            "tools_used": executed_tools,
        }


async def main():

    print("=" * 55)
    print("MCP HUB - AI AGENT TEST")
    print("=" * 55)

    question = "What is 25 plus 15? Use the calculator tool."

    print("\nQuestion:", question)

    try:

        result = await run_agent(question)

        print("\nAI Agent Answer:")
        print(result["answer"])

        print("\nTools Used:")
        print(json.dumps(result["tools_used"], indent=4))

    except Exception as error:

        print("\nAgent Error:", repr(error))

    print("\n" + "=" * 55)


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
