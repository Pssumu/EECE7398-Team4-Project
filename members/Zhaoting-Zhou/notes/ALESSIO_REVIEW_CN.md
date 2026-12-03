# Alessio 进度分析（对照我们的分工）

- 日期：2026-12-03
- 依据：仓库 commit `d35ba50`（Alessio，2026-12-02 19:17 推送），读了 `members/alemarefanim/` 下的：
  - `data/status_report.docx`（状态报告）
  - `DEVELOPMENT_PLAN.md`（他的计划和各阶段状态）
  - `README.md`、`data/SOURCES.md`
  - 代码：`agents/spice.py`、`agents/ir.py`、`agents/verify/extract.py`
- 实测（只读，没改任何文件）：
  - 用他的解析器跑我们的 12 个 Analog Canvas 样本；
  - 用我们的解析器跑他的 189 个电路；
  - 统计他数据里各类器件行的数量。
- 没有跑他的测试；这次没找 Codex。
- 用途：在另一个对话里逐条讨论，第 4 节是待讨论清单。

---

## 1. Alessio 做了什么？做到什么程度？

**结论**：他按方案的 8 个阶段，一个人把整条流水线从头到尾搭了起来：输入 SPICE，输出图。他自己负责的是 L1、L2 和评估设计。别人负责的阶段，他写了"替代版"（stand-in）。他的计划里写明"所有权仍归原负责人，等原负责人的模块来了就换掉"。

### 1.1 各阶段现状

| 阶段 | 负责人 | 现状 | 代码作者 |
|---|---|---|---|
| 1 网表解析 | **我** | 能跑，替代版 `agents/spice.py` | Alessio |
| 2 图结构分析（差分对、电流镜、级） | Qian | 能跑；用 VF2 子图匹配，思路来自 AMSchem | Alessio（"代 Qian 写"，从 12-01 起） |
| 3 初始布局 | Qian | 能跑；189 个电路全部摆放无重叠 | Alessio（"代 Qian 写"） |
| 4 布线 + 可读性指标 | Yaohui | 能跑；迷宫布线（Lee + A*）+ 指标 + 改进建议 | Alessio 替代版 |
| 5 L1 布局优化 agent | Alessio | 完成；3 种 agent：纯代码版、Claude 提议版、Claude 工具版 | Alessio |
| 6 验证 | **我** | 能跑，替代版 `agents/verify/` | Alessio |
| 7 L2 评审 + 修改 + 裁判 | Alessio | 完成；评分细则 R1–R15；Claude 版只试了 3 个电路 | Alessio |
| 8 最终渲染 | Yaohui | 只有 matplotlib 临时图，**正式的 Schemdraw SVG 没做** | Alessio 替代版 |

### 1.2 数据
- `verified93`：93 个电路，人做的网表 + 原书插图；难度分布为 41 易、40 中、12 难。
- `razavi_cmos96`：96 个电路，来自 Razavi 的 CMOS 教材，带页码。
- `proto20`：从上面挑出的 20 个（12 易、4 中、4 难），日常调试用。
- 数据来源审查在 `data/SOURCES.md`：
  - Analog Canvas 上标"(redrawn)"的图其实是 AI 画的；
  - 只保留 AnalogGenie 和 Image2Net 验证集里人做的部分；
  - AnalogRetriever（网表由 LLM 生成或修过）、CircuitThink（标注方式没有文档）不用。
- SPICE 文件由他的 `scripts/to_spice.py` 从原网表转换而来，都用 ngspice 检查过；没有器件参数值，模型名是 `nmos4`/`pmos4` 这类。

### 1.3 结果（proto20）

| 指标 | 初始布局 | 纯代码 L1 | Claude L1 |
|---|---|---|---|
| 加权问题数 | 161 | 90 | 80 |
| 其中交叉 | 131 | 90 | 79 |
| 没有问题的电路 | 7 | 9 | 11 |
| 验证发现的短路 | 5 | 0 | 0 |
| 读回网表与原网表一致 | 17/20 | 20/20 | 20/20 |

