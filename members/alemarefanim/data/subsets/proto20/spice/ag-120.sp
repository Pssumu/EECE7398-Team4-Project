* ag-120: AnalogGenie #120 - Five-transistor OTA in unity-gain feedback
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 151
* Original netlist (AnalogGenie, made by people): original/ag-120/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/120/120.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_120 VDD VSS VIN1 VOUT1 VB1
M2 VOUT1 VOUT1 net019 VSS nmos4
M0 net018 VIN1 net019 VSS nmos4
M1 net019 VB1 VSS VSS nmos4
M4 VOUT1 net018 VDD VDD pmos4
M3 net018 net018 VDD VDD pmos4
.ends ag_120
.end
