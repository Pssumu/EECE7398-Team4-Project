* ag-482: AnalogGenie #482 - Inductively degenerated cascode LNA with current-steering M3
* Razavi, RF Microelectronics, 2nd ed., page 311
* Original netlist (AnalogGenie, made by people): original/ag-482/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/482/482.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_482 VDD VSS VIN1 VOUT1 VB1
M1 VDD VB1 net012 VSS nmos4
M2 VOUT1 VDD net012 VSS nmos4
M0 net012 net013 net014 VSS nmos4
L0 VDD VOUT1
L1 net014 VSS
L2 VIN1 net013
.ends ag_482
.end
