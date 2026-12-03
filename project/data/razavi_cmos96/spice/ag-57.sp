* ag-57: AnalogGenie #57 - NMOS common-source stage with follower load
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 97
* Original netlist (AnalogGenie, made by people): original/ag-57/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/57/57.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_57 VDD VSS VIN1 VOUT1
M0 VOUT1 VIN1 VSS VSS nmos4
M1 VDD VIN1 VOUT1 VSS nmos4
.ends ag_57
.end
