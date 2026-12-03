"""Tests for the model layer (agents/llm, agents/critic). They never call Claude.
Run:  python tests/test_llm.py"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import jsonschema  # noqa: E402

from agents.critic.vision_critic import CRITIQUE_SCHEMA, VisionCritic, build_prompt, to_critiques  # noqa: E402
from agents.examples import five_t_ota  # noqa: E402
from agents.llm.claude_cli import ClaudeCLI, LLMError, LLMResult, find_claude  # noqa: E402
from agents.loop.interfaces import Critique  # noqa: E402
from agents.loop.rule_agents import RuleCritic  # noqa: E402
from agents.rubric.structure_lite import analyze  # noqa: E402

SCHEMA = {"type": "object", "properties": {"x": {"type": "integer"}}, "required": ["x"]}


def test_cache_hit_and_offline_miss():
    with tempfile.TemporaryDirectory() as tmp:
        llm = ClaudeCLI(cache_dir=Path(tmp), offline=True)
        k = llm.key("p", SCHEMA, "sys", [])
        (Path(tmp) / f"{k}.json").write_text(json.dumps({"output": {"x": 1}, "meta": {}}), encoding="utf-8")
        r = llm.ask("p", SCHEMA, system="sys")
        assert r.cached and r.output == {"x": 1}
        try:
            llm.ask("another prompt", SCHEMA, system="sys")
            raise AssertionError("offline miss must raise")
        except LLMError:
            pass
        assert ClaudeCLI(effort="high").key("p", SCHEMA, "sys", []) != k      # recipe is part of the key


def test_find_claude_override():
    os.environ["CLAUDE_BIN"] = "C:/x/claude.exe"
    try:
        assert find_claude() == Path("C:/x/claude.exe")
    finally:
        del os.environ["CLAUDE_BIN"]


def test_prompt_numbers_code_findings_and_lists_netlist():
    n, _, l = five_t_ota()
    s = analyze(n)
    code = [Critique("R2", ["M1"], "NMOS not drawn upright"), Critique("SYM", ["M1", "M2"], "matched pair M1/M2 not on one row")]
    p = build_prompt(n, s, code)
    assert "[1] R2: NMOS not drawn upright" in p and "[2] SYM" in p
    assert all(d.id in p for d in n.devices) and "picture1.png" in p
    jsonschema.Draft202012Validator.check_schema(CRITIQUE_SCHEMA)


def test_to_critiques_keeps_code_wording_and_puts_correctness_first():
    code = [Critique("R2", ["M1"], "NMOS not drawn upright with source down")]
    out = {"critiques": [
        {"rule": "R2", "targets": ["M1"], "message": "M1 is upside down", "severity": "medium",
         "source": "code_check", "code_ref": 1},
        {"rule": "SYM", "targets": ["M3", "M4"], "message": "loads off one row", "severity": "high",
         "source": "picture", "code_ref": 0}],
        "rejected_code_findings": []}
    jsonschema.validate(out, CRITIQUE_SCHEMA)
    cs = to_critiques(out, code)
    assert cs[0].rule == "SYM" and cs[0].severity > 2
    assert cs[1].message == code[0].message                 # the refiner reads the code check's wording


def test_vision_critic_with_a_stub_model():
    class Stub:
        def ask(self, prompt, schema, system="", images=()):
            assert images and "picture1.png" in prompt and "textbook" in system
            return LLMResult({"critiques": [], "rejected_code_findings": []}, False, "k")
    n, _, l = five_t_ota()
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
        png = f.name
    try:
        c = VisionCritic(llm=Stub(), picture=lambda n_, l_: png)
        assert c.critique(n, l, analyze(n)) == [] and c.last.key == "k"
    finally:
        os.unlink(png)


def test_account_mode_strips_api_keys_and_uses_profiles():
    from agents.llm import account
    os.environ["ANTHROPIC_API_KEY"] = "sk-test"
    try:
        env = account.call_env(None, "account")
        assert "ANTHROPIC_API_KEY" not in env and "CLAUDE_CONFIG_DIR" not in env
        assert account.call_env(None, "api_key")["ANTHROPIC_API_KEY"] == "sk-test"
    finally:
        del os.environ["ANTHROPIC_API_KEY"]
    assert account.profile_dir("alice") == account.PROFILES / "alice" and account.profile_dir(None) is None
    try:
        account.profile_dir("../x")
        raise AssertionError("bad profile name accepted")
    except ValueError:
        pass
    st = {"loggedIn": True, "authMethod": "claude.ai", "subscriptionType": "max", "email": "a@b.c"}
    assert account.uses_subscription(st) and "a@b.c" not in account.describe(st)
    assert not account.uses_subscription({"loggedIn": True, "authMethod": "api_key"})


def test_not_signed_in_is_a_clear_error():
    from agents.llm import account
    real = account.status
    account.status = lambda profile=None, auth="account": {"loggedIn": False}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            ClaudeCLI(cache_dir=Path(tmp)).ask("p", SCHEMA)
            raise AssertionError("must refuse to call without a sign-in")
    except LLMError as e:
        assert "claude_account.py login" in str(e)
    finally:
        account.status = real


def test_refiner_parses_edits_and_drops_invalid_ones():
    from agents.dsl.edits import edit_schema
    from agents.refiner.llm_refiner import REFINER_SCHEMA, LLMRefiner
    jsonschema.Draft202012Validator.check_schema(REFINER_SCHEMA)
    good = {"op": "FLIP", "device": "M1", "direction": "vertical"}
    jsonschema.validate(good, edit_schema())

    class Stub:
        def ask(self, prompt, schema, system="", images=()):
            assert "Critique to fix: R2" in prompt and "MOVE(items" in prompt and not images
            return LLMResult({"candidates": [{"why": "ok", "edits": [good]},
                                             {"why": "too far", "edits": [{"op": "MOVE", "items": ["M1"], "dx": 500}]}]},
                             False, "k")
    n, _, l = five_t_ota()
    r = LLMRefiner(llm=Stub())
    out = r.propose(Critique("R2", ["M1"], "NMOS not drawn upright"), n, l, analyze(n))
    assert out == [[good]] and len(r.invalid) == 1 and "offsets" in r.invalid[0][2]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
