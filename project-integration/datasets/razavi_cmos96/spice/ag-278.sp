* ag-278: AnalogGenie #278 - CMOS inverter amplifier with resistive feedback (R1, R2)
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 343
* Original netlist (AnalogGenie, made by people): original/ag-278/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/278/278.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_278 VDD VSS VIN1 VOUT1
R1 net17 VOUT1
R0 VIN1 net17
M1 VOUT1 net17 VDD VDD pmos4
M0 VOUT1 net17 VSS VSS nmos4
.ends ag_278
.end
