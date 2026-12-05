# 问题清单（project-integration）

记录测试和复现中发现的错误、报错和已知问题，方便之后按编号要求修改代码。

**用法**
- 要改某一项时，直接说编号，例如"修 I-01"。
- 新问题照文末模板追加，编号顺延，不重复使用。
- 修好后把状态改成"已修复"，写上修复日期和改了哪些文件，不要删条目。

**状态**：`待处理` / `待讨论`（需要和组员商量）/ `已修复` / `不修`（写明原因）

**总览**

| 编号 | 问题 | 位置 | 严重程度 | 状态 |
|---|---|---|---|---|
| I-01 | 重复端口标签离端点超过 1 格，SVG 验收误判断路 | Ye 的渲染器 / acceptance | 中 | 已修复 |
| I-02 | ag-734 初始布局有短路 | agents/place + 替身布线器 | 中 | 不修（暂缓，交给 Claude L1） |
| I-03 | matplotlib 替身渲染器的 SVG 验收程序读不了 | agents/loop/mocks | 低 | 不修 |
| I-04 | check_text_clearance 在 ag-1170 上断言失败 | scripts/pipeline/check_text_clearance.py | 低 | 已修复 |
| I-05 | fetch_originals 不支持 --help | scripts/datasets/fetch_originals.py | 低 | 已修复 |
| I-06 | deliver_schematic 只接受绝对路径 | scripts/delivery/deliver_schematic.py | 低 | 已修复 |
| I-07 | ag-142 交付流程 SVG 验收不通过 | 替身布线器 / 端口文字放置 | 中 | 不修（暂缓，交给 Claude L1） |
| I-08 | 重跑 integration_ir 会改动已提交的结果文件 | scripts/pipeline/integration_ir_half.py | 低 | 已修复（project-integration） |
| I-09 | Ye 的成员测试读 `$TEAM_CODE/data/subsets`，对 project-integration 会跳过 | members/Yeyaohui11 测试 | 低 | 已修复 |
| I-10 | L1 Claude 结果每次运行不同 | scripts/pipeline/check_l1_claude.py | 说明 | 已处理（汇报方法） |

---

## I-01 重复端口标签离端点超过 1 格，SVG 验收误判断路

- **状态**：已修复（2026-12-04）
- **发现日期**：2026-12-04
- **涉及电路**：ag-88（VB1）、ag-389（VCLK1）、ag-1038（VLATCH2）。Alessio 原始结果和两次复现都失败，失败方式完全一样。
- **现象**：IR 层通过，SVG 层不通过。以 ag-88 为例：
  ```
  IR PASS: 8/8 nets match exactly; SVG FAIL, 7/8 nets; 3 error(s), 6 warning(s).
  - [svg] label_detached [render]: port--VB1--1: the port's text 'VB1' is more than 1 grid from its anchor
  - [svg] label_detached [render]: port--VB1--2: the port's text 'VB1' is more than 1 grid from its anchor
  - [svg] open [render]: net 'VB1' is drawn as 3 separate pieces
  ```
- **原因**：一个网络在几个引脚处用同名端口标签连接，没有画连线。Ye 的正式渲染器（`SchemdrawEnv(formal_svg=True)`）画重复标签时，文字离圆点超过 1 格。验收规则要求文字离锚点在 1 格以内，读回时文字挂不上端点，于是把网络判成断开（open）。
- **影响**：电路图本身正确（IR 层 60/60 通过，人工看图连接也对），只是自动验收误报。Claude 动手之前的放置结果就已经这样失败，和 L1 无关。
- **可选改法**：
  1. 改渲染器：让重复端口标签的文字放在锚点 1 格以内（`members/Yeyaohui11/routing-schemdraw/circuitviz/`，成员文件夹只读，需要 Ye 改或复制到 project 后改）。
  2. 改验收：放宽 `acceptance` 中 label_detached 的距离阈值，或改成按最近锚点归属文字。
