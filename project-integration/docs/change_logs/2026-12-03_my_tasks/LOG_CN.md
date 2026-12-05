# 更改日志：Zhaoting 个人任务 Z1、Z4–Z7 的前期实现（2026-12-03）

- 由 Claude 代 Zhaoting 完成；Codex 4 轮讨论和审核（run `20261203-080752-讨论-team4-zhaoting-的个人任务-z1-z11-哪些要-zhaot-adb21a`）。
- 范围：只做**不需要 Zhaoting 确认**的部分。需要她定的事项见 `members/Zhaoting-Zhou/notes/MY_TASKS_DISCUSSION_CN.md` 第 4 节。
- **还没 commit**，等 Zhaoting 审核。
- 没有改 Alessio 的任何文件（`agents/pipeline.py`、gate、`Fallback`、`verify` 都没动）。
- 测试：全套 469 个通过（原 431 + 新 38）。

## 1. 新增和修改的文件

| 文件 | 任务 | 做什么 |
|---|---|---|
| `agents/delivery.py` | Z4 | 交付链 `final → last_ok → baseline → none`（见第 2 节） |
| `acceptance/acceptance.yaml` | Z4 | 草案 0.1：批处理默认值（超时、agent）；交付规则和 SVG 层候选取值只作记录。JSON 语法（合法 YAML），不新增依赖 |
| `scripts/run_batch.py` | Z5 | 正式批处理（见第 3 节） |
| `agents/eval/report.py` | Z6 | 离线指标（见第 4 节） |
| `scripts/diff_parsers.py` | Z1 | Alessio 原版解析器和新解析器 + 适配器在 189 题上的差异回归 |
| `change_logs/2026-12-03_my_tasks/parser_diff.md/json` | Z1 | 差异回归结果 |
| `agents/eval/strict_match.py` | Z7 | 0.2 真值上的严格查重 + 变体列表 |
| `tests/test_stage_delivery.py`（原名 test_delivery.py，2026-12-04 为避开 Ye 的同名测试改名） | — | 28 个测试 |
| `tests/test_strict_match.py` | — | 10 个测试 |
| `.gitignore` | — | 加 `runs/batch_*/` |
| `CHANGELOG.md` | — | 顶部一条 |

## 2. 交付链 `agents/delivery.py`

1. **分两步**：
   - `run_stages`：按 `run_pipeline` 的顺序、门和 `Fallback` 跑；每个阶段一结束，立刻原子写入 `stages/<origin>.json`（版面带 `schema_version`、是否被保留 `kept`、实际输入 `input`、实际传下去的 `handed_on`）；指标随后另写 `.metrics.json`，量指标时被杀也不丢版面。
   - `finalize`：只读已提交的阶段文件。每个候选单独导出 → 渲染 → 读回 → 两层验收，出错只记在这个候选里；每个候选做完立刻写 `candidates/<name>.json`。`assemble()` 只读这些记录来选交付，不需要画图代码，所以 finalize 本身出错时也能用。
2. **交付规则写死在代码里**（`deliverable()`）：有本次 finalize 实际写出的 SVG（渲染前先删旧文件）、两层都 pass、没有错误、文件内容和记录里的 sha256 一致。配置文件改不了这条。开发用的"只看 IR 层"结果另记为 `ir_only_from`，永远不算交付。
3. **候选**：只取流水线实际保留的图（`kept` 直接取 `Fallback.passes` 的判定，不靠对象身份猜）；导出后版面完全相同、并且前一个已经顺利完成的候选，共用一张图和一份报告（`same_as`）；前一个失败的不共用，会重新画。
4. **和 `run_pipeline` 等价**：测试在 3 种正常情况和"门拒绝 L1 / L2 / 两者"3 种情况下，证明两者传下去的版面逐字段一致、内部回退次数一致。
5. **阶段指标在导出前的原始版面上量**：L1 问题数（L1 的目标）和 rubric 分数（L2 的目标）。原因：导出合并重叠会改变拐弯数（ag-140：9 → 0）。

## 3. 批处理 `scripts/run_batch.py`

