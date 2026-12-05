"""
Formal batch run (Zhaoting's Z5): every circuit of a locked input list through the delivery chain
(agents/delivery.py), each step in its own subprocess with a timeout; a crash or a timeout is
recorded and the run goes on. Offline metrics: python -m agents.eval.report <outdir>.

Usage (from project/):
    python scripts/delivery/run_batch.py --all                      # the 189 dataset circuits
    python scripts/delivery/run_batch.py --subset proto20           # a subset of datasets/subsets/
    python scripts/delivery/run_batch.py --list inputs.txt          # one SPICE path per line (e.g. the public set)
    python scripts/delivery/run_batch.py --ids ag-142 ag-364
    python scripts/delivery/run_batch.py --resume NAME [--force]    # continue (or, with --force, rerun) a batch
  options: --name NAME (output folder results/runs/batch_NAME/), --agents rule|none, --timeout S

The lock (lock.json) is written once, when the batch folder is created, and never changed (Codex
review rounds 2-3). It fixes what decides the results: the inputs (copied into inputs/, sha256), the
agents, the timeouts, the acceptance config (one snapshot, acceptance.lock.yaml, and its sha256),
the code that runs (sha256 of the .py/.yaml/.json files of agents/, acceptance/, netlist_ir/ and this
script), the Python and package versions and the environment. Any later call must match all of these,
or it stops: use a new --name. Git commit and dirty state are provenance, recorded for every call in
invocations.jsonl (not compared, so a doc-only commit does not block a resume); a batch created from
uncommitted code is marked "development". A folder that already holds results but no lock is refused.
One call at a time per batch (a lock file, batch.lock).

Each attempt at a circuit gets its own permanent folder attempts/<id>/<n>/; nothing is moved. When
the attempt is finished, current/<id>.json (a small pointer) is replaced atomically. A result
counts for the batch only if it carries the batch's lock id.

Output, results/runs/batch_NAME/:
    lock.json, acceptance.lock.yaml, inputs/<id>.sp, invocations.jsonl, attempts.jsonl, batch.lock
    attempts/<id>/<n>/   netlist.json (0.2 truth), stages/, candidates/, state.json, result.json, *.log
    current/<id>.json    which attempt is the circuit's result
    manifest.csv         one row per circuit (DRAFT fields, item 5(b) of SHARED_WORK: to confirm with Yaohui)
"""
from __future__ import annotations

import argparse
import csv
import fcntl
import hashlib
import json
import platform

import subprocess
import sys
import time
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from agents.delivery import CHAIN, CONFIG_FILE, assemble  # noqa: E402

DATASETS = ["datasets/verified93/spice", "datasets/razavi_cmos96/spice"]
CODE = ["agents", "acceptance", "netlist_ir", "scripts/delivery/run_batch.py"]
CODE_SUFFIXES = (".py", ".yaml", ".json")
LOCK_VERSION = "0.2"
MANIFEST_FIELDS = ["circuit_id", "run_status", "delivered_from", "delivered_file", "ir_status",
                   "svg_status", "fail_stage", "fail_reason", "runtime_s", "result"]
LOCK_KEYS = ("lock_version", "inputs", "agents", "stage_timeout_s", "finalize_timeout_s", "config_sha256",
             "code_sha256", "python", "versions", "env")
PACKAGES = ("networkx", "matplotlib", "numpy", "jsonschema", "fonttools")


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def code_hash() -> str:
    h = hashlib.sha256()
    for c in CODE:
        p = ROOT / c
        files = [p] if p.is_file() else sorted(q for q in p.rglob("*") if q.is_file() and "__pycache__" not in q.parts
                                                and q.suffix in CODE_SUFFIXES)
        for f in files:
            h.update(str(f.relative_to(ROOT)).encode() + b"\0" + f.read_bytes() + b"\0")
    return h.hexdigest()


def dataset_paths() -> dict[str, Path]:
    out = {}
    for d in DATASETS:
        for p in sorted((ROOT / d).glob("*.sp")):
            out[p.stem] = p
    return out


