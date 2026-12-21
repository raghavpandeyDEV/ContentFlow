"""Offline check (no API keys): MCP tool loads, search runs, bad facts are dropped."""
import asyncio
import sys
from pathlib import Path

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langchain_core.tools import tool
from langchain_mcp_adapters.client import MultiServerMCPClient

from graph import build_graph


SOCIAL = "=== LINKEDIN ===\nPost text.\n=== THREAD ===\nOne.\n---\nTwo.\n---\nThree.\n---\nFour.\n=== SUMMARY ===\nS1. S2."


@tool
async def search_web(query: str) -> str:
    """stub"""
    return "Title\nhttps://a.test/page\nSome snippet about " + query


async def main():
    client = MultiServerMCPClient({"search": {
        "command": sys.executable,
        "args": [str(Path(__file__).parent / "search_server.py")], "transport": "stdio"}})
    assert [t.name for t in await client.get_tools()] == ["search_web"]

    model = GenericFakeChatModel(messages=iter([
        AIMessage(content="1. query one\n- query two"),
        AIMessage(content="[1] Real fact (https://a.test/page)\n"
                          "[2] Invented fact (https://made-up.test/x)\n"
                          "[3] No source at all"),
        AIMessage(content="Article text [1]."),
        AIMessage(content="[]"),
        AIMessage(content="Edited article [1]."),
        AIMessage(content="[]"),                      # the editor's output is fact-checked too
        AIMessage(content=SOCIAL),
    ]))
    out = await build_graph(model, [search_web]).ainvoke({"topic": "x"})
    assert out["notes"] == "[1] Real fact (https://a.test/page)", out["notes"]
    assert out["final"].startswith("Edited") and not out["issues"], out
    assert len(out["social"]["thread"]) == 4 and not out["social"]["warnings"], out
    print("wiring ok")


asyncio.run(main())
