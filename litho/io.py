"""Open/save/export. Kept separate from canvas/scene.py (see ARCHITECTURE.md
§3): loading a file and flattening a scene to a raster image for export are
their own concern, testable without any GUI event loop or main_window.py
involvement.
"""

from __future__ import annotations

from PySide6.QtCore import QRectF
from PySide6.QtGui import QImage, QPainter, QPixmap

from litho.canvas.scene import CanvasScene

OPEN_FILE_FILTER = "Images (*.png *.jpg *.jpeg *.bmp *.webp *.gif)"

# One entry per format_combo choice in main_window.py. Save dialogs filter
# on these; JPG lists both spellings since either is a valid extension for
# the format Qt calls "JPEG".
EXPORT_FILTERS = {
    "PNG": "PNG image (*.png)",
    "JPG": "JPEG image (*.jpg *.jpeg)",
    "BMP": "BMP image (*.bmp)",
}

_VALID_EXTENSIONS = {
    "PNG": (".png",),
    "JPG": (".jpg", ".jpeg"),
    "BMP": (".bmp",),
}

_DEFAULT_EXTENSION = {"PNG": ".png", "JPG": ".jpg", "BMP": ".bmp"}

# QImage/QImageWriter spell the JPEG format "JPEG", not "JPG".
_QT_FORMAT_NAME = {"PNG": "PNG", "JPG": "JPEG", "BMP": "BMP"}


def open_image(path: str) -> QPixmap | None:
    """Load an image file into a QPixmap. Returns None if `path` doesn't
    exist or isn't a format Qt can decode.
    """
    pixmap = QPixmap(path)
    return None if pixmap.isNull() else pixmap


def ensure_extension(path: str, export_format: str) -> str:
    """Append `export_format`'s default extension if `path` doesn't already
    end in one valid for it. QFileDialog's automatic extension-appending
    isn't reliable across platforms/filters, especially for a filter like
    JPG's that covers two extensions.
    """
    if any(path.lower().endswith(ext) for ext in _VALID_EXTENSIONS[export_format]):
        return path
    return path + _DEFAULT_EXTENSION[export_format]


def render_scene(scene: CanvasScene) -> QImage:
    """Flatten the background image and every annotation on top of it into
    a single QImage, matching what's on screen minus selection-indicator
    chrome (dashed outlines) — items are briefly deselected for the render
    and restored after.
    """
    rect = scene.sceneRect()
    image = QImage(rect.size().toSize(), QImage.Format.Format_ARGB32)
    image.fill(0)

    selected = scene.selectedItems()
    for item in selected:
        item.setSelected(False)
    painter = QPainter(image)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        scene.render(painter, target=QRectF(image.rect()), source=rect)
    finally:
        painter.end()
        for item in selected:
            item.setSelected(True)
    return image


def save_image(scene: CanvasScene, path: str, export_format: str) -> bool:
    """Render `scene` and write it to `path` as `export_format` (one of
    "PNG"/"JPG"/"BMP"). JPG and BMP have no alpha channel, so the flattened
    image is composited onto opaque white first — otherwise any
    translucent annotation (a Highlighter rect, a partial-opacity shape)
    would save against an undefined or black background depending on the
    writer. Returns whether the write succeeded.
    """
    image = render_scene(scene)
    qt_format = _QT_FORMAT_NAME[export_format]
    if qt_format != "PNG":
        opaque = QImage(image.size(), QImage.Format.Format_RGB32)
        opaque.fill(0xFFFFFFFF)
        painter = QPainter(opaque)
        painter.drawImage(0, 0, image)
        painter.end()
        image = opaque
    return image.save(path, qt_format)
