# 进度记录 — Zhaoting Zhou

英文版：[PROGRESS_EN.md](PROGRESS_EN.md)。计划见 [plan/WORK_PLAN_CN.md](plan/WORK_PLAN_CN.md)。

## 当前阶段：M1（进行中；M0 两项产物待我批准）

### 已完成
| 日期 | 内容 |
|---|---|
| 2026-12-02 | 建好 `code/` 目录和 Python 环境（networkx、jsonschema、pytest） |
| 2026-12-02 | 手写测试电路 `rc_divider.sp` 和期望输出 `rc_divider.expected.json`（已人工核对） |
| 2026-12-02 | 最小解析器：读扁平网表（R/C/L/V/I）→ `netlist.json`；超出范围的写法直接报错，不悄悄丢掉；22 个测试通过；Codex 验收通过 |
| 2026-12-02 | 从 Analog Canvas 下载 12 个样本网表，放在 `code/tests/data/samples/` |
| 2026-12-02 | M0：统计 12 个样本的写法，写出方言文档和首版能力矩阵草稿 `code/docs/netlist_dialects.md`（待我批准） |
| 2026-12-02 | M0：读 Schemato 评估章节和 EEschematic 连接/评估方法，写读书笔记 `code/docs/eval_reading_notes.md`（指标定义、分母、未说明之处、对我们的 9 条建议；待我批准） |
| 2026-12-02 | M1-A：IR v0 草稿（`ir_version` 0.2）：说明 `code/docs/ir_schema.md`、JSON Schema `code/schemas/netlist.schema.json`、检查器 `python -m ir`（schema + 10 条交叉引用规则）、手写层次化样例；解析器改出 0.2 格式（含数值解析）；57 个测试通过；§8 已按建议定下 |
| 2026-12-02 | M1-A：解析器加网络 `role` 提示 `code/parser/roles.py`（按网名和是否顶层端口，带置信度，不影响连接；规则见 `ir_schema.md` §4.4）；样例同步；79 个测试通过 |
| 2026-12-02 | M1-C：最小验证器 IR 层 `code/verify/`（`python -m verify`）：只按几何和可见文字用并查集重建连接（T 接要连接点、十字无点不连、拆不拆段结果相同、共线重叠报错），与 IR 精确比较（open/short/wrong_pin、R/C/L 两端可互换、标签和外部端口）；RC 和 CMOS 反相器样例通过，故障全部检出；115 个测试通过。layout 输入格式是临时的，等 M1-B；SVG 层未开始。说明 `code/docs/verifier.md` |

### 已确定
- 每周三中午团队同步
- IR 格式改动由我批准
- 首版只出展平的原理图（暂定）
- 0 V 电流采样源先保留成普通电压源，不合并两边网络
- 顶层电路自动识别（没被调用的那个子电路），`--top` 只作手动指定
- IR v0（§8）：`nets` 用 `{pins, role}` 对象；`role` 在 M1 由解析器按端口名和连接填，带置信度；4 端 sky130 npn 衬底引脚叫 `s`；`ports` 按顶层端口顺序；网名撞车直接报错不改名

### 待办
- 和组员确定：共享代码放根目录 `src/` 还是各自文件夹
- 能力矩阵还剩 2 个待定点：`M`/`Q`/`E`/`G`/`H` 是否提前支持；sky130 引脚顺序（我在核对）
- 审读书笔记第 4 节的 9 条建议，决定哪些写进指标口径
- 和 Alessio 商量 LLM 阶段是否重复多次试验
- 周三同步时问组员布局还需要哪些器件字段（冻结 1.0 前）
- 和 Yaohui 定 M1-B：真实 layout/SVG 格式、引脚锚点怎么算、`verifier.md` §7 的 3 个点

### 发现
- Schemato 的 GED 分数没说图怎么建、有没有用器件类型/引脚标签；不带标签时 GED=1 也不能证明连接正确。EEschematic 的连线由网表直接生成，“正确性”怎么检查没写。我们的精确比较比两者都严，数字不能直接对比
- Analog Canvas 的网表把 MOS/BJT 写成 `X` 子电路实例（sky130 模型），整个电路包在 `.subckt` 里，节点名可能带 `+`/`-`，数值里有 `Ω`。M0 写方言文档时要处理。

## 下一步
M1-B（和 Yaohui 定几何与 SVG 约定）→ 换掉临时 layout 加载器、做 SVG 层；M1-D（真实联调一例 + 最小 runner）。
