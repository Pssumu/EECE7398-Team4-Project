* ag-1071: AnalogGenie #1071 - Two-stage dynamic comparator (preamp + latch)
* papers / other circuits
* From: J. Lu and J. Holleman, "A Low-Power High-Precision Comparator With Time-Domain Bulk-Tuned Offset Cancellation," in IEEE Transactions on Circuits and Systems I: Regular Papers, vol. 60, no. 5, pp. 1158-1167, May 2013, doi: 10.1109/TCSI.2013.2239175.
* Original netlist (AnalogGenie, made by people): original/ag-1071/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1071/1071.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1071 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VCLK1
M8 VOUT1 net30 VDD VDD pmos4
M7 VOUT1 VOUT2 VDD VDD pmos4
M6 VOUT2 VOUT1 VDD VDD pmos4
M5 VOUT2 net17 VDD VDD pmos4
M2 net17 VIN2 net10 VDD pmos4
M1 net30 VIN1 net10 VDD pmos4
M0 net10 VCLK1 VDD VDD pmos4
M12 net33 VOUT2 VSS VSS nmos4
M11 net34 VOUT1 VSS VSS nmos4
M10 VOUT1 net30 net33 VSS nmos4
M9 VOUT2 net17 net34 VSS nmos4
M4 net17 VCLK1 VSS VSS nmos4
M3 net30 VCLK1 VSS VSS nmos4
.ends ag_1071
.end
