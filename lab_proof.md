# Lab Proof — Using MCP in LangChain

## 1. Objective

The objective of this lab was to connect an MCP server to LangChain, load its tools, and use them through a LangChain agent.

## 2. Code and Workflow

The implementation is available in [`mcp_langchain.py`](./mcp_langchain.py).

The workflow:
1. Connected to the local filesystem MCP server.
2. Loaded 18 MCP tools into LangChain.
3. Checked for available MCP resources.
4. Created a LangChain agent using `gpt-4o-mini`.
5. Tested the agent with filesystem queries.
6. Used the agent to list and read files.

## 3. Test Query and Input

The agent was tested with the following queries:

**Query 1:**
> List all files in this directory: WEEK_9/LAB_Using_MCP_in_LangChain

**Query 2:**
> Use the filesystem tools to read mcp_langchain.py from the same directory and summarise what the code does.

## 4. Retrieved Evidence

The MCP server successfully connected and provided the following evidence:

- 18 MCP tools were loaded as LangChain tools.
- The filesystem tool listed `mcp_langchain.py` in the lab directory.
- The agent successfully read the Python file and summarised its implementation.
- No MCP resources were exposed by the filesystem server.

## 5. Final Output

Both test scenarios completed successfully.

The agent identified the Python file in the directory and described its code, including the imports, environment configuration, MCP client, tools and resources, language model, and agent setup.

The final terminal output confirmed:

`ALL TEST SCENARIOS COMPLETED.`

## 6. Failure or Limitation

The filesystem MCP server did not expose any MCP resources. The resource check returned zero resources.

This was a limitation of the selected MCP server, not a connection failure. The filesystem tools were still available and worked successfully.

## 7. Conclusion

This lab demonstrated how MCP tools can be integrated into LangChain and used by an agent to interact with a local filesystem.

MCP provides a standardised way to connect tools to an agent, while LangChain provides the framework for using those tools in an agent workflow.