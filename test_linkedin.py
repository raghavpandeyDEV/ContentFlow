"""Offline: local mode guards, public mode isolation between visitors, login state signing."""
import json
import os
import tempfile
import time
from pathlib import Path

import httpx
from streamlit.testing.v1 import AppTest

import linkedin
import service

tmp = Path(tempfile.mkdtemp())
linkedin.TOKEN_FILE, linkedin.LOG_FILE = tmp / "tok.json", tmp / "out" / "published.json"
for k in ("CONTENTFLOW_PUBLIC", "LINKEDIN_DAILY_CAP"):
    os.environ.pop(k, None)
sent = []


def handler(request: httpx.Request) -> httpx.Response:
    sent.append(request)
    if request.url.path.endswith("accessToken"):
        return httpx.Response(200, json={"access_token": "tokX", "expires_in": 3600})
    if request.url.path.endswith("userinfo"):
        return httpx.Response(200, json={"sub": "abc", "name": "Ada Lovelace"})
    return httpx.Response(201, headers={"x-restli-id": "urn:li:share:123"})


mock = lambda h=handler: (lambda: httpx.Client(transport=httpx.MockTransport(h)))
linkedin.http = mock()


def fails(text, **kw):
    try:
        linkedin.publish(text, **kw)
    except linkedin.PublishError as e:
        return str(e)
    raise SystemExit(f"expected a block for {text!r}")


# ---------- local mode ----------
assert "Not connected" in fails("hello")
linkedin.TOKEN_FILE.write_text(json.dumps({"access_token": "tok", "member_urn": "urn:li:person:me",
                                           "name": "Me", "expires_at": time.time() + 3600}))
assert "empty" in fails("   ") and "characters" in fails("x" * 3001)
assert "unresolved" in fails("hello", unresolved_issues=True) and not sent
done = linkedin.publish("My first post (with parentheses)")
body = json.loads(sent[0].content)
assert sent[0].url == "https://api.linkedin.com/v2/ugcPosts" and sent[0].headers["authorization"] == "Bearer tok"
assert body["author"] == "urn:li:person:me" and done["url"].endswith("urn:li:share:123/")
assert "already posted" in fails("My first post (with parentheses)")
os.environ["LINKEDIN_DAILY_CAP"] = "2"
linkedin.publish("second")
assert "Daily cap" in fails("third")
os.environ.pop("LINKEDIN_DAILY_CAP")
linkedin.http = mock(lambda r: httpx.Response(403, text="no scope"))
assert "403" in fails("fourth")


def down(request):
    raise httpx.ConnectTimeout("timed out")


linkedin.http = mock(down)
assert "network" in fails("fifth")
linkedin.http = mock()

# ---------- public mode ----------
os.environ.update(CONTENTFLOW_PUBLIC="1", APP_SECRET="s3cret-for-tests", LINKEDIN_CLIENT_ID="cid",
                  LINKEDIN_CLIENT_SECRET="csec", LINKEDIN_REDIRECT_URI="https://demo.example.app/")
assert "Connect" in fails("hello")                       # no token: never falls back to the owner's account
assert "not connected" not in linkedin.connection_status({"expires_at": time.time() + 99})[1].lower()

state = linkedin.make_state("stash1")
assert linkedin.read_state(state) == "stash1"
for bad in (state[:-1] + ("0" if state[-1] != "0" else "1"), "stash2." + state.split(".", 1)[1], "junk", ""):
    try:
        linkedin.read_state(bad)
        raise SystemExit(f"accepted a bad state: {bad!r}")
    except linkedin.PublishError:
        pass
linkedin.STATE_TTL = -5
expired = linkedin.make_state("old")
linkedin.STATE_TTL = 1800
try:
    linkedin.read_state(expired)
    raise SystemExit("accepted an expired state")
except linkedin.PublishError:
    pass

key = linkedin.stash_put({"final": "my article"})
assert linkedin.stash_pop(key) == {"final": "my article"} and linkedin.stash_pop(key) is None
for i in range(250):
    linkedin.stash_put(i)
assert len(linkedin._STASH) <= 200

url = linkedin.login_url({"final": "article"})
q = dict(x.split("=") for x in url.split("?")[1].split("&"))
assert q["client_id"] == "cid" and "demo.example.app" in q["redirect_uri"] and "w_member_social" in url
token, restored = linkedin.finish_login("code123", q["state"])
assert token["name"] == "Ada Lovelace" and token["member_urn"] == "urn:li:person:abc" and restored == {"final": "article"}
assert not Path(tmp / "tok.json").read_text().count("tokX")          # the visitor's token never touched the owner's file

alice = dict(token)
bob = {**token, "member_urn": "urn:li:person:bob", "access_token": "tokBob"}
sent.clear()
linkedin.publish("Same text", token=alice)
linkedin.publish("Same text", token=bob)                           # a different member may post the same text
assert [json.loads(r.content)["author"] for r in sent] == ["urn:li:person:abc", "urn:li:person:bob"]
assert [r.headers["authorization"] for r in sent] == ["Bearer tokX", "Bearer tokBob"]
assert "already posted" in fails("Same text", token=alice)
assert "expired" in fails("x", token={**alice, "expires_at": 1})
before = LOG = linkedin.LOG_FILE.read_text()
assert linkedin.LOG_FILE.read_text() == before                      # public posts are not written to the owner's log

# quotas
os.environ.update(MAX_RUNS_PER_SESSION="2", MAX_RUNS_PER_DAY="3")
sess = {}
assert service.check_quota(sess) is None
service.count_run(sess), service.count_run(sess)
assert "per visit" in service.check_quota(sess)
other = {}
service.count_run(other)
assert "daily limit" in service.check_quota({})

# the app: returning from LinkedIn connects the visitor and restores their article
RESULT = {"topic": "t", "created": "2026-12-17 10:00:00", "seconds": 5, "notes": "[1] f (https://a.test)",
          "final": "# T\n\nArt [1].", "revisions": 0, "issues": [], "removed": [], "titles": {},
          "social": {"linkedin": "Post", "thread": ["a", "b", "c", "d"], "summary": "S", "warnings": []}}
service.RUNS = tmp / "runs"
good = dict(x.split("=") for x in linkedin.login_url(RESULT).split("?")[1].split("&"))
at = AppTest.from_file("app.py", default_timeout=30)
at.query_params["code"], at.query_params["state"] = "code123", good["state"]
at.run()
assert not at.exception, at.exception
assert at.session_state["li_token"]["name"] == "Ada Lovelace" and at.session_state["result"]["final"] == RESULT["final"]
assert not list(service.RUNS.glob("*"))                              # nothing saved on the server in public mode

at = AppTest.from_file("app.py", default_timeout=30)                 # a forged callback is refused
at.query_params["code"], at.query_params["state"] = "evil", "stash.9999999999.deadbeef"
at.run()
assert not at.exception and "li_token" not in at.session_state

def page():
    from views import generate
    generate.render()


at = AppTest.from_function(page, default_timeout=30)                 # not connected: offers Connect, never posts
at.session_state["result"] = RESULT
at.run()
assert not at.exception and any("Connect your LinkedIn" in i.value for i in at.info)
assert any(b.label == "Connect LinkedIn" for b in at.button)

os.environ.pop("CONTENTFLOW_PUBLIC")
print("linkedin ok")