- L2 评分细则得分：0.945 → 0.956；L1 的问题数没有变多（90 → 90）。
- 故意改坏的 1006 份副本，修好了 961 份。
- Claude 裁判在 28 组已知答案的对比里全部选对。
- Claude L1 会话费用约 $3.23（Claude Code 的估算，用的是订阅额度）。

### 1.4 还没开始或没做完的
- 教授 12-02 提的新要求：从原书插图自己学画图规则，需要先划训练集和测试集。**没开始**。
- 人工 A/B 打分：没开始。
- 评估设计文档（他计划里的 step 7）：没开始。
- 评分细则的权重：没校准。
- Claude 版 L1 还拿不到第 4 阶段的提示；Claude 版的评审、修改、裁判只跑了 3 个电路。
- 第 8 阶段的 Schemdraw SVG 渲染器。

---

## 2. 他的内容缺什么？需要我们补什么？

> 本节开头的总表和推进顺序，由 Claude 起草、Codex 审核修改后定稿（2026-12-03，run `20261203-023615-…-1b055f`）。下面 A、B 两部分是原来的分析，保留不动；里面已经过时的说法，在表后"更正"中注明。

### 2.0 总表：按项目流程，还缺什么

**依据**：
- 定稿方案 `plans-and-ideas/Team4_Review_*.md`（8 步流程、评估方案、分工）；
- 教授会议纪要 `Meeting_Notes.md`；
- 课题说明的交付要求；
- 我的 `WORK_PLAN_CN.md`。

**现状**以 commit `d35ba50` 为准，已到代码里核实。"替代版"指 Alessio 写的临时版本，所有权仍归原负责人。

**优先级**：
- **P0**：课程交付必需，或者卡住别人；
- **P1**：方案里承诺过；
- **P2**：增强项，保底完成后再做。

外部依赖单独标为"外部"。

#### 先做什么（按顺序）

1. **我召集确认四件事**：
   - 用哪套 IR，兼容层和共享代码放哪；
   - 符号引脚锚点；
   - 几何规则（T 接、体端、标签合并）；
   - 各模块由谁接手。

   Qian、Yaohui 要明确表态：接手现有代码，并负责验收它。
2. **Qian 锁定数据**（和第 1 步同时做）：
   - 开发集；
   - 独立来源的测试集；
   - 跨集合去重（我用连接图协助）。
3. **真实联调一题**：
   - 分工：Qian 接手结构与布局，Yaohui 接手布线与 SVG，我接通解析器和两层验证；
   - 验收：先用一题和故障样例验收，通过后冻结 IR v1。
4. **我接通正式批处理**：回退链 + `manifest.csv`；先跑开发集，公共集发布后重跑。
5. **Alessio 准备一例 L2 前后对比**（和前面同时做），能直接放进提交包；最后全员汇总正式结果、代表性失败和贡献说明。

#### ① 流水线

