"""Build report_CN.html: for each circuit the reference figure (compared only, never given to the
pipeline or Claude), the baseline, the L1 result and the L2 result, with metrics and acceptance.

Run after run_all.sh has finished:  ../../../../.venv/bin/python build_report.py   (any directory)
The reference figures are copied into reference/ here, only now, after all runs are done."""
from __future__ import annotations

import base64
import datetime as dt
import html
import json
import re
import shutil
import sys
import tempfile
import warnings
from pathlib import Path

RUN = Path(__file__).resolve().parent
PROJ = RUN.parents[2]
sys.path.insert(0, str(PROJ))
warnings.filterwarnings("ignore")

from agents.export import merge_overlaps                     # noqa: E402
from agents.ir import Layout, Netlist, Structure, load_json  # noqa: E402
from agents.l1.loop import problems                          # noqa: E402
from agents.rubric.checks import score_all                   # noqa: E402
from agents.ye_render import SchemdrawEnv                    # noqa: E402

STAGES = [("baseline", "基线（未优化）"), ("l1", "L1 结果"), ("l2", "L2 结果")]
METRICS = [("crossings", "交叉"), ("wire_length", "线长"), ("bends", "拐弯"), ("area", "面积")]
ORIGIN = {"final": "L2 结果（final）", "last_ok": "L1 结果（L2 未通过，退回）",
          "baseline": "基线（优化未通过，退回）", "label_recovery": "标签恢复", "none": "无（交付失败）"}

env = SchemdrawEnv(formal_svg=True)
sel = json.loads((RUN / "selection.json").read_text(encoding="utf-8"))


def esc(x) -> str:
    return html.escape(str(x))


def data_uri(path: Path, mime: str) -> str:
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


def jsonl(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()] if path.exists() else []


def stage_info(case: Path, name: str, n, s, tmp: Path) -> dict | None:
    f = case / "stages" / f"{name}.json"
    if not f.exists():
        return None
    layout = load_json(Layout, f)
    svg = tmp / f"{case.name}_{name}.svg"
    exported, _ = merge_overlaps(layout)
    env.render(n, exported, str(svg))
    m = env.metrics(n, layout)
    _, rubric = score_all(n, layout, s)
    v = case / "stages" / f"{name}.verification.json"
    rep = json.loads(v.read_text(encoding="utf-8")) if v.exists() else {}
    warn = sum(d.get("severity") == "warning" for d in rep.get("diffs", []))
    nets = rep.get("metrics", {})
    return {"svg": data_uri(svg, "image/svg+xml"), "metrics": m, "problems": problems(m), "rubric": rubric,
            "ir": rep.get("ir_status", "?"), "svg_status": rep.get("svg_status", "?"), "warnings": warn,
            "ir_nets": f"{(nets.get('ir') or {}).get('nets_matched', '?')}/{(nets.get('ir') or {}).get('nets_total', '?')}",
            "svg_nets": f"{(nets.get('svg') or {}).get('nets_matched', '?')}/{(nets.get('svg') or {}).get('nets_total', '?')}",
            "summary": rep.get("summary", "")}


def loop_summary(events: list[dict], level: str) -> dict:
    att = [e for e in events if e.get("event") == "attempt"]
    ok = [e for e in att if str(e.get("decision", "")).startswith("accepted")]
    stop = next((e for e in reversed(events) if e.get("event") == "stop"), {})
    reasons = {}
    for e in att:
        d = str(e.get("decision", ""))
        if not d.startswith("accepted"):
            key = re.sub(r"(?<!Level )\b\d+(?:\.\d+)?", "#", d)[:70]
            reasons[key] = reasons.get(key, 0) + 1
    ops = {}
    for e in events:
        if e.get("event") == "chosen":
            for ed in e.get("edits", []):
                ops[ed.get("op")] = ops.get(ed.get("op"), 0) + 1
    return {"attempts": len(att), "accepted": len(ok), "chosen": sum(e.get("event") == "chosen" for e in events),
            "stop": stop.get("reason", "（无记录）"), "rejects": sorted(reasons.items(), key=lambda x: -x[1])[:4],
            "ops": ops}


