* ag-821: AnalogGenie #821 - Cross-coupled NMOS LC oscillator
* Chan Carusone, Johns, Martin, Analog Integrated Circuit Design, 2nd ed., page 771
* Original netlist (AnalogGenie, made by people): original/ag-821/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/821/821.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_821 VDD VSS VOUT1 VOUT2
M1 VOUT2 VOUT1 VSS VSS nmos4
M0 VOUT1 VOUT2 VSS VSS nmos4
L1 VDD VOUT2
L0 VDD VOUT1
C1 VOUT2 VSS
C0 VOUT1 VSS
.ends ag_821
.end