| 环节 | 已验证现状 | 还缺什么（验收标准） | 主责 | 优先级 |
|---|---|---|---|---|
| 0 共同 IR 格式 | Alessio `agents/ir.py` v0.1，带 3 份样例和检查函数，下游全读它；我有 netlist JSON Schema 和样例（0.2） | 团队共同认可的一份契约（netlist / structure / layout），写进 `docs/`，附 schema；几何约定文档（网格、引脚锚点、T 接、连接点、标签合并）；联调通过后冻结 v1 | 我牵头，全员确认 | P0 |
| ★ 真实联调一题 | 无。Qian 的文件夹只有 README；Yaohui 12-03 推了接 Alessio 接口的原型（见第 4、8 行），第 2–4 步默认仍是 Alessio 的代码 | 一题从网表走到 SVG，用各负责人认可的代码；PR 里写清模块作者、后续维护人、验收人 | 我牵头；Qian、Yaohui、Alessio | P0 |
| 1 网表解析 | 我的解析器：支持扁平 `R/C/L/V/I`，不认识的就拒绝。Alessio 替代版 `agents/spice.py`：能递归展平已定义的子电路，但跳过部分点指令，未定义的 `X` 当黑盒 | 首要：`.subckt/.ends`、选顶层、实例作用域、端口绑定（189 个里 188 个卡在这里）；再加 `M/Q/D`，复测 `L`。验收覆盖 `.global`、节点 `0`、同名的局部电源、引脚语义、显式方言。未展开且影响连接的 `.include/.lib`、未定义子电路要拒绝。sky130 `X` 等公共集发布后按实际输入再定 | 我 | P0 |
| 2 结构分析 | Alessio 代写，能跑（VF2 模块库）；只在开头分析一次 | Qian 接手、验收、能讲清代码（P0，算在联调里）。CMFB、cascode 电流镜整体识别、伪差分对（P1）。流程图里"Structure Issue → 回到第 2 步"**没实现**：Qian 定义哪些问题需要重新分析、重跑入口和重跑预算，我和 Alessio 负责上报，用一题验证（P1） | Qian | P0 / P1 |
| 3 初始布局 | Alessio 代写，189 个电路摆放无重叠 | Qian 接手、验收（P0）；大电路的块模板（P1） | Qian | P0 / P1 |
| 4 布线 + 评估 | 替代版：迷宫布线（会用已有的网络标签）、L1 指标、改进建议、文字避让；SYM 已复用。Yaohui 原型 `members/Yeyaohui11/routing-schemdraw/`（12-03 推送，实验性，未接入默认流水线）：在 Alessio 路由器上做多顺序候选选择（proto20 初始布局：交叉 118→115，精确匹配 17→18/20）；新指标实现 `quality.py`，口径和现有指标不同 | Yaohui 确认引脚锚点、布线输出和 SVG 约定，验收要不要沿用这个路由器（P0）；自动选网并放标签；"对称保持得分"和 SYM 统一口径和配置（P1） | Yaohui | P0 / P1 |
| 5 L1 agent | 完成：纯代码版、Claude 提议版、Claude 工具版；新提示已接进工具版（`workbench.py`），新版跑到 17/20 暂停，提交的还是旧版结果 | 用新版提示把 20 题**从头**重跑；目标函数权重校准；布线类编辑（标签、线形）；model agent 在更多电路上跑（23 器件那题变差） | Alessio | P1 |
| 6 验证 | 我：最小 IR 验证器。Alessio 替代版：并查集 + VF2，`Mismatch` 已带 `stage`、`hint`，并按阶段分组 | 我的验证器接入团队 layout，复用或映射这两个字段；**SVG 层检查**：实际交付的 SVG 的线段、变换、引脚锚点、可见连接点、标签、裁切（目前谁都没做）；用故障样例验收；正式通过 = 连接**精确匹配** + SVG 检查都通过（他的优化门也检查 `ok`，但允许已有短路不增加，所以候选可能没达到 `exact`）；规则冲突（T 接、体端）要定；`acceptance.yaml` 在开发集上校准后冻结 | 我（规则和 Alessio、Yaohui 一起定） | P0 |
| 6′ 回退与交付链 | `pipeline.py` 一次运行最多调用两次回退选择，默认"3 次失败回基线"在这个入口触发不了；最终渲染不要求精确匹配 | `final → last_ok → baseline → none` 这条交付链：只从**双验收通过**的结果里选；全都没通过时 `delivered_from=none`，已生成的失败图照样保留并标注；连续失败怎么计数、停止原因（`connectivity_fail / metric_reject / normal_stop`） | 我 | P0 |
| 7 L2 评审 + 修改 | 规则 R1–R15 已定义；能用代码打分的是其中一部分（R8、R10 不在内，R7、R9 只有代码那一半）；视觉评审只有小样本结果（3 个电路） | 一例 L2 交付材料（P0，见 D2）；完整规则在人画原图上的量化验证、权重校准；纯代码和完整模型系统在同一批样例上比较（P1） | Alessio | P0 / P1 |
| 8 渲染 | Alessio：Matplotlib 出 PNG/SVG（有测试）。Yaohui 原型 `members/Yeyaohui11/routing-schemdraw/`（12-03 推送，实验性，未接入默认流水线）：`SchemdrawEnv` 已能用 Schemdraw 出 SVG/PNG，T 接画连接点、拒绝会把两个网视觉上连起来的点。课题说明只要求交原理图，没指定 Schemdraw | 渲染接口和样式符合几何约定，SVG 层验证才能做；Schemdraw 出版级样式 | Yaohui | P0（接口）/ P1（Schemdraw） |

