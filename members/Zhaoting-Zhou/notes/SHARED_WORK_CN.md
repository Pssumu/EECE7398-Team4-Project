# 两人共同部分：Zhaoting + Yaohui

- 用途：记录分工文档第一节“两人共同”的 5 项工作，包括解释、我的想法和已定的决定。
- 来源：[Team4_两人分工_Zhaoting_Yaohui.md](Team4_两人分工_Zhaoting_Yaohui.md) 第一节；2026-12-03 和 Claude 讨论。
- 维护方式：Zhaoting 在每项的“我的想法 / 决定”里更新。Claude 新开对话时先读这个文件。
- 状态标记：`未开始` / `讨论中` / `已定` / `完成`

## 总览

流水线：

```
SPICE 网表 → [Zhaoting] 解析 + 适配 → netlist → 结构分析 → 布局 → [Yaohui] 布线 + 渲染 SVG → [Zhaoting] 两层验证
```

这 5 项都是在定两人之间的约定：双方读写同一批文件，格式和画法要先说定，之后才能各自并行开发。

| # | 项目 | 主要由谁起草 | 状态 |
|---|---|---|---|
| 1 | IR 定稿 | Zhaoting（批准人） | 已定，已实现（`project/netlist_ir/`，PR #1）；待第 4 项后半段通过后冻结 1.0 |
| 2 | 一页几何和 SVG 约定 | 两人一起 | 讨论中（5 条已定并实现，Yaohui 的答复按首版候选实现；SVG 白名单、字体基准、标签引线规则待 Yaohui 确认） |
| 3 | 共用样例 | 两人一起（依赖 2） | 临时版 0.1 已做出，project 的解析器和适配器重新生成结果一致，两层验证全部符合预期；待 Yaohui 复核 `layout.json`，位置待确认 |
| 4 | 真实联调一题 | 两人一起（依赖 1–3） | 前半段完成（ag-1605 IR 层 13/13）；后半段等 Yaohui 的 Y3 |
| 5 | 两人的接口 | Zhaoting 起草，Yaohui 确认 | (a) 已定并实现（报告 0.2，`project/acceptance/`），待 Yaohui 确认；(b) 放到 Z5 前 |

顺序（2026-12-03 Zhaoting 同意）：先定 5(a) → 周三和 Yaohui 过 2 的剩余条目（至少坐标容差）和 3 的位置 → 做 3（Yaohui 同时做 Y3）→ 跑 4。第 4 项分两段：前半段在解析器（`.subckt`、`XM`）和适配器完成后，只跑到 IR 层验证；后半段在 Y3 通过第 3 项样例后跑完整流程，两段都过才冻结。5(b) 放到 Z5 批处理前。

---

## 1. IR 定稿

**IR 是什么**：IR 指流水线各步之间传递的数据格式。Alessio 的 `members/alemarefanim/agents/ir.py` 定义了三个文件：

| 文件 | 回答的问题 | 谁写 |
|---|---|---|
| `netlist.json`（`Netlist`） | 什么和什么相连。这是真值，之后不能改 | 解析器（Zhaoting） |
| `structure.json`（`Structure`） | 每个器件起什么作用（差分对、电流镜等） | 结构分析（Alessio 的代码） |
| `layout.json`（`Layout`） | 每个东西画在哪里（坐标、旋转、导线） | 布局和布线（Yaohui） |

**现状**：现在有两套 netlist 格式。
- Alessio 的 `ir.py` 里的 `Netlist`（schema 0.1），下游代码全部用它。
- Zhaoting 的 `netlist.json` IR v0（`ir_version` 0.2，见 `code/docs/ir_schema.md`），规则更严格：层次路径、`.global`、端口顺序、完整引脚。

**方案**：下游接口继续用 `ir.py`，网表内容以 Zhaoting 的解析器为准。中间由适配器（Z2）把 Zhaoting 的格式转换成 `ir.py` 的 `Netlist`。

