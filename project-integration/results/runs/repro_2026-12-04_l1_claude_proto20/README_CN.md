# L1（Claude 作为 agent）复现：proto20，2026-12-04

目标：在合并后的代码（分支 `zhaoting/integrate-ye-2026-12-04`：Alessio 的 project + Zhaoting 的改动 + Yaohui 的更新）上，
复现 Alessio 组会展示的 `data/l1_claude_proto20.html`。

> 2026-12-04 目录整理后：下文的 `data/` 输出现在在 `results/`，`runs/` 在 `results/runs/`；命令变为
> `python scripts/pipeline/check_l1.py`、`python scripts/pipeline/check_l1_claude.py`、`python scripts/reports/make_l1_claude_page.py`，
> 输出写到 `results/`。下文保留当时的路径。

> 本次的会话缓存已移到本文件夹的 `llm_cache/`（`results/runs/llm_cache/` 现在是第 2 次复现的）。要免费重放本次结果，把它放回 `results/runs/llm_cache/`。
> 第 2 次复现见 `../repro_2026-12-04_l1_claude_proto20_run2/README_CN.md`。

## 怎么跑的
- 设置与 Alessio 相同：`claude-opus-5-5`，effort `medium`，max-tries 60，4 个会话并行；Claude Code 2.1.332，订阅账号登录。
- Alessio 的会话缓存（`runs/llm_cache/`）不在仓库里，所以 20 个电路都是**全新的 Claude 会话**（不是重放）。
- 命令（在 `project/` 下）：
  ```
  python scripts/check_l1.py              # 纯代码 L1（对照组，确定性）
  python scripts/check_l1_claude.py       # Claude L1，20 个会话，约 6 分钟
  python scripts/make_l1_claude_page.py   # -> data/l1_claude_proto20.html
  ```
  脚本默认写到 `data/` 和 `runs/`，会覆盖 Alessio 的原始结果；跑完已把我们的结果挪到本文件夹，原始文件用 git 恢复。

## 本文件夹
- `l1_claude_proto20.html`：和 Alessio 同格式的页面（图片内嵌，可直接打开）
- `l1_claude_proto20.json` / `l1_check_proto20.json`：Claude L1 / 纯代码 L1 的数字
- `sessions/`：每个电路的 Claude 会话（每次工具调用）、中途看过的图、最终图
- `code_only_pictures/`：纯代码 L1 的 placed / l1 / l2 图

## 结果：总数（Alessio vs 本次）
| 指标 | Alessio | 本次 |
|---|---|---|
| 放置后问题数（起点） | 161.0 | 161.0 |
| Claude L1 后问题数 | 80.0 | 63.0 |
| 纯代码 L1 问题数 | 90.0 | 90.0 |
| 零问题电路数 | 11 | 11 |
| Claude 平均 rubric | 0.9497 | 0.9559 |
| 纯代码平均 rubric | 0.9447 | 0.9447 |
| 保持初始网格的电路数 | 18 | 12 |
| verify 通过数 | 20 | 20 |
| 费用估算（USD，订阅账号不实际扣费） | 3.23 | 4.7 |

## 逐个电路（问题数越少越好）
| 电路 | 难度 | 器件 | 放置后 | 纯代码 L1 | Alessio Claude | 本次 Claude | 保持网格（Alessio / 本次） |
|---|---|---|---|---|---|---|---|
| ag-59 | easy | 3 | 0 | 0 | 0 | 0 | 是 / 是 |
| ag-88 | easy | 7 | 0 | 0 | 0 | 0 | 是 / 是 |
| ag-120 | easy | 5 | 0 | 0 | 0 | 0 | 是 / 是 |
| ag-142 | medium | 10 | 4 | 3 | 4 | 3 | 是 / 是 |
| ag-148 | easy | 5 | 2 | 1 | 0 | 0 | 是 / 是 |
| ag-329 | medium | 11 | 0 | 0 | 0 | 0 | 是 / 是 |
| ag-364 | medium | 13 | 0 | 0 | 0 | 0 | 是 / 否 |
| ag-376 | easy | 8 | 1 | 0 | 0 | 0 | 是 / 是 |
| ag-389 | easy | 4 | 1 | 1 | 0 | 0 | 否 / 否 |
| ag-394 | easy | 4 | 0 | 0 | 0 | 0 | 是 / 是 |
| ag-413 | easy | 8 | 1 | 1 | 1 | 1 | 是 / 是 |
| ag-749 | easy | 7 | 4 | 0 | 0 | 0 | 是 / 否 |
| ag-1038 | easy | 8 | 3 | 2 | 2 | 2 | 是 / 是 |
| ag-500 | easy | 8 | 2 | 2 | 2 | 1 | 是 / 否 |
| ag-707 | easy | 4 | 0 | 0 | 0 | 0 | 是 / 是 |
| ag-740 | medium | 12 | 11 | 5 | 9 | 5 | 是 / 是 |
| ag-1041 | hard | 21 | 12 | 10 | 15 | 10 | 是 / 否 |
| ag-734 | hard | 21 | 27 | 20 | 9 | 8 | 是 / 否 |
| ag-1006 | hard | 23 | 32 | 20 | 20 | 15 | 是 / 否 |
| ag-983 | hard | 20 | 61 | 25 | 18 | 18 | 否 / 否 |

## 结论
- **纯代码 L1 完全复现**：合并后的代码对 20 个电路给出的 placed / l1 / l2 数字和 Alessio 一致（只有耗时不同），说明我和 Yaohui 的改动没有改变 L1 的起点和对照组。
  唯一差别在 gallery（数据集参考图，只测量、不参与 L1）：ag-413、ag-983 的参考图在新的严格规则下 verify 不通过（端口须接线；两个地网时 NMOS 体端须画出，规则 M1），这是 12-03 共同工作有意加的规则。
- **Claude L1 复现且略好**：问题数 80 → 63；没有一个电路比 Alessio 差；20 个全部 verify 通过、精确匹配网表；每个会话的重放结果和会话记录一致。
- **差别**：本次 Claude 更常打破初始网格（12 vs 18），用对齐换问题数。这是模型每次运行的随机差异；打破网格的电路（ag-364、ag-749、ag-500、ag-1041、ag-734、ag-1006）建议在页面上用眼睛看一下是否更好读。
- LLM 结果每次运行都会不同，"复现"指同一设置下结果在同一水平，而不是逐步完全相同。
