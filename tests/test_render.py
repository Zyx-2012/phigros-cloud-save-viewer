import io

import pytest
from PIL import Image


def test_b30_image_download_is_real_png_and_handles_empty_phi(tmp_path):
    from phi_local.data import Catalog
    from phi_local.render import render_b30

    report = Catalog().report({"gameRecord": {"Credits.Frums": {"IN": {"score": 950000, "acc": 98.2}}}})
    raw = render_b30({"nickname": "测试用户 <script>", "report": report, "source": "import"}, tmp_path)
    image = Image.open(io.BytesIO(raw))
    assert image.format == "PNG" and image.width == 1800 and image.height > 1800
    assert image.getextrema()[0][0] != image.getextrema()[0][1]


def test_asset_cache_validates_song_id_and_persists_real_image(tmp_path):
    from phi_local.artwork import ArtworkCache

    output = io.BytesIO()
    Image.new("RGB", (100, 60), "red").save(output, format="PNG")
    cache = ArtworkCache(tmp_path, {"Credits.Frums"}, fetcher=lambda url: output.getvalue())
    result = cache.prefetch(["Credits.Frums", "Credits.Frums"])
    assert result == {"downloaded": 1, "cached": 0, "failed": 0}
    assert cache.path("Credits.Frums").is_file()
    assert cache.prefetch(["Credits.Frums"])["cached"] == 1
    with pytest.raises(ValueError):
        cache.prefetch(["../../secrets"])


def test_image_api_requires_save_and_serves_png(tmp_path):
    from fastapi.testclient import TestClient

    from phi_local.app import create_app

    with TestClient(create_app(tmp_path)) as client:
        assert client.get("/api/b30.png").status_code == 409
        h = {"X-Phi-Local": client.get("/api/session").json()["csrf"]}
        assert (
            client.post(
                "/api/import", headers=h, files={"file": ("x.json", b'{"gameRecord":{}}')}
            ).status_code
            == 200
        )
        response = client.get("/api/b30.png")
        assert response.headers["content-type"] == "image/png"
        assert Image.open(io.BytesIO(response.content)).width == 1200
        assert client.get("/api/art/../../not-a-song").status_code == 404