- **证据**：`results/runs/verify_l1_claude_runs/run2/ag-88/acceptance.json`，`drawing.svg`；放置阶段：`results/runs/verify_l1_claude_runs/placed/`。
- **真正原因（复查后）**：不是距离阈值问题，是文字和端口**配错了对**。`circuitviz/quality.py` 的 `labels()` 按 `(net, x, y)` 排序依次给端口放文字；`circuitviz/formal_svg.py` 的 `render_svg()` 却按 `layout.ports` 原顺序取文字。同一网络有多个端口且原顺序不是这个排序时，端口 A 拿到了给端口 B 放的文字，文字自然离 A 很远。
- **修复记录**：2026-12-04。新增 `agents/ye_render.py`：继承 Ye 的 `SchemdrawEnv`，只在 `render()` 前把端口按 `(net, x, y)` 排好序再交给 Ye 的代码（不改连接关系，不改输入）。Ye 的文件夹一个字没动。`scripts/delivery/deliver_schematic.py`、`scripts/pipeline/verify_l1_claude_runs.py` 改用这个包装。验证：ag-88 / ag-389 / ag-1038 的 run2 布局 SVG 层由 FAIL 变 PASS；新测试 `tests/test_ye_render.py`。以后 Ye 如果在 `render_svg` 里按同样顺序遍历端口（一行改动），这个包装就可以删掉。

## I-02 ag-734 初始布局有短路

- **状态**：不修（暂缓，2026-12-04 决定）：这类布局问题交给 Claude 的 L1 去改，暂时不改代码；需要时再按下面的方案 1 或 2 处理。
- **发现日期**：2026-12-04
- **现象**：ag-734 的放置结果（L1 之前）IR 层不通过，有两个本该分开的网络连在一起。
- **影响**：三次 Claude L1 都把短路修好了，最终图正确。但纯代码流程或 L1 失败时，这个错误会直接留在最终图里。
- **建议**：查 `agents/place` 为什么会产生重叠或接触，放置阶段应保证不短路。
- **证据**：`results/runs/verify_l1_claude_runs/placed/ag-734.svg`。
- **原因（2026-12-04 查明）**：器件本身没有重叠，短路发生在**布线**这一步。替身布线器报告：`short (net15, net24) at (32, 4): a wire of net24 runs over the pin M7.S of net15`。net24 要从 M4.D (8,2) / R1.P (8,4) 连到 M6.G (37,6)，布线器选了一条沿 y=4 的水平线 (8,4)→(37,4)，正好压在 M7 的 S 引脚 (32,4) 上。
  两个因素叠加：(1) 放置把第一排（y=0，下引脚在 y=2）和第二排（y=6，上引脚在 y=4）排得只差 6 格，两排之间只剩 y=3 一条空走线道，还要给很多网络共用；(2) 替身布线器 `MockEnv._best_path` 是"在候选路径里挑代价最小的"，压过别的网络的引脚只是代价高，并不禁止，在 DETOUR 范围内找不到干净路径时，它会接受这条有短路的路径，而不是报布线失败。
- **已有的兜底**：`deliver_schematic.py --recover-congestion`（Ye 的 `congestion_recovery`：把器件间距放大，必要时用网络标签代替走不通的连线）能交付 ag-734：普通流程 IR fail，兜底 IR pass / SVG pass。实测这次只把间距放大 2 倍就够了，没有用到标签（`labels: 0`），20 个交叉。
- **改法方案**（待定）：
  1. 推荐，改动最小：交付脚本默认开启 `--recover-congestion`（只在普通流程两层验收都失败时才启用，结果仍要两层都通过才交付），加 `--no-recover-congestion` 关掉。
  2. 治本，改动大：布线器把别的网络的引脚当成禁区，找不到干净路径就报失败；`agents/place` 按两排之间要穿过的网络数留走线道。会改变所有电路的布局，需要重跑全部结果。
