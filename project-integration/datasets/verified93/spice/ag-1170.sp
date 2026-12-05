* ag-1170: AnalogGenie #1170 - Quadrature LC VCO (two coupled cross-coupled CMOS cores)
* papers / other circuits
* From: A. Buonomo and A. Lo Schiavo, "On the Theory of Quadrature Oscillations Obtained Through Parallel $LC$ VCOs," in IEEE Transactions on Circuits and Systems I: Regular Papers, vol. 57, no. 9, pp. 2509-2519, Sept. 2010, doi: 10.1109/TCSI.2010.2043166.
* Original netlist (AnalogGenie, made by people): original/ag-1170/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1170/1170.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1170 VDD VSS VOUT1 VOUT2 VOUT3 VOUT4
M15 VOUT3 VOUT1 VDD VDD pmos4
M10 VOUT4 VOUT2 VDD VDD pmos4
M9 VOUT4 VOUT3 VDD VDD pmos4
M8 VOUT3 VOUT4 VDD VDD pmos4
M3 VOUT2 VOUT3 VDD VDD pmos4
M2 VOUT2 VOUT1 VDD VDD pmos4
M1 VOUT1 VOUT2 VDD VDD pmos4
M0 VOUT1 VOUT4 VDD VDD pmos4
L1 VOUT3 VOUT4
L0 VOUT1 VOUT2
C1 VOUT4 VOUT3
C0 VOUT2 VOUT1
M14 VOUT4 VOUT2 VSS VSS nmos4
M13 VOUT4 VOUT3 VSS VSS nmos4
M12 VOUT3 VOUT1 VSS VSS nmos4
M11 VOUT3 VOUT4 VSS VSS nmos4
M7 VOUT2 VOUT3 VSS VSS nmos4
M6 VOUT2 VOUT1 VSS VSS nmos4
M5 VOUT1 VOUT4 VSS VSS nmos4
M4 VOUT1 VOUT2 VSS VSS nmos4
.ends ag_1170
.end
