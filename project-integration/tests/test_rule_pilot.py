"""The pilot sample for inducing L2 rules (scripts/datasets/rule_pilot_select.py): drawn from the
rule pool only, deterministic, and matching the committed datasets/rule_pool/pilot.csv."""
import csv
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("rule_pilot_select",
                                              ROOT / "scripts/datasets/rule_pilot_select.py")
sel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sel)


def test_pilot_is_rule_pool_only_and_deterministic():
    split = json.loads(sel.SPLIT.read_text(encoding="utf-8"))
    pool = {r["id"] for r in split["rule_pool"]}
    banned = {t["id"] for t in split["test"]} | set(split["development"])
    a, b = sel.select(), sel.select()
    ids = [r["id"] for r in a]
    assert ids == [r["id"] for r in b] and len(set(ids)) == 24
    assert set(ids) <= pool and not set(ids) & banned


def test_pilot_csv_matches_selection():
    on_disk = {r["id"]: r["batch"] for r in csv.DictReader(open(sel.OUT, encoding="utf-8"))}
    assert on_disk == {r["id"]: r["batch"] for r in sel.select()}
