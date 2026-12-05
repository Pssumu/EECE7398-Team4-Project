# Analog Canvas sample netlists (start card step 6)

Exported on 2026-12-02 from https://analog-canvas.tokenzhang.com via the editor's
File → Export → Netlist (`.spi`), unchanged. Site notice: public circuits are free
to read, download and mirror; circuits from reference datasets keep their dataset's
license. Each file's gallery page is `https://analog-canvas.tokenzhang.com/g/<id>`.

| File | Circuit | Source / license | Syntax features |
|---|---|---|---|
| amsnet-749.spi | Resistive averaging network | AMS-Net, GPL-3.0 | R only; node names with `+`/`-` |
| amsnet-771.spi | NMOS sampling switch + hold cap | AMS-Net, GPL-3.0 | 1 MOS as `XM` sky130 instance |
| ar-3999.spi | CE amp, bypassed RE | AnalogRetriever | 4-term NPN `XQ`; `Ω` in values; lower-case `vs` source |
| ar-3919.spi | PNP stage, split supplies | AnalogRetriever | 3-term PNP `XQ` |
| i2n-236.spi | CCCS amplifier model | Image2Net, Apache-2.0 | `F` (CCCS) + 0 V sense source |
| i2n-1040.spi | JFET input + PNP output | Image2Net, Apache-2.0 | `.model` lines, `D`, `J`, `Ω` |
| dtdv69ap92.spi | Cascode op amp (single-ended) | community (Rgeph) | 8 four-terminal MOS, `I` source |
| ag-1605.spi | Bandgap ref + opamp | AnalogGenie | `.global VDD`, two `.subckt`, `X1` instance |
| ag-1635.spi | Bandgap ref + opamp | AnalogGenie | two `.subckt`, VDD passed as port |
| kcenscf4hr.spi | TSPC flip-flop | community (YILIN XU) | logic, 7 MOS |
| pazc8qrrzy.spi | Differential ring VCO stage | community (Elara) | MOS + C + I |
| tapx4d26wf.spi | Delta-sigma SC core | community (Zhishuai Zhang) | 32 devices; top cell is not `dut`; `fF`, `GΩ` |

Common to all: first line is empty (title), whole circuit wrapped in `.subckt … .ends`,
no `.end`; MOS/BJT are `X` subcircuit instances of sky130 PDK models (no `M`/`Q` lines).
