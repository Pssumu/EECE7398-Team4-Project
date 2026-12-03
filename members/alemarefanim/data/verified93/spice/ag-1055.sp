* ag-1055: AnalogGenie #1055 - Double-tail dynamic comparator with tail capacitor
* papers / other circuits
* From: H. S. Bindra, C. E. Lokin, A. -J. Annema and B. Nauta, "A 30fJ/comparison dynamic bias comparator," ESSCIRC 2017 - 43rd IEEE European Solid State Circuits Conference, Leuven, Belgium, 2017, pp. 71-74, doi: 10.1109/ESSCIRC.2017.8094528.
* Original netlist (AnalogGenie, made by people): original/ag-1055/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1055/1055.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1055 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VCLK1 VCLK2
M1 net69 VCLK2 VSS VSS nmos4
M6 VOUT1 VCLK2 VSS VSS nmos4
M5 VOUT1 VOUT2 VSS VSS nmos4
M4 VOUT2 VOUT1 VSS VSS nmos4
M3 VOUT2 VCLK2 VSS VSS nmos4
M10 net60 VIN1 net56 VSS nmos4
M9 net63 VIN2 net56 VSS nmos4
M11 net56 VCLK1 net69 net69 nmos4
M14 VOUT1 net60 net68 VDD pmos4
M13 VOUT2 net63 net67 VDD pmos4
M12 net68 VOUT2 VDD VDD pmos4
M0 net67 VOUT1 VDD VDD pmos4
M8 net60 VCLK1 VDD VDD pmos4
M7 net63 VCLK1 VDD VDD pmos4
C0 net69 VSS
.ends ag_1055
.end
