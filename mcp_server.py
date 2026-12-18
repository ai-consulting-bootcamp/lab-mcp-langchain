from pathlib import Path
from fastmcp import FastMCP

mcp = FastMCP("GreenSpring project")
project_file = Path(__file__).parent / "data" / "project_note.txt"


@mcp.tool()
def read_project_note() -> str:
    """Read the fictional GreenSpring project facts."""
    return project_file.read_text(encoding="utf-8")


@mcp.resource("project://greenspring/note")
def project_note() -> str:
    """Provide the fictional project note as context."""
    return project_file.read_text(encoding="utf-8")


if __name__ == "__main__":
    mcp.run()