def timing() -> tuple[dict, str, str]:
    t = (RUN / "logs" / "_timing.txt").read_text(encoding="utf-8").splitlines()
    sec = {m.group(1): (int(m.group(2)), int(m.group(3))) for l in t
           if (m := re.match(r"(\S+) exit=(\d+) seconds=(\d+)", l))}
    start = next(l.split()[0] for l in t if l.endswith("start"))
    end = next((l.split()[0] for l in t if l.endswith("end")), "")
    return sec, start, end


def usage(start: str, end: str) -> dict:
    f = PROJ / "results" / "runs" / "llm_usage.jsonl"
    t0 = dt.datetime.strptime(start, "%Y-%m-%dT%H:%M:%S%z").replace(tzinfo=None)
    t1 = dt.datetime.strptime(end, "%Y-%m-%dT%H:%M:%S%z").replace(tzinfo=None) if end else dt.datetime.max
    rows = []
    for r in jsonl(f):
        try:
            t = dt.datetime.strptime(r["time"], "%Y-%m-%dT%H:%M:%S")
        except (KeyError, ValueError):
            continue
        if t0 <= t <= t1:
            rows.append(r)
    return {"calls": len(rows), "cost": sum(r.get("cost_estimate_usd") or 0 for r in rows),
            "errors": sum(bool(r.get("is_error")) for r in rows)}


def fmt(x, nd=0):
    return "—" if x is None else (f"{x:.{nd}f}" if isinstance(x, (int, float)) else esc(x))


