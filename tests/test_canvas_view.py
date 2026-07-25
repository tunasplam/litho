import pytest
from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QColor, QPixmap

from litho.canvas.items import HighlightItem
from litho.canvas.scene import CanvasScene
from litho.canvas.view import MAX_ZOOM, MIN_ZOOM, ZOOM_STEP, CanvasView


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
