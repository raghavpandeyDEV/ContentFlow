"""python inspect_eval.py : no API calls. Shows WHICH claims the judge marked unsupported,
and a sample of claims it marked SUPPORTED so you can check the judge is not too lenient."""
import json
import random
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
rows = [json.loads(line) for line in (Path(__file__).parent / "eval_results" / "results.jsonl").read_text().splitlines()]
for arm in ("write_only", "pre_edit", "pipeline"):
    bad = [(r["topic"], c) for r in rows if arm in r for c in r[arm]["unsupported"]]
    print(f"\n===== {arm}: {len(bad)} unsupported claims =====")
    for topic, claim in bad:
        print(f"[{topic[:28]}] {claim}")
ok = [(r["topic"], c) for r in rows if "baseline" in r for c in r["baseline"].get("supported_claims", [])]
random.seed(1)
print(f"\n===== baseline (NO search): 10 random claims the judge called SUPPORTED, out of {len(ok)} =====")
print("Check these against the sources yourself. If many are not really in the sources, the judge is too lenient.")
for topic, claim in random.sample(ok, min(10, len(ok))):
    print(f"[{topic[:28]}] {claim}")
if not ok:
    print("(only available for topics judged with the newest evaluate.py)")
