* ag-140: AnalogGenie #140 - Common-source stage AC-coupled to a source follower
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 166
* Original netlist (AnalogGenie, made by people): original/ag-140/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/140/140.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_140 VDD VSS VIN1 VOUT1 VB1
C0 net18 net17
R1 VDD net17
R0 VDD net18
M0 net17 VIN1 VSS VSS nmos4
M2 VDD net18 VOUT1 VSS nmos4
M1 VOUT1 VB1 VSS VSS nmos4
.ends ag_140
.end
