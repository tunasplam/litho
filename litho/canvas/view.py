"""The view widget: zoom, pan, and fit-to-window over a CanvasScene.

Navigation, independent of the active tool:
- Middle-drag, or Space + left-drag, pans.
- Mouse wheel scrolls vertically; Shift + wheel scrolls horizontally
  (touchpads scroll both axes natively); Ctrl + wheel zooms around the cursor.
"""

from __future__ import annotations

from PySide6.QtCore import QPoint, QPointF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QPainter, QPixmap, QTransform, QUndoStack
from PySide6.QtWidgets import QGraphicsTextItem, QGraphicsView

from litho.canvas.scene import CanvasScene
from litho.commands import DeleteItemsCommand, MoveItemsCommand

MIN_ZOOM = 0.1
MAX_ZOOM = 8.0
ZOOM_STEP = 1.25

BACKGROUND_COLOR = QColor("#1c1f26")

# Drawn behind the image (on screen only, never exported) so transparent
# regions — common in SVGs and PNGs — read as transparent instead of
# blending into the dark canvas background.
CHECKER_SIZE = 8
CHECKER_LIGHT = QColor("#ffffff")
CHECKER_DARK = QColor("#d8d8d8")

# A standard wheel notch is 120 units of angleDelta; one notch of
# Ctrl+wheel zooms by one ZOOM_STEP.
WHEEL_NOTCH = 120


def _checker_brush() -> QBrush:
    pixmap = QPixmap(CHECKER_SIZE * 2, CHECKER_SIZE * 2)
    pixmap.fill(CHECKER_LIGHT)
    painter = QPainter(pixmap)
    painter.fillRect(0, 0, CHECKER_SIZE, CHECKER_SIZE, CHECKER_DARK)
    painter.fillRect(CHECKER_SIZE, CHECKER_SIZE, CHECKER_SIZE, CHECKER_SIZE, CHECKER_DARK)
    painter.end()
    return QBrush(pixmap)


