"""
Lab: Using MCP in LangChain
===========================

Goal of this script:
    Build a LangChain agent that gets its tools from MCP servers
    (Model Context Protocol) and prove that its answer is grounded
    in real tool output.

The script is built step by step, following instructions.md:
    Step 1: Setup and installation
    Step 2: Connect to an MCP server (official filesystem server)
    Step 3: Load MCP tools into LangChain (read-only allowlist)
    Step 4: Create an agent with MCP tools
    Step 5: Access MCP resources (own server: fund_info_server.py)
    Step 6: Complete MCP-enabled agent (2 servers, tools + resources,
            disclaimer guardrail, 3 test scenarios)

Run it with:
    python mcp_langchain.py            # run all steps
    python mcp_langchain.py --step 6   # run only step 1 + step 6
"""

# ---------------------------------------------------------------------------
# Imports
# ---------------------------------------------------------------------------
import os                       # read environment variables
import sys                      # sys.executable = path of the current Python
import argparse                 # read the optional --step argument
import asyncio                  # MCP clients are async, so we need an event loop
from pathlib import Path        # build absolute file paths in a safe way
from dotenv import load_dotenv  # reads key=value pairs from the .env file

# MultiServerMCPClient manages one or more MCP server connections for us.
from langchain_mcp_adapters.client import MultiServerMCPClient

# LangChain building blocks for the agent (Step 4)
from langchain_openai import ChatOpenAI          # the LLM ("brain" of the agent)
from langchain.agents import create_agent        # builds a tool-calling agent loop
from langchain_core.messages import AIMessage, ToolMessage  # used to print the trace


# ---------------------------------------------------------------------------
# Step 1: Setup and installation
# ---------------------------------------------------------------------------
def check_setup() -> None:
    """Load the .env file and verify that the OpenAI API key is available.

    We never print the full key (it is a secret). We only show the first
    few characters so we can see that the *right* key was loaded.
    """
    # load_dotenv() looks for a file called ".env" in the current folder
    # and puts its values into os.environ.
    load_dotenv()

    api_key = os.getenv("OPENAI_API_KEY")

    # Fail early with a clear message instead of a confusing error later
    # when the first LLM call happens.
    if not api_key:
        raise RuntimeError(
            "OPENAI_API_KEY not found. Create a .env file in this folder "
            "with the line: OPENAI_API_KEY=sk-..."
        )

    print(f"API key loaded ✅  (starts with: {api_key[:7]}...)")


# ---------------------------------------------------------------------------
# Step 2: Connect to an MCP server
# ---------------------------------------------------------------------------
# The folder the filesystem server is allowed to see. The server only gets
# access to THIS folder (and its subfolders), nothing else on the computer.
# The server needs an absolute path, so we build it from this file's location.
BASE_DIR = Path(__file__).parent.resolve()
DOCS_DIR = BASE_DIR / "docs"

# Server configuration for MultiServerMCPClient.
# Each key ("filesystem") is a name we choose for the server.
#   - "transport": "stdio" means: start the server as a local child process
#     and talk to it through its standard input/output.
#   - "command" + "args" is the terminal command that starts the server.
#     "npx -y" downloads the official filesystem server from npm (if needed)
#     and runs it. The last argument is the folder it may access.
MCP_SERVERS = {
    "filesystem": {
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-filesystem", str(DOCS_DIR)],
    },
    # Added in Step 5: our own server that offers RESOURCES.
    # sys.executable makes sure it runs with the same Python (.venv) as this
    # script, so the "mcp" package is available.
    "fund_info": {
        "transport": "stdio",
        "command": sys.executable,
        "args": [str(BASE_DIR / "fund_info_server.py")],
    },
}


def create_mcp_client() -> MultiServerMCPClient:
    """Create the MCP client. This does NOT start a server yet.

    The servers are started later, whenever we open a session or load tools.
    """
    return MultiServerMCPClient(MCP_SERVERS)


async def test_connection(client: MultiServerMCPClient, server_name: str) -> None:
    """Open a raw MCP session and list what the server offers.

    We use the low-level MCP session here on purpose: it shows the server's
    tools and resources exactly as MCP describes them, before LangChain
    converts anything (that happens in Step 3).
    """
    # client.session(...) starts the server process, performs the MCP
    # handshake ("initialize") and closes everything again at the end
    # of the "async with" block.
    async with client.session(server_name) as session:

        # --- Tools: actions the server can perform -----------------------
        tools_result = await session.list_tools()
        print(f"Connected to MCP server '{server_name}' ✅")
        print(f"Tools offered: {len(tools_result.tools)}")
        for tool in tools_result.tools:
            # Only show the first line of each description to keep it short.
            first_line = (tool.description or "").strip().splitlines()[0]
            print(f"  - {tool.name}: {first_line[:90]}")

        # --- Resources: read-only data the server can provide ------------
        # Not every server supports resources. If it does not, the server
        # answers with an error, so we catch it instead of crashing.
        try:
            resources_result = await session.list_resources()
            print(f"Resources offered: {len(resources_result.resources)}")
            for resource in resources_result.resources:
                print(f"  - {resource.uri}  ({resource.name})")
        except Exception as error:
            print(f"Resources: not supported by this server ({error})")


