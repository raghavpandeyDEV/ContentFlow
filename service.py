"""Shared by the web app and the CLI: runs the pipeline, saves runs, formats output."""
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from llm import has_key, key_name, make_model
from langchain_mcp_adapters.client import MultiServerMCPClient

from graph import build_graph

HERE = Path(__file__).parent
RUNS = HERE / "output" / "runs"
LABELS = {"research": "Researched sources", "write": "Wrote the draft",
          "check": "Fact-checked", "revise": "Revised the draft",
          "strip": "Removed sentences it could not support", "edit": "Edited", "social": "Wrote social posts"}


def public_mode() -> bool:
    """On the public site nothing is saved to disk, and each visitor only sees their own runs."""
    load_dotenv(HERE / ".env")
    return bool(os.getenv("CONTENTFLOW_PUBLIC"))


_DAILY = {"date": "", "n": 0}


def check_quota(session: dict) -> str | None:
    """Public site only: stops one visitor, or everyone together, from burning your API limits."""
    if not public_mode():
        return None
    per_session = int(os.getenv("MAX_RUNS_PER_SESSION", "3"))
    per_day = int(os.getenv("MAX_RUNS_PER_DAY", "150"))
    today = datetime.now().strftime("%Y-%m-%d")
    if _DAILY["date"] != today:
        _DAILY.update(date=today, n=0)
    if session.get("runs_used", 0) >= per_session:
        return f"Demo limit reached: {per_session} articles per visit. Run it locally for more."
    if _DAILY["n"] >= per_day:
        return "The demo has reached its daily limit. Please try again tomorrow."
    return None


def count_run(session: dict) -> None:
    session["runs_used"] = session.get("runs_used", 0) + 1
    _DAILY["n"] += 1


def cause(e: BaseException) -> str:
    while getattr(e, "exceptions", None):
        e = e.exceptions[0]
    return f"{type(e).__name__}: {e}"


def missing_keys() -> list[str]:
    load_dotenv(HERE / ".env")
    return ([] if has_key() else [key_name()]) + ([] if os.getenv("TAVILY_API_KEY") else ["TAVILY_API_KEY"])


def parse_notes(notes: str) -> list[tuple[int, str, str]]:
    out = []
    for line in notes.splitlines():
        m = re.match(r"^\[(\d+)\]\s*(.*?)\s*\((https?://[^\s)]+)\)\s*$", line.strip())
        if m:
            out.append((int(m.group(1)), m.group(2), m.group(3)))
    return out


def link_citations(article: str, notes: str) -> str:
    """Turn [3] into a clickable link to that fact's source."""
    urls = {n: u.replace(")", "%29") for n, _, u in parse_notes(notes)}
    return re.sub(r"\[(\d+)\]",
                  lambda m: f"[\\[{m.group(1)}\\]]({urls[int(m.group(1))]})"
                  if int(m.group(1)) in urls else m.group(0), article)


def format_status(result: dict) -> str:
    left, removed = result["issues"], result.get("removed", [])
    note = f" {len(removed)} sentence(s) that stayed unsupported were removed." if removed else ""
    if not left:
        return f"Fact-check: clean after {result['revisions']} revision(s).{note}"
    return (f"Fact-check: {len(left)} issue(s) UNRESOLVED after {result['revisions']} revision(s).{note}\n"
            + "\n".join(f"- {i['quote']}: {i['problem']}" for i in left))


def to_markdown(result: dict) -> str:
    parts = [result["final"]]
    s = result.get("social")
    if s:
        parts.append("## LinkedIn\n" + s["linkedin"])
        parts.append("## Thread\n" + "\n\n".join(f"{i}/ {t}" for i, t in enumerate(s["thread"], 1)))
        parts.append("## Summary\n" + s["summary"])
        if s["warnings"]:
            parts.append("WARNINGS: " + "; ".join(s["warnings"]))
    parts.append("## " + format_status(result))
    parts.append("## Research notes\n" + result["notes"])
    return "\n\n---\n".join(parts) + "\n"


def save_run(result: dict) -> None:
    RUNS.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^a-z0-9]+", "-", result["topic"].lower()).strip("-")[:40]
    base = RUNS / f"{result['created'].replace(':', '').replace('-', '').replace(' ', '-')}-{name}"
    base.with_suffix(".json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    base.with_suffix(".md").write_text(to_markdown(result), encoding="utf-8")


def list_runs() -> list[dict]:
    runs = []
    for p in sorted(RUNS.glob("*.json"), reverse=True) if RUNS.exists() else []:
        try:
            run = json.loads(p.read_text(encoding="utf-8"))
            run["_path"] = str(p)
            runs.append(run)
        except ValueError:
            pass  # skip a damaged file instead of breaking the whole list
    return runs


def delete_run(run: dict) -> None:
    p = Path(run["_path"])
    p.unlink(missing_ok=True)
    p.with_suffix(".md").unlink(missing_ok=True)


def split_title(final: str, topic: str) -> tuple[str, str]:
    """('# Title' first line) -> (title, body). Falls back to the topic."""
    first, _, rest = final.strip().partition("\n")
    if first.startswith("# "):
        return first[2:].strip(), rest.strip()
    return topic.strip().rstrip("?").capitalize(), final.strip()


def domain(url: str) -> str:
    return re.sub(r"^https?://(www\.)?", "", url).split("/")[0]


async def run(topic: str, skip_social: bool = False, on_update=None) -> dict:
    load_dotenv(HERE / ".env")
    client = MultiServerMCPClient({"search": {
        "command": sys.executable, "args": [str(HERE / "search_server.py")],
        "transport": "stdio",
        "env": {"TAVILY_API_KEY": os.getenv("TAVILY_API_KEY", "")}}})   # hosts pass keys as env vars
    tools = await client.get_tools()
    model = make_model("main", retries=4)
    graph = build_graph(model, tools)

    state, started = {"topic": topic}, time.time()
    async for chunk in graph.astream({"topic": topic, "skip_social": skip_social},
                                     stream_mode="updates"):
        for node, update in chunk.items():
            state.update(update or {})
            if on_update:
                on_update(node, state)
    result = {"topic": topic, "created": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
              "seconds": round(time.time() - started), "notes": state["notes"],
              "final": state["final"], "revisions": state["revisions"],
              "issues": [i.model_dump() for i in state["issues"]],
              "removed": state.get("removed", []), "titles": state.get("titles", {}),
              "social": state.get("social") or None}
    if not public_mode():
        save_run(result)
    return result
