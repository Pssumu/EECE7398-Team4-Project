# 改动日志：按 SHARED_WORK_CN.md 顺序完成剩余工作（2026-12-03）

- 执行：Claude（Claude Code），按 Zhaoting 的要求进行。
- 依据：`members/Zhaoting-Zhou/notes/SHARED_WORK_CN.md` 第 1–5 项的“决定”和“落地要改的点”。
- 范围：所有代码改动都在 `project/` 里；**没有改** `members/alemarefanim/`（Alessio 的原件），也没有改 `members/` 下其他人的文件。共用样例 `members/Zhaoting-Zhou/fixtures/` 只读不改。
- 需要 Yaohui 确认的部分（第 2 项剩余条目、第 3 项 layout 复核、第 5 项确认）Zhaoting 已通知他，这里不做。
- 每条记录：做了什么、为什么、动了哪些文件、怎么验证的。

---

## 0. 准备

- `git pull`：已是最新（`a18792c`）。
- 基线：`project/` 原有测试 108 个全部通过（Python 3.14 临时虚拟环境，装了 `requirements.txt` 里的包）。

## 1. 把 Zhaoting 的 0.2 工具链复制进 project（第 1 项的前提）

- 为什么：第 1 项决定 4 “连接真值用 0.2”，Alessio 更新点 1 要求最终验证对照 0.2；这些代码原来只在 `members/Zhaoting-Zhou/code/`，公共流程用不到。
- 做法：复制（不是移动），原件留在 Zhaoting 文件夹。
  - `code/parser/core.py` → `project/netlist_ir/parser.py`；`code/parser/roles.py` → `project/netlist_ir/roles.py`
  - `code/ir/check.py` → `project/netlist_ir/check.py`；`code/schemas/netlist.schema.json` → `project/netlist_ir/schema/`
  - `code/verify/*.py` → `project/acceptance/`（最终验收用的验证器，报告 0.2）
  - `code/docs/{ir_schema,netlist_dialects,verifier}.md` → `project/docs/contracts/`
  - `code/tests/data/*`、`code/schemas/examples/` → `project/tests/data/netlist_ir/`
- 包名：`netlist_ir`（避免和标准库、`agents.verify` 撞名），`acceptance`（最终验收，和 Alessio 的 `agents/verify` 区分：后者继续给反馈循环和布线门槛用，第 5 项决定 8）。

## 2. 解析器扩展到 v1 能力矩阵（第 1 项决定 1；第 4 项前半段的前提）

- 文件：`project/netlist_ir/parser.py`（重写结构，保留原有规则）。
- 新支持：`.subckt/.ends`（名字要对上，不许嵌套）、`.global`、`.model`（D/NJF/PJF/NMOS/PMOS/NPN/PNP）、`X` 实例展平（层次 id `X1.R1`，局部网 `X1.n1`，端口按绑定）、sky130 `XM`（nfet/pfet → 四端 MOS）和 `XQ`（pnp 三端、npn 四端）、`M`、`Q`、`D`、`J`、`F`（控制源同作用域，0 V 时标 `current_sense`）、顶层自动识别（`top=` 可手动指定）、未用子电路 / 递归 / 未定义子电路报错、写出的顶层网名和生成的局部网名撞车报错、`m=` → `multiplicity`。
- 原有规则保留：标题行、注释、续行、`.end` 之后不许有内容、名字只差大小写报错、`0` 和 `gnd` 同时出现报错、`.` 保留给层次 id。
- **两处行为变化（需要 Zhaoting 确认）**：
  1. R/C/L 没写数值：原来报错，现在写 `{"raw": "", "number": null}` 并给警告 `value_missing`。理由：数值不影响连接；项目里 189 个数据集网表全部没有数值，按原规则一个都读不了。
  2. 顶层端口没接任何器件（`tapx4d26wf` 的 `c2b`）：从 `ports` 里去掉并给警告 `unused_port`（0.2 里网必须至少有一个引脚，没法放进 `nets`）。方言文档 §4 预期 12 个样本都能读。
- **一处实现选择（需要 Zhaoting 确认，对应方言文档 §5 待定第 3 条）**：`M`、`Q` 行现在支持（v1 器件范围里有四端 MOS 和三端 BJT，项目数据集全用 `M`/`Q` 行）；极性先看 `.model`，没有就按模型名（`nmos/nfet/nch`、`pmos/pfet/pch`、`npn`、`pnp`），都不是就写 `unknown`（由适配器拒收）。`E/G/H` 等仍然拒收。二极管没有 `.model` 时照收，给警告 `model_not_defined`。
- 数值改用十的幂计算，`100u` 精确等于 `1e-4`（原来是 `9.999999999999999e-05`，和样例手写值不一致）。
- 验证：
  - `hier_example.sp` 解析结果和手工展平的 `hier_example.netlist.json` 完全相同。
  - 共用样例 `five_t_ota/ok/netlist.sp`、`ok_body/ok/netlist.sp` 解析结果和手写的 `netlist.json` 完全相同（第 3 项决定 2 “之后用解析器重新生成 0.2”：现在可以了，结果一致，所以样例文件不用改）。
  - 12 个 Analog Canvas 样本全部能读，`check` 无问题。
  - 项目 189 个数据集网表全部能读，`check` 无问题。

