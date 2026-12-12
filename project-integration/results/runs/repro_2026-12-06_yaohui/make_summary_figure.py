"""Build summary_CN.png: one figure with every reproduction result. Run in this folder."""
import base64, io, json
from pathlib import Path
import resvg_py
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
FONT = "/System/Library/Fonts/STHeiti Medium.ttc"
f = lambda size: ImageFont.truetype(FONT, size)
W, PAD = 2400, 40
GREEN, GREY, BLUE = (22, 128, 60), (90, 90, 90), (30, 80, 160)

def svg(path, width, max_h=None):
    png = resvg_py.svg_to_bytes(svg_path=str(HERE / path), zoom=3)
    png = bytes(png) if not isinstance(png, str) else base64.b64decode(png)
    im = Image.open(io.BytesIO(png)).convert("RGBA")
    bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im)
    im = bg.convert("RGB"); bbox = Image.eval(im, lambda v: 255 - v).getbbox()
    im = im.crop(bbox) if bbox else im
    w, h = width, int(im.height * width / im.width)
    if max_h and h > max_h:
        w, h = int(im.width * max_h / im.height), max_h
    return im.resize((w, h), Image.LANCZOS)

def report(d):
    a = json.load(open(HERE / d / "delivery.json"))
    r = json.load(open(HERE / d / [x["report"] for x in a["attempts"] if x["origin"] == a["delivered_from"]][0]))
    return r, a

def last(d, log):
    ev = [json.loads(l) for l in open(HERE / d / log)]
    return ev[-1]

blocks = []   # (title, subtitle, [(image, caption lines)])
L = json.load(open(HERE / "l2_reference_result.json"))
cap = lambda k: [f"{'旧：第一个通过就用' if k == 'first' else '新：比较后选最好'}（pick={k}）",
                 f"线长 {L[k]['wire_length']:.0f} · 交叉 {L[k]['crossings']:.0f} · 拐弯 {L[k]['bends']:.0f} · 评分 {L[k]['score']:.4f}",
                 "IR 6/6、SVG 6/6 通过 · 4 条电源轨警告"]
blocks.append(("① L2 候选选择：从“第一个通过”改为“选最好”",
               "参考风格测试电路，规则模式。与 docs/L2_REFERENCE_STYLE.md 的数字完全一致 √",
               [(svg("l2ref_first.svg", 1000), cap("first")), (svg("l2ref_best.svg", 1000), cap("best"))]))
names = {"plain": "普通画法（长电源线/地线）", "ground": "只加接地符号", "supply": "只加电源符号",
         "both": "接地 + 电源符号都加"}
items = []
for k in ("plain", "ground", "supply", "both"):
    r, a = report(f"delivery_{k}")
    g, s = (a.get("local_ground") or {}).get("symbols", 0), (a.get("local_supply") or {}).get("symbols", 0)
    warn = sum(d.get("severity") == "warning" for d in r["diffs"])
    items.append((svg(f"delivery_{k}/drawing.svg", 520, max_h=380),
                  [names[k], f"接地符号 {g} · 电源符号 {s}", f"IR/SVG 6/6 通过 · 警告 {warn} 条"]))
blocks.append(("② 可选的局部接地 / 电源符号", "同一电路四种交付。与 LOCAL_GROUND / LOCAL_SUPPLY 文档一致 √（连跑 3 次 SVG 相同）", items))
items = []
for d, label in (("ag1605_rule_new", "起点（L2 无修改）"), ("ag1605_model_old", "旧版 497769a + 真实 Claude"),
                 ("ag1605_model_new", "新版 1edd830 + 真实 Claude")):
    e = last(d, "l2.jsonl"); m = e["metrics"]; r, a = report(d)
    calls = {"ag1605_rule_new": "规则模式", "ag1605_model_old": "11 次模型调用 · 263 s",
             "ag1605_model_new": "18 次模型调用 · 381 s"}[d]
    items.append((svg(f"{d}/drawing.svg", W - 2 * PAD - 40),
                  [label, f"交叉 {m['crossings']:.0f} · 线长 {m['wire_length']:.0f} · 拐弯 {m['bends']:.0f} · 面积 {m['area']:.0f}",
                   f"评分 {e['score']:.4f} · IR/SVG 13/13 通过 · {calls}"]))
blocks.append(("③ ag-1605 真实 Claude 新旧对比（各跑一次）",
               "Yaohui 原实验的输入未提交，无法逐字复现；这是同口径的新一次实验。两版 L1 代码相同而结果不同 → 差异含 Claude 随机性，单次不能归因",
               items))

rows = ["复现对象 1edd830（Yaohui 2026-12-05）；对照 497769a（改动前）；干净 worktree，Python .venv，schemdraw 0.23",
        "√ project-integration 测试 559 passed / 4 warnings（与他一致）     √ project/ 测试 509 passed",
        "√ L2 选最好：线长 136→112、评分 0.9391→0.9917     √ 局部符号：2+2 个、0 警告     △ ag-1605：无法逐字复现，新实验见 ③"]

def layout(draw):
    y = PAD
    if draw: draw.text((PAD, y), "Yaohui 改动本地复现总览（2026-12-06）", font=f(56), fill="black")
    y += 80
    for line in rows:
        if draw: draw.text((PAD, y), line, font=f(28), fill=GREY if line == rows[0] else GREEN)
        y += 42
    for title, sub, imgs in blocks:
        y += 30
        if draw: draw.line((PAD, y, W - PAD, y), fill=(200, 200, 200), width=3)
        y += 20
        if draw: draw.text((PAD, y), title, font=f(40), fill=BLUE)
        y += 56
        if draw: draw.text((PAD, y), sub, font=f(24), fill=GREY)
        y += 50
        per_row = 2 if len(imgs) == 2 else (4 if len(imgs) == 4 else 2)
        if len(imgs) == 3: per_row = 1
        col_w = (W - 2 * PAD) // per_row
        for i in range(0, len(imgs), per_row):
            row = imgs[i:i + per_row]; h = 0
            for j, (im, caps) in enumerate(row):
                x = PAD + j * col_w + (col_w - im.width) // 2
                if draw:
                    canvas.paste(im, (x, y))
                    for k, c in enumerate(caps):
                        draw.text((PAD + j * col_w + 10, y + im.height + 12 + k * 34), c,
                                  font=f(28 if k == 0 else 24), fill="black" if k == 0 else GREY)
                h = max(h, im.height + 12 + len(caps) * 34)
            y += h + 30
    return y + PAD

canvas = None
H = layout(None)
canvas = Image.new("RGB", (W, H), "white")
layout(ImageDraw.Draw(canvas))
canvas.save(HERE / "summary_CN.png")
print(canvas.size)
