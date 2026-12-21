"""Offline: judge parsing, scoring and the report."""
import asyncio

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

import evaluate

LINES = "Here you go:\n1. SUPPORTED: a\n- UNSUPPORTED: b\nunsupported - c"
fake = lambda *r: GenericFakeChatModel(messages=iter([AIMessage(content=x) for x in r]))

res = asyncio.run(evaluate.judge(fake(LINES), "evidence", "one two three"))
assert (res["claims"], res["supported"], res["unsupported"]) == (3, 1, ["b", "c"]), res
res = asyncio.run(evaluate.judge(fake("", "SUPPORTED: a"), "e", "x"))   # empty reply, retries once
assert res["rate"] == 1.0
try:
    asyncio.run(evaluate.judge(fake("bad", "worse"), "e", "x"))
    raise SystemExit("should have failed")
except RuntimeError as err:
    assert "Raw reply" in str(err) and "worse" in str(err), err

arm = lambda ok, n: {"claims": n, "supported": ok, "rate": ok / n, "words": 100, "unsupported": []}
rows = [{"topic": "t", "revisions": 1, "unresolved": 0,
         "baseline": arm(5, 10), "write_only": arm(8, 10), "pipeline": arm(10, 10)}]
r = evaluate.report(rows)
assert "pipeline vs write_only: better on 1, worse on 0" in r, r

# Resume: a failure mid-topic keeps finished stages, and a rerun does not redo them
import tempfile
from pathlib import Path
evaluate.OUT = Path(tempfile.mkdtemp())
calls = {"gather": 0, "write": 0, "graph": 0}


async def f_gather(m, t, topic):
    calls["gather"] += 1
    return "\n".join(f"[{i}] fact (https://a.test)" for i in range(1, 6)), "e" * 2000


async def f_write(m, topic, notes):
    calls["write"] += 1
    return "article"


class G:
    async def ainvoke(self, state):
        calls["graph"] += 1
        assert state["skip_social"]
        return {"final": "final article", "draft": "draft before edit", "revisions": 1, "issues": []}


class Boom(Exception):
    pass


class Judge:
    n = 0

    async def ainvoke(self, prompt):
        Judge.n += 1
        if Judge.n == 2:
            raise Boom()
        return AIMessage(content="SUPPORTED: a")


evaluate.agents.gather, evaluate.agents.write = f_gather, f_write
base = fake("baseline article")
try:
    asyncio.run(evaluate.run_topic(base, Judge(), [], G(), "topic"))
    raise SystemExit("should have raised")
except Boom:
    pass
row = asyncio.run(evaluate.run_topic(base, Judge(), [], G(), "topic"))
assert calls == {"gather": 1, "write": 1, "graph": 1}, calls   # nothing was redone
assert row["pipeline"]["rate"] == 1.0 and row["revisions"] == 1, row
assert "pre_edit" in row, row                       # the draft before the editor is judged too
assert "pre_edit" in evaluate.report([row]) and "pipeline vs pre_edit" in evaluate.report([row])
old = {k: v for k, v in row.items() if k != "pre_edit"}   # rows from before this change still report
assert "pre_edit" not in evaluate.report([old]).split("\n\n")[1]

# strict judging: claims are extracted without the evidence, then each is verified on its own snippets
res = asyncio.run(evaluate.judge(fake("CLAIM: a\nCLAIM: b\nCLAIM: c", "1: SUPPORTED\n2: UNSUPPORTED\n3: UNSUPPORTED"),
                                 "T\nhttps://a\nevidence text", "one two three", strict=True))
assert (res["claims"], res["supported"]) == (3, 1) and res["unsupported"] == ["b", "c"], res
res = asyncio.run(evaluate.judge(fake("1: SUPPORTED\n2: SUPPORTED"), "e", "x", strict=True, known_claims=["p", "q"]))  # no extraction call
assert res["claims"] == 2 and res["rate"] == 1.0, res

# switching to the strict judge re-judges saved articles (no regeneration) and never mixes judges
calls.update(gather=0, write=0, graph=0)
class Strict:
    async def ainvoke(self, prompt):
        return AIMessage(content="1: SUPPORTED" if "ITEM 1" in prompt else "CLAIM: a claim worth checking")
row2 = asyncio.run(evaluate.run_topic(base, Strict(), [], G(), "topic", strict=True))
assert row2["judge"] == "strict" and calls == {"gather": 0, "write": 0, "graph": 0}, (row2["judge"], calls)
assert evaluate.report([row2]).count("strict claim-by-claim") == 1

# a pipeline arm saved by an older pipeline version is redone automatically, once
import json as _json
cache_file = next((evaluate.OUT / "cache").glob("*.json"))
data = _json.loads(cache_file.read_text())
assert data["pipeline_version"] == evaluate.PIPELINE_VERSION
data.pop("pipeline_version")
cache_file.write_text(_json.dumps(data))
calls["graph"] = 0
row3 = asyncio.run(evaluate.run_topic(base, Strict(), [], G(), "topic", strict=True))
assert calls["graph"] == 1 and row3["pipeline_version"] == evaluate.PIPELINE_VERSION
asyncio.run(evaluate.run_topic(base, Strict(), [], G(), "topic", strict=True))
assert calls["graph"] == 1                                     # not redone a second time
print("eval ok")
