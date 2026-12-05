* ag-1133: AnalogGenie #1133 - Top-series quadrature LC VCO (two cross-coupled cores, coupling devices in series)
* papers / other circuits
* From: P. Andreani and Xiaoyan Wang, "On the phase-noise and phase-error performances of multiphase LC CMOS VCOs," in IEEE Journal of Solid-State Circuits, vol. 39, no. 11, pp. 1883-1893, Nov. 2004, doi: 10.1109/JSSC.2004.835828.
* Original netlist (AnalogGenie, made by people): original/ag-1133/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1133/1133.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1133 VDD VSS VOUT1 VOUT2 VOUT3 VOUT4 VB1
L3 VDD VOUT2
L2 VOUT1 VDD
L0 VOUT3 VDD
L1 VDD VOUT4
C3 VOUT2 VSS
C2 VOUT1 VSS
C1 VOUT4 VSS
C0 VOUT3 VSS
M7 net43 VOUT1 net32 VSS nmos4
M6 VOUT1 VOUT4 net45 VSS nmos4
M5 VOUT2 VOUT3 net43 VSS nmos4
M4 net45 VOUT2 net32 VSS nmos4
M3 VOUT4 VOUT2 net42 VSS nmos4
M1 VOUT3 VOUT1 net44 VSS nmos4
M8 net32 VB1 VSS VSS nmos4
M2 net42 VOUT3 net32 VSS nmos4
M0 net44 VOUT4 net32 VSS nmos4
.ends ag_1133
.end
