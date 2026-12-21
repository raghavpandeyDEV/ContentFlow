"""python inspect_topic.py raft : shows what one topic's research found and what each arm wrote.
No API calls. Use it when a topic's score looks odd."""
import hashlib
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).parent
needle = " ".join(sys.argv[1:]).lower()
topics = [t.strip() for t in (HERE / "topics.txt").read_text().splitlines() if t.strip()]
match = [t for t in topics if needle in t.lower()]
if not needle or not match:
    sys.exit("Usage: python inspect_topic.py <part of the topic>")
topic = match[0]
c = json.loads((HERE / "eval_results" / "cache" / (hashlib.md5(topic.encode()).hexdigest()[:10] + ".json")).read_text(encoding="utf-8"))
ev = c["evidence"]
print(f"TOPIC: {topic}\n\nEVIDENCE: {len(ev)} characters, {ev.count('http')} links. First 900 characters:\n{ev[:900]}\n")
rows = [json.loads(line) for line in (HERE / "eval_results" / "results.jsonl").read_text().splitlines() if line.strip()]
row = next((x for x in rows if x["topic"] == topic), {})
for arm, text in c["articles"].items():
    j = row.get(arm, {})
    print(f"===== {arm}: {len(text.split())} words | judge: {j.get('supported', '?')}/{j.get('claims', '?')} claims supported =====")
    print(text[:500].replace("\n", " "), "...\n")
    for u in j.get("unsupported", [])[:6]:
        print("   unsupported:", u)
