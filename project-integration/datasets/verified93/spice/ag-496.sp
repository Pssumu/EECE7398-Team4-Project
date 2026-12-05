* ag-496: AnalogGenie #496 - Double-balanced passive mixer
* Razavi, RF Microelectronics, 2nd ed., page 349
* Original netlist (AnalogGenie, made by people): original/ag-496/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/496/496.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_496 VSS VOUT1 VOUT2 VRF1 VRF2 VLO1 VLO2
M2 VOUT1 VLO2 VRF2 VSS nmos4
M0 VOUT1 VLO1 VRF1 VSS nmos4
M3 VOUT2 VLO1 VRF2 VSS nmos4
M1 VOUT2 VLO2 VRF1 VSS nmos4
R3 VSS VOUT2
R2 VSS VOUT1
.ends ag_496
.end
