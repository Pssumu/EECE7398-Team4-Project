* ag-363: AnalogGenie #363 - Telescopic-cascode differential amplifier
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 489
* Original netlist (AnalogGenie, made by people): original/ag-363/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/363/363.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_363 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VB1 VB2 VB3 VB4
M5 VOUT2 VB1 net020 VSS nmos4
M4 VOUT1 VB1 net021 VSS nmos4
M3 net020 VIN2 net04 VSS nmos4
M1 net021 VIN1 net04 VSS nmos4
M0 net04 VB4 VSS VSS nmos4
M9 net017 VB3 VDD VDD pmos4
M8 net015 VB3 VDD VDD pmos4
M7 VOUT2 VB2 net017 net017 pmos4
M6 VOUT1 VB2 net015 net015 pmos4
.ends ag_363
.end
