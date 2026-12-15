from PySide6.QtCore import QByteArray, QSize
from PySide6.QtGui import QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtSvgWidgets import QGraphicsSvgItem

from litho.canvas.scene import SVG_MIN_LONG_SIDE, CanvasScene


def _solid_pixmap(width: int, height: int) -> QPixmap:
    pixmap = QPixmap(width, height)
    pixmap.fill()
    return pixmap


def test_scene_starts_without_an_image(qapp):
    scene = CanvasScene()

    assert not scene.has_image
    assert scene.image_size() is None


def test_set_image_stores_background(qapp):
    scene = CanvasScene()
    scene.set_image(_solid_pixmap(200, 100))

    assert scene.has_image
    assert scene.image_size() == QSize(200, 100)
    assert scene.sceneRect().width() == 200
    assert scene.sceneRect().height() == 100


def test_set_image_replaces_previous_image(qapp):
    scene = CanvasScene()
    scene.set_image(_solid_pixmap(200, 100))
    scene.set_image(_solid_pixmap(50, 50))

    assert scene.image_size() == QSize(50, 50)
    assert len(scene.items()) == 1


_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 100 50">'
    '<rect width="50" height="50" fill="#ff0000"/></svg>'
)


def _svg(width, height) -> QSvgRenderer:
    return QSvgRenderer(QByteArray(_SVG.format(w=width, h=height).encode()))


def test_set_image_keeps_an_svg_as_a_vector_item(qapp):
    scene = CanvasScene()
    scene.set_image(_svg(20, 10))

    assert scene.has_image
    assert scene.is_svg
    assert any(isinstance(item, QGraphicsSvgItem) for item in scene.items())


def test_small_svg_is_laid_out_at_the_minimum_long_side(qapp):
    scene = CanvasScene()
    scene.set_image(_svg(20, 10))

    assert scene.image_size() == QSize(SVG_MIN_LONG_SIDE, SVG_MIN_LONG_SIDE // 2)
    assert scene.sceneRect().size().toSize() == scene.image_size()


def test_large_svg_keeps_its_own_size(qapp):
    scene = CanvasScene()
    scene.set_image(_svg(4000, 2000))

    assert scene.image_size() == QSize(4000, 2000)


def test_raster_image_replaces_an_svg(qapp):
    scene = CanvasScene()
    scene.set_image(_svg(20, 10))
    scene.set_image(_solid_pixmap(50, 50))

    assert not scene.is_svg
    assert scene.image_size() == QSize(50, 50)
