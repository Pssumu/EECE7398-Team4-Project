* ag-1077: AnalogGenie #1077 - Two-stage dynamic comparator (cross-coupled preamp with reset switches and latch)
* papers / other circuits
* From: K. Krishna and N. Nambath, "Cascode Cross-Coupled Stage High-Speed Dynamic Comparator in 65 nm CMOS," in IEEE Transactions on Very Large Scale Integration (VLSI) Systems, vol. 31, no. 7, pp. 1083-1086, July 2023, doi: 10.1109/TVLSI.2023.3276000.
* Original netlist (AnalogGenie, made by people): original/ag-1077/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1077/1077.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1077 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VCLK1 VCLK2
M6 VOUT1 net120 VSS VSS nmos4
M5 VOUT1 VOUT2 VSS VSS nmos4
M4 VOUT2 VOUT1 VSS VSS nmos4
M3 VOUT2 net97 VSS VSS nmos4
M10 net120 VIN1 net125 VSS nmos4
M9 net97 VIN2 net126 VSS nmos4
M15 net125 net97 net103 VSS nmos4
M14 net126 net120 net103 VSS nmos4
M11 net103 VCLK1 VSS VSS nmos4
M21 net120 VCLK1 VDD VDD pmos4
M20 net97 VCLK1 VDD VDD pmos4
M19 net120 VCLK2 net107 VDD pmos4
M18 net97 VCLK2 net117 VDD pmos4
M0 net104 VCLK2 VDD VDD pmos4
M2 VOUT1 VOUT2 net104 VDD pmos4
M1 VOUT2 VOUT1 net104 VDD pmos4
M13 net107 VCLK1 VDD VDD pmos4
M12 net117 VCLK1 VDD VDD pmos4
M8 net107 net97 VDD VDD pmos4
M7 net117 net120 VDD VDD pmos4
.ends ag_1077
.end