## 3. 0.2 检查器补两条（第 1 项审阅记录“我们自己的 0.2 校验器也要补”）

- 文件：`project/netlist_ir/check.py`
- R6：`gnd_is_0` 为假时，`0` 和 `gnd` 同时出现报错。
- R8：CCCS 的 `control` 必须和 CCCS 在同一层次前缀下。
- schema 路径改为包内的 `netlist_ir/schema/`。

## 4. 适配器 0.2 → `agents/ir.py` 的 `Netlist`（Z2；第 1 项决定 1、3、4）

- 新文件：`project/netlist_ir/adapter.py`（`to_netlist`、`AdapterError`）。
- 规则：只给下游用，验证不对照它；先跑 `check`；四端 BJT（`bjt_substrate`）、JFET / CCCS（`unsupported_type`）、未知极性（`unknown_polarity`）整题拒收，逐个报器件 id、源行号、子电路名和缺的能力；`supply_nets/ground_nets` 只取解析器 role 提示（`supply` / `ground`），网一对一照抄、不合并；层次信息从层次 id 重建（0.2 不存实例端口绑定，所以 `Instance.ports` 为空）。
- 验证：两个共用样例的适配结果和手写 `netlist.ir.json` **完全相同**；12 个样本里 9 个通过，3 个按规则拒收（ar-3999 四端 npn、i2n-1040 JFET、i2n-236 CCCS）；项目 189 个数据集网表全部通过。

## 5. Alessio 更新点 2、3、4：`agents/spice.py`（旧读入器，留给数据集脚本）

- 更新点 2：去掉“子电路内局部 `vdd/vss` 按名字并到顶层”。现在只有端口绑定、`0`、`.global` 跨作用域。
- 更新点 3：未定义子电路报错，不再当黑盒（只有 `flatten=False` 主动要求时才保留 SUBCKT）。
- 更新点 4：BJT 第 4 个节点（衬底）报错，不再塞进 `params["substrate"]`。
- 文件头注释写明：正式流程不再用这里的展平结果（更新点 1，见第 9 节 `run_from_spice`）。
- 测试改动（旧行为是故意去掉的）：`tests/test_parser.py` 黑盒测试改为期望报错，新增“局部 vss 不并到顶层 / `.global` 才跨作用域”测试；`tests/test_gallery_adapter.py` 衬底和黑盒两行改为期望报错。

## 6. Alessio 更新点 5：`agents/ir.py` 的 `load_json` 严格校验

- `load_json` 要求 `schema_version` 存在且等于 `0.1`；`_decode` 按类型提示逐字段检查（字符串 / 整数（不接受 true/false）/ 列表 / 对象 / 枚举值 / 坐标 `[x, y]` 长度必须为 2 / 缺字段 / 多字段），出错抛 `IRFormatError`（`ValueError` 子类）并给出字段路径，例如 `$.wires[0].points[1]: expected 2 values`。

## 7. 共用连接点函数（第 2 项决定 1 = B）

- 新文件：`project/agents/junctions.py`（`junctions(n, layout)`）。按 Yaohui 的 `_junctions` 写：同一网在一点 ≥3 个分支画点（导线穿过算 2，线端算 1，可见引脚算 1），导线和电源条都算。体端是否可见按 `show_body`。
- Yaohui 的 `_junctions` 改为调用它，是 Yaohui 那边的事（第 2 项落地要改的点），这里没动他的文件。

## 8. Alessio 更新点 6、8 和第 2 项 T 接：`agents/verify/extract.py`、`match.py`，`place/initial.py`，`rubric/structure_lite.py`

- T 接要点：引脚或线端落在另一根线（或电源条）**中段**，只有该点有连接点（共用函数算出）才相连。没点且两边是不同网：不相连，但仍按“短路（T 接无点）”报出，保证门槛不比以前松；每对网只报一次，已作为短路报过的不重复。端口和标签可以贴在导线中段；共线重叠的导线照旧算一根（重叠由最终验收报）。
- 更新点 6：端口、标签必须碰到导线、电源条或可见引脚，悬空的报 `open`（只靠名字不再算接通）；网表的外部端口必须在图上写出来（端口、标签或电源条），除非它只连着隐藏的体端，否则报 `missing`。
- 更新点 8（体端 B + M1）：
  - `extract.py` 新增 `hidden_bodies()`：没画的体端按默认电源轨补回（NMOS→唯一的地网，PMOS→唯一的电源网，取自 `ground_nets/supply_nets`，即 role 提示）；体端不在默认轨上、或地网 / 电源网不止一条（M1）、或一条都没有时，报 `open`（必须画出）。补回的体端进入读回的网表，参与比较。
  - `match.py`：`typed_match` / `typed_graph` 默认 `bulk=True`，体端参与比较。
  - `place/initial.py`：`show_body` 加 M1（默认轨不是正好一条时全部画出）。
  - `rubric/structure_lite.py` 的 `rails()`：只用 `supply_nets/ground_nets`，不再按名字猜（名字猜测只留在旧读入器 `spice.py` 里填这两个列表）。
