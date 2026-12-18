"""Step 2: Connect to a local filesystem MCP server."""

import asyncio
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_openai import ChatOpenAI
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_core.tools import BaseTool


# Load the API key from lab-mcp-langchain/.env/.env.
env_file = Path(__file__).parent / ".env" / ".env"
load_dotenv(env_file)


async def main() -> None:
    # This is the folder the MCP server is allowed to access.
    shared_folder = Path(__file__).parent / "shared-files"
    shared_folder.mkdir(exist_ok=True)

    # ============================================================
    # MCP SERVER CONNECTIONS
    # ============================================================
    # This adapter version manages MCP sessions internally.
    client = MultiServerMCPClient(
        {
            "filesystem": {
                "command": "npx.cmd",
                "args": [
                    "-y",
                    "@modelcontextprotocol/server-filesystem",
                    str(shared_folder.resolve()),
                ],
                "transport": "stdio",
            },
            "demo_resources": {
                "command": sys.executable,
                "args": [str(Path(__file__).parent / "resource_server.py")],
                "transport": "stdio",
            },
        }
    )

    # In this adapter version, get_tools() automatically returns LangChain tools.
    tools = await client.get_tools()

    if not tools:
        raise RuntimeError("No MCP tools were loaded")

    if not all(isinstance(tool, BaseTool) for tool in tools):
        raise TypeError("At least one MCP tool is not a LangChain tool")

    # ============================================================
    # MCP RESOURCES
    # ============================================================
    # Resources are read-only information that can provide context.
    resources = await client.get_resources(server_name="demo_resources")

    print("Available MCP resources:")
    for resource in resources:
        print(f"Resource content: {resource.as_string()}")

    # ============================================================
    # AGENT CONTEXT
    # ============================================================
    # Pass the read-only resource content to the agent as background context.
    resource_context = "\n\n".join(
        resource.as_string() for resource in resources
    )

    model = ChatOpenAI(model="gpt-4o-mini")
    # ============================================================
    # COMPREHENSIVE AGENT PROMPT
    # ============================================================
    system_prompt = f"""
You are an MCP-enabled filesystem assistant.

Your capabilities:
- List files and folders.
- Read and search files.
- Create, copy, move, and inspect files.
- Use read-only MCP resources as background information.

Use filesystem tools when the user asks about current files or folders.
Use the background resource when it provides helpful context.
Never invent file names or file contents.
Only state facts supported by the background resource or tool output.
If the available evidence does not answer the question, say that clearly.
If a requested file does not exist, explain that clearly.

Background information:
{resource_context}
"""

    agent = create_agent(
        model=model,
        tools=tools,
        system_prompt=system_prompt,
    )

    print("Connected to the filesystem MCP server!")
    print(f"Loaded {len(tools)} LangChain tools:")
    for tool in tools:
        print(f"- {tool.name} ({type(tool).__name__})")

    # ============================================================
    # TEST REAL-WORLD SCENARIOS
    # ============================================================
    test_questions = [
        f"What files are in this allowed directory: {shared_folder.resolve()}?",
        "What is this MCP lab about?",
        f"Can you find lab_description.txt in this allowed directory: "
        f"{shared_folder.resolve()} and summarize it?",
    ]

    for question in test_questions:
        result = await agent.ainvoke(
            {"messages": [{"role": "user", "content": question}]}
        )

        print(f"\nUser question: {question}")

        # Trace each answer back to the MCP tool output.
        print("Verification evidence:")
        for message in result["messages"]:
            if message.type == "tool":
                print(f"Tool used: {message.name}")
                print(f"Tool output: {message.content}")

        print("Agent response:")
        print(result["messages"][-1].content)


if __name__ == "__main__":
    asyncio.run(main())