class CanvasView(QGraphicsView):
    zoom_changed = Signal(float)

    def __init__(self, scene: CanvasScene) -> None:
        super().__init__(scene)
        # QGraphicsView does not take Python-side ownership of the scene,
        # so without this the caller must keep their own reference alive
        # for as long as the view exists, or PySide6 will garbage-collect
        # it out from under us.
        self._scene = scene
        self._zoom = 1.0
        self._active_tool = None
        # Owned here rather than by MainWindow so the view is fully
        # functional (and testable) on its own — every tool reaches this
        # via `Tool.undo_stack`, which just reads `self.view.undo_stack`.
        self.undo_stack = QUndoStack(self)
        self._drag_start_positions: dict = {}
        self._checker_brush = _checker_brush()
        # Panning state: _space_held arms Space+left-drag; _pan_last is the
        # last viewport position while a pan drag is in progress.
        self._space_held = False
        self._pan_last: QPoint | None = None

        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setBackgroundBrush(BACKGROUND_COLOR)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    @property
    def zoom(self) -> float:
        return self._zoom

    def zoom_in(self) -> None:
        self.set_zoom(self._zoom * ZOOM_STEP)

    def zoom_out(self) -> None:
        self.set_zoom(self._zoom / ZOOM_STEP)

    def set_zoom(self, zoom: float) -> None:
        zoom = max(MIN_ZOOM, min(MAX_ZOOM, zoom))
        self._zoom = zoom
        transform = self.transform()
        transform.reset()
        transform.scale(zoom, zoom)
        self.setTransform(transform)
        self.zoom_changed.emit(self._zoom)

    def fit_to_window(self) -> None:
        scene = self.scene()
        if scene is None or not isinstance(scene, CanvasScene) or not scene.has_image:
            return
        self.fitInView(scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
        self._zoom = self.transform().m11()
        self.zoom_changed.emit(self._zoom)

    def zoom_at(self, zoom: float, viewport_pos: QPointF) -> None:
        """Zoom to `zoom`, keeping the scene point under `viewport_pos`
        fixed on screen. Done by hand instead of via AnchorUnderMouse,
        since that relies on Qt's own mouseMoveEvent tracking, which is
        bypassed whenever a drawing tool handles the events.
        """
        anchor = self.mapToScene(viewport_pos.toPoint())
        self.set_zoom(zoom)
        drift = self.mapFromScene(anchor) - viewport_pos.toPoint()
        self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() + drift.x())
        self.verticalScrollBar().setValue(self.verticalScrollBar().value() + drift.y())

    def drawBackground(self, painter: QPainter, rect) -> None:
        super().drawBackground(painter, rect)
        scene = self.scene()
        if not isinstance(scene, CanvasScene) or not scene.has_image:
            return
        # Keep checker squares a constant on-screen size regardless of zoom.
        scale = self.transform().m11() or 1.0
        brush = QBrush(self._checker_brush)
        brush.setTransform(QTransform.fromScale(1 / scale, 1 / scale))
        painter.fillRect(scene.sceneRect().intersected(rect), brush)

    # ---------------------------------------------------------------
    # Panning + wheel
    # ---------------------------------------------------------------
    @property
    def is_panning(self) -> bool:
        return self._pan_last is not None

    def _starts_pan(self, event) -> bool:
        if event.button() == Qt.MouseButton.MiddleButton:
            return True
        return (
            event.button() == Qt.MouseButton.LeftButton
            and self._space_held
            and not self._is_editing_text()
        )

    def _begin_pan(self, pos: QPoint) -> None:
        self._pan_last = pos
        self.viewport().setCursor(Qt.CursorShape.ClosedHandCursor)

    def _end_pan(self) -> None:
        self._pan_last = None
        if self._space_held:
            self.viewport().setCursor(Qt.CursorShape.OpenHandCursor)
        else:
            self.viewport().unsetCursor()

    def _pan_to(self, pos: QPoint) -> None:
        delta = pos - self._pan_last
        self._pan_last = pos
        self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - delta.x())
        self.verticalScrollBar().setValue(self.verticalScrollBar().value() - delta.y())

    def wheelEvent(self, event) -> None:
        modifiers = event.modifiers()
        if modifiers & Qt.KeyboardModifier.ControlModifier:
            notches = event.angleDelta().y() / WHEEL_NOTCH
            if notches:
                self.zoom_at(self._zoom * ZOOM_STEP**notches, event.position())
            event.accept()
            return
        if modifiers & Qt.KeyboardModifier.ShiftModifier:
            # Shift+wheel → horizontal. Some platforms already swap the
            # axes for Shift, so take whichever one is non-zero.
            delta = event.angleDelta()
            amount = delta.y() or delta.x()
            bar = self.horizontalScrollBar()
            bar.setValue(bar.value() - round(amount * bar.singleStep() / WHEEL_NOTCH * 3))
            event.accept()
            return
        super().wheelEvent(event)

    # ---------------------------------------------------------------
    # Active tool + event routing
    # ---------------------------------------------------------------
    def set_tool(self, tool) -> None:
        if self._active_tool is not None:
            self._active_tool.deactivate()
        self._active_tool = tool
        if tool is not None:
            tool.activate()

    def _is_editing_text(self) -> bool:
        """True while a text item is mid-edit — in that state, mouse/key
        input needs to reach the item itself (cursor placement, text
        selection, Backspace-to-delete-a-character, click-away-to-commit)
        instead of being intercepted by whatever tool is active.
        """
        scene = self.scene()
        if scene is None:
            return False
        focus_item = scene.focusItem()
        return (
            isinstance(focus_item, QGraphicsTextItem)
            and focus_item.textInteractionFlags() != Qt.TextInteractionFlag.NoTextInteraction
        )

    def mousePressEvent(self, event) -> None:
        if self.is_panning:
            return
        if self._starts_pan(event):
            self._begin_pan(event.position().toPoint())
            event.accept()
            return
        if self._is_editing_text() or self._active_tool is None or not self._active_tool.handles_own_events:
            super().mousePressEvent(event)
            # Taken *after* the default handling so a click that changes
            # the selection (rather than dragging an already-selected
            # item) snapshots the item that's actually about to move.
            scene = self.scene()
            self._drag_start_positions = (
                {item: item.pos() for item in scene.selectedItems()} if scene is not None else {}
            )
            return
        self._active_tool.on_press(self.mapToScene(event.position().toPoint()))

    def mouseMoveEvent(self, event) -> None:
        if self.is_panning:
            self._pan_to(event.position().toPoint())
            event.accept()
            return
        if self._is_editing_text() or self._active_tool is None or not self._active_tool.handles_own_events:
            super().mouseMoveEvent(event)
            return
        self._active_tool.on_move(self.mapToScene(event.position().toPoint()))

    def mouseReleaseEvent(self, event) -> None:
        if self.is_panning:
            # Only the button that started the pan ends it.
            if not (event.buttons() & (Qt.MouseButton.MiddleButton | Qt.MouseButton.LeftButton)):
                self._end_pan()
            event.accept()
            return
        if self._is_editing_text() or self._active_tool is None or not self._active_tool.handles_own_events:
            super().mouseReleaseEvent(event)
            self._commit_move_if_changed()
            return
        self._active_tool.on_release(self.mapToScene(event.position().toPoint()))

    def _commit_move_if_changed(self) -> None:
        moved = {
            item: (old_pos, item.pos())
            for item, old_pos in self._drag_start_positions.items()
            if item.pos() != old_pos
        }
        self._drag_start_positions = {}
        if moved:
            self.undo_stack.push(MoveItemsCommand(moved))

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Space and not self._is_editing_text():
            if not event.isAutoRepeat():
                self._space_held = True
                if not self.is_panning:
                    self.viewport().setCursor(Qt.CursorShape.OpenHandCursor)
            event.accept()
            return
        if not self._is_editing_text() and event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self._delete_selected_items()
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Space and self._space_held:
            if not event.isAutoRepeat():
                self._space_held = False
                if not self.is_panning:
                    self.viewport().unsetCursor()
            event.accept()
            return
        super().keyReleaseEvent(event)

    def focusOutEvent(self, event) -> None:
        # A Space release that happens while another widget has focus
        # would otherwise leave Space+drag armed.
        self._space_held = False
        if not self.is_panning:
            self.viewport().unsetCursor()
        super().focusOutEvent(event)

    def _delete_selected_items(self) -> None:
        scene = self.scene()
        if scene is None:
            return
        items = scene.selectedItems()
        if not items:
            return
        self.undo_stack.push(DeleteItemsCommand(scene, items))