# ---------------------------------------------------------------------------
# Step 3: Load MCP tools into LangChain
# ---------------------------------------------------------------------------
# The filesystem server offers 14 tools, including write_file, edit_file and
# move_file. Our agent should only READ documents, never change them.
# So we keep an explicit allowlist of read-only tools (least privilege).
READ_ONLY_TOOLS = {
    "list_allowed_directories",  # which folder may be accessed?
    "list_directory",            # which files are in a folder?
    "search_files",              # find files by name pattern
    "read_text_file",            # read one file
    "read_multiple_files",       # read several files at once
}


async def load_langchain_tools(client: MultiServerMCPClient, server_name: str):
    """Load the server's MCP tools as LangChain tools and keep only safe ones.

    Note: instructions.md mentions get_langchain_tools(). In the installed
    version of langchain-mcp-adapters (0.3.2) that method no longer exists;
    the current method is get_tools().
    """
    # get_tools() connects to the server, asks for its tool list and converts
    # every MCP tool into a LangChain StructuredTool automatically
    # (name, description and input schema are taken over from MCP).
    all_tools = await client.get_tools(server_name=server_name)

    # Keep only the read-only tools from our allowlist.
    tools = [tool for tool in all_tools if tool.name in READ_ONLY_TOOLS]

    print(f"Converted {len(all_tools)} MCP tools to LangChain tools")
    print(f"Kept {len(tools)} read-only tools for the agent:")
    for tool in tools:
        # tool.args shows the input parameters LangChain will pass to MCP
        print(f"  - {tool.name} ({type(tool).__name__}), args: {list(tool.args)}")
    return tools


async def verify_tool(tools) -> None:
    """Call one tool directly (no LLM involved) to prove the tools work.

    This is our first piece of evidence: real output from the MCP server.
    """
    list_dir = next(tool for tool in tools if tool.name == "list_directory")
    result = await list_dir.ainvoke({"path": str(DOCS_DIR)})
    print("\nDirect tool call: list_directory(docs/)")
    print(result)


# ---------------------------------------------------------------------------
# Step 4: Create an agent with MCP tools
# ---------------------------------------------------------------------------
MODEL_NAME = "gpt-4o-mini"  # small, cheap OpenAI model that supports tool calling

# The system prompt tells the LLM what the MCP tools can do and how it must
# behave. The grounding rules are important: the agent must read the files
# before answering and name its sources, so a reviewer can check the answer.
SYSTEM_PROMPT = f"""You are a document assistant for a (fictional) fund company.

You can access a folder of documents through MCP filesystem tools:
- list_directory: list all files in a folder
- search_files: find files by NAME pattern. It does NOT search inside the
  files, so a topic or company name will usually not match any file name.
- read_text_file / read_multiple_files: read file contents
The documents are stored in this folder: {DOCS_DIR}

Rules:
1. Always use the tools to read the relevant files BEFORE answering.
   Never answer from your own general knowledge.
2. If you are not sure which file contains the answer, call list_directory
   first and then read the candidate files with read_multiple_files.
3. Only state facts that appear in the files you read.
4. After each fact, name the source file in brackets, e.g. [fund_factsheet.md].
5. Never answer "Not found in the documents." unless you have actually READ
   the files and they do not contain the answer.
"""
# Prompt history: version 1 did not explain that search_files only matches
# file names. In run 1 the agent searched for "*Alpenblick*", found nothing,
# read zero files and wrongly answered "Not found" (see runs/ folder).
# Version 2 (above) adds rule 2, rule 5 and the search_files warning.


def create_mcp_agent(tools, extra_context: str = ""):
    """Combine the LLM, the MCP tools and the system prompt into an agent.

    extra_context (Step 5): background text from MCP resources that is
    appended to the system prompt.

    create_agent() builds the classic agent loop:
      LLM thinks -> calls a tool -> reads the result -> thinks again
      -> ... -> final answer (when no more tools are needed).
    """
    # temperature=0 makes the answers as deterministic as possible,
    # which helps when we want to reproduce a run for the proof.
    llm = ChatOpenAI(model=MODEL_NAME, temperature=0)
    return create_agent(model=llm, tools=tools,
                        system_prompt=SYSTEM_PROMPT + extra_context)


