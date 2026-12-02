# 进度记录 — Zhaoting Zhou

英文版：[PROGRESS_EN.md](PROGRESS_EN.md)。计划见 [plan/WORK_PLAN_CN.md](plan/WORK_PLAN_CN.md)。

## 当前阶段：启动卡（基本完成）

### 已完成
| 日期 | 内容 |
|---|---|
| 2026-12-02 | 建好 `code/` 目录和 Python 环境（networkx、jsonschema、pytest） |
| 2026-12-02 | 手写测试电路 `rc_divider.sp` 和期望输出 `rc_divider.expected.json`（已人工核对） |
| 2026-12-02 | 最小解析器：读扁平网表（R/C/L/V/I）→ `netlist.json`；超出范围的写法直接报错，不悄悄丢掉；22 个测试通过；Codex 验收通过 |
| 2026-12-02 | 从 Analog Canvas 下载 12 个样本网表，放在 `code/tests/data/samples/` |

### 已确定
- 每周三中午团队同步
- IR 格式改动由我批准
- 首版只出展平的原理图（暂定）

### 待办
- 和组员确定：共享代码放根目录 `src/` 还是各自文件夹

### 发现
- Analog Canvas 的网表把 MOS/BJT 写成 `X` 子电路实例（sky130 模型），整个电路包在 `.subckt` 里，节点名可能带 `+`/`-`，数值里有 `Ω`。M0 写方言文档时要处理。

## 下一步：M0
统计样本网表的写法，写 `docs/netlist_dialects.md`，定首版支持和拒绝哪些写法。
