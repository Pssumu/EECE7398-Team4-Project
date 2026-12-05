* ag-389: AnalogGenie #389 - Differential sampling switches with hold capacitors
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 554
* Original netlist (AnalogGenie, made by people): original/ag-389/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/389/389.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_389 VSS VIN1 VIN2 VOUT1 VOUT2 VCLK1
M2 VIN2 VCLK1 VOUT2 VSS nmos4
M1 VIN1 VCLK1 VOUT1 VSS nmos4
C1 VOUT2 VSS
C0 VOUT1 VSS
.ends ag_389
.end
