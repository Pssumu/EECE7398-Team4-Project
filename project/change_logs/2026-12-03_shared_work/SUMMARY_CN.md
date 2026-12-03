# SHARED_WORK 总结：公共部分做了什么，各自下一步做什么

- 日期：2026-12-03
- 读者：Zhaoting、Yaohui、Alessio
- 范围：`members/Zhaoting-Zhou/notes/SHARED_WORK_CN.md` 第 1–5 项里不需要 Yaohui 先确认的部分。代码全部在 `project/`，没改任何人的 `members/` 文件。
- 细节：
  - 改动报告：[REPORT_CN.md](REPORT_CN.md)
  - 逐条日志：[LOG_CN.md](LOG_CN.md)
  - 英文版：[SUMMARY_EN.md](SUMMARY_EN.md)

## 1. 一句话

`project/` 现在有一条完整的正式流程：

SPICE → 0.2 真值 → 适配器 → Alessio 的摆放和布线 → 导出 → 两层最终验收（IR 层 + SVG 层）

真实电路 ag-1605 在 IR 层 13/13 网精确匹配。431 个测试全部通过。Codex 做了 7 轮独立验收，剩 2 个影响有限的已知问题（第 5 节）。

## 2. 五项的状态

| # | 项目 | 做完了什么 | 还差什么 |
|---|---|---|---|
| 1 | IR 定稿 | <ul><li>解析器 `netlist_ir/parser.py` 支持 v1 器件范围（`.subckt` 展平、sky130 `XM/XQ`、`M/Q/D`、`.global`、`.model`），不支持的写法报原因码。</li><li>检查器 `netlist_ir/check.py`。</li><li>适配器 `netlist_ir/adapter.py` 把 0.2 转成 `agents/ir.py`。</li><li>Alessio 代码的 8 个更新点全部落实。</li></ul> | 第 4 项后半段通过后冻结 IR 1.0 |
| 2 | 几何和 SVG 约定 | <ul><li>唯一的连接点规则 `agents/junctions.py`，布线、渲染、验收共用。</li><li>T 接要有点；同网两线交叉要有点。</li><li>SVG 层验证器 `acceptance/svg.py`，只接受白名单内的写法。</li></ul> | 剩余条目、字体基准，周三和 Yaohui 定 |
| 3 | 共用样例 | 用解析器和适配器重新生成真值，和手写版完全一致；8 个用例两层结果都符合预期 | Yaohui 复核 `layout.json`；确定样例放哪里 |
| 4 | 真实联调 | 前半段：ag-1605 从 SPICE 跑到 IR 层验收，13/13；12 个样本里 8 个通过，3 个按规则拒收，1 个（tapx4d26wf）因替身布线器不通过 | 后半段：Yaohui 的布线 + `SchemdrawEnv` 渲染 → SVG 层验收 |
| 5 | 两人的接口 | (a) 报告格式 0.2：每层 `pass / fail / unverifiable`，`diffs` 每条带 `layer`、`severity`、`stage` | (b) 按决定推迟到 Z5 前 |

## 3. 现在可以直接用的东西

| 要做什么 | 用什么 |
|---|---|
| SPICE → 0.2 真值 | `from netlist_ir import parse_file` → `parse_file(path, top=None)` |
| 0.2 → 下游的 Netlist | `from netlist_ir.adapter import to_netlist`（v1 画不了的电路抛 `AdapterError`） |
| 跑完整正式流程 | `agents.pipeline.run_from_spice(path, env)`：返回真值、各阶段结果、导出后的版面和验收报告 |
| 最终验收（命令行） | `python -m acceptance netlist.json layout.json [--svg drawing.svg] -o report.json`；`layout.json` 可以是 `agents/ir.py` 的 Layout，也可以是验证器格式 |
| 退出码 | 0 = 通过，1 = 有层不通过，2 = 无法验证（含输入读不了），3 = 验证器自身崩溃 |
| 放连接点 | `agents.junctions.junctions(netlist, layout)`。**布线和渲染都要用它**，不要自己算 |
| 第 4 项前半段 | `python scripts/integration_ir_half.py [PATH.spi]` |
| 跑测试 | `cd project && python -m pytest tests` |