#### ② 数据与评估

| 环节 | 已验证现状 | 还缺什么（验收标准） | 主责 | 优先级 |
|---|---|---|---|---|
| 公共测试集 | 课程尚未发布 | 发布当天：盘点输入 → 全量解析 → 统计失败类型；发布前用开发集预跑 | 外部；我接 | 外部 |
| 独立来源测试集（教授 11 月会议） | verified93、razavi_cmos96 都在开发中用过，不能当"未见"测试集 | 从其他来源手工收集，兼顾论文风格和教材风格；样本登记（来源、出处、录入人、复核人）；跨集合去重；核实原图能否再分发 | Qian；去重我协助 | P0 |
| 从原图学规则（教授 12-02） | 没开始；只有查重用的 `netlist_match.py` | 锁定训练集和留出集（proto20 和调规则用过的电路算训练集）；生成提示的代码拒绝测试样本；从训练集的图对中提炼可检查的规则；在留出集上验证风格变好、连接/对称/分组不变坏。"不同类型的原理图"指什么要先确认 | Alessio | P1 |
| E1 评估框架 | `scripts/check_l1.py --all` 能批跑 189 个，记录逐题耗时和指标；但没有逐题异常隔离，也没有 manifest | 正式 runner：由 manifest 驱动，逐题超时、出错后继续、保存各阶段产物；记录交付图、交付来源 `delivered_from`、它对应的 IR/SVG 状态、失败原因；记录配置、依赖、模型、提示版本；`eval.report` 离线重算。生成率、整电路连接保持率、双验收率按全集算；逐网匹配另报分母和覆盖率；回退率；改进分 `baseline→L1`、`L1→L2` 两段，报有效配对数、覆盖率和全集比例（他的 `10/13` 保留，标明是条件统计）；逐题费用和耗时进报告 | 我 | P0 |
| E2 指标与参考图对比 | L1 指标、rubric 分数都有；按复杂度分组的汇总已有（`make_l1_summary.py`）；有与 Analog Canvas 重画图的量化对照 | 和**真实 Razavi 原图**逐题配对量化；L2 指标统一报告：从左到右比例、电源方向、对齐、分组紧凑度（P1）；完整分层图表（P2）。页面和状态报告里指向 gallery 的"Original/教材原图"要改成"Analog Canvas AI 重画" | Alessio；汇总我 | P1 / P2 |
| E3 人工 A/B + VLM 可靠性 | 有设计提纲和成功标准（他的 step 7）；28/28 已知答案测试的两张图出自同一渲染器，用的是 gallery 布局 | 定稿盲评抽样、评分人说明、表单、判定标准；先让 1–2 人试评，再全员正式打分；报告评分人之间、人和 VLM 之间的一致性 | Alessio 设计，全员打分 | P1 |
| E4 与已有工作对比 | 计划里提到 AMSchem-Bench | 报告里定性写清我们和 Schemato、EEschematic、AMSchem 的区别、研究空白（教授要求，P1）；有可比数据和口径后再做数值对比（P2） | 全员；待分 | P1 / P2 |

