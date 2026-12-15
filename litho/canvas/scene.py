"""The graphics scene holding the background image and every annotation
item drawn on top of it (see canvas/items.py).

The background is either a raster image (QPixmap) or an SVG (QSvgRenderer).
An SVG stays vector on the canvas — a QGraphicsSvgItem re-renders it at
whatever zoom it's viewed at, so it never pixelates the way a pre-rasterized
copy would.
"""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, QSizeF
from PySide6.QtGui import QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtSvgWidgets import QGraphicsSvgItem
from PySide6.QtWidgets import QGraphicsItem, QGraphicsScene

# An SVG has no "real" pixel size, and many declare a tiny one (icons are
# often 24x24). Scene coordinates are what annotation sizes are measured
# in — a 3 px stroke on a 24-unit-wide scene would cover an eighth of it —
# so an SVG is laid out at its declared size scaled up (aspect-preserved)
# until its longer side is at least this many units. Never scaled down.
# This only sets the coordinate space and the raster export size; on
# screen the SVG stays vector and is sharp at any zoom.
SVG_MIN_LONG_SIDE = 2048


def svg_layout_size(intrinsic: QSizeF) -> QSizeF:
    long_side = max(intrinsic.width(), intrinsic.height())
    if long_side <= 0 or long_side >= SVG_MIN_LONG_SIDE:
        return QSizeF(intrinsic)
    return intrinsic * (SVG_MIN_LONG_SIDE / long_side)


class CanvasScene(QGraphicsScene):
    def __init__(self) -> None:
        super().__init__()
        self._background_item: QGraphicsItem | None = None
        # QGraphicsSvgItem.setSharedRenderer doesn't take Python-side
        # ownership; keep the renderer alive for as long as it's in use.
        self._svg_renderer: QSvgRenderer | None = None

    @property
    def has_image(self) -> bool:
        return self._background_item is not None

    @property
    def is_svg(self) -> bool:
        return self._svg_renderer is not None

    def set_image(self, image: QPixmap | QSvgRenderer) -> None:
        """Replace the background. Also clears any existing annotations,
        since they belong to whatever image was open before.
        """
        self.clear()
        self._svg_renderer = None
        if isinstance(image, QSvgRenderer):
            self._svg_renderer = image
            item = QGraphicsSvgItem()
            item.setSharedRenderer(image)
            # Render straight from the vector data at the current zoom
            # rather than through a cached bitmap.
            item.setCacheMode(QGraphicsItem.CacheMode.NoCache)
            natural = item.boundingRect().size()
            if natural.width() > 0:
                item.setScale(svg_layout_size(natural).width() / natural.width())
            self.addItem(item)
            self._background_item = item
        else:
            self._background_item = self.addPixmap(image)
        self._background_item.setZValue(-1)
        self.setSceneRect(self._background_item.sceneBoundingRect())

    def image_size(self) -> QSize | None:
        if self._background_item is None:
            return None
        return self._background_item.sceneBoundingRect().size().toSize()

    def reset(self) -> None:
        """Clear the background image and every annotation — used by
        File > New to return to an empty canvas.
        """
        self.clear()
        self._background_item = None
        self._svg_renderer = None
        self.setSceneRect(QRectF())
