* ag-413: AnalogGenie #413 - Two cross-coupled tuned NMOS stages (LC oscillator)
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 622
* Original netlist (AnalogGenie, made by people): original/ag-413/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/413/413.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_413 VDD VSS VOUT1
M1 VOUT1 net32 VSS VSS nmos4
M0 net32 VOUT1 VSS VSS nmos4
R1 VDD VOUT1
R0 VDD net32
C1 VDD VOUT1
C0 VDD net32
L1 VDD VOUT1
L0 VDD net32
.ends ag_413
.end
