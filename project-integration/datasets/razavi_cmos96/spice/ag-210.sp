* ag-210: AnalogGenie #210 - Common-source stage with PMOS feedback from output to input
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 270
* Original netlist (AnalogGenie, made by people): original/ag-210/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/210/210.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_210 VDD VSS VIN1 VOUT1
R2 VSS VIN1
R1 VOUT1 VDD
M1 VOUT1 VIN1 VSS VSS nmos4
M0 VIN1 VOUT1 VDD VDD pmos4
.ends ag_210
.end
