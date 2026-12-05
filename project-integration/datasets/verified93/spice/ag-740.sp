* ag-740: AnalogGenie #740 - Dynamic latched comparator with triode input devices (Lewis-Gray type)
* Chan Carusone, Johns, Martin, Analog Integrated Circuit Design, 2nd ed., page 431
* Original netlist (AnalogGenie, made by people): original/ag-740/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/740/740.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_740 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VREF1 VREF2 VLATCH1
M15 VOUT1 VLATCH1 VDD VDD pmos4
M14 VOUT1 VOUT2 VDD VDD pmos4
M3 VOUT2 VLATCH1 VDD VDD pmos4
M4 VOUT2 VOUT1 VDD VDD pmos4
M17 net036 VIN2 VSS VSS nmos4
M16 net036 VREF2 VSS VSS nmos4
M13 VOUT1 VLATCH1 net032 VSS nmos4
M12 net032 VOUT2 net036 VSS nmos4
M11 net019 VIN1 VSS VSS nmos4
M10 net019 VREF1 VSS VSS nmos4
M5 VOUT2 VLATCH1 net035 VSS nmos4
M9 net035 VOUT1 net019 VSS nmos4
.ends ag_740
.end