**要定的规则**：
1. 字段对应：例如 `globals` 加上电源角色，对应 `supply_nets / ground_nets`；层次信息对应 `hierarchy: list[Instance]`。
2. MOS 体端：~~首版要求必须带上 B 并画出来~~ → 已改，见下方“决定”第 2 条（按教科书省略接电源轨的体端，其余画出，全部验证）。
3. 无法无损表示的输入一律明确报失败，例如四端 BJT（`ir.py` 只有 C/B/E）、未知极性。
4. 作用域按方言和 `.global` 判断。电源角色只用来决定画什么符号，不影响连接关系。

**我的想法**：

（待填写）

**决定**：

1. **v1 支持的器件**（2026-12-03 Zhaoting 同意）：四端 MOS（n/p）、R/C/L/V/I、二极管、三端 BJT。四端 BJT、JFET、CCCS（`F`）、未知极性的 MOS/BJT，由适配器明确报错拒收（报器件 ID、源行和缺的能力），以后再加。
2. **MOS 体端**（2026-12-03 Zhaoting 定：B + M1）：
   - 画法 B（按教科书）：体端接默认电源轨（NMOS→地，PMOS→VDD）的省略不画，并在评分里奖励省略；接到别处（如源极）的必须画出。B 全部参与验证：省略的体端由验证器按默认电源轨补回再比较。
   - 多条地网 / 多条电源网用 M1：电路里不止一条地网时，该电路的 NMOS 体端全部画出；不止一条电源网时，PMOS 体端全部画出。不加新字段；以后公共测试集里这种情况多了再考虑 M2（layout 加 `body_defaults`）。
   - `netlist.json` 保留 `b` 引脚。
   - 电源角色（地 / 电源）来自解析器的 role 提示，只用于决定能否省略；连接关系仍按第 3 条规则判断。
   - 数据（原始网表，189 个电路，1256 个 MOS）：体端接电源轨 1223、接源极 25、接其他 8；至少有一个体端不接电源轨的电路 15 个；**有两条地网的电路 0 个**。图库里的 10 个“两条地”是重画时多出的 `0`，原始网表没有。图库里接电源轨的体端 1237 个中 1236 个没画（教科书习惯）。
3. **网的合并规则（要定的规则第 4 条）**（2026-12-03 Zhaoting 定，按 Claude 推荐）：两个名字是同一个网，只看 (1) 同一作用域同名（大小写、`gnd`≡`0` 由写明的方言决定）；(2) 子电路端口绑定；(3) `.global` 与 `0`。电源角色只决定画法（电源条/地符号、上下位置、体端能否省略），永不合并网。
4. **连接真值用 0.2**（2026-12-03 Zhaoting 定）：0.2 的 `netlist.json` 是“什么和什么相连”的标准答案；适配器把它转成 `ir.py` 的 `Netlist` 只给 Alessio 的下游用；最终验证对照原始 0.2，不对照转换后的版本。

**需要在 Alessio 基础上更新的点**（由 Zhaoting 来改；动手前先把他的代码作为公共代码放到新文件夹，位置讨论完后再定）：
1. 最终验证改为对照 0.2 `netlist.json`；正式流程不再用 `agents/spice.py` 的展平结果。
2. 网是否相同只按方言、作用域、`.global` 判断：去掉 `spice.py` 里按名字把子电路局部 `vdd/vss` 并到顶层的做法；`supply_nets/ground_nets` 只作画图提示。
3. 未定义子电路不再当黑盒通过，适配器报错拒收。
4. v1 不支持的器件（四端 BJT、JFET、CCCS、未知极性）由适配器报错，不再把衬底塞进 `params`。
5. `load_json` 校验版本号、字段类型、坐标长度。
6. 验证器检查端口确实接通到对应器件，不能只看名字出现。
7. 图库数据和原始网表不一致，影响他用图库做的评估：ag-1072（体端）、ag-1008（体端接 `0` 而原网表是 `VSS`，物理上也不对）、ag-1030（负载电容接 `0` 而原网表是 `VSS`）。
8. 体端按 B + M1：验证器不再跳过 B（`verify/extract.py` `_shown_pins` 和 `verify/match.py` 默认 `bulk=False`），省略的体端按默认电源轨补回再比较；`place/initial.py` 决定 `show_body` 时加上 M1（多条地网或电源网时全部画出），电源轨改用解析器的 role 提示，不再按名字猜。

