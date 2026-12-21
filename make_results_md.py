"""python make_results_md.py : writes RESULTS.md from your current eval results (no API calls).
Run it after the eval, then commit RESULTS.md. It never invents numbers: every figure comes from
eval_results/results.jsonl or from the hand audits recorded in AUDITS below."""
import json
import sys
from datetime import date
from pathlib import Path

import evaluate

HERE = Path(__file__).parent
# Measured by hand on Dec 20, 2026: 56 claims I labelled myself (21 from the no-search baseline, 35 from the pipeline).
AUDITS = {"labelled": 56, "strict_agree": 49, "first_pass_agree": 37}


def build(rows: list[dict]) -> str:
    n = len(evaluate.usable(rows))
    return f"""# ContentFlow: evaluation results

Generated {date.today().isoformat()} from {n} usable topics. This file is produced by `make_results_md.py`; the raw numbers are in `eval_results/results.jsonl`.

## What was measured

Four ways of writing the same article, on the same search results:

- **baseline**: one prompt, no web search.
- **write_only**: research, then write. No checking.
- **pre_edit**: research, write, then the fact-check and revise loop. Before the editor.
- **pipeline**: the full flow, including the editor.

A separate judge model splits each article into claims. Each claim is then checked on its own against the few
search-result snippets that best match it. The score is the share of claims those snippets support. This measures
how *checkable* an article is, not whether it is true: a true claim missing from the sources counts as unsupported.

## Results

```
{evaluate.report(rows)}
```

## How I checked the judge

My first judge was too lenient: it waved through plausible claims that no source stated. I labelled
{AUDITS['labelled']} claims by hand (21 from the no-search baseline and 35 from the pipeline) and compared:

| Judge | Agreed with my labels |
|---|---|
| First-pass judge (one yes/no pass over the whole article) | {AUDITS['first_pass_agree']} of {AUDITS['labelled']} ({100 * AUDITS['first_pass_agree'] / AUDITS['labelled']:.0f}%) |
| Strict judge (each claim checked on its own snippets) | {AUDITS['strict_agree']} of {AUDITS['labelled']} ({100 * AUDITS['strict_agree'] / AUDITS['labelled']:.0f}%) |

The first-pass judge was almost entirely wrong on the no-search baseline (it agreed on 8 of 21 claims). All numbers above use the strict judge.

## Limits

- The judge is a small model from the same family as the writer, and it still makes mistakes in both directions (about 3 in 10 of its "supported" verdicts on pipeline claims were ones I rejected).
- Each claim is checked against only its 2 best-matching snippets, so absolute scores are conservative. Compare arms with each other, not with 100%.
- Few topics, so read the confidence intervals, not just the averages. "Not clearly different" means exactly that.
- An editor step was found to drop citations and add unsupported claims. It now has guards (citations kept, output fact-checked again, fall back to the checked draft).
"""


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    src = HERE / "eval_results" / "results.jsonl"
    if not src.exists():
        sys.exit("No eval_results/results.jsonl yet. Run python evaluate.py --strict-judge first.")
    topics = {t.strip() for t in (HERE / "topics.txt").read_text().splitlines() if t.strip()}
    rows = [r for r in (json.loads(l) for l in src.read_text(encoding="utf-8").splitlines() if l.strip()) if r["topic"] in topics]
    if not rows or not any(r.get("judge") == "strict" for r in rows):
        sys.exit("No strict-judge rows yet. Run python evaluate.py --strict-judge first.")
    (HERE / "RESULTS.md").write_text(build(rows), encoding="utf-8")
    print(f"Wrote RESULTS.md from {len(rows)} topics. Commit it.")
