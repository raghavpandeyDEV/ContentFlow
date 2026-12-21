"""Test a stricter judge on the claims YOU already labelled. No relabelling needed.

    python rejudge_audit.py                                   # gpt-oss-20b, low effort
    python rejudge_audit.py --model openai/gpt-oss-120b --effort medium
"""
import argparse
import asyncio
import csv
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

import audit_judge
import grounding

HERE = Path(__file__).parent


def make_model(model: str, effort: str):
    from langchain_groq import ChatGroq
    kw = dict(model=model, temperature=0, max_retries=10, max_tokens=8000)
    try:
        return ChatGroq(**kw, reasoning_effort=effort)
    except Exception:
        return ChatGroq(**kw, model_kwargs={"reasoning_effort": effort})


async def run(model, rows: list[dict], pause: float = 15, name: str = "") -> str:
    items = [(r["claim"], r["evidence"]) for r in rows]
    verdicts = []
    for i in range(0, len(items), grounding.BATCH):                  # paced to stay under the token limit
        verdicts += await grounding.verify(model, items[i:i + grounding.BATCH])
        await asyncio.sleep(pause)
    human = [r["human"].strip().lower() == "y" for r in rows]
    pairs = [(bool(v), h) for v, h in zip(verdicts, human)]
    out = [f"STRICT VERIFIER {name}({len(rows)} of your labels; {verdicts.count(None)} unanswered counted as unsupported)",
           audit_judge.describe(pairs, "Strict verifier"),
           "", "FOR COMPARISON, the original judge on the same claims:",
           audit_judge.describe([(r["judge"] == "supported", h) for r, h in zip(rows, human)], "Original judge")]
    wrong = [(r, v) for r, v, h in zip(rows, verdicts, human) if bool(v) != h]
    if wrong:
        out += ["", f"THE {len(wrong)} CLAIMS WHERE THE VERIFIER AND YOU DISAGREE (read them: is your label right, or its?)"]
        for r, v in wrong:
            out += [f"- claim {r['id']}: {r['claim']}", f"    you said: {r['human'].strip().lower()}   verifier said: {'y' if v else 'n'}",
                    f"    evidence it saw: {r['evidence'][:350]}"]
    return "\n".join(out)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv(HERE / ".env")
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=os.getenv("JUDGE_MODEL", "openai/gpt-oss-20b"))
    ap.add_argument("--effort", default="low", choices=["low", "medium", "high"])
    a = ap.parse_args()
    path = HERE / "eval_results" / "audit.csv"
    rows = [r for r in csv.DictReader(path.open(encoding="utf-8-sig")) if r["human"].strip().lower() in ("y", "n")]
    if not rows:
        sys.exit("No labelled rows in audit.csv. Run python audit_judge.py label first.")
    print(asyncio.run(run(make_model(a.model, a.effort), rows, name=f"[{a.model}, {a.effort} effort] ")))
