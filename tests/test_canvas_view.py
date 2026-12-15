import pytest
from PySide6.QtCore import QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPixmap, QWheelEvent
from PySide6.QtWidgets import QApplication

from litho.canvas.items import HighlightItem
from litho.canvas.scene import CanvasScene
from litho.canvas.view import MAX_ZOOM, MIN_ZOOM, ZOOM_STEP, CanvasView
from litho.tools.base import Style
from litho.tools.rectangle import RectangleTool


def _view(qtbot) -> CanvasView:
    scene = CanvasScene()
    view = CanvasView(scene)
    qtbot.addWidget(view)
    return view


def _item() -> HighlightItem:
    return HighlightItem(QRectF(0, 0, 10, 10), QColor("#f5c451"), opacity=0.4)


def test_default_zoom_is_1(qtbot):
    view = _view(qtbot)

    assert view.zoom == 1.0


def test_zoom_in_increases_zoom(qtbot):
    view = _view(qtbot)
    view.zoom_in()

    assert view.zoom == pytest.approx(ZOOM_STEP)


def test_zoom_out_decreases_zoom(qtbot):
    view = _view(qtbot)
    view.zoom_out()

    assert view.zoom == pytest.approx(1 / ZOOM_STEP)


def test_zoom_is_clamped_to_bounds(qtbot):
    view = _view(qtbot)

    for _ in range(50):
        view.zoom_in()
    assert view.zoom <= MAX_ZOOM

    for _ in range(50):
        view.zoom_out()
    assert view.zoom >= MIN_ZOOM


def test_zoom_changed_signal_emits_new_zoom(qtbot):
    view = _view(qtbot)

    with qtbot.waitSignal(view.zoom_changed, timeout=1000) as blocker:
        view.zoom_in()

    assert blocker.args == [pytest.approx(ZOOM_STEP)]


def test_fit_to_window_on_empty_scene_is_a_no_op(qtbot):
    view = _view(qtbot)

    view.fit_to_window()  # should not raise

    assert view.zoom == 1.0


def test_fit_to_window_with_an_image_sets_a_positive_zoom(qtbot):
    view = _view(qtbot)
    pixmap = QPixmap(400, 300)
    pixmap.fill()
    view.scene().set_image(pixmap)
    view.resize(800, 600)

    view.fit_to_window()

    assert view.zoom > 0


def test_view_owns_its_own_undo_stack(qtbot):
    view = _view(qtbot)

    assert not view.undo_stack.canUndo()
    assert not view.undo_stack.canRedo()


def test_deleting_selected_items_is_undoable(qtbot):
    view = _view(qtbot)
    item = _item()
    view.scene().addItem(item)
    item.setSelected(True)

    view._delete_selected_items()

    assert item not in view.scene().items()
    assert view.undo_stack.canUndo()
    view.undo_stack.undo()
    assert item in view.scene().items()


def test_deleting_with_nothing_selected_pushes_no_command(qtbot):
    view = _view(qtbot)
    view.scene().addItem(_item())  # present, but not selected

    view._delete_selected_items()

    assert not view.undo_stack.canUndo()


def test_commit_move_pushes_a_command_when_position_changed(qtbot):
    view = _view(qtbot)
    item = _item()
    view.scene().addItem(item)
    view._drag_start_positions = {item: QPointF(0, 0)}
    item.setPos(QPointF(15, 25))

    view._commit_move_if_changed()

    assert view.undo_stack.canUndo()
    view.undo_stack.undo()
    assert item.pos() == QPointF(0, 0)
    view.undo_stack.redo()
    assert item.pos() == QPointF(15, 25)


def test_commit_move_is_a_no_op_when_position_unchanged(qtbot):
    view = _view(qtbot)
    item = _item()
    view.scene().addItem(item)
    view._drag_start_positions = {item: item.pos()}  # a click, not a drag

    view._commit_move_if_changed()

    assert not view.undo_stack.canUndo()


