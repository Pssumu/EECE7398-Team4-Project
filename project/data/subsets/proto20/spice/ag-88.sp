* ag-88: AnalogGenie #88 - Differential pair with diode and current-source PMOS loads
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 131
* Original netlist (AnalogGenie, made by people): original/ag-88/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/88/88.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_88 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VB1
M2 VOUT2 VIN2 net015 VSS nmos4
M0 VOUT1 VIN1 net015 VSS nmos4
M1 net015 VB1 VSS VSS nmos4
M5 VOUT1 VB1 VDD VDD pmos4
M4 VOUT2 VOUT2 VDD VDD pmos4
M3 VOUT1 VOUT1 VDD VDD pmos4
M6 VOUT2 VB1 VDD VDD pmos4
.ends ag_88
.end
