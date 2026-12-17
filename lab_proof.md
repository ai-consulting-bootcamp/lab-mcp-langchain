# Lab Proof: Using MCP in LangChain

## 1. Overview & Workflow
This lab connects a Python LangChain agent (`mcp_langchain.py`) to a local filesystem MCP server (`@modelcontextprotocol/server-filesystem`) over `stdio` using `MultiServerMCPClient` from `langchain_mcp_adapters`.

### Setup & Execution Flow
1. Load environment variables via `python-dotenv` (`load_dotenv()`) and verify `OPENAI_API_KEY` is present in memory without printing secrets.
2. Initialize `MultiServerMCPClient` with a local `stdio` filesystem server scoped to the current lab directory (`.`).
3. Load available tools (`await client.get_tools()`) and check exposed resources (`await client.get_resources("filesystem")`).
4. Create a LangChain agent (`create_agent`) backed by `ChatOpenAI` and a system prompt instructing the model to use the provided filesystem tools rather than guessing.
5. Invoke the agent on a concrete directory query and print the query, tool call/result trace, and final output.

### Code (`mcp_langchain.py`)
```python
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
    resources = await client.get_resources("filesystem")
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
```

## 2. Resource Check
Calling `await client.get_resources("filesystem")` returned:

```text
Loaded resources: []
```

This confirms `@modelcontextprotocol/server-filesystem` exposes filesystem tools rather than static MCP resources, so runtime grounding in this workflow relies on tool invocations rather than preloaded resources.

## 3. Query & Tool Trace Evidence

### Query
```text
List the files in the current directory and tell me if mcp_langchain.py is there.
```

### Tool Call & Tool Output Trace
```text
[ai] tool_calls: [{'name': 'list_directory', 'args': {'path': '.'}, 'id': 'call_YQHHnrYjost3LRKVEaUVuPuj', 'type': 'tool_call'}]
[tool:list_directory] [{'type': 'text', 'text': '[FILE] .env\n[DIR] .git\n[FILE] .gitignore\n[DIR] .vscode\n[FILE] README.md\n[FILE] instructions.md\n[FILE] mcp_langchain.py\n[FILE] rubric.md', 'id': 'lc_b7775423-2402-438d-8ffb-da0efb82cdf1'}]
```

## 4. Final Output
```text
The current directory contains the following files:

- .env
- .gitignore
- README.md
- instructions.md
- mcp_langchain.py
- rubric.md

Yes, the file **mcp_langchain.py** is present in the directory.
```

## 5. Grounding Limitation & Failure Mode
* **Selective omission from tool output:** Although `list_directory` returned both `[DIR] .git` and `[DIR] .vscode` in the tool result, the model's bulleted response only listed the `[FILE]` entries and omitted the two directories (while still correctly answering that `mcp_langchain.py` is present). Even with grounded tool output in context, an LLM can filter or summarize items selectively unless explicitly instructed to include both files and directories.
* **Directory scope boundary:** The filesystem server restricts access to the allowed directory passed on startup (`.`), so files outside that directory cannot be inspected unless explicitly permitted.

## 6. Security & Hygiene Check
* API keys are loaded from environment variables via `load_dotenv()` and never printed or hardcoded in `mcp_langchain.py` or `lab_proof.md`.
* `.env` is kept out of version control via `.gitignore` (only the filename `.env` appears in the directory listing above, with no secret values).
