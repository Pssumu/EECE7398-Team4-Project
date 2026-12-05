* ag-1053: AnalogGenie #1053 - Dynamic comparator with a modified latch
* papers / other circuits
* From: B. Goll and H. Zimmermann, "A Comparator With Reduced Delay Time in 65-nm CMOS for Supply Voltages Down to 0.65 V," in IEEE Transactions on Circuits and Systems II: Express Briefs, vol. 56, no. 11, pp. 810-814, Nov. 2009, doi: 10.1109/TCSII.2009.2030357.
* Original netlist (AnalogGenie, made by people): original/ag-1053/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1053/1053.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1053 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VCLK1 VCLK2
M7 VOUT2 net13 VDD VDD pmos4
M6 VOUT2 VCLK1 VDD VDD pmos4
M5 VOUT1 VCLK1 VDD VDD pmos4
M4 VOUT1 net39 VDD VDD pmos4
M1 net39 VOUT1 VDD VDD pmos4
M0 net13 VOUT2 VDD VDD pmos4
M12 net22 VCLK1 VSS VSS nmos4
M11 net27 VIN1 net22 net22 nmos4
M10 net17 VIN2 net22 net22 nmos4
M9 VOUT2 VOUT1 net27 net27 nmos4
M8 VOUT1 VOUT2 net17 net17 nmos4
M3 net39 VCLK2 VSS VSS nmos4
M2 net13 VCLK2 VSS VSS nmos4
.ends ag_1053
.end
