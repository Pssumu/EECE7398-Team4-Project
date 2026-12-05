# 项目实现说明与剩余工作（2026-12-03）

本文给 Yaohui、Zhaoting 和组员阅读，说明当前共享项目如何从网表生成并验收原理图、这次补了什么、怎样复现，以及哪些工作尚未完成。这里的测试数字是仓库开发样本上的结果，不是独立留出集成绩。

**后续更新：** `tapx4d26wf` 已可通过实验性标签回退完成两层验收；原有默认布线仍失败。使用方式、成本和限制见[复杂电路布线优化说明](复杂电路布线优化_CN.md)。

**模型流程更新：** 正式交付现在默认运行模型 L1/L2，并保存阶段 JSON；旧版文中关于默认模式和一轮优化的叙述以[模型对接与验证说明](模型对接与验证_CN.md)为准。运行可能发送电路信息并消耗模型账户额度；使用 `--no-optimize` 可复现基线模式。

## 1. 输入到交付图的流程

```text
SPICE 文件
  → netlist_ir 解析：得到 0.2 网表真值
  → adapter：转换成 agents 的 Netlist
  → 结构分析与初始布局
  → Yaohui 的候选布线器（可选运行一轮 L1/L2）
  → 合并同网重复线段，得到导出 Layout
  → Schemdraw 生成 SVG
  → acceptance 分别检查 Layout 和实际 SVG
  → 两层都 pass：允许交付；否则尝试较早候选或返回 none
```

真值始终是解析器产生的 **0.2 网表**，不以渲染器在 SVG 中写的网络名或 ID 自证连接。最终验收的实现分别在 [`acceptance/convert.py`](../acceptance/convert.py)、[`acceptance/core.py`](../acceptance/core.py) 和 [`acceptance/svg.py`](../acceptance/svg.py)。当前 Schemdraw 适配器位于 `../members/Yeyaohui11/routing-schemdraw/circuitviz/`，还没有替换团队默认渲染器。

## 2. 布线和 Schemdraw 如何对接

1. [`agents/pipeline.py`](../agents/pipeline.py) 的 `run_from_spice` 调用解析器和适配器，传递 `Netlist / Structure / Layout`；`SchemdrawEnv.route` 产生候选线路，优先保留原路由，只有经过原有门控的候选才会替换它。
2. [`agents/junctions.py`](../agents/junctions.py) 提供共同连接点规则：T 接、可见引脚落在线中段、同网四通需要点；不同网的无点十字不相连。SVG 层会独立读取**实际画出的点**，不能只信这个函数。
3. `formal_svg=True` 使用 Schemdraw 器件符号，并输出共享 SVG 约定的网格、可读 ID、`data-kind`、引脚、导线、端口、标签和电源条。两端器件明确使用方向角与长度，使端点落到目标引脚。
4. MOS 的显示采用当前共享项目的 B + M1：可以省略的默认电源轨体端仍需验证，其他体端要画出来。旧的“所有体端都画出”严格模式仍保留，用于需要这一约束的实验。
5. `run_from_spice(..., picture='drawing.svg')` 在没有另传 SVG 时，会检查它**刚生成的 SVG**；生成图片不等于验收通过，必须读取 `ir_status` 和 `svg_status`。

生成图及其真值、布局和验收报告保存在 `../members/Yeyaohui11/routing-schemdraw/figures/formal-integration/`。例如 ag-1605 为 IR 13/13、SVG 13/13，仍有 4 条电源轨悬空端警告。

## 3. 本次修复的两个验收边界问题

### 3.1 标签引线碰到另一网络的引脚中段

原来的 SVG 检查只比较引脚的外端点；如果标签引线碰到别的网络的引脚线中间，可能漏报。

现在 [`acceptance/svg.py`](../acceptance/svg.py) 在读取每条实际可见引脚时保留整段线的端点，统一换算到网格坐标；检查标签引线时，将它与其他电气连接组的完整引脚线段做接触判断。碰到其他网络时报告 `leader_touches_net`；同一连接组不因自己的引脚而误报。回归测试用实际 SVG 构造“只碰中段”的反例，并核对错误确实被检出。当前按线的中心线判断相交，线宽造成的近距离视觉接触尚未作为独立净空检查完成。

### 3.2 多个 R/C/L 连续反向绘制

电阻、电容、电感两端可互换，MOS 等极性引脚不能互换。原方法逐个根据邻居判断方向，整串电阻同时反向时可能误判开路或短路。

现在 [`acceptance/compare.py`](../acceptance/compare.py) 先使用原来的快速局部判断；若它不能解释完整的引脚分组，再尝试精确的全局图匹配：

- 器件身份固定，只允许同一个 R/C/L 的两端互换；MOS、BJT 等极性引脚保持原名。
- 已知网名标签要与所匹配的真值网一致，不能通过交换消除真实标签错误。
- 只有找到完整匹配才采用新的引脚读取；找不到匹配继续报告原有差异，真实短路不会因搜索而自动通过。
- 搜索设有 **300 个图节点、10,000 次可行性检查**上限；超出时回退到原有保守判断。较大或高度对称但正确的电路仍可能被误拒收，需要继续改进，不能把它描述为对任意规模都已解决。