- `DrawingReport.counts()` 支持新类型计数。
- 影响核对（proto20 的 20 个电路，旧读入器 + 摆放 + MockEnv 布线，改前改后各跑一次）：17/20 exact、20/20 ok，改前改后相同；只有 ag-983 短路数 2 → 3（一个“引脚落在别的网导线中段”的 T 接，原来并在一个大短路里，现在单独报）。
- 图库检查（`tests/test_loop.py` 对 189 个图库画法布线再验证）：新规则下 13 个图库画法不通过，全部是图库数据问题（见第 9 节）。

## 9. Alessio 更新点 7：图库数据和原始网表不一致

- 新文件：`project/data/gallery_known_issues.json`，13 条：
  - 10 个“多出一条地 `0`”：ag-1008、ag-1030、ag-959、ag-978、ag-979、ag-980、ag-983、ag-887、ag-990、ag-1031（核对过：原始网表都没有节点 `0`；数量和 SHARED_WORK 第 1 项“图库里 10 个两条地”一致）。
  - ag-1072：PMOS 体端接 DCout 却没画，且没有电源网。
  - ag-413、ag-1108：端口画在导线外（新发现）。
- `tests/test_loop.py`：清单里的必须不通过、且原因和清单一致；其余必须通过；清单条数必须全部用上。
- 这些评估数据本身没改。用图库做评估的脚本（`agents/eval/`）还没读这个清单，建议 Alessio 评估时排除或单列。

## 10. 最终验收验证器 `project/acceptance/`（第 5 项 (a) 格式 + 第 2 项 Z3：SVG 层）

- 来源：`members/Zhaoting-Zhou/code/verify/`（报告 0.2 已按第 5 项 (a) 做好），导入改成 `netlist_ir`。
- 新文件 `acceptance/svg.py`（SVG 层，原来没有）：
  - 只读图上实际画出的东西，id 只用来起名：`<g data-kind>` 的 wire / rail / pin / junction / port / label / device；坐标 ÷ `data-grid`（默认 10）回到格点。
  - 检查：`missing_id`、`duplicate_id`、`off_grid`（容差 1e-6，Yaohui 第二节问题 1 未回复前的建议值）、`pin_misaligned`（引线端点 ≠ Layout 的 `pin_position`）、`missing_junction`（三支无点）、`extra_junction`（两支处有点、点不在任何线上、或点在异网十字上把两网接通）、`viewbox_clip`、`viewbox_margin`（警告，边距不足 1 格），再用和 IR 层相同的重建和比较得出 `open/short/...`。
  - 文字框是估算（宽 0.6×字号×字数，高 1.25×字号），和 `fixtures/build.py` 一致；字体基准没定前，只裁文字的判断是临时的。
  - 标签的挂接点：读 `<line>` 引线起点、`<circle>` 圆心或 `data-at`。**这一条没和 Yaohui 约定过**，写在报告的待确认里。
- `acceptance/core.py`：SVG 层接进报告；两层独立；SVG 读不了时 `svg_status=unverifiable`、`svg_reason=svg_unreadable`（替代原来的 `not_implemented`）；`metrics.svg`；SVG 层的诊断 `stage=render`（体端两类为 `layout`）；摘要首行改成 `IR PASS/FAIL ...; SVG ...`。
- 新文件 `acceptance/convert.py`：`agents/ir.py` 的 Layout → 验证器输入（0.1-draft），连接点用共用函数；`verify_layout(netlist_02, Layout, svg)`。CLI `python -m acceptance` 两种 layout 格式都接受。
- 验证：
  - 共用样例 8 个用例（five_t_ota ok + 5 个坏样例，ok_body ok + bad_extra_junction）**两层全部得到预期结果**（原来 SVG 层全部跳过）。
  - `convert.to_geometry(netlist.ir.json, layout.json)` 和样例里的 `geometry.json` 完全相同 → project 的共用连接点函数和 Yaohui 的 `_junctions` 结果一致。
  - 发现样例本身一处要改（Zhaoting 的文件，我没改）：`five_t_ota/bad_pin_misaligned/expected_verify.json` 里 pin 写的是 `"D"`，报告里用 0.2 的小写 `"d"`。project 的测试暂时按大小写不敏感比较。

## 11. 正式流程入口（Alessio 更新点 1）

- `agents/pipeline.py` 新增 `run_from_spice(path, env, top=None, svg=None, **kw)`：0.2 解析器 → 适配器 → 原有各阶段 → 导出步骤 → 对照**原始 0.2** 做最终验收，返回 `FormalResult(truth, netlist, pipeline, exported, overlaps_merged, acceptance)`。不经过 `agents/spice.py`。
- `python -m netlist_ir parse|check|adapt` 命令行。

## 12. 导出步骤：合并同网共线重叠（第 3 项决定 8）

- 问题（第 4 项联调时发现）：Alessio 的替身布线器 MockEnv 会留下同网共线重叠段；最终验收按决定 8 拒收（`overlap_wire`），重叠处还会形成无点的三支点 → `ambiguous_t` → `open`。Alessio 自己的 `agents/verify` 把重叠当作一根线，所以没报。
- 决定 8 原文允许“路由器可在导出前把同网重复段合并掉”，所以新增 `agents/export.py` 的 `merge_overlaps`：只合并同一网、同一直线、重叠长度 >0 的段；只首尾相接的不动；合并后在原来的端点处重新切开（正常分段，规则允许），连接关系不变。`run_from_spice` 在最终验收前调用它。
- 它是布线器替身的补丁；Yaohui 的布线器按清单第一节第 6 条自己合并后，这一步就不起作用（没有重叠时原样返回）。

