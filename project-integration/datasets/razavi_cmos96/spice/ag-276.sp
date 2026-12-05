* ag-276: AnalogGenie #276 - Two-stage amplifier with series-shunt feedback (R1, R2 to M1 source)
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 342
* Original netlist (AnalogGenie, made by people): original/ag-276/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/276/276.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_276 VDD VSS VIN1 VOUT1 VB1
R1 VOUT1 net14
R0 net14 VSS
M1 VOUT1 net8 VSS VSS nmos4
M0 net8 VIN1 net14 VSS nmos4
M3 VOUT1 VB1 VDD VDD pmos4
M2 net8 VB1 VDD VDD pmos4
.ends ag_276
.end
