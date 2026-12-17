import asyncio

import streamlit as st

import linkedin
import service
import ui


def sources_tab(result: dict):
    titles = result.get("titles", {})
    with st.container(key="card_sources"):
        ui.md(f'<div class="cf-card-title">{ui.icon("link", "#a78bfa", 26)}Sources</div>'
              '<div class="cf-muted" style="margin:.3rem 0 1rem">Here are the sources used to fact-check this topic:</div>')
        rows = []
        for n, fact, url in service.parse_notes(result["notes"]):
            title = titles.get(url.rstrip(".,;/")) or service.domain(url)
            rows.append(f'<div class="cf-src"><div class="cf-num">{n}</div><div class="grow">'
                        f'<div class="t">{ui.esc(title)}</div><a href="{ui.esc(url)}" target="_blank">{ui.esc(url)}</a>'
                        f'<div class="f">{ui.esc(fact)}</div></div>{ui.icon("ext", "#a5a8d6", 20)}</div>')
        ui.md("".join(rows) or '<div class="cf-muted">No sources.</div>')


def article_tab(result: dict, title: str, body: str):
    with st.container(key="card_article"):
        left, right = st.columns([5, 1])
        left.markdown(ui.minify(f'<div class="cf-card-title">{ui.icon("doc", "#60a5fa", 26)}{ui.esc(title)}</div>'),
                      unsafe_allow_html=True)
        with right:
            ui.copy_button(f"{title}\n\n{body}", result["created"])
        st.markdown(service.link_citations(body, result["notes"]))
        st.download_button("Download everything (.md)", service.to_markdown(result),
                           file_name="contentflow.md", key=f"dl-{result['created']}")


def publish_box(result: dict, issues: list, post: str):
    """Nothing is ever posted without your edit-and-approve click, and only to YOUR account."""
    key = result["created"]
    public = service.public_mode()
    token = st.session_state.get("li_token") if public else None
    notice = st.session_state.pop("li_notice", None)
    if notice:
        (st.success if notice[0] == "success" else st.error)(notice[1])
    ok, why = linkedin.connection_status(token)
    if issues:
        st.warning("Posting is blocked until the fact-check has no unresolved issues.")
    elif not ok and public:
        st.info(why)
        if st.button("Connect LinkedIn", key=f"conn-{key}"):
            try:
                st.link_button("Continue to LinkedIn", linkedin.login_url(result))
                st.caption("LinkedIn opens in a new tab. Come back to that tab after you allow access.")
            except linkedin.PublishError as e:
                st.error(str(e))
    elif not ok:
        st.info(why)
    else:
        if public:
            st.caption(f"Connected as {token['name'] or 'your LinkedIn account'}. Posts go to your own profile.")
            if st.button("Disconnect", key=f"disc-{key}"):
                st.session_state.pop("li_token", None)
                st.rerun()
        approved = st.checkbox("I read this post and approve it", key=f"ok-{key}")
        if st.button("Post to LinkedIn", disabled=not approved, key=f"post-{key}"):
            try:
                done = linkedin.publish(post, token=token, unresolved_issues=bool(issues))
                st.success(f"Posted. [Open on LinkedIn]({done['url']})")
            except linkedin.PublishError as e:
                st.error(str(e))


def social_tab(result: dict):
    s, key = result.get("social"), result["created"]
    if not s:
        st.info("Social posts were switched off for this run.")
        return
    for w in s["warnings"]:
        st.warning(w)
    with st.container(key="card_linkedin"):
        ui.md(f'<div class="cf-card-title">{ui.icon("share", "#60a5fa", 26)}LinkedIn post</div>')
        post = st.text_area("linkedin", s["linkedin"], height=220, label_visibility="collapsed", key=f"li-{key}")
        publish_box(result, result["issues"], post)
    with st.container(key="card_thread"):
        ui.md(f'<div class="cf-card-title">{ui.icon("chat", "#a78bfa", 26)}Thread</div>')
        for i, t in enumerate(s["thread"], 1):
            st.text_area(f"tweet {i}", t, height=100, key=f"tw{i}-{key}")
            st.caption(f"{len(t)}/280")
    with st.container(key="card_summary"):
        ui.md(f'<div class="cf-card-title">{ui.icon("doc", "#34d399", 26)}Summary</div>')
        st.write(s["summary"])


def notes_tab(result: dict):
    with st.container(key="card_notes"):
        ui.md(f'<div class="cf-card-title">{ui.icon("shield", "#a78bfa", 26)}Raw notes</div>')
        st.text(result["notes"])
        for q in result.get("removed", []):
            st.write(f"- removed: {q}")
        for i in result["issues"]:
            st.write(f"- unresolved: {i['quote']}: {i['problem']}")


def render_result(result: dict):
    issues = result["issues"]
    title, body = service.split_title(result["final"], result["topic"])
    ui.tiles(len(service.parse_notes(result["notes"])), result["revisions"], len(issues), result["seconds"])
    status = service.format_status(result).splitlines()
    ui.banner(not issues, status[0], [i.lstrip("- ") for i in status[1:]] or None)
    t_article, t_sources, t_social, t_notes = st.tabs(["Article", "Sources", "Social", "Raw notes"])
    with t_article:
        article_tab(result, title, body)
    with t_sources:
        sources_tab(result)
    with t_social:
        social_tab(result)
    with t_notes:
        notes_tab(result)


def render():
    missing = service.missing_keys()
    for key in missing:
        st.error(f"{key} is missing from .env")
    with st.container(key="topic_card"):
        left, right = st.columns([3, 1.1])
        with left:
            ui.md(f'<div class="cf-label">{ui.icon("chat", "#a78bfa", 20)}Topic</div>')
            topic = st.text_input("Topic", placeholder="How do vector databases work?", max_chars=200,
                                  label_visibility="collapsed")
            c1, c2 = st.columns([1, 2])
            clicked = c1.button(":material/play_arrow: Run", type="primary", disabled=not topic.strip())
            social = c2.checkbox("Generate social posts", value=True)
        slot = right.empty()
        slot.markdown(ui.minify(ui.ILLUS_DONE if st.session_state.get("result") else ui.ILLUS_SEARCH),
                      unsafe_allow_html=True)

    status_slot = st.container()
    if clicked and (blocked := service.check_quota(st.session_state)):
        status_slot.error(blocked)
        clicked = False
    if clicked:
        with status_slot, st.status("Working...", expanded=True) as status:
            def on_update(node, state):
                extra = f" ({len(state.get('issues', []))} issue(s) found)" if node == "check" else ""
                status.write(f"✓ {service.LABELS[node]}{extra}")
            try:
                st.session_state["result"] = asyncio.run(
                    service.run(topic.strip(), skip_social=not social, on_update=on_update))
                service.count_run(st.session_state)
                if service.public_mode():       # nothing is saved on the server; history lives in this tab
                    st.session_state.setdefault("history", []).insert(0, st.session_state["result"])
                status.update(label="Done", state="complete", expanded=False)
                slot.markdown(ui.minify(ui.ILLUS_DONE), unsafe_allow_html=True)
            except Exception as e:
                st.session_state.pop("result", None)
                status.update(label="Failed", state="error")
                st.error(service.cause(e))
    if st.session_state.get("result"):
        render_result(st.session_state["result"])


if __name__ == "__main__":
    render()