def select(a) -> list[tuple[str, Path]]:
    if a.list:
        paths = [Path(line.strip()) for line in Path(a.list).read_text().splitlines()
                 if line.strip() and not line.startswith("#")]
        return [(p.stem, p if p.is_absolute() else (Path.cwd() / p)) for p in paths]
    ds = dataset_paths()
    if a.all:
        return sorted(ds.items())
    if a.subset:
        sub = json.loads((ROOT / "datasets" / "subsets" / f"{a.subset}.json").read_text())
        ids = [c if isinstance(c, str) else c["id"] for c in sub["circuits"]]
    else:
        ids = a.ids
    missing = [i for i in ids if i not in ds]
    if missing:
        sys.exit(f"unknown circuit ids: {missing}")
    return [(i, ds[i]) for i in ids]


def _git(*args) -> str | None:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return None


def provenance() -> dict:
    commit = (_git("rev-parse", "HEAD") or "").strip() or None
    dirty_out = _git("status", "--porcelain", "--", *CODE)
    return {"git_commit": commit, "git_dirty": None if dirty_out is None else bool(dirty_out.strip())}


def _versions() -> dict:
    out = {}
    for pkg in PACKAGES:
        try:
            out[pkg] = metadata.version(pkg)
        except metadata.PackageNotFoundError:
            out[pkg] = None
    return out


def make_lock(name: str, inputs: list[dict], agents: str, timeout: float, fin_timeout: float,
              config_text: str) -> dict:
    lock = {"lock_version": LOCK_VERSION, "name": name, "inputs": inputs, "agents": agents,
            "stage_timeout_s": timeout, "finalize_timeout_s": fin_timeout,
            "config_sha256": _sha(config_text.encode()), "code_sha256": code_hash(),
            "python": f"{platform.python_implementation()} {platform.python_version()} ({sys.executable})",
            "versions": _versions(), "env": "MockEnv (Alessio's stand-in router and matplotlib renderer)",
            "model": None if agents in ("rule", "none") else agents}
    lock["lock_id"] = _sha(json.dumps({k: lock[k] for k in LOCK_KEYS}, sort_keys=True).encode())[:16]
    return lock


def check_lock(old: dict, new: dict) -> list[str]:
    return [k for k in LOCK_KEYS if old.get(k) != new.get(k)]


def _write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, default=str))
    tmp.replace(path)


def _state(d: Path) -> dict:
    p = d / "state.json"
    return json.loads(p.read_text()) if p.exists() else {}


def _set_state(d: Path, **kw) -> None:
    st = _state(d)
    st.update(kw)
    _write_json(d / "state.json", st)


def current(out: Path, cid: str, lock: dict) -> dict | None:
    """The circuit's current result, only if it belongs to this lock."""
    p = out / "current" / f"{cid}.json"
    if not p.exists():
        return None
    ptr = json.loads(p.read_text())
    r = out / ptr["attempt_dir"] / "result.json"
    if ptr.get("lock_id") != lock["lock_id"] or not r.exists():
        return None
    res = json.loads(r.read_text())
    return res if res.get("lock_id") == lock["lock_id"] else None


def _run(cmd, d: Path, log: str, timeout: float) -> str | None:
    """None if it finished, else why not."""
    with open(d / log, "a") as f:
        try:
            p = subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, timeout=timeout)
        except subprocess.TimeoutExpired:
            return f"timeout after {timeout:.0f} s"
    return None if p.returncode == 0 else f"exit code {p.returncode}"


class CodeChanged(RuntimeError):
    """The code that runs is no longer the locked code: nothing more is published under this lock."""


def _check_code(lock: dict, d: Path, where: str) -> None:
    if code_hash() != lock["code_sha256"]:
        _set_state(d, run_status="code_changed", error=f"code changed {where}")
        raise CodeChanged(f"the code changed {where}; {d} is kept for diagnosis, not published")


