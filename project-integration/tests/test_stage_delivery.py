"""Delivery chain (agents/delivery.py), batch runner (scripts/delivery/run_batch.py), offline report
(agents/eval/report.py)."""
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "delivery"))

from agents import delivery  # noqa: E402
from agents.eval import report  # noqa: E402

SP = {cid: next(ROOT.glob(f"datasets/*/spice/{cid}.sp")) for cid in ("ag-142", "ag-305", "ag-140")}
OTA = ROOT.parent / "members" / "Zhaoting-Zhou" / "fixtures" / "five_t_ota" / "ok"


# ---------- the staged run is the same pipeline ----------

def _same_as_pipeline(cid, tmp_path, agents="rule"):
    from agents.loop.mocks import MockEnv
    from agents.pipeline import run_from_spice
    l1, l2 = delivery.make_agents(agents)
    ref = run_from_spice(SP[cid], MockEnv(), l1_agent=l1, l2=l2)
    st = delivery.run_stages(SP[cid], tmp_path, agents=agents)
    got = json.loads((tmp_path / "stages" / f"{st['final_origin']}.json").read_text())["layout"]
    assert got == delivery.layout_doc(ref.pipeline.layout)
    assert st["fallback_internal"] == ref.pipeline.fallback.fallbacks
    assert json.loads((tmp_path / "netlist.json").read_text()) == ref.truth
    return st, ref


@pytest.mark.parametrize("cid,agents", [("ag-142", "rule"), ("ag-305", "rule"), ("ag-142", "none")])
def test_stages_match_run_pipeline(cid, agents, tmp_path):
    _same_as_pipeline(cid, tmp_path, agents)


@pytest.mark.parametrize("reject", [{1}, {2}, {1, 2}])
def test_stages_match_run_pipeline_when_the_gate_rejects(reject, tmp_path, monkeypatch):
    """Fallback rejects the L1 and/or L2 output (stage 1 = L1, stage 2 = L2): both entries hand on
    the same layout, and a rejected output is not a candidate. run_pipeline asks Fallback.passes once
    per stage; run_stages asks twice (its own decision, then inside choose)."""
    from agents.loop.mocks import MockEnv
    from agents.pipeline import run_from_spice
    from agents.verify import verifier
    calls = {"n": 0, "per_stage": 1}

    def passes(self, v, start):
        calls["n"] += 1
        stage = (calls["n"] + calls["per_stage"] - 1) // calls["per_stage"]
        return stage not in reject and v.ok and v.shorts <= start.shorts
    monkeypatch.setattr(verifier.Fallback, "passes", passes)
    l1, l2 = delivery.make_agents("rule")
    ref = run_from_spice(SP["ag-142"], MockEnv(), l1_agent=l1, l2=l2)
    calls.update(n=0, per_stage=2)
    st = delivery.run_stages(SP["ag-142"], tmp_path, agents="rule")
    got = json.loads((tmp_path / "stages" / f"{st['final_origin']}.json").read_text())["layout"]
    assert got == delivery.layout_doc(ref.pipeline.layout)
    assert st["fallback_internal"] == ref.pipeline.fallback.fallbacks == len(reject)
    names = [c for c, _ in delivery.candidates(tmp_path)]
    assert ("last_ok" in names) == (1 not in reject)
    assert ("final" in names) == (2 not in reject)


# ---------- the delivery rule ----------

class FixtureEnv:
    """Draws the reviewed five_t_ota drawing whatever the layout (render), or fails to draw."""
    def __init__(self, fail=False):
        self.fail = fail

    def render(self, n, layout, path):
        if self.fail:
            raise RuntimeError("renderer crashed")
        shutil.copyfile(OTA / "expected.svg", path)
        return path


