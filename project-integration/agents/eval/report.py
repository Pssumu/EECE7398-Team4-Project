"""
Offline metrics of a batch run (Zhaoting's Z6), recomputed from the files scripts/delivery/run_batch.py wrote;
nothing is rerun.

    python -m agents.eval.report results/runs/batch_all            # writes report.json and report.md there

Denominators (ALESSIO_REVIEW_CN E1; Codex review 2026-12-03, round 1 finding 6, rounds 2-3 finding 6):
  - every `*_rate` is over the WHOLE locked input list (lock.json), N; refused, crashed, timed-out and
    not-run circuits count as failures, they never leave the denominator;
  - conditional figures are reported with their pair count and coverage, never alone.

What is counted (DRAFT: definitions to confirm, see members/Zhaoting-Zhou/notes/MY_TASKS_DISCUSSION_CN.md):
  generation_rate        a drawing (SVG) was written and read back for at least one candidate
  ir_pass_rate           strict IR-layer pass (connectivity exactly as the 0.2 truth AND the layout
                         geometry rules) of each candidate (baseline, last_ok, final), each with its
                         coverage (how many circuits have that candidate), and of the pipeline output:
                         the candidate the pipeline ended on (completed runs), or the best one
                         rescued from the committed stages (timeout, crash)
  svg_judged_rate        the pipeline output's SVG could be judged (svg_status != unverifiable)
  delivered_rate         drawing written, both layers pass: delivered (= the dual-acceptance rate)
  delivered_from         final / last_ok / baseline / none
  fallback               kept apart: `acceptance_switch` (a completed run delivered an earlier candidate
                         than its output, because the output failed acceptance), `rescued` (a run that
                         timed out or crashed delivered from a committed stage), `internal` (Alessio's
                         gate rejections inside the pipeline, a diagnostic)
  ir_only_from           development reading: the first candidate passing the IR layer (never a delivery)
  net_match              matched nets / nets of the pipeline outputs that have an IR report, with coverage
  improvement            baseline->L1, L1->L2 (and baseline->L2 when L1 was rejected) on two metrics: the L1 problem count (agents.l1.loop.
                         problems, Alessio's weights, lower is better: L1's objective) and the rubric
                         score (agents/rubric/checks.py, higher is better: L2's objective); Y2 replaces
                         them with the unified metric. Paired by the stage's ACTUAL input and what it
                         actually handed on (stages/*.json "input", "handed_on"), so this is the
                         stage's overall effect, re-routing included; a stage that did not run gives
                         no pair; a pair with a missing value is left out.
  delivered              recomputed from the delivered candidate's own record (both layers pass, drawing
                         and its sha256 present); a result of an older format counts as not delivered
"""
from __future__ import annotations

import json
import statistics
import sys
from collections import Counter
from pathlib import Path

REPORT_VERSION = "0.2-draft"
CHAIN = ("final", "last_ok", "baseline")
NAME = {"l2": "final", "l1": "last_ok", "baseline": "baseline"}
METRICS = (("problems", False), ("rubric", True))
UNFINISHED = ("timeout", "error", "finalize_error")


RESULT_VERSION = "0.2"                                # agents/delivery.py results this report reads
NOT_RUN = {"run_status": "not_run", "delivered_from": "none", "candidates": {}}


def _load(out: Path) -> tuple[list[str], dict[str, dict], dict]:
    """The locked inputs and each one's current result (scripts/delivery/run_batch.py: current/<id>.json points
    at the attempt; a result counts only with the batch's lock id). A result of another format is
    kept as "legacy": in the denominator, never counted as delivered."""
    lock = json.loads((out / "lock.json").read_text())
    inputs = [i["id"] for i in lock["inputs"]]
    res = {}
    for cid in inputs:
        ptr_p = out / "current" / f"{cid}.json"
        r = None
        if ptr_p.exists():
            ptr = json.loads(ptr_p.read_text())
            rp = out / ptr["attempt_dir"] / "result.json"
            if rp.exists() and ptr.get("lock_id") == lock.get("lock_id"):
                r = json.loads(rp.read_text())
                r["_attempt"] = str(out / ptr["attempt_dir"])
                if r.get("lock_id") != lock.get("lock_id"):
                    r = None
        if r is None:
            r = dict(NOT_RUN)
        elif r.get("result_version") != RESULT_VERSION:
            r = {**NOT_RUN, "run_status": "legacy", "fail_reason": f"result_version {r.get('result_version')}"}
        res[cid] = r
    return inputs, res, lock