## 13. 第 4 项前半段：真实电路跑到 IR 层（`scripts/integration_ir_half.py`）

- 选题：`ag-1605`（带隙基准 + 运放）：顶层 `.subckt dut`、用户子电路实例 `X1 … opamp`（展平出 `X1.*`）、`.global VDD`、15 个四端 sky130 MOS、2 个三端 pnp、3 个电阻。符合第 4 项“带 `.subckt` 和四端 MOS”的要求，还多了层次和 `.global`。
- 流程：解析器 → 适配器 → Alessio 的结构分析 + 摆放 → MockEnv 布线（Yaohui 的布线器在后半段）→ 导出 → 验收 IR 层（不跑 SVG）。
- 结果（`runs/integration_ir/summary.json`，每题的输入输出都在各自文件夹里）：
  - **ag-1605：IR 层通过，13/13 网精确匹配**，0 错误。导出前：4 处同网重叠 → 不通过（`overlap_wire`、`ambiguous_t`、`open`）。
  - 其余样本：ag-1635、amsnet-749、amsnet-771、ar-3919、dtdv69ap92、kcenscf4hr、pazc8qrrzy 通过；ar-3999（四端 npn）、i2n-1040（JFET）、i2n-236（CCCS）按规则被适配器拒收；tapx4d26wf（32 个器件）**不通过**：13/24 网匹配，78 个错误（短路、引脚落在无点十字上、T 接无点等），Alessio 自己的验证在布线门槛里也报 3 个短路，是替身布线器在大电路上的质量问题，留给后半段。
- 第 1 项“联调后冻结 1.0”要等后半段（Yaohui 的布线 + 渲染 + SVG 层）也通过，这次**没有冻结**。

## 14. 文档和测试

- `docs/contracts/`：三份约定文档开头加了 “project 副本”说明和与原文的差异。
- `README.md`：正式流程命令、新目录说明。`CHANGELOG.md`：顶部加一条（仓库规则要求）。
- 新测试：`test_netlist_ir_parser/check/roles.py`、`test_acceptance.py`（从 Zhaoting 的测试复制，按新行为改了 6 处断言：M 行和缺值现在接受、`<svg/>` 现在是 `svg_unreadable`、摘要首行、`metrics.svg`）；`test_netlist_ir_v1.py`（解析器新功能、拒收原因、189 个数据集、样例重生成、适配器）；`test_shared_work_rules.py`（共用连接点、T 接、悬空端口、体端 B + M1、摆放 M1、rails、严格 load_json、导出、正式流程）；`test_acceptance_fixtures.py`（共用样例两层 + SVG 小改动）。
- 全部测试：**316 个通过**（改前 108 个）。命令：`cd project && python -m pytest tests`。

## 15. Codex 验收和修改轮（同日）

### 15.1 Codex 第 1 轮验收

- 按 Zhaoting 要求用 agent-bridge 请 Codex 只读验收，run_id `20261203-060657-验收-project-里按-shared_work-完成的改动-2026-12-02a933`，结论 **需要修改**，14 条问题（7 high、6 medium、1 low）+ 4 条需要 Zhaoting/Yaohui 确认的问题。原文：`~/Documents/agent-bridge-data/runs/<run_id>/rounds/01/reply.md`。
- Zhaoting 把下一步委托给我：按 Yaohui 的新决定和 Codex 的意见改。

### 15.2 Yaohui 在 GitHub 上的答复（commit `1ae1efc`，`members/Yeyaohui11/YAOHUI_ALIGN_CN.md`）

`git pull --ff-only` 拉下来，只改了他自己的这个文件。和这次改动有关的 8 条：
1. 坐标容差：先应用元素和祖先的全部变换，再按 `1e-6` 比；变换读不懂 → unverifiable（首版候选，样例验证后冻结）。
2. 字体：固定 `DejaVu Sans`，记录字体文件、版本、测量工具和版本；字体缺失或替换 → unverifiable（候选）。
3. 标签或端口落在无点十字上 → 拒收（同意）。
4. ID 编码：UTF-8 字节；`%` 和不允许的字节写成大写 `%HH`；名字含 `--` 时 `-` 也写成 `%2D`（建议）。
5. `_junctions`：同网两线中段直接交叉（没切分）也要打点（他那边现在返回 `[]`），要回归测试。
6. 报告 0.2：同意。7. 样例位置：暂时同意。
8. 标签引线：只用 `data-kind="label-leader"`，不算导线、不连接；碰到别的网就报错。
- 体端：B + M1 同意，但要保守，闸门必须拒收“该画却省略”的体端（已经是这样）。

### 15.3 改了什么（逐条对应 Codex 编号）

