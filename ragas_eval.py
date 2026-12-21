"""RAGAS Faithfulness on the articles your eval already generated (no regeneration).
Faithfulness = share of claims in the article that the retrieved search results support.

    pip install -r requirements-eval.txt
    python ragas_eval.py --limit 5
    python ragas_eval.py                  # all finished topics; rerun to resume after a rate limit
"""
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

HERE = Path(__file__).parent
CACHE = HERE / "eval_results" / "cache"
OUT = HERE / "eval_results" / "ragas.jsonl"
RESULTS = HERE / "eval_results" / "results.jsonl"
ARMS = ["baseline", "write_only", "pre_edit", "pipeline"]
MODES = {"tools": "TOOLS", "json": "JSON", "md_json": "MD_JSON"}


def clean_article(text: str) -> str:
    """Same treatment for every arm: drop the Sources list, citation markers and heading marks."""
    cuts = list(re.finditer(r"\n[#*\s]*Sources[*:\s]*\n", text))
    if cuts:
        text = text[:cuts[-1].start()]
    text = re.sub(r"\s*\[\d+\]", "", text)
    return re.sub(r"^#+\s*", "", text, flags=re.M).strip()


def split_contexts(evidence: str) -> list[str]:
    return [b.strip() for b in re.split(r"\n\n(?:---\n\n)?", evidence) if b.strip()]


def make_scorer(model: str, mode: str):
    from openai import AsyncOpenAI
    import instructor
    from ragas.llms import llm_factory
    from ragas.metrics.collections import Faithfulness
    client = AsyncOpenAI(api_key=os.environ["GROQ_API_KEY"], base_url="https://api.groq.com/openai/v1")
    llm = llm_factory(model, client=client, mode=getattr(instructor.Mode, MODES[mode]),
                      temperature=0, max_tokens=12000, reasoning_effort="low")   # reasoning tokens count toward max_tokens
    return Faithfulness(llm=llm)


async def score(scorer, topic: str, article: str, contexts: list[str]) -> float:
    result = await scorer.ascore(user_input=topic, response=clean_article(article),
                                 retrieved_contexts=contexts)
    return float(result.value)


def load_rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] if path.exists() else []


async def evaluate_all(scorer, topics: list[str], cache: Path, out: Path, stop_on=()) -> int:
    done = {(r["topic"], r["arm"]) for r in load_rows(out)}
    fails, wrote = 0, 0
    for topic in topics:
        path = cache / (hashlib.md5(topic.encode()).hexdigest()[:10] + ".json")
        if not path.exists():
            continue
        c = json.loads(path.read_text(encoding="utf-8"))
        if "evidence" not in c:
            continue
        contexts = split_contexts(c["evidence"])
        for arm in ARMS:
            if arm not in c.get("articles", {}) or (topic, arm) in done:
                continue
            try:
                value = await score(scorer, topic, c["articles"][arm], contexts)
            except stop_on:
                print("Rate limit reached. Progress is saved; rerun later to continue.")
                return wrote
            except Exception as e:
                while getattr(e, "exceptions", None):
                    e = e.exceptions[0]
                fails += 1
                print(f"  skipped {arm} / {topic[:40]}: {type(e).__name__}: {str(e)[:200]}")
                if fails >= 3:
                    sys.exit("3 failures in a row. Try --mode json or --mode tools, or another --model.")
                continue
            fails = 0
            with out.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"topic": topic, "arm": arm, "faithfulness": value}) + "\n")
            wrote += 1
            print(f"  {arm:<10} {value:.2f}  {topic[:50]}")
    return wrote


def report(ragas_rows: list[dict], eval_rows: list[dict]) -> str:
    mine = {(r["topic"], a): r[a]["rate"] for r in eval_rows for a in ARMS if a in r and r[a]["rate"] is not None}
    lines = ["| arm | topics | RAGAS faithfulness | our judge (same topics) |", "|---|---|---|---|"]
    for arm in ARMS:
        rows = [r for r in ragas_rows if r["arm"] == arm]
        if not rows:
            continue
        ours = [mine[(r["topic"], arm)] for r in rows if (r["topic"], arm) in mine]
        lines.append(f"| {arm} | {len(rows)} | {100 * statistics.mean(r['faithfulness'] for r in rows):.1f}% | "
                     f"{(str(round(100 * statistics.mean(ours), 1)) + '%') if ours else '-'} |")
    return "\n".join(lines)


async def main(limit: int, model: str, mode: str):
    load_dotenv(HERE / ".env")
    from openai import RateLimitError
    topics = [t.strip() for t in (HERE / "topics.txt").read_text().splitlines() if t.strip()]
    topics = topics[:limit] if limit else topics
    OUT.parent.mkdir(parents=True, exist_ok=True)
    await evaluate_all(make_scorer(model, mode), topics, CACHE, OUT, stop_on=(RateLimitError,))
    print("\n" + report(load_rows(OUT), load_rows(RESULTS)))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="only the first N topics")
    ap.add_argument("--model", default="openai/gpt-oss-20b")
    ap.add_argument("--mode", choices=list(MODES), default="md_json",
                    help="how structured answers are requested; md_json is the most forgiving")
    a = ap.parse_args()
    asyncio.run(main(a.limit, a.model, a.mode))