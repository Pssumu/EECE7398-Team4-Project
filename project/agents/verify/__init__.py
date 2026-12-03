"""Stage 6: strict verification (a stand-in until Zhaoting's verifier arrives).

    extract.py   the netlist read back from the drawing (union-find), located mismatches with hints
    match.py     typed, pin-aware graph matching of two netlists (VF2), no name trusted
    verifier.py  both together (verify), the metric comparison (compare) and the fallback policy
"""
from agents.verify.extract import DrawingReport, Mismatch, to_spice, verify_drawing  # noqa: F401
from agents.verify.match import MatchResult, typed_match  # noqa: F401
from agents.verify.verifier import Fallback, Verification, compare, verify  # noqa: F401