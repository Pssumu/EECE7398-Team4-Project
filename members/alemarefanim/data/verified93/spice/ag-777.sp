* ag-777: AnalogGenie #777 - NMOS cascode with drain-node-driven output transistor
* Chan Carusone, Johns, Martin, Analog Integrated Circuit Design, 2nd ed., page 500
* Original netlist (AnalogGenie, made by people): original/ag-777/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/777/777.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_777 VSS VIN1 IOUT1 IOUT2 VB1
M2 IOUT2 net015 VSS VSS nmos4
M3 net015 VIN1 VSS VSS nmos4
M0 IOUT1 VB1 net015 VSS nmos4
.ends ag_777
.end