def delivered_ok(r: dict) -> bool:
    """Recomputed from the candidate record, not trusted from delivered_from alone; the drawing must
    still be in the attempt folder with the accepted content."""
    import hashlib
    rec = r.get("candidates", {}).get(r.get("delivered_from"))
    ok = bool(rec) and rec.get("ir_status") == "pass" and rec.get("svg_status") == "pass" \
        and bool(rec.get("svg")) and bool(rec.get("svg_sha256")) and rec.get("error") is None
    if ok and r.get("_attempt"):
        f = Path(r["_attempt"]) / rec["svg"]
        ok = f.exists() and hashlib.sha256(f.read_bytes()).hexdigest() == rec["svg_sha256"]
    return ok


def _rate(k: int, n: int) -> dict:
    return {"count": k, "of": n, "rate": round(k / n, 4) if n else None}


def pipeline_output(r: dict) -> tuple[str | None, bool]:
    """(chain name of the pipeline's output, rescued). A completed run: where it ended (final_origin),
    whether or not that candidate has a record (no record = unknown, never another candidate). A run
    that did not finish: the best candidate committed before it stopped (rescued)."""
    c = r.get("candidates", {})
    if r.get("stage_reached") == "done" and r.get("final_origin") in NAME:
        return NAME[r["final_origin"]], False
    return next((k for k in CHAIN if k in c), None), True


STEP = {("baseline", "l1"): "baseline->L1", ("l1", "l2"): "L1->L2", ("baseline", "l2"): "baseline->L2"}


def pairs_of(r: dict, key: str) -> dict[str, tuple[float, float] | None]:
    """Per stage that ran: (value of its actual input, value of what it handed on). The step is named
    by the actual input, so an L2 that started from the baseline (L1 rejected) is "baseline->L2".
    This is the stage's overall effect, including the re-routing at its start."""
    st = r.get("stages", {})
    out = {}
    for stage in ("l1", "l2"):
        s = st.get(stage)
        if s is None:
            continue
        step = STEP.get((s.get("input"), stage), f"{s.get('input')}->{stage}")
        before = (st.get(s.get("input")) or {}).get(key)
        after = (st.get(s.get("handed_on")) or {}).get(key)
        out[step] = (before, after) if before is not None and after is not None else None
    return out


def _improvement(pairs: list[tuple[float, float]], n: int, label: str, metric: str, higher_better: bool) -> dict:
    sign = 1 if higher_better else -1
    up = sum(1 for a, b in pairs if sign * (b - a) > 1e-9)
    down = sum(1 for a, b in pairs if sign * (b - a) < -1e-9)
    return {"step": label, "metric": metric, "pairs": len(pairs), "pair_coverage": _rate(len(pairs), n),
            "improved": up, "worse": down, "unchanged": len(pairs) - up - down,
            "improved_of_pairs": round(up / len(pairs), 4) if pairs else None,
            "improved_of_all": round(up / n, 4) if n else None,
            "mean": [round(statistics.mean(a for a, _ in pairs), 3),
                     round(statistics.mean(b for _, b in pairs), 3)] if pairs else None}


def compute(out: str | Path) -> dict:
    out = Path(out)
    inputs, res, lock = _load(out)
    n = len(inputs)
    status = Counter((r.get("run_status") or "ok") for r in res.values())
    delivered = Counter()
    ir_only = Counter(r.get("ir_only_from", "none") for r in res.values())
    have = Counter()
    ir_pass = Counter()
    gen = out_ir = svg_judged = svg_pass = switch = rescued = unknown = rescued_out = 0
    nets_m = nets_t = with_ir = 0
    fail = Counter()
    pairs = {(k, s): [] for k, _ in METRICS for s in STEP.values()}
    times = []
    for r in res.values():
        c = r.get("candidates", {})
        if any(v.get("svg") for v in c.values()):
            gen += 1
        for name, rec in c.items():
            have[name] += 1
            ir_pass[name] += rec.get("ir_status") == "pass"
        po, was_rescued = pipeline_output(r)
        rescued_out += bool(po) and was_rescued
        if po and po not in c:
            unknown += 1                                 # completed, but its output has no record
        if po and po in c:
            rec = c[po]
            out_ir += rec.get("ir_status") == "pass"
            svg_judged += rec.get("svg_status") in ("pass", "fail")
            svg_pass += rec.get("svg_status") == "pass"
            if rec.get("nets"):
                with_ir += 1
                nets_m += rec["nets"].get("nets_matched", 0)
                nets_t += rec["nets"].get("nets_total", 0)
        df = r.get("delivered_from", "none") if delivered_ok(r) else "none"
        delivered[df] += 1
        if df != "none":
            if r.get("run_status") in UNFINISHED:
                rescued += 1
            elif df != po:
                switch += 1
        else:
            reason = r.get("fail_reason") or ("artifact_unavailable" if r.get("delivered_from", "none") != "none"
                                              else "unknown")
            fail[reason] += 1
        for key, _ in METRICS:
            for step, pr in pairs_of(r, key).items():
                if pr is not None:
                    pairs.setdefault((key, step), []).append(pr)
        t = (r.get("runtime_s") or {}).get("total")
        if t is not None:
            times.append(t)
    return {
        "report_version": REPORT_VERSION, "batch": out.name, "N": n,
        "development": lock.get("development"), "agents": lock.get("agents"),
        "lock": {k: lock.get(k) for k in ("created", "git_commit", "git_dirty", "code_sha256", "stage_timeout_s",
                                          "env")},
        "run_status": dict(status),
        "generation_rate": _rate(gen, n),
        "ir_pass_rate": {**{name: {**_rate(ir_pass[name], n), "coverage": have[name]} for name in reversed(CHAIN)},
                         "pipeline_output": _rate(out_ir, n),
                         "pipeline_output_unknown": unknown, "pipeline_output_rescued": rescued_out},
        "svg_judged_rate": _rate(svg_judged, n),
        "svg_pass_rate": _rate(svg_pass, n),
        "delivered_rate": _rate(n - delivered.get("none", 0), n),
        "delivered_from": {k: delivered.get(k, 0) for k in (*CHAIN, "none")},
        "ir_only_from": {k: ir_only.get(k, 0) for k in (*CHAIN, "none")},
        "fallback": {"acceptance_switch": switch, "rescued": rescued,
                     "internal": sum((r.get("fallback_internal") or 0) for r in res.values()), "of_all": n},
        "not_delivered_reasons": dict(fail.most_common()),
        "net_match": {"nets_matched": nets_m, "nets_total": nets_t,
                      "rate": round(nets_m / nets_t, 4) if nets_t else None, "coverage": _rate(with_ir, n)},
        "improvement": [_improvement(pairs[(k, s)], n, s, k, hb) for k, hb in METRICS
                        for s in STEP.values() if (k, s) in pairs],
        "runtime_s": {"mean": round(statistics.mean(times), 2), "median": round(statistics.median(times), 2),
                      "max": max(times), "total": round(sum(times), 1)} if times else None,
    }


