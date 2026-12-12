# 项目地图：代码、流程、结果和报告在哪里

2026-12-08 更新。英文版：[STRUCTURE.md](STRUCTURE.md)，两份内容相同。

这份文档写给组员和组员用的 coding agent：想找文件、结果或文档时先读这一页。
除非以仓库根目录（`Final Project/`）开头，下文路径都相对于 `project-integration/`。

## 1. 一张表找到位置

| 想找 | 去哪里 |
|---|---|
| 怎么安装和运行 | `README.md`（"Install"、"Run the whole system"、"L2 baseline"、"L2 learned rules" 几节） |
| 流水线代码 | `agents/`（入口：`agents/pipeline.py` 的 `run_from_spice`） |
| 画一个电路的原理图 | `scripts/delivery/deliver_schematic.py IN.sp --out DIR --optimize`（用 Claude 就换成 `--model`） |
| L2 规则和改动历史 | `docs/L2_RULES_CN.md` / `docs/L2_RULES_EN.md`；完整讨论记录 `docs/L2_RULES_DISCUSSION_CN.md` |
| 自动学规则实验 | `docs/L2_AUTO_RULES.md` |
| 数据划分（开发集 / 测试集 / 规则池） | `datasets/subsets/l2_rule_split.json` |
| L2 的测试集结果 | `results/runs/final-2026-12-07/`（baseline）、`results/runs/l2_auto_rules_2026-12-08/test_round3/`（自动规则，最新） |
| L2 的开发集结果 | `results/runs/l2_baseline_2026-12-07/` |
| L1 的结果和页面 | `results/*.html`、`results/*.json`、`results/runs/l1_*`、`results/runs/repro_2026-12-04_*` |
| 各阶段的状态报告 | `results/status_report.docx` |
| 工作记录和计划 | `docs/PROGRESS.md`、`docs/DEVELOPMENT_PLAN.md` |
| 每一次改动 | `CHANGELOG.md`（最新的在最上面） |
| 测试 | `tests/`（`python -m pytest tests`，不调用模型，共 622 个） |
| 不在仓库里的东西 | 第 7 节 |

## 2. 仓库根目录（`Final Project/`）

```
README.md  AGENTS.md  CLAUDE.md   仓库规则（Pssumu 维护）
plans-and-ideas/  references/     计划和论文（Pssumu 维护）
members/<github 用户名>/           每人一个文件夹；别人的文件夹只读
project/                          旧的共享代码，保留，不再开发
project-integration/              主项目，所有开发都在这里
```

## 3. 流程和每一步对应的代码

输入 SPICE 网表，输出验证过的原理图。排布、布线、测量和验证都由代码完成；agent（规则代理或
Claude）只提出修改建议，由代码里的门控决定保留哪些修改。

| 步骤 | 做什么 | 代码 |
|---|---|---|
| 1 | 把 SPICE 解析成网表 IR | `agents/spice.py`、`netlist_ir/`（连通性的标准答案） |
| 2 | 结构分析：差分对、电流镜、各级、电源 | `agents/graph/`、`agents/rubric/structure_lite.py` |
| 3 | 初始排布（先紧凑排布，失败再用正常间距） | `agents/place/initial.py` |
| 4 | 布线、指标、导线整理 | `agents/ye_render.py`、`circuitviz/`、`agents/loop/wire_tidy.py` |
| 5 | **L1**：可读性（重叠、交叉、长导线等） | `agents/l1/`（`loop.py`；`rule_agent.py`、`model_agent.py`、`claude_agent.py`） |
| 6 | 验证：从图里读回网表，和原网表对比 | `agents/verify/` |
| 7 | **L2**：按规则 R1–R15 做成出版风格（打开实验时再加上自动规则） | `agents/loop/`（`loop.py`、`gate.py`、`rule_agents.py`）、`agents/critic/`、`agents/refiner/`、`agents/judge/` |
| 8 | 渲染、验收（IR + SVG）、交付 | `acceptance/`、`agents/delivery.py`、`circuitviz/`（接地符号、短电源线） |

规则文件：`agents/rubric/rubric.yaml`（R1–R15，L1 和 L2 共用）、`agents/rubric/l2_rules.yaml`
（L2 专用覆盖）、`agents/rubric/l2_rules.py`（合并规则、算 L2 分数）、`agents/rubric/checks.py`
（代码检查）、`agents/rubric/structural.py`（SYM/GRP）。模型调用在 `agents/llm/`，其中
`split_guard.py` 负责挡住所有提示词里的测试集 id。

### 两个 L2 实验

