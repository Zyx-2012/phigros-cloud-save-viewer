"""Regression tests for upstream-style local HTML reports."""

import pytest


def state():
    from phi_local.scores import analyze

    constants = {f"x{i}": [5, 9, 13 + i / 100, 0] for i in range(60)}
    records = {
        f"x{i}": {"IN": {"score": 1000000 if i < 3 else 980000, "acc": 100 if i < 3 else 98}}
        for i in range(60)
    }
    return {
        "nickname": '<img src=x onerror="alert(1)">',
        "report": analyze({"gameRecord": records}, constants),
        "user": {},
        "progress": {},
        "synced_at": "2026-10-31T10:00:00+00:00",
        "source": "import",
    }


def test_report_uses_upstream_cards_overflow_and_slot_histogram():
    from phi_local.reports import render_html

    html = render_html(state(), "b30")
    assert html.count('class="song phi_song"') == 3
    assert html.count('class="song b_song"') == 27
    assert html.count('class="histogram-slot"') == 30
    assert "OVER FLOW" in html
    assert "#33" in html
    assert "<img src=x onerror=" not in html
    assert "谱面实力分析" not in html
    assert "<script" not in html


def test_pgr_marks_missing_tag_votes_instead_of_fabricating_a_radar():
    from phi_local.reports import render_html

    html = render_html(state(), "pgr")
    assert "谱面实力分析" in html
    assert "本地没有谱面投票数据" in html
    assert 'class="tag-radar"' not in html
    assert html.count('class="histogram-slot"') == 30


def test_b50_is_extended_display_not_a_new_rks_formula():
    from phi_local.reports import render_html

    html = render_html(state(), "b50")
    assert "#47" in html
    assert "#48" not in html
    assert "B50" in html
    assert html.count('class="histogram-slot"') == 30


def test_uses_actual_avatar_from_user_data_and_rejects_path_traversal():
    from phi_local.reports import render_html

    save = state()
    save["user"] = {"avatar": "Introduction"}
    assert "/html/avatar/Introduction.png" in render_html(save)
    save["user"] = {"avatar": "../../secrets"}
    assert "../../secrets.png" not in render_html(save)


@pytest.mark.parametrize("mode", ["../../secrets", "unknown"])
def test_unknown_report_mode_is_rejected(mode):
    from phi_local.reports import render_html

    with pytest.raises(ValueError):
        render_html(state(), mode)
