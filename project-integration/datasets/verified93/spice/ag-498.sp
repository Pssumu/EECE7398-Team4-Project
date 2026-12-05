* ag-498: AnalogGenie #498 - Single-balanced active mixer
* Razavi, RF Microelectronics, 2nd ed., page 369
* Original netlist (AnalogGenie, made by people): original/ag-498/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/498/498.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_498 VDD VSS VRF1 VLO1 VLO2 VIF1 VIF2
M2 VIF2 VLO2 net4 VSS nmos4
M3 VIF1 VLO1 net4 VSS nmos4
M0 net4 VRF1 VSS VSS nmos4
R1 VDD VIF2
R0 VDD VIF1
.ends ag_498
.end
