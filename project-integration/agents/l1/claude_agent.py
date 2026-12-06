"""
L1 with Claude as the agent (proposal stage 5, decided 2026-12-02): Claude drives the whole stage.
It calls the workbench's tools itself (agents/l1/workbench.py, served by agents/l1/mcp_server.py):
it looks at the drawing and its numbers, tries edit batches (applied, routed and measured by code),
looks at pictures, keeps, reverts, and decides when it is done. The code only vetoes what is
wrong: broken connectivity, more symmetry/grouping faults than at the start, non-geometric edits.

    agent = ClaudeL1()
    out = agent.run("ag-142", spice_path, out_dir)      # -> dict: chain, finished, meta, cached
    layout = replay(n, placed, s, env, out["chain"])     # the final drawing, exactly

One `claude -p` session per circuit, on the user's own Claude account (agents/llm/claude_cli.py), in
an empty folder, in restricted mode (user, project and local settings ignored, so no hooks or
plugins; auto-memory off; our system prompt replaces Claude Code's), with no built-in tools and only
our MCP server: the `l1` server's seven tools are all Claude has. Safe mode cannot be used here: it
switches off every MCP server, even one given with --mcp-config (checked 2026-12-02). Each finished session is cached in
results/runs/llm_cache/l1agent_<key>.json (key: model, effort, budget, prompts, netlist), so a rerun replays
it for free; the usage is logged in results/runs/llm_usage.jsonl.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

from agents.dsl.edits import GEOMETRIC, describe_ops
from agents.llm.claude_cli import CACHE_DIR, USAGE_LOG, LLMError, find_claude

ROOT = Path(__file__).resolve().parents[2]
SERVER = Path(__file__).with_name("mcp_server.py")
SYSTEM = (Path(__file__).with_name("prompts") / "l1_agent_system.md").read_text(encoding="utf-8") \
    .replace("{OPS}", describe_ops(GEOMETRIC))
TOOLS = ("look", "picture", "try_edits", "keep", "revert", "netlist", "finish")
VERSION = 3                                  # bump when the tools or the recipe change (invalidates the cache); 3: stage 4 hints, shorts first, crowding in look


def portable(obj):
    """The session with this checkout's absolute path written as <repo> (the git repository root), so saved
    sessions and the cache do not carry one machine's local paths. Only the stored copy changes: the live
    session keeps absolute picture paths, which Claude needs to open them."""
    text = json.dumps(obj, default=str)
    repo = str(ROOT.parent)
    for variant in dict.fromkeys((repo, repo.replace("\\", "/"))):
        text = text.replace(json.dumps(variant)[1:-1], "<repo>")
    return json.loads(text)


def prompt(cid: str, max_tries: int) -> str:
    return (f"Improve the drawing of circuit {cid}. You have {max_tries} tries. "
            "Start with look and picture; end with finish.")


@dataclass
class ClaudeL1:
    model: str = "claude-opus-5-5"
    effort: str = "medium"
    max_tries: int = 60
    max_turns: int = 150
    timeout_s: int = 3600
    offline: bool = False                    # cache only: a miss raises instead of calling Claude
    profile: str | None = field(default_factory=lambda: os.environ.get("NSV_CLAUDE_PROFILE"))

    def key(self, cid: str, spice: Path) -> str:
        h = hashlib.sha256(json.dumps({"v": VERSION, "model": self.model, "effort": self.effort,
                                       "max_tries": self.max_tries, "max_turns": self.max_turns, "system": SYSTEM,
                                       "prompt": prompt(cid, self.max_tries)}, sort_keys=True).encode("utf-8"))
        h.update(Path(spice).read_bytes())
        return h.hexdigest()[:32]

    def run(self, cid: str, spice: Path, out_dir: Path, start_metrics: dict | None = None) -> dict:
        """start_metrics: the placement's numbers now; a cached session whose start differs was made
        on another placement (stage 3 changed since), so it is not reused."""
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        k = self.key(cid, spice)
        hit = CACHE_DIR / f"l1agent_{k}.json"
        rec = json.loads(hit.read_text(encoding="utf-8")) if hit.exists() else None
        if rec is not None and start_metrics is not None and rec["session"]["start"]["metrics"] != start_metrics:
            hit.rename(hit.with_name(f"l1agent_{k}_{int(time.time())}.old.json"))   # kept: it was paid for
            rec = None
        if rec is not None:
            (out_dir / f"{cid}_session.json").write_text(json.dumps(portable(rec["session"]), indent=1),
                                                         encoding="utf-8")
            return {"chain": rec["session"]["current"]["chain"], "finished": rec["session"]["finished"],
                    "meta": rec["meta"], "cached": True, "key": k}
        if self.offline:
            raise LLMError(f"offline and not cached: l1agent {cid} {k}")
        from agents.llm.account import call_env, status, uses_subscription
        st = status(self.profile, "account")
        if not st.get("loggedIn") or not uses_subscription(st):
            raise LLMError("not signed in to a Claude subscription: run  python scripts/claude_account.py login")
        work = Path(tempfile.mkdtemp(prefix="nsv-l1agent-"))
        session = out_dir / f"{cid}_session.json"
        try:
            spec = {"spice": str(Path(spice).resolve()), "session": str(session.resolve()),
                    "pics": str((out_dir / f"{cid}_tries").resolve()), "max_tries": self.max_tries}
            (work / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
            (work / "mcp.json").write_text(json.dumps({"mcpServers": {"l1": {
                "command": sys.executable, "args": [str(SERVER), str(work / "spec.json")]}}}), encoding="utf-8")
            (work / "system.txt").write_text(SYSTEM, encoding="utf-8")
            allowed = [f"mcp__l1__{t}" for t in TOOLS]
            cmd = [str(find_claude()), "-p", "--restricted", "--model", self.model, "--effort", self.effort,
                   "--system-prompt-file", "system.txt", "--tools", "",
                   "--mcp-config", "mcp.json", "--strict-mcp-config", "--allowedTools", *allowed,
                   "--disable-slash-commands", "--no-session-persistence",
                   "--max-turns", str(self.max_turns), "--output-format", "json"]
            t0 = time.time()
            p = subprocess.run(cmd, input=prompt(cid, self.max_tries), capture_output=True, text=True,
                               encoding="utf-8", cwd=work, timeout=self.timeout_s,
                               env={**call_env(self.profile, "account"), "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"})
            try:
                d = json.loads(p.stdout)
            except json.JSONDecodeError:
                raise LLMError(f"claude exited {p.returncode}: {(p.stderr or p.stdout)[:800]}")
            meta = {"model": self.model, "effort": self.effort, "max_tries": self.max_tries,
                    "duration_ms": d.get("duration_ms"), "wall_s": round(time.time() - t0, 1),
                    "turns": d.get("num_turns"), "subtype": d.get("subtype"), "is_error": d.get("is_error"),
                    "result": str(d.get("result"))[:2000],
                    "usage": {x: d.get("usage", {}).get(x) for x in
                              ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")},
                    "cost_estimate_usd": d.get("total_cost_usd"),
                    "auth_method": st.get("authMethod"), "plan": st.get("subscriptionType")}
        finally:
            shutil.rmtree(work, ignore_errors=True)
        USAGE_LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(USAGE_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps({"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "key": f"l1agent_{k}", "circuit": cid,
                                **{x: meta[x] for x in meta if x != "result"}}) + "\n")
        if not session.exists():
            raise LLMError(f"{cid}: the tool server never started (no session file); claude said: {meta['result'][:500]}")
        sess = portable(json.loads(session.read_text(encoding="utf-8")))
        if not sess["events"]:
            raise LLMError(f"{cid}: Claude called no tool; it said: {meta['result'][:500]}")
        session.write_text(json.dumps(sess, indent=1), encoding="utf-8")
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        hit.write_text(json.dumps({"key": k, "circuit": cid, "system": SYSTEM, "prompt": prompt(cid, self.max_tries),
                                   "meta": meta, "session": sess}, indent=1, default=str), encoding="utf-8")
        return {"chain": sess["current"]["chain"], "finished": sess["finished"], "meta": meta, "cached": False, "key": k}
