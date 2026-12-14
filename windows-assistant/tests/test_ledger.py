import json
import shutil

import pytest

from ivandra_assistant.ledger import CONFIRMED, STATUS_LABELS, Ledger, LedgerError
from ivandra_assistant.package import build_package
from ivandra_assistant.prepare import Framing, load_source, prepare
from ivandra_photo_contract.validator import RECEIPT_PROTOCOL, receipt_for, validate_dir

from synthetic import save, scene


@pytest.fixture
def setup(tmp_path):
    jpeg, _ = prepare(load_source(save(scene(2400, 1600), tmp_path / "s.jpg")), Framing())
    res = build_package(jpeg, tmp_path / "paquetes")
    led = Ledger(tmp_path / "envios.json")
    e = led.add_package(res)
    return tmp_path, led, res, e


def _receipt(tmp_path, res, name="r.json", **over):
    r = receipt_for(validate_dir(res.path))
    r.update(over)
    p = tmp_path / name
    p.write_text(json.dumps(r), encoding="utf-8")
    return p


def test_pending_is_never_confirmed(setup):
    _, led, _, e = setup
    assert e["status"] == "IMPORT_PENDING_ACK" and not Ledger.is_confirmed(e)
    for st, label in STATUS_LABELS.items():
        if st not in CONFIRMED:
            assert "confirmada" not in label.lower() or "sin" in label.lower()
            assert "importada" not in label.lower() or st == "VERIFIED_ALREADY_ACCEPTED"


def test_manual_report_is_not_confirmation(setup):
    _, led, res, _ = setup
    e = led.mark_manual(res.transfer_id)
    assert e["status"] == "MANUAL_REPORTED_NO_MACHINE_ACK" and not Ledger.is_confirmed(e)


def test_valid_receipt_confirms_and_persists(setup):
    tmp, led, res, _ = setup
    e = led.load_receipt(res.transfer_id, _receipt(tmp, res))
    assert e["status"] == "VERIFIED_ACCEPTED" and Ledger.is_confirmed(e)
    again = Ledger(tmp / "envios.json").get(res.transfer_id)
    assert again["status"] == "VERIFIED_ACCEPTED" and again["history"][-1]["receiptSha256"]


def test_receipt_verifiable_after_package_folder_deleted(setup):
    tmp, led, res, _ = setup
    rp = _receipt(tmp, res)
    shutil.rmtree(res.path)
    assert led.load_receipt(res.transfer_id, rp)["status"] == "VERIFIED_ACCEPTED"


@pytest.mark.parametrize("over,status", [
    ({"manifestSha256": "0" * 64}, "ACK_INVALID"),
    ({"transferId": "0f2c6a1e-3b7d-4c58-9e21-6d4f8a0b1c2d"}, "ACK_INVALID"),
    ({"status": "REJECTED", "code": "USER_CANCELLED", "photos": []}, "VERIFIED_REJECTED"),
    ({"status": "ALREADY_ACCEPTED"}, "VERIFIED_ALREADY_ACCEPTED"),
    ({"protocol": "ivandra-photo"}, "ACK_INVALID"),
])
def test_receipt_outcomes(setup, over, status):
    tmp, led, res, _ = setup
    assert led.load_receipt(res.transfer_id, _receipt(tmp, res, **over))["status"] == status


def test_correlation_code_file_is_not_a_receipt(setup):
    tmp, led, res, _ = setup
    p = tmp / "codigo.txt"
    p.write_text(res.correlation_code)
    assert led.load_receipt(res.transfer_id, p)["status"] == "ACK_INVALID"


def test_oversized_receipt_rejected_without_reading_all(setup):
    tmp, led, res, _ = setup
    p = tmp / "grande.json"
    p.write_bytes(b"{" + b" " * 50_000_000 + b"}")
    assert led.load_receipt(res.transfer_id, p)["status"] == "ACK_INVALID"


def test_confirmed_not_downgraded(setup):
    tmp, led, res, _ = setup
    led.load_receipt(res.transfer_id, _receipt(tmp, res))
    e = led.load_receipt(res.transfer_id, _receipt(tmp, res, "b.json", manifestSha256="1" * 64))
    assert e["status"] == "VERIFIED_ACCEPTED" and "ignorado" in e["history"][-1]["detail"]
    assert led.mark_manual(res.transfer_id)["status"] == "VERIFIED_ACCEPTED"


def test_tampered_ledger_entry_refuses_verification(setup):
    tmp, led, res, e = setup
    e["manifest"] = e["manifest"].replace("ivandra-windows", "ivandra-xxxxxxx")
    with pytest.raises(LedgerError):
        led.load_receipt(res.transfer_id, _receipt(tmp, res))


def test_corrupt_ledger_is_not_overwritten(tmp_path):
    p = tmp_path / "envios.json"
    p.write_text("{roto", encoding="utf-8")
    with pytest.raises(LedgerError):
        Ledger(p)
    assert p.read_text(encoding="utf-8") == "{roto"


def test_ledger_has_no_original_photo_name(setup):
    tmp, led, res, _ = setup
    txt = (tmp / "envios.json").read_text(encoding="utf-8")
    assert "s.jpg" not in txt


def test_unknown_transfer(setup):
    tmp, led, res, _ = setup
    with pytest.raises(LedgerError):
        led.mark_manual("00000000-0000-4000-8000-000000000000")


def test_cli_roundtrip(tmp_path, capsys):
    from ivandra_assistant.cli import main
    src = save(scene(2000, 3000), tmp_path / "v.jpg")
    assert main(["--home", str(tmp_path / "h"), "prepare", str(src), "--cy", "0.2"]) == 0
    out = capsys.readouterr().out
    assert "AVISO [alto]" in out and "IMPORT_PENDING_ACK" in out and "no confirma" in out
    led = Ledger(tmp_path / "h" / "envios.json")
    tid = led.entries[0]["transferId"]
    assert main(["--home", str(tmp_path / "h"), "manual", tid]) == 0
    assert "MANUAL_REPORTED_NO_MACHINE_ACK" in capsys.readouterr().out