def main() -> None:
    sec, start, end = timing()
    use = usage(start, end)
    (RUN / "reference").mkdir(exist_ok=True)
    rows, sections, local_cells = [], [], {}
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for c in sel["circuits"]:
            cid, case = c["id"], RUN / "cases" / c["id"]
            ref_src = PROJ / "datasets" / c["dataset"] / c["source_figure"]
            ref = RUN / "reference" / f"{cid}{ref_src.suffix}"
            shutil.copy2(ref_src, ref)
            exit_code, seconds = sec.get(cid, (None, None))
            d = json.loads((case / "delivery.json").read_text(encoding="utf-8")) if (case / "delivery.json").exists() else {}
            info = {}
            if (case / "stages" / "netlist_adapter.json").exists():
                n = load_json(Netlist, case / "stages" / "netlist_adapter.json")
                s = load_json(Structure, case / "stages" / "structure.json")
                info = {k: stage_info(case, k, n, s, tmp) for k, _ in STAGES}
            l1, l2 = loop_summary(jsonl(case / "l1.jsonl"), "L1"), loop_summary(jsonl(case / "l2.jsonl"), "L2")
            origin = d.get("delivered_from", "none")
            b, x1, x2 = info.get("baseline"), info.get("l1"), info.get("l2")
            rows.append((c, origin, d, b, x1, x2, seconds, exit_code, l1, l2))

            imgs = [f'<figure><img src="{data_uri(ref, "image/png")}" class="ref"><figcaption><b>原书参考图</b>'
                    f'（{esc(c["book"])}，第 {esc(c["page"])} 页）<br><span class="muted">只用于对比，没有参与 L1/L2，也没有给 Claude</span></figcaption></figure>']
            for k, label in STAGES:
                st = info.get(k)
                if st is None:
                    imgs.append(f"<figure><div class='missing'>{label}：此阶段没有输出</div></figure>")
                    continue
                m = st["metrics"]
                imgs.append(f'<figure><img src="{st["svg"]}"><figcaption><b>{label}</b><br>'
                            + " · ".join(f"{lab} {fmt(m.get(key))}" for key, lab in METRICS)
                            + f"<br>问题数 {fmt(st['problems'])} · 评分 {fmt(st['rubric'], 4)} · "
                            f"IR {st['ir_nets']} {st['ir']} · SVG {st['svg_nets']} {st['svg_status']} · 警告 {st['warnings']}</figcaption></figure>")
            loc = RUN / "cases_local" / cid
            if (loc / "delivery.json").exists():
                ld = json.loads((loc / "delivery.json").read_text(encoding="utf-8"))
                lr = json.loads((loc / [a["report"] for a in ld["attempts"] if a["origin"] == ld["delivered_from"]][0]).read_text(encoding="utf-8"))
                g, sp = (ld.get("local_ground") or {}).get("symbols", 0), (ld.get("local_supply") or {}).get("symbols", 0)
                lw = sum(x.get("severity") == "warning" for x in lr["diffs"])
                same = (loc / "stages/l2.json").read_bytes() == (case / "stages/l2.json").read_bytes()
                local_cells[cid] = (g, sp, ld.get("ir_status"), ld.get("svg_status"))
                imgs.append(f'<figure><img src="{data_uri(loc / "drawing.svg", "image/svg+xml")}"><figcaption><b>L2 结果 + 局部接地/电源符号</b>'
                            f'（<code>--local-ground --local-supply</code>）<br>接地符号 {g} 个 · 电源符号 {sp} 个'
                            f'{"（不满足条件，保留原来的电源线/地线）" if g + sp == 0 else ""} · IR {esc(ld.get("ir_status"))} · '
                            f'SVG {esc(ld.get("svg_status"))} · 警告 {lw}<br><span class="muted">用缓存重放同一次 Claude 回答（不调用模型），'
                            f'L2 布局与上图{"完全相同" if same else "<b>不同</b>"}；只是最后画图时换成局部符号</span></figcaption></figure>')
            table = "<table><tr><th>阶段</th><th>问题数</th>" + "".join(f"<th>{lab}</th>" for _, lab in METRICS) + \
                    "<th>规则评分</th><th>IR 验收</th><th>SVG 验收</th><th>警告</th></tr>"
            for k, label in STAGES:
                st = info.get(k)
                if st:
                    table += (f"<tr><td>{label}</td><td>{fmt(st['problems'])}</td>"
                              + "".join(f"<td>{fmt(st['metrics'].get(key))}</td>" for key, _ in METRICS)
                              + f"<td>{fmt(st['rubric'], 4)}</td><td class='{st['ir']}'>{st['ir_nets']} {st['ir']}</td>"
                              f"<td class='{st['svg_status']}'>{st['svg_nets']} {st['svg_status']}</td><td>{st['warnings']}</td></tr>")
            table += "</table>"
            def loop_line(name, L):
                rej = "；".join(f"{esc(k)} ×{v}" for k, v in L["rejects"]) or "无"
                used = "、".join(f"{k} ×{v}" for k, v in L["ops"].items()) or "无（图没有改动）"
                return (f"<li><b>{name}</b>：尝试 {L['attempts']} 个候选，{L['accepted']} 个通过门控，采用 {L['chosen']} 次；"
                        f"采用的修改：{esc(used)}；"
                        f"停止原因：{esc(L['stop'])}<br><span class='muted'>主要拒绝原因：{rej}</span></li>")
            sections.append(
                f'<section id="{esc(cid)}"><h2>{esc(cid)} · {esc(c["name"].split("·", 1)[-1].strip())}</h2>'
                f'<p class="muted">数据集 {esc(c["dataset"])} · 难度 {esc(c["tier"])} · 器件 {c["device_count"]} 个 · '
                f'用时 {fmt(seconds)} 秒 · 退出码 {fmt(exit_code)}</p>'
                f'<p>最终交付：<b>{esc(ORIGIN.get(origin, origin))}</b>，IR {esc(d.get("ir_status", "?"))}，SVG {esc(d.get("svg_status", "?"))}</p>'
                f'<div class="grid">{"".join(imgs)}</div>{table}<ul>{loop_line("L1", l1)}{loop_line("L2", l2)}</ul></section>')

    def arrow(a, b, c_, nd=0):
        return " → ".join(fmt(v["problems"] if nd == 0 else v["rubric"], nd) if v else "—" for v in (a, b, c_))
    summary = ("<table><tr><th>电路</th><th>难度</th><th>器件</th><th>问题数<br>基线→L1→L2</th>"
               "<th>交叉<br>基线→L1→L2</th><th>规则评分<br>基线→L1→L2</th><th>L1 采用的修改</th><th>L2 采用的修改</th><th>最终交付</th><th>IR / SVG</th><th>局部符号<br>接地 / 电源</th><th>用时 s</th></tr>")
    stats = {"l1_better": 0, "l2_better": 0, "final": 0, "fallback": 0, "pass": 0}
    labelized = []
    for c, origin, d, b, x1, x2, seconds, _, l1, l2 in rows:
        if l2["ops"].get("LABELIZE") or l1["ops"].get("LABELIZE"):
            labelized.append(c["id"])
        opsl = lambda L: "<br>".join(f"{k}×{v}" for k, v in L["ops"].items()) or "—"
        cr = " → ".join(fmt(v["metrics"].get("crossings")) if v else "—" for v in (b, x1, x2))
        ok = d.get("ir_status") == d.get("svg_status") == "pass"
        stats["pass"] += ok
        stats["final"] += origin == "final"
        stats["fallback"] += origin in ("last_ok", "baseline", "none")
        if b and x1 and x1["problems"] < b["problems"]:
            stats["l1_better"] += 1
        if x1 and x2 and (x2["rubric"] > x1["rubric"] + 1e-9 or x2["problems"] < x1["problems"]):
            stats["l2_better"] += 1
        summary += (f'<tr><td><a href="#{esc(c["id"])}">{esc(c["id"])}</a></td><td>{esc(c["tier"])}</td><td>{c["device_count"]}</td>'
                    f"<td>{arrow(b, x1, x2)}</td><td>{cr}</td><td>{arrow(b, x1, x2, 4)}</td>"
                    f"<td>{opsl(l1)}</td><td{' class=fail' if l2['ops'].get('LABELIZE') else ''}>{opsl(l2)}</td>"
                    f"<td>{esc(ORIGIN.get(origin, origin))}</td><td class='{'pass' if ok else 'fail'}'>{esc(d.get('ir_status', '?'))} / {esc(d.get('svg_status', '?'))}</td>"
                    + (lambda lc: f"<td>{lc[0]} / {lc[1]}</td>" if lc else "<td>—</td>")(local_cells.get(c["id"]))
                    + f"<td>{fmt(seconds)}</td></tr>")
    summary += "</table>"
    commit = (RUN / "code_commit.txt").read_text(encoding="utf-8").split()[0][:7]
    N = len(rows)
    page = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>Claude L1+L2 完整流程：随机 10 个电路（2026-12-06）</title>
