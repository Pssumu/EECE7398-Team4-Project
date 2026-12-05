# Claude L1 三次结果的独立正确性检查（2026-12-04）

命令：
```
python scripts/pipeline/verify_l1_claude_runs.py alessio=results/runs/l1_claude_proto20 \
  run1=results/runs/repro_2026-12-04_l1_claude_proto20/sessions run2=results/runs/repro_2026-12-04_l1_claude_proto20_run2/sessions
```
每张最终图：按会话里保留的编辑链在同一起点上重放 → export → 用 Yaohui 的正式 Schemdraw 渲染器画 SVG →
正式验收（对 Zhaoting 解析器给出的 0.2 连接真值，IR 层 + SVG 层）。结果在 `verify_l1_claude_runs.json`，
每个电路的 layout.json / drawing.svg / acceptance.json 在 `<run>/<id>/`。

## 结果（60 张 = 3 次 × 20 个电路）
- **IR 层 60/60 通过**：每条网络都和真值精确一致（无短路、断路、多连）。脚本自带的替身 verify 也是 60/60。
- **SVG 层 51/60 通过**；不通过的是 ag-88、ag-389、ag-1038，三次运行完全相同。
  - 原因：这三个电路有一个输入网络（VB1 / VCLK1 / VLATCH2）用"同名端口标签"在多处连接，
    渲染器把标签文字放得离端点超过 1 格（label_detached），SVG 回读时文字挂不上端点，判为断开（open）。
  - Claude 动手之前的放置结果就已经同样失败（`placed/`），所以与 Claude 无关；图在电气上是对的（见 run2/ag-88/drawing.png）。
  - 这是渲染器的标签文字位置和验收规则（≤1 格）之间的不一致，需要和 Yaohui 确认由哪边改。
- 补充：ag-734 的放置结果本身 IR 层不通过（起点有一处两网短路），三次 Claude 都把它修好了。
- 组会页面和对比图里的 PNG 是替身渲染器（matplotlib）画的，它的 SVG 不在 SVG 层支持的格式内，所以 SVG 层用正式渲染器检查；两者画的是同一个 layout。