**审阅记录**：Claude + Codex 审阅 `ir.py`（Codex run `20261203-032358-审阅-alessio-的-ir-agents-ir-py-规则是什么-ir-定稿-832ef2`）。必须改的问题：体端可丢失而验证查不出（实测）；子电路内局部 `vss` 被按名字并到顶层（实测）；BJT 衬底存进 params 丢失（实测）；未定义子电路当黑盒通过检查（实测）；读 JSON 不校验版本/类型；端口只看名字不看是否接通。我们自己的 0.2 校验器也要补：`0`+`gnd` 未开 `gnd_is_0` 时应报错，CCCS `control` 要检查同层次前缀。T 接和连接点归到第 2 项讨论。

---

## 2. 一页几何和 SVG 约定

**目的**：Yaohui 的渲染器负责画图，Zhaoting 的验证器从 SVG 里读回连接关系。两边对“图上怎样算连上”的理解必须一致，否则同一张图，一方判对、另一方判错。

**`ir.py` 已经定了的**：
- 坐标是整数网格，x 向右、y 向下；渲染时乘以 `Layout.grid`（默认 10 px）。
- 每种器件的引脚偏移见 `SYMBOLS`，例如 NMOS 的 D 在 `(1,-2)`。
- 变换顺序：先镜像，再顺时针旋转（`_transform`、`pin_position`）。

**还要补的**：

| 项目 | 要回答的问题 |
|---|---|
| 标签锚点 | `NetLabel` 的 `(x,y)` 是文字左下角、文字中心，还是所贴的引脚？器件旋转或镜像后，标签跟不跟着变？ |
| 跨作用域标签 | 子电路内的 `X1.n1` 和顶层同名网能否靠标签相连？`.global` 网怎么处理？ |
| T 接 | 引脚或线端落在另一根线的中段时，必须画连接点，否则算不连 |
| 十字交叉 | 有点算相连，没点算不连 |
| `viewBox` | 画布范围怎么算、边距留多少，保证不裁切 |
| 稳定 ID | 给 SVG 元素约定 id 格式，例如 `dev:M1`、`pin:M1.D`、`wire:VOUT:0`、`junction:VOUT:3`、`label:VOUT:0` |

**最关键的一条**：`Layout` 里没有显式的连接点字段，现在的连接点是从同一网的导线推算出来的。两个选项：
- A. 在 `Layout` 里加一个 `junctions` 字段，由布线器写入；
- B. 双方调用同一个推算函数。

**现状（2026-12-03 Claude + Codex 核实）**：
- 渲染器按 `_junctions`（`circuitviz/alessio.py`，同网一点 ≥3 支路）画点；Layout 层验证器（`agents/verify/extract.py`）不看点，线端或引脚落在线中段就算相连。两套规则不同源。
- SVG 每格 36 单位（`inches_per_unit=0.5`），与 `Layout.grid`=10 不一致；没有任何 id 或 `<g>`。
- 填充端口点（r=0.22 格）和连接点（r=0.15 格）都是实心圆，只靠半径区分。
- `five_t_ota.svg` 的 `viewBox` 顶边 −13.6，VDD 文字 `y=-21.6`：macOS 原生渲染下整段 VDD 被裁掉（浏览器未测）。可作 `bad_viewbox_clip` 的真实例子。
- SVG 层验证器还不存在。