<style>
body{{font-family:-apple-system,"PingFang SC","Hiragino Sans GB",sans-serif;max-width:1500px;margin:24px auto;padding:0 20px;color:#222;line-height:1.55}}
h1{{font-size:26px}} h2{{font-size:20px;margin-top:8px;color:#1e4fa0}} section{{border-top:2px solid #ddd;margin-top:36px;padding-top:12px}}
.muted{{color:#777;font-size:13px}} table{{border-collapse:collapse;margin:10px 0;font-size:13px}}
th,td{{border:1px solid #ccc;padding:4px 8px;text-align:center}} th{{background:#f3f5f8}}
td.pass{{color:#16803c}} td.fail{{color:#c0392b;font-weight:bold}}
.grid{{display:grid;grid-template-columns:1fr 1fr;gap:14px}} figure{{margin:0;border:1px solid #e3e3e3;padding:8px;background:#fff}}
figure img{{width:100%;max-height:520px;object-fit:contain;cursor:zoom-in;background:#fff}}
figcaption{{font-size:13px;margin-top:6px}} .missing{{padding:60px;text-align:center;color:#c0392b}}
#zoom{{display:none;position:fixed;inset:0;background:rgba(0,0,0,.85);z-index:9;cursor:zoom-out}}
#zoom img{{position:absolute;inset:0;margin:auto;max-width:96vw;max-height:96vh;background:#fff}}
.box{{background:#f7f9fc;border:1px solid #dde3ee;padding:10px 16px;font-size:14px}}
</style></head><body>
<h1>Claude 模式 L1 + L2 完整流程：随机 {N} 个数据集电路</h1>
<div class="box">
<b>怎么跑的</b>：从 verified93 + razavi_cmos96 共 {sel['pool_size']} 个网表中，用随机种子 {sel['seed']} 抽取 {N} 个；
每个电路运行一次 <code>scripts/delivery/deliver_schematic.py --model --model-timeout 120</code>
（Claude claude-opus-5-5，effort medium；L1 最多 3 次迭代，L2 最多 2 轮；3 个电路并行）。代码版本 {commit}（= main 上 Yaohui 的 1edd830 + AGENTS.md）。<br>
<b>参考图</b>：原书图（datasets/…/original/&lt;id&gt;/figure.png），在全部运行结束后才复制进来，只用于对比，<b>没有参与 L1/L2，也没有给 Claude</b>。
Claude 只看到解析后的网表文字和当前布局渲染出的图片。<br>
<b>图</b>：基线、L1、L2 三张图都由同一个正式渲染器从各阶段保存的布局画出，点击图片可以放大。<br>
<b>模型用量</b>（本批时间段内）：{use['calls']} 次调用，Claude Code 估算 ${use['cost']:.2f}（按 API 价格折算，实际消耗订阅额度），出错 {use['errors']} 次。
运行时间 {esc(start)} 至 {esc(end)}。<br>
<b>指标</b>：问题数是 L1 的加权问题数（越少越好）；规则评分是 L2 的 rubric 分数（越高越好）；IR/SVG 是布局层和实际 SVG 层与原网表的连接比对。
</div>
<h2>总览</h2>
<p>L1 降低了问题数：{stats['l1_better']}/{N} 个；L2 在 L1 基础上又有改进：{stats['l2_better']}/{N} 个；
最终交付 L2 结果 {stats['final']}/{N} 个，退回 {stats['fallback']}/{N} 个；最终图两层验收都通过 {stats['pass']}/{N} 个。</p>
{summary}
<div class="box"><b>注意 LABELIZE</b>：{('、'.join(labelized) or '无')} 的 L2 采用了 <code>LABELIZE</code>（红字），即把某个网络的连线整条删掉，
改成在各个引脚旁写同一个网络名。验收按“同名即相连”判定，所以连接仍然正确，交叉数和线长也会大幅下降；
但器件之间看不到连线，人读图时要自己按名字找对应关系，<b>可读性不一定更好</b>（比较一下 ag-734 的 L1 和 L2 两张图）。
现有指标没有惩罚这种情况，所以这些电路的“交叉→0”不能直接当作改进。<br>
<b>局部接地 / 电源符号</b>（Yaohui 12-05 新增）是可选功能，默认关闭：第一次运行没有开启。之后用缓存重放同样的 Claude 回答、
加上 <code>--local-ground --local-supply</code> 再交付一次（0 次新模型调用，L2 布局逐字节相同），结果作为每个电路的第五张图。<br>
“最终交付 L2 结果”表示流水线正常走完、没有退回；如果 L1、L2 都没有采用修改，交付的图就和基线一样。</div>
<p class="muted">每个电路只跑一次。Claude 每次回答不同，单次结果有随机性；这里的 L1 是正式交付流程中的一问一答式 L1，和之前 proto20 复现里的多轮会话式 L1 不同，数字不能直接比较。</p>
{''.join(sections)}
<div id="zoom" onclick="this.style.display='none'"><img></div>
<script>document.querySelectorAll('figure img').forEach(i=>i.onclick=()=>{{const z=document.getElementById('zoom');z.firstChild.src=i.src;z.style.display='block'}})</script>
</body></html>"""
    (RUN / "report_CN.html").write_text(page, encoding="utf-8")
    print(RUN / "report_CN.html", f"{len(page) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
