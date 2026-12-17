import streamlit as st

import linkedin
import ui

st.set_page_config(page_title="ContentFlow", page_icon="✍️", layout="wide")

pages = [
    st.Page("views/generate.py", title="Generate", icon=":material/bolt:", default=True),
    st.Page("views/history.py", title="History", icon=":material/history:"),
    st.Page("views/how_it_works.py", title="How it works", icon=":material/account_tree:"),
    st.Page("views/eval_results.py", title="Eval results", icon=":material/monitoring:"),
]
try:
    nav = st.navigation(pages, position="hidden")      # we draw our own pill menu below
except TypeError:                                      # older Streamlit: use its sidebar menu
    nav = st.navigation(pages)

def handle_linkedin_return():
    """Public site: LinkedIn sends the visitor back here with ?code=...&state=... (works once)."""
    qp = st.query_params
    if not linkedin.public_mode():
        return
    if "error" in qp:
        st.session_state["li_notice"] = ("error", qp.get("error_description") or qp["error"])
    elif "code" in qp and "state" in qp:
        try:
            token, result = linkedin.finish_login(qp["code"], qp["state"])
            st.session_state["li_token"] = token
            if result:
                st.session_state["result"] = result      # the article you were looking at
            st.session_state["li_notice"] = ("success", f"Connected as {token['name'] or 'your account'}.")
        except linkedin.PublishError as e:
            st.session_state["li_notice"] = ("error", str(e))
    else:
        return
    st.query_params.clear()                              # a login code can only be used once


handle_linkedin_return()
ui.inject_css()
ui.header()
with st.container(key="nav"):
    for col, page in zip(st.columns(len(pages)), pages):
        col.page_link(page)
nav.run()