def _ota_dir(tmp_path, broken=()):
    """A run folder by hand: the five_t_ota truth, all three stages kept; `broken` stages lose their wires."""
    out = tmp_path / "run"
    (out / "stages").mkdir(parents=True)
    shutil.copyfile(OTA / "netlist.json", out / "netlist.json")
    lay = json.loads((OTA / "layout.json").read_text())
    for origin, inp in (("baseline", None), ("l1", "baseline"), ("l2", "l1")):
        lo = {**lay, "wires": []} if origin in broken else lay
        lo = {**lo, "produced_by": origin}
        (out / "stages" / f"{origin}.json").write_text(json.dumps(
            {"origin": origin, "kept": True, "input": inp, "layout": lo}))
    (out / "state.json").write_text(json.dumps({"stage": "done", "final_origin": "l2"}))
    return out


pytestmark_fixture = pytest.mark.skipif(not OTA.exists(), reason="shared fixtures not present")


@pytestmark_fixture
def test_both_layers_pass_is_delivered(tmp_path):
    out = _ota_dir(tmp_path)
    res = delivery.finalize(out, env=FixtureEnv())
    assert res["delivered_from"] == "final"
    assert res["delivered_file"] == "candidates/final.svg"
    c = res["candidates"]
    assert (c["final"]["ir_status"], c["final"]["svg_status"]) == ("pass", "pass")
    # identical exported layouts share one drawing and one report
    assert c["last_ok"]["same_as"] == "final" and c["baseline"]["same_as"] == "final"


@pytestmark_fixture
def test_chain_falls_back_to_an_earlier_candidate(tmp_path):
    out = _ota_dir(tmp_path, broken=("l2", "l1"))
    res = delivery.finalize(out, env=FixtureEnv())
    assert res["candidates"]["final"]["ir_status"] == "fail"
    assert res["delivered_from"] == "baseline"
    batch = _as_batch(tmp_path, {"x": res})
    shutil.copytree(out / "candidates", batch / "attempts" / "x" / "1" / "candidates")
    rep = report.compute(batch)
    assert rep["fallback"]["acceptance_switch"] == 1


@pytestmark_fixture
def test_no_drawing_no_delivery(tmp_path):
    out = _ota_dir(tmp_path)
    res = delivery.finalize(out, env=FixtureEnv(fail=True))
    assert res["delivered_from"] == "none"
    assert res["candidates"]["final"]["ir_status"] == "pass"           # IR alone is not enough
    assert res["ir_only_from"] == "final"
    assert res["fail_reason"] == "render_error"


@pytestmark_fixture
def test_one_candidate_failing_does_not_stop_the_others(tmp_path, monkeypatch):
    import acceptance.convert as conv
    real = conv.verify_layout
    seen = {"n": 0}

    def flaky(*a, **kw):
        seen["n"] += 1
        if seen["n"] == 1:
            raise ValueError("boom")
        return real(*a, **kw)
    monkeypatch.setattr(conv, "verify_layout", flaky)
    out = _ota_dir(tmp_path, broken=("l2",))       # final differs from last_ok, so both are accepted
    res = delivery.finalize(out, env=FixtureEnv())
    assert res["candidates"]["final"]["error"].startswith("acceptance_error")
    assert res["delivered_from"] == "last_ok"


@pytestmark_fixture
def test_assemble_after_finalize_died(tmp_path):
    out = _ota_dir(tmp_path)
    delivery.finalize(out, env=FixtureEnv())
    (out / "result.json").unlink()
    res = delivery.assemble(out, run_status="finalize_error")
    assert res["delivered_from"] == "final" and res["run_status"] == "finalize_error"


def test_stand_in_renderer_delivers_nothing(tmp_path):
    delivery.run_stages(SP["ag-305"], tmp_path, agents="rule")
    res = delivery.finalize(tmp_path)
    assert res["delivered_from"] == "none"
    assert res["fail_reason"].startswith("svg_unverifiable")
    assert res["ir_only_from"] == "final"
    assert res["candidates"]["baseline"]["ir_status"] == "fail"
    for name, rec in res["candidates"].items():                         # failed drawings are kept
        src = rec["same_as"] or name
        assert (tmp_path / "candidates" / f"{src}.svg").exists()
        assert (tmp_path / "candidates" / f"{src}.report.json").exists()


