import asyncio
import os
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_openai import ChatOpenAI

load_dotenv()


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

    tools = await client.get_tools()
    resources = await client.get_resources("filesystem")  #
    print("Loaded resources:", resources)

    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)

    agent = create_agent(
        model=llm,
        tools=tools,
        system_prompt=(
            "You are a helpful assistant inspecting a local lab directory. "
            "Use the provided filesystem tools (such as listing directories, searching files, "
            "and reading file contents) to check actual files and contents rather than guessing."
        ),
    )

    query = "List the files in the current directory and tell me if mcp_langchain.py is there."
    result = await agent.ainvoke(
        {"messages": [{"role": "user", "content": query}]}
    )

    print("\n--- Query ---")
    print(query)

    print("\n--- Trace (Tool Calls & Tool Output) ---")
    for msg in result["messages"]:
        msg_type = getattr(msg, "type", type(msg).__name__)
        if getattr(msg, "tool_calls", None):
            print(f"[{msg_type}] tool_calls: {msg.tool_calls}")
        elif msg_type == "tool":
            print(f"[tool:{getattr(msg, 'name', '')}] {msg.content}")

    print("\n--- Final Output ---")
    print(result["messages"][-1].content)


if __name__ == "__main__":
    asyncio.run(main())


