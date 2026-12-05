* ag-382: AnalogGenie #382 - Supply-independent current reference with source resistor RS
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 536
* Original netlist (AnalogGenie, made by people): original/ag-382/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/382/382.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_382 VDD VSS
M4 net09 net012 VSS VSS nmos4
M1 net012 net013 VSS VSS nmos4
R0 net013 net012
M13 net09 net09 VDD VDD pmos4
M3 net013 net09 VDD VDD pmos4
.ends ag_382
.end
