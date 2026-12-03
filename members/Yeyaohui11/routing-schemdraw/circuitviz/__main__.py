import argparse
import json
from pathlib import Path
from .core import route
from .render import render


def main():
    p=argparse.ArgumentParser(description='Route a placed circuit and render SVG')
    p.add_argument('input',type=Path)
    p.add_argument('--out',type=Path,default=Path('result'))
    p.add_argument('--style',choices=['l1','publication'],default='l1')
    args=p.parse_args()
    try:
        data=json.loads(args.input.read_text(encoding='utf-8'))
        result=route(data)
        svg=render(result,args.style)
        args.out.mkdir(parents=True,exist_ok=True)
        (args.out/'routes.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        (args.out/'metrics.json').write_text(json.dumps(result['metrics'],indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        (args.out/'schematic.svg').write_text(svg,encoding='utf-8')
        print(f'Wrote results to {args.out}')
    except (ValueError, KeyError, TypeError, OSError) as e:
        p.exit(2, f'Error: {e}\n')

if __name__=='__main__': main()
