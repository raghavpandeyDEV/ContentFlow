"""Check the judge against YOUR eyes. This is what makes the numbers defensible.

    python audit_judge.py make [--arm baseline]   writes eval_results/audit.csv (40 claims, half the judge called
                                    supported, half unsupported, each with the best matching source text)
    Open audit.csv in Excel. In the 'human' column type  y  if the claim IS supported by the sources
    (check the link if the excerpt is not enough), or  n  if it is not. Save the file.
    python audit_judge.py label     EASIER: shows one claim at a time in the terminal; press y, n or s.
                                    The judge's answer is hidden. Quit with q and continue any time.
    python audit_judge.py score     prints how often the judge agreed with you
"""
import csv
import hashlib
import json
import random
import re
import sys
import textwrap
from pathlib import Path

HERE = Path(__file__).parent
EVAL = HERE / "eval_results"
FIELDS = ["id", "topic", "arm", "claim", "judge", "evidence", "human"]


from grounding import best_evidence, words  # noqa: E402,F401  (shared with the strict judge)


def make(results: Path, cache: Path, topics: list[str], out: Path, n: int = 40, seed: int = 7, arm_only: str = "") -> int:
    rows = [json.loads(l) for l in results.read_text(encoding="utf-8").splitlines() if l.strip()]
    pool = {"supported": [], "unsupported": []}
    for r in rows:
        if r["topic"] not in topics:
            continue
        for arm in ([arm_only] if arm_only else ["baseline", "write_only", "pipeline"]):
            for claim in r.get(arm, {}).get("supported_claims", []):
                pool["supported"].append((r["topic"], arm, claim))
            for claim in r.get(arm, {}).get("unsupported", []):
                pool["unsupported"].append((r["topic"], arm, claim))
    rng = random.Random(seed)
    picked = []
    for label in ("supported", "unsupported"):
        picked += [(label, *x) for x in rng.sample(pool[label], min(n // 2, len(pool[label])))]
    rng.shuffle(picked)
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        for i, (label, topic, arm, claim) in enumerate(picked, 1):
            path = cache / (hashlib.md5(topic.encode()).hexdigest()[:10] + ".json")
            ev = json.loads(path.read_text(encoding="utf-8")).get("evidence", "") if path.exists() else ""
            w.writerow({"id": i, "topic": topic, "arm": arm, "claim": claim, "judge": label,
                        "evidence": best_evidence(claim, ev), "human": ""})
    if len(pool["supported"]) < n // 2:
        print("Note: 'supported' claims are only saved for topics judged with the newest evaluate.py.")
    return len(picked)


def save(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(rows)


def label(path: Path, ask=input) -> int:
    """Terminal version of the audit. Saves after every answer, so you can quit and come back."""
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))
    todo = [r for r in rows if not r["human"].strip()]
    print(f"{len(rows) - len(todo)} of {len(rows)} already labelled, {len(todo)} to go.")
    for r in todo:
        print(f"\n--- claim {r['id']} of {len(rows)} ---")
        print(textwrap.fill(r["claim"], 100))
        print("\nSearch results that might back it:")
        for part in r["evidence"].split(" || "):
            print(textwrap.fill(part, 100, initial_indent="  - ", subsequent_indent="    "))
        key = sorted(words(r["claim"]))
        have = words(r["evidence"])
        print("\nImportant words from the claim")
        print("  found in the results:  " + (", ".join(w for w in key if w in have) or "none"))
        print("  MISSING from them:     " + (", ".join(w for w in key if w not in have) or "none"))
        print("  (Many missing words, especially names or numbers, usually means n. Most found usually means y.)")
        answer = ""
        while answer not in ("y", "n", "s", "q"):
            answer = ask("\nDo these results back the claim?  [y]es / [n]o / [s]kip (unsure) / [q]uit: ").strip().lower()
        if answer == "q":
            break
        if answer in ("y", "n"):
            r["human"] = answer
            save(path, rows)
    return sum(r["human"].strip().lower() in ("y", "n") for r in rows)


def describe(pairs: list[tuple[bool, bool]], who: str = "Judge") -> str:
    """pairs = (what the judge said, what you said); True means 'supported'."""
    tp = sum(j and h for j, h in pairs)
    fp = sum(j and not h for j, h in pairs)
    tn = sum(not j and not h for j, h in pairs)
    fn = sum(not j and h for j, h in pairs)
    n = len(pairs)
    acc = (tp + tn) / n
    pe = ((tp + fp) * (tp + fn) + (fn + tn) * (fp + tn)) / n ** 2
    kappa = (acc - pe) / (1 - pe) if pe < 1 else 1.0
    lines = [f"{n} claims labelled by you.",
             f"{who} agreed with you on {100 * acc:.0f}% ({tp + tn} of {n}). Cohen's kappa {kappa:.2f} (above 0.6 is usually called substantial).",
             f"When the {who.lower()} said 'supported', you agreed {100 * tp / (tp + fp):.0f}% of the time ({tp} of {tp + fp})." if tp + fp else "",
             f"When the {who.lower()} said 'unsupported', you agreed {100 * tn / (tn + fn):.0f}% of the time ({tn} of {tn + fn})." if tn + fn else "",
             f"Too lenient ({who.lower()} supported, you said no): {fp}. Too strict ({who.lower()} flagged, you said yes): {fn}."]
    return "\n".join(l for l in lines if l)


def score(path: Path) -> str:
    rows = [r for r in csv.DictReader(path.open(encoding="utf-8-sig")) if r["human"].strip().lower() in ("y", "n")]
    if not rows:
        return "No labelled rows yet. Fill the 'human' column with y or n."
    return describe([(r["judge"] == "supported", r["human"].strip().lower() == "y") for r in rows])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    csv_path = EVAL / "audit.csv"
    if cmd == "make":
        topics = [t.strip() for t in (HERE / "topics.txt").read_text().splitlines() if t.strip()]
        arm = sys.argv[sys.argv.index("--arm") + 1] if "--arm" in sys.argv else ""
        count = make(EVAL / "results.jsonl", EVAL / "cache", topics, csv_path, arm_only=arm)
        print(f"Wrote {count} claims to {csv_path}. Label the 'human' column, then run: python audit_judge.py score")
    elif cmd == "label":
        print(f"{label(csv_path)} claims labelled in total. Run: python audit_judge.py score")
    elif cmd == "score":
        report = score(csv_path)
        (EVAL / "audit_report.md").write_text(report, encoding="utf-8")
        print(report)
    else:
        sys.exit(__doc__)