#### ③ 交付

| 环节 | 已验证现状 | 还缺什么（验收标准） | 主责 | 优先级 |
|---|---|---|---|---|
| D1 公共集原理图 + L1 评估 | 无（数据没发布） | 公共集上生成的全部图（未通过的要标注）；生成率、连接保持、可读性指标；代表性成功、失败、局限分析。依赖真实联调、第 1、6、6′ 步、第 8 步的渲染接口和 E1 | 全员；我打包 | P0 |
| D2 至少一个 L2 尝试 | 材料有（rubric、前后对比） | 一例可以直接提交：前后图 + 引用 + 结果和局限说明，我来核对 | Alessio 出，我核对 | P0 |
| D3 README | 根 README 已有（仓库规则）；Alessio 文件夹有自己的 README | 在根 README 里补项目级说明：方法、环境、正式入口、评估怎么复现；整合各成员已有的运行说明 | 我 | P0 |
| D4 报告 + 展示 + 贡献说明 | 只有 Alessio 的状态报告，把多个阶段写成"负责人 + done" | 状态报告和它的生成脚本里标明：第 1、4、6、8 步是他写的替代版；第 2、3 步他代写，由 Qian 验收和维护。每人写自己模块的章节，写明实际作者、集成和复核贡献；用分支和 PR 留痕 | 全员；署名找 Alessio | P0 |

#### 待确认

- 用哪套 IR 做主格式？兼容层和共享代码放哪？Qian、Yaohui 确认接手现有代码并负责验收 PR 吗？
- 教授说的"不同类型的原理图"，是指分布相近但电路不同，还是要把整类电路留出？测试时在线运行的 agent 也要隔离测试样本吗？
- 课程公共集的发布日期、提交和展示日期定了吗？公共集要是晚到，能不能先交开发集结果、之后补交？

#### 原文更正（第 1 节和下文 A、B 中已过时或不准确的说法）

- ③："189 个全部失败（188 个卡在 `.subckt`）"说明首要缺口是子电路处理，只补 `M/Q` 不够。另外他的数据里没有 `X` 实例。
- ④："每条差异要写明该哪个阶段改"：他的替代版已有（`Mismatch.stage/hint`），缺的是**我的**报告。
- ⑤："没有一条命令跑完全集"：`check_l1.py --all` 能批跑开发集；缺的是**正式提交用的** runner 和 manifest。
- 1.1 第 8 行："只有 matplotlib 临时图"：它已能输出 SVG；而且 Yaohui 12-03 已推了 Schemdraw 原型，缺的是团队几何约定、和 SVG 层验证接通、替换默认渲染。
- B："Qian、Yaohui 的文件夹里只有 README"：12-03 起 Yaohui 已有 `routing-schemdraw/`（路由选择、指标、Schemdraw 渲染、17 个测试）；Qian 仍只有 README。
- 1.3：Claude L1 那一列的数字来自**旧版**提示。
- 1.4："Claude 版 L1 还拿不到第 4 阶段的提示"：已经接通，新版跑了 17/20 后暂停。
- B："第 1、6 阶段要改署名"：范围应该扩大到第 1、2、3、4、6、8 步（见 D4）。

---


### A. 和我直接相关

#### ① 团队现在有两套 IR 格式，必须统一

| | Alessio `agents/ir.py`（`SCHEMA_VERSION` 0.1） | 我们 IR v0（`ir_version` 0.2） |
|---|---|---|
| 引脚名 | 大写：`D G S B`、`P N`、`C B E`、`A K` | 小写：`d g s b`、`p n`、`c b e [s]`、`a k` |
| MOS 体端 | 可以不写（教材图常省略） | 必须有 |
| BJT 衬底 | 放进 `params["substrate"]`，不算引脚 | 引脚 `s` |
| 数值 | `params` 里的字符串 | `value{raw, number}` |
| 电源/地 | `supply_nets`、`ground_nets`，按名字认 | `role` 提示带置信度，不合并网络 |
| 层次 | `hierarchy`（实例路径、子电路、端口映射） | 实例路径做 ID；`top`、`ports`、`globals` |
| 其他 | — | `source{file, sha256}`、`dialect`、`warnings` |