def to_markdown(rep: dict) -> str:
    def r(x):
        return f"{x['count']}/{x['of']} ({x['rate']:.1%})" if x.get("rate") is not None else "n/a"
    ir = rep["ir_pass_rate"]
    lines = [f"# Batch report: {rep['batch']} (report {rep['report_version']})", "",
             f"N = {rep['N']} (the locked input list). Every rate below is over N. Agents: {rep['agents']}."
             + (" **Development run (uncommitted or unknown code).**" if rep["development"] else ""), "",
             "| metric | value |", "|---|---|",
             f"| generation rate (an SVG written) | {r(rep['generation_rate'])} |"]
    for name in ("baseline", "last_ok", "final"):
        lines.append(f"| IR pass, {name} (has the candidate: {ir[name]['coverage']}) | {r(ir[name])} |")
    lines += [f"| IR pass, pipeline output (rescued from unfinished runs: {ir['pipeline_output_rescued']},"
              f" no record: {ir['pipeline_output_unknown']}) | {r(ir['pipeline_output'])} |",
              f"| SVG judged (not unverifiable) | {r(rep['svg_judged_rate'])} |",
              f"| SVG pass | {r(rep['svg_pass_rate'])} |",
              f"| **delivered (both layers pass)** | {r(rep['delivered_rate'])} |",
              "| delivered from final / last_ok / baseline / none | "
              + " / ".join(str(v) for v in rep["delivered_from"].values()) + " |",
              "| IR-only reading from final / last_ok / baseline / none (development) | "
              + " / ".join(str(v) for v in rep["ir_only_from"].values()) + " |",
              f"| fallback: acceptance switch / rescued / internal gate | {rep['fallback']['acceptance_switch']} / "
              f"{rep['fallback']['rescued']} / {rep['fallback']['internal']} |",
              f"| net match | {rep['net_match']['nets_matched']}/{rep['net_match']['nets_total']}"
              f" nets, coverage {r(rep['net_match']['coverage'])} |",
              f"| run status | {rep['run_status']} |", "",
              "| improvement | metric | pairs | improved | worse | improved of pairs | improved of all N |",
              "|---|---|---|---|---|---|---|"]
    for im in rep["improvement"]:
        lines.append(f"| {im['step']} | {im['metric']} | {im['pairs']} | {im['improved']} | {im['worse']} | "
                     f"{im['improved_of_pairs']} | {im['improved_of_all']} |")
    lines += ["", f"Not delivered, by reason: {rep['not_delivered_reasons']}", "",
              f"Runtime (s): {rep['runtime_s']}", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("usage: python -m agents.eval.report <batch output folder>", file=sys.stderr)
        return 2
    out = Path(argv[0])
    rep = compute(out)
    (out / "report.json").write_text(json.dumps(rep, indent=1, default=str))
    (out / "report.md").write_text(to_markdown(rep))
    print(to_markdown(rep))
    return 0


if __name__ == "__main__":
    sys.exit(main())
