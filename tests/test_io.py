from PySide6.QtCore import QRectF, QSize
from PySide6.QtGui import QColor, QImage, QPixmap
from PySide6.QtSvg import QSvgRenderer

from litho import io
from litho.canvas.items import RectangleItem
from litho.canvas.scene import SVG_MIN_LONG_SIDE, CanvasScene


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


_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 100 50">'
    '<rect x="0" y="0" width="50" height="50" fill="#ff0000"/></svg>'
)


def _write_svg(tmp_path, width, height, name="sample.svg"):
    path = tmp_path / name
    path.write_text(_SVG.format(w=width, h=height))
    return str(path)


def test_open_file_filter_includes_svg():
    assert "*.svg" in io.OPEN_FILE_FILTER


def test_open_image_returns_a_vector_renderer_for_svg(qapp, tmp_path):
    image = io.open_image(_write_svg(tmp_path, 20, 10))

    assert isinstance(image, QSvgRenderer)


def test_open_image_accepts_an_svg_with_only_a_viewbox(qapp, tmp_path):
    path = tmp_path / "nosize.svg"
    path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 50">'
        '<rect width="50" height="50" fill="#ff0000"/></svg>'
    )

    assert isinstance(io.open_image(str(path)), QSvgRenderer)


def test_open_image_rejects_an_invalid_svg(qapp, tmp_path):
    path = tmp_path / "broken.svg"
    path.write_text("not an svg")

    assert io.open_image(str(path)) is None


def test_render_scene_of_an_svg_keeps_transparency_and_content(qapp, tmp_path):
    scene = CanvasScene()
    scene.set_image(io.open_image(_write_svg(tmp_path, 20, 10)))

    image = io.render_scene(scene)

    # Left half is the red rect, right half is untouched (transparent).
    assert image.width() == SVG_MIN_LONG_SIDE
    assert image.pixelColor(10, 10) == QColor("#ff0000")
    assert image.pixelColor(image.width() - 10, 10).alpha() == 0


def test_ensure_extension_handles_svg():
    assert io.ensure_extension("out", "SVG") == "out.svg"
    assert io.ensure_extension("out.SVG", "SVG") == "out.SVG"


def test_save_image_writes_an_svg_with_vector_annotations(qapp, tmp_path):
    scene = CanvasScene()
    scene.set_image(_solid_pixmap(60, 40))
    rect = RectangleItem(QRectF(5, 5, 20, 10), QColor("#00ff00"), 2)
    scene.addItem(rect)
    rect.setSelected(True)
    path = tmp_path / "out.svg"

    assert io.save_image(scene, str(path), "SVG") is True

    reloaded = QSvgRenderer(str(path))
    assert reloaded.isValid()
    assert reloaded.defaultSize() == QSize(60, 40)
    assert "#00ff00" in path.read_text().lower()
    assert rect.isSelected()


def test_save_image_svg_of_an_svg_background_stays_vector(qapp, tmp_path):
    scene = CanvasScene()
    scene.set_image(io.open_image(_write_svg(tmp_path, 20, 10)))
    path = tmp_path / "out.svg"

    assert io.save_image(scene, str(path), "SVG") is True

    text = path.read_text()
    # The red rect is written as a vector shape, not an embedded bitmap.
    assert "#ff0000" in text.lower()
    assert "<image" not in text


def test_save_image_svg_returns_false_for_an_unwritable_path(qapp, tmp_path):
    scene = CanvasScene()
    scene.set_image(_solid_pixmap(10, 10))

    assert io.save_image(scene, str(tmp_path / "missing-dir" / "out.svg"), "SVG") is False


def test_export_format_for_matches_the_files_own_type():
    assert io.export_format_for("a.png") == "PNG"
    assert io.export_format_for("a.JPEG") == "JPG"
    assert io.export_format_for("a.jpg") == "JPG"
    assert io.export_format_for("a.bmp") == "BMP"
    assert io.export_format_for("a.svg") == "SVG"
    assert io.export_format_for("a.svgz") == "SVG"


def test_export_format_for_is_none_for_open_only_types():
    assert io.export_format_for("a.webp") is None
    assert io.export_format_for("a.gif") is None