**我的想法**：

（待填写）

**决定**（2026-12-03 Zhaoting 定，按 Claude + Codex 推荐；Codex run `20261203-041735-讨论-team4-第-2-项-一页几何和-svg-约定-给-zhaoting-的-e4cb1c`）：

1. **连接点用 B**：“哪里该画点”写成一个共用函数，布线、渲染、Layout 层验证都调用它，`Layout` 不加 `junctions` 字段。普通共线分段（一根直线被切成几段）不改变结果。SVG 层验证器不调用这个函数，只读图上实际画出的点，缺点、多点都报错（即使远处同名标签已把两段接通也报）。约定里不处理“同网只相交不相连”的情况。
2. **T 接和十字**：
   - T 接（线端或可见引脚的引线落在另一根线中段）必须画点；缺点时主线照常贯通，支线算断开并报错。
   - 两个线端正对相接不需要点。
   - 四个方向都接通：画一个点。无点十字：横、竖各自直通，不相连。
3. **标签**：
   - `NetLabel(x,y)` 是挂接点，绝对格点坐标，必须落在一个可见引脚或导线上；贴引脚的标签在器件旋转或镜像后按 `pin_position` 重新取位置。
   - 文字位置不进 IR，由渲染器排版；文字离挂接点远到有歧义时加引线。以后要复现人工排版再加可选文字偏移。
   - 跨作用域：v1 只画展平电路，同一个规范网名（适配器产出）就是同一张网，全图合并；图上显示的名字必须能唯一对应一张网。
4. **SVG 坐标和 `viewBox`**：
   - 电气锚点 SVG 坐标 = 格点 × `Layout.grid`（默认每格 10 单位），y 向下；Yaohui 的渲染器从 36 改为 10，字号、线宽同比缩放。
   - `viewBox` 包住所有可见图元的实际绘制边界（字形、线宽、线帽），四边各留至少 1 格；不允许内部裁剪。
5. **稳定 ID**：
   - 器件、可见引脚、导线、连接点、标签、端口、电源条都带唯一 id，用 `--` 分隔（展平网名里有 `.`），例如 `dev--M1`、`pin--M1--D`、`wire--VOUT--0`、`junction--12--8`、`label--VOUT--0`、`port--INP`、`rail--VDD`；名称编码和编号规则要确定性。
   - 复合图元用 `<g>` 包起来，用 `data-kind` 标明角色。
   - SVG 层验证同时读 id 和检查几何（实画引线端点、线段、圆点、可见文字），防止“id 说连了、图上没连”。

**还没定**（周三和 Yaohui 一起过）：
- 坐标容差（变换后的点与格点差多少还算对上）。
- ~~同网共线重叠~~ → 已定为 v1 拒收，见第 3 项决定 8。
- 端口或标签落在无点十字上：按有歧义拒收（建议）。
- 省略的体端按第 1 项 B + M1 补回后参加 SVG 比较（建议，与第 1 项一致）。
- 文字边界以哪个渲染环境和字体为准。
- 第 3 项样例在两个坏样例之外，增加“多画一个点”、“旋转后引脚错位”、“文字被裁切”（建议）。

**落地要改的点**：
- 共用连接点函数放哪里（随公共代码位置一起定）；Alessio 的 `extract.py` 改为 T 接要求有点；Yaohui 的 `_junctions` 改为调用共用函数。
- Yaohui（Y3）：SVG 比例改为 10、加 id / `<g>` / `data-kind`、修 `viewBox` 裁切。
- Zhaoting（Z3）：新写 SVG 层验证器。

---

## 3. 共用样例（不是数据集）

**是什么**：一套很小的标准答案，当作测试用例。测试集是 Z7、Y6 的事，这里不涉及。

**内容**：一个小电路（例如差分对或 5 管 OTA）的全套文件，外加两个故意做坏的版本：

