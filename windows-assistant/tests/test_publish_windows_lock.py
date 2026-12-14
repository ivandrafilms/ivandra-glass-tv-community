"""Regresión M5 (Windows 11, 24-oct-2026): «[WinError 5] Acceso denegado» al renombrar
.partial-<id> -> <id> en Documentos\\IVANDRA\\paquetes.

Causa: otro proceso (Defender, el indexador, OneDrive) mantiene abierto un fichero de la carpeta
temporal justo después de escribirlo. En Windows no se puede renombrar una carpeta con hijos
abiertos sin FILE_SHARE_DELETE.

- Las pruebas simuladas (todas las plataformas) reproducen el error exacto con winerror=5 o 32.
- Las pruebas reales (solo Windows, CI windows-latest) abren de verdad un handle dentro de .partial.
"""
import io
import sys
import threading

import pytest
from PIL import Image

import ivandra_assistant.package as pkg
from ivandra_assistant.package import PackageError, build_package
from ivandra_photo_contract.validator import validate_dir

TID = "39ac66f0-651c-4a8c-8501-e4fee43506ac"  # el mismo identificador del informe de M5


def _jpeg():
    b = io.BytesIO()
    Image.new("RGB", (1920, 1080), (40, 90, 140)).save(b, "JPEG", quality=85)
    return b.getvalue()


def _winerr(code=5):
    e = PermissionError(13, "Acceso denegado")
    e.winerror = code
    return e


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    slept = []
    monkeypatch.setattr(pkg, "_sleep", slept.append, raising=False)
    return slept


def _assert_published(root, res):
    assert res.path == root / TID and res.path.is_dir()
    assert not (root / f".partial-{TID}").exists()
    assert validate_dir(res.path).status == "ACCEPTED"
    assert sorted(p.name for p in res.path.iterdir()) == ["manifest.json", "photo-1.jpg"]


@pytest.mark.parametrize("code", [5, 32])
def test_transient_lock_is_retried_then_atomic_rename(tmp_path, monkeypatch, no_sleep, code):
    real, calls = pkg.os.replace, []

    def flaky(src, dst):
        calls.append(1)
        if len(calls) <= 3:
            raise _winerr(code)
        return real(src, dst)

    monkeypatch.setattr(pkg.os, "replace", flaky)
    res = build_package(_jpeg(), tmp_path, TID)
    _assert_published(tmp_path, res)
    assert len(calls) == 4 and len(no_sleep) == 3
    assert any("3 reintento" in c for c in res.checks)


def test_persistent_lock_falls_back_to_verified_copy(tmp_path, monkeypatch):
    order = []
    real_write = pkg._write
    monkeypatch.setattr(pkg.os, "replace", lambda s, d: (_ for _ in ()).throw(_winerr(5)))
    monkeypatch.setattr(pkg, "_write", lambda p, d: (order.append(p.parent.name + "/" + p.name), real_write(p, d)))
    jpeg = _jpeg()
    res = build_package(jpeg, tmp_path, TID)
    _assert_published(tmp_path, res)
    assert (res.path / "photo-1.jpg").read_bytes() == jpeg
    # en la copia, manifest.json siempre el último
    assert order[-2:] == [f"{TID}/photo-1.jpg", f"{TID}/manifest.json"]
    assert any("copia verificada" in c for c in res.checks)


def test_fallback_partial_not_removable_still_publishes_with_warning(tmp_path, monkeypatch):
    monkeypatch.setattr(pkg.os, "replace", lambda s, d: (_ for _ in ()).throw(_winerr(5)))
    monkeypatch.setattr(pkg, "_rmtree_retry", lambda p: False)
    res = build_package(_jpeg(), tmp_path, TID)
    assert validate_dir(res.path).status == "ACCEPTED"
    assert any("no se pudo borrar" in c for c in res.checks)


def test_non_transient_error_is_not_retried_and_leaves_no_partial(tmp_path, monkeypatch, no_sleep):
    def boom(s, d):
        raise OSError(28, "No queda espacio")
    monkeypatch.setattr(pkg.os, "replace", boom)
    with pytest.raises(PackageError, match="No se ha podido guardar"):
        build_package(_jpeg(), tmp_path, TID)
    assert not no_sleep
    assert not (tmp_path / f".partial-{TID}").exists() and not (tmp_path / TID).exists()


def test_never_overwrites_existing_final_during_retries(tmp_path, monkeypatch):
    calls = []

    def flaky(s, d):
        calls.append(1)
        (tmp_path / TID).mkdir(exist_ok=True)  # aparece un paquete ajeno con ese id
        raise _winerr(5)

    monkeypatch.setattr(pkg.os, "replace", flaky)
    with pytest.raises(PackageError, match="Ya existe"):
        build_package(_jpeg(), tmp_path, TID)
    assert len(calls) == 1 and not (tmp_path / f".partial-{TID}").exists()


def test_own_handles_closed_before_publish(tmp_path, monkeypatch):
    """Antes de publicar, ningún fichero de .partial debe seguir abierto por el asistente."""
    import gc
    import os
    seen = {}
    real = pkg._publish

    def spy(partial, final, mraw, checks):
        gc.collect()
        fd_dir = f"/proc/{os.getpid()}/fd"
        if os.path.isdir(fd_dir):
            targets = []
            for fd in os.listdir(fd_dir):
                try:
                    targets.append(os.readlink(os.path.join(fd_dir, fd)))
                except OSError:
                    pass
            seen["open"] = [t for t in targets if str(partial) in t]
        return real(partial, final, mraw, checks)

    monkeypatch.setattr(pkg, "_publish", spy)
    build_package(_jpeg(), tmp_path, TID)
    assert seen.get("open", []) == []


# ------------------------------------------------------------------ reproducción real en Windows
win = pytest.mark.skipif(sys.platform != "win32", reason="bloqueo real de carpetas solo en Windows")


def _hold_handle_during_publish(monkeypatch, seconds):
    """Abre photo-1.jpg dentro de .partial (como haría Defender u OneDrive) justo antes del renombrado."""
    real = pkg._publish

    def with_lock(partial, final, mraw, checks):
        fh = open(partial / "photo-1.jpg", "rb")  # Python no concede FILE_SHARE_DELETE
        if seconds is None:
            try:
                return real(partial, final, mraw, checks)
            finally:
                fh.close()
        threading.Timer(seconds, fh.close).start()
        return real(partial, final, mraw, checks)

    monkeypatch.setattr(pkg, "_publish", with_lock)


@win
def test_windows_real_rename_blocked_by_open_handle_reproduces_winerror(tmp_path):
    part = tmp_path / ".partial-x"
    part.mkdir()
    (part / "photo-1.jpg").write_bytes(b"x")
    with open(part / "photo-1.jpg", "rb"):
        with pytest.raises(PermissionError) as ei:
            import os
            os.replace(part, tmp_path / "x")
    assert ei.value.winerror in (5, 32)


@win
def test_windows_real_short_lock_is_absorbed(tmp_path, monkeypatch):
    monkeypatch.setattr(pkg, "_sleep", __import__("time").sleep)
    _hold_handle_during_publish(monkeypatch, 0.4)
    res = build_package(_jpeg(), tmp_path, TID)
    _assert_published(tmp_path, res)


@win
def test_windows_real_persistent_lock_publishes_by_copy(tmp_path, monkeypatch):
    _hold_handle_during_publish(monkeypatch, None)  # no se suelta durante toda la publicación
    res = build_package(_jpeg(), tmp_path, TID)
    assert validate_dir(res.path).status == "ACCEPTED"
    assert any("copia verificada" in c for c in res.checks)
