"""
Calls Claude through Claude Code's non-interactive mode (`claude -p`), on the user's own Claude
account and subscription (no API key; decided 2026-11-30, docs/PROGRESS.md). Sign in once with
`python scripts/claude_account.py login` (agents/llm/account.py); each person uses their own account,
optionally as a named profile (NSV_CLAUDE_PROFILE). Every answer is cached on disk, so a rerun costs
nothing and an experiment can be replayed exactly.

    llm = ClaudeCLI()                                   # model claude-opus-5-5, effort medium
    r = llm.ask("List the transistors in picture1.png", schema, system="...", images=[png])
    r.output        # the JSON object, validated against `schema`
    r.cached        # True when it came from results/runs/llm_cache/

Isolation: each call runs in an empty folder outside the project, in Claude Code's safe mode (no
CLAUDE.md, memory, skills, plugins, hooks or MCP servers; the sign-in still works), with our system
prompt replacing Claude Code's, only the Read tool (to open the pictures) and no saved session. So
nothing about this project reaches the model except what the prompt says. `--bare` is not used: it
ignores the account sign-in. In "account" mode, API keys in the environment are removed from the
call, so it can never fall back to API billing.

Calls count against the subscription's usage limits: every live call is logged with its tokens,
time and Claude Code's cost estimate in results/runs/llm_usage.jsonl.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

import jsonschema

from agents.llm import split_guard

ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = ROOT / "results" / "runs" / "llm_cache"
USAGE_LOG = ROOT / "results" / "runs" / "llm_usage.jsonl"
VERSION = 2                                   # bump when the call recipe changes (invalidates the cache)


class LLMError(RuntimeError):
    pass


def find_claude() -> Path:
    """CLAUDE_BIN, else `claude` on PATH, else the newest VS Code extension's bundled binary."""
    if os.environ.get("CLAUDE_BIN"):
        return Path(os.environ["CLAUDE_BIN"])
    on_path = shutil.which("claude")
    if on_path:
        return Path(on_path)
    ext = Path.home() / ".vscode" / "extensions"

    def version(p: Path) -> tuple:
        parts = p.parent.parent.parent.name.split("-")
        nums = next((x for x in parts if x[:1].isdigit()), "0")
        return tuple(int(v) for v in nums.split(".") if v.isdigit())
    found = sorted(ext.glob("anthropic.claude-code-*/resources/native-binary/claude*"), key=version)
    if not found:
        raise LLMError("claude executable not found: set CLAUDE_BIN")
    return found[-1]


@dataclass
class LLMResult:
    output: dict
    cached: bool
    key: str
    meta: dict = field(default_factory=dict)  # model, duration_ms, usage, cost estimate, turns


