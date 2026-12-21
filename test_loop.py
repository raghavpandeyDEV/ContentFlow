"""Offline: the writer <-> fact-checker loop revises, then stops at the cap."""
import asyncio

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langchain_core.tools import tool

from graph import build_graph


@tool
async def search_web(query: str) -> str:
    """stub"""
    return "Title\nhttps://a.test/page\nSnippet " + query


def run(replies):
    model = GenericFakeChatModel(messages=iter([AIMessage(content=r) for r in replies]))
    return asyncio.run(build_graph(model, [search_web]).ainvoke({"topic": "x"}))


SOCIAL = "=== LINKEDIN ===\nPost text.\n=== THREAD ===\nOne.\n---\nTwo.\n---\nThree.\n---\nFour.\n=== SUMMARY ===\nS1. S2."
LONG = SOCIAL.replace("One.", "x" * 300)
BASE = ["query one", "[1] Fact (https://a.test/page)"]
BAD = '[{"quote": "Claim two.", "problem": "not in facts"}]'

# 1. a bad draft is revised once, then passes; the invalid [9] is caught by code, not the LLM
out = run(BASE + ["Claim one [1]. Claim two [9].", "[]",
                  "Claim one [1].",                   # revision
                  "[]", "Edited [1].", "[]", SOCIAL])
assert out["revisions"] == 1 and not out["issues"] and out["final"] == "Edited [1].", out

# 2. a checker that never passes: stops at 2 revisions and reports what is left
out = run(BASE + ["Draft [1].", BAD, "Draft v2 [1].", BAD, "Draft v3 [1].", BAD, "Edited [1].", "[]", SOCIAL])
assert out["revisions"] == 2 and len(out["issues"]) == 1, out

# 2b. flagged sentences that survive every revision are deleted, not shipped
BAD2 = '[{"quote": "Claim two [1].", "problem": "not in facts"}]'
D = "Claim one [1]. Claim two [1]."
out = run(BASE + [D, BAD2, D, BAD2, D, BAD2, "Edited [1].", "[]", SOCIAL])
assert out["removed"] == ["Claim two [1]."] and out["issues"] == [], out
assert "Claim two" not in out["draft"] and "Claim one [1]." in out["draft"], out["draft"]

# 3. an editor that breaks a citation is ignored
out = run(BASE + ["Draft [1].", "[]", "Edited [7].", SOCIAL])
assert out["final"] == "Draft [1].", out

# 4. an over-long tweet triggers one retry; a second failure is reported, not hidden
out = run(BASE + ["Draft [1].", "[]", "Edited [1].", "[]", LONG, SOCIAL])
assert out["social"]["warnings"] == [], out["social"]
out = run(BASE + ["Draft [1].", "[]", "Edited [1].", "[]", LONG, LONG])
assert out["social"]["warnings"] and "280" in out["social"]["warnings"][0], out["social"]

# 5. an edit that adds a claim the facts do not support is rejected, the checked draft is kept
EXTRA = '[{"quote": "An extra claim.", "problem": "not in the facts"}]'
out = run(BASE + ["Draft [1].", "[]", "Draft [1]. An extra claim.", EXTRA, SOCIAL])
assert out["final"] == "Draft [1]." and out["social"]["warnings"] == [], out

# 6. an edit that silently drops the citations is rejected too (no extra check call needed)
CITED = "The database indexes embeddings for fast similarity search [1]."
out = run(BASE + [CITED, "[]", CITED.replace(" [1]", ""), SOCIAL])
assert out["final"] == CITED, out
print("loop ok")
