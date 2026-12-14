"""Regresión CI Windows (alpha3): los esquemas verificados por SHA-256 no deben
sufrir la conversión LF -> CRLF de Git. Ver .gitattributes en la raíz del repo."""
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
HASHED = [
    REPO / "windows-assistant/packaging/direccion-schemas/photo-manifest-v0.2.0.schema.json",
    REPO / "windows-assistant/packaging/direccion-schemas/photo-receipt-v0.2.0.schema.json",
    REPO / "photo-contract/schemas/photo-manifest-v0.2.0.schema.json",
    REPO / "photo-contract/schemas/photo-receipt-v0.2.0.schema.json",
]


@pytest.mark.parametrize("path", HASHED, ids=lambda p: p.parent.name + "/" + p.name)
def test_hashed_schema_has_no_crlf(path):
    raw = path.read_bytes()
    assert b"\r" not in raw, (
        f"{path.name} contiene CR (CRLF): Git convirtió los finales de línea al hacer el checkout. "
        "Comprueba que .gitattributes, en la raíz del repo, marca este fichero como -text."
    )


def test_gitattributes_protects_hashed_schemas():
    ga = (REPO / ".gitattributes").read_text(encoding="utf-8")
    assert "windows-assistant/packaging/direccion-schemas/*.json  -text" in ga
    assert "photo-contract/schemas/*.schema.json                  -text" in ga


@pytest.mark.skipif(shutil.which("git") is None, reason="git no disponible")
def test_git_check_attr_text_unset():
    try:
        inside = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=REPO,
                                capture_output=True, text=True).stdout.strip() == "true"
    except OSError:
        inside = False
    if not inside:
        pytest.skip("no es un repositorio git")
    rels = [p.relative_to(REPO).as_posix() for p in HASHED]
    out = subprocess.run(["git", "check-attr", "text", "--", *rels], cwd=REPO,
                         capture_output=True, text=True, check=True).stdout
    for rel in rels:
        assert f"{rel}: text: unset" in out, out
