"""Look and feel: neon dark theme, cards, icons, illustrations. No extra packages."""
import html as _html
import json

import streamlit as st
import streamlit.components.v1 as components


def esc(s) -> str:
    return _html.escape(str(s), quote=True).replace("$", "&#36;")   # "$" would start LaTeX


def minify(s: str) -> str:
    """One line, so markdown never mistakes indented HTML for a code block."""
    return " ".join(line.strip() for line in s.splitlines() if line.strip())


def md(s: str) -> None:
    st.markdown(minify(s), unsafe_allow_html=True)


PATHS = {
    "doc": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/>',
    "refresh": '<path d="M20 11a8 8 0 0 0-14.9-3M4 5v4h4M4 13a8 8 0 0 0 14.9 3M20 19v-4h-4"/>',
    "warn": '<path d="M12 3 2 20h20z"/><path d="M12 10v5M12 18h.01"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "link": '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
    "chat": '<path d="M4 5h16v11H9l-5 4z"/>',
    "check": '<path d="M5 13l4 4L19 7"/>',
    "ext": '<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
    "share": '<path d="M4 12v7h16v-7M12 3v12M8 7l4-4 4 4"/>',
    "shield": '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M9 12l2 2 4-4"/>',
}


def icon(name: str, color: str = "#a78bfa", size: int = 22) -> str:
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" '
            f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{PATHS[name]}</svg>')


LOGO = """<svg width="62" height="62" viewBox="0 0 64 64"><defs><linearGradient id="lg" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="#60a5fa"/><stop offset="1" stop-color="#a855f7"/></linearGradient></defs>
<circle cx="28" cy="28" r="15" fill="rgba(99,102,241,.18)" stroke="url(#lg)" stroke-width="4"/>
<path d="M39 39l14 14" stroke="url(#lg)" stroke-width="6" stroke-linecap="round"/>
<path d="M22 28l5 5 9-10" stroke="#c4b5fd" stroke-width="3" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
<path d="M10 8l1.6 4.4L16 14l-4.4 1.6L10 20l-1.6-4.4L4 14l4.4-1.6z" fill="#a78bfa"/>
<path d="M54 10l1.2 3.3L58.5 14.5l-3.3 1.2L54 19l-1.2-3.3L49.5 14.5l3.3-1.2z" fill="#60a5fa"/></svg>"""

ILLUS_SEARCH = """<svg width="150" height="130" viewBox="0 0 150 130"><defs>
<linearGradient id="db" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#60a5fa"/><stop offset="1" stop-color="#8b5cf6"/></linearGradient>
<linearGradient id="mg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#a78bfa"/><stop offset="1" stop-color="#6366f1"/></linearGradient></defs>
<g fill="url(#db)"><path d="M20 22v70c0 8 17 14 38 14s38-6 38-14V22z"/><ellipse cx="58" cy="22" rx="38" ry="14" fill="#93c5fd"/></g>
<path d="M20 46c0 8 17 14 38 14s38-6 38-14M20 70c0 8 17 14 38 14s38-6 38-14" stroke="#1e1b4b" stroke-opacity=".5" stroke-width="3" fill="none"/>
<rect x="62" y="56" width="42" height="38" rx="6" fill="url(#mg)" opacity=".92"/>
<path d="M70 68h26M70 76h20M70 84h14" stroke="#ddd6fe" stroke-width="3" stroke-linecap="round"/>
<circle cx="102" cy="84" r="17" fill="rgba(147,197,253,.18)" stroke="#a78bfa" stroke-width="6"/>
<path d="M114 97l16 16" stroke="#a78bfa" stroke-width="8" stroke-linecap="round"/>
<path d="M128 18l2 5.5 5.5 2-5.5 2-2 5.5-2-5.5-5.5-2 5.5-2z" fill="#a78bfa"/></svg>"""

