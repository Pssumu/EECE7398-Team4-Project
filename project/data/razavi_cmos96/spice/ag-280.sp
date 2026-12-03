* ag-280: AnalogGenie #280 - Common-source stage with PMOS current-source load and RC feedback (R1, R2-C1-R3)
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 343
* Original netlist (AnalogGenie, made by people): original/ag-280/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/280/280.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_280 VDD VSS VIN1 VOUT1 VB1
R2 net6 VOUT1
R1 net5 net6
R0 VIN1 net5
C0 net6 VSS
M1 VOUT1 VB1 VDD VDD pmos4
M0 VOUT1 net5 VSS VSS nmos4
.ends ag_280
.end