def test_unkept_stage_is_not_a_candidate(tmp_path):
    delivery.run_stages(SP["ag-142"], tmp_path, agents="rule")
    p = tmp_path / "stages" / "l1.json"
    st = json.loads(p.read_text())
    st["kept"] = False
    p.write_text(json.dumps(st))
    assert [c for c, _ in delivery.candidates(tmp_path)] == ["final", "baseline"]


def test_finalize_after_timeout_uses_committed_stages(tmp_path):
    delivery.run_stages(SP["ag-140"], tmp_path, agents="none")         # only the baseline exists
    st = json.loads((tmp_path / "state.json").read_text())
    st.update(stage="l1", run_status="timeout")
    (tmp_path / "state.json").write_text(json.dumps(st))
    (tmp_path / "stages" / "baseline.metrics.json").unlink()            # killed while measuring
    res = delivery.finalize(tmp_path)
    assert list(res["candidates"]) == ["baseline"]
    assert res["ir_only_from"] == "baseline" and res["run_status"] == "timeout"


def test_refused_circuit_has_no_candidate(tmp_path):
    bad = tmp_path / "bad.sp"
    bad.write_text("* four-terminal BJT\nQ1 c b e s npn\n.model npn npn\n.end\n")
    out = tmp_path / "out"
    assert delivery.main(["stages", str(bad), str(out)]) == 0
    res = delivery.finalize(out)
    assert res["run_status"] == "refused" and res["delivered_from"] == "none"
    assert res["fail_reason"].startswith("refused")


# ---------- offline report ----------

def _as_batch(tmp_path, results):
    """A batch folder as scripts/delivery/run_batch.py lays it out: lock, current pointers, attempt results."""
    b = tmp_path / "batch"
    b.mkdir(exist_ok=True)
    (b / "lock.json").write_text(json.dumps({"inputs": [{"id": cid} for cid in results], "agents": "rule",
                                             "development": True, "lock_id": "L"}))
    for cid, r in results.items():
        if r is None:
            continue
        d = b / "attempts" / cid / "1"
        d.mkdir(parents=True)
        r = {"result_version": "0.2", "lock_id": "L", **r}
        (d / "result.json").write_text(json.dumps(r))
        (d / "x.svg").write_bytes(SVG_BYTES)                 # the drawing every fake candidate names
        (b / "current").mkdir(exist_ok=True)
        (b / "current" / f"{cid}.json").write_text(json.dumps({"attempt_dir": f"attempts/{cid}/1", "lock_id": "L"}))
    return b


SVG_BYTES = b"<svg/>"
SVG_SHA = __import__("hashlib").sha256(SVG_BYTES).hexdigest()


def _cand(ir, svg, nets=(3, 3)):
    return {"ir_status": ir, "svg_status": svg, "svg": "x.svg", "svg_sha256": SVG_SHA, "error": None,
            "nets": {"nets_total": nets[0], "nets_matched": nets[1]}}


def _stage(inp, handed_on, problems, rubric, kept=True):
    return {"kept": kept, "input": inp, "handed_on": handed_on, "problems": problems, "rubric": rubric}