- **不修的后果**（暂缓期间要注意）：
  - 交付有两层验收把关，**不会交出错误的图**，后果是这个电路"交不出图"（`delivered_from=none`，manifest 写明原因）。
  - 默认的 Claude 模式下，能否交付取决于 Claude L1 这次有没有把问题改掉（ag-734 三次复现都改好了，ag-142 三次都通过，但结果每次不同，见 I-10）；模型调用失败时退回基础版，基础版过不了验收，交不出图。
  - `--optimize`（纯代码 agent）和 `--no-optimize` 下这类电路直接交不出图。
  - 不经最终验收的图（`check_l1.py` 纯代码结果、组会页面）会带着这个问题画出来：I-02 是一条把两个网络连在一起的线；I-07 是 VOUT2 的文字跑到 net37 那根线的另一侧，看图的人可能以为它标的是 net37。
  - 批量交付时这类电路计为失败，拉低成功率；需要时手动加 `--recover-congestion`。
  - 受影响范围：I-02 已知 ag-734、ag-983（正式布线器布完仍有短路）；I-07 已知 ag-142，其他电路未统计。
- **以后若要改，方案 1 的影响**（默认开启 `--recover-congestion`）：
  - 好处：这类电路不用 Claude 也能交付；不再依赖 L1 碰运气；不用记着加参数；兜底结果同样要两层验收都通过；原本能交付的电路完全不受影响（只在 final / last_ok / baseline 都失败后才启动）。
  - 代价：兜底从放置结果重新开始，Claude 的 L1/L2 改进会被丢掉（ag-734：兜底 20 个交叉，Claude 能降到 9 个，两个数出自不同指标模块，只能粗比）；间距放大，图约为原来 4 倍面积、更稀疏；只在失败时多花约 1～2 秒；manifest 会出现 `delivered_from=label_recovery`，报告里要单独统计；Ye 把这个功能标为"实验性"，默认开启前最好在组会上说一声。改动只涉及 `deliver_schematic.py` 和 `batch_schematics.py` 的参数默认值。

## I-03 matplotlib 替身渲染器的 SVG 验收程序读不了

- **状态**：不修（2026-12-04 决定）：组会页面的图不需要做 SVG 验收；要验收的仿真结果和交付图都用 Ye 的正式渲染器画（`deliver_schematic.py`、`verify_l1_claude_runs.py` 默认就是），能被验收程序读。
- **现象**：用 `MockEnv` 画的 SVG 交给 `verify_layout` 时，SVG 层结果为 `svg_unsupported` / `unverifiable`。
- **原因**：matplotlib 输出的 SVG 用 pt 单位，不在验收程序能读的格式范围内。
- **影响**：组会页面（l1_claude_proto20.html）上的图无法直接做 SVG 层验收，只能换 Ye 的正式渲染器重画后再检查。
- **建议**：最终交付统一用正式渲染器；替身渲染器只用于调试预览。

## I-04 check_text_clearance 在 ag-1170 上断言失败

- **状态**：已修复（2026-12-04）
- **位置**：`scripts/pipeline/check_text_clearance.py:109`
  ```python
  assert len(after) == len(text_clashes(n, layout)), cid      # the metric counts the same
  ```
- **现象**：运行到 ag-1170 时报 `AssertionError: ag-1170`。
- **含义**：脚本自己算的文字冲突数和指标模块算的不一致，两边的统计口径有差异。
- **建议**：打印 `after` 和 `text_clashes(...)` 的差集，找出哪一种文字冲突被漏算或多算。
- **原因（2026-12-04 查明）**：不是两边规则不同，是**浮点数舍入**。这个断言比较两个数：脚本从 matplotlib 实际画出来的图里量出的文字冲突数（2 个），和指标模块 `text_clashes` 按代码计划的文字框算出的冲突数（0 个）。差别全在 C1、C2 两个器件名：计划的文字框下边是 `y=2.3`，画出来经过坐标变换再换回来变成 `2.299999999999997`。文字要离连接点圆点至少 `CLEAR=0.15`，圆点上边正好在 `2.15`，2.3−0.15 恰好"压线"：计划值算不冲突，画出来的值差了 3e-15 就算冲突。实际图上看不出任何区别。
- **第二种情况（修复时发现）**：原来断言在 ag-1170 就停了，后面的 ag-146 也对不上，原因不同：字母 "X" 实际画出来比 `text_size` 估计的宽约 0.008 格，离竖线只剩 0.149 格（规则 0.15），图上算冲突、指标不算。
- **修复记录**：2026-12-04，只改脚本，不改指标模块：`check_text_clearance.py` 新增 `MEASURE_TOL = 0.01` 格（grid=10 时 0.1 像素），`clashes()` 把从图上量出的文字框四边各收 0.01 再判断，差不到 0.01 的"擦边"不算冲突。验证：189 个电路图上冲突数和 `text_clashes` 全部一致，脚本完整跑通；剩下 16 个电路的冲突是真冲突，两边一致。

