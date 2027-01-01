"""A small GitHub client on the standard library, so nothing has to be installed."""
import http.client
import json
import os
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
KEYCHAIN = 3  # seconds gh waits for the keychain; after that it says there is no sign-in, also when there is one (cli/cli, internal/keyring/keyring.go)
_token = None


class GitHubError(RuntimeError):
    pass


class RateLimited(GitHubError):
    """The hourly allowance is used up. It is shared with everything else that uses the same sign-in, so stop asking."""


def token():
    global _token
    if _token:
        return _token
    for name in ("GH_TOKEN", "GITHUB_TOKEN"):
        if os.environ.get(name):
            _token = os.environ[name]
            return _token
    for _ in range(5):
        asked = time.monotonic()
        try:
            out = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True)
        except FileNotFoundError:
            raise GitHubError("GitHub CLI not found. Install gh, then run: gh auth login")
        if out.returncode == 0 and out.stdout.strip():
            _token = out.stdout.strip()
            return _token
        if time.monotonic() - asked < KEYCHAIN:
            raise GitHubError("Not signed in to GitHub. Run: gh auth login")
    raise GitHubError("GitHub CLI could not read its sign-in, five times over: this computer is too busy, or you are not signed in (gh auth login)")


def signed_in():
    try:
        return bool(token())
    except GitHubError:
        return False


def fetch(url, data=None, headers=None, tries=6, timeout=60, parse=json.loads):
    """Return parsed JSON. Retries what can pass by itself; anything else raises."""
    last = None
    for attempt in range(tries):
        request = urllib.request.Request(url, data=data, headers=headers or {})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return parse(response.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as error:
            body = error.read().decode("utf-8", "replace")[:300]
            last = f"{error.code} {body}"
            limited = error.code in (403, 429) and "rate limit" in body.lower()
            if error.code < 500 and not limited:
                raise GitHubError(f"{url}: {last}")
            wait = int(error.headers.get("Retry-After") or 0) or (60 if limited else 3 * (attempt + 1))
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, ConnectionError, json.JSONDecodeError) as error:
            last = repr(error)
            wait = 3 * (attempt + 1)
        if attempt < tries - 1:
            time.sleep(wait)
    raise GitHubError(f"{url}: gave up after {tries} tries: {last}")


def fetch_text(url):
    return fetch(url, headers={"User-Agent": "token-fund"}, parse=str)


def _headers(sign_in=True):
    return {
        **({"Authorization": f"Bearer {token()}"} if sign_in else {}),
        "Accept": "application/vnd.github+json",
        "User-Agent": "token-fund",
        "Content-Type": "application/json",
    }


def rest(path, **params):
    """Public things can be asked without a sign-in too, 60 an hour; whoever waits for the next hour is not helped by trying again."""
    query, known = "?" + urllib.parse.urlencode(params) if params else "", path == "user" or signed_in()
    return fetch(f"{API}/{path.lstrip('/')}{query}", headers=_headers(known), tries=6 if known else 1)


def graphql(query, **variables):
    body = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    answer = fetch(f"{API}/graphql", data=body, headers=_headers())
    if any(error.get("type") == "RATE_LIMIT" for error in answer.get("errors") or []):
        raise RateLimited("GitHub's hourly allowance is used up; try again within the hour")
    if answer.get("errors") and not any((answer.get("data") or {}).values()):
        raise GitHubError("; ".join(e.get("message", "?") for e in answer["errors"]))
    return answer["data"]
