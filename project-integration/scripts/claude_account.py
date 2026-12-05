"""Command-line entry point for the existing Claude Code account helper."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agents.llm.account import main  # noqa: E402


if __name__ == '__main__':
    raise SystemExit(main())
