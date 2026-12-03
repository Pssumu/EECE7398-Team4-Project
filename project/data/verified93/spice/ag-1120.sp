* ag-1120: AnalogGenie #1120 - Three-stage transmission-gate ring VCO
* papers / other circuits
* From: In-Chul Hwang, Chulwoo Kim and Sung-Mo Kang, "A CMOS self-regulating VCO with low supply sensitivity," in IEEE Journal of Solid-State Circuits, vol. 39, no. 1, pp. 42-48, Jan. 2004, doi: 10.1109/JSSC.2003.820881.
* Original netlist (AnalogGenie, made by people): original/ag-1120/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1120/1120.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1120 VDD VSS VCONT1 VCONT2
M7 net20 VCONT2 net24 VDD pmos4
M5 net14 VCONT2 net15 VDD pmos4
M3 net7 VCONT2 net8 VDD pmos4
M2 net24 net15 VDD VDD pmos4
M1 net15 net8 VDD VDD pmos4
M0 net8 net24 VDD VDD pmos4
M11 net20 net14 VSS VSS nmos4
M10 net14 net7 VSS VSS nmos4
M9 net7 net20 VSS VSS nmos4
M8 net24 VCONT1 net20 VSS nmos4
M6 net15 VCONT1 net14 VSS nmos4
M4 net8 VCONT1 net7 VSS nmos4
.ends ag_1120
.end
