* ag-832: AnalogGenie #832 - BiCMOS amplifier with shunt feedback
* Gray, Hurst, Lewis, Meyer, Analysis and Design of Analog Integrated Circuits, 5th ed., page 249
* Original netlist (AnalogGenie, made by people): original/ag-832/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/832/832.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
* Substrate of Q2 Q1 Q0 is 0 in the source; not written, because a 3-node Q has its substrate on 0 in SPICE.
.subckt ag_832 VDD VSS VIN1 VOUT1
Q2 VDD net8 VOUT1 npn
Q1 net8 net17 net7 npn
Q0 net17 net17 net16 npn
M1 net7 VIN1 VSS VSS nmos4
M0 net16 net16 VSS VSS nmos4
R4 VIN1 VOUT1
R3 VOUT1 VSS
R2 VDD net7
R1 VDD net17
R0 VDD net8
.ends ag_832
.end
