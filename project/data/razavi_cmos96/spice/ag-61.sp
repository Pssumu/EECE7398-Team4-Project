* ag-61: AnalogGenie #61 - Common-source stage with diode-connected PMOS load and NMOS source degeneration diode
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 97
* Original netlist (AnalogGenie, made by people): original/ag-61/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/61/61.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_61 VDD VSS VIN1 VOUT1
M1 VOUT1 VIN1 net28 VSS nmos4
M0 net28 net28 VSS VSS nmos4
M2 VOUT1 VOUT1 VDD VDD pmos4
.ends ag_61
.end
