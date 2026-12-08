"""Test-wide settings. The learned L2 rules (agents/rubric/l2_auto_rules.yaml, docs/L2_AUTO_RULES.md)
change as the learning loop runs, so the suite runs on the base rules alone unless a test opts in
(tests/test_l2_auto_rules.py points TEAM4_L2_AUTO_RULES at its own files)."""
import os

os.environ.setdefault("TEAM4_L2_AUTO_RULES", "off")
