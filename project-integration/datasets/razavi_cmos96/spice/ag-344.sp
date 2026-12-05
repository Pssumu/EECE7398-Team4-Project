* ag-344: AnalogGenie #344 - Two-stage op-amp output stage with Miller compensation and bias
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 432
* Original netlist (AnalogGenie, made by people): original/ag-344/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/344/344.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_344 VDD VSS VIN1 VOUT1
M2 net05 net02 VSS VSS nmos4
M0 VOUT1 net02 VSS VSS nmos4
M3 net02 net02 VSS VSS nmos4
R3 net011 VIN1
R5 VDD net013
C0 VDD VIN1
C2 VOUT1 VSS
C6 VOUT1 net011
M1 VOUT1 VIN1 VDD VDD pmos4
M8 net02 net05 VDD VDD pmos4
M7 net05 net05 net013 VDD pmos4
.ends ag_344
.end
