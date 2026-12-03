* ag-736: AnalogGenie #736 - Reference branch: resistor between diode-connected NMOS and PMOS
* Chan Carusone, Johns, Martin, Analog Integrated Circuit Design, 2nd ed., page 328
* Original netlist (AnalogGenie, made by people): original/ag-736/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/736/736.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_736 VDD VSS
M0 net5 net5 VSS VSS nmos4
M1 net6 net6 VDD VDD pmos4
R0 net6 net5
.ends ag_736
.end