```
shared_fixture/
  ok/
    netlist.json          # 解析器输出，已经过适配器
    layout.json           # 已布线
    expected.svg          # 按第 2 项约定画出的标准图
    expected_verify.json  # 验证器在这里应得出的结果：全部通过
  bad_missing_junction/   # 删掉一个 T 接连接点 → 应报缺连接点
  bad_viewbox_clip/       # 缩小 viewBox、裁掉一个器件 → 应报裁切
```

**用处**：
- Yaohui 改渲染器后，可以检查自己的 SVG 能否通过 Zhaoting 的验证；
- Zhaoting 写验证器时，不用等渲染器完成，直接用标准图和坏样例测试；
- 两人都把样例放进自己的测试里，以后谁改坏了都能马上发现。

**可参考**：Yaohui 现有的 `members/Yeyaohui11/routing-schemdraw/figures/ota/five_t_ota.svg`、`examples/differential_pair.json`。

**样例放在哪里**：先放 `members/Zhaoting-Zhou/fixtures/`，周三团队确认后迁到根目录 `shared/fixtures/`（见下方决定 6）。

**现状（2026-12-03 Claude + Codex 核实）**：
- Alessio 的 `members/alemarefanim/fixtures/five_t_ota/`：netlist 是 ir.py 0.1；layout **未布线**（`wires` 为空）；M3、M2 镜像，全部 0° 旋转；5 个 `show_body` 都是 `null`，体端都接默认电源轨。
- Zhaoting 的解析器（`code/parser/core.py`）目前只支持 R/C/L/V/I；`.subckt`、`XM`、`M` 都还没实现，暂时不能从 OTA 源文件生成 0.2。
- Zhaoting 的验证器（`code/verify/geometry.py`）已实现 T 接 / 十字 / 缺点规则，读临时格式 `0.1-draft`（带 `junctions`，共线重叠报 `overlap_wire`）；报告字段是 `errors[].type` / `unverifiable`，与第 5 项草案 `diffs[].kind` / `error` 不一致。
- Yaohui 的 `run_five_t_ota.py` 从 `agents.examples.five_t_ota()` 构造输入，不导出布线后的 layout。

**我的想法**：

（待填写）

**决定**（2026-12-03 Zhaoting 定；Claude + Codex 讨论，Codex run `20261203-041735-讨论-team4-第-2-项-一页几何和-svg-约定-给-zhaoting-的-e4cb1c` 第 2 轮）：

1. **电路**：主样例 `five_t_ota`，体端全部明确省略（`show_body: false`），验证时按默认电源轨补回。另加小样例 `ok_body`：NMOS 源随器，体端接源极（不是默认地），必须画出；同一个器件既旋转 90° 又镜像，锁住“先镜像后旋转”。
2. **netlist 三份**：`netlist.sp`（用 v1 方言的 sky130 `XM` 写法）、`netlist.json`（0.2 真值）、`netlist.ir.json`（ir.py 0.1，给 Alessio 下游）。解析器和适配器完成前，0.2 和 0.1 都手工校对，标明“临时、手写”并对齐器件、引脚、网和端口顺序；之后用解析器重新生成 0.2，再由适配器生成 0.1。验证始终对照 0.2。
3. **layout 和标准 SVG**：
   - `layout.json`：Yaohui 用他的布线器从对齐后的输入跑一次，导出实际布线结果，按第 2 项约定（连接点 B）验收后冻结。
   - `expected.svg`：先写一张人工核对过的坐标表（引线端点、线段、点、文字、id），由脚本把这些固定图元写成 SVG；脚本不推拓扑、不排文字，避免成为“第三个渲染器”。器件符号画简单框（Zhaoting 定）。
   - Yaohui 的 SVG 不要求和标准图逐字节一致，只要求通过同一套验证。