规则文档在 `project/docs/contracts/`：
- `ir_schema.md`：0.2 格式；
- `netlist_dialects.md`：支持的 SPICE 写法；
- `verifier.md`：报告格式、diff 种类、SVG 白名单。

## 4. 大家都要遵守的约定

1. **验收只对照原始 0.2 真值**，不对照适配器转换后的 Netlist。
2. **连接只看几何和图上写的名字**，不看导线自带的 `net` 字段。
3. **连接点**：同一张网上，3 条或以上的臂相交的地方画点（T 接、四通）；同网两线在中段交叉也要画点。不同网之间永远不画点。
4. **MOS 体端（B + M1）**：体端可以不画，但前提是它接在默认电源轨上（NMOS 接唯一的地，PMOS 接唯一的电源）。电路里有多条地或多条电源时，全部都要画。外部端口只接隐藏体端时，不要求画端口标签。
5. **SVG 输出**（Yaohui 的渲染器要照做）：
   - 每个电气图元都放进 `<g data-kind="wire|rail|pin|junction|port|label|device">`，id 全文唯一，id 编码规则见 `acceptance/convert.py` 的 `enc`。
   - 器件组的 `data-type` 必须写带极性的值（`nmos`、`pmos`、`npn`、`pnp` 等）。
   - 只用白名单内的元素、属性和写法（`acceptance/svg.py` 文档开头有完整列表）。白名单以外的写法一律判"无法验证"。
   - 坐标 = 格点 × `data-grid`，y 轴向下；文字按 DejaVu Sans 测量。
6. **改 `project/` 的每个 commit**，都要在 `project/CHANGELOG.md` 顶部加一条记录。

## 5. 已知问题（首版先不修）

1. 标签引线只和别网引脚的外端比较；引线搭在引脚线中间时不报。只影响 SVG 层的可读性。
2. 一串电阻全部反着画时，比较会误判断路加短路。我们自己的流程按引脚名画，不会出现。
3. tapx4d26wf 在替身布线器下不通过，要等正式布线器。
4. SVG 层的容差、字体、引脚取外端、标签引线、白名单都是首版候选，等 Yaohui 用样例确认后冻结。

修法写在 [REPORT_CN.md](REPORT_CN.md) 第 7 节。

## 6. 各自下一步

**Yaohui**
1. 用共用样例确认 SVG 层的候选做法：
   - 坐标容差 `1e-6`（画布坐标）；
   - 字体 DejaVu Sans（matplotlib 自带 Version 2.35）；SVG 里写 `sans-serif` 时会给警告 `font_assumed`，是否要求明确写 `DejaVu Sans`；
   - 引脚取引线外端；
   - 标签引线可以碰到什么，一格文字间距是不是正式门槛；
   - 白名单。
2. 布线器和渲染器改用 `agents/junctions.py` 放点（或者把同样的规则加进你的 `_junctions`），SVG 按第 4 节第 5 条输出。
3. Y3 完成后，和 Zhaoting 跑第 4 项后半段：ag-1605 → 布线 → `SchemdrawEnv` 渲染 → `python -m acceptance ... --svg`。

**Alessio**
1. 你的代码在 `project/` 里的改动见 [REPORT_CN.md](REPORT_CN.md) 第 3 节，主要有：
   - 体端规则 B + M1；
   - 端口必须接上；
   - T 接要有点；
   - `load_json` 校验更严；
   - **R15 评分改了**：去掉了"对比画法"的加分，和摆放、验收统一。
   L1/L2 门槛比以前严一点。
2. 用图库评估时，排除或单列 `data/gallery_known_issues.json` 里的 13 题。
3. 新的正式入口是 `run_from_spice`。旧的 `agents/spice.py` 只留给数据集脚本和现有测试用。

**Zhaoting**
1. 确认 [REPORT_CN.md](REPORT_CN.md) 第 5 节剩下的几点：`value_missing` 警告、`unused_port`、M/Q 支持、选题 ag-1605、导出步骤、样例里 `"D"` 改 `"d"`、R15。
2. 同步 `SHARED_WORK_CN.md` 的状态表。
3. 周三和 Yaohui 定第 2 项剩余条目和样例位置。第 4 项两段都通过后，冻结 IR 1.0 和报告 1.0。
4. 有空时修第 5 节的已知问题 1、2。
