# Local ground symbols (on by default since 2026-12-07)

`--local-ground` (default on; `--no-local-ground` turns it off) asks the final delivery step to replace a ground rail and its ground wires with separately drawn ground symbols when doing so is safe. The original netlist and L1/L2 decisions do not change. This is a post-L2 rendering/export option, not a new L2 edit or a claim that the model saw the symbols during optimization.

For each eligible ground net (at least one visible pin, a ground rail, no ground port or pre-existing label), it tries two placements and takes the first whose symbols are clear of devices, wire segments, other symbols, text, ports and other label leaders:

1. **Under the pins:** every pin faces down and has room below it; the rail and the net's wires go and each pin gets a named `NetLabel`.
2. **At the rail taps** (2026-12-07): the rail goes, the net's routed wires stay, and each point where a wire ends on the rail (or a pin sits on it) gets the label. This covers side-facing pins (BJT bases) and wires of other nets passing just under the pins, and adds no crossing, since the wires are the ones already routed to the rail.

If neither fits, it keeps the ordinary rail.

The ground symbol consists of a visible leader and three bars.

- **One ground net (the usual case, 2026-12-07):** the symbol carries no text, as in the textbooks. The SVG group is `data-kind="ground"` (a `label-leader` line, whose start is the anchor, and the bars). `acceptance/svg.py` reads it as the netlist's one ground net, i.e. the net whose role hint is `ground`, the same rule `implied_bodies` uses; with no or several ground nets the drawing fails with `ground_ambiguous`. The bars are not read, so they must not touch the circuit. The layout still stores a named `NetLabel` at each pin, so the IR layer is unchanged. The unnamed symbols place no text, so other texts are placed as if they were absent (`formal_svg.text_layout`), and their clearance box is the symbol alone.
- **Several ground nets:** the ground net name is written beside each symbol, as before, so different ground nets stay distinguishable.

Actual SVG and original netlist must both pass the existing acceptance checks. If the converted layout or rendering fails, delivery tries the unmodified layout. The JSON manifest records `local_ground.applied` and the number of symbols. Stage JSON files remain the original L1/L2 stages; `layout.json` corresponds to the selected delivered SVG.

proto20, rule mode (2026-12-07): all 20 circuits draw ground symbols and none keeps a ground rail; delivery unchanged (20/20). 16 have them under the pins, 4 at the rail taps (ag-376 side-facing BJT bases; ag-749, ag-983, ag-1006 other nets' wires under the pins).

## Run

From the repository root, for the reorganized project:

```sh
python project-integration/scripts/delivery/deliver_schematic.py \
  project-integration/tests/data/netlist_ir/l2_reference_style.sp \
  --out /tmp/local-ground-example --optimize --local-ground
```

Use a new, empty output directory. With `--model`, the same local-ground conversion is attempted after model optimization; the model itself still sees the original optimization layout.

The reference-inspired test produced two ground symbols and passed 6/6 nets in both IR and SVG; it retained two VDD rail endpoint warnings (one in each validation layer). This is a single example, not a general circuit benchmark. Local supply symbols are separately available with `--local-supply` (see `LOCAL_SUPPLY_SYMBOLS.md`). Arbitrary symbol orientations, visible body connections with multiple ground domains and styling other output paths need further work.
