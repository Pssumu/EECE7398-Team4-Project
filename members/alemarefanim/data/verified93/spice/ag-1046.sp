* ag-1046: AnalogGenie #1046 - Double-tail latched comparator
* papers / other circuits
* From: S. Babayan-Mashhadi and R. Lotfi, "Analysis and Design of a Low-Voltage Low-Power Double-Tail Comparator," in IEEE Transactions on Very Large Scale Integration (VLSI) Systems, vol. 22, no. 2, pp. 343-352, Feb. 2014, doi: 10.1109/TVLSI.2013.2241799.
* Original netlist (AnalogGenie, made by people): original/ag-1046/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1046/1046.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1046 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VCLK1 VCLK2
M8 net22 VCLK1 VDD VDD pmos4
M7 net29 VCLK1 VDD VDD pmos4
M2 VOUT1 VOUT2 net19 VDD pmos4
M1 VOUT2 VOUT1 net19 VDD pmos4
M0 net19 VCLK2 VDD VDD pmos4
M11 net18 VCLK1 VSS VSS nmos4
M10 net22 VIN1 net18 VSS nmos4
M9 net29 VIN2 net18 VSS nmos4
M6 VOUT1 net22 VSS VSS nmos4
M5 VOUT1 VOUT2 VSS VSS nmos4
M4 VOUT2 VOUT1 VSS VSS nmos4
M3 VOUT2 net29 VSS VSS nmos4
.ends ag_1046
.end
