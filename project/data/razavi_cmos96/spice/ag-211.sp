* ag-211: AnalogGenie #211 - Common-source stage with PMOS feedback from output to gate
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 270
* Original netlist (AnalogGenie, made by people): original/ag-211/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/211/211.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_211 VDD VSS VIN1 VOUT1 VB1
M1 VOUT1 VIN1 VSS VSS nmos4
R2 VSS VIN1
R1 VOUT1 VDD
M0 VIN1 VB1 VOUT1 VDD pmos4
.ends ag_211
.end
