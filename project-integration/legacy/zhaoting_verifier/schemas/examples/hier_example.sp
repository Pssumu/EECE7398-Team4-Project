hand-written v0.2 example: one user subckt, sky130 MOS/BJT, .global, F + sense source
.global VDD
.subckt amp IN OUT VSS
XM1 OUT IN VSS VSS sky130_fd_pr__nfet_01v8 l=0.15 w=1 nf=1 m=2
R1 VDD n1 10kΩ
R2 n1 OUT 1k
.ends amp
.subckt dut VSS IN OUT
X1 IN mid VSS amp
X2 mid OUT VSS amp
XQ1 VSS VSS mid sky130_fd_pr__pnp_05v5_W0p68L0p68 m=1
V__icm_sense_1 OUT s1 0
F1 s1 VSS V__icm_sense_1 2
.ends dut