def test_commit_move_clears_the_pending_snapshot(qtbot):
    view = _view(qtbot)
    item = _item()
    view.scene().addItem(item)
    view._drag_start_positions = {item: QPointF(0, 0)}
    item.setPos(QPointF(15, 25))

    view._commit_move_if_changed()

    assert view._drag_start_positions == {}


# ---------------------------------------------------------------
# Panning + wheel
# ---------------------------------------------------------------


def _scrollable_view(qtbot) -> CanvasView:
    view = _view(qtbot)
    pixmap = QPixmap(2000, 2000)
    pixmap.fill()
    view.scene().set_image(pixmap)
    view.resize(400, 300)
    view.show()
    qtbot.waitExposed(view)
    view.horizontalScrollBar().setValue(500)
    view.verticalScrollBar().setValue(500)
    return view


def _scroll(view) -> tuple[int, int]:
    return view.horizontalScrollBar().value(), view.verticalScrollBar().value()


def _wheel(view, dy: int, modifiers=Qt.KeyboardModifier.NoModifier, pos=QPointF(200, 150)):
    event = QWheelEvent(
        pos,
        view.viewport().mapToGlobal(pos),
        QPoint(0, 0),
        QPoint(0, dy),
        Qt.MouseButton.NoButton,
        modifiers,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(view.viewport(), event)


def test_middle_drag_pans(qtbot):
    view = _scrollable_view(qtbot)
    vp = view.viewport()

    qtbot.mousePress(vp, Qt.MouseButton.MiddleButton, pos=QPoint(200, 150))
    qtbot.mouseMove(vp, QPoint(150, 120))
    qtbot.mouseRelease(vp, Qt.MouseButton.MiddleButton, pos=QPoint(150, 120))

    assert _scroll(view) == (550, 530)
    assert not view.is_panning


def test_middle_drag_pans_without_drawing_with_the_active_tool(qtbot):
    view = _scrollable_view(qtbot)
    view.set_tool(RectangleTool(view, Style(QColor("red"), QColor("blue"), 3, 100)))
    vp = view.viewport()
    before = len(view.scene().items())

    qtbot.mousePress(vp, Qt.MouseButton.MiddleButton, pos=QPoint(200, 150))
    qtbot.mouseMove(vp, QPoint(100, 100))
    qtbot.mouseRelease(vp, Qt.MouseButton.MiddleButton, pos=QPoint(100, 100))

    assert len(view.scene().items()) == before
    assert _scroll(view) != (500, 500)


def test_space_left_drag_pans(qtbot):
    view = _scrollable_view(qtbot)
    vp = view.viewport()

    qtbot.keyPress(view, Qt.Key.Key_Space)
    qtbot.mousePress(vp, Qt.MouseButton.LeftButton, pos=QPoint(200, 150))
    qtbot.mouseMove(vp, QPoint(250, 150))
    qtbot.mouseRelease(vp, Qt.MouseButton.LeftButton, pos=QPoint(250, 150))
    qtbot.keyRelease(view, Qt.Key.Key_Space)

    assert _scroll(view) == (450, 500)


def test_wheel_scrolls_vertically(qtbot):
    view = _scrollable_view(qtbot)

    _wheel(view, -120)

    x, y = _scroll(view)
    assert x == 500 and y > 500


def test_shift_wheel_scrolls_horizontally(qtbot):
    view = _scrollable_view(qtbot)

    _wheel(view, -120, Qt.KeyboardModifier.ShiftModifier)

    x, y = _scroll(view)
    assert x > 500 and y == 500


def test_ctrl_wheel_zooms_around_the_cursor(qtbot):
    view = _scrollable_view(qtbot)
    view.set_zoom(1.0)
    pos = QPointF(100, 80)
    anchor = view.mapToScene(pos.toPoint())

    _wheel(view, 120, Qt.KeyboardModifier.ControlModifier, pos=pos)

    assert view.zoom == pytest.approx(ZOOM_STEP)
    after = view.mapToScene(pos.toPoint())
    assert abs(after.x() - anchor.x()) <= 1 and abs(after.y() - anchor.y()) <= 1
