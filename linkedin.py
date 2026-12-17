"""LinkedIn publishing via the official Share on LinkedIn API (w_member_social).

Two modes, chosen by the CONTENTFLOW_PUBLIC env var:
  local  (default)  your own account. Run once: python linkedin.py auth. Token in .linkedin.json
  public            every visitor connects THEIR OWN account. Tokens live only in that visitor's
                    session memory, never on disk, never shared between visitors.
"""
import hashlib
import hmac
import json
import os
import secrets
import sys
import time
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

import httpx
from dotenv import load_dotenv

HERE = Path(__file__).parent
TOKEN_FILE = HERE / ".linkedin.json"          # local mode only: never commit it
LOG_FILE = HERE / "output" / "published.json"  # local mode only
PORT = 8914
LOCAL_REDIRECT = f"http://localhost:{PORT}/callback"
MAX_CHARS = 3000                                # LinkedIn's post limit
STATE_TTL = 1800                                # a login attempt is valid for 30 minutes
AUTH_URL = "https://www.linkedin.com/oauth/v2/authorization"
TOKEN_URL = "https://www.linkedin.com/oauth/v2/accessToken"


class PublishError(Exception):
    pass


def http() -> httpx.Client:                      # tests replace this with a mock transport
    # Retries cover flaky connections. Set LINKEDIN_IPV4=1 if IPv6 on your network is broken.
    kw = {"local_address": "0.0.0.0"} if os.getenv("LINKEDIN_IPV4") else {}
    return httpx.Client(timeout=httpx.Timeout(60, connect=30),
                        transport=httpx.HTTPTransport(retries=3, **kw))


NET_HELP = ("Could not reach LinkedIn ({e}). This is your network, not your app settings: "
            "turn off any VPN, try a phone hotspot, or set LINKEDIN_IPV4=1 and retry.")


def public_mode() -> bool:
    load_dotenv(HERE / ".env")
    return bool(os.getenv("CONTENTFLOW_PUBLIC"))


def redirect_uri() -> str:
    if not public_mode():
        return LOCAL_REDIRECT
    uri = os.getenv("LINKEDIN_REDIRECT_URI")
    if not uri:
        raise PublishError("LINKEDIN_REDIRECT_URI is missing (the public URL of this app).")
    return uri


def _creds() -> tuple[str, str]:
    load_dotenv(HERE / ".env")
    cid, secret = os.getenv("LINKEDIN_CLIENT_ID"), os.getenv("LINKEDIN_CLIENT_SECRET")
    if not cid or not secret:
        raise PublishError("LINKEDIN_CLIENT_ID and LINKEDIN_CLIENT_SECRET are missing")
    return cid, secret


def auth_url(client_id: str, state: str, redirect: str = LOCAL_REDIRECT) -> str:
    return AUTH_URL + "?" + urlencode({
        "response_type": "code", "client_id": client_id, "redirect_uri": redirect,
        "state": state, "scope": "openid profile w_member_social"})


def exchange(code: str, redirect: str) -> dict:
    """Login code -> token + who the member is. Nothing is written anywhere."""
    cid, secret = _creds()
    try:
        with http() as c:
            r = c.post(TOKEN_URL, data={"grant_type": "authorization_code", "code": code,
                                        "redirect_uri": redirect, "client_id": cid,
                                        "client_secret": secret})
            if r.status_code != 200:
                raise PublishError(f"Token exchange failed ({r.status_code}): {r.text[:200]}")
            token = r.json()
            me = c.get("https://api.linkedin.com/v2/userinfo",
                       headers={"Authorization": f"Bearer {token['access_token']}"})
            if me.status_code != 200:
                raise PublishError(f"Could not read your profile ({me.status_code}): {me.text[:200]}")
    except httpx.TransportError as e:
        raise PublishError(NET_HELP.format(e=type(e).__name__))
    info = me.json()
    return {"access_token": token["access_token"], "member_urn": f"urn:li:person:{info['sub']}",
            "name": info.get("name", ""), "expires_at": time.time() + int(token.get("expires_in", 0))}


# ---------- public mode: signed state + short-lived stash ----------
def _secret() -> bytes:
    load_dotenv(HERE / ".env")
    key = os.getenv("APP_SECRET")
    if not key:
        raise PublishError("APP_SECRET is missing (any long random string).")
    return key.encode()


def make_state(stash_id: str) -> str:
    payload = f"{stash_id}.{int(time.time()) + STATE_TTL}"
    return payload + "." + hmac.new(_secret(), payload.encode(), hashlib.sha256).hexdigest()[:32]


def read_state(state: str) -> str:
    """Rejects tampered, forged or expired states. Returns the stash id."""
    payload, _, sig = state.rpartition(".")
    good = hmac.new(_secret(), payload.encode(), hashlib.sha256).hexdigest()[:32]
    stash_id, _, expires = payload.partition(".")
    if not payload or not hmac.compare_digest(sig, good) or not expires.isdigit() or int(expires) < time.time():
        raise PublishError("This login link is invalid or expired. Click Connect LinkedIn again.")
    return stash_id


_STASH: dict[str, tuple[float, object]] = {}   # keeps your article while you visit linkedin.com


