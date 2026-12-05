* ag-264: AnalogGenie #264 - Two-stage amplifier with series-shunt resistive feedback
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 333
* Original netlist (AnalogGenie, made by people): original/ag-264/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/264/264.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_264 VDD VSS VIN1 VOUT1
M1 VOUT1 net25 VSS VSS nmos4
M0 net25 VIN1 net22 VSS nmos4
R3 VDD VOUT1
R2 net22 VOUT1
R1 net22 VSS
R0 VDD net25
.ends ag_264
.end
