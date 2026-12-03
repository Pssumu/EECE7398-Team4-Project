* ag-157: AnalogGenie #157 - Five-transistor OTA with step input on M2
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 171
* Original netlist (AnalogGenie, made by people): original/ag-157/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/157/157.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_157 VDD VSS VIN1 VIN2 VOUT1 VB1
M4 net23 VB1 VSS VSS nmos4
M3 VOUT1 VIN2 net23 VSS nmos4
M2 net22 VIN1 net23 VSS nmos4
M0 net22 net22 VDD VDD pmos4
M1 VOUT1 net22 VDD VDD pmos4
.ends ag_157
.end