def stash_put(obj) -> str:
    now = time.time()
    for k in [k for k, (t, _) in _STASH.items() if now - t > STATE_TTL]:
        del _STASH[k]
    if len(_STASH) >= 200:                      # never grow without bound
        del _STASH[min(_STASH, key=lambda k: _STASH[k][0])]
    key = secrets.token_urlsafe(16)
    _STASH[key] = (now, obj)
    return key


def stash_pop(key: str):
    item = _STASH.pop(key, None)
    return item[1] if item and time.time() - item[0] <= STATE_TTL else None


def login_url(result=None) -> str:
    cid, _ = _creds()
    return auth_url(cid, make_state(stash_put(result)), redirect_uri())


def finish_login(code: str, state: str) -> tuple[dict, object]:
    stash_id = read_state(state)
    return exchange(code, redirect_uri()), stash_pop(stash_id)


# ---------- local mode ----------
def connect() -> None:
    """Browser login once on your own machine; stores the token in .linkedin.json."""
    cid, _ = _creds()
    state, result = secrets.token_urlsafe(16), {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            result.update({k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()})
            msg = (f"LinkedIn refused: {result.get('error_description') or result['error']}"
                   if "error" in result else "Connected. You can close this tab.")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(msg.encode())

        def log_message(self, *a):
            pass

    server = HTTPServer(("localhost", PORT), Handler)
    server.timeout = 240
    webbrowser.open(auth_url(cid, state))
    print("Waiting for you to approve in the browser...")
    server.handle_request()
    server.server_close()
    if result.get("state") != state or "code" not in result:   # also rejects forged callbacks
        raise PublishError(f"Login failed: {result.get('error_description') or 'no valid response'}")
    TOKEN_FILE.write_text(json.dumps(exchange(result["code"], LOCAL_REDIRECT)), encoding="utf-8")


# ---------- publishing ----------
def connection_status(token: dict | None = None) -> tuple[bool, str]:
    """token=None means local mode (the .linkedin.json file); pass the visitor's token in public mode."""
    if token is None and not public_mode():
        if not TOKEN_FILE.exists():
            return False, "Not connected. Run `python linkedin.py auth` once."
        token = json.loads(TOKEN_FILE.read_text())
    if token is None:
        return False, "Connect your LinkedIn account to post."
    if token["expires_at"] < time.time():
        return False, "Your LinkedIn login expired. Connect again."
    return True, "Connected"


_MEM_LOG: dict[str, list] = {}   # public mode: per-member duplicate and daily-cap records


def publish(text: str, token: dict | None = None, unresolved_issues: bool = False) -> dict:
    """Posts text as the member who owns `token`. Every guard raises PublishError with a plain reason."""
    text = text.strip()
    if not text:
        raise PublishError("The post is empty.")
    if len(text) > MAX_CHARS:
        raise PublishError(f"The post is {len(text)} characters (LinkedIn allows {MAX_CHARS}).")
    if unresolved_issues:
        raise PublishError("The fact-check still has unresolved issues. Fix or rerun before posting.")
    ok, why = connection_status(token)
    if not ok:
        raise PublishError(why)
    local = token is None
    tok = json.loads(TOKEN_FILE.read_text()) if local else token
    log = (json.loads(LOG_FILE.read_text()) if LOG_FILE.exists() else []) if local \
        else _MEM_LOG.setdefault(tok["member_urn"], [])
    digest = hashlib.sha256(text.encode()).hexdigest()
    today = datetime.now(timezone.utc).date().isoformat()
    if any(e["sha"] == digest for e in log):
        raise PublishError("This exact text was already posted.")
    cap = int(os.getenv("LINKEDIN_DAILY_CAP", "5"))
    if sum(e["at"][:10] == today for e in log) >= cap:
        raise PublishError(f"Daily cap of {cap} posts reached (LINKEDIN_DAILY_CAP).")

    body = {"author": tok["member_urn"], "lifecycleState": "PUBLISHED",
            "specificContent": {"com.linkedin.ugc.ShareContent": {
                "shareCommentary": {"text": text}, "shareMediaCategory": "NONE"}},
            "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"}}
    try:
        with http() as c:
            r = c.post("https://api.linkedin.com/v2/ugcPosts", json=body, headers={
                "Authorization": f"Bearer {tok['access_token']}",
                "X-Restli-Protocol-Version": "2.0.0"})
    except httpx.TransportError as e:
        raise PublishError(NET_HELP.format(e=type(e).__name__))
    if r.status_code != 201:
        raise PublishError(f"LinkedIn rejected the post ({r.status_code}): {r.text[:300]}")
    urn = r.headers.get("x-restli-id", "")
    entry = {"sha": digest, "urn": urn, "at": datetime.now(timezone.utc).isoformat()}
    if local:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        LOG_FILE.write_text(json.dumps(log + [entry]))
    else:
        log.append(entry)
    return {"urn": urn, "url": f"https://www.linkedin.com/feed/update/{urn}/"}


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["auth"]:
            connect()
            print("Connected.")
        else:
            print(connection_status()[1])
    except PublishError as e:
        sys.exit(f"Error: {e}")
