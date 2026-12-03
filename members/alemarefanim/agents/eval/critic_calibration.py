"""
Known-answer test for the vision critic on its own (contribution C4: which conventions the model can
see in one picture, with no reference to compare and no code findings). It uses the judge's pairs
(judge_calibration.py): the critic sees one picture at a time, the broken copy or the original, with
the netlist and structure. On the broken copy it should name the break; on the original it should not.

  found (strict): a critique with the broken rule.
  found (loose):  also a critique of another rule that names a changed device or net (for example a
                  turned-around differential-pair device reported under SYM instead of R4). Whole-
                  drawing breaks (R3, R13) count only strictly.
The originals are the gallery's redraws, not perfect drawings, so a critique of an original is not
always wrong. The number that matters there is how often the broken rule is raised on the original
too: then finding it on the broken copy tells nothing.
"""
from __future__ import annotations

from agents.eval.judge_calibration import changed_items, changed_names


def found(critiques: list[dict], rule: str, names: set[str], whole: bool) -> dict:
    strict = any(c["rule"] == rule for c in critiques)
    loose = strict or (not whole and any(set(c["targets"]) & names for c in critiques))
    return {"strict": strict, "loose": loose}


def judge_pair(p: dict, broken: list[dict], original: list[dict]) -> dict:
    """broken / original: the model's critiques ({rule, targets, message, severity, ...}) of each picture."""
    ch = changed_items(p)
    names = changed_names(ch)
    return {"found": found(broken, p["rule"], names, ch["whole"]),
            "on_original": found(original, p["rule"], names, ch["whole"]),
            "changed": sorted(names) if not ch["whole"] else ["(whole drawing)"]}


def summarize(records: list[dict]) -> dict:
    rs = [r for r in records if "error" not in r]

    def tally(rows):
        out = {"pairs": len(rows)}
        for k in ("strict", "loose"):
            out[f"found_{k}"] = sum(r["found"][k] for r in rows)
            out[f"on_original_{k}"] = sum(r["on_original"][k] for r in rows)
            out[f"tells_apart_{k}"] = sum(r["found"][k] and not r["on_original"][k] for r in rows)
        return out
    n_b = [len(r["broken_critiques"]) for r in rs]
    n_o = [len(r["original_critiques"]) for r in rs]
    return {
        "all": tally(rs),
        "per_rule": {rule: tally([r for r in rs if r["rule"] == rule]) for rule in dict.fromkeys(r["rule"] for r in rs)},
        "critiques_per_picture": {"broken": round(sum(n_b) / len(rs), 2) if rs else None,
                                  "original": round(sum(n_o) / len(rs), 2) if rs else None},
        "unknown_names": sum(r["unknown_names"] for r in rs),
        "errors": len(records) - len(rs),
    }
