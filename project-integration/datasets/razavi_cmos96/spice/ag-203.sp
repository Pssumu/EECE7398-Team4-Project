* ag-203: AnalogGenie #203 - CMOS inverter amplifier with source degeneration and feedback resistor
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 269
* Original netlist (AnalogGenie, made by people): original/ag-203/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/203/203.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_203 VDD VSS VIN1 VOUT1
M0 VOUT1 VIN1 VDD VDD pmos4
M1 VOUT1 VIN1 net09 VSS nmos4
R3 net09 VSS
R2 VOUT1 net09
.ends ag_203
.end
