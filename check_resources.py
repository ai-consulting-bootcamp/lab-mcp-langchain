import asyncio
from pathlib import Path

from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.resources import load_mcp_resources

DOCS_DIR = Path(__file__).parent / "docs"

client = MultiServerMCPClient(
    {
        "filesystem": {
            "command": "npx",
            "args": ["-y", "@modelcontextprotocol/server-filesystem", str(DOCS_DIR)],
            "transport": "stdio",
        },
        "everything": {
            "command": "npx",
            "args": ["-y", "@modelcontextprotocol/server-everything"],
            "transport": "stdio",
        },
    }
)


async def check_server(name):
    print("\n" + "=" * 70)
    print("SERVER:", name)
    async with client.session(name) as session:
        try:
            listing = await session.list_resources()
        except Exception as error:
            print("No resources offered:", error)
            return

        print("Resources offered:", len(listing.resources))
        for resource in listing.resources[:5]:
            print("-", resource.uri, "|", resource.name)

        if listing.resources:
            first_uri = str(listing.resources[0].uri)
            blobs = await load_mcp_resources(session, uris=first_uri)
            print("Content of", first_uri, ":")
            print(str(blobs[0].as_string())[:300])


async def main():
    await check_server("filesystem")
    await check_server("everything")


asyncio.run(main())
