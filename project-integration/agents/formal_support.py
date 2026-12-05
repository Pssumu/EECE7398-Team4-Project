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


def model_image(env, n, layout, directory):
    """Rasterize the same exported SVG geometry used in final acceptance."""
    try:
        import resvg_py
        exported, _ = merge_overlaps(layout)
        svg = Path(directory) / 'current.svg'
        png = Path(directory) / 'current.png'
        env.render(n, exported, str(svg))
        view = ET.parse(svg).getroot().get('viewBox', '').split()
        if len(view) != 4 or float(view[2]) <= 0 or float(view[3]) <= 0:
            raise ValueError('formal SVG has no valid viewBox')
        size = {'width': 1600} if float(view[2]) >= float(view[3]) else {'height': 1600}
        png.write_bytes(resvg_py.svg_to_bytes(svg_path=str(svg), background='#ffffff', **size))
        return str(png)
    except (ImportError, OSError, RuntimeError, ValueError, ET.ParseError) as exc:
        raise ModelUnavailable(f'cannot render model image from formal SVG: {exc}') from exc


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
