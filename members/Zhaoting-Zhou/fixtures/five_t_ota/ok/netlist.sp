5-transistor OTA (shared fixture; hand-written truth, parser support for .subckt/XM pending)
.subckt five_t_ota INP INN VOUT BIAS VDD VSS
XM1 N1 INP TAIL VSS sky130_fd_pr__nfet_01v8 l=1 w=10
XM2 VOUT INN TAIL VSS sky130_fd_pr__nfet_01v8 l=1 w=10
XM3 N1 N1 VDD VDD sky130_fd_pr__pfet_01v8 l=1 w=10
XM4 VOUT N1 VDD VDD sky130_fd_pr__pfet_01v8 l=1 w=10
XM5 TAIL BIAS VSS VSS sky130_fd_pr__nfet_01v8 l=1 w=10
.ends
.end
