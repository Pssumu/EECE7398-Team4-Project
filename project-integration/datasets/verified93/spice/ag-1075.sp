* ag-1075: AnalogGenie #1075 - Dual-inverter amplifier preamp with PMOS-input StrongARM latch comparator
* papers / other circuits
* From: L. Qiu, T. Meng, B. Yao, Z. Du and X. Yuan, "A High-Speed Low-Noise Comparator With Auxiliary-Inverter-Based Common Mode-Self-Regulation for Low-Supply-Voltage SAR ADCs," in IEEE Transactions on Very Large Scale Integration (VLSI) Systems, vol. 31, no. 1, pp. 152-156, Jan. 2023, doi: 10.1109/TVLSI.2022.3224237.
* Original netlist (AnalogGenie, made by people): original/ag-1075/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1075/1075.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1075 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VOUT3 VOUT4 VCLK1
M18 VOUT4 VIN2 VSS VSS nmos4
M17 VOUT4 VCM1 VSS VSS nmos4
M16 VOUT3 VCM1 VSS VSS nmos4
M15 VOUT3 VIN1 VSS VSS nmos4
M5 net55 VCLK1 VSS VSS nmos4
M4 net36 VCLK1 VSS VSS nmos4
M9 VOUT1 VCLK1 VSS VSS nmos4
M8 VOUT2 VCLK1 VSS VSS nmos4
M7 VOUT2 VOUT1 VSS VSS nmos4
M6 VOUT1 VOUT2 VSS VSS nmos4
M14 VOUT4 VIN2 VDD VDD pmos4
M13 VOUT4 VCM1 VDD VDD pmos4
M12 VOUT3 VCM1 VDD VDD pmos4
M11 VOUT3 VIN1 VDD VDD pmos4
M10 net81 VCLK1 VDD VDD pmos4
M1 net55 VOUT4 net81 net81 pmos4
M0 net36 VOUT3 net81 net81 pmos4
M3 VOUT2 VOUT1 net55 net81 pmos4
M2 VOUT1 VOUT2 net36 net81 pmos4
.ends ag_1075
.end
