"""MCP resource server for Step 5."""

from mcp.server.fastmcp import FastMCP


# ============================================================
# MCP RESOURCE SERVER
# ============================================================
# This server provides read-only background information.
mcp = FastMCP("Demo Resource Server")


# ============================================================
# RESOURCE: Demo instructions
# ============================================================
@mcp.resource("demo://instructions")
def instructions() -> str:
    """Instructions used as background context by the agent."""
    return (
        "This lab teaches Model Context Protocol (MCP). It demonstrates "
        "connecting clients to servers, loading tools and read-only resources, "
        "and using them in a LangChain agent."
    )


if __name__ == "__main__":
    # Use stdio so the Python client can start and communicate with this server.
    mcp.run(transport="stdio")
