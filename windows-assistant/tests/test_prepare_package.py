import hashlib
import io
import json

import pytest
from PIL import Image

from ivandra_assistant import CREATED_BY
from ivandra_assistant.package import PackageError, build_package, manifest_bytes_for
from ivandra_assistant.prepare import (
    Framing,
    PrepareError,
    clamp,
    crop_box,
    kept_fraction,
    load_source,
    prepare,
    render,
)
from ivandra_photo_contract.validator import parse_manifest, validate_dir

from synthetic import exif_orientation, noise, png16_gray, save, scene, srgb_icc


def _fingerprint(p):
    st = p.stat()
    return hashlib.sha256(p.read_bytes()).hexdigest(), st.st_mtime_ns, st.st_size


def _assert_canonical(jpeg):
    with Image.open(io.BytesIO(jpeg)) as im:
        assert im.size == (1920, 1080) and im.mode == "RGB" and im.format == "JPEG"
        assert "exif" not in im.info and "icc_profile" not in im.info and not im.info.get("progressive")
    assert len(jpeg) <= 2 * 1024 * 1024


CASES = {
    "horizontal-4x3": lambda d: save(scene(4000, 3000), d / "a.jpg", quality=95),
    "vertical": lambda d: save(scene(3000, 4000), d / "b.jpg"),
    "panoramica": lambda d: save(scene(8000, 1000), d / "c.jpg"),
    "exacta-16x9": lambda d: save(scene(1920, 1080), d / "d.jpg"),
    "pequena": lambda d: save(scene(800, 600), d / "e.jpg"),
    "exif-rot6": lambda d: save(scene(4000, 3000), d / "f.jpg", exif=exif_orientation(6)),
    "cmyk": lambda d: save(scene(2400, 1600, mode="CMYK"), d / "g.jpg"),
    "png-alfa": lambda d: save(scene(2000, 1500, mode="RGBA"), d / "h.png", fmt="PNG"),
    "png-paleta": lambda d: save(scene(2000, 1200).convert("P"), d / "i.png", fmt="PNG"),
    "gris": lambda d: save(scene(2000, 1200, mode="L"), d / "j.jpg"),
    "png-16bits": lambda d: save(png16_gray(400, 300), d / "k.png", fmt="PNG"),
    "icc-srgb": lambda d: save(scene(2000, 1500), d / "l.jpg", icc_profile=srgb_icc()),
    "progresiva": lambda d: save(scene(3000, 2000), d / "m.jpg", progressive=True),
    "ruido-fuerza-calidad": lambda d: save(noise(3840, 2160), d / "n.png", fmt="PNG"),
}


@pytest.mark.parametrize("name", sorted(CASES))
def test_every_source_gives_valid_package_and_original_untouched(tmp_path, name):
    src = CASES[name](tmp_path)
    before = _fingerprint(src)
    sp = load_source(src)
    jpeg, q = prepare(sp, Framing())
    _assert_canonical(jpeg)
    res = build_package(jpeg, tmp_path / "paquetes")
    assert validate_dir(res.path).status == "ACCEPTED"
    assert sorted(p.name for p in res.path.iterdir()) == ["manifest.json", "photo-1.jpg"]
    assert not list((tmp_path / "paquetes").glob(".partial-*"))
    assert _fingerprint(src) == before, "la foto original no debe cambiar"
    assert any("JSON Schema de Dirección: cumple" in c for c in res.checks)


def test_quality_ladder_and_limit(tmp_path, monkeypatch):
    import ivandra_assistant.prepare as P
    sp = load_source(save(noise(1920, 1080), tmp_path / "r.png", fmt="PNG"))
    monkeypatch.setattr(P, "MAX_JPEG_BYTES", 1_200_000)
    jpeg, q = prepare(sp, Framing())
    assert q < 92 and len(jpeg) <= 1_200_000
    monkeypatch.setattr(P, "MAX_JPEG_BYTES", 10_000)
    with pytest.raises(PrepareError):
        prepare(sp, Framing())


def test_exif_rotation_applied(tmp_path):
    sp = load_source(CASES["exif-rot6"](tmp_path))
    assert sp.size == (3000, 4000) and sp.is_portrait and sp.had_exif_rotation


def test_warnings(tmp_path):
    assert any(w.code == "VERTICAL" and w.level == "alto" for w in load_source(CASES["vertical"](tmp_path)).warnings)
    assert any(w.code == "BAJA_RESOLUCION" for w in load_source(CASES["pequena"](tmp_path)).warnings)
    assert any(w.code == "RECORTE_GRANDE" for w in load_source(CASES["panoramica"](tmp_path)).warnings)
    assert load_source(CASES["exacta-16x9"](tmp_path)).warnings == []


