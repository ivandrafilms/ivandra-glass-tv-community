"""Simulate one photo exchange locally, without Qt, ADB, a TV or personal files."""
from pathlib import Path
import json
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
for module in ("photo-contract", "windows-assistant"):
    sys.path.insert(0, str(ROOT / module / "src"))

from ivandra_assistant.package import build_package
from ivandra_assistant.prepare import Framing, load_source, prepare
from ivandra_photo_contract.fixtures import synthetic_jpeg
from ivandra_photo_contract.validator import classify_ack, receipt_for, validate_dir


def check(label, actual, expected):
    if actual != expected:
        raise RuntimeError(f"{label}: expected {expected}, got {actual}")
    print(f"{label}: {actual}")


def run():
    with tempfile.TemporaryDirectory(prefix="ivandra-demo-") as tmp:
        folder = Path(tmp)
        source = folder / "synthetic.jpg"
        source.write_bytes(synthetic_jpeg(42, size=(1600, 1200)))
        jpeg, _ = prepare(load_source(source), Framing())
        package = build_package(jpeg, folder / "exchange")
        manifest = package.manifest_bytes
        check("1. Desktop", classify_ack(manifest, None).status, "IMPORT_PENDING_ACK")
        result = validate_dir(package.path)
        check("2. Reference validator", result.status, "ACCEPTED")
        simulated = json.dumps(receipt_for(result)).encode("utf-8")
        check("3. Simulated receipt", classify_ack(manifest, simulated).status, "VERIFIED_ACCEPTED")
        # A file of exactly the same size can still be different.
        photo = package.path / "photo-1.jpg"
        altered = bytearray(photo.read_bytes())
        altered[len(altered) // 2] ^= 1
        photo.write_bytes(altered)
        check("4. Changed JPEG", validate_dir(package.path).code, "HASH_MISMATCH")
    print("OK - simulation only. No device contacted. Temporary files removed.")


if __name__ == "__main__":
    run()
