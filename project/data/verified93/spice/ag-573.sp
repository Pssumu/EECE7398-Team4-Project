* ag-573: AnalogGenie #573 - Inductively loaded differential pair with diode loads and cross-coupled pair
* Razavi, RF Microelectronics, 2nd ed., page 704
* Original netlist (AnalogGenie, made by people): original/ag-573/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/573/573.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_573 VDD VSS VIN1 VIN2 VOUT1 VOUT2
M5 VOUT1 VOUT2 net38 VSS nmos4
M4 VOUT2 VOUT1 net38 VSS nmos4
M3 VOUT2 VOUT2 net41 VSS nmos4
M2 VOUT1 VOUT1 net41 VSS nmos4
M1 net41 VIN2 VSS VSS nmos4
M0 net38 VIN1 VSS VSS nmos4
L1 VDD VOUT2
L0 VDD VOUT1
.ends ag_573
.end
