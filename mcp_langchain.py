
import asyncio
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_openai import ChatOpenAI
from langchain_mcp_adapters.client import MultiServerMCPClient

load_dotenv(
    "/Users/ritasousa/Desktop/AI Consulting & Integration/WEEK_8/.env"
)

client = MultiServerMCPClient(
    {
        "filesystem": {
            "command": "npx",
            "args": [
                "-y",
                "@modelcontextprotocol/server-filesystem",
                "/Users/ritasousa/Desktop/AI Consulting & Integration/WEEK_9/LAB_Using_MCP_in_LangChain",
            ],
            "transport": "stdio",
        }
    }
)


async def main():
    # 1. Load MCP tools
    tools = await client.get_tools(server_name="filesystem")
    print(f"Loaded {len(tools)} MCP tools.")

    # 2. Load MCP resources
    resources = await client.get_resources(server_name="filesystem")

    resource_context = "\n\n".join(
        resource.as_string() for resource in resources
    )

    if not resource_context:
        resource_context = "No MCP resources are available."

    print(f"Loaded {len(resources)} MCP resources.")

    # 3. Initialize the language model
    model = ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0
    )

    # 4. Create the MCP-enabled agent
    agent = create_agent(
        model=model,
        tools=tools,
        system_prompt=(
            "You are an MCP-enabled filesystem assistant. "
            "Use the available filesystem tools to list, read, "
            "and inspect files when requested. "
            "Base your answers on the actual tool results. "
            "Do not invent information about files. "
            "Use this resource context when available:\n\n"
            + resource_context
        )
    )

    # 5. Test with real-world scenarios
    queries = [
        (
            "List all files in this directory: "
            "/Users/ritasousa/Desktop/AI Consulting & Integration/"
            "WEEK_9/LAB_Using_MCP_in_LangChain"
        ),
        (
            "Use the filesystem tools to read mcp_langchain.py "
            "from the same directory and summarise what the code does."
        )
    ]

    for number, query in enumerate(queries, start=1):
        print(f"\nSCENARIO {number}:")
        print("USER QUERY:", query)

        result = await agent.ainvoke(
            {"messages": [{"role": "user", "content": query}]}
        )

        print("\nAGENT RESPONSE:")
        print(result["messages"][-1].content)

    print("\nALL TEST SCENARIOS COMPLETED.")


if __name__ == "__main__":
    asyncio.run(main())
