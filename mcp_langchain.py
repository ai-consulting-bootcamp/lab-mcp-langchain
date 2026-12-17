import asyncio
import os
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_openai import ChatOpenAI

load_dotenv()


async def run_query(agent, query: str) -> None:
    print("\n==============================")
    print("Query:", query)
    result = await agent.ainvoke(
        {"messages": [{"role": "user", "content": query}]}
    )

    print("\n--- Trace (Tool Calls & Tool Output) ---")
    for msg in result["messages"]:
        msg_type = getattr(msg, "type", type(msg).__name__)
        if getattr(msg, "tool_calls", None):
            print(f"[{msg_type}] tool_calls: {msg.tool_calls}")
        elif msg_type == "tool":
            print(f"[tool:{getattr(msg, 'name', '')}] {msg.content}")

    print("\n--- Final Output ---")
    print(result["messages"][-1].content)


async def main() -> None:
    assert os.getenv("OPENAI_API_KEY"), "OPENAI_API_KEY is not set"

    client = MultiServerMCPClient(
        {
            "filesystem": {
                "transport": "stdio",
                "command": "npx",
                "args": ["-y", "@modelcontextprotocol/server-filesystem", "."],
            }
        }
    )

    try:
        tools = await client.get_tools()
        resources = await client.get_resources("filesystem")
        print(f"Loaded {len(tools)} tools | Loaded resources: {resources}")

        llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)

        agent = create_agent(
            model=llm,
            tools=tools,
            system_prompt=(
                "You are a local workspace assistant connected to a filesystem MCP server. "
                "Your available capabilities include listing directory contents, reading file text, "
                "searching for files, and checking file metadata within the allowed workspace. "
                "No static MCP resources are preloaded, so always call the appropriate filesystem "
                "tools to inspect real files and never guess contents or paths."
            ),
        )

        queries = [
            "List the files and folders in the current directory and confirm if mcp_langchain.py exists.",
            "Read README.md (or rubric.md if README.md is empty) and summarize its main points in 3 bullet points.",
        ]

        for q in queries:
            await run_query(agent, q)
    finally:
        # Ensure clean teardown at end of async run
        await asyncio.sleep(0)


if __name__ == "__main__":
    asyncio.run(main())


