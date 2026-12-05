* ag-239: AnalogGenie #239 - Common-source stage driving a CS transconductor (current output)
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 283
* Original netlist (AnalogGenie, made by people): original/ag-239/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/239/239.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_239 VDD VSS VIN1 IOUT1
M2 IOUT1 net03 VSS VSS nmos4
M0 net03 VIN1 VSS VSS nmos4
R1 net03 VDD
.ends ag_239
.end
