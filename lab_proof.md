# Lab Proof: Using MCP in LangChain

## Entry Point & Supporting Files
- **Agent Script:** [`mcp_langchain.py`](./mcp_langchain.py)
- **Lab Instructions:** [`instructions.md`](./instructions.md)
- **Grading Rubric:** [`rubric.md`](./rubric.md)
- **Repository README:** [`README.md`](./README.md)

## Workflow & Code Summary
[`mcp_langchain.py`](./mcp_langchain.py) loads environment variables via `load_dotenv()`, connects to a local filesystem MCP server (`@modelcontextprotocol/server-filesystem`) over `stdio` using `MultiServerMCPClient` scoped to `.`, loads MCP tools (`client.get_tools()`) and checks resources (`client.get_resources("filesystem")`, returning `[]`), and runs a LangChain `ChatOpenAI` agent (`create_agent`) with a capability-aware system prompt and clean async teardown.

## Sample Run Evidence

### Input Query
```text
List the files in the current directory and tell me if mcp_langchain.py is there.
```

### Tool Call & Tool Output Trace
```text
[ai] tool_calls: [{'name': 'list_directory', 'args': {'path': '.'}, 'id': 'call_YQHHnrYjost3LRKVEaUVuPuj', 'type': 'tool_call'}]
[tool:list_directory] [{'type': 'text', 'text': '[FILE] .env\n[DIR] .git\n[FILE] .gitignore\n[DIR] .vscode\n[FILE] README.md\n[FILE] instructions.md\n[FILE] lab_proof.md\n[FILE] mcp_langchain.py\n[FILE] rubric.md', 'id': 'lc_b7775423-2402-438d-8ffb-da0efb82cdf1'}]
```

### Final Output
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

## Observed Limitation
- **Selective omission in final output:** Although `list_directory` returned `[DIR] .git` and `[DIR] .vscode` in the tool output, the final bulleted list omitted both directories (while still accurately confirming `mcp_langchain.py` was present). Even when grounded tool output is returned, the model can selectively omit items unless instructed to include every entry.

## Hygiene & Security Check
- `.env` is ignored via `.gitignore`, and no API keys or secret values are stored or printed in `mcp_langchain.py` or `lab_proof.md`.