def run_one(cid: str, out: Path, lock: dict) -> dict:
    src = out / "inputs" / f"{cid}.sp"
    want = next(i["sha256"] for i in lock["inputs"] if i["id"] == cid)
    if _sha(src.read_bytes()) != want:
        sys.exit(f"{src} no longer matches the lock")
    base = out / "attempts" / cid
    base.mkdir(parents=True, exist_ok=True)
    n = 1 + max((int(p.name) for p in base.iterdir() if p.name.isdigit()), default=0)
    d = base / str(n)
    d.mkdir()
    t0 = time.time()
    _check_code(lock, d, "before the stages")
    why = _run([sys.executable, "-m", "agents.delivery", "stages", str(src), str(d), "--agents", lock["agents"]],
               d, "stages.log", lock["stage_timeout_s"])
    if why and _state(d).get("run_status") is None:
        _set_state(d, run_status="timeout" if why.startswith("timeout") else "error", error=f"stages: {why}")
    stage_s = time.time() - t0
    # each candidate is accepted in its own subprocess, with its own budget, so one that hangs does
    # not keep the earlier stages from being accepted
    fin_errors = {}
    for name in CHAIN:
        _check_code(lock, d, f"before accepting {name}")
        why = _run([sys.executable, "-m", "agents.delivery", "finalize", str(d), "--only", name,
                    "--config", str(out / "acceptance.lock.yaml")], d, "finalize.log", lock["finalize_timeout_s"])
        if why:
            fin_errors[name] = why
    _check_code(lock, d, "before publishing")
    res = assemble(d, run_status="finalize_error" if fin_errors and _state(d).get("run_status") in (None, "ok")
                   else None)
    res.update(lock_id=lock["lock_id"], attempt=n, finalize_errors=fin_errors,
               runtime_s={"stages": round(stage_s, 2), "total": round(time.time() - t0, 2)})
    _write_json(d / "result.json", res)
    _write_json(out / "current" / f"{cid}.json", {"attempt_dir": str(d.relative_to(out)), "attempt": n,
                                                  "lock_id": lock["lock_id"]})
    with open(out / "attempts.jsonl", "a") as f:
        f.write(json.dumps({"id": cid, "attempt": n, "finished": time.strftime("%Y-%m-%dT%H:%M:%S"),
                            "lock_id": lock["lock_id"], "run_status": res.get("run_status"),
                            "delivered_from": res["delivered_from"], "runtime_s": res["runtime_s"]["total"]}) + "\n")
    return res


def delivered_intact(res: dict, attempt: Path | None) -> bool:
    """The delivered drawing passed both layers AND is still there with the accepted content."""
    df = res.get("delivered_from", "none")
    rec = res.get("candidates", {}).get(df)
    if df == "none" or not rec:
        return False
    ok = rec.get("ir_status") == "pass" and rec.get("svg_status") == "pass" and rec.get("error") is None \
        and bool(rec.get("svg")) and bool(rec.get("svg_sha256"))
    if ok and attempt is not None:
        f = attempt / rec["svg"]
        ok = f.exists() and _sha(f.read_bytes()) == rec["svg_sha256"]
    return ok


def manifest_row(cid: str, res: dict, attempt_dir: str = "", attempt: Path | None = None) -> dict:
    df = res.get("delivered_from", "none")
    if df != "none" and attempt is not None and not delivered_intact(res, attempt):
        res = {**res, "delivered_from": "none", "delivered_file": None, "fail_reason": "artifact_unavailable"}
        df = "none"
    cand = res.get("candidates", {}).get(df, {}) if df != "none" else {}
    status = res.get("run_status") or "ok"
    pre = f"{attempt_dir}/" if attempt_dir else ""
    return {
        "circuit_id": cid,
        "run_status": status,
        "delivered_from": df,
        "delivered_file": f"{pre}{res['delivered_file']}" if res.get("delivered_file") else "",
        "ir_status": cand.get("ir_status", ""),
        "svg_status": cand.get("svg_status", ""),
        "fail_stage": res.get("stage_reached", "") if status != "ok" else "",
        "fail_reason": (res.get("fail_reason") or "") if df == "none" else "",
        "runtime_s": (res.get("runtime_s") or {}).get("total", ""),
        "result": f"{pre}result.json" if pre else "",
    }


