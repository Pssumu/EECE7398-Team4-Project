* ag-500: AnalogGenie #500 - Double-balanced Gilbert-cell mixer
* Razavi, RF Microelectronics, 2nd ed., page 370
* Original netlist (AnalogGenie, made by people): original/ag-500/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/500/500.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_500 VDD VSS VRF1 VRF2 VLO1 VLO2 VIF1 VIF2
M11 net09 VRF2 VSS VSS nmos4
M10 net08 VRF1 VSS VSS nmos4
M9 VIF2 VLO2 net09 VSS nmos4
M8 VIF2 VLO1 net08 VSS nmos4
M7 VIF1 VLO2 net08 VSS nmos4
M6 VIF1 VLO1 net09 VSS nmos4
R3 VDD VIF2
R2 VDD VIF1
.ends ag_500
.end
