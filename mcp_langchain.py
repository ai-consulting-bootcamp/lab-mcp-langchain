"""
#LAB | Using MCP in LangChain
delivered by Carolina
"""

# %%
# =============================================================================
# SETUP: imports, project paths, and a small print helper
# =============================================================================

import asyncio
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_openai import ChatOpenAI

# Project folder: the file's folder when run as a script; the current folder in
# the VS Code Interactive Window / Jupyter, where __file__ is not defined.
PROJECT_DIR = Path(__file__).parent if "__file__" in globals() else Path.cwd()
DOCS_DIR = (PROJECT_DIR / "docs").resolve()  # absolute path for npx
RESOURCE_SERVER = (PROJECT_DIR / "resource_server.py").resolve()


def redact(text) -> str:
    """Hide local folders (and the username) in printed output and reports.

    The servers still get real absolute paths; only what we display changes:
    /Users/<name>/.../lab-mcp-langchain -> .../lab-mcp-langchain
    """
    text = str(text).replace(str(PROJECT_DIR.resolve().parent), "...")
    return text.replace(str(Path.home()), "~")


def step_header(title: str) -> None:
    """Print a visible separator so each step's output is easy to find."""
    print(f"\n{'=' * 70}\n{title}\n{'=' * 70}")

# %%
# =============================================================================
# STEP 1: Setup and Installation
# Load the API key from .env and confirm it is present
# =============================================================================

def check_environment() -> None:
    """Load local environment variables and report setup status safely."""
    step_header("STEP 1: Setup and Installation")
    load_dotenv()
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise SystemExit(
            "OPENAI_API_KEY is not set. Add it to a local .env file or export it."
        )
    print("OPENAI_API_KEY: present (value hidden)")

# %%
# =============================================================================
# STEP 2: Connect to MCP Server
# Configure MultiServerMCPClient with the filesystem server (started via npx),
# then open a session and list the server's tools and resources.
# =============================================================================



def build_client() -> MultiServerMCPClient:
    """Configure the MCP client.

    - filesystem: tools to read docs/ (Steps 2-4).
    - context: our own FastMCP server with one resource (Step 5).
    """
    return MultiServerMCPClient(
        {
            "filesystem": {
                "command": "npx",
                "args": [
                    "-y",
                    "@modelcontextprotocol/server-filesystem",
                    str(DOCS_DIR),
                ],
                "transport": "stdio",
            },
            "context": {
                "command": sys.executable,  # same Python that runs this file
                "args": [str(RESOURCE_SERVER)],
                "transport": "stdio",
            },
        }
    )


async def test_connection(client: MultiServerMCPClient) -> None:
    """Open a session and list the server's tools and resources."""
    step_header("STEP 2: Connect to MCP Server")
    print(f"Docs folder: {redact(DOCS_DIR)}")
    async with client.session("filesystem") as session:
        tools = await session.list_tools()
        print(f"\nConnected. The filesystem server offers {len(tools.tools)} tools:")
        for tool in tools.tools:
            first_line = (tool.description or "").strip().splitlines()[0]
            print(f"  - {tool.name}: {first_line[:90]}")

        try:
            resources = await session.list_resources()
            print(f"\nResources: {len(resources.resources)}")
            for resource in resources.resources:
                print(f"  - {resource.uri} ({resource.name})")
        except Exception as error:  # server may not support resources
            print(f"\nResources: not supported by this server ({error})")

# %%
# =============================================================================
# STEP 3: Load MCP Tools into LangChain
# Convert the MCP tools to LangChain tools, keep only the read-only ones, and
# call one tool directly (no LLM) to prove it is accessible.
# =============================================================================

# The filesystem server also offers write tools (write_file, edit_file, ...).
# The agent only needs to read, so everything else is filtered out.
READ_ONLY_TOOLS = {"list_directory", "read_text_file", "search_files"}


async def load_tools(client: MultiServerMCPClient) -> list[BaseTool]:
    """Convert MCP tools to LangChain tools and keep the read-only ones."""
    step_header("STEP 3: Load MCP Tools into LangChain")
    all_tools = await client.get_tools(server_name="filesystem")
    tools = [tool for tool in all_tools if tool.name in READ_ONLY_TOOLS]
    print(f"Loaded {len(all_tools)} LangChain tools; kept {len(tools)} read-only:")
    for tool in tools:
        print(f"  - {tool.name} ({type(tool).__name__}), args: {list(tool.args)}")
    return tools


async def verify_tools(tools: list[BaseTool]) -> None:
    """Call one tool directly (no LLM) to prove it is accessible."""
    list_dir = next(tool for tool in tools if tool.name == "list_directory")
    result = await list_dir.ainvoke({"path": str(DOCS_DIR)})
    print(f"\nDirect call list_directory({DOCS_DIR.name}/) returned:\n{redact(result)}")

# %%
# =============================================================================
# STEP 4: Create Agent with MCP Tools
# Build an agent with ChatOpenAI + the MCP tools, ask one question that needs
# a specific file, and print every tool call, raw result, and the final answer.
# =============================================================================

# Small model, temperature 0 so repeated runs give comparable traces.
MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

