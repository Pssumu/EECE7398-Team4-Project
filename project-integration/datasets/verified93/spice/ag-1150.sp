* ag-1150: AnalogGenie #1150 - Cross-coupled LC oscillator with MOS varactors and bias mirror
* papers / other circuits
* From: HongMo Wang, "A 50 GHz VCO in 0.25 /spl mu/m CMOS," 2001 IEEE International Solid-State Circuits Conference. Digest of Technical Papers. ISSCC (Cat. No.01CH37177), San Francisco, CA, USA, 2001, pp. 372-373, doi: 10.1109/ISSCC.2001.912679.
* Original netlist (AnalogGenie, made by people): original/ag-1150/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1150/1150.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1150 VDD VSS VB1 IB1 IB2 IB3
M1 IB1 IB1 VDD VDD pmos4
M0 net12 IB1 VDD VDD pmos4
L2 net22 net10
L1 net12 net10
L0 net12 net22
M7 IB3 net10 VSS VSS nmos4
M6 IB2 net22 VSS VSS nmos4
M5 net22 net10 VSS VSS nmos4
M4 net10 net22 VSS VSS nmos4
M3 VB1 net22 VB1 VSS nmos4
M2 VB1 net10 VB1 VSS nmos4
.ends ag_1150
.end
