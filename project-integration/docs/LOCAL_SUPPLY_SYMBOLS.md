# Local named supply symbols (opt-in)

`--local-supply` asks the final delivery step to replace eligible supply rails with a local, named T-shaped symbol at each visible pin. It can be used alone or together with `--local-ground`. The optimization pipeline and original netlist do not change: this is a post-L2 delivery style, not an L2 model edit. Model images still show the pre-conversion layout.

Only an entire supply net is converted at a time. It must have visible, upward-facing pins and a rail, with no external port or pre-existing label for that net. All proposed symbol regions must be clear of device boxes, wires, text, ports, label leaders, other supply symbols and any existing local ground symbols. When using both styles, the ground regions are checked again against the final text and wiring after supply conversion. Unsupported geometry or insufficient clearance leaves the original rail. Ground/supply fallback candidates are independently checked, preferring both symbols, then supply only, then ground only, then neither.

Every symbol displays its actual net name, so differently named supplies remain distinct. The existing SVG verifier reconstructs connectivity from the visible name and label leader; it does not independently classify the T-bar artwork. Every delivered candidate must pass both the original-netlist IR check and the actual SVG check. The final `layout.json` matches the delivered SVG, while saved L1/L2 stage files remain unchanged. `delivery.json` reports `local_ground` and `local_supply` separately when requested.

## Example

Run from the repository root, with an empty output directory:

```sh
python project-integration/scripts/delivery/deliver_schematic.py \
  project-integration/tests/data/netlist_ir/l2_reference_style.sp \
  --out /tmp/local-power-example --optimize --local-ground --local-supply
```

Omit `--local-ground` to apply supply symbols only. To use the original project copy, run `project/scripts/deliver_schematic.py` with the fixture under `project/tests/`. These flags can also be used with `--model`, but the symbols are applied after model optimization.

On the reference-inspired fixture, rule-mode output contained two VDD and two ground symbols, and passed both IR and SVG on all six nets with no report warnings. This is one example, not a benchmark for all circuits. Supply ports, sideways/downward pins, crowded layouts, and some multiple-rail cases can retain original rails; broader visual and electrical testing is still needed.
