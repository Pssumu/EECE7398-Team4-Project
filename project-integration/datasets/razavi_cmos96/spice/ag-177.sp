* ag-177: AnalogGenie #177 - CMOS inverter amplifier with capacitive feedback
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 216
* Original netlist (AnalogGenie, made by people): original/ag-177/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/177/177.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_177 VDD VSS VIN1 VOUT1
M1 VOUT1 net5 VDD VDD pmos4
M0 VOUT1 net5 VSS VSS nmos4
C1 net5 VOUT1
C0 VIN1 net5
.ends ag_177
.end
