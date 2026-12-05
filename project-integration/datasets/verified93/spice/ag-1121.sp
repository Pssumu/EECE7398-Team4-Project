* ag-1121: AnalogGenie #1121 - Dual-input differential delay cell with cross-coupled PMOS/NMOS and VCTRL tuning
* papers / other circuits
* From: In-Chul Hwang, Chulwoo Kim and Sung-Mo Kang, "A CMOS self-regulating VCO with low supply sensitivity," in IEEE Journal of Solid-State Circuits, vol. 39, no. 1, pp. 42-48, Jan. 2004, doi: 10.1109/JSSC.2003.820881.
* Original netlist (AnalogGenie, made by people): original/ag-1121/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1121/1121.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1121 VDD VSS VIN1 VIN2 VIN3 VIN4 VOUT1 VOUT2 VOUT3 VOUT4 VCONT1
M3 VOUT2 VOUT3 VOUT4 VDD pmos4
M2 VOUT1 VOUT4 VOUT3 VDD pmos4
M1 VOUT4 VIN3 VDD VDD pmos4
M0 VOUT3 VIN4 VDD VDD pmos4
M9 VOUT2 VIN1 VSS VSS nmos4
M8 VOUT2 VOUT1 VSS VSS nmos4
M7 VOUT1 VOUT2 VSS VSS nmos4
M6 VOUT1 VIN2 VSS VSS nmos4
M5 VOUT4 VCONT1 VOUT2 VSS nmos4
M4 VOUT3 VCONT1 VOUT1 VSS nmos4
.ends ag_1121
.end
