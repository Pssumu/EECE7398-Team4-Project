"""Strict intermediate acceptance and model images for the formal delivery path."""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path
import xml.etree.ElementTree as ET

from jsonschema.exceptions import ValidationError

from acceptance.convert import verify_layout
from agents.export import merge_overlaps
from agents.llm.claude_cli import LLMError
from agents.loop.interfaces import VerifyResult


class ModelUnavailable(RuntimeError):
    """An exhausted model request or unavailable model image."""


class RetryingModel:
    """Bounded retries; all callers share the same underlying model and usage counters."""
    def __init__(self, client, attempts=3):
        self.client, self.attempts = client, attempts
        self.failures = []

    def ask(self, *args, **kwargs):
        for _ in range(self.attempts):
            try:
                return self.client.ask(*args, **kwargs)
            except (LLMError, OSError, ValueError, ValidationError, subprocess.TimeoutExpired) as exc:
                self.failures.append(str(exc))
        raise ModelUnavailable(f'model failed after {self.attempts} attempts: {self.failures[-1]}')


def model_image(env, n, layout, directory, name='current'):
    """Rasterize the same exported SVG geometry used in final acceptance, as <name>.svg / <name>.png
    in `directory` (the judge draws its two pictures under different names, so one does not
    overwrite the other)."""
    try:
        import resvg_py
        exported, _ = merge_overlaps(layout)
        svg = Path(directory) / f'{name}.svg'
        png = Path(directory) / f'{name}.png'
        env.render(n, exported, str(svg))
        view = ET.parse(svg).getroot().get('viewBox', '').split()
        if len(view) != 4 or float(view[2]) <= 0 or float(view[3]) <= 0:
            raise ValueError('formal SVG has no valid viewBox')
        size = {'width': 1600} if float(view[2]) >= float(view[3]) else {'height': 1600}
        png.write_bytes(resvg_py.svg_to_bytes(svg_path=str(svg), background='#ffffff', **size))
        return str(png)
    except (ImportError, OSError, RuntimeError, ValueError, ET.ParseError) as exc:
        raise ModelUnavailable(f'cannot render model image from formal SVG: {exc}') from exc


class DeliveryJudge:
    """The pairwise judge as the formal delivery uses it (docs/L2_RULES_DISCUSSION_CN.md 10.9):
    it only breaks ties in the gate (step 6: no rubric gain, nothing lost), at most `max_comparisons`
    comparisons per circuit (two model requests each: the delivery gives the judge a client without
    retries, so the requests stay within 2 * max_comparisons); once they are spent, the loop stops
    asking (`exhausted`) and such candidates are rejected as without a judge. A comparison whose
    model request, picture or picture folder fails counts as no preference, so a judge failure never
    drops the L1 or L2 result."""
    def __init__(self, judge, max_comparisons=10):
        if max_comparisons < 1:
            raise ValueError('max_comparisons must be positive')
        self.judge, self.max_comparisons = judge, max_comparisons
        self.comparisons = self.preferred = 0
        self.failures = []
        self.verdicts = []                   # one per comparison: votes and reasons, or the failure
        self.last = None

    @property
    def exhausted(self):
        return self.comparisons >= self.max_comparisons

    def prefers(self, n, s, candidate, current):
        self.last = None
        if self.exhausted:
            return False
        self.comparisons += 1
        try:
            ok = self.judge.prefers(n, s, candidate, current)
        except (ModelUnavailable, OSError) as exc:
            self.failures.append(f'{type(exc).__name__}: {exc}')
            self.verdicts.append({'comparison': self.comparisons, 'failure': self.failures[-1]})
            return False
        self.last = self.judge.last
        self.verdicts.append({'comparison': self.comparisons, **self.last.summary()})
        self.preferred += bool(ok)
        return ok

    def stats(self):
        return {'comparisons': self.comparisons, 'max_comparisons': self.max_comparisons,
                'preferred': self.preferred, 'failures': len(self.failures)}


class StrictFormalEnv:
    """Every candidate must pass the same truth/actual-SVG checks as final delivery."""
    def __init__(self, env, truth):
        self.env, self.truth = env, truth

    def route(self, n, layout):
        return self.env.route(n, layout)

    def metrics(self, n, layout):
        return self.env.metrics(n, layout)

    def render(self, n, layout, path):
        return self.env.render(n, layout, path)

    def verify(self, n, layout):
        legacy = self.env.verify(n, layout)
        report = formal_report(self.env, self.truth, n, layout)
        ok = report['ir_status'] == report['svg_status'] == 'pass'
        return VerifyResult(ok, [] if ok else [report['summary']], legacy.shorts, legacy.mismatches, ok)


def formal_report(env, truth, n, layout):
    """Evaluate the export and its actual rendered SVG against the original truth."""
    exported, _ = merge_overlaps(layout)
    report = verify_layout(truth, exported, n=n)
    if report['ir_status'] == 'pass':
        try:
            with tempfile.TemporaryDirectory(prefix='formal-gate-') as tmp:
                svg = Path(tmp) / 'candidate.svg'
                env.render(n, exported, str(svg))
                report = verify_layout(truth, exported, svg=svg.read_text(encoding='utf-8'), n=n)
        except (OSError, ValueError, RuntimeError) as exc:
            report['svg_status'] = 'unverifiable'
            report['svg_reason'] = 'render_failure'
            report['summary'] = f'SVG rendering failed: {exc}'
    return report
