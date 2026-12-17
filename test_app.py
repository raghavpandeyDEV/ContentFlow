"""Offline: every page renders, results show, history opens and deletes (no keys, no network)."""
import tempfile
from pathlib import Path

from streamlit.testing.v1 import AppTest

import agents
import service

service.RUNS = Path(tempfile.mkdtemp())
NOTES = "[1] Vector DBs index embeddings (https://a.test/1)\n[2] ANN search trades accuracy for speed (https://b.test/2)"
RESULT = {"topic": "how do vector dbs work?", "created": "2026-12-17 10:00:00", "seconds": 42, "notes": NOTES,
          "final": "# Vector Databases Explained\n\nThey index embeddings [1]. They use ANN search [2].",
          "revisions": 1, "issues": [], "removed": [], "titles": {"https://a.test/1": "What is a vector DB - A"},
          "social": {"linkedin": "Post", "thread": ["a", "b", "c", "d"], "summary": "S", "warnings": []}}

# --- helpers
assert service.split_title(RESULT["final"], "x") == ("Vector Databases Explained", "They index embeddings [1]. They use ANN search [2].")
assert service.split_title("No heading here.", "how do dbs work?") == ("How do dbs work", "No heading here.")
assert agents.titles_from_evidence("Title A\nhttps://a.test/1\nsnippet\n\nTitle B\nhttps://b.test/2/\nsnip") == \
    {"https://a.test/1": "Title A", "https://b.test/2": "Title B"}
linked = service.link_citations(RESULT["final"], NOTES)
assert "[\\[1\\]](https://a.test/1)" in linked and "[\\[2\\]](https://b.test/2)" in linked
assert service.link_citations("Claim [9].", NOTES) == "Claim [9]."


def generate():
    from views import generate as g
    g.render()


def history():
    from views import history as h
    h.render()


def static_pages():
    from views import eval_results, how_it_works
    how_it_works.render()
    eval_results.render()


at = AppTest.from_function(generate, default_timeout=30).run()          # empty state
assert not at.exception, at.exception

at = AppTest.from_function(generate, default_timeout=30)
at.session_state["result"] = RESULT
at.run()
assert not at.exception, at.exception
html = " ".join(m.value for m in at.markdown)
assert "Vector Databases Explained" in html and "What is a vector DB - A" in html   # title + source title
assert "cf-tile" in html and "clean after 1 revision" in html and "https://b.test/2" in html
assert at.tabs[0].label == "Article" and len(at.tabs) == 4

at = AppTest.from_function(static_pages, default_timeout=30).run()
assert not at.exception, at.exception
assert "Pipeline" in " ".join(m.value for m in at.markdown)

service.save_run(RESULT)
at = AppTest.from_function(history, default_timeout=30).run()
assert not at.exception, at.exception
assert "Vector Databases Explained" in " ".join(m.value for m in at.markdown)
at.button(key="del_0").click().run()                                        # delete removes the files
assert not at.exception and service.list_runs() == [] and not list(service.RUNS.glob("*"))
print("app ok")
