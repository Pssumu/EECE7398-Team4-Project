# 共用样例（第 3 项）

决定和理由见 [SHARED_WORK_CN.md](../notes/SHARED_WORK_CN.md) 第 3 节，来源和版本见 [MANIFEST.json](MANIFEST.json)。**目前是临时版本（0.1）**，等 Yaohui 复核 `layout.json` 后冻结。

## 结构

```
five_t_ota/ok/            正常样例：所有文件齐全
five_t_ota/bad_*/         每个坏样例只放改动的那个文件 + expected_verify.json，其余用 ok/ 的
ok_body/ok/               体端必须画、旋转 + 镜像
ok_body/bad_extra_junction/
```

`ok/` 里的文件：

| 文件 | 是什么 | 来源 |
|---|---|---|
| `netlist.sp` | SPICE 源（sky130 `XM` 写法，`.subckt` 作顶层） | 手写 |
| `netlist.json` | 0.2 真值，验证都对照它 | 手写器件行，网和 role 由 `parser.roles` 生成 |
| `netlist.ir.json` | ir.py 0.1，给 Alessio 的下游 | 由 0.2 转换（适配器写好前在 `build.py` 里） |
| `layout.json` | 布线后的 Layout（冻结） | five_t_ota：Alessio 摆放 + Yaohui 布线；ok_body：手工 |
| `geometry.json` | 验证器现用输入（0.1-draft） | 由 `layout.json` 推出，连接点用共用函数 |
| `coords.json` | 标准 SVG 的坐标表（人工核对） | `build.py --draft-tables` 起草 |
| `expected.svg` | 标准 SVG：每格 10 单位、id + `<g>` + `data-kind`、器件画成简单框 | `write_svg.py` 只按坐标表写，不推算 |
| `expected_verify.json` | 应得的验证结果（报告 0.2） | 手写 |

## 重新生成

这是 `project-integration` 内的副本。构建脚本使用本目录的 `agents`、`circuitviz`、`netlist_ir` 和 `tests/fixtures/five_t_ota`；需要先安装本项目的第三方依赖。以下命令会重写本目录中的派生夹具文件，执行前请先备份并与组员确认：

```bash
cd project-integration
python tests/data/team_fixtures/build.py
```

- 默认只重新生成派生文件（`geometry.json`、`expected.svg`、坏样例）。
- `--route`：用 Yaohui 的布线器重新布 five_t_ota（结果要重新复核）。
- `--draft-tables`：重新起草 `coords.json`（要重新人工核对）。

## 测试

使用 integration 内的当前验收器运行：

```bash
cd project-integration
python -m pytest tests/test_acceptance_fixtures.py
```

## 还没定 / 待复核

- Yaohui 复核 `five_t_ota/ok/layout.json`（他的布线器输出）。
- `bad_text_clip` 的判断依赖字体和渲染环境，目前用估算的文字框（`build.py` 的 `CHAR_W/TEXT_H`）。
- 位置：周三确认后迁到根目录 `shared/fixtures/`。
- XM3、XM4 的方框贴在一起（Alessio 原摆放），不影响连接判断。
