"""python export_eval.py : copies your local eval results to eval_snapshot.jsonl (numbers only, no claim text).
Commit that file so the public site can show the results."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
KEEP = ("claims", "supported", "rate", "words", "cited")


def export(src: Path, dst: Path) -> int:
    rows = [json.loads(line) for line in src.read_text(encoding="utf-8").splitlines() if line.strip()]
    topics_file = HERE / "topics.txt"
    if topics_file.exists():                                  # only the current topic list is published
        current = {t.strip() for t in topics_file.read_text().splitlines() if t.strip()}
        rows = [r for r in rows if r["topic"] in current] or rows
    slim = [{"topic": r["topic"], "revisions": r["revisions"], "unresolved": r["unresolved"],
             "evidence_chars": r.get("evidence_chars", 10**9), "n_facts": r.get("n_facts", 10**9),
             **{arm: {k: r[arm][k] for k in KEEP if k in r[arm]}
                for arm in ("baseline", "write_only", "pre_edit", "pipeline") if arm in r}}
            for r in rows]
    dst.write_text("".join(json.dumps(r) + "\n" for r in slim), encoding="utf-8")
    return len(slim)


if __name__ == "__main__":
    src = HERE / "eval_results" / "results.jsonl"
    if not src.exists():
        sys.exit("No eval_results/results.jsonl yet. Run python evaluate.py first.")
    print(f"Wrote {export(src, HERE / 'eval_snapshot.jsonl')} topics to eval_snapshot.jsonl. Commit and push it.")
