"""Pillow B30: phi-plugin-inspired 3-column slanted cards, no browser dependency.
Layout reference: Catrong/phi-plugin resources/html/b19 (Apache-2.0).
This is a new renderer, not a pixel-identical export of every bot theme.
"""

import io
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from .artwork import ArtworkCache

COLORS = {"EZ": "#76cbae", "HD": "#75b9dd", "IN": "#ed7d8f", "AT": "#c6a4ed"}


@lru_cache(maxsize=64)
def font(size: int, bold=False):
    candidates = (["C:/Windows/Fonts/msyhbd.ttc"] if bold else ["C:/Windows/Fonts/msyh.ttc"]) + [
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


def fitted(draw, text, size, width, bold=False):
    text = str(text).replace("\n", " ")
    while len(text) > 1 and draw.textlength(text, font=font(size, bold)) > width:
        text = text[:-2] + "…"
    return text


def title_layout(text: str, width: int):
    """Fit at most two measured lines; retain full titles whenever possible."""
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    for size in range(23, 15, -1):
        lines, current = [], ""
        for char in text.replace("\n", " "):
            if current and probe.textlength(current + char, font=font(size, True)) > width:
                split = current.rfind(" ") + 1
                if split:
                    lines.append(current[:split])
                    current = current[split:]
                else:
                    lines.append(current)
                    current = ""
            current += char
        lines.append(current)
        if len(lines) <= 2:
            return size, lines
    return 16, [lines[0], fitted(probe, "".join(lines[1:]), 16, width, True)]


def render_b30(state: dict, artwork_dir: Path) -> bytes:
    report = state["report"]
    canvas = Image.new("RGB", (1800, 2500), "#15222f")
    art = ArtworkCache(artwork_dir, [])
    featured = report["phi"] + report["best"]
    if featured and art.path(featured[0]["id"]).exists():
        with Image.open(art.path(featured[0]["id"])) as image:
            background = ImageOps.fit(image.convert("RGB"), canvas.size).filter(ImageFilter.GaussianBlur(35))
        canvas = Image.blend(background, canvas, 0.84)
    draw = ImageDraw.Draw(canvas)
    for x in range(-1500, 2000, 160):
        draw.line((x, 2500, x + 1800, 0), fill="#243543", width=1)
    draw.polygon([(0, 0), (1250, 0), (1080, 280), (0, 280)], fill="#0d1823")
    draw.text((64, 36), "PHIGROS", font=font(40, True), fill="#e1edf5")
    draw.text((1450, 32), "BEST 30", font=font(42, True), fill="#d6bd83")
    nickname = fitted(draw, state.get("nickname", "Phigros Player"), 49, 850, True)
    draw.text((62, 97), nickname, font=font(49, True), fill="white")
    draw.text((65, 178), f"RKS  {report['rks']:.4f}", font=font(38, True), fill="#a4ddf4")
    source = "LOCAL IMPORT" if state.get("source") == "import" else "CLOUD SAVE"
    draw.text((65, 235), f"{source}   /   P3 + B27   /   PHI LOCAL", font=font(19), fill="#9daebb")
    stats_x = 1190
    for col, heading in enumerate(["PLAY", "CLEAR", "FC", "φ"]):
        draw.text((stats_x + 110 + col * 113, 112), heading, font=font(20), fill="#8fa5b7", anchor="mm")
    for i, (level, stat) in enumerate(report["stats"].items()):
        y = 134 + i * 31
        draw.text((stats_x, y), level, font=font(19, True), fill=COLORS[level])
        for col, key in enumerate(["played", "cleared", "fc", "phi"]):
            draw.text(
                (stats_x + 110 + col * 113, y + 14), str(stat[key]), font=font(20), fill="white", anchor="mm"
            )
    target = {(r["id"], r["level"]): r["target_acc"] for r in report.get("suggestions", [])}

    def card(record, position, label, is_phi=False):
        col, row = position % 3, position // 3
        x, y = 60 + col * 568, 330 + row * 202
        width, height = 544, 180
        panel = Image.new("RGB", (width, height), "#f3f5f4")
        pen = ImageDraw.Draw(panel)
        accent = "#e5c579" if is_phi else COLORS.get(record["level"], "#80bfd4") if record else "#4e6677"
        pen.polygon([(0, 0), (257, 0), (218, height), (0, height)], fill="#334656")
        if record:
            path = art.path(record["id"])
            if path.exists():
                with Image.open(path) as image:
                    cropped = ImageOps.fit(image.convert("RGB"), (257, height))
                mask = Image.new("L", (257, height))
                ImageDraw.Draw(mask).polygon([(0, 0), (257, 0), (218, height), (0, height)], fill=255)
                panel.paste(cropped, (0, 0), mask)
            else:
                pen.text((32, 70), "NO ARTWORK", font=font(16), fill="#9aafc0")
        pen.rectangle((0, 0, 65, 32), fill=accent)
        pen.text((24, 2), label, font=font(19, True), fill="#12202b")
        if record:
            title_size, title_lines = title_layout(record["title"], 273)
            for line_number, line in enumerate(title_lines):
                pen.text((258, 4 + line_number * 24), line, font=font(title_size, True), fill="#172a39")
            pen.text((258, 55), f"{record['score']:07d}", font=font(35, True), fill="#142735")
            pen.line((258, 98, 526, 98), fill="#c4cfd6", width=2)
            pen.text((259, 107), f"{record['acc']:.2f}%", font=font(23), fill="#2d4353")
            grade = record["grade"]
            pen.text((477, 107), grade, font=font(28, True), fill="#b28d35" if is_phi else "#416a82")
            suggestion = target.get((record["id"], record["level"]))
            note = f"目标 ACC  {suggestion:.2f}%" if suggestion else "ALL PERFECT" if is_phi else "—"
            pen.text((260, 147), note, font=font(16), fill="#637b89")
            pen.polygon([(0, 140), (218, 140), (210, 180), (0, 180)], fill="#162836")
            constant = record.get("difficulty")
            pen.text((9, 147), f"{record['level']} {constant:.1f}", font=font(20, True), fill=accent)
            pen.text((117, 148), f"{record['rks']:.2f}", font=font(20, True), fill="white")
        else:
            pen.text((263, 50), "NO RECORD", font=font(25, True), fill="#536e81")
            pen.text((263, 99), "空缺计为 0 RKS", font=font(20), fill="#8094a1")
        mask = Image.new("L", (width, height))
        ImageDraw.Draw(mask).polygon([(18, 0), (width, 0), (width - 18, height), (0, height)], fill=255)
        canvas.paste(panel, (x, y), mask)

    for index in range(3):
        card(report["phi"][index] if index < len(report["phi"]) else None, index, f"P{index + 1}", True)
    for index in range(27):
        card(report["best"][index] if index < len(report["best"]) else None, index + 3, f"B{index + 1}")
    draw = ImageDraw.Draw(canvas)
    stamp = (state.get("synced_at") or "offline").replace("T", " ")[:19]
    draw.text((64, 2380), f"SAVE  {stamp}    /    (P3 + B27) ÷ 30", font=font(23), fill="#c3d0d8")
    draw.text(
        (64, 2423),
        "Layout reference: phi-plugin  ·  Generated locally with Phi Local",
        font=font(20),
        fill="#8fa8ba",
    )
    if report.get("warnings"):
        draw.text((1120, 2380), "存在缺失定数，详见网页警告", font=font(21), fill="#e1c884")
    output = io.BytesIO()
    canvas.save(output, format="PNG", optimize=True)
    return output.getvalue()
