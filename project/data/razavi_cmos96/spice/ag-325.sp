* ag-325: AnalogGenie #325 - Common-source stage with mirror load biased from the input
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 398
* Original netlist (AnalogGenie, made by people): original/ag-325/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/325/325.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_325 VDD VSS VIN1 VOUT1
M1 net014 VIN1 VSS VSS nmos4
M3 VOUT1 VIN1 VSS VSS nmos4
M11 VOUT1 net014 VDD VDD pmos4
M10 net014 net014 VDD VDD pmos4
C2 VOUT1 VSS
.ends ag_325
.end
