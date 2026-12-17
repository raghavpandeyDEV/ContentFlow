"""MCP search tool, same pattern as mathserver.py (FastMCP over stdio)."""
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv(Path(__file__).parent / ".env")  # the server process loads its own keys
mcp = FastMCP("Search")


@mcp.tool()
def search_web(query: str) -> str:
    """Search the web. Returns up to 5 results with title, URL and a text snippet."""
    key = os.getenv("TAVILY_API_KEY")
    if not key:
        return "Search failed: TAVILY_API_KEY is not set in .env"
    try:
        r = httpx.post("https://api.tavily.com/search",
                       headers={"Authorization": f"Bearer {key}"},
                       json={"query": query, "max_results": 5, "search_depth": "basic"},
                       timeout=30)
        r.raise_for_status()
        results = r.json().get("results", [])
    except Exception as e:
        # Returned as text so the agent can retry or carry on instead of crashing
        return f"Search failed: {type(e).__name__}: {e}"
    if not results:
        return "No results."
    return "\n\n".join(f"{item['title']}\n{item['url']}\n{item['content'][:600]}"
                       for item in results)


if __name__ == "__main__":
    mcp.run(transport="stdio")
