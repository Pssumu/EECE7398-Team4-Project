* ag-144: AnalogGenie #144 - Diode-connected load with R2 between X and Y
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 168
* Original netlist (AnalogGenie, made by people): original/ag-144/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/144/144.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_144 VDD VSS
R2 net21 net22
R0 VDD net21
R1 VDD net22
M1 net22 net21 VSS VSS nmos4
M0 net21 net21 VSS VSS nmos4
.ends ag_144
.end
