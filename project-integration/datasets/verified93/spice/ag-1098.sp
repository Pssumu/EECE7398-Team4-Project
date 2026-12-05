* ag-1098: AnalogGenie #1098 - Double-balanced mixer with cross-coupled PMOS current injection
* papers / other circuits
* From: H. Darabi and J. Chiu, "A noise cancellation technique in active RF-CMOS mixers," in IEEE Journal of Solid-State Circuits, vol. 40, no. 12, pp. 2628-2632, Dec. 2005, doi: 10.1109/JSSC.2005.857428.
* Original netlist (AnalogGenie, made by people): original/ag-1098/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1098/1098.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1098 VDD VSS VOUT1 VOUT2 VB1 VB2 VRF1 VRF2 VLO1 VLO2
M2 net22 net19 net20 VDD pmos4
M1 net19 net22 net20 VDD pmos4
M0 net20 VB2 VDD VDD pmos4
R3 VB1 net11
R2 net12 VB1
R1 VDD VOUT2
R0 VDD VOUT1
M8 net22 net11 VSS VSS nmos4
M7 net19 net12 VSS VSS nmos4
M6 VOUT2 VLO1 net22 VSS nmos4
M5 VOUT1 VLO2 net22 VSS nmos4
M4 VOUT2 VLO2 net19 VSS nmos4
M3 VOUT1 VLO1 net19 VSS nmos4
C1 net11 VRF2
C0 net12 VRF1
.ends ag_1098
.end