- 他的代码注释写着：这份格式**就是接口**，等我的解析器输出这个格式。第 2–8 阶段全部读他的格式。
- IR 改动由我批准，所以要我来定：以他的为准，还是保留我们的 0.2 再写转换器，或者两边合并。

#### ② 解析器：他的替代版有几处违反"宁可拒绝，不能出错"的原则
- `.model`、`.param`、`.include` 都**悄悄跳过**。`.include` 可能带进器件，跳过后连接关系可能是错的。
- 文件里没定义的子电路，一律当成"黑盒器件"（引脚 `p0, p1, …`），不报错。实测：我们 12 个 Analog Canvas 样本里，sky130 的 MOS/BJT **全被当成黑盒**，解析却显示"成功"。例如 `dtdv69ap92` 的 8 个 MOS 全是黑盒，`kcenscf4hr` 的 7 个也是。
- 名字像电源或地的网络（`vdd`、`vss`、`gnd` 等），在子电路内部也按全局网处理，不管作用域。
- MOS 的 N/P 和 BJT 的 NPN/PNP 只看模型名里有没有 `nmos`/`pfet`/`pnp` 之类的字样。
- 不支持 `J`、`F`、`E`、`G`、`H`，这点会报错，是对的。实测 `i2n-1040`（J）和 `i2n-236`（F）报错。
- 没有大小写冲突检查，也没有方言参数。

#### ③ 他的数据全是 `M`/`Q` 写法
- 189 个电路里的器件行：`M` 1256、`R` 213、`C` 111、`L` 29、`Q` 27、`D` 10、`I` 1。**没有一个 sky130 `X`**。
- 我们的解析器跑他的数据：**189 个全部失败**（188 个卡在 `.subckt`，1 个卡在 `M` 行）。
- 这回答了能力矩阵第 5 节第 3 点：`M`/`Q`/`D`/`L` 应该排在 sky130 `X` 之前做。`E`/`G`/`H` 要不要一起加，再定。

#### ④ 验证器：接口和规则都要对齐
- 他需要的接口：`verify(layout) → 通过/不通过 + 差异`。每条差异要写明该哪个阶段改（placement / routing / names），并附一条提示。我们的报告目前没有这两个字段。
- 他读的是**他的 `layout.json`**：`placements`、`ports`、`rails`、`labels`、`wires`。符号引脚坐标在 `ir.py` 的 `SYMBOLS` 里，和 Analog Canvas 内置符号一致。Mac 上做的验证器读的是临时的 `0.1-draft` 格式。**M1-B 和 Yaohui 定格式时，应该以他现成的 Layout 为起点，不要另起一套。**
- 规则冲突：

| 情况 | Alessio | 我们（`verifier.md`） |
|---|---|---|
| 引脚落在导线中段 | 算连上，不需要连接点 | 报 `ambiguous_t` |
| MOS 体端没画 | 不参与比较 | 四个引脚都要比较 |
| 同名标签 | 全图合并为一个网 | 全图合并（已列为 M1-B 待定） |
| 无点十字交叉 | 不连 | 不连（一致） |
| 是否读 `net` 字段 | 只用几何和文字（一致） | 只用几何和文字 |

- 他另外做了带类型的 VF2 图比较，作为第二道检查。我们的计划把 VF2 列为增强项。
- **没有人检查最终 SVG**：他和我们都只验证 layout。SVG 层要等第 8 阶段渲染器出来。

