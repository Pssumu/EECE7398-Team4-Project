# Yaohui 2026-12-05 改动的本地复现（2026-12-06）

复现对象：`origin/main` 的 `1edd830`（Yaohui 的 6 个 commit，`f86a75a`…`1edd830`）。
对照版本：`497769a`（他改动之前的 main）。
两份代码都在独立的 git worktree 里检出，不含任何本地修改（也不含 PR #3 的路径修复）。
Python 环境：`Final Project/.venv`，`schemdraw==0.23`。

## 结论一览

| 他声称的结果 | 出处 | 复现结果 |
|---|---|---|
| project-integration 全部测试：559 passed，4 条 MOS 衬底警告 | CHANGELOG 2026-12-05 | **一致**：559 passed、4 warnings、184 subtests |
| project/ 测试通过 | CHANGELOG | 509 passed（他文档里写的 497 / 506 是加入接地、电源测试之前的数字） |
| 参考风格电路：`pick=first` 线长 136、交叉 1、拐弯 4、评分 0.9391；`pick=best` 线长 112、交叉 1、拐弯 4、评分 0.9917；IR/SVG 都 6/6，4 条电源轨端点警告 | `docs/L2_REFERENCE_STYLE.md` | **完全一致**（`l2_reference_result.json`） |
| `--local-ground`：2 个接地符号，6/6 通过，剩 2 条 VDD 警告 | `docs/LOCAL_GROUND_SYMBOLS.md` | **一致**（`delivery_ground/`） |
| `--local-ground --local-supply`：2 个 VDD + 2 个地符号，6/6 通过，0 警告 | `docs/LOCAL_SUPPLY_SYMBOLS.md` | **一致**（`delivery_both/`），连跑 3 次输出的 SVG 字节相同 |
| 只用 `--local-supply` | — | 2 个电源符号，6/6 通过，剩 2 条地线警告（`delivery_supply/`） |
| ag-1605 真实 Claude L2：旧 0/6 接受，新 5 个候选接受 2 个，交叉 23→16 等 | `docs/L2_OPTIMIZATION_CN.md` | **无法逐字复现**，见下文 |

对比图：`compare_plain_vs_local_symbols.png`（左：普通电源/地轨；右：局部符号）。

## ag-1605

### 规则模式（确定性）

新旧两版用 `--optimize` 交付 ag-1605，结果完全相同：L2 没有产生任何尝试，最终交叉 23、线长 660、拐弯 34、面积 2274.14、评分 0.974536，IR/SVG 13/13，4 条警告（`ag1605_rule_old/`、`ag1605_rule_new/`）。

这组数字和 Yaohui 表格中"旧流程结果"一列**完全相同**，说明那一列就是 L2 没接受任何修改时的起点布局。

### 他那次实验为什么不能逐字复现

他用的是"已有真实 Claude 测试中的 ag-1605 布局和同一条已记录的 GRP 意见"、旧流程复用缓存回复、新流程 2 次实时回复。这些布局、意见和缓存都没有提交到仓库，也没有对应的脚本；而且模型回复每次都不同。所以只能做同口径的新一次实验，不能期待得到相同数字。

### 真实 Claude（新一次实验）

命令（两版各跑一次，同时运行，缓存为空，全部是实时调用）：

    python scripts/delivery/deliver_schematic.py tests/data/netlist_ir/samples/ag-1605.spi \
      --out <dir> --model --model-timeout 120

模型 claude-opus-5-5（medium），L1 最多 3 次迭代，L2 最多 2 轮。

| | 起点（规则模式，无修改） | 旧版 497769a | 新版 1edd830 |
|---|---:|---:|---:|
| L1 结束：交叉 / 线长 | 23 / 660 | 10 / 553 | 7 / 514 |
| L2 尝试 / 通过门控 / 采用 | — | 14 / 2 / 2 | 26 / 3 / 2 |
| 最终交叉 | 23 | 4 | 4 |
| 最终线长 | 660 | 470 | 486 |
| 最终拐弯 | 34 | 26 | 19 |
| 最终面积 | 2274.14 | 2268.41 | 2339.79 |
| L2 规则评分 | 0.9745 | 0.9785 | 0.9834 |
| IR / SVG | 13/13、13/13 | 13/13、13/13 | 13/13、13/13 |
| 验收警告 | 4 | 4 | 4 |
| 模型调用 / 估算费用 / 用时 | — | 11 次 / $1.02 / 263 s | 18 次 / $1.55 / 381 s |

图：`ag1605_start_vs_old_vs_new.png`（左：起点；中：旧版；右：新版）。

怎么理解：

- **两版都明显好于起点**，而且都通过了两层验收。在这一次运行里，旧版 L2 也接受了修改（交叉 10→4）。所以 Yaohui 文档里"旧流程 0 个被接受"只是他那次受限实验的结果，不代表旧版 L2 总是无效。
- **新版**：评分更高（0.9834 对 0.9785），拐弯更少（19 对 26）；但线长略长（486 对 470），面积略大（2340 对 2268）。模型调用多了约 60%，用时多了约 45%，这是"比较所有候选、反馈拒绝原因"的代价。
- **不能归因**：两版的 L1 代码完全相同（`git diff` 为空），但 L1 结果不同（交叉 10 对 7），说明 Claude 每次回答本身就有差异，L2 又是从不同的起点开始的。单次运行无法把差别归因于 Yaohui 的改动；要下结论，需要在多个电路上各跑多次。
- 新版图上 X1.XM10 / X1.XM11、X1.XM13 / X1.XM14 的器件名挤在一起，可读性仍有改进空间。现有指标没有把这种情况算作问题。

## 文件

- **`summary_CN.png`：所有复现结果的总图**（由 `make_summary_figure.py` 在本文件夹内生成）。
- `repro_l2_reference.py`：参考风格电路 first/best 对比脚本，参数是代码根目录和输出 JSON；同时输出 `l2ref_first.svg`、`l2ref_best.svg`。
- `l2_reference_result.json`：上面脚本的结果。
- `delivery_{plain,ground,supply,both}/`：参考风格电路四种交付（规则模式）。
- `ag1605_rule_{old,new}/`：ag-1605 规则模式新旧对比。
- `ag1605_model_{old,new}/` 和 `.log`：ag-1605 真实 Claude 新旧对比。

## 复现中发现的问题（不是 Yaohui 代码的问题）

- 第一次跑"两种符号一起用"失败，原因是我的 zsh 循环没有拆分 `$flags`，两个参数被当成了一个。改正后稳定通过。
