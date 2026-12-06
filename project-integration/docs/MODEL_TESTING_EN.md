# Testing the model pipeline on another computer

This guide tests the shared formal delivery pipeline with a **real Claude Code account**. It uses
`ModelL1Agent`, `VisionCritic`, and `LLMRefiner` with Zhaoting's parser and verifier and Yaohui's
Schemdraw routing and rendering. The independent `ClaudeL1` / MCP workbench and the optional
pairwise judge are not used by this entry point.

The example input is a development sample, not a held-out benchmark. Passing it does not establish
that all SPICE circuits are supported or that the model improves readability.

## 1. Get the current project and prepare Python

Use an up-to-date checkout of the team repository. From its root, check for local changes before
pulling the latest `main`:

```bash
git status --short --branch
git pull --ff-only origin main
git log -1 --oneline
cd project-integration
python -m venv .venv
```

If there are uncommitted changes or the pull cannot fast-forward, preserve your work and resolve that
before continuing. Use Python 3.11 or newer. Activate the environment:

```bash
# macOS / Linux
source .venv/bin/activate
```

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

From `project-integration/`, install the project requirements and pytest:

```bash
python -m pip install -r requirements.txt
python -m pip install pytest
python -m pytest tests
```

The tests exercise the integration using fake model responses; they do **not** establish that the
live model or account works. Python may be named `python3` on some systems.

## 2. Check Claude Code and account access

Install Claude Code on the test computer and sign in with your own supported Claude subscription.
This entry point uses the repository's `ClaudeCLI` client and account authentication; an unrelated
API key or another provider's endpoint is not automatically used. If the executable is not on PATH
and cannot be found by the client's VS Code extension fallback, set `CLAUDE_BIN` to its full path.

```bash
python scripts/claude_account.py status
# If not signed in, run:
python scripts/claude_account.py login
```

The client uses the default model configured in `agents/llm/claude_cli.py`. If your account cannot
use it, specify an available Claude Code model identifier with `--model-name YOUR_MODEL_ID` in the
commands below. Do not put account credentials in the repository or in test reports.

Live requests send circuit details and generated images to the model and can consume account usage.
Only test circuits that may be sent to the service. The client caches prompts and replies under
`project-integration/results/runs/llm_cache/` and logs usage in `project-integration/results/runs/llm_usage.jsonl`; these local files can
contain circuit information. A fresh checkout normally has no model cache.

## 3. Run a real single-circuit test

From `project-integration/`, run the following without `--model-offline`. The output directory must not exist or
must be empty; choose a new name for each run. The longer per-request timeout is useful for a first
test; the normal default is 45 seconds.

```bash
python scripts/delivery/deliver_schematic.py tests/data/netlist_ir/samples/ag-1605.spi \
  --out results/runs/test_model-smoke --model --model-timeout 120
```

On Windows PowerShell, put the command on one line, or replace the line-continuation backslash with a
PowerShell backtick. The script may return a verified baseline after a model failure, so the exit code
or a generated picture alone does not prove the live model succeeded.

Inspect the actual result:

```bash
python -m json.tool results/runs/test_model-smoke/delivery.json
python -m json.tool results/runs/test_model-smoke/stages/index.json
```

- `optimization_mode: "model"` means model mode was requested, not that it completed successfully.
- `model_run.fallback_reason` and `model_run.failed_stage` identify an exhausted model request or a
  model-picture failure. A non-null fallback reason with `delivered_from: "baseline"` means the
  model path failed and the baseline passed verification; do not report it as model success.
- `model_run.calls.live` counts live calls attempted; `cached` counts cache hits. A live count by
  itself does not establish that every individual L1, critic and refiner request succeeded. If all
  calls were cached, the run does not demonstrate that the current account can make live calls.
  For a fresh live check, use a separate fresh checkout with an empty local model cache; preserve any
  existing cache rather than deleting it.
- `stages/index.json` reports `completed`, `failed`, `blocked`, or `skipped`. A completed stage means
  its loop finished; inspect the corresponding `*.verification.json` for its IR and SVG verdicts.
  L1 can stop without a proposal, and L2 may have no critique requiring a refiner call. The current
  manifest reports aggregate model calls rather than separate per-agent call counts.
- `ir_status` and `svg_status` must both be `pass` for delivery. `delivered_from: "none"` means no
  drawing passed the required checks. A pass establishes the implemented checks, not visual quality.
- `optimized` indicates whether the chosen layout differs from the baseline; it does not establish
  that the result looks better. Inspect `drawing.svg`, `attempt-*.json`, `l1.jsonl`, `l2.jsonl`, and
  the `stages/` snapshots when they exist. The logs record attempted edits and gate decisions.

The model's PNG is rasterized from the same formal SVG representation used for final acceptance.
Font availability and SVG viewers can still affect the appearance; review the actual delivered SVG.

## 4. Compare the baseline, rules, and model

Use separate new output directories and the same input. From `project-integration/`:

```bash
python scripts/delivery/deliver_schematic.py tests/data/netlist_ir/samples/ag-1605.spi --out results/runs/test_baseline --no-optimize
python scripts/delivery/deliver_schematic.py tests/data/netlist_ir/samples/ag-1605.spi --out results/runs/test_rule --optimize
python scripts/delivery/deliver_schematic.py tests/data/netlist_ir/samples/ag-1605.spi --out results/runs/test_model --model --model-timeout 120
```

Compare delivery origins, IR/SVG reports, stage logs and drawings. In particular, check crossings,
labels, wire length, bends, device overlap, and whether text remains legible. Do not count a fallback
baseline or a cached-only run as evidence of a successful live model improvement. Model suggestions
can be rejected by the gates, and a valid result need not contain an accepted edit.

Once the single-circuit test works, repeat on a documented mix of simple and complex inputs. The
batch script defaults to model mode and can make multiple requests per circuit. It has a 240-second
per-circuit hard timeout by default; if that timeout kills the process before model retries finish,
the batch records a timeout and cannot guarantee a baseline fallback. Adjust `--timeout` and
`--model-timeout` as needed, or use `--no-optimize` / `--optimize` for baseline / rule comparisons.
For experimental complex-circuit label recovery, add `--recover-congestion` and inspect readability.

Record the commit, Python version, selected model, input names, commands, exit status, delivery origin,
IR/SVG results, fallback reason, live/cached call counts, timings, and visual observations. Exclude
credentials and only share circuit data or model logs if the team is authorized to share them.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| `claude executable not found` | Install Claude Code, put `claude` on PATH, or set `CLAUDE_BIN`. |
| Not signed in or subscription rejected | Run the account `status` and `login` commands above with the intended account. |
| Model unavailable or request timeout | Check account/model access, use `--model-name` if needed, and adjust `--model-timeout`. Inspect `request_failures` and `fallback_reason`. |
| `offline and not cached` | Remove `--model-offline` for a live test; offline mode only replays existing cache entries. |
| SVG/IR is `fail` or `unverifiable` | Inspect `attempt-*.json` and `stages/*.verification.json`. Unsupported devices and difficult routing can prevent delivery even when the model works. |
| Model image rendering fails | Check `resvg-py`, Schemdraw, the formal SVG error, and the recorded fallback reason. |
| Output directory is not empty | Choose a new output directory; the script deliberately avoids overwriting results. |