SYSTEM_PROMPT = f"""You are a document assistant for a consulting team.
You can only see the client documents in this folder: {DOCS_DIR}
Tools (from an MCP filesystem server):
- list_directory: list the files in a folder.
- search_files: find files by NAME pattern (it does not search inside files).
- read_text_file: read a file's full text.

Rules:
- Answer only from text you read with read_text_file. Do not use outside knowledge.
- Name the file(s) your answer comes from.
- If the documents do not contain the answer, say so plainly."""

QUESTION = "What discount did Northwind agree for unsold items, and from what time?"


def build_agent(tools: list[BaseTool], system_prompt: str = SYSTEM_PROMPT):
    """Create a LangChain agent that can call the MCP tools."""
    llm = ChatOpenAI(model=MODEL, temperature=0)
    return create_agent(llm, tools, system_prompt=system_prompt)


def print_trace(messages: list) -> None:
    """Print every tool call, its raw MCP result, and the final answer."""
    for message in messages:
        if isinstance(message, AIMessage) and message.tool_calls:
            for call in message.tool_calls:
                print(f"\n[tool call] {call['name']}({redact(call['args'])})")
        elif isinstance(message, ToolMessage):
            print(f"[tool result: {message.name}]\n{redact(message.content)}")
        elif isinstance(message, AIMessage):
            print(f"\n[final answer]\n{redact(message.content)}")


async def ask(agent, question: str, title: str) -> list:
    """Run one question through the agent, show the evidence, return the messages."""
    step_header(title)
    print(f"Question: {question}  (model: {MODEL})")
    result = await agent.ainvoke({"messages": [{"role": "user", "content": question}]})
    print_trace(result["messages"])
    return result["messages"]

# %%
# =============================================================================
# STEP 5: Access MCP Resources
# List the resources on our own "context" server, read the engagement brief,
# and add it to the agent's system prompt as background context.
# =============================================================================

RESOURCE_URI = "context://engagement-brief"

RESOURCE_QUESTION = "What is this engagement's codename, and who approves a rollout?"


async def list_resources(client: MultiServerMCPClient) -> None:
    """List resources with the raw MCP session (the adapter has no list method)."""
    step_header("STEP 5: Access MCP Resources")
    async with client.session("context") as session:
        resources = await session.list_resources()
        print(f"The context server offers {len(resources.resources)} resource(s):")
        for resource in resources.resources:
            print(f"  - {resource.uri} ({resource.name}): {resource.description}")


async def read_resource(client: MultiServerMCPClient) -> str:
    """Read one resource through the adapter; it comes back as a LangChain Blob."""
    blobs = await client.get_resources(server_name="context", uris=RESOURCE_URI)
    text = blobs[0].as_string()
    print(f"\nRead {RESOURCE_URI} ({blobs[0].mimetype}):\n{text}")
    return text


def prompt_with_resource(brief: str) -> str:
    """Add the resource text to the Step 4 prompt as background context."""
    return f"""{SYSTEM_PROMPT}

Background context (MCP resource {RESOURCE_URI}); you may answer from it
without calling tools, and name it as the source:
{brief}"""

# %%
# =============================================================================
# STEP 6: Build a Complete MCP-Enabled Agent
# One agent with both servers: filesystem tools + the engagement-brief resource.
# Test it with real-world questions, including one the documents cannot answer.
# =============================================================================

SCENARIOS = [
    # Needs BOTH servers: codename from the resource, review date from a file.
    "Write a one-line status update for the partner with the codename and the pilot review date.",
    # Needs a tool call (list_directory) to answer from evidence.
    "What client files do we have?",
    # Plausible but unsupported: the docs only give the 6% target, not a result.
    # The agent should say the result is not in the documents, not invent one.
    "What waste percentage did the Riverside pilot achieve?",
]


async def run_scenarios(agent) -> None:
    """Run each real-world question through the complete agent."""
    for number, question in enumerate(SCENARIOS, start=1):
        await ask(agent, question, f"STEP 6: Scenario {number}")

# %%
# =============================================================================
# MAIN: run the steps in order
# =============================================================================

async def main() -> None:
    # Step 1
    check_environment()

    # Step 2
    client = build_client()
    await test_connection(client)

    # Step 3
    tools = await load_tools(client)
    await verify_tools(tools)

    # Step 4
    agent = build_agent(tools)
    await ask(agent, QUESTION, "STEP 4: Create Agent with MCP Tools")

    # Step 5
    await list_resources(client)
    brief = await read_resource(client)
    agent = build_agent(tools, prompt_with_resource(brief))
    await ask(agent, RESOURCE_QUESTION, "STEP 5: Agent answer using the resource")

    # Step 6 (same agent: filesystem tools + resource context)
    await run_scenarios(agent)

    # Step 8 lives in step8_document_analysis.py


if __name__ == "__main__":
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        asyncio.run(main())  # normal script: python mcp_langchain.py
    else:
        # Interactive Window / Jupyter already runs an event loop, so
        # asyncio.run() would fail. Run this in a new cell instead:
        print("Interactive mode: run `await main()` in a new cell.")