@dataclass
class ClaudeCLI:
    model: str = "claude-opus-5-5"
    effort: str = "medium"
    max_turns: int = 8
    timeout_s: int = 600
    cache_dir: Path = CACHE_DIR
    offline: bool = False                     # cache only: a miss raises instead of calling Claude
    auth: str = "account"                     # account: the user's Claude sign-in | api_key: API billing
    profile: str | None = field(default_factory=lambda: os.environ.get("NSV_CLAUDE_PROFILE"))
    _account: dict | None = field(default=None, repr=False)
    stats: dict = field(default_factory=lambda: {"live": 0, "cached": 0})

    def account(self) -> dict:
        """The sign-in this instance uses (checked once): method and plan, never the email."""
        if self._account is None:
            from agents.llm.account import describe, status, uses_subscription
            st = status(self.profile, self.auth)
            if not st.get("loggedIn"):
                hint = f" --profile {self.profile}" if self.profile else ""
                raise LLMError(f"not signed in to a Claude account: run  python scripts/claude_account.py login{hint}")
            if self.auth == "account" and not uses_subscription(st):
                raise LLMError(f"the sign-in is {st.get('authMethod')}, not a Claude subscription; "
                               "sign in with  python scripts/claude_account.py login  or use auth='api_key'")
            self._account = {"auth_method": st.get("authMethod"), "plan": st.get("subscriptionType"),
                             "profile": self.profile or "default", "summary": describe(st)}
        return self._account

    def key(self, prompt: str, schema: dict, system: str, images: list[Path]) -> str:
        h = hashlib.sha256()
        h.update(json.dumps({"v": VERSION, "model": self.model, "effort": self.effort, "prompt": prompt,
                             "schema": schema, "system": system}, sort_keys=True).encode("utf-8"))
        for img in images:
            h.update(hashlib.sha256(Path(img).read_bytes()).digest())
        return h.hexdigest()[:32]

    def ask(self, prompt: str, schema: dict, system: str = "", images: list[Path] = ()) -> LLMResult:
        """`images` are copied into the call's folder as picture1.png, picture2.png, ...; the prompt
        should refer to them by those names."""
        images = [Path(p) for p in images]
        split_guard.check(prompt, system, images)   # held-out test circuits never reach a prompt
        k = self.key(prompt, schema, system, images)
        hit = self.cache_dir / f"{k}.json"
        if hit.exists():
            rec = json.loads(hit.read_text(encoding="utf-8"))
            self.stats["cached"] += 1
            return LLMResult(rec["output"], True, k, rec.get("meta", {}))
        if self.offline:
            raise LLMError(f"offline and not cached: {k}")
        acct = self.account()
        self.stats["live"] += 1
        out, meta = self._call(prompt, schema, system, images)
        meta |= {k: acct[k] for k in ("auth_method", "plan", "profile")}
        jsonschema.validate(out, schema)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        hit.write_text(json.dumps({"key": k, "model": self.model, "effort": self.effort, "system": system,
                                   "prompt": prompt, "schema": schema,
                                   "images": [str(p) for p in images], "output": out, "meta": meta},
                                  indent=1, ensure_ascii=False), encoding="utf-8")
        USAGE_LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(USAGE_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps({"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "key": k, **meta}) + "\n")
        return LLMResult(out, False, k, meta)

    def _call(self, prompt, schema, system, images) -> tuple[dict, dict]:
        work = Path(tempfile.mkdtemp(prefix="nsv-claude-"))
        try:
            for i, img in enumerate(images, 1):
                shutil.copyfile(img, work / f"picture{i}{img.suffix.lower()}")
            (work / "system.txt").write_text(system or "Answer through the requested JSON.", encoding="utf-8")
            from agents.llm.account import call_env
            cmd = [str(find_claude()), "-p", "--safe-mode", "--model", self.model, "--effort", self.effort,
                   "--system-prompt-file", "system.txt",
                   "--tools", "Read" if images else "", "--allowedTools", "Read",
                   "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence",
                   "--max-turns", str(self.max_turns),
                   "--output-format", "json", "--json-schema", json.dumps(schema)]
            t0 = time.time()
            p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8",
                               cwd=work, timeout=self.timeout_s, env=call_env(self.profile, self.auth))
            try:
                d = json.loads(p.stdout)
            except json.JSONDecodeError:
                raise LLMError(f"claude exited {p.returncode}: {(p.stderr or p.stdout)[:500]}")
            if d.get("is_error") or "structured_output" not in d:
                raise LLMError(f"no structured output ({d.get('subtype')}): {str(d.get('result'))[:500]}")
            meta = {"model": self.model, "effort": self.effort, "duration_ms": d.get("duration_ms"),
                    "wall_s": round(time.time() - t0, 1), "turns": d.get("num_turns"),
                    "usage": {k: d.get("usage", {}).get(k) for k in
                              ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens",
                               "output_tokens")},
                    "cost_estimate_usd": d.get("total_cost_usd"),
                    "models_used": sorted((d.get("modelUsage") or {}).keys())}
            return d["structured_output"], meta
        finally:
            shutil.rmtree(work, ignore_errors=True)
