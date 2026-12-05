* ag-707: AnalogGenie #707 - Output stage with MOS-resistor Miller compensation
* Chan Carusone, Johns, Martin, Analog Integrated Circuit Design, 2nd ed., page 257
* Original netlist (AnalogGenie, made by people): original/ag-707/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/707/707.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_707 VDD VSS VIN1 VOUT1 VB1 VB2
C0 net013 VOUT1
M0 net013 VB2 VIN1 VSS nmos4
M18 VOUT1 VIN1 VSS VSS nmos4
M17 VOUT1 VB1 VDD VDD pmos4
.ends ag_707
.end