def print_trace(messages) -> None:
    """Print every step of the agent run: tool calls, tool results, answer.

    This trace is the evidence for lab_proof.md: it shows which MCP tool
    was called with which arguments and what the server returned.
    """
    for message in messages:
        if isinstance(message, AIMessage) and message.tool_calls:
            # The LLM decided to call one or more tools
            for call in message.tool_calls:
                print(f"🔧 TOOL CALL   -> {call['name']}({call['args']})")
        elif isinstance(message, ToolMessage):
            # The raw result that came back from the MCP server
            # (MCP returns a list of content blocks, we only show the text)
            content = message.content
            if isinstance(content, list):
                content = " ".join(block.get("text", "") for block in content
                                   if isinstance(block, dict))
            # Print the FULL result (indented), not a short preview.
            # Run 3 showed that a 300-character preview cut off exactly the
            # lines with the numbers, so the evidence was not visible.
            print(f"📄 TOOL RESULT <- {message.name}:")
            for line in content.splitlines():
                print(f"      | {line}")
        elif isinstance(message, AIMessage):
            # An AI message without tool calls is the final answer
            print(f"\n✅ FINAL ANSWER:\n{message.content}")


async def ask_agent(agent, question: str) -> str:
    """Send one question to the agent, print the full trace and return the answer."""
    print(f"❓ QUESTION: {question}\n")
    # ainvoke() runs the whole agent loop until the final answer.
    # The input is a list of chat messages; we only send one user message.
    result = await agent.ainvoke({"messages": [{"role": "user", "content": question}]})
    print_trace(result["messages"])
    # The last message in the list is always the agent's final answer.
    return result["messages"][-1].content


# ---------------------------------------------------------------------------
# Step 5: Access MCP resources
# ---------------------------------------------------------------------------
async def list_resources(client: MultiServerMCPClient, server_name: str) -> None:
    """Show which resources the server offers (raw MCP view)."""
    async with client.session(server_name) as session:
        result = await session.list_resources()
        print(f"Resources offered by '{server_name}': {len(result.resources)}")
        for resource in result.resources:
            print(f"  - {resource.uri}: {resource.description}")


async def load_resource_context(client: MultiServerMCPClient, server_name: str):
    """Read all resources and turn them into one text block for the prompt.

    client.get_resources() reads every resource and converts it into a
    LangChain Blob (raw data + metadata). blob.metadata["uri"] tells us
    where the content came from, so the agent can cite it.

    Returns:
        context:   text block that is appended to the system prompt
        resources: dict {uri: text}, used later by the guardrail
    """
    blobs = await client.get_resources(server_name=server_name)

    context = "\n\nBackground knowledge from MCP resources " \
              "(cite them as [resource: <uri>] when you use them):\n"
    resources = {}
    for blob in blobs:
        # The URI arrives as a URL object, not as a plain string.
        # str() converts it, so we can use it as a normal dictionary key.
        uri = str(blob.metadata["uri"])
        text = blob.as_string()  # resources arrive as raw data -> make it text
        resources[uri] = text
        context += f"\n--- {uri} ---\n{text}\n"

        # Resources never show up in the agent trace (the LLM does not call
        # a tool to get them). So we print exactly what was injected into
        # the prompt - otherwise this evidence would be invisible.
        print(f"📌 RESOURCE INJECTED INTO PROMPT: {uri} ({len(text)} characters)")
        for line in text.strip().splitlines():
            print(f"      | {line}")
    return context, resources


# Guardrail (optional stretch in instructions.md): the disclaimer resource
# says it must be part of every answer. Run 3 showed that the LLM can simply
# ignore this instruction. So we check it in CODE after the answer instead
# of trusting the prompt.
DISCLAIMER_KEY_PHRASE = "not investment advice"


def apply_disclaimer_guardrail(answer: str, disclaimer: str) -> str:
    """Make sure the final answer contains the disclaimer.

    If the LLM forgot it, the code appends it and reports that the
    guardrail had to step in (so the failure stays visible in the trace).
    """
    if DISCLAIMER_KEY_PHRASE in answer.lower():
        print("🛡️ GUARDRAIL: disclaimer present ✅")
        return answer
    print("🛡️ GUARDRAIL: ⚠️ disclaimer missing in LLM answer - added by code")
    return f"{answer}\n\n{disclaimer}"


