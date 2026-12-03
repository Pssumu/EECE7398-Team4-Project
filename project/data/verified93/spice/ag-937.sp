* ag-937: AnalogGenie #937 - Diode-connected CMOS voltage reference
* Allen, Holberg, CMOS Analog Circuit Design, 3rd ed., page 148
* Original netlist (AnalogGenie, made by people): original/ag-937/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/937/937.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_937 VDD VSS VREF1
M0 VREF1 VREF1 VDD VDD pmos4
M1 VREF1 VREF1 VSS VSS nmos4
.ends ag_937
.end
