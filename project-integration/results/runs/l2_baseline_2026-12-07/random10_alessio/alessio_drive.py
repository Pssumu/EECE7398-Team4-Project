import sys
sys.path.insert(0, '.'); sys.path.insert(0, 'scripts')
from pathlib import Path
import check_l1 as C
from agents.loop.mocks import MockEnv
out = Path(sys.argv[1]); want = set(sys.argv[2:])
env = MockEnv()
for index, rec in C.ordered(None):
    if rec['id'] not in want: continue
    row, n, r = C.run_one(env, index, rec, False)
    env.render(n, r.l2.layout, str(out / f"{rec["id"]}_l2.png"))
    from agents.ir import save_json
    save_json(r.l2.layout, out / f"{rec["id"]}_l2_layout.json")
    m = row['l2']['metrics']
    print(rec['id'], 'crossings', m['crossings'], 'bends', m['bends'], 'wire', m['wire_length'], 'area', m['area'], 'rubric', round(row['l2']['rubric'] or 0, 4), flush=True)