| Codex | 改动 | 文件 |
|---|---|---|
| 1 | 展平前按作用域检查原始拼写：节点、端口、`.global` 只差大小写 → 报错；子电路端口写成 `0` 或 `.global` 名 → 报错；`.global 0` → 报错 | `netlist_ir/parser.py` `_check_scope_spelling` |
| 2 | 每个生成的网名记住来源（作用域前缀、原节点、行号）；两个不同来源生成同名 → `net_name_collision` | `parser.py` `_flatten` |
| 3 | `Q` 行推迟到模型表建好后再判：三端（模型 + 数字面积）和四端（第 4 个词后面是模型）两种读法只能有一种成立，否则 `ambiguous_bjt`；`OFF` 等未知尾部也报 `ambiguous_bjt` | `parser.py` `_resolve_bjt` |
| 13 | 数值：残缺指数（`2e`）、溢出（`2e999`）、下溢到 0（`1e-999`）都返回 None（按“不是数值”处理），不再写出 `Infinity` 或误判为 0 V | `parser.py` `spice_number` |
| 7 | 读回连通不再依赖导线怎么切：**验收层** `geometry.py` 无点 3 臂以上时，相反方向的臂贯通（直线不断），其余支路不接；**Layout 层** `extract.py` 改成按“臂”判断：有点或不超过 2 臂全接，否则只接相反方向的臂；支路（T 的一横、线端）自己连在一起但不接直线，报无点 T；一根 Wire 自己的折线段始终相连（一笔画）；引脚落在唯一一条直线中段算碰到（不同网报短路，和以前一样） | `acceptance/geometry.py`、`agents/verify/extract.py` |
| Yaohui 5 | 同网两线中段交叉也算 4 臂 → 打点（切不切分结果一样） | `agents/junctions.py` |
| 6 | 端口必须到达本网的器件引脚：验收层新 `port_not_connected`；Layout 层端口或标签所在的线到不了本网引脚 → `open`；标签或端口落在无点十字（3 臂以上）→ 报错（Yaohui 3） | `acceptance/compare.py`、`extract.py` |
| 8 | 只靠省略体端连接的电源网：没有带名字的分量时，为它单独建一个读回分量，照样参与比较（现在 7/7 网） | `acceptance/compare.py` `implied_bodies` |
| 4 | SVG 层只认真正画出来的：解析并应用所有 `transform`（Yaohui 1）；解析样式（属性、`style`、继承）；`display:none`、`visibility:hidden`、`opacity:0`、无描边、`r<=0`、空文字都算没画；`clip-path`、`mask`、`filter`、`<use>`、`<image>`、嵌套 `<svg>`、`<style>`、`<tspan>`、导线里的曲线 `<path>` → unverifiable（`svg_unsupported`）；直线 `<path>`（M/L/H/V/Z）可以当导线；什么都没画的器件组算没画；裁切检查用继承线宽、`<path>`/`<polygon>`/`<ellipse>` 都算 | `acceptance/svg.py`（重写） |
| Yaohui 2 | 文字范围用 DejaVu Sans 的字形墨迹框（matplotlib `TextPath`），考虑字号、对齐、基线、变换；字体文件、版本（Version 2.35）、matplotlib 版本写进 `metrics.svg.text_measure`；`font-family` 不是空、`sans-serif` 或 `DejaVu Sans` → unverifiable（`font_unmeasurable`） | `svg.py` |
| 5 | 引脚挂接点 = 引线的**外端**（离器件符号中心远的一端），另一端必须碰到符号（否则 `pin_detached`），不再“挑和 Layout 一致的那端”；电源条文字必须在线 1 格内，标签文字必须在引线末端（或挂接点）1 格内，否则 `label_detached`；标签挂接点只认 `<circle>` 标记或 `label-leader` 起点，`data-at` 不再接受；引线碰到别的分量的导线、引脚、连接点 → `leader_touches_net`（Yaohui 8） | `svg.py` |
| 10 | 十字上的连接点一次全部拿掉再逐个判断，两处都误加点时两处都报 `extra_junction` | `svg.py` |
| 11 | CLI：读不了的输入（坏 JSON、版本不对、字段不对）→ 对应层 unverifiable、退出码 2，不再是 3；`data-grid` 必须是正的有限数，`viewBox` 宽高必须为正，坐标必须有限；SVG 读不了时保留已算出的 IR 结果 | `acceptance/__main__.py`、`core.py`（`input_error`）、`convert.py`、`svg.py` |
| 12 | 正式入口不再在导出前渲染：`picture` 从 `run_pipeline` 拿出来，导出后用 `exported` 渲染 | `agents/pipeline.py` |
| 9 | R15 改用和摆放同一条 B + M1 规则（新函数 `structure_lite.body_shown`，`place/initial.py` 也改用它）；去掉旧的“对比画法”加分 | `agents/rubric/checks.py`、`structure_lite.py`、`place/initial.py` |
| Yaohui 4 | `convert.enc` 改成他的编码规则，新增 `dec`（可逆） | `acceptance/convert.py` |
| 14 | 新测试文件 `tests/test_codex_review_fixes.py`（40 个）：每条问题的复现用例、切分前后相同的 T 接和十字（两侧都有器件引脚，比较分组）、隐藏体端专用网、R15 多轨、导出后渲染 | `tests/` |