| 实验 | 规则 | 怎么运行 |
|---|---|---|
| **L2 baseline**（默认） | 人工制定的 `rubric.yaml` + `l2_rules.yaml` | 什么都不用设 |
| **L2 自动规则** | baseline + `agents/rubric/l2_auto_rules.yaml`（从教材原图学到的 50 条规则） | `TEAM4_L2_AUTO_RULES=on`（或 `=<文件路径>`）；测试集评估用 `final_eval.py run --auto-rules on` |

自动规则**默认关闭**。代码在 `agents/rubric/l2_auto_rules.py` 和 `scripts/l2_auto/learn_rules.py`；
在同一组电路上对比两个实验用 `scripts/pipeline/compare_l2_experiments.py`。详见
`docs/L2_AUTO_RULES.md`。

### 脚本（都在 `project-integration/` 目录下运行）

| 文件夹 | 主要脚本 |
|---|---|
| `scripts/delivery/` | `deliver_schematic.py`（单个电路）、`batch_schematics.py`、`run_batch.py` |
| `scripts/pipeline/` | `final_eval.py`（测试集评估：freeze / run / score）、`compare_l2_experiments.py`、`check_l1*.py`、`check_judge.py`、`check_verify.py`、`verify_l1_claude_runs.py` |
| `scripts/l2_auto/` | `learn_rules.py`（自动学规则循环：select / run / status / prune） |
| `scripts/datasets/` | 构建数据集、规则池和数据划分（`rule_pool_*`、`rule_split_*`、`to_spice.py` 等） |
| `scripts/reports/` | 根据结果生成页面和报告 |

## 4. 数据（`datasets/`）

| 路径 | 内容 |
|---|---|
| `verified93/`、`razavi_cmos96/` | 开发集，共 189 个电路（网表、`spice/` 里的 SPICE 文件、教材原图） |
| `subsets/proto20.json`、`subsets/proto20/` | 开发集里的 20 个电路，快速检查用 |
| `subsets/l2_rule_split.json` | 冻结的数据划分：`development` 189 个、`test` 56 个（只用于最终评估）、`rule_pool` 401 个（规则只能从这里学） |
| `subsets/final_eval_freeze.json` | baseline 的冻结记录 `final-2026-12-07`（规则文件的哈希） |
| `subsets/l2_auto_freeze.json` | 自动规则实验的冻结记录 `auto-`、`auto2-`、`auto3-2026-12-08` |
| `rule_pool/` | 规则池的元数据（`candidates.csv`、`audit.csv`、`pilot.csv`）、`induction/`（人工从 24 张图归纳）、`checks/`、`auto_rules_ledger.json`（自动学规则用过的 150 个电路，不再复用） |
| `gallery-download/`、`SOURCES.md` | 电路的来源 |

测试集规则：不要打开测试集的原图和网表，不要根据测试集结果调代码或规则。调试一律用开发集或规则池。

## 5. 结果（`results/`）

每次运行在 `results/runs/` 下有自己的文件夹，旧的不删。有 README 的文件夹，里面有详细说明。

| 文件夹 | 内容 | 数据 | 关键结果 |
|---|---|---|---|
| `runs/l2_auto_rules_2026-12-08/` | L2 自动规则：第 1–3 批学习（`log.jsonl`、`rules_final.yaml`）和第 1–3 轮测试（分数、匿名相似度评分） | 规则池（学习）、测试集 56 | 第三轮：相似度 baseline 3.00、自动规则 3.02（满分 5），没有可测量的提升 |
| `runs/l2_baseline_2026-12-07/` | L2 baseline：开发集 189 规则模式（`dev_fix3`）、random10 的 Claude 运行、Alessio 代码在 random10 上重跑、四组对比 | 开发集 | 开发集 189：普通交付 / 标签恢复 173/16，l2_rubric 0.9741，SYM/GRP 7/23 |
| `runs/final-2026-12-07/` | L2 v1 测试集评估：三组（main 规则模式、新代码规则模式、新代码模型模式 + judge），提示词日志，配对检查 | 测试集 56 | l2_rubric 0.900 / 0.933 / 0.941 |
| `runs/judge_calibration_2026-12-07/` | 用已知答案的图对校准 L2 的看图裁决（judge） | 开发集 | 20 对里 19 对选中原图 |
| `runs/repro_2026-12-04_l1_claude_proto20/`、`..._run2/` | 两次复现 Alessio 的 L1 Claude 结果 | proto20 | |
| `runs/l1_check_proto20/`、`runs/l1_claude_proto20/` | 逐电路的 L1 运行：规则代理的图（排布 / L1 / L2）；Claude 代理的图、会话和尝试记录 | proto20 | 页面 `results/l1_check_proto20.html`、`results/l1_claude_proto20.html` |
| `runs/l1_compare_2026-12-04/` | 两张 L1 并排对比图 | 开发集 | |
| `runs/verify_l1_claude_runs/` | 对三次 L1 Claude 结果的独立正确性检查（`README_CN.md`） | proto20 | |
| `runs/integration_ir/` | 10 个样例电路上的 IR 整合检查（网表、结构、排布、验收 JSON） | 样例 | |
| `results/` 顶层的 `*.html`、`*.json` | L1 阶段的检查页面（自包含）和数据 | proto20 | |
| `status_report.docx`、`report_figs/` | 各阶段的状态报告 | | |

