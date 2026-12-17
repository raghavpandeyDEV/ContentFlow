import streamlit as st

import service
import ui


def render():
    ui.page_title("History", "Every run is saved on your machine. Open one to read it again.")
    q = st.text_input("Search", placeholder="Search past topics...", label_visibility="collapsed", key="hist_q")
    public = service.public_mode()
    if public:
        st.caption("On this public site your runs are kept in this browser tab only, and are gone when you close it.")
    source = st.session_state.get("history", []) if public else service.list_runs()
    runs = [r for r in source if q.lower() in r["topic"].lower()]
    if not runs:
        with st.container(key="card_empty"):
            st.write("No runs yet. Generate one and it will show up here.")
    for i, r in enumerate(runs):
        title, _ = service.split_title(r["final"], r["topic"])
        bad = len(r["issues"])
        with st.container(key=f"card_run_{i}"):
            left, c_open, c_del = st.columns([6, 1.1, 1.1])
            left.markdown(ui.minify(
                f'<div class="cf-card-title">{ui.icon("doc", "#60a5fa", 24)}{ui.esc(title)}</div>'
                f'<div class="cf-muted" style="margin:.25rem 0">{ui.esc(r["topic"])} &middot; {ui.esc(r["created"])}</div>'
                f'<span class="cf-chip">{len(service.parse_notes(r["notes"]))} sources</span>'
                f'<span class="cf-chip">{r["revisions"]} revision(s)</span>'
                f'<span class="cf-chip">{"clean" if not bad else str(bad) + " unresolved"}</span>'
                f'<span class="cf-chip">{r["seconds"]}s</span>'), unsafe_allow_html=True)
            if c_open.button("Open", key=f"open_{i}"):
                st.session_state["result"] = r
                st.switch_page("views/generate.py")
            if c_del.button("Delete", key=f"del_{i}"):
                if public:
                    st.session_state["history"] = [x for x in source if x is not r]
                else:
                    service.delete_run(r)
                st.rerun()


if __name__ == "__main__":
    render()