- 改了的旧测试：`test_rubric.py`（R15 不再奖励对比画法；加两条地网的 M1 用例）、`test_acceptance.py`（坏 JSON 退出码 3 → 2）。
- 中间遇到的两个问题（已解决）：
  - 第一版“无点只接相反臂”让 MockEnv 的 L1 测试失败 14 题：替身布线器的折线拐角常常落在别的网的线中段，按纯臂规则会把一根线的拐角拆开，多报断路。改成“一根 Wire 自己的线段始终相连”和“支路自己相连”后恢复。
  - 端口检查和十字检查在同一点重复报：改成同一点只报一次。

### 15.4 复核结果

- 全部测试 **356 个通过**（上一轮 316）。
- 189 个数据集网表全部能解析、能适配；12 个样本全部能解析。
- proto20 快照和**改动前**完全一致（17/20 exact、20/20 ok，ag-983 的短路数回到 2）。
- 第 4 项前半段：结果不变（ag-1605 13/13 通过等），tapx4d26wf 13/24 → 14/24（仍不通过，替身布线器）。
- 共用样例 8 个用例两层仍全部符合 `expected_verify.json`；`bad_text_clip` 现在用真实字体测量判出来。

### 15.5 Codex 第 2 轮复核（2026-12-03）

- run `20261203-060657-验收-project-里按-shared_work-完成的改动-2026-12-02a933`，结论：需要修改。上一轮 6 条已解决、8 条部分解决；新提 14 条（7 high）。详情见 REPORT_CN.md 第 6 节。
- 按 agent-bridge 规则，未按 Codex 意见改代码，先交 Zhaoting 决定。

## 16. 第 3 轮修改（Codex 第 2 轮的 14 条，2026-12-03）

Zhaoting 决定：修第 3 轮；第 5 条选 **A**（保留 Layout 层两个取舍：一根 Wire 自己的线段始终相连、引脚落在唯一直线中段算碰到），修完再请 Codex 复核。Yaohui 的问题不急，先按候选默认值做，标成"待 Yaohui 确认"。

| Codex 第 2 轮 | 改了什么 | 文件 |
|---|---|---|
| 1 段 ID 碰撞 | 每条读入线段一个内部键，不会和文档里任何 id 或其他键相同（撞名时加 `~k`）；整份 SVG 所有元素的 id 都查唯一 | `acceptance/svg.py` |
| 2 不可见、读不懂 | 样式值去掉 `!important`；`stroke-dasharray`、`vector-effect` → `svg_unsupported`；根 `width`/`height` ≤ 0 → `svg_unreadable`；路径里有非路径语法字符或非有限数 → `svg_unreadable`；裁切改为检查整份文档每个可见元素（不只 data-kind 组），线宽取变换后的最大拉伸，斜接角按 `stroke-miterlimit` 算 | `acceptance/svg.py` |
| 3 引脚、引线、电源条文字 | 引脚内端必须碰到实际画出的形状（线段按线宽、闭合轮廓所围区域、文字框），不再用总包围盒；一个标签只能有一条可见引线，多条 → `label_unreadable`；电源条文字靠近两段互不相连的线 → `label_unreadable` | `acceptance/svg.py` |
| 4 悬空电源条端口 | Layout 门槛：每条命名电源条也必须连到本网的引脚，否则 open（只有隐含体端的网例外） | `agents/verify/extract.py` |
| 5 Layout 两个取舍 | 按 A 保留；补诊断：引脚落在别网直线中段（无点）时一律报 short，即使那条线还没接到它自己的器件 | `agents/verify/extract.py` |
| 6 同网无点十字 | 新 `geometry.plain_crossings`（含两线中段相交）+ `compare.missing_crossing_dots`：十字两条线属于同一张网（只一张）且没点 → `missing_junction`，即使远处已连通；IR 层和 SVG 层都查 | `acceptance/geometry.py`、`compare.py`、`core.py`、`svg.py` |
| 7 数字模型名 | 三端、四端读法各自判断：模型位置要么有 NPN/PNP `.model`，要么（无声明时）是非数字名（四端还要名字含 npn/pnp）；两种都成立 → `ambiguous_bjt` | `netlist_ir/parser.py` |
| 8 顶层端口和 `.global` 同名 | 只对被实例化的 subckt 拒收端口为 `0` 或 `.global` 名；顶层可以用同名暴露 | `netlist_ir/parser.py` |
| 9 容差和网格 | 容差按根坐标 `1e-6` 比较；`verify_layout` 把 `Layout.grid` 传给验收，SVG 的 `data-grid` 不一致 → `grid_mismatch`（读取用 Layout 的网格）；Layout 输入新增可选 `grid` | `acceptance/svg.py`、`layout.py`、`convert.py` |
| 10 字体 | 未声明或只写 `sans-serif` 的文字仍按 DejaVu Sans 测，但给警告 `font_assumed`（列出元素）；粗体、斜体、字距、基线变化等 → `font_unmeasurable`；`dx`/`dy`/`rotate`/`textLength` → `svg_unsupported`；有描边的文字框按线宽放大 | `acceptance/svg.py` |
| 11 崩溃 | Layout 的 `devices`/`wires`/`junctions`/`labels` 不是列表、`grid` 非正数 → `layout_unreadable`；SVG 坐标非有限或超范围 → `svg_unreadable`；SVG 层其余算术错误兜底成 `svg_unreadable`；CLI 读 SVG 遇到编码、权限错误 → SVG 层 unverifiable、IR 层照常判（退出码 2） | `acceptance/layout.py`、`svg.py`、`core.py`、`__main__.py` |
| 12 数值 | 按十进制原文判断溢出和下溢（`Decimal`），极小非零数不会读成 0；`μ`（U+03BC）和 `µ`（U+00B5）都算微 | `netlist_ir/parser.py` |
| 13 文档 ID 唯一 | 同一网有多条电源条时用 `rail--NET--k` | `acceptance/convert.py` |
| 14 测试太弱 | 新文件 `tests/test_codex_rereview_fixes.py`（37 个）：直接断言读回的引脚分组、SVG 的 `port_not_connected`、外端正确时的 `pin_detached`、导出前后拓扑相同、SVG 层分段不变性，并加入本轮复现的 ID 碰撞、无点引脚、数值下溢 | `tests/` |