4. **坏样例 6 个**，每个只改一个文件：
   - `bad_missing_junction`：删一个 T 接点 → 缺连接点。
   - `bad_extra_junction`：在两张**不同网**的无点十字上加点 → 误连接。
   - `bad_pin_misaligned`：引线端点偏离 `pin_position` → 引脚没对上。
   - `bad_viewbox_clip`：缩小 `viewBox` 裁掉一个器件 → 裁切。
   - `bad_text_clip`：只裁文字（参考现有 VDD 被裁）→ 裁切；字体和渲染环境定之前，这条断言标“待确认”。
   - `bad_layout_open`：在 `layout.json` 里删一段确实会断网的导线 → Layout 层报断路。
5. **`expected_verify.json`**：两层状态精确比较；诊断按无序集合比 `kind` 和定位（局部错误用格点 `at`，其余用网名、引脚或 SVG 图元 id），不比 `hint` 文案。先定第 5 项接口再冻结；之前测试里先把现有报告格式换算成统一字段。
6. **位置**：先放 `members/Zhaoting-Zhou/fixtures/`，两人引用同一份；周三团队确认后迁到根目录 `shared/fixtures/`（根目录改动需团队确认，见 `AGENTS.md`）。
7. **分工和版本**：Zhaoting（Claude 协助）维护真值、标准 SVG 和预期诊断；Yaohui 提交并复核布线后的 `layout.json`。样例带一份清单，记录样例版本、各格式版本、生成来源和坏样例改了什么；凡是会改变验收结果的改动，两人都要确认。首版坐标按精确格点。
8. **第 2 项补充：共线重叠**：v1 拒收最终产物里正长度的共线重叠，导线和电源条都算；只共用一个端点、或一根直线正常分段，允许。路由器可在导出前把同网重复段合并掉。

**还没定**（周三和 Yaohui 过）：样例迁到根目录；`bad_text_clip` 用哪个字体和渲染环境判断。

---

## 4. 真实联调一题

**是什么**：第 3 项的样例是手工搭的；这一项拿一个真实电路，把整条流水线跑一遍。

**流程**：
1. 选一个带 `.subckt` 和四端 MOS 的电路；这两类最容易出问题。
2. Zhaoting：解析器 → 适配器 → `netlist.json`。
3. Alessio 现有的结构分析和布局 → `structure.json`、`layout.json`。
4. Yaohui：布线 + `SchemdrawEnv` 渲染 → SVG。
5. Zhaoting：两层验证。IR 层检查 `layout` 的连接是否和 netlist 一致；SVG 层检查图上画的是否一致。

**通过后**：IR 冻结为 1.0（对应 `ir_schema.md` 第 1 节说的 M1-D）。之后要做破坏性改动，必须升主版本，并经 Zhaoting 批准。

**选哪一题**：ag-1605（`.subckt` + `X1 opamp` 实例 + `.global VDD` + 15 个四端 MOS + 2 个 pnp），2026-12-03 Claude 选定，待 Zhaoting 确认。

**我的想法**：

（待填写）

**结果**：

- 前半段（2026-12-03，`project/scripts/integration_ir_half.py`，替身布线器 MockEnv）：ag-1605 IR 层 **13/13 网精确匹配**；12 个样本里 8 个通过，3 个按规则拒收（四端 npn、JFET、CCCS），tapx4d26wf 14/24 不通过（替身布线器）。
- 后半段：等 Yaohui 的 Y3（布线 + `SchemdrawEnv` 渲染 + SVG 层）。

---

## 5. 两人的接口

**(a) `verify` 的输出字段**（草案，沿用 Alessio verifier 已有的 `stage / hint`）：

```json
{
  "ir_status": "pass",
  "svg_status": "fail",
  "diffs": [{"net": "VOUT", "kind": "missing_junction", "at": [12, 8]}],
  "stage": "render",
  "hint": "T-junction on VOUT at (12,8) has no dot"
}
```

- `ir_status / svg_status`：取值为 `pass / fail / error`
- `stage`：问题出在哪一步，取值为 `parse / layout / route / render`