# ---------------------------------------------------------------------------
# Step 6: Build a complete MCP-enabled agent
# ---------------------------------------------------------------------------
# Real-world test scenarios. Each one checks a different behaviour.
TEST_SCENARIOS = [
    (
        "Single file lookup",
        "When was the Alpenblick Global Equity Fund launched, and what is its risk class?",
    ),
    (
        "Combine two files",
        "Which team member focuses on healthcare, and which healthcare company "
        "is among the fund's top 3 holdings?",
    ),
    (
        "Answer NOT in the documents (hallucination test)",
        "What was the fund's performance in 2025?",
    ),
]


async def build_complete_agent(client: MultiServerMCPClient):
    """Put everything together: tools from server 1 + resources from server 2.

    - filesystem server -> TOOLS (read-only allowlist from Step 3)
    - fund_info server  -> RESOURCES (glossary + disclaimer, Step 5)
    """
    tools = await load_langchain_tools(client, "filesystem")
    resource_context, resources = await load_resource_context(client, "fund_info")
    agent = create_mcp_agent(tools, extra_context=resource_context)
    return agent, resources


async def run_complete_agent(client: MultiServerMCPClient) -> None:
    """Run all test scenarios through the complete agent + guardrail."""
    agent, resources = await build_complete_agent(client)

    for number, (label, question) in enumerate(TEST_SCENARIOS, start=1):
        print(f"\n----- Scenario {number}: {label} -----")
        answer = await ask_agent(agent, question)
        final_answer = apply_disclaimer_guardrail(answer, resources["fund://disclaimer"])
        print(f"\n📤 ANSWER AFTER GUARDRAIL:\n{final_answer}")

    # About "disconnecting" (instructions.md, Step 6):
    # In langchain-mcp-adapters 0.3.x, MultiServerMCPClient keeps no open
    # connection. Every get_tools() / get_resources() / tool call starts the
    # server process and closes it again afterwards (that is why the log line
    # "Secure MCP Filesystem Server running on stdio" appears so often).
    # So there is nothing left to disconnect at the end - the servers are
    # already shut down.
    print("\nAll MCP server processes are closed automatically after each call ✅")


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------
def parse_args():
    """Optional --step argument, so we don't have to rerun every step."""
    parser = argparse.ArgumentParser(description="MCP + LangChain lab")
    parser.add_argument("--step", type=int, choices=[2, 3, 4, 5, 6],
                        help="run only step 1 and this step (default: all)")
    return parser.parse_args()


async def main() -> None:
    """Run all lab steps in order (or only one step with --step N)."""
    step = parse_args().step

    def should_run(n: int) -> bool:
        # No --step given -> run everything
        return step is None or step == n

    print("=== Step 1: Setup ===")
    check_setup()
    client = create_mcp_client()

    if should_run(2):
        print("\n=== Step 2: Connect to MCP server ===")
        print(f"Docs folder shared with the server: {DOCS_DIR}")
        await test_connection(client, "filesystem")

    # Steps 3, 4 and 5 all need the LangChain tools
    tools = None
    if should_run(3) or should_run(4) or should_run(5):
        print("\n=== Step 3: Load MCP tools into LangChain ===")
        tools = await load_langchain_tools(client, "filesystem")
        if should_run(3):
            await verify_tool(tools)

    if should_run(4):
        print("\n=== Step 4: Create agent with MCP tools ===")
        agent = create_mcp_agent(tools)
        # This question needs TWO different files, so we can see whether the
        # agent really looks up both facts instead of guessing.
        await ask_agent(
            agent,
            "What are the ongoing charges (TER) of the Alpenblick Global Equity Fund, "
            "and who is its lead portfolio manager?",
        )

    if should_run(5):
        print("\n=== Step 5: Access MCP resources ===")
        await list_resources(client, "fund_info")
        resource_context, resources = await load_resource_context(client, "fund_info")
        # Same filesystem tools as before, but now with the resources as
        # background knowledge in the system prompt.
        agent_with_context = create_mcp_agent(tools, extra_context=resource_context)
        # A question that NEEDS the glossary: without it, the agent could mix up
        # the TER (0.85%) and the management fee (0.70%).
        answer = await ask_agent(
            agent_with_context,
            "What does an investor pay per year in the Alpenblick Global Equity Fund, "
            "and how much of that goes to the fund manager?",
        )
        # Check the answer in code, not only via the prompt
        final_answer = apply_disclaimer_guardrail(answer, resources["fund://disclaimer"])
        print(f"\n📤 ANSWER AFTER GUARDRAIL:\n{final_answer}")

    if should_run(6):
        print("\n=== Step 6: Complete MCP-enabled agent ===")
        await run_complete_agent(client)


if __name__ == "__main__":
    # asyncio.run() starts the event loop and runs our async main() function.
    # All MCP calls are async, so the whole program runs inside this loop.
    asyncio.run(main())