新增 diff 种类：`grid_mismatch`（SVG）、`font_assumed`（SVG 警告）；`missing_junction` 也用于 IR 层（stage `route`）。

结果：
- 全部测试 **393 个通过**（上一轮 356，新增 37）。
- 189 个数据集网表全部能解析、能适配；12 个样本全部能解析。
- proto20 和改动前完全一致（17/20 exact、20/20 ok）。
- 第 4 项前半段结果不变：ag-1605 13/13 等 8 个通过，3 个按规则拒收，tapx4d26wf 14/24 不通过。
- 共用样例 8 个用例两层仍符合预期；SVG 层多一条 `font_assumed` 警告（样例写的是 `sans-serif`）。


### 16.1 Codex 第 3 轮复核（2026-12-03）

- run `20261203-060657-验收-project-里按-shared_work-完成的改动-2026-12-02a933`，结论：需要修改。第 2 轮 4 条已解决、10 条部分解决（第 5 条按 A 接受）；新提 11 条（4 high）。详情见 REPORT_CN.md 第 6 节。
- 按 agent-bridge 规则，未按 Codex 意见改代码，先交 Zhaoting 决定。

## 17. 第 4 轮修改（Codex 第 3 轮的 11 条，2026-12-03）

Zhaoting 决定：修第 4 轮，SVG 改用**白名单**；修完再请 Codex 复核，这轮只要求列出会严重影响后续的 bug，影响美观或不影响首版的小问题可以忽略。

| Codex 第 3 轮 | 改了什么 | 文件 |
|---|---|---|
| 1、8 偏门写法 | SVG 改为白名单（`svg.py` 文档开头列出）：元素、属性、颜色、长度、`style` 的写法都限定；白名单以外 → `svg_unsupported`，文字样式非默认或 `font` 简写 → `font_unmeasurable`。`0%` 视口、`!important`、同一属性写两次、`rgba()`、圆角矩形、`marker-*`、`<defs>` 等都不再解释 | `acceptance/svg.py` |
| 1、9 路径 | 严格按 SVG 语法切分路径（不允许 `,,`、逗号挨着命令、`Z` 后直接跟数字） | `acceptance/svg.py` |
| 2 闭合区域 | 填充的开放路径按隐式闭合算区域；圆角矩形不在白名单内 | `acceptance/svg.py` |
| 3 隐藏体端豁免 | 只有“本网所有引脚都是合法隐含体端”的网才豁免，网上还有可见引脚时，电源条和端口必须连到引脚 | `agents/verify/extract.py` |
| 4 共线接点 | 引脚落在直线中段时，直线两侧所有经过该点的线段都核对网名 | `agents/verify/extract.py` |
| 5 可互换引脚 | 抽出 `swappable_relabel`，同网十字检查和最终比较用同一份引脚归一化 | `acceptance/compare.py` |
| 6 斜接误判 | 画出范围改为精确计算：每段两侧、端帽、在 `stroke-miterlimit` 以内的斜接尖端，在元素自身坐标里算完再变换；原来锁定误判的测试改为正反两例 | `acceptance/svg.py`、测试 |
| 7 标签锚点 | 圆点和引线起点按根坐标 `1e-6` 比较，两者都做格点检查 | `acceptance/svg.py` |
| 9 缺 matplotlib | 先走 `font_info()`（失败 → `font_unmeasurable`），再导入 matplotlib | `acceptance/svg.py` |
| 10 数值 | 不再用 `Decimal.scaleb`（受上下文舍入）：先判断原文是否为真零，再按指数精确平移，只舍入一次 | `netlist_ir/parser.py` |
| 11 测试 | 补导出前后的交叉、T 接、标签用例（明确的引脚分组），顶层端口的值和次序，以及本轮反例 | `tests/test_codex_rereview_fixes.py` |

结果：
- 全部测试 **415 个通过**（上一轮 393，新增 22）。
- 189 个数据集、12 个样本都能解析。
- proto20 和改动前完全一致。
- 第 4 项前半段结果不变。
- 共用样例两层仍符合预期（样例只用白名单内的写法）。

### 17.1 Codex 第 4 轮复核（2026-12-03，只报严重问题）

- run `20261203-060657-验收-project-里按-shared_work-完成的改动-2026-12-02a933`，结论：需要修改；5 条，全部 high（未分组图元不参与连通、器件极性、多余点检查未做引脚归一化、只接隐藏体端的外部端口、路径缺起始 M）。详情见 REPORT_CN.md 第 6 节。
- 按 agent-bridge 规则，未按 Codex 意见改代码，先交 Zhaoting 决定。

