import io

from PIL import Image, ImageDraw


def test_rank_badge_has_safe_left_inset_inside_slanted_mask(tmp_path):
    from phi_local.data import Catalog
    from phi_local.render import font, render_b30

    report = Catalog().report({"gameRecord": {}})
    image = Image.open(io.BytesIO(render_b30({"report": report}, tmp_path)))
    reference = Image.new("RGB", (70, 32), "#e5c579")
    ImageDraw.Draw(reference).text((24, 2), "P1", font=font(19, True), fill="#12202b")
    assert image.crop((84, 332, 120, 359)).tobytes() == reference.crop((24, 2, 60, 29)).tobytes()


def test_long_title_is_wrapped_without_losing_characters():
    from phi_local.render import title_layout

    title = "Chronos Collapse - La Campanella"
    size, lines = title_layout(title, 273)
    assert len(lines) <= 2
    assert "".join(lines) == title
    assert size >= 16
    assert any("Campanella" in line for line in lines)
