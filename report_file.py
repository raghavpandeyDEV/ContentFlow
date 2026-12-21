"""python report_file.py eval_results/results_lenient.jsonl : prints the report for any saved results file,
so you can show the numbers under both judges side by side. No API calls."""
import json
import sys
from pathlib import Path

import evaluate

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).parent
if len(sys.argv) != 2:
    sys.exit(__doc__)
rows = [json.loads(l) for l in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines() if l.strip()]
current = {t.strip() for t in (HERE / "topics.txt").read_text().splitlines() if t.strip()}
rows = [r for r in rows if r["topic"] in current]
print(evaluate.report(rows) if rows else "No rows for the current topics in that file.")
