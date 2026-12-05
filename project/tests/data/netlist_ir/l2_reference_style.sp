* Small feedback/cascode example inspired by a reference schematic.
* This fixture is an explicit test netlist, not a claim about the image's source circuit.
.model nmos nmos
.model pmos pmos
.subckt reference VDD Vin Vout G P
M1 P Vin 0 0 nmos
M2 Vout G P 0 nmos
M3 G P VDD VDD pmos
I1 G 0 DC 1u
I2 VDD Vout DC 1u
.ends reference
