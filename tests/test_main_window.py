from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QKeySequence, QPixmap
from PySide6.QtWidgets import QApplication, QToolBar

from litho.canvas.items import TextBoxItem
from litho.main_window import MainWindow
from litho.tools.freehand import FreehandTool
from litho.tools.highlighter import HighlighterTool
from litho.tools.line import LineTool
from litho.tools.rectangle import RectangleTool
from litho.tools.select import SelectTool
from litho.tools.text import TextTool


def test_window_title(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    assert window.windowTitle() == "Litho"


def test_tool_actions_have_icons_and_keep_their_text_as_a_tooltip(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    for action, label in (
        (window.action_select, "Select"),
        (window.action_rectangle, "Rectangle"),
        (window.action_line, "Line"),
        (window.action_arrow, "Arrow"),
        (window.action_double_arrow, "Double arrow"),
        (window.action_freehand, "Freehand"),
        (window.action_highlighter, "Highlighter"),
        (window.action_text, "Text box"),
    ):
        assert not action.icon().isNull()
        assert action.text() == label


def test_select_tool_is_active_by_default(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    assert window.action_select.isChecked()
    for action in (
        window.action_rectangle,
        window.action_line,
        window.action_arrow,
        window.action_double_arrow,
        window.action_freehand,
        window.action_highlighter,
        window.action_text,
    ):
        assert not action.isChecked()


def test_tool_actions_are_mutually_exclusive(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    window.action_highlighter.trigger()

    assert window.action_highlighter.isChecked()
    assert not window.action_select.isChecked()


def test_all_drawing_tool_actions_are_enabled(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    for action in (
        window.action_rectangle,
        window.action_line,
        window.action_arrow,
        window.action_double_arrow,
        window.action_text,
        window.action_freehand,
        window.action_highlighter,
    ):
        assert action.isEnabled()


def test_export_format_defaults_to_png(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    assert window.format_combo.currentText() == "PNG"
    assert [window.format_combo.itemText(i) for i in range(window.format_combo.count())] == [
        "PNG",
        "JPG",
        "BMP",
        "SVG",
    ]


def test_undo_redo_disabled_with_no_history(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    assert not window.action_undo.isEnabled()
    assert not window.action_redo.isEnabled()


def test_undo_redo_shortcuts_are_not_on_any_toolbar_button(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    action_texts = {
        action.text() for toolbar in window.findChildren(QToolBar) for action in toolbar.actions()
    }
    assert "Undo" not in action_texts
    assert "Redo" not in action_texts


def test_undo_and_redo_register_every_platform_shortcut_binding(qtbot):
    # setShortcut() (singular) keeps only the first of what can be
    # several valid StandardKey bindings, and which one is "first"
    # depends on the platform — e.g. Redo resolves to a different
    # sequence under the offscreen QPA platform this test runs under
    # than it does on a real desktop session. setShortcuts() (plural)
    # must be used so every binding valid for whatever platform is
    # actually running gets registered, not just whichever one a given
    # test environment happens to resolve first.
    window = MainWindow()
    qtbot.addWidget(window)

    undo_bindings = QKeySequence.keyBindings(QKeySequence.StandardKey.Undo)
    redo_bindings = QKeySequence.keyBindings(QKeySequence.StandardKey.Redo)
    assert len(undo_bindings) > 1
    assert len(redo_bindings) > 1

    assert window.action_undo.shortcuts() == undo_bindings
    assert window.action_redo.shortcuts() == redo_bindings


def test_default_property_values(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    assert window.zoom_label.text() == "100%"
    assert window.size_spin.value() == 14
    assert window.opacity_spin.value() == 100


def test_central_widget_is_the_canvas_view(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    assert window.centralWidget() is window.view


def test_zoom_in_action_updates_the_zoom_label(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    window.action_zoom_in.trigger()

    assert window.zoom_label.text() == "125%"


def test_fit_action_without_an_image_does_not_raise(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    window.action_fit.trigger()  # should be a no-op, not raise


def test_open_image_from_path_loads_a_valid_image(qtbot, tmp_path):
    image_path = tmp_path / "sample.png"
    QPixmap(120, 80).save(str(image_path))

    window = MainWindow()
    qtbot.addWidget(window)

    assert window.open_image_from_path(str(image_path)) is True
    assert window.scene.has_image
    assert window.scene.image_size() == QSize(120, 80)


def test_open_image_from_path_rejects_a_missing_file(qtbot, tmp_path):
    window = MainWindow()
    qtbot.addWidget(window)

    assert window.open_image_from_path(str(tmp_path / "missing.png")) is False
    assert not window.scene.has_image


def test_opening_an_svg_selects_svg_as_the_save_format(qtbot, tmp_path):
    svg_path = tmp_path / "sample.svg"
    svg_path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="10"><rect width="5" height="5"/></svg>'
    )
    window = MainWindow()
    qtbot.addWidget(window)

    assert window.open_image_from_path(str(svg_path)) is True
    assert window.format_combo.currentText() == "SVG"


def test_opening_a_jpg_selects_jpg_as_the_save_format(qtbot, tmp_path):
    image_path = tmp_path / "sample.jpg"
    QPixmap(20, 20).save(str(image_path))
    window = MainWindow()
    qtbot.addWidget(window)
    window.format_combo.setCurrentText("SVG")

    window.open_image_from_path(str(image_path))

    assert window.format_combo.currentText() == "JPG"


def test_opening_a_format_without_export_support_keeps_the_save_format(qtbot, tmp_path):
    # WebP: openable, not exportable. (GIF would do too, but Qt can't write
    # one to set up the test.)
    image_path = tmp_path / "sample.webp"
    assert QPixmap(20, 20).save(str(image_path))
    window = MainWindow()
    qtbot.addWidget(window)
    window.format_combo.setCurrentText("BMP")

    window.open_image_from_path(str(image_path))

    assert window.format_combo.currentText() == "BMP"


def test_failed_open_keeps_the_save_format(qtbot, tmp_path):
    window = MainWindow()
    qtbot.addWidget(window)
    window.format_combo.setCurrentText("BMP")

    window.open_image_from_path(str(tmp_path / "missing.svg"))

    assert window.format_combo.currentText() == "BMP"


def test_constructing_with_initial_image_loads_it(qtbot, tmp_path):
    image_path = tmp_path / "sample.png"
    QPixmap(64, 64).save(str(image_path))

    window = MainWindow(initial_image=str(image_path))
    qtbot.addWidget(window)

    assert window.scene.has_image
    assert window.scene.image_size() == QSize(64, 64)


def test_select_tool_is_active_on_the_view_by_default(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    assert isinstance(window.view._active_tool, SelectTool)


def test_choosing_highlighter_switches_the_active_tool(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    window.action_highlighter.trigger()

    assert isinstance(window.view._active_tool, HighlighterTool)


def test_choosing_arrow_switches_the_active_tool(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    window.action_arrow.trigger()

    assert isinstance(window.view._active_tool, LineTool)
    assert window.view._active_tool.head_style == "end"


def test_choosing_freehand_switches_the_active_tool(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    window.action_freehand.trigger()

    assert isinstance(window.view._active_tool, FreehandTool)


def test_choosing_rectangle_switches_the_active_tool(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    window.action_rectangle.trigger()

    assert isinstance(window.view._active_tool, RectangleTool)


def test_choosing_text_switches_the_active_tool(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    window.action_text.trigger()

    assert isinstance(window.view._active_tool, TextTool)


def test_clicking_with_text_tool_starts_an_editable_text_item(qtbot, tmp_path):
    image_path = tmp_path / "sample.png"
    QPixmap(200, 200).save(str(image_path))
    window = MainWindow(initial_image=str(image_path))
    qtbot.addWidget(window)
    window.show()
    QApplication.instance().processEvents()

    window.action_text.trigger()
    tool = window.view._active_tool
    tool.on_press(tool.view.mapToScene(20, 20))

    item = next(i for i in window.scene.items() if isinstance(i, TextBoxItem))
    assert window.scene.focusItem() is item
    assert window.view._is_editing_text()


def test_select_tool_disables_all_style_controls(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    for control in (window.stroke_swatch, window.fill_swatch, window.size_spin, window.opacity_spin):
        assert not control.isEnabled()


def test_highlighter_disables_stroke_and_size_only(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    window.action_highlighter.trigger()

    assert not window.stroke_swatch.isEnabled()
    assert not window.size_spin.isEnabled()
    assert window.fill_swatch.isEnabled()
    assert window.opacity_spin.isEnabled()


def test_line_tool_disables_fill_only(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    window.action_line.trigger()

    assert not window.fill_swatch.isEnabled()
    assert window.stroke_swatch.isEnabled()
    assert window.size_spin.isEnabled()
    assert window.opacity_spin.isEnabled()


def test_text_tool_disables_fill_only(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    window.action_text.trigger()

    assert not window.fill_swatch.isEnabled()
    assert window.stroke_swatch.isEnabled()
    assert window.size_spin.isEnabled()
    assert window.opacity_spin.isEnabled()


def test_rectangle_tool_disables_fill_only(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    window.action_rectangle.trigger()

    assert not window.fill_swatch.isEnabled()
    assert window.stroke_swatch.isEnabled()
    assert window.size_spin.isEnabled()
    assert window.opacity_spin.isEnabled()


def test_style_control_labels_are_disabled_alongside_their_controls(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    window.action_highlighter.trigger()

    assert not window.stroke_label.isEnabled()
    assert not window.size_label.isEnabled()
    assert window.fill_label.isEnabled()
    assert window.opacity_label.isEnabled()


def test_switching_back_to_select_re_disables_all_controls(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    window.action_highlighter.trigger()
    window.action_select.trigger()

    for control in (window.stroke_swatch, window.fill_swatch, window.size_spin, window.opacity_spin):
        assert not control.isEnabled()


def test_picking_a_new_stroke_color_updates_style_and_swatch(qtbot, monkeypatch):
    window = MainWindow()
    qtbot.addWidget(window)
    new_color = QColor("#00ff00")
    monkeypatch.setattr(
        "litho.main_window.QColorDialog.getColor", lambda *a, **k: new_color
    )

    window._on_pick_stroke_color()

    assert window.style.stroke_color == new_color


def test_changing_size_spin_updates_style(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    window.size_spin.setValue(42)

    assert window.style.size == 42


def test_changing_opacity_spin_updates_style(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    window.opacity_spin.setValue(30)

    assert window.style.opacity == 30


def test_new_action_clears_image_and_annotations(qtbot, tmp_path):
    image_path = tmp_path / "sample.png"
    QPixmap(200, 200).save(str(image_path))
    window = MainWindow(initial_image=str(image_path))
    qtbot.addWidget(window)

    window.action_highlighter.trigger()
    tool = window.view._active_tool
    tool.on_press(tool.view.mapToScene(10, 10))
    tool.on_release(tool.view.mapToScene(40, 40))
    assert window.scene.has_image

    window.action_new.trigger()

    assert not window.scene.has_image
    assert window.scene.items() == []
    assert not window.action_undo.isEnabled()
    assert window.zoom_label.text() == "100%"


def test_save_action_without_an_image_does_not_raise(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    window.action_save.trigger()  # should be a no-op, not raise


def test_save_writes_the_flattened_image(qtbot, tmp_path, monkeypatch):
    image_path = tmp_path / "sample.png"
    QPixmap(50, 50).save(str(image_path))
    window = MainWindow(initial_image=str(image_path))
    qtbot.addWidget(window)

    save_path = tmp_path / "exported"
    monkeypatch.setattr(
        "litho.main_window.QFileDialog.getSaveFileName",
        lambda *a, **k: (str(save_path), ""),
    )

    window._on_save()

    assert (tmp_path / "exported.png").exists()


def test_save_appends_extension_for_the_selected_format(qtbot, tmp_path, monkeypatch):
    image_path = tmp_path / "sample.png"
    QPixmap(50, 50).save(str(image_path))
    window = MainWindow(initial_image=str(image_path))
    qtbot.addWidget(window)
    window.format_combo.setCurrentText("JPG")

    save_path = tmp_path / "exported"
    monkeypatch.setattr(
        "litho.main_window.QFileDialog.getSaveFileName",
        lambda *a, **k: (str(save_path), ""),
    )

    window._on_save()

    assert (tmp_path / "exported.jpg").exists()


def test_delete_key_removes_selected_item(qtbot, tmp_path):
    image_path = tmp_path / "sample.png"
    QPixmap(200, 200).save(str(image_path))
    window = MainWindow(initial_image=str(image_path))
    qtbot.addWidget(window)

    window.action_highlighter.trigger()
    tool = window.view._active_tool
    tool.on_press(tool.view.mapToScene(10, 10))
    tool.on_release(tool.view.mapToScene(40, 40))
    assert len(window.scene.items()) == 2  # background + highlight

    window.scene.items()[0].setSelected(True)
    qtbot.keyClick(window.view, Qt.Key.Key_Delete)

    assert len(window.scene.items()) == 1  # just the background left
