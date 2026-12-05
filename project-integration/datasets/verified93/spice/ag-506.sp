* ag-506: AnalogGenie #506 - Single-balanced active mixer with PMOS current bleeding
* Razavi, RF Microelectronics, 2nd ed., page 393
* Original netlist (AnalogGenie, made by people): original/ag-506/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/506/506.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_506 VDD VSS VB1 VRF1 VLO1 VLO2 VIF1 VIF2
M0 net8 VRF1 VSS VSS nmos4
M2 VIF2 VLO2 net8 VSS nmos4
M3 VIF1 VLO1 net8 VSS nmos4
R0 VDD VIF1
R1 VDD VIF2
M1 VIF1 VB1 VDD VDD pmos4
M4 VIF2 VB1 VDD VDD pmos4
.ends ag_506
.end
