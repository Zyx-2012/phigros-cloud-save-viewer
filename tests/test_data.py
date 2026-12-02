import io
import json
import zipfile

import pytest


def test_encrypted_store_roundtrip_and_clear(tmp_path):
    from phi_local.storage import LocalStore

    store = LocalStore(tmp_path)
    store.save({"token": "private-test-value", "nested": {"rks": 15.5}})
    assert b"private-test-value" not in store.path.read_bytes()
    assert store.load()["nested"]["rks"] == 15.5
    assert LocalStore(tmp_path).load()["token"] == "private-test-value"
    store.clear()
    assert store.load() == {}


def test_binary_save_import_uses_real_upstream_parser():
    from PhigrosScoreLibrary import DifficultyTable, create_sample_save, write_save

    from phi_local.data import Catalog, decode_save

    payload = write_save(create_sample_save(DifficultyTable.bundled()))
    parsed = decode_save(payload)
    assert parsed["gameRecord"]
    assert Catalog().report(parsed)["best"]


def test_rejects_zip_bomb_before_decryption():
    from phi_local.data import decode_save

    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("gameRecord", b"0" * 9_000_000)
    with pytest.raises(ValueError):
        decode_save(output.getvalue())


def test_json_import_validates_schema():
    from phi_local.data import decode_save

    for invalid in [{"sessionToken": "no"}, {"gameRecord": {"x": {"IN": {"acc": "bad"}}}}]:
        with pytest.raises(ValueError):
            decode_save(json.dumps(invalid).encode())
