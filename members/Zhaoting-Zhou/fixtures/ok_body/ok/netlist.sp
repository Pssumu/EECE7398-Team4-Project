NMOS source follower, body tied to source (shared fixture; hand-written truth)
.subckt ok_body IN OUT VDD VSS
XM1 VDD IN OUT OUT sky130_fd_pr__nfet_01v8 l=0.15 w=1
I1 OUT VSS 100u
.ends
.end
