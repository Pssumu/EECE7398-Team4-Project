* ag-404: AnalogGenie #404 - Two cascaded resistor-loaded common-source stages with feedback
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 609
* Original netlist (AnalogGenie, made by people): original/ag-404/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/404/404.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_404 VDD VSS VOUT1
R1 VDD VOUT1
R0 VDD net21
C1 VOUT1 VSS
C0 net21 VSS
M1 VOUT1 net21 VSS VSS nmos4
M0 net21 VOUT1 VSS VSS nmos4
.ends ag_404
.end
