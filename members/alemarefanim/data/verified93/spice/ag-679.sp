* ag-679: AnalogGenie #679 - Common-source amplifier with diode-connected PMOS load
* Chan Carusone, Johns, Martin, Analog Integrated Circuit Design, 2nd ed., page 140
* Original netlist (AnalogGenie, made by people): original/ag-679/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/679/679.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_679 VDD VSS VIN1 VOUT1
M1 VOUT1 VIN1 VSS VSS nmos4
M0 VOUT1 VOUT1 VDD VDD pmos4
.ends ag_679
.end
