"""QUndoCommand subclasses wrapping every scene mutation. Pushed onto
CanvasView's QUndoStack (see canvas/view.py), which main_window.py wires
to the standard Undo/Redo keyboard shortcuts — this is what makes every
tool's output undoable without each tool needing its own undo logic.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF
from PySide6.QtGui import QUndoCommand
from PySide6.QtWidgets import QGraphicsItem, QGraphicsScene


class AddItemCommand(QUndoCommand):
    """Adds an item to the scene. Tools add the item directly the moment
    it's created, for live feedback while the user is still dragging it
    into shape, then push this once the shape is finalized — redo() is a
    no-op the first time since the item is already there.
    """

    def __init__(self, scene: QGraphicsScene, item: QGraphicsItem) -> None:
        super().__init__("Add annotation")
        self._scene = scene
        self._item = item

    def undo(self) -> None:
        self._scene.removeItem(self._item)

    def redo(self) -> None:
        if self._item.scene() is not self._scene:
            print('firing')
            self._scene.addItem(self._item)


class DeleteItemsCommand(QUndoCommand):
    """Removes one or more items as a single undo step."""

    def __init__(self, scene: QGraphicsScene, items: list[QGraphicsItem]) -> None:
        super().__init__("Delete annotation" if len(items) == 1 else "Delete annotations")
        self._scene = scene
        self._items = list(items)

    def undo(self) -> None:
        for item in self._items:
            self._scene.addItem(item)

    def redo(self) -> None:
        for item in self._items:
            self._scene.removeItem(item)


class MoveItemsCommand(QUndoCommand):
    """Repositions one or more items — a Select-tool drag — as a single
    undo step. `moves` maps each item to its (old_pos, new_pos).
    """

    def __init__(self, moves: dict[QGraphicsItem, tuple[QPointF, QPointF]]) -> None:
        super().__init__("Move annotation" if len(moves) == 1 else "Move annotations")
        self._moves = dict(moves)

    def undo(self) -> None:
        for item, (old_pos, _new_pos) in self._moves.items():
            item.setPos(old_pos)

    def redo(self) -> None:
        for item, (_old_pos, new_pos) in self._moves.items():
            item.setPos(new_pos)
