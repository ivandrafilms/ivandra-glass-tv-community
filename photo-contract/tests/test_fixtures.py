import json
from pathlib import Path

import pytest

from ivandra_photo_contract.fixtures import build
from ivandra_photo_contract.validator import AcceptedLedger, classify_ack, validate_dir


@pytest.fixture(scope="session")
def fx(tmp_path_factory):
    root = tmp_path_factory.mktemp("fx")
    return root, build(root)


def _exp(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def test_exchange_cases(fx):
    root, idx = fx
    assert len(idx["exchange"]) >= 40
    for name in idx["exchange"]:
        exp = _exp(root / "exchange" / f"{name}.expected.json")
        r = validate_dir(root / "exchange" / name)
        assert (r.status, r.code) == (exp["status"], exp["code"]), (name, r.detail)


def test_receipt_cases(fx):
    root, idx = fx
    assert len(idx["receipts"]) >= 24
    mraw = (root / "exchange" / "valido-1" / "manifest.json").read_bytes()
    for name in idx["receipts"]:
        exp = _exp(root / "receipts" / f"{name}.expected.json")
        a = classify_ack(mraw, (root / "receipts" / f"{name}.json").read_bytes())
        assert a.status == exp["windows_status"], (name, a.detail)


def test_sequences(fx):
    root, _ = fx
    for seq in json.loads((root / "sequences.json").read_text(encoding="utf-8")):
        led = AcceptedLedger()
        for name, status, code in seq["steps"]:
            r = led.import_dir(root / "exchange" / name)
            assert (r.status, r.code) == (status, code), seq["name"]


def test_only_one_format(fx):
    root, _ = fx
    versions = set()
    for p in (root / "exchange").glob("*/manifest.json"):
        try:
            versions.add(json.loads(p.read_bytes()).get("version"))
        except ValueError:
            pass
    assert "candidate-A" not in versions and "candidate-B" not in versions
    assert not list(root.rglob("*slot*"))


def test_fixtures_synthetic_small_and_without_local_paths(fx):
    root, _ = fx
    total = sum(p.stat().st_size for p in root.rglob("*") if p.is_file())
    assert total < 12 * 1024 * 1024
    for p in root.rglob("*.json"):
        txt = p.read_bytes().decode("utf-8", errors="replace")
        assert "C:\\" not in txt and "/home/" not in txt and "/workspace" not in txt


def test_build_is_idempotent(tmp_path):
    assert build(tmp_path / "x") == build(tmp_path / "x")


def test_unrelated_folder_is_preserved(tmp_path):
    keep = tmp_path / "notes.txt"
    keep.write_bytes(b"keep me")
    with pytest.raises(FileExistsError):
        build(tmp_path)
    assert list(tmp_path.iterdir()) == [keep]
    assert keep.read_bytes() == b"keep me"


def test_modified_example_is_preserved(tmp_path):
    build(tmp_path)
    sample = tmp_path / "exchange" / "valido-1" / "photo-1.jpg"
    sample.write_bytes(b"local edit")
    with pytest.raises(FileExistsError):
        build(tmp_path)
    assert sample.read_bytes() == b"local edit"


def test_symlink_output_is_refused(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "link"
    try:
        link.symlink_to(real, target_is_directory=True)
    except OSError:
        pytest.skip("directory symlinks unavailable")
    with pytest.raises(FileExistsError):
        build(link)
    assert not list(real.iterdir())
