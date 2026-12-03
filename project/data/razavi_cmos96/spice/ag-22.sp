* ag-22: AnalogGenie #22 - PMOS source follower with PMOS current-source load
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 73
* Original netlist (AnalogGenie, made by people): original/ag-22/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/22/22.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_22 VDD VSS VIN1 VOUT1 VB1
M1 VSS VIN1 VOUT1 VOUT1 pmos4
M0 VOUT1 VB1 VDD VDD pmos4
.ends ag_22
.end
