from phi_local.data import Catalog


def test_catalog_has_charters_and_verified_difficulty_video_links():
    catalog = Catalog()
    credits = next(song for song in catalog.songs if song["id"] == "Credits.Frums")
    assert credits["charters"]["AT"] == "_鉄 (Isotope 59)"
    assert credits["difficulties"]["AT"] == 15.8
    assert credits["videos"]["AT"] == "https://www.bilibili.com/video/BV1Rjuc6XEDy?p=1"
    assert credits["videos"]["EZ"] == "https://www.bilibili.com/video/BV1Rjuc6XEDy?p=4"
    assert "SP" not in credits["videos"]


def test_legacy_video_is_not_claimed_as_a_current_constant():
    catalog = Catalog()
    glaciaxion = next(song for song in catalog.songs if song["id"] == "Glaciaxion.SunsetRay")
    assert glaciaxion["videos"]["LY"].startswith("https://www.bilibili.com/video/BV1ijuc6XEGx")
    assert "LY" not in glaciaxion["difficulties"]


def test_distinct_videos_for_same_title_merge_only_unambiguous_difficulties():
    song = next(
        song for song in Catalog().songs if song["id"] == "RetributionCycleofRedemption.ArdolfvsDaily天利"
    )
    assert "BV1c4aGzKE8R" in song["videos"]["IN"]
    assert "BV1a6w3zkEBF" in song["videos"]["SP"]
    assert "SP" not in song["difficulties"]