#### ⑤ 评估框架（我的 M5）基本是空的
- 没有一条命令跑完全集，也没有输出 `submission/manifest.csv`、记录每题交付来源（final / last_ok / baseline）的打包流程。
- 他的"改进率"写的是"有问题的 13 个电路里改进了 10 个"，分母不是全集。这和我们读书笔记的建议（所有比率按全集算，并写明分母）不一致。
- 教授要的训练/测试集划分他还没做，只有去重用的 `agents/eval/netlist_match.py`。这和我们计划第 4 节的去重工作重叠，可以接过来。

### B. 团队层面
- **报告署名**：状态报告写着"1. Netlist parsing (Zhaoting) · done"、"6. Verification (Zhaoting) · done"，实际是他的替代版。交给老师或写报告前要改成"stand-in by Alessio"，否则我们的贡献说不清。计划还要求每个人能解释自己模块的每段代码。
- **Qian、Yaohui 的文件夹里只有 README**（`members/Jan-Zhao11/`、`members/Yeyaohui11/`）。第 2、3 阶段已由 Alessio 代写；第 4、8 阶段只有替代版。
- **版权待确认**：仓库是公开的，`data/razavi_cmos96/original/*/figure.png` 是 Razavi 教材插图截图（96 个电路），`verified93` 里也有书页截图。需要查 AnalogGenie 数据集的授权是否允许再次公开转发。
- 课程公共测试集还没发布，目前所有结果都基于他自己的 189 个电路。
- 已检查：他的文件里没有密钥、邮箱或本机路径；`runs/llm_cache/`、`runs/llm_usage.jsonl` 已加入 `.gitignore`；单个文件都不超过 5 MB。

---

## 3. 文件结构

`members/alemarefanim/` 共 2442 个文件，代码约 9700 行，数据约 51 MB。标 ★ 的和我的接口直接相关，最值得细读。

