* ag-959: AnalogGenie #959 - Class-AB push-pull transconductance amplifier
* Allen, Holberg, CMOS Analog Circuit Design, 3rd ed., page 245
* Original netlist (AnalogGenie, made by people): original/ag-959/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/959/959.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_959 VDD VSS VIN1 VOUT1 VB1 VB2
M3 net11 VB2 net21 VDD pmos4
M2 VSS VIN1 net22 VDD pmos4
M1 VOUT1 net14 VDD VDD pmos4
M0 net14 net14 VDD VDD pmos4
M7 VOUT1 net11 VSS VSS nmos4
M6 net11 net11 VSS VSS nmos4
M5 net14 VB1 net22 VSS nmos4
M4 VDD VIN1 net21 VSS nmos4
C0 VOUT1 VSS
R0 VOUT1 VSS
.ends ag_959
.end
