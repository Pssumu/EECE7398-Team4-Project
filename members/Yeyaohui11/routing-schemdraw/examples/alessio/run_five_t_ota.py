"""Small standalone demo against the checked-out Alessio agents package."""
from pathlib import Path
from agents.examples import five_t_ota
from circuitviz.alessio import SchemdrawEnv

n, _, layout = five_t_ota()
env = SchemdrawEnv()
routed = env.route(n, layout)
print('Metrics:', env.metrics(n, routed))
print('Verifier result:', env.verify(n, routed))
out = Path('example-output/alessio')
out.mkdir(parents=True, exist_ok=True)
for suffix in ('svg', 'png'):
    print('Wrote:', env.render(n, routed, out / f'five_t_ota.{suffix}'))
