from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "assets" / "lop_hoc_nho.svg"
ICON = ROOT / "assets" / "lop_hoc_nho.ico"
PREVIEW = ROOT / "assets" / "lop_hoc_nho.png"

image = QImage(256, 256, QImage.Format.Format_ARGB32_Premultiplied)
image.fill(Qt.GlobalColor.transparent)
painter = QPainter(image)
painter.setRenderHint(QPainter.RenderHint.Antialiasing)
renderer = QSvgRenderer(str(SOURCE))
renderer.render(painter)
painter.end()

if not image.save(str(ICON), "ICO"):
    raise SystemExit("Could not write Windows icon")
if not image.save(str(PREVIEW), "PNG"):
    raise SystemExit("Could not write icon preview")

print(f"Created {ICON}")
