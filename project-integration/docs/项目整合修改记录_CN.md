# project-integration 独立整合修改记录

日期：2026-12-05。目标：项目相关代码、正式流程、测试夹具和历史比较程序均从 `project-integration/` 内读取；本次改动不修改仓库中的其他目录。

## 目录与职责

| 目录 | 内容 |
|---|---|
| `netlist_ir/` | SPICE 解析、网表真值、角色和适配器。 |
| `agents/` | 结构分析、布局、L1/L2、规则、模型接口与流水线。 |
| `circuitviz/` | 布线、质量指标、Schemdraw、正式 SVG、局部接地和供电符号。 |
| `acceptance/` | 原网表与实际 SVG 的电气和几何验收。 |
| `scripts/` | 单题、批处理、数据处理、解析器比较及报告命令。 |
| `tests/data/team_fixtures/` | 共用验收夹具的本地副本和适配到本目录的构建脚本。 |
| `legacy/alessio_parser/` | 旧版解析器和 IR 的隔离快照，只用于历史对比。 |
| `legacy/zhaoting_verifier/` | 旧版验证器、IR 校验和 schema 的隔离快照，只用于历史测试。 |
| `legacy/PROVENANCE.json` | 快照的原始位置、提交和版本标识。 |

## 本次具体调整

1. 将测试需要的共用夹具复制到 `tests/data/team_fixtures/`，相关验收、正式交付与渲染测试改读本地副本。夹具数据和预期结果未重新生成；其中 `build.py` 和 `README.md` 已适配本目录路径，重新生成会改写夹具，使用前应和组员确认。
2. 将原解析器及其 IR 复制到 `legacy/alessio_parser/`。`scripts/pipeline/diff_parsers.py` 在隔离的 Python 子进程中加载该副本，计算解析器和 IR 文件的 Git blob 内容哈希，并核对保存的来源版本；无需读取外部成员目录或调用 Git。原始 `spice.py` 的 blob 为 `ff65b64871a1e4fe442151d909e29d1c47193501`，来源提交为 `d35ba50`。
3. 将旧版验证器、IR 和 schema 的必要副本放在 `legacy/zhaoting_verifier/`，供历史夹具测试使用。验证器来源提交为 `10efce7`，IR 和 schema 来源提交为 `31da64f`。正式项目仍使用 `netlist_ir/` 和 `acceptance/`，不会因为存放旧版而切换正式算法。
4. 调整 `scripts/reports/make_repo_bundle.py`，打包时包含 `circuitviz/`、`netlist_ir/`、`acceptance/`、`legacy/`、测试、脚本和文档，并复制当前依赖说明；默认输出为本项目内的 `results/runs/test_repo_bundle`，排除模型缓存与用量日志。
5. 调整独立运行测试：分别在没有同级 `members/`、`project/` 和 Git 的环境中测试正式交付、旧解析器对比及夹具构建脚本路径。更新 README 和模型、集成说明。

## 如何验证

在 `project-integration/` 中安装依赖：

```bash
python -m pip install -r requirements.txt
python -m pip install pytest
python -m pytest tests
python scripts/pipeline/diff_parsers.py --out /tmp/team4-parser-diff
```

最后一条命令在当前内置的 189 个开发电路上比较新旧解析器。原始历史记录为 188 个一致、1 个存在端口差异；请读取生成的 JSON 与 Markdown，不能把它当成独立测试集成绩。

本次在没有同级 `members/`、`project/` 或 Git 仓库的完整临时副本中运行全部测试：**559 项通过，4 条警告**。警告来自旧版非正式渲染示例中被隐藏且未验证的 MOS 体端。另在独立打包目录运行局部接地与 VDD 示例：IR 和 SVG 均为 6/6 网络通过，0 个错误和警告；本地快照的 189 电路对比仍为 188 个一致、1 个端口差异。历史解析器与 IR 的哈希检查及篡改拒绝也已单独测试。

示例交付，输出目录必须不存在或为空：

```bash
python scripts/delivery/deliver_schematic.py tests/data/netlist_ir/l2_reference_style.sp \
  --out results/runs/test_local_example --optimize --local-ground --local-supply
```

检查输出的 `delivery.json`、`attempt-*.json`、`layout.json` 和 `drawing.svg`；两个验收状态都必须是 `pass`。`--local-ground` 和 `--local-supply` 在 L2 之后尝试，安全检查不通过会保留对应的原电源轨。

## 依赖边界和限制

“源码位于本目录”指不从同仓库其他目录加载项目代码或夹具。Python 与 `requirements.txt` 中的第三方库仍需安装，尤其是用户要求使用的 Schemdraw。真实模型模式还需 Claude Code、有效账户和网络；可选的数据集获取命令也会访问外部数据源。规则模式示例无需 Claude。此次独立性验证不证明所有复杂电路都可交付，也不证明真实模型一定改善了图形。
