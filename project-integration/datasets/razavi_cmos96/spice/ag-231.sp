* ag-231: AnalogGenie #231 - Common-gate stage with capacitive gate network on the current source
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 278
* Original netlist (AnalogGenie, made by people): original/ag-231/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/231/231.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_231 VDD VSS VIN1 VOUT1 VB1
R0 VOUT1 VDD
C2 net08 VSS
C1 VSS net08
M0 VIN1 net08 VSS VSS nmos4
M1 VOUT1 VB1 VIN1 VSS nmos4
.ends ag_231
.end
