# 按 Proposal 对接 L1/L2 与正式交付

## 对团队的接口与默认行为说明

2026-12-03 起，单电路和批处理交付脚本默认使用 Alessio 的 `ModelL1Agent`、`VisionCritic` 和 `LLMRefiner`。这改变了此前“默认不运行代理”的行为。`--optimize` 显式选择规则代理，`--no-optimize` 跳过代理，`--model` 可显式选择默认的模型模式。实际模型运行可能产生账户用量，并发送网表、布局和图片；运行前须确认数据可以发送。使用现有 Claude Code 账户和 `agents/llm/claude_cli.py`，默认模型、缓存和认证方式不变；本变更不等同于已验证在线模型。

批处理的 `manifest.csv` 新增 `optimization_mode` 和 `model_fallback_reason` 字段；依赖固定列的脚本应更新。`delivery.json` 中 `optimization_attempted` 表示选用了优化模式，`optimized` 表示最终选择的图与基线布局不同；后者不代表人类可读性一定提高。模型失败但基线双层验收通过时，`delivered_from=baseline`，并在 `model_run.fallback_reason` 记录原因，不能计作模型优化成功。模式与模型回退均为明确可见的结果。

## 五项改进

1. **默认 L1/L2。** 默认模型模式；L1 最多 3 轮，L2 最多 2 轮，可用 `--l1-iters`、`--l2-rounds` 调整。存在提前停止条件，不保证每次都会调用或接受修改。L2 在接受修改后可能重新调用 Critic，因此调用次数不是固定值。
2. **模型失败回退。** 单次模型请求失败默认最多尝试 3 次，每次模型调用超时 45 秒，可用 `--model-attempts` 和 `--model-timeout` 调整。请求持续失败或模型图片无法生成时退回原始布线基线；基线必须通过原始网表 IR 和实际 SVG 双层验收才交付。失败原因、阶段、请求失败记录和调用统计写入 `delivery.json`，基线无法通过则 `delivered_from=none`。批处理另有每题硬超时（默认 240 秒）；如果硬超时先到、进程被终止，不能保证有时间执行回退，会明确报告 timeout 且不交付部分图片。
3. **统一模型与交付的图形来源。** 模型所看 PNG 由导出的正式 SVG 经 `resvg-py` 栅格化，不再通过另一套独立 PNG 绘图流程。SVG 图形一致，但不同系统的字体、缩放及查看器仍可能带来显示差别；最终以 SVG 实际验收为准。
4. **严格中间门控。** 正式单电路交付的 L1/L2 候选需要对导出布局和实际生成 SVG 分别执行与最终交付相同的 0.2 原始真值验收；已有短路即使没有增加，也不能作为新接受的候选。基础布局可能不通过验收，若能生成模型所需 SVG 则允许 L1 尝试修复；如果 SVG 无法生成，模型模式会回退并报告失败。若 L2 输入仍不通过，则阻止 L2 并标记 blocked，最终依然必须双层验收。旧 `run_pipeline` 的通用调用没有静默改变；正式入口显式启用严格模式。
5. **阶段产物。** 输出 `stages/netlist.json`、`netlist_adapter.json`、`structure.json`、`placement.json`（未布线）、`baseline.json`、`l1.json`、`l2.json` 和 `final.json`；未执行或失败阶段不会伪造文件，`stages/index.json` 标注 completed、failed 或 skipped。completed 只说明阶段已执行；已运行的布线阶段另有 `*.verification.json`，应检查两个验收状态。迭代候选和门控决定记录在 `l1.jsonl`、`l2.jsonl`。输出最终文件和逐候选报告仍由双层交付决定。

真实电路仍可能由于不支持的器件、布线问题或严格检查失败而无法交付。SVG 验收有白名单，指标和人类阅读体验仍需独立评估。

## 本机运行

在仓库根目录的 `project/` 中安装依赖，准备 Claude Code 并使用个人账户登录：

```bash
python -m pip install -r requirements.txt
python -m pip install -r ../members/Yeyaohui11/routing-schemdraw/requirements-integration.txt
python scripts/claude_account.py login
python scripts/delivery/deliver_schematic.py tests/data/netlist_ir/samples/ag-1605.spi --out /tmp/schematic-model-result
```

输出目录必须不存在或为空。可加 `--model-name 模型标识`；`--model-offline` 只读取客户端已有缓存，未命中后会尝试安全回退，不发起模型调用。要明确运行规则代理或仅验证基线，分别加 `--optimize` 或 `--no-optimize`。复杂布线的实验性标签回退仍需显式加 `--recover-congestion`。

正式交付仍使用可插拔 `ModelL1Agent`，并未接入独立的 `ClaudeL1` / MCP 工作台；没有启用可选 pairwise judge。真实在线 L1/L2 的可用性、质量提升、独立测试集和人工 A/B 仍需团队验证。
