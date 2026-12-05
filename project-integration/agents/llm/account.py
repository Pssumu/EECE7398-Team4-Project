"""
Sign in with your own Claude account (Pro, Max, Team or Enterprise) so the model layer runs on your
subscription. Everything goes through Claude Code's own sign-in (`claude auth login / status /
logout`); this module never sees or stores a password or token.

    python scripts/claude_account.py status                  # who is signed in, plan, login expiry
    python scripts/claude_account.py login                   # opens the browser to sign in
    python scripts/claude_account.py login --profile alice   # a separate account on a shared machine
    python scripts/claude_account.py logout [--profile alice]

Profiles: without --profile, Claude Code's normal sign-in is used (the one the editor extension and the
`claude` command share). With --profile NAME, the sign-in is kept in ~/.nsv-claude/profiles/NAME
(Claude Code's CLAUDE_CONFIG_DIR), in your home folder, never in the project. Scripts pick a profile
from the NSV_CLAUDE_PROFILE environment variable.

Machines without a browser: run `claude setup-token` (or `python scripts/claude_account.py setup-token`)
on any machine where you can sign in, then set the printed token as CLAUDE_CODE_OAUTH_TOKEN.

"account" mode (the default) removes ANTHROPIC_API_KEY and ANTHROPIC_AUTH_TOKEN from the calls'
environment, so a stray API key can never switch the run to API billing. Use auth="api_key" for that.
Anthropic does not allow passing a claude.ai sign-in on to other people: each person signs in with
their own account.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
from pathlib import Path

PROFILES = Path.home() / ".nsv-claude" / "profiles"
ACCOUNT_METHODS = ("claude.ai", "oauth_token")         # sign-ins that use a Claude subscription
API_ENV = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")


def profile_dir(profile: str | None) -> Path | None:
    if not profile:
        return None
    if not profile.replace("-", "").replace("_", "").isalnum():
        raise ValueError(f"profile names are letters, digits, - and _: {profile!r}")
    return PROFILES / profile


def call_env(profile: str | None = None, auth: str = "account") -> dict:
    env = dict(os.environ)
    if auth == "account":
        for k in API_ENV:
            env.pop(k, None)
    d = profile_dir(profile)
    if d:
        d.mkdir(parents=True, exist_ok=True)
        env["CLAUDE_CONFIG_DIR"] = str(d)
    return env


def status(profile: str | None = None, auth: str = "account") -> dict:
    from agents.llm.claude_cli import find_claude
    p = subprocess.run([str(find_claude()), "auth", "status"], capture_output=True, text=True,
                       encoding="utf-8", env=call_env(profile, auth), timeout=60)
    try:
        return json.loads(p.stdout)
    except json.JSONDecodeError:
        return {"loggedIn": False, "authMethod": "unknown", "error": (p.stderr or p.stdout)[:300]}


def describe(st: dict, show_email: bool = False) -> str:
    if not st.get("loggedIn"):
        return "not signed in"
    who = f" as {st.get('email')}" if show_email and st.get("email") else ""
    plan = st.get("subscriptionType") or st.get("planTier") or "?"
    until = f", login valid until {st['loginExpiresAt'][:10]}" if st.get("loginExpiresAt") else ""
    return f"signed in{who} ({st.get('authMethod')}, plan {plan}{until})"


def uses_subscription(st: dict) -> bool:
    return bool(st.get("loggedIn")) and st.get("authMethod") in ACCOUNT_METHODS


def _interactive(args: list[str], profile: str | None) -> int:
    from agents.llm.claude_cli import find_claude
    return subprocess.run([str(find_claude()), *args], env=call_env(profile)).returncode


def login(profile: str | None = None, email: str | None = None) -> int:
    """Claude Code's browser sign-in for a Claude subscription (not Console API billing)."""
    return _interactive(["auth", "login", *(["--email", email] if email else [])], profile)


def logout(profile: str | None = None) -> int:
    return _interactive(["auth", "logout"], profile)


def setup_token(profile: str | None = None) -> int:
    return _interactive(["setup-token"], profile)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Sign in with your own Claude account for the model layer.")
    ap.add_argument("action", choices=["status", "login", "logout", "setup-token"])
    ap.add_argument("--profile", default=os.environ.get("NSV_CLAUDE_PROFILE"),
                    help="a separate sign-in kept in ~/.nsv-claude/profiles/NAME")
    ap.add_argument("--email", help="pre-fill the sign-in email")
    ap.add_argument("--show-email", action="store_true")
    a = ap.parse_args(argv)
    where = f"profile {a.profile}" if a.profile else "default sign-in"
    if a.action == "login":
        rc = login(a.profile, a.email)
    elif a.action == "logout":
        rc = logout(a.profile)
    elif a.action == "setup-token":
        print("Prints a long-lived token for machines without a browser; set it as CLAUDE_CODE_OAUTH_TOKEN there.")
        return setup_token(a.profile)
    else:
        rc = 0
    st = status(a.profile)
    print(f"{where}: {describe(st, a.show_email)}")
    if st.get("loggedIn") and not uses_subscription(st):
        print("  note: this sign-in bills the API, not a Claude subscription")
    return rc if a.action != "status" else (0 if st.get("loggedIn") else 1)
