* ag-533: AnalogGenie #533 - LC VCO with cross-coupled NMOS/PMOS pairs and MOS varactors (grounded NMOS sources)
* Razavi, RF Microelectronics, 2nd ed., page 531
* Original netlist (AnalogGenie, made by people): original/ag-533/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/533/533.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_533 VDD VSS VCONT1
M4 VCONT1 net026 VCONT1 VSS nmos4
M1 VCONT1 net025 VCONT1 VSS nmos4
M3 net025 net026 VSS VSS nmos4
M0 net026 net025 VSS VSS nmos4
M5 net026 net025 VDD VDD pmos4
M2 net025 net026 VDD VDD pmos4
L0 net026 net025
.ends ag_533
.end