## 18. 第 5 轮修改（Codex 第 4 轮的 5 条严重问题，2026-12-03）

Zhaoting 决定：修第 5 轮，第 4 条选 **A**（验收也豁免只接隐藏体端的外部端口，和 Layout 门槛同一规则），修完再请 Codex 复核。

| Codex 第 4 轮 | 改了什么 | 文件 |
|---|---|---|
| 1 未分组图元 | 没有电气角色的可见图元（不在任何 data-kind 组里、组的种类不认识、或组的读取器不读的形状，如导线组里的圆）碰到电路（导线、点、引脚和标签锚点）→ `svg_unsupported`；不碰电路的装饰（如外框）照常通过 | `acceptance/svg.py` |
| 2 器件极性 | SVG 的 `data-type` 保留 nmos/pmos/npn/pnp，和 0.2 真值的 `polarity` 核对，不一致 → `type_mismatch` | `acceptance/svg.py`、`compare.py` |
| 3 多余点检查 | 十字上的点判断也用 `swappable_relabel`，反接电阻的合法同网点不再误报 | `acceptance/svg.py` |
| 4 隐藏体端端口（选 A） | 外部端口的所有引脚都是合法隐含体端时，不要求端口标签（与 `agents/verify/extract.py` 相同）；网上还有可见引脚时仍要求 | `acceptance/compare.py` |
| 5 路径开头 | 路径必须以 `M`/`m` 开头，否则 `svg_unreadable` | `acceptance/svg.py` |

结果：
- 全部测试 **421 个通过**（新增 6 个）。
- proto20 和改动前完全一致。
- 第 4 项前半段结果不变。
- 共用样例两层仍符合预期。
- 正式流程用只接隐藏体端的 `VSS` 端口跑通（测试 `test_r4_4`）。

### 18.1 Codex 第 5 轮复核（2026-12-03，只报严重问题）

- run `20261203-060657-验收-project-里按-shared_work-完成的改动-2026-12-02a933`，结论：需要修改；4 条 high（导线组里的 label-leader 线、多余点检查的反接推断、通用或缺失的器件类型、空点列崩溃）。详情见 REPORT_CN.md 第 6 节。
- 按 agent-bridge 规则，未按 Codex 意见改代码，先交 Zhaoting 决定。

## 19. 第 6 轮修改（先和 Codex 讨论方案，2026-12-03）

Zhaoting 要求：这轮先和 Codex 讨论维修方案，再动手修，修完请 Codex 按"能否作为首版交付"验收。

方案讨论（run `20261203-060657-验收-project-里按-shared_work-完成的改动-2026-12-02a933`，第 6 轮回复）：Codex 同意 4 条方案作为基础，并提出 3 点修正，全部采纳：
- 符号组不要整组记作"已读"，只记符号实际用到的图元；
- 每个器件只能有一个器件组；
- 不要在整个 SVG 层大范围捕获 `IndexError` 等异常，以免把验证器自己的 bug 当成输入问题，所以只修空几何，不加兜底。

| Codex 第 5 轮 | 改了什么 | 文件 |
|---|---|---|
| 1 label-leader 藏短路 | 以读取器**实际读过的图元**（`consumed`）为准做无角色检查；data-kind 组不能套在另一个 data-kind 组里（一个图元只有一个角色），所以器件组内的图元都是符号；`label-leader` 只能是 label 组的直接子 `<line>`，否则 `svg_unsupported` | `acceptance/svg.py` |
| 2 多余点的反接推断 | 先补回隐含体端，再用完整的图算一次 `swappable_relabel`；十字点检查拿掉点以后只用来判断两臂归属，沿用这份映射 | `acceptance/svg.py` |
| 3 器件类型 | 每个器件组必须写 `data-type`，取值在白名单内；网表给了极性的 MOS/BJT 必须写 nmos/pmos/npn/pnp；同一器件出现第二个器件组 → `svg_unsupported`；不再从 Layout 回填类型 | `acceptance/svg.py` |
| 4 空几何崩溃 | 少于两个点的 polyline/polygon、空 path 当作"没画"；无角色检查跳过空点列 | `acceptance/svg.py` |

一处取舍：标签组里收集到的引线一律记为"已读"。标签被拒收时已经有 `label_unreadable` 之类的错误，SVG 层会判失败，不会因此放过错误的图；同时也不会把具体错误掩盖成"无法验证"。

结果：
- 全部测试 **431 个通过**（新增 10 个；"交点是唯一通路"用例已确认在旧逻辑下失败）。
- proto20 和改动前完全一致。
- 第 4 项前半段结果不变。
- 共用样例两层仍符合预期。

### 19.1 Codex 第 7 轮验收（2026-12-03）

- run `20261203-060657-验收-project-里按-shared_work-完成的改动-2026-12-02a933`，结论：需要修改；上一轮 4 条已修好；新提 2 条 high（标签引线碰到别网引脚线身、整串电阻反接）。详情见 REPORT_CN.md 第 6 节。
- 按 agent-bridge 规则，先交 Zhaoting 决定。