1. **锁**：第一次运行时写 `lock.json`，之后永不修改。锁住：输入（复制到 `inputs/`，带 sha256）、agent、两个超时、验收配置快照（`acceptance.lock.yaml` 和它的 sha256）、运行代码的哈希（`agents/`、`acceptance/`、`netlist_ir/` 的 .py/.yaml/.json 和本脚本）、Python 和依赖版本、环境。之后的调用（包括 `--force`）只要有一项不符就退出，要求换批次名。git commit 和是否有未提交改动只作来源，每次调用记进 `invocations.jsonl`；用未提交代码建的批次标 `development: true`。
2. **目录里有旧文件但没有锁时拒绝**，防止把旧 runner 的结果当成新锁的结果。
3. **每次尝试一个永久目录** `attempts/<id>/<n>/`，不移动；做完后原子替换指针 `current/<id>.json`；结果和指针都带 `lock_id`，只认当前锁的结果。
4. **逐步子进程 + 超时**：阶段一个子进程（默认 300 秒）；三个候选各自一个 `finalize --only` 子进程（各 180 秒），一个卡住不影响别的；失败记进 `finalize_errors`。
5. **互斥**：`batch.lock`（`fcntl.flock`），同一批次同时只能有一个调用。
6. **运行中改代码**：阶段开始前、每个候选验收前、发布前都核对代码哈希；变了就停下，这次尝试留着诊断（`run_status: code_changed`），不以原锁发布。
7. **题目 ID 不区分大小写也不能重复**（macOS 文件系统分不清 `A.sp` 和 `a.sp`）。
8. **manifest 草案**：`circuit_id, run_status, delivered_from, delivered_file, ir_status, svg_status, fail_stage, fail_reason, runtime_s, result`；没交付时 `ir_status/svg_status/delivered_file` 留空；路径都相对批次目录；写 manifest 时核对交付文件还在、内容没变，否则标 `artifact_unavailable`。字段等共同部分 5(b) 和 Yaohui 确认。

## 4. 指标 `agents/eval/report.py`

- 所有比率的分母都是锁定清单的全集；拒收、崩溃、超时、没跑、旧格式结果都算未通过，不从分母去掉。
- 报：生成率；基线、L1、L2 各自的 IR 通过数和覆盖；流水线输出的 IR 通过率（完成的运行严格取它结束时的那张，没记录计 unknown；没跑完的从已存的图里取，单列）；SVG 可判定率、通过率；交付率（按候选记录重新核算，并核对交付文件仍在、sha256 不变）；`delivered_from`；`ir_only_from`（开发用）；回退分三种（`acceptance_switch`、`rescued`、`internal`）；逐网匹配带覆盖率；两段改进 × 两种指标（按实际输入和实际传下去的配对；L1 被拒时 L2 那段叫 `baseline->L2`），带配对数、配对改善率、全集改善率；耗时。

## 5. 查重 `agents/eval/strict_match.py`

- **exact**：器件和内部网可改名；MOS 的 d/g/s/b 分开；每张网三个独立标记（节点 `0`、外部端口、`.global`）；受控源保留控制它的电压源；只有 R/C/L 两端可换。`--ordered-ports` 另外保留端口次序（默认不保留，待 Zhaoting 定）。
- **variant**：Alessio 的 `netlist_match.py`（D/S 互换、忽略体端、合并电源名）认为相同、但 exact 不同的，列出来给人判断，不自动删。

## 6. 实测结果

**解析（Z1）**：189 题全部被新解析器和适配器接受。和 Alessio 原版 `members/alemarefanim/agents/spice.py`（git blob `ff65b648…`）比较器件、型号、引脚、连接、层级、端口、电源角色：188 题完全一致；唯一差异 ag-601，两个没接器件的顶层端口被去掉，警告 `unused_port`（等 Zhaoting 确认）。警告统计：`value_missing` 134 题，`model_not_defined` 3 题，`unused_port` 1 题。

**189 题，纯代码 L1/L2，每题 300 秒上限**（一次性脚本，IR 层，替身布线器 MockEnv）：