对应测试：[`tests/test_remaining_acceptance.py`](../tests/test_remaining_acceptance.py)，包括连续反向电阻、真实短路、MOS 引脚互换和标签引线碰到外网引脚中段。

## 4. 候选图选择和失败回退

[`acceptance/delivery.py`](../acceptance/delivery.py) 新增 `deliver_verified(truth, netlist, candidates, env, out_dir)`。调用者按真实来源提供 `final`、`last_ok`、`baseline` 候选，函数依次：

1. 对候选执行同网重叠线合并，先检查导出布局。
2. 布局通过后，用该布局生成临时 SVG，再对这张 SVG 执行验收。
3. 两层都 `pass` 时，保存 `drawing.svg`、对应 `layout.json`、`truth.json` 和报告，记录 `delivered_from`。
4. 失败、无法验证或绘图报错时保留该次报告／原因，删除临时图并继续尝试下一候选；都失败则 `delivered_from=none`，不留下可误认为成功的 `drawing.svg`。

[`scripts/delivery/deliver_schematic.py`](../scripts/delivery/deliver_schematic.py) 是单题入口。默认使用模型 L1/L2；`--optimize` 使用多轮受限的规则代理，`--no-optimize` 使用基线。`last_ok` 仅来自通过阶段门控与正式验收的 L1 结果；完整模式、回退和阶段记录见[模型对接与验证说明](模型对接与验证_CN.md)。

## 5. 批处理、manifest 和分母

[`scripts/delivery/batch_schematics.py`](../scripts/delivery/batch_schematics.py) 每题启动一个独立子进程，逐题超时或失败后继续下一题；输入支持 `.sp`、`.spi`、`.cir`，不接受同名文件干扰输出。输出目录必须是新建或空目录，避免覆盖已有工作。

- `manifest.csv`：输入文件、状态、`delivered_from`、两层状态、实际图片路径、匹配网数、警告数、耗时和失败原因。
- 每题的 `delivery.json` 和 `attempt-*.json`：候选来源、各层结果和错误；超时会清理未完成图片并记录 `none`。
- `summary.json`：输入总数、交付数、交付率、双层验收率及失败数；这里的双层验收率以**全部输入**为分母。由于工具只保留通过验收的图，尚未单独统计“曾经生成但没通过”的生成率，也没有统计正式的人类评分或独立测试结果。

## 6. 本机运行

在仓库的 `project/` 目录，Python 3.11+，安装本项目依赖以及 Yaohui 原型的 Schemdraw 依赖：

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install -r ../members/Yeyaohui11/routing-schemdraw/requirements-integration.txt
python -m pip install pytest
python -m pytest tests
```

单个真实样本（输出会写在新建的临时目录中）：

```bash
RUN_DIR="$(mktemp -d)/ag-1605"
python scripts/delivery/deliver_schematic.py tests/data/netlist_ir/samples/ag-1605.spi --out "$RUN_DIR" --optimize
cat "$RUN_DIR/delivery.json"
```

12 个仓库开发样本：

```bash
BATCH_DIR="$(mktemp -d)/team4-batch"
python scripts/delivery/batch_schematics.py tests/data/netlist_ir/samples --out "$BATCH_DIR" --timeout 45 --no-optimize
cat "$BATCH_DIR/summary.json"
```

批处理中有失败题目时命令返回非零，但所有题目的状态仍写入 manifest；支持范围外输入并不是成功图。

## 7. 实测和仍未完成的事

- 本次共享项目测试 **443 项通过**；Yaohui 原型测试 **35 项通过**。另外逐一重新读取 12 个批处理结果：8 个交付图的布局和 SVG 均再次通过检查，4 个失败目录均没有成功图。
- 12 个已有开发样本：普通流程 8 个图两层通过；显式开启实验性拥塞回退后为 9 个，包括原本有异网冲突的 `tapx4d26wf`。另 3 个因四端 BJT、JFET、CCCS 不在 v1 支持范围而明确拒绝。这不是独立测试集。
- ag-1605 的受限 L1/L2 烟测未接受编辑，不能用它声称优化提升。需要更大规模的同口径比较、运行时间与人工可读性评价。
- 复杂电路路由尚未完全解决。`tapx4d26wf` 的回退图虽然通过当前双层验收，但需要较多网络标签、图幅很宽，仍需人工评估，暂未设为默认方案。
- 两人仍需共同复核共享样例、SVG 白名单、字体、容差、标签规则并决定冻结 IR / 报告版本。当前 SVG 接受的元素和样式有白名单，超出会报 `unverifiable`。
- 尚需组员收集并锁定独立来源测试集、完成从原图学习规则的留出实验、人工 A/B 打分和最终报告。当前批处理不代替这些工作，也尚未统计正式生成率、回退率或阶段配对覆盖率。
