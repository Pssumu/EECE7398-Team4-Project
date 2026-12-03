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