def test_report_denominators_and_pairs(tmp_path):
    b = _as_batch(tmp_path, {
        "a": {"run_status": "ok", "stage_reached": "done", "final_origin": "l2", "delivered_from": "final",
              "candidates": {"final": _cand("pass", "pass"), "baseline": _cand("fail", "pass", (3, 2))},
              "stages": {"baseline": _stage(None, "baseline", 4, 0.5), "l1": _stage("baseline", "l1", 2, 0.5),
                         "l2": _stage("l1", "l2", 2, 0.7)},
              "runtime_s": {"total": 1}},
        "b": {"run_status": "ok", "stage_reached": "done", "final_origin": "baseline",
              "delivered_from": "baseline", "candidates": {"baseline": _cand("pass", "pass")},
              "stages": {"baseline": _stage(None, "baseline", 1, 0.4),
                         "l1": _stage("baseline", "baseline", 0, 0.9, kept=False),
                         "l2": _stage("baseline", "baseline", 3, None, kept=False)},
              "runtime_s": {"total": 2}},
        "c": {"run_status": "timeout", "stage_reached": "l2", "delivered_from": "last_ok",
              "candidates": {"last_ok": _cand("pass", "pass"), "baseline": _cand("pass", "pass")},
              "stages": {"baseline": _stage(None, "baseline", 1, 0.4), "l1": _stage("baseline", "l1", 1, 0.4)}},
        "d": {"run_status": "refused", "delivered_from": "none", "fail_reason": "refused:parse", "candidates": {}},
        "e": None,                                                   # never ran
        "f": {"run_status": "ok", "stage_reached": "done", "final_origin": "l2", "delivered_from": "final",
              "candidates": {"final": {**_cand("pass", "unverifiable"), "svg_sha256": None}}},   # claims, not ok
    })
    rep = report.compute(b)
    assert rep["N"] == 6
    assert rep["delivered_rate"] == {"count": 3, "of": 6, "rate": 0.5}
    assert rep["delivered_from"] == {"final": 1, "last_ok": 1, "baseline": 1, "none": 3}
    assert rep["ir_pass_rate"]["baseline"] == {"count": 2, "of": 6, "rate": 0.3333, "coverage": 3}
    assert rep["ir_pass_rate"]["pipeline_output"]["count"] == 4
    assert rep["ir_pass_rate"]["pipeline_output_rescued"] == 1
    assert rep["fallback"]["acceptance_switch"] == 0                # b's output was its baseline
    assert rep["fallback"]["rescued"] == 1                          # c timed out, delivered from L1
    assert rep["run_status"] == {"ok": 3, "timeout": 1, "refused": 1, "not_run": 1}
    imp = {(i["metric"], i["step"]): i for i in rep["improvement"]}
    p1 = imp[("problems", "baseline->L1")]
    assert (p1["pairs"], p1["improved"], p1["unchanged"], p1["improved_of_all"]) == (3, 1, 2, round(1 / 6, 4))
    assert imp[("problems", "L1->L2")]["pairs"] == 1                # a only; c's L2 never ran
    b2 = imp[("problems", "baseline->L2")]                          # b: L1 rejected, L2 started from baseline
    assert (b2["pairs"], b2["improved"], b2["worse"]) == (1, 0, 0)
    assert imp[("rubric", "L1->L2")]["improved"] == 1
    assert rep["net_match"]["nets_total"] == 12 and rep["net_match"]["coverage"]["count"] == 4


def test_report_and_manifest_check_the_delivered_file(tmp_path):
    import run_batch
    b = _as_batch(tmp_path, {"a": {"run_status": "ok", "stage_reached": "done", "final_origin": "l2",
                                   "delivered_from": "final", "candidates": {"final": _cand("pass", "pass")}}})
    assert report.compute(b)["delivered_rate"]["count"] == 1
    (b / "attempts" / "a" / "1" / "x.svg").write_bytes(b"<svg>changed</svg>")
    rep = report.compute(b)
    assert rep["delivered_rate"]["count"] == 0
    assert rep["not_delivered_reasons"] == {"artifact_unavailable": 1}
    lock = json.loads((b / "lock.json").read_text())
    run_batch.write_manifest(b, lock)
    row = (b / "manifest.csv").read_text().splitlines()[1]
    assert ",none,," in row and "artifact_unavailable" in row


def test_report_ignores_results_of_another_lock_or_format(tmp_path):
    b = _as_batch(tmp_path, {"a": {"run_status": "ok", "delivered_from": "final",
                                   "candidates": {"final": _cand("pass", "pass")}}, "b": None})
    rp = b / "attempts" / "a" / "1" / "result.json"
    r = json.loads(rp.read_text())
    rp.write_text(json.dumps({**r, "result_version": "0.1"}))
    rep = report.compute(b)
    assert rep["delivered_rate"]["count"] == 0 and rep["run_status"]["legacy"] == 1
    rp.write_text(json.dumps({**r, "lock_id": "other"}))
    assert report.compute(b)["run_status"] == {"not_run": 2}


