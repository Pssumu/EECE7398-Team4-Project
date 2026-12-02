# 项目提案：基于网表的电路原理图自动生成

**EECE 7398 · Final Project Topic 2 · 小组成员：** Zhaoting Zhou、Qian Zhou、Yaohui Ye、Alessio Marella

## 1. 项目目标

输入 SPICE 网表，自动生成**电气正确**（器件、端子和 net 全部保留）且**便于阅读**的原理图，全程不需要人工指定元件位置。**Level 1** 要求摆放合理、信号路径清楚、标签清晰、线交叉和重叠少，连接关系与网表完全一致。**Level 2** 向 ISSCC/JSSC 论文和 Razavi 教材的画法靠拢：按 stage 分组、匹配器件对称、朝向一致、电源轨在上下两侧、偏置和输入输出标注清楚。

Analog Canvas 能导入连接关系，但摆放要由用户手动完成；cdl_gen 需要人工写好布局说明；EEschematic（ISCAS 2026）让多模态 LLM agent 完成整个任务。**我们的核心原则是把「谁和谁连」与「放在哪里」分开：** 连接关系由网表决定，交给确定性程序处理，因此正确性由程序结构保证；LLM agent 只负责摆放和呈现。

## 2. 技术方案

各阶段通过统一的 **JSON 中间表示（IR）** 传递数据，IR 记录每个器件的类型、坐标、朝向、分组和引脚到 net 的映射，因此每个阶段都可以检查、验证和做消融实验。

1. **网表解析（程序实现）：** 解析器件、端子（MOS 的 D/G/S/B、无源器件、电源）、net 和 `.subckt` 层次，结果作为验证用的标准答案。
2. **基于图的结构分析：** 构建去掉电源 net 的「器件—net」二部图，用子图规则识别差分对、电流镜、cascode、偏置网络和增益级，并从输入到输出做 BFS 确定信号流分列。规则识别不出的模块由 LLM 打标签。
3. **基于规则的初始布局：** PMOS 在上、NMOS 在下，输入在左、输出在右。它既是 baseline，也是兜底方案。
4. **L1 Placer agent：** 只调整位置和朝向，不改连接关系；调用 `render()`、`get_metrics()`、`check_connectivity()` 三个工具反复修改，直到指标达标或用完迭代次数。
5. **布线与渲染：** 基于网格的 Manhattan（A*）布线器根据网表连线，电源和偏置用电源符号和 net label 表示，输出 SVG。
6. **连接验证器：** 从图中反推网表，用图同构与解析结果比对。不通过就反馈给 agent，多次失败则退回 baseline。
7. **L2 Critic + Refiner：** 多模态 Critic 按照从教材画法总结的评分标准审查渲染图和指标，Refiner 据此修改 IR，每轮都重新布线和验证。

## 3. 评估方案

- **正确性：** 生成成功率；连接保持率（整图完全匹配和逐 net 匹配）。
- **Level 1 可读性：** 线交叉数、器件重叠、导线穿过符号、标签重叠、线长、拐弯数、面积。
- **Level 2 质量：** 信号流从左到右的比例、电源朝向、匹配器件的对称与对齐、分组紧凑度；与 Razavi 参考图比较，并做小规模 A/B 人工评分，同时用它检验 VLM 评审是否可靠。
- **消融实验：** 规则 baseline、加 L1 agent、再加 L2 美化、不做图分析四种配置对比，以 netlistsvg 作为外部 baseline，并整理有代表性的成功和失败案例。

## 4. 任务与分工

| 成员 | 职责 | 交付物 |
|---|---|---|
| **Zhaoting Zhou：基础设施与验证** | SPICE 解析器、IR 格式、连接验证器、评估框架、GitHub 仓库与 README | `parser/`、`verify/`、`eval/`；复现说明 |
| **Qian Zhou：结构分析与布局规则** | 建图、模块识别、信号流分层、规则布局、Level 2 风格规则、参考图收集 | `analysis/`、`placement/`；识别准确率 |
| **Yaohui Ye：布线、渲染与指标** | 教材风格符号库、Manhattan 布线器、SVG 渲染器、可读性与 Level 2 指标 | `route/`、`render/`、`metrics/` |
| **Alessio Marella：Agent 层** | L1 Placer agent、L2 Critic/Refiner 循环、prompt 与评分标准设计、VLM 评审 | `agents/`；prompt 库；迭代日志 |

第一周全员共同确定 IR 格式，并共同参与人工评分、测试集结果分析、报告和展示；每人撰写自己模块的报告章节。由于成绩按个人贡献调整，每个模块有唯一负责人，进度通过各自的 GitHub 分支和 PR 记录，报告附每位成员的贡献说明。

## 5. 时间安排

课程日程：讨论期 11/11–12/8，展示 12/9 和 12/11，最终报告 12/15 截止。

| 日期 | 里程碑 | 讨论时展示 |
|---|---|---|
| 11/10 – 11/16 | IR 格式和接口；解析器和建图；符号库；数据集处理 | 流程设计和 IR |
| 11/17 – 11/23 | 模块识别；规则布局；布线器、渲染器、验证器 → **baseline 端到端跑通** | baseline 原理图、连接验证结果 |
| 11/24 – 11/30 | L1 Placer agent；可读性指标；第一批测试集结果（感恩节，任务较轻） | Level 1 结果和失败案例 |
| 12/1 – 12/8 | L2 Critic/Refiner；Level 2 指标；人工评分；全测试集评估和消融；**12/8 代码冻结**、准备幻灯片 | Level 2 改进前后对比 |
| 12/9 – 12/15 | 项目展示；根据反馈修改；最终报告和 README → **12/15 前提交** | — |

## 6. 风险与应对

agent 不接触连接关系，所有输出都要通过验证器，且 baseline 始终可用，因此不合法的布局不会进入最终结果。大电路按子电路分块布局后在顶层拼接。可读性指标用参考图和人工评分交叉验证。如果 Level 2 效果不理想，我们会展示改进前后的对比并说明局限，这在作业要求中是允许的。

## 参考文献

[1] EEschematic, ISCAS 2026. [2] Automatic Analog Schematic Diagram Generation based on Building Block Classification and Reinforcement Learning, MLCAD 2022. [3] SPAR, IEEE TCAD, 1993. [4] Analog Canvas、cdl_gen、netlistsvg（GitHub）. [5] B. Razavi, *Design of Analog CMOS Integrated Circuits*, 2nd ed., 2017.
