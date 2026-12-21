"""Offline: article cleaning, context splitting, resume, rate-limit stop, report. Skips the live scorer."""
import asyncio
import hashlib
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace

import ragas_eval as r

art = "# Title\n\nClaim one [1]. Claim two [2].\n\nSources\n[1] https://a.test\n[2] https://b.test\n"
assert r.clean_article(art) == "Title\n\nClaim one. Claim two."
assert r.clean_article("No sources here [3].") == "No sources here."
assert r.split_contexts("T1\nhttps://a\nsnip\n\nT2\nhttps://b\nsnip\n\n---\n\nT3\nhttps://c\nx") == \
    ["T1\nhttps://a\nsnip", "T2\nhttps://b\nsnip", "T3\nhttps://c\nx"]

tmp = Path(tempfile.mkdtemp())
cache, out = tmp / "cache", tmp / "ragas.jsonl"
cache.mkdir()
for t in ("topic A", "topic B"):
    (cache / (hashlib.md5(t.encode()).hexdigest()[:10] + ".json")).write_text(json.dumps(
        {"evidence": "T\nhttps://a\nsnip", "articles": {"baseline": art, "pipeline": art}}))
calls = []


class Scorer:
    def __init__(self, fail_after=None):
        self.fail_after = fail_after

    async def ascore(self, user_input, response, retrieved_contexts):
        if self.fail_after is not None and len(calls) >= self.fail_after:
            raise LimitHit()
        calls.append((user_input, response, retrieved_contexts))
        return SimpleNamespace(value=0.5 if "baseline" in user_input else 0.8)


class LimitHit(Exception):
    pass


wrote = asyncio.run(r.evaluate_all(Scorer(fail_after=3), ["topic A", "topic B", "missing"], cache, out, stop_on=(LimitHit,)))
assert wrote == 3 and len(r.load_rows(out)) == 3                    # stopped cleanly, progress saved
assert calls[0][1] == "Title\n\nClaim one. Claim two." and calls[0][2] == ["T\nhttps://a\nsnip"]
wrote = asyncio.run(r.evaluate_all(Scorer(), ["topic A", "topic B"], cache, out))
assert wrote == 1 and len(r.load_rows(out)) == 4                    # resumed: only the missing one was scored

mine = [{"topic": "topic A", "baseline": {"rate": 0.9}, "pipeline": {"rate": 0.7}}]
rep = r.report(r.load_rows(out), mine)
assert "| pipeline | 2 |" in rep and "70.0%" in rep, rep

try:                                                                  # the real scorer builds (no network call)
    import os
    os.environ.setdefault("GROQ_API_KEY", "test")
    assert r.make_scorer("openai/gpt-oss-20b", "md_json") is not None
    print("ragas ok (live scorer builds)")
except ImportError:
    print("ragas ok (ragas not installed: live scorer skipped)")
