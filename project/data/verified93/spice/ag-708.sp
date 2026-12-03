* ag-708: AnalogGenie #708 - Op-amp output stage with MOS-resistor compensation and tracking bias
* Chan Carusone, Johns, Martin, Analog Integrated Circuit Design, 2nd ed., page 260
* Original netlist (AnalogGenie, made by people): original/ag-708/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/708/708.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_708 VDD VSS VB1 VB2
C0 net026 VOUT1
M3 net3 net3 net021 VSS nmos4
M2 net021 net021 VSS VSS nmos4
M18 VOUT1 VB2 VSS VSS nmos4
M0 net026 net3 VB2 VSS nmos4
M1 net3 VB1 VDD VDD pmos4
M17 VOUT1 VB1 VDD VDD pmos4
.ends ag_708
.end
