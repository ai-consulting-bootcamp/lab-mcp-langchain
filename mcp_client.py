import asyncio
from pathlib import Path

from fastmcp import Client
from langchain.mcp import MCPAdapter

SERVER = Path(__file__).resolve().parent / "mcp_server.py"


async def main():
    # Ontdek tools in LangChain-formaat.
    async with MCPAdapter(SERVER) as adapter:
        tools = await adapter.list_tools()

        print("--- LANGCHAIN TOOLS ---")
        for tool in tools:
            print(tool.name)

        # Test de leestool zonder een LLM.
        print("\n--- TOOL RESULT ---")
        note_tool = next(
            tool for tool in tools
            if tool.name == "read_project_note"
        )
        print(await note_tool.ainvoke({}))

    # Ontdek en lees resources via de MCP-client.
    async with Client(SERVER) as client:
        print("\n--- RESOURCES ---")
        resources = await client.list_resources()
        for resource in resources:
            print(resource.uri)

        print("\n--- RESOURCE CONTENT ---")
        contents = await client.read_resource(
            "project://greenspring/note"
        )
        for content in contents:
            print(content.text)


if __name__ == "__main__":
    asyncio.run(main())