def test_alpha_composited_on_black(tmp_path):
    im = Image.new("RGBA", (1920, 1080), (255, 0, 0, 0))
    sp = load_source(save(im, tmp_path / "t.png", fmt="PNG"))
    assert render(sp, Framing()).getpixel((10, 10)) == (0, 0, 0)


def test_framing_moves_crop_and_is_clamped(tmp_path):
    w, h = 3000, 4000
    top = crop_box(Framing(0.5, 0.0), w, h)
    bottom = crop_box(Framing(0.5, 1.0), w, h)
    assert top[1] == 0 and abs(bottom[3] - h) < 1e-6
    f = clamp(Framing(-5, 9, 99), w, h)
    assert 0 <= f.cx <= 1 and 0 <= f.cy <= 1 and f.zoom == 4.0
    l, t, r, b = crop_box(Framing(0.5, 0.5, 2), w, h)
    assert abs((r - l) / (b - t) - 16 / 9) < 1e-9
    assert kept_fraction(Framing(), w, h) < 0.45  # vertical: se pierde más de la mitad


def test_framing_changes_output_marker(tmp_path):
    sp = load_source(save(scene(3000, 4000), tmp_path / "v.png", fmt="PNG"))
    up = render(sp, Framing(0.5, 0.0), (192, 108))
    down = render(sp, Framing(0.5, 1.0), (192, 108))
    # El círculo blanco de arriba solo aparece encuadrando arriba; el cuadrado negro, abajo.
    assert min(up.getpixel((96, 25))) > 200 and max(down.getpixel((96, 83))) < 60
    assert max(up.getpixel((96, 83))) > 60 and min(down.getpixel((96, 25))) < 200


def test_preview_matches_final_crop(tmp_path):
    sp = load_source(CASES["horizontal-4x3"](tmp_path))
    f = Framing(0.3, 0.6, 1.7)
    small = render(sp, f, (480, 270))
    big = render(sp, f).resize((480, 270), Image.Resampling.LANCZOS)
    diff = sum(abs(a - b) for a, b in zip(small.tobytes(), big.tobytes())) / len(small.tobytes())
    assert diff < 3


def _raw(p, b):
    p.write_bytes(b)
    return p


@pytest.mark.parametrize("maker,msg", [
    (lambda d: save(Image.new("RGB", (8, 8)), d / "x.gif", fmt="GIF"), "JPEG o PNG"),
    (lambda d: _raw(d / "x.jpg", b"\xff\xd8\xff\xe0basura"), "No puedo abrir"),
    (lambda d: d / "no-existe.jpg", "No encuentro"),
    (lambda d: save(Image.new("L", (12000, 12000)), d / "bomba.png", fmt="PNG"), "píxeles"),
])
def test_bad_sources(tmp_path, maker, msg):
    with pytest.raises(PrepareError) as e:
        load_source(maker(tmp_path))
    assert msg in str(e.value)


def test_manifest_shape_and_created_by(tmp_path):
    jpeg, _ = prepare(load_source(CASES["exacta-16x9"](tmp_path)), Framing())
    raw = manifest_bytes_for("5dabf743-eec5-4d89-b413-8a13cd1966bc", jpeg)
    m = parse_manifest(raw)
    assert m["createdBy"] == CREATED_BY and len(m["photos"]) == 1
    assert raw.startswith(b"{") and not raw.startswith(b"\xef\xbb\xbf")


def test_failed_validation_leaves_no_partial(tmp_path):
    with pytest.raises(Exception):
        build_package(b"\xff\xd8no-es-jpeg\xff\xd9", tmp_path / "p")
    assert list((tmp_path / "p").iterdir()) == []


def test_existing_id_is_not_overwritten(tmp_path):
    jpeg, _ = prepare(load_source(CASES["exacta-16x9"](tmp_path)), Framing())
    tid = "5dabf743-eec5-4d89-b413-8a13cd1966bc"
    build_package(jpeg, tmp_path / "p", tid)
    with pytest.raises(PackageError):
        build_package(jpeg, tmp_path / "p", tid)


def test_package_contains_no_source_name_or_path(tmp_path):
    src = save(scene(2000, 1500), tmp_path / "familia-secreta.jpg")
    res = build_package(prepare(load_source(src), Framing())[0], tmp_path / "p")
    blob = b"".join(p.read_bytes() for p in res.path.iterdir())
    assert b"familia-secreta" not in blob and str(tmp_path).encode() not in blob
