"""Widget de encuadre: foto completa con el rectángulo 16:9 de la TV; fuera, oscurecido.

Ratón: arrastrar mueve; rueda acerca/aleja. Teclado: flechas mueven (Mayús = más rápido),
+ / − zoom, C centra. Trabaja sobre una copia reducida en memoria: el original no se toca.
"""

from __future__ import annotations

from PIL import Image
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..prepare import Framing, clamp, crop_box

STEP, BIG_STEP, ZOOM_STEP = 0.01, 0.05, 1.1


def pil_to_qimage(im: Image.Image) -> QImage:
    im = im.convert("RGB")
    data = im.tobytes("raw", "RGB")
    return QImage(data, im.width, im.height, 3 * im.width, QImage.Format.Format_RGB888).copy()


class FramingWidget(QWidget):
    framingChanged = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(420, 320)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAccessibleName("Encuadre de la foto")
        self._qimg: QImage | None = None
        self._size = (1, 1)
        self.framing = Framing()
        self._drag: QPointF | None = None

    def set_image(self, display: Image.Image, framing: Framing = Framing()) -> None:
        self._qimg = pil_to_qimage(display)
        self._size = display.size
        self.set_framing(framing)

    def set_framing(self, f: Framing) -> None:
        self.framing = clamp(f, *self._size)
        self.update()
        self.framingChanged.emit(self.framing)

    # ---------------------------------------------------------------- geometría
    def image_rect(self) -> QRectF:
        w, h = self._size
        s = min((self.width() - 24) / w, (self.height() - 24) / h)
        dw, dh = w * s, h * s
        return QRectF((self.width() - dw) / 2, (self.height() - dh) / 2, dw, dh)

    def crop_rect(self) -> QRectF:
        ir = self.image_rect()
        w, h = self._size
        l, t, r, b = crop_box(self.framing, w, h)
        sx, sy = ir.width() / w, ir.height() / h
        return QRectF(ir.left() + l * sx, ir.top() + t * sy, (r - l) * sx, (b - t) * sy)

    # ---------------------------------------------------------------- pintura
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self._qimg is None:
            return
        ir, cr = self.image_rect(), self.crop_rect()
        p.drawImage(ir, self._qimg)
        outside = QPainterPath()
        outside.addRect(ir)
        inner = QPainterPath()
        inner.addRect(cr)
        p.fillPath(outside.subtracted(inner), QColor(8, 10, 14, 185))
        pen = QPen(QColor("#7C9CFF"), 3 if self.hasFocus() else 2)
        p.setPen(pen)
        p.drawRoundedRect(cr, 4, 4)
        p.setPen(QPen(QColor(255, 255, 255, 60), 1, Qt.PenStyle.DashLine))
        for i in (1, 2):  # tercios
            x = cr.left() + cr.width() * i / 3
            y = cr.top() + cr.height() * i / 3
            p.drawLine(QPointF(x, cr.top()), QPointF(x, cr.bottom()))
            p.drawLine(QPointF(cr.left(), y), QPointF(cr.right(), y))

    # ---------------------------------------------------------------- interacción
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag = e.position()
            self.setFocus()

    def mouseMoveEvent(self, e):
        if self._drag is None:
            return
        ir = self.image_rect()
        d = e.position() - self._drag
        self._drag = e.position()
        self.set_framing(self.framing.moved(d.x() / ir.width(), d.y() / ir.height()))

    def mouseReleaseEvent(self, _):
        self._drag = None

    def wheelEvent(self, e):
        steps = e.angleDelta().y() / 120
        if steps:
            self.set_framing(self.framing.zoomed(ZOOM_STEP ** steps))

    def keyPressEvent(self, e):
        step = BIG_STEP if e.modifiers() & Qt.KeyboardModifier.ShiftModifier else STEP
        k = e.key()
        moves = {Qt.Key.Key_Left: (-step, 0), Qt.Key.Key_Right: (step, 0),
                 Qt.Key.Key_Up: (0, -step), Qt.Key.Key_Down: (0, step)}
        if k in moves:
            self.set_framing(self.framing.moved(*moves[k]))
        elif k in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self.set_framing(self.framing.zoomed(ZOOM_STEP))
        elif k == Qt.Key.Key_Minus:
            self.set_framing(self.framing.zoomed(1 / ZOOM_STEP))
        elif k == Qt.Key.Key_C:
            self.set_framing(Framing())
        else:
            super().keyPressEvent(e)
