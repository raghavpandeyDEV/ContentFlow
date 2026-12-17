"""python evaluate.py [--limit N]
Three arms, same retrieved facts per topic:
  baseline   one prompt, no search
  write_only research -> write (no checking, no editing)
  pipeline   research -> write -> fact-check loop -> edit
A separate judge splits each article into claims and checks them against the RAW search
results (not the notes), so the pipeline never grades itself."""
import argparse
import asyncio
import hashlib
import json
import os
import re
import statistics
import sys
from pathlib import Path

from dotenv import load_dotenv
from groq import RateLimitError
from langchain_groq import ChatGroq
from langchain_mcp_adapters.client import MultiServerMCPClient

import agents
from graph import build_graph

HERE = Path(__file__).parent
OUT = HERE / "eval_results"
ARMS = ["baseline", "write_only", "pre_edit", "pipeline"]   # pre_edit = the draft right before the editor
BASELINE_PROMPT = "Write a clear 500-700 word article about: {topic}"
JUDGE_PROMPT = """You are a strict claim verifier. Below is EVIDENCE (web search results) and an ARTICLE.
List up to 25 factual claims from the article, in order. Skip headings, the Sources list and opinions.
For each claim decide if the EVIDENCE states it or clearly implies it. Knowledge that is not in
the evidence counts as NOT supported, even if true.

Reply with one line per claim and nothing else, in exactly this form:
SUPPORTED: <short claim>
UNSUPPORTED: <short claim>

EVIDENCE:
{evidence}

ARTICLE:
{article}"""
LINE = re.compile(r"^\W*(?:\d+[.)]\s*)?(UNSUPPORTED|SUPPORTED)\b\W*(.+)$", re.I)


def parse_claims(raw: str) -> list[dict]:
    claims = []
    for line in raw.splitlines():
        m = LINE.match(line.strip())
        if m:
            claims.append({"claim": m.group(2).strip(), "supported": m.group(1).upper() == "SUPPORTED"})
    if not claims:
        raise ValueError("no SUPPORTED/UNSUPPORTED lines")
    return claims


async def judge(model, evidence: str, article: str) -> dict:
    prompt = JUDGE_PROMPT.format(evidence=evidence[:24000], article=article)
    for attempt in range(2):
        try:
            raw = agents.text(await model.ainvoke(prompt))
            claims = parse_claims(raw)
            break
        except (ValueError, KeyError, TypeError) as e:
            if attempt:
                raise RuntimeError(f"judge returned unusable output ({e}). Raw reply: {raw[:300]!r}")
            prompt += "\n\nYour last reply had no SUPPORTED:/UNSUPPORTED: lines. Reply with those lines only."
    ok = sum(c["supported"] for c in claims)
    return {"claims": len(claims), "supported": ok,
            "rate": ok / len(claims) if claims else None, "words": len(article.split()),
            "unsupported": [c["claim"] for c in claims if not c["supported"]],
            "supported_claims": [c["claim"] for c in claims if c["supported"]]}


async def run_topic(model, judge_model, tools, graph, topic: str, redo_pipeline: bool = False) -> dict:
    """Every stage is saved as soon as it finishes, so a rate limit never wastes finished work."""
    path = OUT / "cache" / (hashlib.md5(topic.encode()).hexdigest()[:10] + ".json")
    path.parent.mkdir(parents=True, exist_ok=True)
    c = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    c.setdefault("articles", {})
    c.setdefault("judged", {})
    save = lambda: path.write_text(json.dumps(c), encoding="utf-8")
    if redo_pipeline and "pre_edit" not in c["articles"]:   # older cache: rerun only the pipeline arm
        c["articles"].pop("pipeline", None)
        c["judged"].pop("pipeline", None)

    if "notes" not in c:
        c["notes"], c["evidence"] = await agents.gather(model, tools, topic)
        save()
    if "baseline" not in c["articles"]:
        c["articles"]["baseline"] = agents.text(
            await model.ainvoke(BASELINE_PROMPT.format(topic=topic)))
        save()
    if "write_only" not in c["articles"]:
        c["articles"]["write_only"] = await agents.write(model, topic, c["notes"])
        save()
    if "pipeline" not in c["articles"]:
        out = await graph.ainvoke({"topic": topic, "notes": c["notes"], "skip_social": True})
        c["articles"]["pipeline"] = out["final"]
        c["articles"]["pre_edit"] = out["draft"]
        c["revisions"], c["unresolved"] = out["revisions"], len(out["issues"])
        save()
    for arm in ARMS:
        if arm in c["articles"] and arm not in c["judged"]:
            c["judged"][arm] = await judge(judge_model, c["evidence"], c["articles"][arm])
            save()
    return {"topic": topic, "revisions": c["revisions"], "unresolved": c["unresolved"], **c["judged"]}


