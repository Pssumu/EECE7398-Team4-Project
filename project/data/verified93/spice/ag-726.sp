* ag-726: AnalogGenie #726 - Current mirror across a long wire
* Chan Carusone, Johns, Martin, Analog Integrated Circuit Design, 2nd ed., page 305
* Original netlist (AnalogGenie, made by people): original/ag-726/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/726/726.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_726 VSS IB1 IOUT1
M3 IB1 IB1 VSS VSS nmos4
M5 IOUT1 IB1 VSS VSS nmos4
.ends ag_726
.end
