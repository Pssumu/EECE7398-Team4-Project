* ag-698: AnalogGenie #698 - NMOS current mirror with load capacitor
* Chan Carusone, Johns, Martin, Analog Integrated Circuit Design, 2nd ed., page 201
* Original netlist (AnalogGenie, made by people): original/ag-698/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/698/698.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_698 VSS IIN1 IOUT1
C0 IOUT1 VSS
M1 IIN1 IIN1 VSS VSS nmos4
M0 IOUT1 IIN1 VSS VSS nmos4
.ends ag_698
.end
