# L1/L2 模型与正式交付对接

## 做了什么

`scripts/deliver_schematic.py` 现在有三种互斥模式：默认不优化，`--optimize` 使用规则代理，`--model` 使用 Alessio 的 `ModelL1Agent`、`VisionCritic` 和 `LLMRefiner`。默认行为没有改变。模型模式使用现有 `ClaudeCLI`，而不是新的模型服务。

数据路径：SPICE → Zhaoting 的 0.2 真值解析器及适配器 → 初始布局 → Yaohui 的 SchemdrawEnv 布线和度量 → L1 模型提出几何编辑 → L1 门控 → L2 视觉检查和编辑建议 → L2 门控 → 导出 → 对原始真值做 IR 验收并检查实际 SVG → 通过才交付。模型只提出建议，不能绕过门控和最终两层验收；建议被拒绝或没有建议时，正常的回退候选仍可能通过并交付。

这使用的是 Alessio 的 `ModelL1Agent` 插拔接口，不是另一个自主运行的 `ClaudeL1` / MCP 工作台；后者目前仍使用自己的解析器和 MockEnv，不能视为已经对接。没有启用可选的 pairwise judge。

## 使用

从仓库根目录进入 `project`，在已安装 `project/requirements.txt` 和 `members/Yeyaohui11/routing-schemdraw/requirements-integration.txt` 的虚拟环境中：

```bash
cd project
python scripts/claude_account.py login
python scripts/deliver_schematic.py tests/data/netlist_ir/samples/ag-1605.spi --out /tmp/schematic-model-result --model
```

输出目录必须不存在或为空。先安装 Claude Code，并使用自己的账户登录；默认模型和 effort 沿用 `agents/llm/claude_cli.py`，可以用 `--model-name` 指定模型标识。真实调用可能消耗账户额度，并会将提示中的电路和布局信息以及 L1/L2 的 PNG 发送给模型；现有客户端会在 `project/runs/llm_cache/` 缓存提示和回复，并记入用量日志。确认输入可发送后再运行。

`--model --model-offline` 只使用已有缓存，不发起实时调用；缓存不命中会失败，不能当作已测试真实模型。正常无模型的规则模式仍是 `--optimize`。`--model` 和 `--optimize` 不能同时指定；`--recover-congestion` 可按原条件另行开启。

模型模式设置 L1 最多一轮、每轮最多尝试一个候选；L2 最多一轮、每次最多尝试一个批评和一个候选，但 L2 在接受修改后会重新检查，因此模型调用次数不保证为固定值。修改数和调用情况见输出目录的 `delivery.json` 中 `model_run`，门控记录见 `l1.jsonl` 和 `l2.jsonl`；accepted 是接受的编辑数量，不是质量保证。`delivered_from`、`ir_status`、`svg_status` 和每个候选的报告决定是否交付。模型不可用、离线缓存缺失、超时或格式校验失败时报告失败，不假装规则模式已经运行了模型。

## 已验证与仍需确认

- `tests/test_model_delivery.py` 注入假的模型客户端，保留真实的 L1、L2、SchemdrawEnv、SPICE 0.2 解析和双层验收；测试检查三种模型接口收到预期数据、实际尝试编辑、输出 PNG、产出 IR 和 SVG 验收通过的结果，以及模型出错时不交付。这个测试不访问真实模型，不能证明账号、模型名称或在线服务可用，也不能证明模型比规则模式更好。
- 模型看到的 PNG 是当前 Schemdraw 绘图后端，最终交付的 SVG 是正式 SVG 后端；字体、符号和几何可能不同。部分 MOS 体端在 PNG 中可能隐藏并给出警告；正式交付按照团队 B + M1 规则验收，不应把模型对 PNG 的观察当作最终 SVG 的电气验收。
- 还需要用有效账户做真实调用，并在独立测试电路上比较无优化、规则、模型三组的验收率、错误、交叉、线长、耗时和人工可读性；目前不能给出模型效果或泛化成功率。
