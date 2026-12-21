"""Offline: intervals, citation coverage, data-quality filter, judge audit."""
import csv
import hashlib
import json
import tempfile
from pathlib import Path

import audit_judge
import evaluate
import stats

m, lo, hi = stats.paired_ci([5, 6, 4, 5, 7, 5, 6, 4])
assert 4.9 < m < 5.6 and 4 < lo < m < hi < 7                 # clearly above zero
m, lo, hi = stats.paired_ci([-5, 6, -4, 5, -7, 8, -6, 4])
assert lo < 0 < hi                                           # noise spans zero
assert stats.paired_ci([3.0]) == (3.0, 3.0, 3.0)

art = "# T\n\nVector databases store embeddings for search [1]. They use approximate search methods [2]. A third sentence has no citation at all.\n\nSources\n[1] https://a\n"
assert abs(stats.cited_share(art) - 2 / 3) < 1e-9
assert stats.cited_share("No cites here at all, just a long enough sentence.") == 0.0

arm = lambda ok, n: {"claims": n, "supported": ok, "rate": ok / n, "words": 100, "cited": 0.5}
rows = [{"topic": f"t{i}", "revisions": 1, "unresolved": 0, "evidence_chars": 5000, "n_facts": 9,
         "baseline": arm(8, 10), "write_only": arm(7, 10), "pipeline": arm(9, 10)} for i in range(6)]
rows.append({"topic": "thin", "revisions": 0, "unresolved": 0, "evidence_chars": 200, "n_facts": 1,
             "baseline": arm(1, 10), "write_only": arm(0, 10), "pipeline": arm(0, 10)})
rep = evaluate.report(rows)
assert "6 usable topics of 7" in rep and "Excluded" in rep and "thin" in rep, rep       # the bad topic is dropped
assert "pipeline vs write_only" in rep and "95% CI" in rep and "clear difference" in rep, rep
assert "NOT clearly different" in evaluate.report([{**r, "pipeline": arm(7, 10)} for r in rows[:6]])

# judge audit
tmp = Path(tempfile.mkdtemp())
cache = tmp / "cache"
cache.mkdir()
(cache / (hashlib.md5("topic A".encode()).hexdigest()[:10] + ".json")).write_text(json.dumps(
    {"evidence": "Raft title\nhttps://a.test\nRaft elects a leader using randomized timeouts\n\nOther\nhttps://b.test\nunrelated text"}))
res = tmp / "results.jsonl"
res.write_text(json.dumps({"topic": "topic A", "pipeline": {
    "supported_claims": ["Raft elects a leader", "Raft uses terms", "Logs are replicated", "Leaders send heartbeats"],
    "unsupported": ["Raft was invented in 1990", "Raft needs GPUs", "Raft is slow", "Raft has no leader"]}}) + "\n")
out = tmp / "audit.csv"
assert audit_judge.make(res, cache, ["topic A"], out, n=4) == 4
rows_csv = list(csv.DictReader(out.open(encoding="utf-8-sig")))
assert {r["judge"] for r in rows_csv} == {"supported", "unsupported"} and all(r["human"] == "" for r in rows_csv)
assert "randomized timeouts" in next(r for r in rows_csv if r["claim"] == "Raft elects a leader")["evidence"]
assert audit_judge.make(res, cache, ["topic A"], tmp / "none.csv", n=4, arm_only="baseline") == 0   # only that arm
assert "No labelled rows" in audit_judge.score(out)
for r in rows_csv:                                           # pretend a perfect human who agrees except once
    r["human"] = "y" if r["judge"] == "supported" else "n"
rows_csv[0]["human"] = "n" if rows_csv[0]["human"] == "y" else "y"
with out.open("w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, audit_judge.FIELDS)
    w.writeheader()
    w.writerows(rows_csv)
sc = audit_judge.score(out)
assert "4 claims labelled" in sc and "75%" in sc and "kappa" in sc, sc

# terminal labelling: judge hidden, progress saved after every answer, skip and quit work
import contextlib
import io
for r in rows_csv:
    r["human"] = ""
audit_judge.save(out, rows_csv)
answers = iter(["x", "y", "s", "n", "q"])                      # "x" is ignored and asked again
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    total = audit_judge.label(out, ask=lambda prompt: next(answers))
shown = buf.getvalue().lower()
assert total == 2 and "judge" not in shown and "unsupported" not in shown, shown
assert "missing from them" in shown and "found in the results" in shown, shown
again = list(csv.DictReader(out.open(encoding="utf-8-sig")))
assert [r["human"] for r in again].count("") == 2 and {r["human"] for r in again} >= {"y", "n"}

# strict verifier: parsing, batching, retry for missed items
import asyncio

import grounding
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

assert grounding.parse_verdicts("1: SUPPORTED\nItem 2 - unsupported\n9: SUPPORTED", 3) == [True, False, None]
fake = lambda *r: GenericFakeChatModel(messages=iter([AIMessage(content=x) for x in r]))
assert asyncio.run(grounding.verify(fake("1: SUPPORTED\n2: UNSUPPORTED"), [("a", "e1"), ("b", "e2")])) == [True, False]
assert asyncio.run(grounding.verify(fake("1: SUPPORTED", "1: UNSUPPORTED"), [("a", "e1"), ("b", "e2")])) == [True, False]  # retried
assert asyncio.run(grounding.verify(fake("", ""), [("a", "e")])) == [None]
assert audit_judge.describe([(True, False)] * 3 + [(False, False)], "Strict verifier").lower().count("strict verifier") >= 3

import rejudge_audit
rows_r = [{"id": "1", "claim": "claim A", "evidence": "ev A", "judge": "supported", "human": "n"},
          {"id": "2", "claim": "claim B", "evidence": "ev B", "judge": "supported", "human": "y"}]
rep = asyncio.run(rejudge_audit.run(fake("1: SUPPORTED\n2: SUPPORTED"), rows_r, pause=0, name="[test-model, low effort] "))
assert "[test-model, low effort]" in rep and "1 CLAIMS WHERE" in rep and "claim A" in rep and "claim B" not in rep.split("DISAGREE")[1], rep

import make_results_md
md = make_results_md.build([{**r, "judge": "strict"} for r in rows])
assert "# ContentFlow: evaluation results" in md and "6 usable topics" in md and "49 of 56 (88%)" in md and "37 of 56 (66%)" in md, md[:400]
assert "strict claim-by-claim" in md
print("stats ok")
