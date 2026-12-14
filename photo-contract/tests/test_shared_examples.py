"""Keep the invalid author example synthetic in both consumers of the format."""
import json
from pathlib import Path

import pytest

from ivandra_photo_contract import fixtures
from ivandra_photo_contract.validator import validate_dir


def test_invalid_author_is_a_shared_synthetic_example(tmp_path):
    android = Path(__file__).resolve().parents[2] / "android"
    if not android.exists():
        pytest.skip("standalone validator checkout")
    shared = android / "launcher/src/test/resources/shared/photo-exchange-fixtures-v0.2.0"
    generated = tmp_path / "samples"
    fixtures.build(generated)
    for root in (shared, generated):
        case = root / "exchange/createdBy-personal"
        manifest = json.loads((case / "manifest.json").read_bytes())
        assert manifest["createdBy"] == "Prueba Á"
        assert validate_dir(case).code == "BAD_MANIFEST"
