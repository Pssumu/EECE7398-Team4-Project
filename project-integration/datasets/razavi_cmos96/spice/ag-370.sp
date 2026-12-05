* ag-370: AnalogGenie #370 - Supply-independent bias with PMOS source degeneration
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 511
* Original netlist (AnalogGenie, made by people): original/ag-370/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/370/370.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_370 VDD VSS
M4 net05 net05 VSS VSS nmos4
M1 net017 net05 VSS VSS nmos4
R0 VDD net010
M13 net05 net017 net010 net010 pmos4
M3 net017 net017 VDD VDD pmos4
.ends ag_370
.end
