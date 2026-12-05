# Local ground symbols (opt-in)

`--local-ground` asks the final delivery step to replace a ground rail and its ground wires with separately drawn ground symbols when doing so is safe. The original netlist and L1/L2 decisions do not change. This is a post-L2 rendering/export option, not a new L2 edit or a claim that the model saw the symbols during optimization.

For each eligible ground net, the implementation requires at least two distinct visible pin positions, a ground rail, no ground port or pre-existing label, and downward-facing terminals. It creates a named `NetLabel` at every visible pin on the net, and checks the area around the symbols against devices, wire segments, other symbols, text, ports and other label leaders. If a check fails, it keeps the ordinary rail. More complicated geometries are intentionally not converted yet.

The ground symbol consists of a visible leader and three bars, with the ground net name beside it. The existing verifier reads the net name and the leader as a normal named label; its current schema does not independently classify the three bars as a ground symbol. This makes different named ground nets distinguishable and avoids introducing a new geometry contract. Actual SVG and original netlist must both pass the existing acceptance checks. If the converted layout or rendering fails, delivery tries the unmodified layout. The JSON manifest records `local_ground.applied` and the number of symbols. Stage JSON files remain the original L1/L2 stages; `layout.json` corresponds to the selected delivered SVG.

## Run

From the repository root, for the reorganized project:

```sh
python project-integration/scripts/delivery/deliver_schematic.py \
  project-integration/tests/data/netlist_ir/l2_reference_style.sp \
  --out /tmp/local-ground-example --optimize --local-ground
```

Use a new, empty output directory. For the first project copy use `project/scripts/deliver_schematic.py` and `project/tests/data/netlist_ir/l2_reference_style.sp`. With `--model`, the same local-ground conversion is attempted after model optimization; the model itself still sees the original optimization layout.

The reference-inspired test produced two ground symbols and passed 6/6 nets in both IR and SVG; it retained two VDD rail endpoint warnings (one in each validation layer). This is a single example, not a general circuit benchmark. Local supply symbols are separately available with `--local-supply` (see `LOCAL_SUPPLY_SYMBOLS.md`). Arbitrary symbol orientations, visible body connections with multiple ground domains and styling other output paths need further work.
