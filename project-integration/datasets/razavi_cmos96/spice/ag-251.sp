* ag-251: AnalogGenie #251 - Two-stage amplifier with series-shunt feedback to the source
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 301
* Original netlist (AnalogGenie, made by people): original/ag-251/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/251/251.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_251 VDD VSS VIN1 VOUT1
R3 VOUT1 VSS
R2 net1 VSS
R1 net1 VOUT1
R0 VDD net2
M0 net2 VIN1 net1 VSS nmos4
M1 VOUT1 net2 VDD VDD pmos4
.ends ag_251
.end
