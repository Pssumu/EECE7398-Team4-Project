* ag-48: AnalogGenie #48 - Common-source stage with PMOS and resistive load
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 95
* Original netlist (AnalogGenie, made by people): original/ag-48/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/48/48.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_48 VDD VSS VIN1 VOUT1 VB1
M1 VOUT1 VIN1 VDD VDD pmos4
R0 VDD VOUT1
M0 VOUT1 VB1 VSS VSS nmos4
.ends ag_48
.end
