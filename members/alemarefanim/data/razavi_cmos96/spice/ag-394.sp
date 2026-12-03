* ag-394: AnalogGenie #394 - Two-phase cascaded MOS sampling switches
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 573
* Original netlist (AnalogGenie, made by people): original/ag-394/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/394/394.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_394 VSS VIN1 VOUT1 VCLK1 VCLK2
M3 VIN1 VCLK1 net2 VSS nmos4
M4 net2 VCLK2 VOUT1 VSS nmos4
C1 VOUT1 VSS
C0 net2 VSS
.ends ag_394
.end
