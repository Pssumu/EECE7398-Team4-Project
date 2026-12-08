* i2n-1889: Image2Net #1889 - PMOS-input two-stage amplifier with enable switch
* Image2Net (papers / web)
* Original netlist (Image2Net, made by people): original/i2n-1889/netlist.json
*   https://raw.githubusercontent.com/LAD021/ci2n_datasets/2ffd41b2255726eb1be215fa7ba1d9808c80c808/validation/golden/049.json
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* The source has no port list, so this netlist is flat (no .subckt).
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
M0 net6 net2 AGND AGND nmos4
M1 net1 net5 AGND AGND nmos4
M2 net5 net5 AGND AGND nmos4
M3 net2 net2 AGND AGND nmos4
I0 AVDD net3
R0 VOUT AGND
M4 net1 net1 AVDD AVDD pmos4
M5 net6 net1 AVDD AVDD pmos4
M6 VOUT net6 AVDD AVDD pmos4
M7 net4 enb net3 net3 pmos4
M8 net5 vp net4 net4 pmos4
M9 net2 vn net4 net4 pmos4
.end
