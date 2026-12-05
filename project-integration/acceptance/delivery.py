"""Select only a drawing whose exported Layout and actual SVG both pass.

Callers supply candidates in preference order, normally final, last_ok,
baseline and optionally label_recovery. A candidate's name describes its real
origin; this module never invents a layout. The destination must be empty.
"""
from __future__ import annotations

import json
from pathlib import Path

from acceptance.convert import verify_layout
from agents.export import merge_overlaps
from agents.ir import save_json


def deliver_verified(truth, netlist, candidates, env, out_dir):
    """Return a manifest, writing an SVG only for the first dual-layer pass.

    Each candidate is ``(origin, Layout)``. A renderer exception or an
    unverifiable SVG is a failed candidate, not a successful drawing. The
    attempts keep reports and failure explanations; failed SVGs are removed.
    """
    out=Path(out_dir)
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError('delivery directory must be empty')
    out.mkdir(parents=True,exist_ok=True)
    attempts=[]
    manifest={'delivered_from':'none','drawing':None,'ir_status':'unverifiable',
              'svg_status':'unverifiable','attempts':attempts}
    for index,(origin,layout) in enumerate(candidates):
        if origin not in ('final','last_ok','baseline','label_recovery'):
            raise ValueError(f'unknown delivery origin: {origin!r}')
        exported,merged=merge_overlaps(layout)
        report=verify_layout(truth,exported,n=netlist)
        attempt={'origin':origin,'overlaps_merged':merged,'ir_status':report['ir_status'],
                 'svg_status':report['svg_status'],'reason':None}
        svg_path=out/f'.candidate-{index}.svg'
        if report['ir_status']=='pass':
            try:
                env.render(netlist,exported,str(svg_path))
                report=verify_layout(truth,exported,svg=svg_path.read_text(encoding='utf-8'),n=netlist)
            except (ValueError, RuntimeError, OSError, UnicodeError) as exc:
                attempt['reason']=str(exc)
            attempt['ir_status']=report['ir_status']
            attempt['svg_status']=report['svg_status']
        report_file=f'attempt-{index:02d}-{origin}.json'
        (out/report_file).write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        attempt['report']=report_file
        attempts.append(attempt)
        if attempt['reason'] is None and (report['ir_status'],report['svg_status'])==('pass','pass'):
            svg_path.replace(out/'drawing.svg')
            save_json(exported,out/'layout.json')
            (out/'truth.json').write_text(json.dumps(truth,indent=2)+'\n',encoding='utf-8')
            manifest.update(delivered_from=origin,drawing='drawing.svg',ir_status='pass',svg_status='pass')
            break
        svg_path.unlink(missing_ok=True)
    (out/'delivery.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    return manifest