**(b) `manifest.csv` 的逐题字段**（草案）：

`circuit_id, delivered_file, delivered_from, ir_status, svg_status, fail_reason, runtime_s`

- `delivered_from`：取值为 `final / last_ok / baseline / none`（见 Z4）

**我的想法**：

（待填写）

**决定**：

**(a) verify 输出格式**（2026-12-03 Zhaoting 定，全部按 Claude 推荐；Claude + Codex 讨论，Codex run `20261203-041735-讨论-team4-第-2-项-一页几何和-svg-约定-给-zhaoting-的-e4cb1c` 第 3 轮）：

```json
{
  "report_version": "0.2",
  "ir_status": "fail",
  "svg_status": "pass",
  "ir_reason": null,
  "svg_reason": null,
  "metrics": {"ir": {"nets_total": 7, "nets_matched": 6}},
  "diffs": [
    {"kind": "open", "layer": "ir", "severity": "error", "stage": "route",
     "net": "VOUT", "pins": [{"device": "M2", "pin": "D"}], "hint": "..."}
  ],
  "summary": "..."
}
```

1. **状态**：`pass / fail / unverifiable`（不用草案的 `error`）。无法判断时在 `ir_reason` / `svg_reason` 写机器可读原因，如 `missing_svg`、`not_requested`、`unsupported_version`、`layout_unreadable`。验证器自身崩溃不写进报告，用退出码表示。
2. **顶层字段**：必填 `report_version`、`ir_status`、`svg_status`、`diffs`。删掉 `exact_match`（只代表 IR 层，易误读，也易和 Alessio 的 VF2 `exact` 混淆）。匹配计数和比率放进按层分开的 `metrics`。warnings 并入 `diffs`，用 `severity`（`error` / `warning`）区分，状态只由 `severity=error` 决定。保留 `summary` 给人看。
3. **两层独立运行**：IR 层失败时 SVG 层照常跑（`bad_layout_open` 应得 `fail / pass`，只改坏 SVG 的样例应得 `pass / fail`）。Layout 完全读不了时，SVG 层给 `unverifiable`（`layout_unreadable`），因为核对引脚位置要靠 Layout 的摆放。
4. **`stage` 放进每条诊断**，只填一个主要阶段：`parse / layout / route / render / unknown`。与 Alessio 的对应：`placement→layout`，`routing→route`，`names` 按证据归到 `layout` 或 `render`。
5. **诊断字段**：必填 `kind`、`layer`（`ir` / `svg`）、`severity`、`stage`。定位字段平铺、按 `kind` 选填：单点 `at: [x,y]`（格点），多点 `points`，断路 `net` + `pins`，短路 `nets`，SVG 问题可附 `element_ids`。引脚写成 `{device, pin}`（层次网名里有 `.`，不用字符串拼接）。`expected` / `actual` 按 `kind` 定义，`hint` 选填。
   - 现有 kind：`open`、`short`、`wrong_pin`、`ambiguous_t`、`ambiguous_point`、`overlap_wire`、`label_mismatch`、`unknown_label`、`missing_port_label`、`floating_junction` 等；SVG 层新增 `missing_junction`、`extra_junction`、`pin_misaligned`、`viewbox_clip`。
6. **kind 表和版本**：Zhaoting 维护报告 schema 和 kind 表，Yaohui 复核会影响验收结果的改动。报告现升到 0.2，第 4 项联调后单独冻结为 1.0（与网表 IR 版本独立）。读报告的一方必须能接受不认识的 kind；新增 kind 升次版本，重命名、删除或改变字段含义升主版本；新增必报错误时同步更新共用样例版本。
7. **退出码**：`0` 请求的层全部通过；`1` 至少一层失败；`2` 没有失败但有层无法判断；`3` 验证器自身崩溃。
8. **兼容**：新格式只用于最终验收（第 3 项样例、第 4 项联调、正式批处理）。Alessio 的 agent 反馈循环（`Verification.feedback`）和 Yaohui 布线器挑候选的门槛（`MockEnv.verify` 的 `differences` / 短路数 / `exact`）继续用原接口，现在不动。
9. **缺点导致断路**：两条都报，`missing_junction`（原因，SVG 层）和 `open`（后果）；样例两条都检查，各自按位置比对。

