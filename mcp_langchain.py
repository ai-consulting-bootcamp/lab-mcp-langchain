import asyncio
import os
from dotenv import load_dotenv
from langchain_mcp_adapters.client import MultiServerMCPClient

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
    print("Loaded tools:", [tool.name for tool in tools])


if __name__ == "__main__":
    asyncio.run(main())
