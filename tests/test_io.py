from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QImage, QPixmap

from litho import io
from litho.canvas.items import RectangleItem
from litho.canvas.scene import CanvasScene


def _solid_pixmap(width: int, height: int, color: str = "#ffffff") -> QPixmap:
    pixmap = QPixmap(width, height)
    pixmap.fill(QColor(color))
    return pixmap


def test_open_image_loads_a_valid_file(qapp, tmp_path):
    path = tmp_path / "sample.png"
    _solid_pixmap(20, 10).save(str(path))

    pixmap = io.open_image(str(path))

    assert pixmap is not None
    assert pixmap.width() == 20
    assert pixmap.height() == 10


def test_open_image_rejects_a_missing_file(qapp, tmp_path):
    assert io.open_image(str(tmp_path / "missing.png")) is None


def test_ensure_extension_appends_default_when_missing():
    assert io.ensure_extension("out", "PNG") == "out.png"
    assert io.ensure_extension("out", "JPG") == "out.jpg"
    assert io.ensure_extension("out", "BMP") == "out.bmp"


def test_ensure_extension_leaves_a_valid_extension_alone():
    assert io.ensure_extension("out.png", "PNG") == "out.png"
    assert io.ensure_extension("out.jpeg", "JPG") == "out.jpeg"
    assert io.ensure_extension("OUT.JPG", "JPG") == "OUT.JPG"


def test_render_scene_matches_background_size(qapp):
    scene = CanvasScene()
    scene.set_image(_solid_pixmap(60, 40))

    image = io.render_scene(scene)

    assert image.width() == 60
    assert image.height() == 40


def test_render_scene_deselects_and_restores_selection(qapp):
    scene = CanvasScene()
    scene.set_image(_solid_pixmap(60, 40))
    item = RectangleItem(QRectF(5, 5, 10, 10), QColor("red"), 2)
    scene.addItem(item)
    item.setSelected(True)

    io.render_scene(scene)

    assert item.isSelected()


def test_render_scene_paints_the_background_color(qapp):
    scene = CanvasScene()
    scene.set_image(_solid_pixmap(10, 10, "#123456"))

    image = io.render_scene(scene)

    assert image.pixelColor(5, 5) == QColor("#123456")


def test_save_image_writes_a_png(qapp, tmp_path):
    scene = CanvasScene()
    scene.set_image(_solid_pixmap(10, 10))
    path = tmp_path / "out.png"

    assert io.save_image(scene, str(path), "PNG") is True
    assert path.exists()
    assert QImage(str(path)).format() != QImage.Format.Format_Invalid


def test_save_image_writes_an_opaque_jpg_for_translucent_content(qapp, tmp_path):
    scene = CanvasScene()
    scene.set_image(_solid_pixmap(10, 10))
    highlight = RectangleItem(QRectF(0, 0, 10, 10), QColor(0, 0, 0, 0), 0)
    scene.addItem(highlight)
    path = tmp_path / "out.jpg"

    assert io.save_image(scene, str(path), "JPG") is True
    loaded = QImage(str(path))
    assert not loaded.hasAlphaChannel()


def test_save_image_returns_false_for_an_unwritable_path(qapp, tmp_path):
    scene = CanvasScene()
    scene.set_image(_solid_pixmap(10, 10))

    assert io.save_image(scene, str(tmp_path / "nonexistent-dir" / "out.png"), "PNG") is False
