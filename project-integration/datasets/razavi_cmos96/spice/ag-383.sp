* ag-383: AnalogGenie #383 - Beta-multiplier reference with start-up circuit
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 537
* Original netlist (AnalogGenie, made by people): original/ag-383/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/383/383.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_383 VDD VSS
M1 net013 net013 VSS VSS nmos4
M4 net015 net013 net018 VSS nmos4
M0 net015 net012 VSS VSS nmos4
M2 net012 net016 VSS VSS nmos4
R0 net018 VSS
R2 VDD net016
R1 net016 net012
M3 net013 net015 VDD VDD pmos4
M13 net015 net015 VDD VDD pmos4
.ends ag_383
.end
