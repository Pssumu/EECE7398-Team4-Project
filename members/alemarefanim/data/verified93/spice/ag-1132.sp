* ag-1132: AnalogGenie #1132 - Parallel-coupled quadrature LC VCO (P-QVCO)
* papers / other circuits
* From: P. Andreani and Xiaoyan Wang, "On the phase-noise and phase-error performances of multiphase LC CMOS VCOs," in IEEE Journal of Solid-State Circuits, vol. 39, no. 11, pp. 1883-1893, Nov. 2004, doi: 10.1109/JSSC.2004.835828.
* Original netlist (AnalogGenie, made by people): original/ag-1132/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1132/1132.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1132 VDD VSS VOUT1 VOUT2 VOUT3 VOUT4 VB1
L3 VOUT1 VDD
L2 VDD VOUT2
L1 VDD VOUT3
L0 VOUT4 VDD
C3 VOUT2 VSS
C2 VOUT1 VSS
C1 VOUT3 VSS
C0 VOUT4 VSS
M8 net24 VB1 VSS VSS nmos4
M7 VOUT2 VOUT4 net24 VSS nmos4
M6 VOUT2 VOUT1 net24 VSS nmos4
M5 VOUT1 VOUT3 net24 VSS nmos4
M4 VOUT1 VOUT2 net24 VSS nmos4
M3 VOUT3 VOUT2 net24 VSS nmos4
M2 VOUT3 VOUT4 net24 VSS nmos4
M1 VOUT4 VOUT1 net24 VSS nmos4
M0 VOUT4 VOUT3 net24 VSS nmos4
.ends ag_1132
.end
