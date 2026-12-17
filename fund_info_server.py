"""
fund_info_server.py – our own small MCP server (used in Step 5 and 6)
=====================================================================

Why a second server?
    The official filesystem server only offers TOOLS. When we asked it for
    resources (Step 2), it answered "Method not found". To show how an agent
    can use MCP RESOURCES, we build a tiny server that offers some.

What is a resource?
    Read-only data that the server exposes under a URI (like a web address),
    e.g. "fund://glossary". The client can list and read resources and put
    them into the agent's context - no tool call by the LLM is needed.

How it runs:
    We never start this file by hand. mcp_langchain.py starts it as a child
    process ("stdio" transport), exactly like the filesystem server.
"""

from mcp.server.fastmcp import FastMCP

# FastMCP creates an MCP server. The name is shown to clients.
mcp = FastMCP("fund-info")


# @mcp.resource(...) registers a function as a resource.
# The URI is the "address" of the resource, the docstring becomes its
# description and the return value is the content the client receives.
@mcp.resource("fund://glossary", mime_type="text/markdown")
def fee_glossary() -> str:
    """Glossary that explains fund fee terms (TER vs. management fee)."""
    return """# Fee glossary (Alpenblick Capital, fictional)

- TER (Total Expense Ratio) / ongoing charges: the TOTAL yearly cost of a
  fund as a percentage of its value. It already INCLUDES the management fee
  and other running costs (e.g. custody, administration).
- Management fee: only the part of the costs paid to the fund manager.
  It is always LOWER than or equal to the TER - never the same thing.
- Front-end load: one-off fee when buying fund shares.

Rule for answers: if a user asks about "costs" or "ongoing charges",
report the TER, not the management fee.
"""


@mcp.resource("fund://disclaimer", mime_type="text/plain")
def disclaimer() -> str:
    """Legal disclaimer that must be added to every answer about the fund."""
    return (
        "Disclaimer: All data refers to a fictional fund and is for "
        "educational purposes only. This is not investment advice."
    )


if __name__ == "__main__":
    # transport="stdio": talk to the client through standard input/output
    mcp.run(transport="stdio")