# ---------- batch runner ----------

def test_manifest_row_leaves_status_empty_when_not_delivered():
    import run_batch
    row = run_batch.manifest_row("x", {"run_status": "ok", "delivered_from": "none", "fail_reason": "ir_fail",
                                       "candidates": {"baseline": _cand("fail", "pass")},
                                       "runtime_s": {"total": 1.5}}, "attempts/x/1")
    assert row["ir_status"] == "" and row["svg_status"] == "" and row["fail_reason"] == "ir_fail"
    row = run_batch.manifest_row("x", {"run_status": "ok", "delivered_from": "baseline",
                                       "delivered_file": "candidates/baseline.svg",
                                       "candidates": {"baseline": _cand("pass", "pass")}}, "attempts/x/2")
    assert row["delivered_file"] == "attempts/x/2/candidates/baseline.svg" and row["ir_status"] == "pass"
    assert row["result"] == "attempts/x/2/result.json"
    assert list(row) == run_batch.MANIFEST_FIELDS


def _batch(name):
    out = ROOT / "results" / "runs" / f"batch_{name}"
    shutil.rmtree(out, ignore_errors=True)
    return out


def test_batch_lock_is_never_changed_and_attempts_are_kept():
    import run_batch
    name = "pytest_lock"
    out = _batch(name)
    try:
        assert run_batch.main(["--ids", "ag-140", "--name", name, "--agents", "none"]) == 0
        lock = (out / "lock.json").read_text()
        ptr = json.loads((out / "current" / "ag-140.json").read_text())
        assert ptr["attempt_dir"] == "attempts/ag-140/1" and (out / "inputs" / "ag-140.sp").exists()
        res = json.loads((out / ptr["attempt_dir"] / "result.json").read_text())
        assert res["lock_id"] == json.loads(lock)["lock_id"]
        with pytest.raises(SystemExit):                              # other settings: refused
            run_batch.main(["--ids", "ag-140", "--name", name, "--agents", "rule"])
        with pytest.raises(SystemExit):                              # other inputs, even with --force
            run_batch.main(["--ids", "ag-140", "ag-142", "--name", name, "--agents", "none", "--force"])
        assert (out / "lock.json").read_text() == lock
        assert run_batch.main(["--resume", name]) == 0               # nothing to do
        assert not (out / "attempts" / "ag-140" / "2").exists()
        assert run_batch.main(["--resume", name, "--force"]) == 0    # same lock: rerun, keep the old attempt
        assert (out / "attempts" / "ag-140" / "1" / "result.json").exists()
        assert json.loads((out / "current" / "ag-140.json").read_text())["attempt"] == 2
        assert len((out / "attempts.jsonl").read_text().splitlines()) == 2
        rows = (out / "manifest.csv").read_text().splitlines()
        assert rows[1].startswith("ag-140,ok,none,") and "attempts/ag-140/2/result.json" in rows[1]
    finally:
        shutil.rmtree(out, ignore_errors=True)


def test_batch_refuses_a_folder_with_results_but_no_lock():
    import run_batch
    out = _batch("pytest_nolock")
    try:
        (out / "ag-140").mkdir(parents=True)
        (out / "ag-140" / "result.json").write_text("{}")
        with pytest.raises(SystemExit):
            run_batch.main(["--ids", "ag-140", "--name", "pytest_nolock", "--agents", "none"])
        assert not (out / "lock.json").exists()
    finally:
        shutil.rmtree(out, ignore_errors=True)


def test_batch_lock_checks_the_environment(monkeypatch):
    import run_batch
    a = run_batch.make_lock("x", [{"id": "c", "sha256": "0"}], "rule", 1, 1, "{}")
    monkeypatch.setattr(run_batch, "_versions", lambda: {"networkx": "0.0"})
    b = run_batch.make_lock("x", [{"id": "c", "sha256": "0"}], "rule", 1, 1, "{}")
    assert run_batch.check_lock(a, b) == ["versions"] and a["lock_id"] != b["lock_id"]