**落地要改的点**（Zhaoting）：`code/verify/core.py` 与 `code/docs/verifier.md` §5 改到 0.2（`errors/warnings` → `diffs`、加 `layer/severity/stage`、删 `exact_match`、`metrics` 分层）；`code/verify/__main__.py` 按第 7 条改退出码；每个现有 kind 补上默认 `stage`。

**(b) `manifest.csv`**：放到 Z5 批处理之前再定。

---

## 更新记录

- 2026-12-03：建立文件，写入 5 项的解释和草案（Claude）。
- 2026-12-03：第 1 项记录 v1 器件范围决定和 ir.py 审阅结论；体端规则、真值方案待定（Claude）。
- 2026-12-03：第 1 项记录体端规则决定和图库统计依据（Claude）。
- 2026-12-03：体端改为 v1 一律不画；0.2 为真值已定；加入“需要在 Alessio 基础上更新的点”清单（Claude）。
- 2026-12-03：体端改为 v1 要画（A/B、M1/M2 待定），用原始网表重新统计；第 4 条合并规则已定；Alessio 更新点由 Zhaoting 改（Claude）。
- 2026-12-03：体端定为 B + M1；第 1 项规则全部定完，只剩联调后冻结（Claude）。
- 2026-12-03：第 2 项记录现状核实和 5 条决定（连接点 B、T 接/十字、标签、坐标与 viewBox、稳定 ID），补充规则待和 Yaohui 定（Claude）。
- 2026-12-03：第 3 项记录现状核实和 8 条决定（five_t_ota + ok_body、三份 netlist 先手工、坐标表生成简单框标准 SVG、6 个坏样例、预期诊断比对、位置、分工版本、共线重叠拒收）（Claude）。
- 2026-12-03：第 5 项 (a) 记录 9 条决定（状态 unverifiable、diffs 每条带 layer/severity/stage、两层独立、退出码、只用于最终验收等）；(b) 推迟到 Z5 前；顺序定为 5(a) → 3 → 4（4 分 IR 前半段和完整后半段）（Claude）。
- 2026-12-03：`code/verify` 报告升到 0.2（diffs、layer/severity/stage、分层原因、退出码 0–3），测试 136 个全部通过；写了给 Yaohui 的对齐清单 [members/Yeyaohui11/YAOHUI_ALIGN_CN.md](../../Yeyaohui11/YAOHUI_ALIGN_CN.md)（Claude）。
- 2026-12-03：第 3 项样例临时版 0.1 做出：`fixtures/`（five_t_ota ok + 5 个坏样例，ok_body ok + bad_extra_junction），`build.py` / `write_svg.py` 生成，`code/tests/test_fixtures.py` 对照；验证器补上体端 B + M1（`body: implied`、`body_must_be_drawn`、`body_not_on_rail`）。`bad_extra_junction` 放在 ok_body（five_t_ota 布线后没有异网十字）（Claude）。
- 2026-12-03：第 1–5 项中不需 Yaohui 先确认的部分在 `project/` 实现并提交（PR #1）：解析器、适配器、共用连接点函数、SVG 层验证器（白名单）、正式流程 `run_from_spice`、Alessio 的 8 个更新点；431 个测试通过；Codex 7 轮验收，剩 2 个已知问题暂不修。总结和各自下一步见 [project/change_logs/2026-12-03_shared_work/SUMMARY_CN.md](../../../project/change_logs/2026-12-03_shared_work/SUMMARY_CN.md)；总览表状态已同步（Claude）。
