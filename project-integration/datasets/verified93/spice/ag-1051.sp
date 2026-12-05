* ag-1051: AnalogGenie #1051 - Preamplifier with PMOS dynamic latch comparator
* papers / other circuits
* From: A. Khorami and M. Sharifkhani, "A Low-Power High-Speed Comparator for Precise Applications," in IEEE Transactions on Very Large Scale Integration (VLSI) Systems, vol. 26, no. 10, pp. 2038-2049, Oct. 2018, doi: 10.1109/TVLSI.2018.2833037.
* Original netlist (AnalogGenie, made by people): original/ag-1051/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1051/1051.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1051 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VCLK1 VCLK2 VCLK3
M12 VOUT1 net41 net48 VDD pmos4
M11 VOUT2 net38 net49 VDD pmos4
M10 net48 VOUT2 net18 VDD pmos4
M9 net49 VOUT1 net18 VDD pmos4
M8 net18 VCLK3 VDD VDD pmos4
M2 net41 VIN2 net24 VDD pmos4
M1 net38 VIN1 net24 VDD pmos4
M0 net24 VCLK1 VDD VDD pmos4
M16 VOUT1 VCLK2 VSS VSS nmos4
M15 VOUT1 VOUT2 VSS VSS nmos4
M14 VOUT2 VOUT1 VSS VSS nmos4
M13 VOUT2 VCLK2 VSS VSS nmos4
M7 net41 VCLK2 VSS VSS nmos4
M6 net38 VCLK2 VSS VSS nmos4
M5 net23 VDD VSS VSS nmos4
M4 net38 net41 net23 VSS nmos4
M3 net41 net38 net23 VSS nmos4
.ends ag_1051
.end