ILLUS_DONE = """<svg width="150" height="130" viewBox="0 0 150 130"><defs>
<linearGradient id="dc" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#60a5fa"/><stop offset="1" stop-color="#6366f1"/></linearGradient></defs>
<rect x="28" y="10" width="76" height="98" rx="10" fill="url(#dc)"/>
<path d="M44 38h44M44 52h44M44 66h44M44 80h28" stroke="#dbeafe" stroke-width="5" stroke-linecap="round"/>
<circle cx="108" cy="92" r="22" fill="#10b981" stroke="#a7f3d0" stroke-width="4"/>
<path d="M97 92l8 8 14-16" stroke="#fff" stroke-width="6" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
<path d="M128 14l2 5.5 5.5 2-5.5 2-2 5.5-2-5.5-5.5-2 5.5-2z" fill="#a78bfa"/></svg>"""

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"], .stApp {font-family: 'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif;}
.stApp {background: radial-gradient(1100px 560px at 8% -8%, rgba(99,102,241,.28), transparent 60%), radial-gradient(900px 500px at 100% 0%, rgba(168,85,247,.22), transparent 55%), linear-gradient(160deg, #080820, #120d34 60%, #1a0f42);}
header[data-testid="stHeader"] {background: transparent;}
.block-container {max-width: 1060px; padding-top: 2rem; padding-bottom: 4rem;}
.cf-header {display: flex; align-items: center; gap: 1rem; margin-bottom: .6rem;}
.cf-title {font-size: 2.3rem; font-weight: 800; color: #fff; line-height: 1.1;}
.cf-title span {background: linear-gradient(90deg, #60a5fa, #c084fc); -webkit-background-clip: text; background-clip: text; color: transparent;}
.cf-tag {color: #a5a8d6; font-size: .95rem; margin-top: .2rem;}
.cf-page-title {font-size: 1.5rem; font-weight: 700; color: #fff; margin: .6rem 0 .2rem;}
.cf-page-sub {color: #a5a8d6; margin-bottom: 1rem;}
.st-key-nav {margin: .4rem 0 1.2rem;}
.st-key-nav [data-testid="stHorizontalBlock"] {gap: .6rem; flex-wrap: wrap;}
.st-key-nav [data-testid="stColumn"] {flex: 0 0 auto !important; width: auto !important; min-width: 0 !important;}
.st-key-nav a {border-radius: 999px; padding: .4rem 1rem; background: rgba(255,255,255,.04); border: 1px solid rgba(139,92,246,.28); color: #d4d4ff; text-decoration: none;}
.st-key-nav a:hover {border-color: #a78bfa; color: #fff;}
.st-key-nav a[aria-current="page"] {background: linear-gradient(135deg, #8b5cf6, #6366f1); border-color: transparent; color: #fff; box-shadow: 0 0 18px rgba(139,92,246,.45);}
[class*="st-key-card_"], .st-key-topic_card {background: rgba(22,20,66,.55); border: 1px solid rgba(139,92,246,.3); border-radius: 20px; padding: 1.3rem 1.5rem; box-shadow: 0 0 28px rgba(99,102,241,.14); margin-bottom: 1rem;}
.cf-label {display: flex; align-items: center; gap: .5rem; font-weight: 600; color: #fff; margin-bottom: .5rem;}
.cf-card-title {display: flex; align-items: center; gap: .7rem; font-size: 1.25rem; font-weight: 700; color: #fff;}
.cf-muted {color: #a5a8d6; font-size: .92rem;}
.cf-tiles {display: grid; grid-template-columns: repeat(4, 1fr); gap: .9rem; margin: 1.1rem 0;}
.cf-tile {background: rgba(22,20,66,.55); border: 1px solid rgba(139,92,246,.22); border-radius: 16px; padding: .9rem 1rem;}
.cf-tile .lbl {color: #c7c9f0; font-size: .9rem; margin-top: .5rem;}
.cf-tile .val {color: #fff; font-size: 1.9rem; font-weight: 700;}
.cf-banner {display: flex; align-items: center; gap: .8rem; border-radius: 16px; padding: .9rem 1.2rem; margin-bottom: 1.2rem; font-weight: 600;}
.cf-banner.ok {background: linear-gradient(90deg, rgba(16,185,129,.22), rgba(16,185,129,.06)); border: 1px solid rgba(52,211,153,.45); color: #6ee7b7;}
.cf-banner.bad {background: linear-gradient(90deg, rgba(245,158,11,.22), rgba(245,158,11,.06)); border: 1px solid rgba(251,191,36,.45); color: #fcd34d;}
.cf-banner ul {margin: .4rem 0 0 1.1rem; font-weight: 400; color: #fde68a;}
.cf-dot {width: 30px; height: 30px; border-radius: 50%; display: flex; align-items: center; justify-content: center; flex: none;}
.ok .cf-dot {background: #10b981;} .bad .cf-dot {background: #f59e0b;}
.cf-src {display: flex; align-items: center; gap: .9rem; background: rgba(255,255,255,.035); border: 1px solid rgba(139,92,246,.18); border-radius: 14px; padding: .7rem .9rem; margin-bottom: .6rem;}
.cf-num {width: 38px; height: 38px; border-radius: 50%; background: rgba(99,102,241,.25); border: 1px solid rgba(139,92,246,.5); color: #fff; font-weight: 700; display: flex; align-items: center; justify-content: center; flex: none;}
.cf-src .t {color: #fff; font-weight: 600;} .cf-src a {color: #7aa2ff; font-size: .85rem; word-break: break-all;}
.cf-src .f {color: #a5a8d6; font-size: .85rem; margin-top: .15rem;} .cf-src .grow {flex: 1; min-width: 0;}
.cf-chip {display: inline-block; background: rgba(99,102,241,.18); border: 1px solid rgba(139,92,246,.35); color: #ddd6fe; border-radius: 999px; padding: .1rem .7rem; font-size: .8rem; margin: .3rem .4rem 0 0;}
.cf-flow {display: flex; flex-wrap: wrap; align-items: center; gap: .5rem; margin: .5rem 0 1rem;}
.cf-node {background: rgba(99,102,241,.2); border: 1px solid rgba(139,92,246,.5); border-radius: 12px; padding: .5rem .9rem; color: #fff; font-weight: 600;}
.cf-node.gate {background: rgba(16,185,129,.2); border-color: rgba(52,211,153,.5);}
.cf-arrow {color: #a78bfa; font-size: 1.2rem;}
.cf-bar {height: 12px; border-radius: 999px; background: rgba(255,255,255,.08); overflow: hidden; margin: .3rem 0 .8rem;}
.cf-bar div {height: 100%; border-radius: 999px; background: linear-gradient(90deg, #60a5fa, #a855f7);}
.cf-table {width: 100%; border-collapse: collapse; font-size: .9rem; color: #e8e8ff;}
.cf-table th, .cf-table td {text-align: left; padding: .45rem .6rem; border-bottom: 1px solid rgba(139,92,246,.18);}
div[data-baseweb="input"], div[data-baseweb="textarea"] {background: rgba(255,255,255,.05) !important; border: 1px solid rgba(139,92,246,.35) !important; border-radius: 12px !important;}
div[data-baseweb="input"] input, div[data-baseweb="textarea"] textarea {background: transparent !important; color: #fff !important;}
button[kind="primary"], [data-testid="stBaseButton-primary"] {background: linear-gradient(135deg, #a855f7, #6366f1) !important; border: none !important; color: #fff !important; border-radius: 12px !important; font-weight: 600 !important; box-shadow: 0 0 20px rgba(139,92,246,.5);}
button[kind="secondary"], [data-testid="stBaseButton-secondary"] {background: rgba(255,255,255,.05) !important; border: 1px solid rgba(139,92,246,.35) !important; color: #e8e8ff !important; border-radius: 12px !important;}
.stTabs [data-baseweb="tab-list"] {gap: .5rem; border-bottom: none;}
.stTabs [data-baseweb="tab"] {background: rgba(255,255,255,.04); border-radius: 12px; padding: .5rem 1.2rem; color: #c7c9f0;}
.stTabs [aria-selected="true"] {background: rgba(139,92,246,.2); color: #fff; box-shadow: inset 0 -2px 0 #a855f7;}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {display: none;}
.st-key-card_article a {color: #7aa2ff;}
[data-testid="stStatus"] {background: rgba(22,20,66,.55); border: 1px solid rgba(139,92,246,.3); border-radius: 16px;}
@media (max-width: 760px) {.cf-tiles {grid-template-columns: repeat(2, 1fr);} .cf-title {font-size: 1.7rem;}}
"""


def inject_css() -> None:
    st.markdown("<style>" + minify(CSS) + "</style>", unsafe_allow_html=True)


def header() -> None:
    md(f'<div class="cf-header">{LOGO}<div><div class="cf-title">Content<span>Flow</span></div>'
       f'<div class="cf-tag">Research &bull; Verify &bull; Publish</div></div></div>')


def page_title(title: str, sub: str = "") -> None:
    md(f'<div class="cf-page-title">{esc(title)}</div><div class="cf-page-sub">{esc(sub)}</div>')


def tiles(sources: int, revisions: int, issues: int, seconds: int) -> None:
    items = [("doc", "#a78bfa", "Sources", sources), ("refresh", "#34d399", "Revisions", revisions),
             ("warn", "#fbbf24", "Unresolved Issues", issues), ("clock", "#60a5fa", "Time", f"{seconds}s")]
    md('<div class="cf-tiles">' + "".join(
        f'<div class="cf-tile">{icon(n, c, 28)}<div class="lbl">{esc(lbl)}</div><div class="val">{esc(v)}</div></div>'
        for n, c, lbl, v in items) + "</div>")


def banner(ok: bool, text: str, items: list[str] | None = None) -> None:
    glyph = icon("check", "#fff", 18) if ok else icon("warn", "#fff", 18)
    extra = "<ul>" + "".join(f"<li>{esc(i)}</li>" for i in items) + "</ul>" if items else ""
    md(f'<div class="cf-banner {"ok" if ok else "bad"}"><div class="cf-dot">{glyph}</div>'
       f'<div><div>{esc(text)}</div>{extra}</div></div>')


def copy_button(text: str, key: str) -> None:
    safe = json.dumps(text).replace("</", "<\\/")
    try:
        components.html(f"""<style>body{{margin:0;background:transparent}}
button{{font:600 13px Inter,system-ui,sans-serif;color:#ddd6fe;background:rgba(255,255,255,.06);
border:1px solid rgba(139,92,246,.45);border-radius:999px;padding:7px 16px;cursor:pointer}}
button:hover{{border-color:#a78bfa;color:#fff}}</style>
<button id="b" data-k="{esc(key)}">Copy</button>
<script>const t={safe};const b=document.getElementById('b');
b.onclick=async()=>{{try{{await navigator.clipboard.writeText(t)}}catch(e){{const a=document.createElement('textarea');
a.value=t;document.body.appendChild(a);a.select();document.execCommand('copy');a.remove()}}
b.textContent='Copied';setTimeout(()=>b.textContent='Copy',1500)}}</script>""", height=44)
    except Exception:  # components.html is deprecated; Streamlit's own code box has a copy icon
        with st.expander("Copy text"):
            st.code(text, language=None)