## I-05 fetch_originals 不支持 --help

- **状态**：已修复（2026-12-04）
- **位置**：`scripts/datasets/fetch_originals.py:467` 起，直接读 `sys.argv`。
- **现象**：运行 `--help` 会把它当成数据集目录：
  ```
  FileNotFoundError: [Errno 2] No such file or directory: '.../--help/index.json'
  ```
- **建议**：改用 argparse，或至少处理 `-h/--help`。
- **修复记录**：2026-12-04，改用 argparse（`main()`），`--help` 显示用法，不带参数时报 "the following arguments are required: datasets"，调用方式不变。

## I-06 deliver_schematic 只接受绝对路径

- **状态**：已修复（2026-12-04）
- **位置**：`scripts/delivery/deliver_schematic.py`
- **现象**：传相对路径的 SPICE 文件会出错，必须传绝对路径。
- **建议**：入口处加 `Path(arg).resolve()`。
- **修复记录**：2026-12-04，`main()` 解析参数后把 SPICE 路径和 `--out` 都 `resolve()`。注意：修之前用当前代码从项目目录和上一级目录分别传相对路径都没能复现报错（可能已被重组时的其他改动绕开），这次修改是保险起见。

## I-07 ag-142 交付流程 SVG 验收不通过

- **状态**：不修（暂缓，2026-12-04 决定）：同 I-02，交给 Claude 的 L1 去改，暂时不改代码。原因已查明，见下。
- **发现日期**：2026-12-04，在重组后测试 `deliver_schematic` 时（ag-142 在 `datasets/razavi_cmos96`）。
- **备注**：在 L1 proto20 独立检查里，ag-142 三次运行的 IR 和 SVG 都通过，所以问题可能只出在交付流程的布局（没有 L1）上。修之前先重跑一次，补上报错原文。
- **复现**：`python scripts/delivery/deliver_schematic.py datasets/razavi_cmos96/spice/ag-142.sp --out <空目录> --optimize`（`--no-optimize` 结果相同）：
  ```
  IR PASS: 12/12 nets match exactly; SVG FAIL, 12/12 nets; 2 error(s), 5 warning(s).
  - [svg] label_detached [render]: port--VOUT2: the port's text 'VOUT2' is more than 1 grid from its anchor
  - [svg] missing_port_label [render]: external port 'VOUT2' has no label
  ```
- **原因**：VOUT2 只有一个端口，所以和 I-01 的配对错误无关。端口在 (49,4)，朝右；布线器把 net37 绕到电路最右边，走 (0,3)→(50,3)→(50,6)，这根竖线就在端口右边 1 格。端口文字的候选位置（右、上、下，离圆点 0.45～1.45 格）在 1 格以内的全部碰到这根线或上方 y=3 的横线，左边又是 VOUT2 自己的连线，文字只能被推到竖线外面，离圆点 1.45 格，超过验收的 1 格上限，于是报 label_detached，同时这个端口也就"没有标签"（missing_port_label）。IR 层（连接关系）完全正确。
  L1 proto20 检查里能通过，是因为 Claude 的 L1 改动改变了布局，这根线不再贴着端口走。
- **已有的兜底**：`deliver_schematic.py --recover-congestion` 能交付 ag-142：普通流程 SVG fail，兜底 IR pass / SVG pass（间距放大 2 倍，未用标签，4 个交叉）。
- **改法方案**（待定）：
  1. 推荐：同 I-02 方案 1，默认开启 `--recover-congestion`，一处改动同时解决 I-02 和 I-07。
  2. 治本：布线时把端口外侧放文字的那一小块（约 3×1 格）当成禁区，让别的网络绕开；改在 Ye 的布线器或 `MockEnv`，同样会改变其他电路的布线，需要重跑。
