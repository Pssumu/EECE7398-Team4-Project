* ag-254: AnalogGenie #254 - Three-stage common-source amplifier with resistive shunt feedback
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 302
* Original netlist (AnalogGenie, made by people): original/ag-254/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/254/254.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_254 VDD VSS VIN1 VOUT1
M2 VOUT1 net7 VSS VSS nmos4
M1 net7 net6 VSS VSS nmos4
M0 net6 net5 VSS VSS nmos4
R4 net5 VOUT1
R3 VIN1 net5
R2 VDD VOUT1
R1 VDD net7
R0 VDD net6
.ends ag_254
.end
