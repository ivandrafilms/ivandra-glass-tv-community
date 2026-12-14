"""Imágenes SINTÉTICAS para pruebas (degradados, formas y ruido; nunca personas ni fotos reales)."""

import io
import random
from pathlib import Path

from PIL import Image, ImageCms, ImageDraw


def scene(w, h, seed=1, mode="RGB"):
    rnd = random.Random(seed)
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(0, h, max(1, h // 64)):
        c = (int(255 * y / h), rnd.randrange(60, 200), 255 - int(255 * y / h))
        d.rectangle([0, y, w, y + h // 64 + 1], fill=c)
    # «marcas» geométricas en zonas conocidas para comprobar el encuadre
    d.ellipse([w * 0.45, h * 0.05, w * 0.55, h * 0.15], fill=(255, 255, 255))   # arriba centro
    d.rectangle([w * 0.45, h * 0.85, w * 0.55, h * 0.95], fill=(0, 0, 0))       # abajo centro
    return im.convert(mode) if mode != "RGB" else im


def save(im, path: Path, fmt="JPEG", **kw) -> Path:
    im.save(path, fmt, **kw)
    return path


def noise(w, h, seed=7):
    return Image.frombytes("RGB", (w, h), random.Random(seed).randbytes(w * h * 3))


def exif_orientation(value: int) -> bytes:
    ex = Image.Exif()
    ex[0x0112] = value
    return ex.tobytes()


def srgb_icc() -> bytes:
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def png16_gray(w, h) -> Image.Image:
    im = Image.new("I;16", (w, h))
    im.putdata([int(65535 * (i % w) / w) for i in range(w * h)])
    return im
