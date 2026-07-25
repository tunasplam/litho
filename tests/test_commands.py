from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QColor

from litho.canvas.items import HighlightItem
from litho.canvas.scene import CanvasScene
from litho.commands import AddItemCommand, DeleteItemsCommand, MoveItemsCommand


def _item() -> HighlightItem:
    return HighlightItem(QRectF(0, 0, 10, 10), QColor("#f5c451"), opacity=0.4)


def test_add_item_command_redo_adds_when_not_already_present(qapp):
    scene = CanvasScene()
    item = _item()
    command = AddItemCommand(scene, item)

    command.redo()

    assert item.scene() is scene


def test_add_item_command_redo_is_a_no_op_when_already_added(qapp):
    # Tools add the item directly for live drag feedback before pushing
    # this command — redo() must not try to add it a second time.
    scene = CanvasScene()
    item = _item()
    scene.addItem(item)
    command = AddItemCommand(scene, item)

    command.redo()  # should not raise

    assert item.scene() is scene


def test_add_item_command_undo_removes_the_item(qapp):
    scene = CanvasScene()
    item = _item()
    scene.addItem(item)
    command = AddItemCommand(scene, item)

    command.undo()

    assert item.scene() is None


def test_add_item_command_undo_then_redo_round_trips(qapp):
    scene = CanvasScene()
    item = _item()
    scene.addItem(item)
    command = AddItemCommand(scene, item)

    command.undo()
    command.redo()

    assert item.scene() is scene


def test_delete_items_command_redo_removes_all_items(qapp):
    scene = CanvasScene()
    items = [_item(), _item()]
    for item in items:
        scene.addItem(item)
    command = DeleteItemsCommand(scene, items)

    command.redo()

    assert scene.items() == []


def test_delete_items_command_undo_restores_all_items(qapp):
    scene = CanvasScene()
    items = [_item(), _item()]
    for item in items:
        scene.addItem(item)
    command = DeleteItemsCommand(scene, items)

    command.redo()
    command.undo()

    assert set(scene.items()) == set(items)


def test_move_items_command_undo_restores_old_positions(qapp):
    item = _item()
    old_pos = QPointF(0, 0)
    new_pos = QPointF(50, 30)
    item.setPos(new_pos)
    command = MoveItemsCommand({item: (old_pos, new_pos)})

    command.undo()

    assert item.pos() == old_pos


def test_move_items_command_redo_applies_new_positions(qapp):
    item = _item()
    old_pos = QPointF(0, 0)
    new_pos = QPointF(50, 30)
    item.setPos(old_pos)
    command = MoveItemsCommand({item: (old_pos, new_pos)})

    command.redo()

    assert item.pos() == new_pos
