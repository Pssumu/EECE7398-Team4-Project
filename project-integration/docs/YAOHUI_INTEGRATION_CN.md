# Yaohui 的代码在 project-integration 中的位置

本次将此前的布线、Schemdraw 绘图、局部电源与接地符号相关代码复制进 `project-integration/circuitviz/`。正式单电路入口和 L1 验证入口使用本目录下的版本，不再从 `members/Yeyaohui11/routing-schemdraw` 加载。L2 候选选择、视觉提示与测试已经位于本目录的 `agents/` 和 `tests/`，继续使用本目录版本。

- `circuitviz/alessio.py`、`optimized_router.py`、`quality.py`：路由、绘图适配和质量指标。
- `circuitviz/formal_svg.py`、`local_ground.py`、`local_supply.py`：正式 SVG 与可选的局部接地、电源符号。
- `agents/loop/loop.py`、`agents/rubric/`、`agents/critic/`、`agents/refiner/`：L2 策略、评价规则和模型提示。
- `tests/renderer_checks/`、`tests/test_local_ground.py`、`tests/test_local_supply.py`、`tests/test_integration_local_renderer.py`：渲染、路由、接地、电源和独立运行验证。`tests/examples/` 是迁移进来的小型示例与历史测试数据。

从仓库根目录运行：

```bash
cd project-integration
python -m pip install -r requirements.txt
python -m pip install pytest
python scripts/delivery/deliver_schematic.py tests/data/netlist_ir/l2_reference_style.sp \
  --out /tmp/team4-integration-example --optimize --local-ground --local-supply
```

输出目录必须是不存在的路径或空目录。局部符号是 L2 后的可选交付样式，只有空间与实际 SVG 验收通过才会使用；真实模型不因本次搬迁而自动获得局部符号视觉反馈。独立运行测试在没有同级 `members/` 或 `project/` 的临时目录中运行此示例并验证两层连通性。测试使用已安装依赖；这不是所有电路或在线模型的质量保证。

注意，部分团队现有验收测试仍读取 `members/Zhaoting-Zhou/fixtures`，解析器比较脚本也会读取组员原始实现；它们不是本次迁移的运行时渲染依赖，需要完整仓库或各自指定的数据。此前已经提交到其他目录的历史文件没有在本次修改中回退或改动；后续应以本目录代码作为此次集成的维护版本。
