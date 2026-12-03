* ag-274: AnalogGenie #274 - Common-source stage with PMOS follower and resistive feedback
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 342
* Original netlist (AnalogGenie, made by people): original/ag-274/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/274/274.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_274 VDD VSS VIN1 VOUT1 VB1
M0 net5 VIN1 net1 VSS nmos4
R2 VOUT1 VSS
R1 net1 VSS
R0 net1 VOUT1
M2 VOUT1 net5 VDD VDD pmos4
M1 net5 VB1 VDD VDD pmos4
.ends ag_274
.end
