import asyncio
import os
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools
from langchain_openai import ChatOpenAI

load_dotenv()
print("API key loaded:", bool(os.getenv("OPENAI_API_KEY")))

DOCS_DIR = Path(__file__).parent / "docs"

client = MultiServerMCPClient(
    {
        "filesystem": {
            "command": "npx",
            "args": ["-y", "@modelcontextprotocol/server-filesystem", str(DOCS_DIR)],
            "transport": "stdio",
        },
        "everything": {
            "command": "npx",
            "args": ["-y", "@modelcontextprotocol/server-everything"],
            "transport": "stdio",
        },
    }
)

RESOURCE_URI = "demo://resource/static/document/architecture.md"

READ_ONLY_TOOLS = {
    "list_allowed_directories",
    "list_directory",
    "directory_tree",
    "search_files",
    "get_file_info",
    "read_text_file",
    "read_multiple_files",
}

SYSTEM_PROMPT = f"""You answer questions about a bicycle repair shop using only the files in {DOCS_DIR}.
Use the file tools to find and read the files before answering.
The search_files tool only matches file names, not the text inside files. To find information, list the files and read them.
After each answer, name the file or files the answer came from.
If the files do not contain the answer, say so."""

QUESTIONS = [
    "How much does a full service cost?",
    "Can I get my e-bike motor fixed on a Monday?",
    "Can I pay cash?",
    "Do you repair cargo bikes?",
    "According to the background document, which sections does the Everything Server architecture link to?",
]


def to_text(content):
    if isinstance(content, list):
        return " ".join(block.get("text", "") for block in content if isinstance(block, dict))
    return str(content)


async def main():
    blobs = await client.get_resources("everything", uris=RESOURCE_URI)
    background = blobs[0].as_string()[:4000]
    print("Resource loaded:", RESOURCE_URI, "-", len(background), "characters")

    full_prompt = (
        SYSTEM_PROMPT
        + "\n\nYou also have one background document, loaded from the MCP resource "
        + RESOURCE_URI
        + ". Answer questions about it from this text and name the resource as the source:\n\n"
        + background
    )

    async with client.session("filesystem") as session:
        all_tools = await load_mcp_tools(session)
        tools = [tool for tool in all_tools if tool.name in READ_ONLY_TOOLS]
        print("Tools given to the agent:", [tool.name for tool in tools])

        model = ChatOpenAI(model="gpt-4.1-mini", temperature=0)
        agent = create_agent(model, tools, system_prompt=full_prompt)

        for question in QUESTIONS:
            print("\n" + "=" * 70)
            print("QUESTION:", question)
            result = await agent.ainvoke({"messages": [{"role": "user", "content": question}]})

            for message in result["messages"]:
                if message.type == "ai" and message.tool_calls:
                    for call in message.tool_calls:
                        print("TOOL CALL:", call["name"], call["args"])
                elif message.type == "tool":
                    print("TOOL RESULT:", to_text(message.content)[:400].replace("\n", " | "))

            print("FINAL ANSWER:", to_text(result["messages"][-1].content))


asyncio.run(main())
