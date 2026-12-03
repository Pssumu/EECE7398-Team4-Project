* ag-1072: AnalogGenie #1072 - Active-rectifier main comparator with speed-up comparator
* papers / other circuits
* From: H. -K. Cha, W. -T. Park and M. Je, "A CMOS Rectifier With a Cross-Coupled Latched Comparator for Wireless Power Transfer in Biomedical Applications," in IEEE Transactions on Circuits and Systems II: Express Briefs, vol. 59, no. 7, pp. 409-413, July 2012, doi: 10.1109/TCSII.2012.2198977.
* Original netlist (AnalogGenie, made by people): original/ag-1072/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1072/1072.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1072 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VOUT3
M9 net22 net22 VOUT3 VDD pmos4
M8 net25 net22 VIN1 VDD pmos4
M7 net25 net22 VIN1 VDD pmos4
M3 VOUT2 VOUT1 VOUT3 VDD pmos4
M2 VOUT1 net10 VOUT3 VDD pmos4
M1 VOUT1 net10 VOUT3 VDD pmos4
M0 net10 net10 VIN1 VDD pmos4
M11 net22 net22 VIN2 VSS nmos4
M10 net25 net22 VSS VSS nmos4
M6 VOUT2 VOUT1 VSS VSS nmos4
M5 VOUT1 net10 VIN2 VSS nmos4
M4 net10 net10 VSS VSS nmos4
C3 VOUT1 net22
C2 net22 VOUT1
C1 net25 net10
C0 net10 net25
.ends ag_1072
.end
