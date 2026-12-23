import streamlit as st

import ui

AGENTS = [
    ("Research", "Plans 3-4 search queries, runs them through an MCP search tool, and keeps only facts "
                 "whose source URL was really retrieved. Invented URLs are dropped."),
    ("Writer", "Writes the article from the numbered facts only, citing each sentence like [3]."),
    ("Fact-checker", "Checks every claim against the facts it cites. Code also verifies that every [n] and "
                     "every source URL exists."),
    ("Reviser", "Rewrites flagged sentences. After 2 rounds, sentences that are still unsupported are "
                "deleted, not shipped."),
    ("Editor", "Polishes tone and flow. If it breaks a citation, its edit is thrown away."),
    ("Social", "Turns the article into a LinkedIn post, a thread and a summary, with length limits enforced."),
    ("Publisher", "Posts to LinkedIn through the official API, only after you edit and approve it."),
]
STACK = ["Python", "LangGraph", "Groq (gpt-oss) or Gemini", "MCP (FastMCP)", "Tavily search", "Streamlit",
         "LinkedIn API", "Pydantic", "pytest-style offline tests"]


def render():
    ui.page_title("How it works", "A pipeline of small agents, each checked by plain code.")
    with st.container(key="card_flow"):
        nodes = ["Research", "Write", "Fact-check", "Revise", "Edit", "Social", "Approve &amp; post"]
        parts = []
        for i, n in enumerate(nodes):
            cls = "cf-node gate" if n.startswith("Approve") else "cf-node"
            parts.append(f'<div class="{cls}">{n}</div>' + ('<div class="cf-arrow">&rarr;</div>' if i < len(nodes) - 1 else ""))
        ui.md('<div class="cf-card-title">Pipeline</div><div class="cf-flow">' + "".join(parts) + "</div>"
              '<div class="cf-muted">Fact-check and Revise loop at most 2 times. Whatever stays unsupported is removed.</div>')
    with st.container(key="card_agents"):
        ui.md('<div class="cf-card-title">The agents</div>' + "".join(
            f'<div class="cf-src"><div class="cf-num">{i}</div><div class="grow"><div class="t">{ui.esc(n)}</div>'
            f'<div class="f">{ui.esc(d)}</div></div></div>' for i, (n, d) in enumerate(AGENTS, 1)))
    with st.container(key="card_guards"):
        ui.md(f'<div class="cf-card-title">{ui.icon("shield", "#34d399", 26)}Guardrails</div>'
              '<ul class="cf-muted"><li>A fact without a retrieved source URL is dropped.</li>'
              '<li>Citations and source links are validated by code, not by the model.</li>'
              '<li>Unsupported sentences are removed after the revision limit.</li>'
              '<li>Nothing is posted without your approval. Duplicates and a daily cap are blocked.</li>'
              '<li>Your login token and keys stay on your machine.</li></ul>')
    with st.container(key="card_privacy"):
        ui.md('<div class="cf-card-title">Privacy</div><ul class="cf-muted">'
              '<li>On the public site your articles are not saved on the server. They live in your browser tab.</li>'
              '<li>Connecting LinkedIn gives this app permission to post only what you approve, to your own profile. '
              'The login token stays in your session memory, is never written to disk, and is gone when you close the tab.</li>'
              '<li>You can disconnect at any time, and revoke access in your LinkedIn settings.</li>'
              '<li>The topic you type is sent to Groq and Tavily to generate the article.</li></ul>')
    with st.container(key="card_stack"):
        ui.md('<div class="cf-card-title">Built with</div>' + "".join(f'<span class="cf-chip">{ui.esc(s)}</span>' for s in STACK))


if __name__ == "__main__":
    render()
