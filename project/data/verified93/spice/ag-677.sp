* ag-677: AnalogGenie #677 - PMOS current mirror biased by a resistor and diode-connected NMOS
* Chan Carusone, Johns, Martin, Analog Integrated Circuit Design, 2nd ed., page 139
* Original netlist (AnalogGenie, made by people): original/ag-677/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/677/677.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_677 VDD VSS VOUT1
R0 net7 net13
M1 net7 net7 VDD VDD pmos4
M0 VOUT1 net7 VDD VDD pmos4
M2 net13 net13 VSS VSS nmos4
.ends ag_677
.end
