* ag-1093: AnalogGenie #1093 - AC-coupled folded-switching mixer with current reuse
* papers / other circuits
* From: V. Vidojkovic, J. van der Tang, A. Leeuwenburgh and A. H. M. van Roermund, "A low-voltage folded-switching mixer in 0.18-/spl mu/m CMOS," in IEEE Journal of Solid-State Circuits, vol. 40, no. 6, pp. 1259-1264, June 2005, doi: 10.1109/JSSC.2005.848034.
* Original netlist (AnalogGenie, made by people): original/ag-1093/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1093/1093.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1093 VDD VSS VOUT1 VOUT2 VB1 VB2 VB3 VRF1 VRF2 VLO1 VLO2
M1 net7 net10 VDD VDD pmos4
M0 net4 net2 VDD VDD pmos4
M7 VOUT2 VLO2 net4 VDD nmos4
M6 VOUT2 VLO1 net7 VDD nmos4
M5 VOUT1 VLO1 net4 VDD nmos4
M4 VOUT1 VLO2 net7 VDD nmos4
M3 net7 VRF2 VSS VSS nmos4
M2 net4 VRF1 VSS VSS nmos4
C2 VOUT1 VOUT2
C1 net10 VRF2
C0 net2 VRF1
R7 VB3 VLO2
R6 VLO1 VB3
R5 VOUT1 VDD
R4 VDD VOUT2
R3 VB2 VRF2
R2 VRF1 VB2
R1 VB1 net10
R0 net2 VB1
.ends ag_1093
.end
