* ag-1024: AnalogGenie #1024 - PTAT and VBE current reference with two resistor outputs
* Allen, Holberg, CMOS Analog Circuit Design, 3rd ed., page 430
* Original netlist (AnalogGenie, made by people): original/ag-1024/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1024/1024.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
* Substrate of Q1 Q0 is 0 in the source; not written, because a 3-node Q has its substrate on 0 in SPICE.
.subckt ag_1024 VDD VSS VOUT1 VOUT2
M5 VOUT1 net15 VDD VDD pmos4
M4 net15 net15 VDD VDD pmos4
M3 net12 net15 VDD VDD pmos4
M2 VOUT2 net8 VDD VDD pmos4
M1 net21 net8 VDD VDD pmos4
M0 net8 net8 VDD VDD pmos4
M6 net8 net12 VSS VSS nmos4
Q1 net15 net21 net25 npn
Q0 net12 net21 VSS npn
R3 VOUT2 VSS
R2 VOUT1 VSS
R1 net25 VSS
R0 net21 VSS
.ends ag_1024
.end
