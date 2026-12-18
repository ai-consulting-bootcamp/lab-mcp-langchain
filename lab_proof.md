# MCP LangChain Lab Proof

## Entry Point

Run the complete lab with:

```powershell
python lab-mcp-langchain/mcp_langchain.py
```

The OpenAI API key is loaded from a local `.env` file and is not included in this submission.

## What This Lab Demonstrates

- Connecting to an MCP filesystem server.
- Connecting to a local MCP resource server.
- Loading MCP tools into LangChain.
- Loading read-only MCP resource content.
- Creating a LangChain agent with MCP tools.
- Passing resource content into the agent prompt.
- Testing multiple real-world questions.
- Printing evidence that connects tool output to agent answers.

## MCP Servers

### Filesystem server

Provides 18 LangChain tools, including:

- `list_directory`
- `read_file`
- `search_files`
- `get_file_info`
- `list_allowed_directories`

### Demo resource server

Provides the read-only resource:

```text
demo://instructions
```

Resource content explains that the lab demonstrates Model Context Protocol, MCP tools, MCP resources, and LangChain agents.

## Verification Evidence

The program prints evidence in this format:

```text
Verification evidence:
Tool used: list_directory
Tool output: ...
Agent response: ...
```

This allows a reviewer to trace an agent answer back to MCP tool output.

## Test Scenarios

The agent tests:

1. Listing files in the allowed shared directory.
2. Explaining the lab using the MCP resource context.
3. Handling a missing file request accurately.

## Security Note

API keys, tokens, and `.env` files must not be submitted.