```
alemarefanim/
├── README.md              安装；一条命令跑 20 个电路；各脚本的输出
├── DEVELOPMENT_PLAN.md    他的计划、各阶段状态、需要组员提供的接口
├── requirements.txt       networkx、matplotlib、numpy、python-docx、Pillow、jsonschema（resvg-py 可选）
├── agents/                流水线本体（66 个文件）
│   ├── ir.py              ★ 三份 JSON 的格式：netlist / structure / layout，以及符号引脚坐标 SYMBOLS
│   ├── spice.py           ★ 第 1 阶段替代版：SPICE → netlist.json
│   ├── pipeline.py        把 8 个阶段串起来跑一个网表；失败时回退
│   ├── examples.py        手写示例电路（5T OTA）
│   ├── graph/             第 2 阶段：typed_graph.py 带类型的器件-网络图，blocks.py 模块库，
│   │                      analysis.py 写 structure.json
│   ├── place/             第 3 阶段：initial.py 先出无坐标的计划再落到网格；order.py 列排序（重心法）
│   ├── loop/              第 4 阶段替代版 + L2 循环
│   │   ├── mocks.py       MockEnv：布线、指标、出图（PNG/SVG）的统一入口
│   │   ├── maze.py        迷宫布线（Lee + A*）
│   │   ├── text_place.py  文字/标签摆放
│   │   ├── evaluate.py    拥塞度、绕线率、对称/分组质量
│   │   ├── recommend.py   给 agent 的改进建议
│   │   ├── symbols.py     渲染用的教材风格符号
│   │   ├── gate.py        接受/拒绝门
│   │   └── loop.py、rule_agents.py、interfaces.py   L2 循环、纯代码评审/修改、Env 接口
│   ├── l1/                第 5 阶段：loop.py（提议→应用→布线→验证→门）；rule_agent.py（纯代码版）；
│   │                      model_agent.py（Claude 提议版）；claude_agent.py + workbench.py +
│   │                      mcp_server.py（Claude 通过 7 个工具自己操作）；prompts/
│   ├── verify/            ★ 第 6 阶段替代版：extract.py 从图读回网表（并查集），
│   │                      match.py 带类型的 VF2 比较，verifier.py 两者合起来 + 指标比较
│   ├── dsl/               编辑语言：15 个操作（MOVE、MIRROR、REORDER…），都改不了引脚连到哪个网
│   ├── rubric/            L2 评分细则 R1–R15 + 对称/分组正确性检查；rubric.yaml 放权重
│   ├── critic/、refiner/、judge/   L2 的视觉评审、LLM 修改、成对裁判，各带 prompt
│   ├── llm/               调用 Claude Code（claude -p）、缓存、费用记录
│   └── eval/              perturb.py 故意改坏副本；netlist_match.py 网表同构查重；
│                          评审/裁判校准；gallery_adapter.py 数据集适配；pages.py 生成网页
├── scripts/               18 个脚本：check_l1*.py 跑 L1；check_verify.py 验证检查；make_*_page.py 生成网页；
│                          make_status_report.py 生成状态报告；select_*、make_subset*、
│                          fetch_originals.py、to_spice.py 建数据集
├── tests/                 19 个测试文件，不调用模型
├── fixtures/five_t_ota/   一套完整的 netlist / structure / layout 示例
├── data/
│   ├── verified93/、razavi_cmos96/   每个电路有：original/<id>/（原网表 netlist.cir、原书插图 figure.png、
│   │                      Cadence 图、页码、端口）、spice/（转换后的 .sp）、png/、svg/、
│   │                      index.csv、gallery_check.csv、rubric_scores.csv、browse.html
│   ├── subsets/           proto20.json 和对应的文件夹
│   ├── SOURCES.md         数据来源审查
│   ├── PROGRESS.md        他的工作日志（2075 行）
│   ├── status_report.docx 状态报告
│   └── *.html、*.json     各次运行结果的网页和汇总
├── gallery-download/entries/   189 个电路的 Analog Canvas 原始条目（JSON）
└── runs/                  proto20 的运行结果：l1_check_proto20/（纯代码版）、
                           l1_claude_proto20/（Claude 版，每题的图、会话、尝试记录）
```

---

## 4. 待讨论清单

1. **IR 统一**：以 Alessio 的 `agents/ir.py` 为准，还是保留我们的 0.2 再写转换器，或者合并成新版本？涉及引脚大小写、MOS 体端是否必须有、BJT 衬底放在哪、数值格式、电源/地的表示方式。
2. **解析器优先级**：先支持 `M`/`Q`/`D`/`L`（他的 189 个电路要用），再做 sky130 `X`？`E`/`G`/`H` 要不要一起加？
3. **替代版和正式版怎么切换**：我的解析器和验证器做出来后，用什么标准替换他的 `agents/spice.py` 和 `agents/verify/`？例如先在 189 个电路上对比两边输出。
4. **验证规则冲突**：引脚落在导线中段算不算连上；MOS 体端没画时比不比较。要和 Alessio、Yaohui 一起定。
5. **layout 格式**：M1-B 以他的 Layout 为起点，我的验证器改读这个格式？
6. **验证器报告**：是否加上"该哪个阶段改"和提示字段，满足他的接口？
7. **SVG 验证**：等第 8 阶段渲染器出来，谁来定 SVG 的格式约定？
8. **评估框架**：manifest 和打包流程从零开始做；他的改进率分母要改成全集吗？
9. **训练/测试集划分**（教授新要求）：由谁做？要不要我接过来，和去重一起做？
10. **报告署名**：请 Alessio 把状态报告里第 1、6 阶段改成"stand-in by Alessio"。
11. **版权**：公开仓库里的教材插图截图是否允许，要不要改成只放链接或移出仓库？
12. **Qian、Yaohui 的分工**：第 2、3 阶段已经由 Alessio 代写，他们接下来做什么？要在周三同步时说清楚。
