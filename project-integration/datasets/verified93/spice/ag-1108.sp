* ag-1108: AnalogGenie #1108 - Differential three-stack NMOS power amplifier with cross-coupled neutralization and RC feedback
* papers / other circuits
* From: H. Jeong, H. D. Lee, B. Park, S. Jang, S. Kong and C. Park, "Three-Stacked CMOS Power Amplifier to Increase Output Power With Stability Enhancement for mm-Wave Beamforming Systems," in IEEE Transactions on Microwave Theory and Techniques, vol. 71, no. 6, pp. 2450-2464, June 2023, doi: 10.1109/TMTT.2022.3228539.
* Original netlist (AnalogGenie, made by people): original/ag-1108/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1108/1108.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1108 VSS VIN1 VIN2 VOUT1 VOUT2 VB1 VB2 VB3
M5 VOUT2 net30 net22 VSS nmos4
M4 VOUT1 net11 net14 VSS nmos4
M3 net22 net31 net21 VSS nmos4
M2 net14 net10 net13 VSS nmos4
M1 net21 VIN2 VSS VSS nmos4
M0 net13 VIN1 VSS VSS nmos4
R7 VOUT2 net33
R6 VOUT1 net34
R5 VB3 net30
R4 VB2 net31
R3 net11 VB3
R2 net10 VB2
R1 VB1 VIN2
R0 VIN1 VB1
C11 net11 VOUT2
C10 net30 VOUT1
C9 net33 VIN2
C8 net34 VIN1
C7 net10 net22
C6 net31 net14
C5 VIN1 net21
C4 VIN2 net13
C3 net31 VSS
C2 net30 VSS
C1 net11 VSS
C0 net10 VSS
.ends ag_1108
.end