@pytestmark_fixture
def test_refinalize_never_accepts_an_old_drawing(tmp_path):
    out = _ota_dir(tmp_path)
    assert delivery.finalize(out, env=FixtureEnv())["delivered_from"] == "final"

    class Silent:                                   # returns normally but writes nothing
        def render(self, n, layout, path):
            return path
    res = delivery.finalize(out, env=Silent())
    assert res["delivered_from"] == "none" and res["fail_reason"] == "svg_missing"


@pytestmark_fixture
def test_changed_drawing_file_is_not_delivered(tmp_path):
    out = _ota_dir(tmp_path)
    delivery.finalize(out, env=FixtureEnv())
    (out / "candidates" / "final.svg").write_text("<svg/>")
    assert delivery.assemble(out)["delivered_from"] == "none"


@pytestmark_fixture
def test_a_failed_drawing_is_not_shared_with_identical_candidates(tmp_path):
    out = _ota_dir(tmp_path)

    class FlakyEnv(FixtureEnv):
        calls = 0

        def render(self, n, layout, path):
            FlakyEnv.calls += 1
            if FlakyEnv.calls == 1:
                raise RuntimeError("temporary")
            return super().render(n, layout, path)
    res = delivery.finalize(out, env=FlakyEnv())
    assert res["candidates"]["final"]["error"].startswith("render_error")
    assert res["candidates"]["last_ok"]["same_as"] is None          # drawn again, not copied
    assert res["delivered_from"] == "last_ok"
    assert res["candidates"]["baseline"]["same_as"] == "last_ok"


@pytestmark_fixture
def test_shared_record_needs_its_drawing_intact(tmp_path):
    out = _ota_dir(tmp_path)
    delivery.finalize(out, env=FixtureEnv(), only="final")
    (out / "candidates" / "final.svg").unlink()
    calls = []

    class Counting(FixtureEnv):
        def render(self, n, layout, path):
            calls.append(path)
            return super().render(n, layout, path)
    res = delivery.finalize(out, env=Counting(), only="last_ok")
    assert calls and res["candidates"]["last_ok"]["same_as"] is None
    assert res["delivered_from"] == "last_ok"


def test_batch_stops_when_the_code_changes(monkeypatch):
    import run_batch
    out = _batch("pytest_code")
    try:
        real = run_batch.code_hash
        seen = {"n": 0}

        def changing():
            seen["n"] += 1
            return real() if seen["n"] <= 3 else "changed"          # lock, resume check, before stages
        monkeypatch.setattr(run_batch, "code_hash", changing)
        with pytest.raises(SystemExit):
            run_batch.main(["--ids", "ag-140", "--name", "pytest_code", "--agents", "none"])
        assert not (out / "current" / "ag-140.json").exists()       # nothing published under the lock
        st = json.loads((out / "attempts" / "ag-140" / "1" / "state.json").read_text())
        assert st["run_status"] == "code_changed"
    finally:
        shutil.rmtree(out, ignore_errors=True)


def test_batch_refuses_ids_that_differ_only_in_case(tmp_path):
    import run_batch
    (tmp_path / "x").mkdir()
    (tmp_path / "y").mkdir()
    (tmp_path / "x" / "Ab.sp").write_text("* t\nR1 a 0 1k\n.end\n")
    (tmp_path / "y" / "ab.sp").write_text("* t\nR1 a 0 2k\n.end\n")
    lst = tmp_path / "list.txt"
    lst.write_text(f"{tmp_path / 'x' / 'Ab.sp'}\n{tmp_path / 'y' / 'ab.sp'}\n")
    out = _batch("pytest_case")
    try:
        with pytest.raises(SystemExit):
            run_batch.main(["--list", str(lst), "--name", "pytest_case"])
    finally:
        shutil.rmtree(out, ignore_errors=True)
