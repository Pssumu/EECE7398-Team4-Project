* ag-1079: AnalogGenie #1079 - Three-stage dynamic comparator (two preamplifiers and latch)
* papers / other circuits
* From: H. Zhuang, W. Cao, X. Peng and H. Tang, "A Three-Stage Comparator and Its Modified Version With Fast Speed and Low Kickback," in IEEE Transactions on Very Large Scale Integration (VLSI) Systems, vol. 29, no. 7, pp. 1485-1489, July 2021, doi: 10.1109/TVLSI.2021.3077624.
* Original netlist (AnalogGenie, made by people): original/ag-1079/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1079/1079.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1079 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VCLK1 VCLK2
M16 net36 VCLK1 VDD VDD pmos4
M15 net43 VCLK1 VDD VDD pmos4
M12 VOUT2 VCLK1 VDD VDD pmos4
M11 VOUT2 VOUT1 VDD VDD pmos4
M10 VOUT1 VOUT2 VDD VDD pmos4
M9 VOUT1 VCLK1 VDD VDD pmos4
M6 net22 net15 VDD VDD pmos4
M5 net40 net9 VDD VDD pmos4
M1 net15 VCLK1 VDD VDD pmos4
M0 net9 VCLK1 VDD VDD pmos4
M18 net36 net40 VSS VSS nmos4
M17 net43 net22 VSS VSS nmos4
M14 VOUT2 VOUT1 net36 VSS nmos4
M13 VOUT1 VOUT2 net43 VSS nmos4
M8 net22 VCLK2 VSS VSS nmos4
M7 net40 VCLK2 VSS VSS nmos4
M4 net12 VCLK1 VSS VSS nmos4
M3 net15 VIN2 net12 VSS nmos4
M2 net9 VIN1 net12 VSS nmos4
.ends ag_1079
.end
