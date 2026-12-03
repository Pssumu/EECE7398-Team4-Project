* ag-142: AnalogGenie #142 - Two-stage differential amplifier with first-stage outputs crossing to the second-stage gates
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 166
* Original netlist (AnalogGenie, made by people): original/ag-142/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/142/142.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_142 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VB1 VB2
R3 VDD VOUT1
R2 VDD VOUT2
R0 VDD net37
R1 VDD net39
M5 VOUT2 net37 net41 VSS nmos4
M4 VOUT1 net39 net41 VSS nmos4
M3 net41 VB2 VSS VSS nmos4
M2 net38 VB1 VSS VSS nmos4
M1 net39 VIN2 net38 VSS nmos4
M0 net37 VIN1 net38 VSS nmos4
.ends ag_142
.end
