* ag-405: AnalogGenie #405 - Three-stage resistor-loaded CS ring oscillator
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 611
* Original netlist (AnalogGenie, made by people): original/ag-405/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/405/405.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_405 VDD VSS VOUT1
M2 VOUT1 net31 VSS VSS nmos4
M0 net29 VOUT1 VSS VSS nmos4
M1 net31 net29 VSS VSS nmos4
C2 VOUT1 VSS
C0 net29 VSS
C1 net31 VSS
R2 VDD VOUT1
R0 VDD net29
R1 VDD net31
.ends ag_405
.end
