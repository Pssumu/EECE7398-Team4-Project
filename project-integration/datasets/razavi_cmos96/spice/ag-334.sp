* ag-334: AnalogGenie #334 - Body-driven PMOS differential pair with NMOS current-source loads
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 408
* Original netlist (AnalogGenie, made by people): original/ag-334/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/334/334.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_334 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VB1 VB2
M1 VOUT2 VB2 VSS VSS nmos4
M8 VOUT1 VB2 VSS VSS nmos4
M7 VOUT2 VB1 VDD VIN2 pmos4
M6 VOUT1 VB1 VDD VIN1 pmos4
.ends ag_334
.end
