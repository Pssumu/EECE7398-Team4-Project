* ag-386: AnalogGenie #386 - CMOS transmission-gate sampler
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 549
* Original netlist (AnalogGenie, made by people): original/ag-386/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/386/386.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_386 VSS VIN1 VOUT1 VCLK1 VCLK2
M1 VOUT1 VCLK1 VIN1 VSS nmos4
M2 VIN1 VCLK2 VOUT1 VDD pmos4
C0 VOUT1 VSS
.ends ag_386
.end
