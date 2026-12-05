# Z1 parser difference regression (old agents/spice.py vs netlist_ir + adapter)

Old side: Alessio's original `members/alemarefanim/agents/spice.py` (git blob `ff65b64871a1e4fe442151d909e29d1c47193501`, last commit `d35ba50`). New side: `netlist_ir.parse_file` + `netlist_ir.adapter.to_netlist`.

Compared: device ids, types, pin names, models; hierarchy; connectivity (the partition of pins into nets); net names; ports and their order; supply/ground roles.

189 circuits; 188 with no difference.

| kind | circuits | explanation |
|---|---|---|
| ports | 1 | the 0.2 parser drops a top-level port no device uses and warns unused_port (REPORT_CN section 5, point 2; waiting for Zhaoting's confirmation) |

0.2 parser warnings (circuits): {'value_missing': 134, 'model_not_defined': 3, 'unused_port': 1}

## Per circuit

- **ag-601**: ports {"old": ["VDD", "VSS", "VCLK1", "VLOGICA1", "VLOGICB1", "LOGICQ2"], "new": ["VDD", "VSS", "VCLK1", "LOGICQ2"]}
