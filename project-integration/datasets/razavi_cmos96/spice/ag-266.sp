* ag-266: AnalogGenie #266 - Two-stage amplifier with shunt feedback to the input
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 339
* Original netlist (AnalogGenie, made by people): original/ag-266/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/266/266.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_266 VDD VSS VIN1 VOUT1
M1 VOUT1 net18 net16 VSS nmos4
M0 net18 net14 VSS VSS nmos4
R4 net16 VSS
R1 VIN1 net14
R2 net14 net16
R3 VDD VOUT1
R0 VDD net18
.ends ag_266
.end
