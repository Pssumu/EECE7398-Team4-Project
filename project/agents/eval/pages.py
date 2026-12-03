"""
Shared look of the review pages (scripts/make_judge_page.py, scripts/make_loop_judge_page.py): one
style sheet with light and dark colours, and helpers for pictures and for the model's text.
"""
from __future__ import annotations

import base64
import html
import re
from pathlib import Path

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com">\n'
         '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500'
         '&family=IBM+Plex+Sans:wght@400;500;600&family=Space+Grotesk:wght@500;600&display=swap">')

STYLE = """/* Layout: a review sheet - summary band, then the two weaker pairs in full, then every pair as a card, controls last */
:root {
  --bg: #f5f7f9; --panel: #ffffff; --fg: #1b2430; --muted: #5a6675; --line: #d8dee6;
  --accent: #1f5fa8; --good: #1d7a4a; --good-bg: #e3f3ea; --warn: #9a6200; --warn-bg: #fbf0da;
  --bad: #b3261e; --bad-bg: #fbe5e3; --sheet: #ffffff; --tag-o: #1d7a4a; --tag-b: #b3261e;
  --display: "Space Grotesk", "IBM Plex Sans", system-ui, sans-serif;
  --body: "IBM Plex Sans", system-ui, -apple-system, "Segoe UI", sans-serif;
  --mono: "IBM Plex Mono", ui-monospace, "Cascadia Mono", Consolas, monospace;
}
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {
  --bg: #10151b; --panel: #171e26; --fg: #e4e9ef; --muted: #9aa6b4; --line: #2a3440;
  --accent: #7fb2ec; --good: #6fcf97; --good-bg: #16301f; --warn: #e8b44c; --warn-bg: #33270f;
  --bad: #f08a80; --bad-bg: #3a1a17; --sheet: #f4f6f8; --tag-o: #6fcf97; --tag-b: #f08a80; color-scheme: dark } }
:root[data-theme="dark"] {
  --bg: #10151b; --panel: #171e26; --fg: #e4e9ef; --muted: #9aa6b4; --line: #2a3440;
  --accent: #7fb2ec; --good: #6fcf97; --good-bg: #16301f; --warn: #e8b44c; --warn-bg: #33270f;
  --bad: #f08a80; --bad-bg: #3a1a17; --sheet: #f4f6f8; --tag-o: #6fcf97; --tag-b: #f08a80; color-scheme: dark }
body { background: var(--bg); color: var(--fg); font: 15px/1.55 var(--body);
  padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); padding-block: 28px 64px; }
main { max-width: 1180px; margin: 0 auto; display: grid; gap: 40px; }
h1, h2, h3 { font-family: var(--display); text-wrap: balance; margin: 0; }
h1 { font-size: 1.9rem; font-weight: 600; letter-spacing: -0.01em; }
h2 { font-size: 1.25rem; font-weight: 600; }
h3 { font-size: 1.02rem; font-weight: 600; }
p { margin: 0; }
code { font-family: var(--mono); font-size: 0.92em; }
.intro { display: grid; gap: 10px; max-width: 72ch; }
.intro p { color: var(--muted); }
.stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; }
.stat { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 12px 14px; display: grid; gap: 2px; }
.stat b { font: 600 1.45rem/1.2 var(--display); font-variant-numeric: tabular-nums; }
.stat span { color: var(--muted); font-size: 0.86rem; }
section { display: grid; gap: 16px; }
.section-head { display: grid; gap: 4px; max-width: 72ch; }
.section-head p { color: var(--muted); }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 540px), 1fr)); gap: 16px; }
.pair { background: var(--panel); border: 1px solid var(--line); border-radius: 10px; padding: 14px; display: grid; gap: 12px; min-width: 0; align-content: start; }
.pair.weak { border-color: var(--warn); }
.pair-head { display: flex; gap: 12px; align-items: flex-start; }
.pair-title { display: grid; gap: 2px; min-width: 0; }
.meta { color: var(--muted); font-size: 0.85rem; overflow-wrap: anywhere; }
.rule-chip { flex: none; font: 500 0.8rem/1 var(--mono); color: var(--accent); border: 1px solid var(--accent); border-radius: 4px; padding: 5px 6px; min-width: 2.6em; text-align: center; }
.weak-note { background: var(--warn-bg); color: var(--fg); border-radius: 6px; padding: 8px 10px; font-size: 0.9rem; }
.figs { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.figs.one { grid-template-columns: minmax(0, 420px); }
figure { margin: 0; display: grid; gap: 4px; grid-template-rows: auto 1fr; min-width: 0; }
figcaption { font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); font-weight: 600; }
.sheet { background: var(--sheet); border: 1px solid var(--line); border-radius: 6px; padding: 6px; display: flex; align-items: center; justify-content: center; }
.sheet img { display: block; max-width: 100%; height: auto; max-height: 420px; }
.weak .sheet img { max-height: 560px; }
.verdict { display: flex; flex-wrap: wrap; gap: 8px; }
.chip { font-size: 0.82rem; font-weight: 500; border-radius: 999px; padding: 3px 10px; }
.chip.good { background: var(--good-bg); color: var(--good); }
.chip.warn { background: var(--warn-bg); color: var(--warn); }
.chip.bad { background: var(--bad-bg); color: var(--bad); }
.chip.quiet { border: 1px solid var(--line); color: var(--muted); }
details summary { cursor: pointer; color: var(--accent); font-size: 0.88rem; font-weight: 500; }
details summary:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; border-radius: 3px; }
.answers { display: grid; gap: 12px; margin-top: 10px; }
.answer { border-top: 1px solid var(--line); padding-top: 10px; display: grid; gap: 6px; min-width: 0; }
.answer-head { display: flex; flex-wrap: wrap; gap: 8px; align-items: baseline; font-size: 0.85rem; }
.order { font-weight: 600; }
.pick.good { color: var(--good); } .pick.bad { color: var(--bad); } .pick.warn { color: var(--warn); }
.conf { color: var(--muted); }
.reason { font-size: 0.9rem; }
.diffs { margin: 0; padding-left: 18px; display: grid; gap: 4px; font-size: 0.86rem; color: var(--fg); }
.rule { font: 500 0.78rem var(--mono); color: var(--accent); }
.better { color: var(--muted); font-size: 0.8rem; }
.tag { font: 500 0.72rem var(--mono); border-radius: 3px; padding: 0 4px; border: 1px solid currentColor; white-space: nowrap; }
.tag.original { color: var(--tag-o); } .tag.broken { color: var(--tag-b); }
.foot { color: var(--muted); font-size: 0.85rem; max-width: 72ch; }
@media (max-width: 520px) { .figs { grid-template-columns: 1fr; } h1 { font-size: 1.5rem; } }
"""


def img_src(path: Path, embed: bool, published: str) -> str:
    """A data URI (standalone file) or the published path (artifact)."""
    if embed:
        return "data:image/png;base64," + base64.b64encode(Path(path).read_bytes()).decode("ascii")
    return published


def tag_pictures(text: str, names: dict[str, str]) -> str:
    """Escape the model's text and tag picture1 / picture2 with what each showed: names {"1": ..., "2": ...};
    the tag's CSS class is the name."""
    t = html.escape(text)
    return re.sub(r"\b([Pp]icture) ?([12])\b",
                  lambda m: f'{m.group(0)} <span class="tag {names[m.group(2)]}">{names[m.group(2)]}</span>', t)


def standalone(page: str) -> str:
    """A full document for a local file (the artifact service adds this skeleton itself)."""
    return ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
            '<style>*,*::before,*::after{box-sizing:border-box}body{margin:0}img{max-width:100%}</style>\n'
            f'</head>\n<body>\n{page}\n</body>\n</html>\n')