def report(rows: list[dict]) -> str:
    lines = [f"{len(rows)} topics. Judge: {os.getenv('JUDGE_MODEL', 'openai/gpt-oss-20b')}\n",
             "| arm | topics | claims supported (macro avg) | supported / all claims | avg claims | avg words |",
             "|---|---|---|---|---|---|"]
    for arm in ARMS:
        have = [r for r in rows if arm in r]
        if not have:
            continue
        rates = [r[arm]["rate"] for r in have if r[arm]["rate"] is not None]
        sup, tot = sum(r[arm]["supported"] for r in have), sum(r[arm]["claims"] for r in have)
        lines.append(f"| {arm} | {len(have)} | {100 * statistics.mean(rates):.1f}% | {sup}/{tot} | "
                     f"{tot / len(have):.1f} | {statistics.mean(r[arm]['words'] for r in have):.0f} |")
    for a, b in [("write_only", "baseline"), ("pipeline", "write_only"), ("pipeline", "pre_edit")]:
        both = [r for r in rows if a in r and b in r]
        if both:
            better = sum((r[a]["rate"] or 0) > (r[b]["rate"] or 0) for r in both)
            worse = sum((r[a]["rate"] or 0) < (r[b]["rate"] or 0) for r in both)
            lines.append(f"\n{a} vs {b}: better on {better}, worse on {worse}, tied on "
                         f"{len(both) - better - worse} of {len(both)} topics")
    lines.append(f"\nPipeline: avg {statistics.mean(r['revisions'] for r in rows):.2f} revisions, "
                 f"{sum(r['unresolved'] > 0 for r in rows)} topics ended with unresolved issues")
    return "\n".join(lines)


async def main(limit: int, redo_pipeline: bool = False):
    load_dotenv(HERE / ".env")
    topics = [t.strip() for t in (HERE / "topics.txt").read_text().splitlines() if t.strip()]
    topics = topics[:limit] if limit else topics
    OUT.mkdir(exist_ok=True)
    path = OUT / "results.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
    if redo_pipeline:    # rebuild results from the cache, rerunning only the pipeline arm
        path.unlink(missing_ok=True)
        rows = []
    done = {r["topic"] for r in rows}

    client = MultiServerMCPClient({"search": {
        "command": sys.executable, "args": [str(HERE / "search_server.py")], "transport": "stdio"}})
    tools = await client.get_tools()
    model = ChatGroq(model="openai/gpt-oss-120b", temperature=0, max_retries=10)
    judge_kwargs = dict(model=os.getenv("JUDGE_MODEL", "openai/gpt-oss-20b"),
                        temperature=0, max_retries=10, max_tokens=8000)
    try:  # newer langchain-groq has an explicit field, older ones need model_kwargs
        judge_model = ChatGroq(**judge_kwargs, reasoning_effort="low")
    except Exception:
        judge_model = ChatGroq(**judge_kwargs, model_kwargs={"reasoning_effort": "low"})
    graph = build_graph(model, tools)

    fails = 0
    for i, topic in enumerate(topics, 1):
        if topic in done:
            continue
        print(f"[{i}/{len(topics)}] {topic}", flush=True)
        try:
            row = await run_topic(model, judge_model, tools, graph, topic, redo_pipeline)
        except RateLimitError:
            print("  Groq rate limit reached (likely the daily token cap). Progress is saved; "
                  "rerun later and it continues from this exact stage.")
            break
        except Exception as e:
            while getattr(e, "exceptions", None):
                e = e.exceptions[0]
            fails += 1
            print(f"  skipped: {type(e).__name__}: {e}"[:300])
            if fails >= 3:
                sys.exit("3 failures in a row, stopping. Fix the error above and rerun (it resumes).")
            continue
        fails = 0
        rows.append(row)
        with path.open("a") as f:
            f.write(json.dumps(row) + "\n")
        print("  " + "  ".join(f"{a}: {row[a]['supported']}/{row[a]['claims']}" for a in ARMS if a in row))
    if len(rows) < len(topics):
        print(f"\nWARNING: only {len(rows)} of {len(topics)} topics finished. Rerun to resume.")
    if rows:
        text = report(rows)
        (OUT / "report.md").write_text(text, encoding="utf-8")
        print("\n" + text)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="only the first N topics")
    ap.add_argument("--redo-pipeline", action="store_true",
                    help="rerun only the pipeline arm of finished topics, to record the pre-edit draft")
    args = ap.parse_args()
    asyncio.run(main(args.limit, args.redo_pipeline))
