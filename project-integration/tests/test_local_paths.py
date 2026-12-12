"""2026-12-06 local-path fixes: saved results carry no machine paths, and output arguments are relative
to the current directory (not to the project)."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def test_claude_session_stored_without_local_repo_path():
    from agents.l1.claude_agent import portable
    pic = ROOT / "results/runs/x/ag-1_tries/step0.png"
    sess = {"events": [{"tool": "picture", "args": {}, "result": str(pic)}], "n": 3}
    out = portable(sess)
    assert out["events"][0]["result"] == "<repo>/project-integration/results/runs/x/ag-1_tries/step0.png"
    assert out["n"] == 3 and str(ROOT.parent) not in json.dumps(out)


def test_committed_results_have_no_absolute_user_paths():
    for f in (ROOT / "results").rglob("*.json"):
        if "llm_cache" in f.parts:
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        for marker in ("/Users/", "/home/", "C:\\\\Users"):
            assert marker not in text, f"{f.relative_to(ROOT)} contains a local path ({marker})"


def test_repo_bundle_help_does_not_copy(tmp_path):
    p = subprocess.run([sys.executable, str(ROOT / "scripts/reports/make_repo_bundle.py"), "--help"],
                       cwd=tmp_path, capture_output=True, text=True, timeout=60)
    assert p.returncode == 0 and "usage" in p.stdout.lower()
    assert not any(tmp_path.iterdir())


def test_parser_diff_relative_out_is_relative_to_cwd(tmp_path):
    import shutil
    standalone = tmp_path / "project-integration"
    for name in ("agents", "netlist_ir", "legacy"):
        shutil.copytree(ROOT / name, standalone / name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    scripts = standalone / "scripts/pipeline"
    scripts.mkdir(parents=True)
    shutil.copy2(ROOT / "scripts/pipeline/diff_parsers.py", scripts)
    dataset = standalone / "datasets/verified93/spice"
    dataset.mkdir(parents=True)
    shutil.copy2(sorted((ROOT / "datasets/verified93/spice").glob("*.sp"))[0], dataset)
    work = tmp_path / "elsewhere"
    work.mkdir()
    subprocess.run([sys.executable, "-I", str(scripts / "diff_parsers.py"), "--out", "rel/diff"],
                   cwd=work, check=True, capture_output=True, text=True, timeout=300)
    assert (work / "rel/diff.json").exists() and (work / "rel/diff.md").exists()
    assert not (standalone / "rel").exists()