各处通用的字段：**普通交付**（ordinary）= 没用标签恢复就交付了；`l2_rubric` = 用 baseline 规则算的
L2 分数；SYM / GRP = 对称 / 分组故障（越少越好）。

## 6. 文档（`docs/`）

| 文件 | 内容 |
|---|---|
| `STRUCTURE_CN.md` / `STRUCTURE.md` | 本页（中文 / 英文） |
| `L2_RULES_CN.md` / `L2_RULES_EN.md` | L2 规则、L2 怎么用规则、每次改动和结果（给组员的总结） |
| `L2_AUTO_RULES.md` | 自动规则实验：设计、怎么运行和对比、接入点、数据、结果 |
| `L2_RULES_DISCUSSION_CN.md` | L2 完整讨论记录 |
| `L2_OPTIMIZATION_CN.md`、`L2_REFERENCE_STYLE.md` | 早期的 L2 笔记（2026-12-05 的优化与验证；参考图启发的候选选择） |
| `LOCAL_GROUND_SYMBOLS.md`、`LOCAL_SUPPLY_SYMBOLS.md` | 接地和电源符号的画法约定 |
| `DEVELOPMENT_PLAN.md`、`PROGRESS.md` | 各阶段的计划和状态；工作记录 |
| `MODEL_TESTING_EN.md` | 在另一台电脑上用真实 Claude Code 账号测试模型流程 |
| `ISSUES_CN.md` 和其他 `*_CN.md` 说明 | 已知问题清单和中文说明 |
| `contracts/`、`change_logs/` | 约定的数据格式；每项工作的详细记录 |

## 7. 不在仓库里的东西（以及原因）

仓库是公开的，所以教材原图和任何展示原图的内容都不上传 GitHub，模型缓存也只留在本地。这些
只在作者的电脑上，需要时找 Zhaoting 要。

| 内容 | 原因 |
|---|---|
| 教材原图 `datasets/rule_pool/figures/`、`pairs/`；网表缓存 `datasets/sources/` | 版权；下载脚本在 `scripts/datasets/` |
| 自动规则的组内报告（PDF，中英文各一份，56 个测试电路和教材原图并排） | 含教材原图 |
| 三轮自动规则测试和画图改动的验收页（HTML） | 含教材原图 |
| 自动学规则循环的画图（`results/runs/l2_auto_rules_*/*/work/`）和 518 个中间版本规则 | 画图里有原图；中间版本只是过程记录（每批的最终规则在仓库里） |
| `results/runs/final-2026-12-07_local/`、`claude_l1l2_random10_2026-12-06/`、`repro_2026-12-06_yaohui/`、`judge_calibration_2026-12-07/pictures/` | 含教材原图 |
| `results/runs/llm_cache/`、`results/runs/llm_usage.jsonl` | 模型缓存 |

## 8. 新东西放哪里

| 新增 | 放在 |
|---|---|
| 代码 | `agents/` 下对应的子文件夹；L2 规则放 `agents/rubric/` |
| 脚本 | `scripts/<分组>/` |
| 一次运行的结果 | `results/runs/<名字>_<日期>/`，附英文 README；不写本机路径，不放教材原图 |
| 文档 | `docs/`，并在 `README.md` 和本页第 6 节加链接 |
| 测试 | `tests/test_*.py`，不调用模型 |
| 新的实验 | 默认关闭、显式打开；逻辑放进自己的模块，共用文件只加关闭时不起作用的接入点；冻结记录和 baseline 的分开；用开发集 189 证明 baseline 没变 |
| 每个改动 `project-integration/` 的提交 | 在 `CHANGELOG.md` 最上面加条目；新文件夹写进 README 的 "Layout" 一节和本页 |

改动只能通过分支 + PR 进入 GitHub。
