"""
#LAB | Using MCP in LangChain: a tiny MCP server that offers one resource.

The filesystem server offers tools but no resources, so this server provides
read-only background context for the agent (Step 5).

It is started by the client in mcp_langchain.py over stdio; you do not need
to run it yourself. To inspect it on its own:
    npx @modelcontextprotocol/inspector python resource_server.py
"""

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("engagement-context")


@mcp.resource(
    "context://engagement-brief",
    name="engagement_brief",
    description="Team conventions for the Northwind engagement (fictional).",
    mime_type="text/markdown",
)
def engagement_brief() -> str:
    """Background the agent should know before answering any question."""
    return """# Engagement brief (fictional)

- Engagement codename: NW-26. Use the codename in written answers.
- Engagement partner: M. Costa. Only the partner approves a rollout decision.
- Reporting rule: always give times in 24-hour format and percentages as numbers.
- Client documents live in the docs/ folder (filesystem MCP server).
"""


if __name__ == "__main__":
    mcp.run()  # stdio transport by default
