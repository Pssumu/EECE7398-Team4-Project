* ag-65: AnalogGenie #65 - Cascode stage with PMOS load driven from the cascode node
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 97
* Original netlist (AnalogGenie, made by people): original/ag-65/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/65/65.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_65 VDD VSS VIN1 VOUT1 VB1
M1 VOUT1 VB1 net5 VSS nmos4
M0 net5 VIN1 VSS VSS nmos4
M2 VOUT1 net5 VDD VDD pmos4
.ends ag_65
.end
