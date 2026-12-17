import json

import streamlit as st

import service
import ui

ARMS = [("baseline", "Single prompt, no search"), ("write_only", "Research + write, no checking"),
        ("pre_edit", "Fact-checked, before editing"), ("pipeline", "Full pipeline")]
FILE = service.HERE / "eval_results" / "results.jsonl"


def load() -> list[dict]:
    return [json.loads(line) for line in FILE.read_text(encoding="utf-8").splitlines() if line.strip()] if FILE.exists() else []


def render():
    ui.page_title("Eval results", "How many claims in each article are supported by the retrieved sources.")
    rows = load()
    if not rows:
        with st.container(key="card_noeval"):
            ui.md('<div class="cf-card-title">No eval results yet</div>'
                  '<div class="cf-muted" style="margin-top:.4rem">Run <code>python evaluate.py --limit 10</code>. '
                  'Results appear here when topics finish.</div>')
        return
    n = len(rows)
    with st.container(key="card_eval"):
        ui.md(f'<div class="cf-card-title">{n} topic(s) judged</div>')
        for arm, label in ARMS:
            have = [r for r in rows if arm in r]
            if not have:
                continue
            rates = [r[arm]["rate"] for r in have if r[arm]["rate"] is not None]
            sup, tot = sum(r[arm]["supported"] for r in have), sum(r[arm]["claims"] for r in have)
            pct = 100 * sum(rates) / len(rates) if rates else 0
            ui.md(f'<div style="margin-top:.9rem;display:flex;justify-content:space-between"><b>{ui.esc(label)}</b>'
                  f'<span>{pct:.1f}% &middot; {sup}/{tot} claims &middot; {tot / n:.1f} claims, '
                  f'{sum(r[arm]["words"] for r in rows) / n:.0f} words per article</span></div>'
                  f'<div class="cf-bar"><div style="width:{pct:.1f}%"></div></div>')
        ui.md('<div class="cf-muted">The judge is a smaller model of the same family as the writer and checks claims '
              'against the raw search results. Fewer claims can also mean a safer article that says less.</div>')
    with st.container(key="card_evaltable"):
        head = "<tr><th>Topic</th>" + "".join(f"<th>{a}</th>" for a, _ in ARMS) + "<th>Revisions</th></tr>"
        body = "".join("<tr><td>" + ui.esc(r["topic"][:60]) + "</td>" + "".join(
            (f'<td>{r[a]["supported"]}/{r[a]["claims"]}</td>' if a in r else "<td>-</td>") for a, _ in ARMS) + f'<td>{r["revisions"]}</td></tr>' for r in rows)
        ui.md(f'<table class="cf-table">{head}{body}</table>')


if __name__ == "__main__":
    render()
