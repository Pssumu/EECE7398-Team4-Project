* ag-326: AnalogGenie #326 - Differential pair with cross-coupled diode-load feedback (M5-M8)
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 398
* Original netlist (AnalogGenie, made by people): original/ag-326/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/326/326.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_326 VDD VSS VIN1 VIN2
M2 net03 VIN2 VSS VSS nmos4
M0 net026 VIN2 VSS VSS nmos4
M1 net027 VIN1 VSS VSS nmos4
M3 net024 VIN1 VSS VSS nmos4
M5 net026 net027 VDD VDD pmos4
M4 net027 net027 VDD VDD pmos4
M11 net024 net03 VDD VDD pmos4
M10 net03 net03 VDD VDD pmos4
C0 net026 VSS
C2 net024 VSS
.ends ag_326
.end