def write_manifest(out: Path, lock: dict) -> Path:
    rows = []
    for item in lock["inputs"]:
        res = current(out, item["id"], lock)
        if res is None:
            rows.append(manifest_row(item["id"], {"run_status": "not_run", "delivered_from": "none",
                                                  "fail_reason": "not_run"}))
            continue
        ptr = json.loads((out / "current" / f"{item['id']}.json").read_text())
        rows.append(manifest_row(item["id"], res, ptr["attempt_dir"], out / ptr["attempt_dir"]))
    path = out / "manifest.csv"
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, MANIFEST_FIELDS)
        w.writeheader()
        w.writerows(rows)
    return path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--all", action="store_true")
    g.add_argument("--subset")
    g.add_argument("--list")
    g.add_argument("--ids", nargs="+")
    g.add_argument("--resume", metavar="NAME", help="continue the batch results/runs/batch_NAME/ from its lock")
    ap.add_argument("--name")
    ap.add_argument("--agents", choices=["rule", "none"])
    ap.add_argument("--timeout", type=float)
    ap.add_argument("--force", action="store_true", help="rerun every circuit of the same lock")
    a = ap.parse_args(argv)

    if a.resume:
        out = ROOT / "results" / "runs" / f"batch_{a.resume}"
        if not (out / "lock.json").exists():
            sys.exit(f"{out} has no lock.json: nothing to resume")
    else:
        name = a.name or ("all" if a.all else a.subset or (Path(a.list).stem if a.list else "ids"))
        out = ROOT / "results" / "runs" / f"batch_{name}"
    out.mkdir(parents=True, exist_ok=True)
    guard = open(out / "batch.lock", "w")
    try:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit(f"another run_batch.py is working on {out}")

    if (out / "lock.json").exists():
        lock = json.loads((out / "lock.json").read_text())
        snap = (out / "acceptance.lock.yaml").read_text()
        if a.resume:
            inputs = lock["inputs"]
            agents, timeout, fin = lock["agents"], lock["stage_timeout_s"], lock["finalize_timeout_s"]
        else:
            cfg = json.loads(CONFIG_FILE.read_text())
            inputs = [{"id": cid, "sha256": _sha(p.read_bytes())} for cid, p in select(a)]
            agents = a.agents or cfg["batch"]["agents"]
            timeout = a.timeout or cfg["batch"]["stage_timeout_s"]
            fin = cfg["batch"]["finalize_timeout_s"]
            snap = CONFIG_FILE.read_text()
        cur = make_lock(lock.get("name"), inputs, agents, timeout, fin, snap)
        bad = check_lock(lock, cur)
        if _sha((out / "acceptance.lock.yaml").read_bytes()) != lock.get("config_sha256"):
            bad.append("acceptance.lock.yaml")
        if bad:
            sys.exit(f"{out}/lock.json differs in {bad}: this batch was locked with other inputs, settings, "
                     f"code or environment. Use a new --name (the lock is never changed).")
    else:
        if any(p.name not in ("batch.lock",) for p in out.iterdir()):
            sys.exit(f"{out} holds files but no lock.json (results of an older runner?): use a new --name")
        config_text = CONFIG_FILE.read_text()
        cfg = json.loads(config_text)
        chosen = select(a)
        if len({cid.casefold() for cid, _ in chosen}) != len(chosen):
            sys.exit("two inputs share a circuit id (file stem, case ignored: folders may not tell them apart)")
        (out / "inputs").mkdir()
        inputs = []
        for cid, p in chosen:
            data = p.read_bytes()
            (out / "inputs" / f"{cid}.sp").write_bytes(data)
            inputs.append({"id": cid, "sha256": _sha(data)})
        lock = make_lock(name, inputs, a.agents or cfg["batch"]["agents"], a.timeout or cfg["batch"]["stage_timeout_s"],
                         cfg["batch"]["finalize_timeout_s"], config_text)
        lock["sources"] = {cid: str(p) for cid, p in chosen}
        prov = provenance()
        lock.update(created=time.strftime("%Y-%m-%dT%H:%M:%S"), **prov,
                    development=prov["git_dirty"] is not False or prov["git_commit"] is None)
        (out / "acceptance.lock.yaml").write_text(config_text)
        _write_json(out / "lock.json", lock)
    with open(out / "invocations.jsonl", "a") as f:
        f.write(json.dumps({"started": time.strftime("%Y-%m-%dT%H:%M:%S"),
                            "argv": sys.argv[1:] if argv is None else argv, **provenance()}) + "\n")

    t0 = time.time()
    ids = [i["id"] for i in lock["inputs"]]
    for k, cid in enumerate(ids, 1):
        if current(out, cid, lock) is not None and not a.force:
            continue
        try:
            res = run_one(cid, out, lock)
        except CodeChanged as e:
            write_manifest(out, lock)
            sys.exit(str(e))
        print(f"[{k}/{len(ids)}] {cid}: {res.get('run_status')} delivered_from={res['delivered_from']}"
              f" ({res['runtime_s']['total']} s)", flush=True)
    with open(out / "invocations.jsonl", "a") as f:
        f.write(json.dumps({"finished": time.strftime("%Y-%m-%dT%H:%M:%S"), "wall_s": round(time.time() - t0, 1)})
                + "\n")
    print("manifest:", write_manifest(out, lock))
    guard.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
