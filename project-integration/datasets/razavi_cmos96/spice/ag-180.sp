* ag-180: AnalogGenie #180 - Stacked NMOS amplifier with resistive feedback and PMOS load
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 216
* Original netlist (AnalogGenie, made by people): original/ag-180/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/180/180.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_180 VDD VSS VIN1 VOUT1 VB1
C0 VSS net6
C1 net10 net8
M0 net8 net6 VSS VSS nmos4
M1 VOUT1 VIN1 net8 VSS nmos4
R1 net10 VB1
R0 net6 net8
M2 VOUT1 net10 VDD VDD pmos4
.ends ag_180
.end
