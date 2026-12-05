* ag-979: AnalogGenie #979 - Op-amp output stage with cascode (indirect) Miller compensation
* Allen, Holberg, CMOS Analog Circuit Design, 3rd ed., page 283
* Original netlist (AnalogGenie, made by people): original/ag-979/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/979/979.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_979 VDD VSS VIN1 VOUT1 VB1
M3 net14 VB1 net15 VDD pmos4
M2 VOUT1 VIN1 VDD VDD pmos4
M1 net15 VIN1 VDD VDD pmos4
M0 net7 VIN1 VDD VDD pmos4
M6 net7 net7 VSS VSS nmos4
M5 net14 net7 VSS VSS nmos4
M4 VOUT1 net14 VSS VSS nmos4
C0 VOUT1 net15
.ends ag_979
.end
