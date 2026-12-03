# 给 Yaohui：渲染和布线要对齐的约定（2026-12-03）

- 用途：Zhaoting 和 Claude、Codex 讨论后，定下了渲染器和验证器之间的约定。这份清单列出你那边要改的地方，以及要你确认或回答的问题。请在第二节每个问题后面直接写你的回答（或在 Team 群里回复），Zhaoting 会把结论同步到 SHARED_WORK_CN.md。你可以现在就开始改，不用等周三。
- 完整背景和理由：[SHARED_WORK_CN.md](../Zhaoting-Zhou/notes/SHARED_WORK_CN.md) 第 2、3、5 节。

## 〇、和你 12-03 新提交（`d61c1bf`–`dd6e1eb`）的差异

你的 [Zhaoting_Yaohui_对齐清单.md](Zhaoting_Yaohui_对齐清单.md) 和 `GEOMETRY_CONTRACT_DRAFT.md` 里列的问题，大部分已经在 SHARED_WORK_CN.md 第 1–5 节定了。下面 5 处和你现在的实现不一样，以下面的决定为准：

| 项目 | 你现在的实现 | 已定的决定 |
|---|---|---|
| MOS 体端 | `prepare_mos_bodies` 把每个 D/G/S/B 都画出来 | B + M1（第 1 项决定 2）：接默认电源轨的体端省略不画，接到别处的必须画；不止一条地网（或电源网）时，NMOS（或 PMOS）的体端全部画。验证器会把省略的体端按默认电源轨补回再比较 |
| SVG 比例 | 每格 36 points（`inches_per_unit=0.5`） | 每格 10 单位 = `Layout.grid`（见下方第 1 条） |
| 元素 id | `cv-<kind>-<token>`，器件用 SHA-256 | `dev--M1` 这种可读格式，用 `--` 分隔，加 `<g>` 和 `data-kind`（见下方第 3 条）。你说的“同样顺序的同样输入，id 可复现；不保证重排后不变”可以接受 |
| 共用样例 | `examples/shared_fixture/`：1 个 R + 1 个四端 NMOS，手写 | 主样例用 five_t_ota，另加 `ok_body`（体端接源极，同一个器件既旋转又镜像），一共 6 个坏样例（第 3 项）。你这个小样例可以留作纯几何的小测试，但它体端全画，要按 B + M1 改 |
| 连接点 / T 接 | 已经按“T 接要有点、无点十字不连”实现 | 一致；细节见下方第 2 条 |

**马上要改的一处**：Zhaoting 的验证报告已经升到 0.2（`members/Zhaoting-Zhou/code/docs/verifier.md` 第 5 节），你的 `tests/test_shared_fixture.py` 里有两行还在读旧字段：
- 第 54 行 `ok['nets_matched']` 改成 `ok['metrics']['ir']['nets_matched']`；
- 第 57 行 `fault['errors']` 里的 `e['type']` 改成 `fault['diffs']` 里的 `d['kind']`。

我们用新格式跑过你的样例，结果和以前一样：正常样例 `pass`、4/4 网匹配、SVG `unverifiable`；缺点样例 `fail`，报 `ambiguous_t`。

你提的**标签引线**问题（引线画进了 SVG，但不在 `Layout.wires` 里），建议这样处理：引线只用来指示文字属于哪个挂接点，**不算导线，不参与连接**。在 SVG 里标 `data-kind="label-leader"`。引线不能碰到别的网的导线或引脚，碰到就报错。见第二节问题 8。

## 一、现在就可以改（Y3）

下面的文件都在 `routing-schemdraw/circuitviz/` 里。

1. **SVG 比例改为每格 10 单位**：现在是每格 36 单位（`alessio.py` 里的 `inches_per_unit=0.5`）。改成 SVG 坐标 = 格点 × `Layout.grid`（默认 10），y 向下；字号、线宽按同样比例缩小。
2. **连接点**：画点的规则写成一个共用函数，布线、渲染和 Layout 层验证都调用这一个函数，`Layout` 里不加 `junctions` 字段。你现在的 `_junctions`（同一网在一点上有 ≥3 个分支才画点，引脚也算一个分支）和定下的规则基本一致，**建议直接拿它当这个共用函数**。函数放在哪里，等公共代码位置定了再搬。规则是：
   - T 接（线端或可见引脚落在另一根线的中段）必须画点；
   - 两个线端正对相接不画点；
   - 四个方向都接通时画一个点；
   - 没有点的十字交叉不相连；
   - 一根直线被切成几段，结果不变；
   - “同一网的两根线只交叉、不相连”这种情况不在约定里，布线时避开。
3. **稳定 ID**：下面这些元素都要带唯一 id，用 `--` 分隔；复合图形用 `<g>` 包起来，并加 `data-kind` 标明是什么：

   | 元素 | id 示例 | `data-kind` |
   |---|---|---|
   | 器件 | `dev--M1` | `device` |
   | 可见引脚（引线端点） | `pin--M1--D` | `pin` |
   | 导线段 | `wire--VOUT--0` | `wire` |
   | 连接点 | `junction--12--8`（格点坐标） | `junction` |
   | 标签 | `label--VOUT--0` | `label` |
   | 端口 | `port--INP` | `port` |
   | 电源条 | `rail--VDD` | `rail` |

   编号规则要确定：同一个输入每次生成的 id 都一样。填充的端口点和连接点现在只靠半径区分，有了 `data-kind` 之后就不会认错。
