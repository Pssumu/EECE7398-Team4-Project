* ag-178: AnalogGenie #178 - Cascode amplifier with capacitor C1 across the cascode device
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 216
* Original netlist (AnalogGenie, made by people): original/ag-178/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/178/178.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_178 VDD VSS VIN1 VOUT1 VB1
C0 VOUT1 net6
M1 VOUT1 VB1 net6 VSS nmos4
M0 net6 VIN1 VSS VSS nmos4
M2 VOUT1 VB1 VDD VDD pmos4
.ends ag_178
.end
