"""Offline: service.run streams every step, saves the run and returns plain data."""
import asyncio
import json
import tempfile
from pathlib import Path

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langchain_core.tools import tool

import service

service.RUNS = Path(tempfile.mkdtemp())


@tool
async def search_web(query: str) -> str:
    """stub"""
    return "Title\nhttps://a.test/page\nSnippet " + query


class FakeClient:
    def __init__(self, *a, **k): pass
    async def get_tools(self): return [search_web]


SOC = "=== LINKEDIN ===\nPost.\n=== THREAD ===\nOne.\n---\nTwo.\n---\nThree.\n---\nFour.\n=== SUMMARY ===\nS1. S2."
BAD = '[{"quote": "Claim two.", "problem": "not in facts"}]'
REPLIES = ["query one", "[1] Fact (https://a.test/page)", "Claim one [1]. Claim two [1].", BAD,
           "Claim one [1].", "[]", "Edited [1].", "[]", SOC]
service.MultiServerMCPClient = FakeClient
service.make_model = lambda *a, **k: GenericFakeChatModel(messages=iter([AIMessage(content=r) for r in REPLIES]))

seen = []
result = asyncio.run(service.run("topic", on_update=lambda node, s: seen.append(node)))
assert seen == ["research", "write", "check", "revise", "check", "edit", "social"], seen
assert result["final"] == "Edited [1]." and result["revisions"] == 1 and result["issues"] == []
assert result["social"]["thread"] == ["One.", "Two.", "Three.", "Four."]
saved = list(service.RUNS.glob("*.json"))
assert len(saved) == 1 and json.loads(saved[0].read_text())["topic"] == "topic"
assert saved[0].with_suffix(".md").exists() and service.list_runs()[0]["topic"] == "topic"

# social off: no social step, no social data
REPLIES[:] = REPLIES[:-1]
seen.clear()
result = asyncio.run(service.run("t2", skip_social=True, on_update=lambda n, s: seen.append(n)))
assert result["social"] is None and "Social" not in service.to_markdown(result).split("## Fact")[0], result
print("service ok")
