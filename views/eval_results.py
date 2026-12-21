import json

import streamlit as st

import service
import stats
import ui

ARMS = [("baseline", "Single prompt, no search"), ("write_only", "Research + write, no checking"),
        ("pre_edit", "Fact-checked, before editing"), ("pipeline", "Full pipeline")]
FILE = service.HERE / "eval_results" / "results.jsonl"       # your local run (git-ignored)
SNAPSHOT = service.HERE / "eval_snapshot.jsonl"               # numbers only; commit this so the public site can show it


def load() -> tuple[list[dict], bool]:
    """Returns (rows, is_snapshot). A local run wins; the committed snapshot is what the public site shows."""
    for path in (FILE, SNAPSHOT):
        if path.exists():
            rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
            if rows:
                return rows, path == SNAPSHOT
    return [], False


def render():
    ui.page_title("Eval results", "How many claims in each article are supported by the retrieved sources.")
    all_rows, snapshot = load()
    if not all_rows:
        with st.container(key="card_noeval"):
            ui.md('<div class="cf-card-title">No eval results yet</div>'
                  '<div class="cf-muted" style="margin-top:.4rem">Run <code>python evaluate.py --limit 10</code>, then '
                  '<code>python export_eval.py</code> and commit <code>eval_snapshot.jsonl</code> '
                  'to show the numbers on the public site.</div>')
        return
    rows = [r for r in all_rows if r.get("evidence_chars", 10**9) >= 1500 and r.get("n_facts", 10**9) >= 5]
    n = len(rows)
    with st.container(key="card_eval"):
        ui.md(f'<div class="cf-card-title">{n} usable topic(s) of {len(all_rows)}</div>'
              + ('<div class="cf-muted">Published snapshot of a local evaluation run.</div>' if snapshot else "")
              + ('<div class="cf-muted">Topics whose research found almost nothing are excluded, because they cannot test grounding.</div>'
                 if n < len(all_rows) else ""))
        for arm, label in ARMS:
            have = [r for r in rows if arm in r]
            if not have:
                continue
            rates = [r[arm]["rate"] for r in have if r[arm]["rate"] is not None]
            sup, tot = sum(r[arm]["supported"] for r in have), sum(r[arm]["claims"] for r in have)
            pct = 100 * sum(rates) / len(rates) if rates else 0
            cited = [r[arm]["cited"] for r in have if "cited" in r[arm]]
            cite_txt = f" &middot; {100 * sum(cited) / len(cited):.0f}% of sentences cited" if cited else ""
            ui.md(f'<div style="margin-top:.9rem;display:flex;justify-content:space-between;gap:1rem;flex-wrap:wrap"><b>{ui.esc(label)}</b>'
                  f'<span>{pct:.1f}% supported &middot; {(tot - sup) / len(have):.1f} unsupported claims per article{cite_txt}</span></div>'
                  f'<div class="cf-bar"><div style="width:{pct:.1f}%"></div></div>')
        notes = []
        for a, b in [("write_only", "baseline"), ("pre_edit", "write_only"), ("pipeline", "write_only"), ("pipeline", "pre_edit")]:
            both = [r for r in rows if a in r and b in r and r[a]["rate"] is not None and r[b]["rate"] is not None]
            if len(both) >= 2:
                mean, lo, hi = stats.paired_ci([100 * (r[a]["rate"] - r[b]["rate"]) for r in both])
                verdict = "a clear difference" if lo > 0 or hi < 0 else "not clearly different"
                notes.append(f"{a} vs {b}: {mean:+.1f} points (95% interval {lo:+.1f} to {hi:+.1f}) over {len(both)} topics: {verdict}.")
        ui.md("".join(f'<div class="cf-muted" style="margin-top:.4rem">{ui.esc(t)}</div>' for t in notes)
              + '<div class="cf-muted" style="margin-top:.8rem">The judge is a smaller model of the same family as the writer and checks claims '
                'against the raw search results. A claim can be true yet missing from the sources, so the score measures how '
                'checkable an article is, not whether it is correct. Fewer claims can also mean a safer article that says less.</div>')
    with st.container(key="card_evaltable"):
        head = "<tr><th>Topic</th>" + "".join(f"<th>{a}</th>" for a, _ in ARMS) + "<th>Revisions</th></tr>"
        body = "".join("<tr><td>" + ui.esc(r["topic"][:60]) + "</td>" + "".join(
            (f'<td>{r[a]["supported"]}/{r[a]["claims"]}</td>' if a in r else "<td>-</td>") for a, _ in ARMS) + f'<td>{r["revisions"]}</td></tr>' for r in all_rows)
        ui.md(f'<table class="cf-table">{head}{body}</table>')


if __name__ == "__main__":
    render()
