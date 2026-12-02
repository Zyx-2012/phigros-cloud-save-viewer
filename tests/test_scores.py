import pytest


def test_b30_is_best_27_plus_top_3_phi_with_overlap_and_fixed_denominator():
    from phi_local.scores import analyze

    records = {
        f"song{i}": {
            "IN": {"score": 1_000_000 if i < 4 else 980_000, "acc": 100 if i < 4 else 99, "fc": i < 4}
        }
        for i in range(35)
    }
    constants = {f"song{i}": [0, 0, 16 - i / 100, 0] for i in range(35)}
    report = analyze({"gameRecord": records}, constants)
    assert len(report["best"]) == 27
    assert [x["id"] for x in report["phi"]] == ["song0", "song1", "song2"]
    assert report["best"][0]["id"] == "song0"
    expected = (sum(x["rks"] for x in report["best"]) + 16 + 15.99 + 15.98) / 30
    assert report["rks"] == pytest.approx(expected)
    assert report["stats"]["IN"]["phi"] == 4


def test_suggestions_include_unplayed_charts_with_required_acc():
    from phi_local.scores import analyze

    report = analyze({"gameRecord": {}}, {"unplayed": [0, 0, 15, 0]})
    assert report["suggestions"][0]["id"] == "unplayed"
    assert report["suggestions"][0]["target_acc"] == 70.0


def test_missing_constants_are_visible_and_do_not_enter_b30():
    from phi_local.scores import analyze

    report = analyze({"gameRecord": {"unknown": {"IN": {"score": 1000000, "acc": 100}}}}, {})
    assert report["warnings"] and len(report["records"]) == 1
    assert not report["phi"] and report["rks"] == 0


@pytest.mark.parametrize("acc, expected", [(69.99, 0), (70, 1.5), (100, 13.5)])
def test_accuracy_boundary_and_missing_slots(acc, expected):
    from phi_local.scores import analyze

    report = analyze({"gameRecord": {"x": {"IN": {"score": 900000, "acc": acc}}}}, {"x": [0, 0, 13.5, 0]})
    assert report["rks"] == pytest.approx(expected / 30)


@pytest.mark.parametrize("acc", [float("nan"), float("inf"), -1, 101])
def test_invalid_accuracy_rejected(acc):
    from phi_local.scores import analyze

    with pytest.raises(ValueError):
        analyze({"gameRecord": {"x": {"IN": {"score": 1, "acc": acc}}}}, {})


def test_ap_replaces_p_slot_even_when_b_gain_alone_is_below_target():
    from phi_local.scores import analyze

    records = {f"b{i}": {"IN": {"score": 999999, "acc": 99.99}} for i in range(27)}
    constants = {f"b{i}": [0, 0, 12, 0] for i in range(27)}
    for i, difficulty in enumerate([5, 4, 3]):
        records[f"p{i}"] = {"EZ": {"score": 1000000, "acc": 100}}
        constants[f"p{i}"] = [difficulty, 0, 0, 0]
    before = analyze({"gameRecord": records}, constants)
    suggestion = next((s for s in before["suggestions"] if s["id"] == "b0"), None)
    assert suggestion is not None, "AP must not disappear just because B27 alone cannot add 0.01"
    assert suggestion["target_acc"] == 100
    assert suggestion["requires_ap"] is True
    records["b0"]["IN"] = {"score": 1000000, "acc": 100}
    after = analyze({"gameRecord": records}, constants)
    assert after["phi"][0]["id"] == "b0"
    assert suggestion["gain"] == pytest.approx(after["rks"] - before["rks"])
    assert suggestion["gain"] > 0.3