- **不修的后果和方案 1 的影响**：与 I-02 相同，见 I-02 条目。

## I-08 在 project/ 里重跑 integration_ir 会改动已提交的结果文件

- **状态**：已修复（project-integration，2026-12-04）；`project/` 旧布局未改
- **现象**：在 `Final Project/project/`（旧布局）运行 integration_ir 脚本，会覆盖 git 已跟踪的输出文件，造成无意的改动（当时已用 git 恢复）。
- **建议**：脚本输出改到 git 忽略的目录，或加 `--out` 参数。
- **新布局也会出现**：project-integration 的脚本同样写死输出到 `results/runs/integration_ir/`，这个目录不在 `.gitignore` 里，里面已经有结果文件；project-integration 一旦提交，重跑就会改动已提交的文件（目前没出现只是因为整个 project-integration 还没提交）。
- **修复记录**：2026-12-04，`scripts/pipeline/integration_ir_half.py` 加 `--out DIR`，默认值不变（还是 `results/runs/integration_ir/`，要更新正式结果时用）。平时试跑用 `--out results/runs/test_integration_ir`：`.gitignore` 已忽略 `results/runs/test_*`。验证：试跑结果与已提交的 summary.json 逐条一致。

## I-09 Ye 的成员测试对 project-integration 会跳过

- **状态**：已修复（2026-12-04）
- **现象**：Ye 的测试读取 `$TEAM_CODE/data/subsets`。project-integration 重组后数据在 `datasets/subsets`，这些测试被跳过（skip），不是失败。
- **建议**：和 Ye 约定数据路径；或者测试改成依次尝试 `datasets/subsets` 和 `data/subsets`。
- **具体位置**：`members/Yeyaohui11/routing-schemdraw/tests/test_label_repair.py:29`、`tests/test_quality.py:41`，都写死 `<agents 上一级>/data/subsets/proto20/spice`。
- **修复记录**：2026-12-04。成员文件夹按约定只读，所以没改 Ye 的文件，而是把这 3 个依赖数据的测试（ag-734/ag-983 标签修短路、ag-734 参数校验、ag-1006 改进布线与失败回退）复制到 `tests/test_ye_proto20_cases.py`，路径改成 `datasets/subsets`，断言不变。结果：4 个测试全部通过（之前是跳过）。

## I-10 L1 Claude 结果每次运行不同

- **状态**：已处理（2026-12-04）：采用"多次运行报平均和范围，并给出 N 次取最好"的汇报方式
- **现象**：输入完全相同，三次结果的问题数是 80 / 63 / 63，难电路差别较大（ag-734：9 / 8 / 5，ag-983：18 / 18 / 13）。
- **原因**：模型采样有随机性，会话从第一个修改提议开始分岔。L1 是逐步保留的贪心搜索，早期选择决定最终结果，而且 Claude 自己决定什么时候停。
- **建议**：报告结果时同一设置多跑几次，给出平均值和波动范围；或者每个电路跑 N 次取最好的一次。
- **证据**：`results/runs/repro_2026-12-04_l1_claude_proto20*/`，`results/runs/l1_compare_2026-12-04/`。
- **修复记录**：2026-12-04，新增 `scripts/reports/l1_claude_spread.py`（不调用模型）：读几次 `check_l1_claude.py` 的结果，给出每个电路每次的问题数、平均、范围，以及"每个电路取 N 次中最好"的总数，写到 `results/l1_claude_spread.json`。现有 3 次运行：放置后 161，纯代码 L1 90，Claude 平均 68.7（63～80，标准差 9.8），3 次取最好 55。以后报告 Claude L1 结果时引用这组数字，而不是单次运行。

---

## 新问题模板

```markdown
## I-XX 一句话标题

- **状态**：待处理
- **发现日期**：YYYY-MM-DD
- **位置**：文件路径:行号
- **现象**：做了什么操作，看到了什么（报错原文贴在代码块里）
- **原因**：已知就写，未知写"待查"
- **影响**：会导致什么后果，哪些电路或流程受影响
- **建议改法**：
- **证据**：相关输出文件路径
- **修复记录**：（修好后填写日期、改动文件和验证方式）
```
