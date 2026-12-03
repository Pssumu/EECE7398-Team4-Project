* ag-38: AnalogGenie #38 - Cascode amplifier with cascode PMOS current source
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 88
* Original netlist (AnalogGenie, made by people): original/ag-38/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/38/38.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_38 VDD VSS VIN1 VOUT1 VB1 VB2 VB3
M1 VOUT1 VB2 net10 VDD pmos4
M0 net10 VB3 VDD VDD pmos4
M3 net9 VIN1 VSS VSS nmos4
M2 VOUT1 VB1 net9 VSS nmos4
.ends ag_38
.end
