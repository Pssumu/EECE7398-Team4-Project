* ag-263: AnalogGenie #263 - Source follower with NMOS feedback transistor
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 330
* Original netlist (AnalogGenie, made by people): original/ag-263/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/263/263.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_263 VDD VSS VIN1 VOUT1
M1 VDD net9 VOUT1 VSS nmos4
M0 net9 VIN1 VOUT1 VSS nmos4
R1 VOUT1 VSS
R0 VDD net9
.ends ag_263
.end
