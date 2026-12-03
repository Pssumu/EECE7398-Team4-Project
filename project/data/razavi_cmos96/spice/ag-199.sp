* ag-199: AnalogGenie #199 - Degenerated common-source stage with diode-connected PMOS load
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 268
* Original netlist (AnalogGenie, made by people): original/ag-199/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/199/199.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_199 VDD VSS VIN1 VOUT1
M0 VOUT1 VIN1 net4 VSS nmos4
R0 net4 VSS
M1 VOUT1 VOUT1 VDD VDD pmos4
.ends ag_199
.end