| | 通过 | 失败 | 超时 |
|---|---|---|---|
| 基线 | 164 | 22 | 3 |
| L1 输出 | 185 | 1 | 3 |
| L2 输出 / 流水线输出 | 185 | 1（ag-1093） | 3（ag-1080、ag-1108、ag-986） |

- 没有"基线通过、输出失败"的题；内部回退 0 次；门判 ok 而验收判 fail 的只有 ag-1093。
- 耗时：中位数 0.3 秒，总计约 25 分钟。
- 3 道超时题用 30 分钟上限重跑：ag-1080 370 秒（通过），ag-986 667 秒（失败），ag-1108 阶段 333 秒跑完（那次运行中途换了代码，验收结果作废）。

**proto20，新 runner**（`runs/batch_proto20/report.md`，不进 git）：见讨论文档第 2 节。SVG 层全部无法判定（Alessio 的 matplotlib SVG 不在白名单里，例如根元素 `width="936pt"`），所以正式交付 0/20，符合已定规则，等 Yaohui 的 Y3。

**查重（Z7）**：端口次序不算身份时，exact 3 对（ag-600≡ag-90、ag-858≡ag-376、ag-52≡ag-63，前两对跨数据集），变体 3 对；算身份时，exact 只剩 ag-376≡ag-858，其余变为变体。

## 7. Codex 审核记录

| 轮 | 结论 | 主要内容 | 处理 |
|---|---|---|---|
| 1 | 需要修改 | 讨论划分：8 个问题、7 个待确认（交付链要存阶段快照；门和验收判据不同；导出改变拐弯数；查重规则太松；回退计数；指标口径；Claude 版用旧解析器；差异回归） | 全部采纳；"改 `pipeline.py` 加回调"改为不改、用分阶段版（见讨论文档 D1） |
| 2 | 需要修改 | 审实现：重跑混入旧产物、续跑覆盖来源、交付规则可配置放宽、快照不原子、查重端口与 `0` 互斥、报告口径、等价测试不全、差异回归没用原版 | 全部修 |
| 3 | 需要修改 | 旧结果被新锁接收、ID 与管理目录冲突、锁没比依赖、重复 finalize 读旧 SVG、去重复用失败、报告兼容旧格式、L2 配对命名、`ordered_ports` 没贯通、日志过时 | 全部修 |
| 4 | 需要修改 | 第 3 轮 8 条中 6 条完全解决；剩 4 个：运行中改代码仍会混入结果、报告和 manifest 没核对交付文件、去重前没核对源图、ID 大小写冲突 | 全部修，并补测试（第 5 轮没有再请 Codex 复查） |

## 8. 已知问题（不影响现在的结论）

1. 第 4 轮的 4 个修复没有再请 Codex 复查，只有我们自己的测试（每条都有对应测试）。
2. 代码核对用的是"在边界检查哈希"，不是"从固定提交的只读快照运行"。正式批次建议在 commit 后、工作区干净时跑（锁里 `development: false`）。
3. 子进程每次重新加载代码，速度慢一点（proto20 约 4 分钟），换来逐题、逐候选的隔离。
4. 分阶段版和 `run_pipeline` 是两份逻辑：`run_pipeline` 以后要是改了，等价测试会失败，需要同步（讨论文档 D1）。
5. 现在的渲染器（Alessio 的 matplotlib）出的 SVG 全部无法判定，所以正式交付为 0，要等 Yaohui 的 Y3。

## 9. Zhaoting 的决定（2026-12-03）

- D1 = A：外层交付链算 Z4 完成，不改 `pipeline.py`。
- D2 = A：Y3 之前只报 IR 层，正式交付规则不变。
- D5：阶段超时 300 → 900 秒，改在 `acceptance/acceptance.yaml`（`batch.stage_timeout_s`）。`run_batch.py` 只从这里读默认值，所以没有别处要改。已有批次（如 `batch_proto20`）的锁里还是 300 秒，按锁规则不能续跑，正式批次要用新批次名。
