"""Sign in with Google, Microsoft or GitHub (OAuth 2.0 / OpenID Connect, authorization-code flow with PKCE).

A provider is on only when its client ID and secret are set:

  GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET
  MICROSOFT_CLIENT_ID / MICROSOFT_CLIENT_SECRET   (MICROSOFT_TENANT: common | organizations | <your tenant id>)
  GITHUB_CLIENT_ID / GITHUB_CLIENT_SECRET

Register this redirect URL with each provider:  {PUBLIC_BASE_URL}/api/auth/sso/<google|microsoft|github>/callback

Who gets in
-----------
A provider account signs in as a staff member only once it is linked to that staff account: the staff member logs
in with their password and presses "Connect" on their profile. The link is by the provider's stable account id
(`sub`), never by email, because an email address can be changed or, with some providers, is not verified.

One shortcut for the first admin: ADMIN_EMAIL. A Google or GitHub account whose *verified* address is ADMIN_EMAIL
signs in as the ADMIN_USERNAME admin and is linked on the way. Microsoft is left out of this shortcut because its
`email` claim is not guaranteed to be verified.
"""

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from urllib.parse import urlencode

import httpx

from . import security

STATE_TTL = 600   # seconds a visitor has to finish signing in at the provider
TIMEOUT = 10


def _tenant() -> str:
    return (os.getenv("MICROSOFT_TENANT") or "common").strip()


PROVIDERS = {
    "google": {
        "name": "Google", "env": "GOOGLE",
        "authorize": lambda: "https://accounts.google.com/o/oauth2/v2/auth",
        "token": lambda: "https://oauth2.googleapis.com/token",
        "userinfo": "https://openidconnect.googleapis.com/v1/userinfo",
        "scope": "openid email profile",
    },
    "microsoft": {
        "name": "Microsoft", "env": "MICROSOFT",
        "authorize": lambda: f"https://login.microsoftonline.com/{_tenant()}/oauth2/v2.0/authorize",
        "token": lambda: f"https://login.microsoftonline.com/{_tenant()}/oauth2/v2.0/token",
        "userinfo": "https://graph.microsoft.com/oidc/userinfo",
        "scope": "openid email profile",
    },
    "github": {
        "name": "GitHub", "env": "GITHUB",
        "authorize": lambda: "https://github.com/login/oauth/authorize",
        "token": lambda: "https://github.com/login/oauth/access_token",
        "userinfo": "https://api.github.com/user",
        "scope": "read:user user:email",
    },
}


class SSOError(Exception):
    """Shown to the person signing in, so it never carries provider responses or tokens."""


def _creds(pid: str) -> tuple[str, str]:
    env = PROVIDERS[pid]["env"]
    return (os.getenv(f"{env}_CLIENT_ID") or "").strip(), (os.getenv(f"{env}_CLIENT_SECRET") or "").strip()


def enabled(pid: str) -> bool:
    return pid in PROVIDERS and all(_creds(pid))


def available() -> list[dict]:
    return [{"id": pid, "name": p["name"]} for pid, p in PROVIDERS.items() if enabled(pid)]


def admin_email() -> str:
    return (os.getenv("ADMIN_EMAIL") or "").strip().lower()


# ------------------------------------------------------------------ state cookie (signed, short-lived)
_STATE_KEY = hashlib.sha256(b"sso-state:" + security.MASTER_KEY).digest()


def pack_state(data: dict) -> str:
    raw = base64.urlsafe_b64encode(json.dumps({**data, "exp": int(time.time()) + STATE_TTL},
                                              separators=(",", ":")).encode()).decode().rstrip("=")
    return f"{raw}.{hmac.new(_STATE_KEY, raw.encode(), hashlib.sha256).hexdigest()}"


def unpack_state(cookie: str) -> dict | None:
    try:
        raw, sig = cookie.rsplit(".", 1)
        if not hmac.compare_digest(sig, hmac.new(_STATE_KEY, raw.encode(), hashlib.sha256).hexdigest()):
            return None
        data = json.loads(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)))
        return data if data.get("exp", 0) >= time.time() else None
    except Exception:
        return None


# ------------------------------------------------------------------ flow
def begin(pid: str, redirect_uri: str) -> tuple[str, dict]:
    """(URL to send the browser to, secrets to keep in the state cookie until the callback)."""
    client_id, _ = _creds(pid)
    p = PROVIDERS[pid]
    state, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    q = {"client_id": client_id, "redirect_uri": redirect_uri, "response_type": "code", "scope": p["scope"],
         "state": state, "code_challenge": challenge, "code_challenge_method": "S256"}
    if pid == "google":
        q["prompt"] = "select_account"
    if pid == "microsoft":
        q["prompt"] = "select_account"
        q["response_mode"] = "query"
    return f"{p['authorize']()}?{urlencode(q)}", {"p": pid, "s": state, "v": verifier}


def finish(pid: str, code: str, redirect_uri: str, verifier: str) -> dict:
    """Swap the code for a token and read who signed in: {subject, email, email_verified, name}."""
    client_id, secret = _creds(pid)
    p = PROVIDERS[pid]
    with httpx.Client(timeout=TIMEOUT, headers={"Accept": "application/json", "User-Agent": "astra-voice"}) as http:
        try:
            r = http.post(p["token"](), data={"grant_type": "authorization_code", "code": code,
                                              "redirect_uri": redirect_uri, "client_id": client_id,
                                              "client_secret": secret, "code_verifier": verifier})
            token = r.json().get("access_token") if r.status_code == 200 else None
            if not token:
                raise SSOError(f"{p['name']} did not accept the sign-in. Please try again.")
            auth = {"Authorization": f"Bearer {token}"}
            info = http.get(p["userinfo"], headers=auth)
            if info.status_code != 200:
                raise SSOError(f"Could not read your {p['name']} account. Please try again.")
            u = info.json()
            if pid == "github":
                return _github(http, auth, u)
        except httpx.HTTPError:
            raise SSOError(f"Could not reach {p['name']}. Please try again.")
    subject = str(u.get("sub") or "")
    if not subject:
        raise SSOError(f"{p['name']} did not say which account signed in.")
    verified = u.get("email_verified") in (True, "true") and pid == "google"
    return {"subject": subject, "email": (u.get("email") or u.get("preferred_username") or "").strip().lower(),
            "email_verified": verified, "name": u.get("name") or ""}


def _github(http: httpx.Client, auth: dict, u: dict) -> dict:
    if not u.get("id"):
        raise SSOError("GitHub did not say which account signed in.")
    email, verified = (u.get("email") or "").strip().lower(), False
    r = http.get("https://api.github.com/user/emails", headers=auth)
    if r.status_code == 200:
        for e in r.json():
            if e.get("primary"):
                email, verified = (e.get("email") or "").strip().lower(), bool(e.get("verified"))
    return {"subject": str(u["id"]), "email": email, "email_verified": verified, "name": u.get("name") or u.get("login") or ""}
