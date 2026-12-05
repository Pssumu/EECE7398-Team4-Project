* ag-277: AnalogGenie #277 - Two-stage amplifier with two feedback resistors (RF1 to source, RF2 to M1 drain)
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 343
* Original netlist (AnalogGenie, made by people): original/ag-277/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/277/277.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_277 VDD VSS VIN1 VOUT1
R4 net1 VOUT1
R3 net1 VSS
R2 net4 VOUT1
R1 VDD VOUT1
R0 VDD net4
M1 VOUT1 net4 VSS VSS nmos4
M0 net4 VIN1 net1 VSS nmos4
.ends ag_277
.end