4. **viewBox**：要包住所有可见内容的实际绘制范围，包括文字、线宽和线帽，四边各留至少 1 格，不允许内部裁剪。现有的 `figures/ota/five_t_ota.svg` 里 VDD 文字超出了 viewBox 顶边（顶边 y=−13.6，文字 y=−21.6），在 macOS 原生渲染下整段被裁掉。
5. **标签**：`NetLabel(x,y)` 是挂接点，必须落在一个可见引脚或导线上；器件旋转或镜像后，按 `pin_position` 重新取位置。文字放在哪里由渲染器决定；文字离挂接点远到容易看错时，加一条引线。
6. **共线重叠**：最终输出里不允许有正长度的共线重叠，导线和电源条都算。只共用一个端点、或一根直线正常分段，都可以。导出前请把同一网里重复的线段合并掉。
7. **体端**（第 1 项的 B + M1）：接默认电源轨的体端（NMOS 接地、PMOS 接 VDD）省略不画；接到别处的必须画。电路里不止一条地网时，所有 NMOS 的体端都画；不止一条电源网时，所有 PMOS 的体端都画。渲染时按 `Placement.show_body` 来。
8. **导出布线后的 layout**：`examples/alessio/run_five_t_ota.py` 现在只输出 SVG/PNG。请加一个功能，把布线后的 `Layout` 存成 `layout.json`（用 `agents.ir.save_json`）。共用样例要用你跑出的 five_t_ota 布线结果，审过后冻结。

**不用改的**：布线器内部挑候选方案的门槛（`MockEnv.verify` 的 `differences` / 短路数 / `exact`），以及 Alessio 的反馈循环，都继续用原来的接口。新的报告格式只用于最终验收。

## 二、请你确认或回答

1. **坐标容差**：建议引线端点、导线、连接点在 SVG 里必须**正好**落在 格点 × 10 上（只允许浮点误差，比如 1e-6）。可以吗？
2. **文字范围的基准**：判断文字有没有被裁时，用哪个渲染环境和字体为准（例如固定 `font-family`，再用某个库计算文字宽高）？这决定 `bad_text_clip` 这个坏样例怎么判。
3. **标签或端口落在没有点的十字交叉上**：建议当作有歧义，拒收。可以吗？
4. **id 里的网名编码**：网名里可能有 `.`、`+`、`-`（例如 `VCM-VGS22`）。建议：网名只含 `[A-Za-z0-9._+-]` 并且不含 `--` 时原样使用，否则做百分号编码。可以吗？
5. **共用连接点函数**：用你的 `_junctions` 当基础，你同意吗？
6. **验证报告格式 0.2**（第 5 项 (a)）：你那边需要读哪些字段？要点：
   - 状态取值 `pass/fail/unverifiable`；
   - 每条问题放在 `diffs` 里，带 `kind/layer/severity/stage`；
   - `stage` 取值 `parse/layout/route/render/unknown`；
   - 引脚写成 `{device, pin}`；
   - 两层各自独立判断。

   详见 `members/Zhaoting-Zhou/code/docs/verifier.md` 第 5 节。
7. **共用样例放哪里**：建议放到仓库根目录 `shared/fixtures/`（需要团队确认）；确认之前先放在 `members/Zhaoting-Zhou/fixtures/`。你同意吗？
8. **标签引线**：按第〇节的建议处理（不算导线、不参与连接、标 `data-kind="label-leader"`、碰到别的网就报错），可以吗？

## 二点五、共用样例已经做出临时版（请复核）

在 [members/Zhaoting-Zhou/fixtures/](../Zhaoting-Zhou/fixtures/README.md)，版本 0.1：
- `five_t_ota/ok/layout.json` 是**用你的 `SchemdrawEnv.route` 布的**（Alessio 的摆放，器件 id 改为 XM1–XM5，体端按 B + M1 全部省略）。请你复核这份布线；复核过后就冻结。
- `expected.svg` 是按约定写出的标准图（每格 10 单位，有 id、`<g>`、`data-kind`，器件画成简单框）。你的渲染器改完后，输出不用和它逐字节相同，只要通过同一套验证。可以对照它看 id 和 `data-kind` 的写法。
- 连接点用的是你的 `_junctions`（作为共用函数）。
- `ok_body` 是手工布线的：XM1 既镜像又旋转 90°，体端接源极要画出。用来测旋转和体端。
- 重新生成方法见那里的 README（需要你的 `circuitviz` 和 schemdraw 0.23）。

## 三、接下来的配合

- Zhaoting 这边手写 five_t_ota 和 `ok_body` 的真值、写出标准 SVG（器件画成简单框）、做 6 个坏样例。你提交布线后的 `layout.json`，并复核。
- 你的 SVG 不要求和标准 SVG 逐字节一致，只要求通过同一套验证。
- 第 4 项（真实电路联调）等你的 Y3 通过共用样例后再跑完整流程。
