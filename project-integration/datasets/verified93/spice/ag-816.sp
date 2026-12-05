* ag-816: AnalogGenie #816 - Dual NMOS current mirrors with combined scaled outputs
* Chan Carusone, Johns, Martin, Analog Integrated Circuit Design, 2nd ed., page 683
* Original netlist (AnalogGenie, made by people): original/ag-816/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/816/816.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_816 VSS IIN1 IOUT1 IOUT2 IOUT3
M7 IOUT3 IOUT3 VSS VSS nmos4
M6 IOUT2 IOUT3 VSS VSS nmos4
M5 IOUT2 IOUT3 VSS VSS nmos4
M4 IOUT1 IOUT3 VSS VSS nmos4
M3 IOUT2 IIN1 VSS VSS nmos4
M2 IOUT1 IIN1 VSS VSS nmos4
M1 IOUT1 IIN1 VSS VSS nmos4
M0 IIN1 IIN1 VSS VSS nmos4
.ends ag_816
.end
