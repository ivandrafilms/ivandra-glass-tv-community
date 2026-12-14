"""M1 · Preparación fotográfica: original → JPEG canónico 1920×1080 (cover 16:9).

La foto original se abre en solo lectura y nunca se modifica, mueve ni copia.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Tuple

from PIL import Image, ImageCms, ImageOps

TARGET_W, TARGET_H = 1920, 1080
TARGET_RATIO = TARGET_W / TARGET_H
MAX_JPEG_BYTES = 2 * 1024 * 1024
MAX_SOURCE_BYTES = 80 * 1024 * 1024
MAX_SOURCE_PIXELS = 100_000_000          # protección frente a «bombas» de descompresión
MAX_ZOOM = 4.0
QUALITY_LADDER = (92, 90, 88, 85, 82, 78, 74, 70, 65, 60, 55, 50)
ALLOWED_FORMATS = {"JPEG", "PNG"}
BACKGROUND = (0, 0, 0)                   # transparencia → negro (fondo de TV)

_SRGB = ImageCms.createProfile("sRGB")


class PrepareError(Exception):
    """Error comprensible para el usuario (mensaje en español)."""


@dataclass(frozen=True)
class Framing:
    """Encuadre normalizado: centro (0–1) sobre la imagen ya orientada y zoom ≥ 1."""

    cx: float = 0.5
    cy: float = 0.5
    zoom: float = 1.0

    def moved(self, dx: float, dy: float) -> "Framing":
        return Framing(self.cx + dx, self.cy + dy, self.zoom)

    def zoomed(self, factor: float) -> "Framing":
        return Framing(self.cx, self.cy, self.zoom * factor)


@dataclass
class Warning_:
    code: str
    level: str      # "alto" | "medio" | "info"
    text: str


@dataclass
class SourcePhoto:
    """Foto de origen ya orientada y convertida a sRGB, en memoria."""

    image: Image.Image
    name: str
    original_size: Tuple[int, int]
    original_format: str
    had_icc: bool
    had_exif_rotation: bool
    warnings: List[Warning_] = field(default_factory=list)

    @property
    def size(self) -> Tuple[int, int]:
        return self.image.size

    @property
    def is_portrait(self) -> bool:
        w, h = self.size
        return h > w


def _to_srgb(im: Image.Image) -> Tuple[Image.Image, bool]:
    icc = im.info.get("icc_profile")
    had = bool(icc)
    if im.mode.startswith("I"):  # gris de 16 bits → 8 bits sin recortar
        im = im.convert("I").point(lambda v: v * (1 / 256)).convert("L")
    if im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, BACKGROUND)
        bg.paste(im, mask=im.getchannel("A"))
        alpha_im = bg
        if icc:
            try:
                src = ImageCms.ImageCmsProfile(io.BytesIO(icc))
                if src.profile.xcolor_space.strip() == "RGB":
                    alpha_im = ImageCms.profileToProfile(alpha_im, src, _SRGB, outputMode="RGB")
            except Exception:  # noqa: BLE001 - perfil corrupto: se ignora
                pass
        return alpha_im, had
    if icc:
        try:
            src = ImageCms.ImageCmsProfile(io.BytesIO(icc))
            space = src.profile.xcolor_space.strip()
            if (space == "RGB" and im.mode == "RGB") or (space == "CMYK" and im.mode == "CMYK") or (space == "GRAY" and im.mode == "L"):
                return ImageCms.profileToProfile(im, src, _SRGB, outputMode="RGB"), had
        except Exception:  # noqa: BLE001
            pass
    return im.convert("RGB"), had


def load_source(path: Path) -> SourcePhoto:
    path = Path(path)
    if not path.is_file():
        raise PrepareError("No encuentro ese archivo.")
    if path.stat().st_size > MAX_SOURCE_BYTES:
        raise PrepareError("El archivo es demasiado grande (más de 80 MB).")
    data = path.read_bytes()  # solo lectura: el original no se toca
    Image.MAX_IMAGE_PIXELS = MAX_SOURCE_PIXELS
    try:
        with Image.open(io.BytesIO(data)) as probe:
            fmt = probe.format
            if fmt not in ALLOWED_FORMATS:
                raise PrepareError("Solo admito fotos JPEG o PNG en esta versión.")
            if probe.size[0] * probe.size[1] > MAX_SOURCE_PIXELS:
                raise PrepareError("La foto tiene demasiados píxeles.")
            orientation = probe.getexif().get(0x0112, 1)
            probe.load()
            original_size = probe.size
            oriented = ImageOps.exif_transpose(probe)
            oriented.info.setdefault("icc_profile", probe.info.get("icc_profile"))
            if oriented.info.get("icc_profile") is None:
                oriented.info.pop("icc_profile", None)
    except PrepareError:
        raise
    except Image.DecompressionBombError:
        raise PrepareError("La foto tiene demasiados píxeles.") from None
    except Exception:  # noqa: BLE001
        raise PrepareError("No puedo abrir la foto: el archivo está dañado o no es una imagen.") from None
    rgb, had_icc = _to_srgb(oriented)
    sp = SourcePhoto(rgb, path.name, original_size, fmt, had_icc, orientation not in (1, None))
    sp.warnings = source_warnings(sp)
    return sp


def source_warnings(sp: SourcePhoto) -> List[Warning_]:
    w, h = sp.size
    out: List[Warning_] = []
    if sp.is_portrait:
        out.append(Warning_("VERTICAL", "alto",
                            "Foto vertical: el recorte 16:9 deja fuera gran parte de la imagen. "
                            "Revisa que no queden personas cortadas antes de confirmar."))
    else:
        kept = (min(w, h * TARGET_RATIO) * min(h, w / TARGET_RATIO)) / (w * h)
        if kept < 0.75:
            out.append(Warning_("RECORTE_GRANDE", "medio",
                                f"El recorte 16:9 conserva solo el {kept:.0%} de la foto. Revisa el encuadre."))
    cw, _ = crop_size(w, h, 1.0)
    if cw < TARGET_W:
        out.append(Warning_("BAJA_RESOLUCION", "medio",
                            f"La foto es pequeña para la TV ({w}×{h}); se ampliará y puede verse borrosa."))
    return out


def crop_size(w: int, h: int, zoom: float) -> Tuple[float, float]:
    """Tamaño del rectángulo 16:9 «cover» máximo dentro de w×h, reducido por el zoom."""
    zoom = max(1.0, min(MAX_ZOOM, zoom))
    if w / h > TARGET_RATIO:
        ch = h
        cw = h * TARGET_RATIO
    else:
        cw = w
        ch = w / TARGET_RATIO
    return cw / zoom, ch / zoom


def clamp(framing: Framing, w: int, h: int) -> Framing:
    zoom = max(1.0, min(MAX_ZOOM, framing.zoom))
    cw, ch = crop_size(w, h, zoom)
    hx, hy = cw / 2 / w, ch / 2 / h
    cx = min(max(framing.cx, hx), 1 - hx)
    cy = min(max(framing.cy, hy), 1 - hy)
    return Framing(cx, cy, zoom)


def crop_box(framing: Framing, w: int, h: int) -> Tuple[float, float, float, float]:
    f = clamp(framing, w, h)
    cw, ch = crop_size(w, h, f.zoom)
    left = f.cx * w - cw / 2
    top = f.cy * h - ch / 2
    return (left, top, left + cw, top + ch)


def kept_fraction(framing: Framing, w: int, h: int) -> float:
    l, t, r, b = crop_box(framing, w, h)
    return (r - l) * (b - t) / (w * h)


def render(sp: SourcePhoto, framing: Framing, size: Tuple[int, int] = (TARGET_W, TARGET_H)) -> Image.Image:
    """Imagen final (o previsualización a menor tamaño) con el mismo recorte exacto."""
    box = crop_box(framing, *sp.size)
    return sp.image.resize(size, Image.Resampling.LANCZOS, box=box)


def encode_canonical(img: Image.Image) -> Tuple[bytes, int]:
    """JPEG baseline sRGB 1920×1080, sin EXIF/ICC/comentarios, ≤ 2 MiB. Devuelve (bytes, calidad)."""
    if img.size != (TARGET_W, TARGET_H) or img.mode != "RGB":
        raise PrepareError("Imagen interna con tamaño o color inesperados.")
    clean = Image.frombytes("RGB", img.size, img.tobytes())  # sin info heredada
    for q in QUALITY_LADDER:
        buf = io.BytesIO()
        clean.save(buf, "JPEG", quality=q, subsampling=2, progressive=False, optimize=True)
        data = buf.getvalue()
        if len(data) <= MAX_JPEG_BYTES:
            return data, q
    raise PrepareError("No consigo que la foto ocupe menos de 2 MiB sin perder demasiada calidad.")


def prepare(sp: SourcePhoto, framing: Framing) -> Tuple[bytes, int]:
    return encode_canonical(render(sp, framing))
