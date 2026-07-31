# Litho — Architecture

A small, personal image annotation tool: open an image, draw rectangles,
text boxes, highlights, freehand strokes, and lines/arrows on top of it,
adjust their color/size/opacity, and save/export back out (with format
conversion between PNG/JPG/BMP/etc.).

**Status snapshot** (update this line each session)
`2026-07-25` — `io.py` (open/save/export) is live, which was the one
remaining piece called out at the end of the last session — the app is
now functionally complete end to end: open an image, annotate it,
save/export back out with format conversion. `open_image`/`render_scene`/
`save_image`/`ensure_extension` cover load, flatten-to-`QImage`, write, and
extension-safety respectively. `main_window.py`'s New and Save toolbar
actions (previously built but never wired to anything) now call into it,
alongside Open, which already existed but used a temporary direct-`QPixmap`
scaffold that's now replaced by `io.open_image`. Two things worth knowing
if you're touching this next: (1) `render_scene` has to explicitly
deselect every item before calling `QGraphicsScene.render()` and reselect
after, since each item's `paint()` draws its dashed selection outline
whenever Qt's style option reports `State_Selected` — without the
deselect/reselect step, an export taken with something selected would bake
that outline into the saved file. (2) JPG/BMP have no alpha channel, so
`save_image` composites the flattened image onto opaque white before
writing either format — most annotation opacity is well under 100%
(Highlighter's `BASE_OPACITY` is 0.4 alone), so skipping this would save
visibly wrong colors, not just an edge case. Everything from prior
sessions (icons, every drawing tool, undo/redo via `commands.py`) is
unchanged — see §8 for that history. Three known, unfixed loose ends
remain open: arrowheads fill with the Stroke color despite being a filled
shape; Highlighter's Opacity is capped at a 0.4× multiplier while every
other tool applies it directly; and there's no `[project.scripts]` entry
point yet, so a bare `litho <path>` command is still
`uv run python -m litho <path>` (§8, 2026-07-21) until packaging (§9)
happens. With `io.py` landed, what's left is genuinely just packaging
(PyInstaller/Nuitka, §9) — no more application components are unbuilt.

---

## 1. Goals / non-goals

**Goals**
- Fast to open, fast to annotate, fast to save. Single user, single machine.
- Small enough for one person to hold the whole codebase in their head.
- Runs on any general Linux distribution without dependency headaches.

**Non-goals** (explicitly out of scope, revisit only if a real need shows up)
- No layers panel, no multi-image tabs/workspaces, no plugin system.
- No cloud sync, accounts, or collaboration features.
- No raster editing (no brush/paint tools, filters, or pixel-level retouching)
  — this is an *annotation* tool over an existing image, not a paint program.
- No mobile/web build. Desktop Linux only.

Keeping this list visible is meant to stop scope creep as we go — if a
feature isn't on the toolbar mockup we agreed on, it needs a deliberate
decision to add, not a quiet drift.

---

## 2. Tech stack

| Concern | Choice | Why |
|---|---|---|
| Language | Python 3.13 | Fast to write/maintain; fast enough for this app's scale (rendering is the bottleneck, not Python itself). |
| GUI toolkit | PySide6 (Qt 6) | `QGraphicsView`/`QGraphicsScene` gives selectable, movable, resizable items almost for free — maps directly onto our tool set. LGPL, no licensing friction. |
| Env/deps | [`uv`](https://docs.astral.sh/uv/) | Fast, single tool for venv + dependency management + running scripts. |
| Testing | `pytest` + `pytest-qt` | `qtbot` fixture simulates clicks/drags/keystrokes for tool tests; plain pytest for everything else. |
| Packaging (later) | PyInstaller or Nuitka | Bundles the interpreter + Qt libs into one standalone executable — no venv needed at runtime. Not needed until the app actually works. |

No dependencies are pinned yet beyond what `uv init` created. `PySide6` (and
`pytest-qt` as a dev dependency) get added when we start on the first
component that needs them.

---

## 3. Design principles

- **Items vs. Tools vs. Commands, kept separate.**
  - *Items* (`canvas/items.py`) are `QGraphicsItem` subclasses — they only
    know how to draw and resize themselves.
  - *Tools* (`tools/`) are small state machines that turn mouse events into
    item creation/edits. One file per tool.
  - *Commands* (`commands.py`) are `QUndoCommand` subclasses that wrap
    scene mutations (add/delete/move), giving us undo/redo via Qt's
    `QUndoStack` instead of hand-rolled state snapshots. Text *content*
    edits are the one mutation deliberately left out — only a text box's
    creation is undoable, not each keystroke; see §8 for why.

  This split means adding a new tool later touches two small files instead
  of one large one, and undo/redo isn't bolted on after the fact.

- **`main_window.py` stays thin.** It builds the toolbar UI and forwards
  input to whichever tool is active. It should never need to know *how* a
  rectangle gets drawn.

- **`io.py` is separate from `canvas/scene.py`.** Loading/saving/format
  conversion is a different concern from scene management and should be
  testable (and tweakable) on its own.

- **GUI tests run headless.** `QT_QPA_PLATFORM=offscreen` lets the full Qt
  test suite run without a real display — same behavior on a desktop, over
  SSH, or in CI.

---

## 4. Project layout

Target structure. Items marked `(scaffold)` already exist from `uv init`;
everything else is created as we build each component.

```
litho/
├── pyproject.toml            (scaffold — uv-managed)
├── README.md                 (scaffold)
├── ARCHITECTURE.md           (this file)
├── .python-version           (scaffold — 3.13)
├── main.py                   (scaffold — becomes a thin shim into litho.__main__)
│
├── litho/                    # the application package
│   ├── __init__.py
│   ├── __main__.py           # entry point — `uv run python -m litho`
│   ├── main_window.py        # QMainWindow: builds the two toolbars, wires actions to tools/commands
│   │
│   ├── canvas/
│   │   ├── __init__.py
│   │   ├── scene.py          # QGraphicsScene — background image + all annotation items
│   │   ├── view.py           # QGraphicsView — zoom, pan, fit-to-window
│   │   └── items.py          # RectangleItem, TextBoxItem, LineItem, FreehandItem, HighlightItem
│   │
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── base.py           # Tool interface (mouse press/move/release hooks)
│   │   ├── select.py         # move/resize/select existing items
│   │   ├── rectangle.py      # drag-to-draw unfilled outline
│   │   ├── line.py           # line / arrow / double-arrow via a mode flag
│   │   ├── freehand.py       # drag-to-draw path
│   │   ├── highlighter.py    # drag-to-draw translucent rect
│   │   └── text.py           # place a text box; enter/exit edit mode
│   │
│   ├── commands.py           # QUndoCommand subclasses — powers undo/redo
│   ├── io.py                 # open/save, format conversion, flatten annotations on export
│   └── icons.py              # toolbar icons — drawn with QPainter, not asset files
│
└── tests/                    # actual test files are named test_canvas_items.py,
    ├── test_canvas_items.py  # test_tools_<name>.py, etc. — see the repo for
    ├── test_tools_*.py       # the current list; this tree is the original,
    └── ...                   # since-drifted target layout from project setup.
```

---

## 5. UI reference

Two toolbars, both docked at the top (see the interface mockup). No status
bar, no side panels.

**Row 1 — file / edit / zoom**
New · Open · Save · export format dropdown (PNG/JPG/BMP) · zoom out /
percentage / zoom in / fit-to-window. Undo/Redo are keyboard-shortcut
only (Ctrl+Z / Ctrl+Y) — no toolbar buttons, by design (see §8).

**Row 2 — tools + contextual properties**
Select · Rectangle · Line · Arrow · Double-arrow · Freehand · Highlighter ·
Text box — then, for whatever's currently selected: stroke color, fill
color, size (stroke/border width for shapes, font size for text), opacity.

Text boxes are edited in place: double-click to enter edit mode, click away
or Esc to commit.

---

## 6. Development workflow

```bash
uv sync                        # create/update the venv from pyproject.toml
uv run python -m litho         # run the app in dev mode
uv run pytest                  # run the test suite
QT_QPA_PLATFORM=offscreen uv run pytest   # run tests with no display attached
uv add PySide6                 # add a runtime dependency
uv add --dev pytest pytest-qt  # add a dev-only dependency
```

Each component gets built, manually run/tested via `uv run python -m
litho`, and committed on its own before moving to the next.

---

## 7. Component status

| Component | Status | Notes |
|---|---|---|
| Project scaffold (`uv init`) | Done | Flat `main.py`, now a thin shim into `litho.__main__`. |
| Package skeleton (`litho/` package, `__main__.py`) | Done | |
| `main_window.py` + toolbars | Done | Both toolbar rows laid out and tested; row 2's tool actions are icon-only (text kept as tooltip). |
| `canvas/view.py` + `canvas/scene.py` | Done | Zoom in/out/fit-to-window; a minimal `_on_open` in `main_window.py` loads an image via `QFileDialog` + `QPixmap` so the canvas is exercisable before `io.py` exists. |
| `canvas/items.py` | Done | `HighlightItem`, `RectangleItem`, `LineItem`, `TextBoxItem`, `FreehandItem` — every drawing tool has a backing item now. |
| `tools/base.py` (`Tool`, `Style`) | Done | `Style` is the shared stroke/fill/size/opacity state tools read at creation time; `main_window.py` owns and mutates it. `Tool` also declares `uses_stroke`/`uses_fill`/`uses_size`/`uses_opacity` (default all `True`), which each subclass narrows to what it actually reads — drives which toolbar controls `main_window.py` greys out per active tool. |
| `tools/select.py` | Done | Delegates to Qt's native item selection/move — just sets `RubberBandDrag` on activate. Delete/Backspace removes the selection (`CanvasView._delete_selected_items`). |
| `tools/rectangle.py` | Done | Drag-to-draw `RectangleItem`, unfilled (`NoBrush`) — same drag lifecycle as `HighlighterTool` but reads Stroke (border color) + Size (border width) instead of Fill. |
| `tools/line.py` | Done | One `LineTool`/`LineItem` pair, instantiated three times (Line/Arrow/Double-arrow) with different `head_style` values. |
| `tools/freehand.py` | Done | Drag-to-draw `FreehandItem` (`QGraphicsPathItem`); `on_press` starts the path, `on_move` appends a point per event via `add_point()`. |
| `tools/highlighter.py` | Done | Drag-to-draw `HighlightItem`; always translucent (`BASE_OPACITY = 0.4`) scaled further by the Opacity control — a highlighter that isn't translucent by default isn't very useful. |
| `tools/text.py` | Done | Click places a `TextBoxItem` and immediately calls `enter_edit_mode()`. Re-editing an existing box (double-click), cursor placement/selection, and click-away/Esc-to-commit all rely on `CanvasView._is_editing_text()` handing events to Qt's native item dispatch instead of the active tool. |
| `commands.py` (undo/redo) | Done | `AddItemCommand`, `DeleteItemsCommand`, `MoveItemsCommand`. `CanvasView` owns the `QUndoStack`; `Tool.undo_stack` reads it via `self.view.undo_stack`. `main_window.py` wires `QUndoStack.createUndoAction`/`createRedoAction` to the standard shortcuts via `self.addAction()` — no toolbar buttons. Text content edits aren't covered, only a `TextBoxItem`'s creation (see the design-principles note in §3). |
| `io.py` (open/save/convert) | Done | `open_image`, `render_scene`, `save_image`, `ensure_extension`. `main_window.py`'s Open/Save actions and `open_image_from_path` now route through it instead of the temporary direct-`QPixmap` scaffolding. |
| `icons.py` | Done | One function per tool action, each drawing a small pictogram with `QPainter` (dashed rect for Select, solid rect for Rectangle, line/arrow/double-arrow, a squiggle for Freehand, a chisel-tip marker for Highlighter, a bold "T" for Text). Recolors from `QApplication.palette()` at build time rather than being baked into fixed-color pixmaps. |
| CLI image argument (`litho <path>`) | Done | `litho/__main__.py:parse_args`; `MainWindow(initial_image=...)` and `open_image_from_path()` shared with the Open action. |
| Test scaffold (`conftest.py`, fixtures) | Partial | `test_main_window.py` in place, using pytest-qt's built-in `qtbot`/`qapp` fixtures directly — no hand-rolled `conftest.py` needed yet. Will add one once tests need shared fixtures (e.g. sample images for `io.py`). |
| Packaging (PyInstaller/Nuitka) | Not started | Deferred until the app works end to end. |

---

## 8. Decisions log

- **2026-07-21** — Chose Python + PySide6 over C++/Qt and Rust+Slint.
  Reasoning: `QGraphicsView` gives selection/move/resize behavior for free,
  which matches this app's needs closely; prioritizes maintainability for a
  solo personal project over raw performance headroom we don't need at this
  scale.
- **2026-07-21** — Chose `uv` for environment/dependency management.
- **2026-07-21** — Will run from a venv during development (`uv run`); will
  package as a standalone binary via PyInstaller or Nuitka later, once the
  app is functionally complete. No Flatpak/AppImage — unnecessary overhead
  for software only one person runs.
- **2026-07-21** — Architecture split into Items / Tools / Commands (see
  §3) to keep files small and undo/redo consistent from the start.
- **2026-07-21** — UI is top-toolbar-only, no status bar, no side panels
  (see §5) — confirmed against the interface mockup.
- **2026-07-21** — `main.py` kept as a two-line shim into `litho.__main__`;
  both `uv run python main.py` and `uv run python -m litho` work.
- **2026-07-21** — No `[build-system]`/packaging metadata added to
  `pyproject.toml`. The app isn't meant to be `pip install`-ed — we're
  packaging as a standalone binary later (§2) — so instead
  `tool.pytest.ini_options.pythonpath = ["."]` lets pytest find the
  `litho/` package without installing it into the venv.
- **2026-07-21** — Tests use pytest-qt's built-in `qtbot`/`qapp` fixtures
  directly; no custom `conftest.py` yet. Run headless with
  `QT_QPA_PLATFORM=offscreen`.
- **2026-07-21** — `main_window.py`'s Open action loads images directly via
  `QFileDialog` + `QPixmap` rather than waiting for `io.py`. This is
  temporary scaffolding to make the canvas testable now; `io.py` will take
  over open/save/format-conversion and this call site gets swapped over
  then.
- **2026-07-21** — Fixed a real GC bug in `CanvasView`: `QGraphicsView`
  does not take Python-side ownership of the scene passed to its
  constructor, so without an explicit `self._scene = scene` reference,
  PySide6 can garbage-collect the scene out from under the view once the
  caller's own reference goes out of scope. `main_window.py` happened to
  avoid this by keeping `self.scene` around, but it's now fixed at the
  source in `CanvasView` itself so nothing else can hit it.
- **2026-07-21** — Added `litho <path>` CLI support via `argparse` in
  `litho/__main__.py`. Image-loading logic was factored out of `_on_open`
  into `MainWindow.open_image_from_path()` so both the toolbar Open action
  and the CLI argument share one code path. No `[project.scripts]` entry
  point added yet — that's still `uv run python -m litho <path>` for now;
  a bare `litho <path>` command comes for free once we package a binary
  later (§2), since argv works the same way there.
- **2026-07-21** — Item classes subclass Qt's standard graphics items
  (`QGraphicsRectItem`, and later `QGraphicsPolygonItem`/`QGraphicsLineItem`/
  `QGraphicsPathItem`/`QGraphicsTextItem`) rather than a from-scratch
  `QGraphicsItem`. They draw their own selection indicator (the dashed
  outline) for free, which is most of what `tools/select.py` needed.
- **2026-07-21** — `SelectTool` does almost nothing itself: Qt's own
  `QGraphicsView`/`QGraphicsScene` already handle click-to-select,
  rubber-band multi-select, and drag-to-move once an item has
  `ItemIsSelectable`/`ItemIsMovable` set. The tool just puts the view in
  `RubberBandDrag` mode; `CanvasView` calls Qt's default mouse handling
  instead of a custom handler whenever `SelectTool` (or any future tool
  with `handles_own_events = False`) is active.
- **2026-07-21** — Introduced `tools/base.py:Style`, a small dataclass
  holding the current stroke/fill/size/opacity from the toolbar.
  `main_window.py` owns one instance and mutates it as the controls
  change; every tool gets a reference to the same object at construction,
  so a newly created item always picks up whatever's currently set
  without tools needing to know about `MainWindow` itself.
- **2026-07-21** — `HighlighterTool` applies a fixed `BASE_OPACITY = 0.4`
  multiplied by the toolbar's Opacity control, rather than using Opacity
  directly. A highlight at 100% opacity would fully obscure the image,
  which defeats the point of a highlighter — real highlighter pens are
  translucent by nature, so that's the default here too.
- **2026-07-21** — Delete/Backspace removes selected items, handled in
  `CanvasView.keyPressEvent` rather than as a toolbar action — matches how
  every other image/drawing tool does it, and keeps the toolbar from
  growing a button for something a key already does well.
- **2026-07-21** — One `LineItem`/`LineTool` pair covers Line, Arrow, and
  Double-arrow rather than three separate item/tool classes: they only
  differ in a `head_style` flag (`"none"`/`"end"`/`"both"`), and
  `main_window.py` just constructs `LineTool` three times with different
  arguments. `LineItem` subclasses `QGraphicsLineItem` for the free
  selection outline, then overrides `paint()` to add arrowhead triangles
  on top and `boundingRect()` to pad for them (only when a head is
  actually drawn, so plain lines don't get an oversized hit/repaint
  region for arrowheads they'll never have).
- **2026-07-22** — `TextBoxItem` subclasses `QGraphicsTextItem` directly
  rather than wrapping a separate edit widget: it starts with
  `NoTextInteraction` (so it moves/selects like every other item) and
  switches to `TextEditorInteraction` on double-click or on creation via
  `TextTool`, switching back on `focusOutEvent`. This meant `CanvasView`
  needed a new rule — while a text item holds edit focus
  (`_is_editing_text()`), mouse and key events skip the active tool and
  go through Qt's default handling instead, since e.g. the Highlighter or
  Text tool would otherwise swallow every click (including the clicks
  needed to place a cursor or drag-select text) before Qt's own item
  dispatch ever saw them. The same check gates
  `CanvasView.keyPressEvent`'s Delete/Backspace handling, since Backspace
  is also "delete a character" while editing.
- **2026-07-22** — "Click away to commit" is deliberately *just* a commit,
  not also a placement gesture: clicking outside the box you're editing
  falls through to Qt's default handling (which clears focus off the text
  item, triggering the commit), rather than `TextTool` creating a second
  box at that point. Placing another box after that takes a second,
  separate click. This avoids a click racing an in-flight commit and
  spawning two live text items on the same click.
- **2026-07-22** — Committing an empty `TextBoxItem` (focus lost with no
  text ever typed in) removes it from the scene rather than leaving it
  behind. Otherwise a click that isn't followed by typing leaves an
  invisible-but-selectable/movable item on the canvas — confusing on
  later Select-tool interaction.
- **2026-07-22** — `FreehandItem` subclasses `QGraphicsPathItem` rather
  than sampling points into a polygon/line list itself: `QPainterPath`
  already accumulates `lineTo()` segments and Qt derives bounding
  rect/selection outline/hit-testing from it for free, same reasoning as
  every other item here subclassing a standard graphics item instead of
  a bare `QGraphicsItem`.
- **2026-07-22** — Fixed (trial-usage bug report): `LineItem`'s arrowhead
  was a constant `ARROW_LENGTH = 14` regardless of pen width, so at large
  enough Size values the line itself was thicker than the arrowhead was
  long, visually swallowing it. Replaced with `_arrow_length` derived
  from pen width — `max(ARROW_LENGTH_MIN, width * ARROW_LENGTH_SCALE)` —
  floored at the old constant so thin lines look the same as before.
  `ARROW_SPREAD_DEGREES` stays a fixed angle rather than also scaling: the
  arrowhead's base width is `2 * length * sin(spread)`, so it already
  grows proportionally as `length` grows without the angle needing to
  change too.
- **2026-07-22** — Found and worked around a PySide6 6.11.1 binding bug
  while testing the above: `QGraphicsPathItem(path)`'s constructor
  overload silently drops the path (reads back as empty, and calling
  `elementAt()` on the result segfaults the interpreter). `setPath()`
  called after a no-arg construction works correctly. `FreehandItem`
  already used this pattern by luck of how it was written; noting it here
  since it'll bite again if a future `QGraphicsPathItem`-based item is
  constructed the more obvious way.
- **2026-07-22** — Chose "grey out the controls that don't apply" over
  the alternatives (hide/show controls dynamically per tool, or relabel
  per tool) for surfacing which of Stroke/Fill/Size/Opacity a given tool
  actually uses. Keeps the toolbar layout static — no reflow as tools
  change — while still making "this control does nothing right now"
  visually obvious. Implemented as boolean flags on `Tool`
  (`uses_stroke`/`uses_fill`/`uses_size`/`uses_opacity`, tools/base.py,
  default all `True`) rather than inferring usage by inspecting each
  item class, since the mapping is a handful of tools and an explicit
  per-tool declaration is easier to audit and keep correct than reflection
  over item constructors. The color swatches needed their own fix
  alongside this: they set `background-color` via a plain stylesheet
  rule, which Qt does not automatically mute on `setEnabled(False)` the
  way it does for native-drawn widgets — added a `QPushButton:disabled`
  stylesheet rule so a disabled swatch actually reads as grey instead of
  staying at full color.
- **2026-07-22** — Fixed (trial-usage bug report): arrow shafts drew all
  the way to the tip, with the arrowhead triangle painted on top to
  (mostly) cover the overrun. Two follow-on decisions:
  - `LineItem.paint()` for a headed line no longer delegates to
    `QGraphicsLineItem.paint()` at all; it draws the shortened
    `_shaft_line()` and the arrowhead polygon(s) itself, then — since
    that delegation was also where the free selection-highlight painting
    came from — draws its own dashed selection rect when
    `option.state & QStyle.StateFlag.State_Selected`. Plain (headless)
    lines still take the `super().paint()` fast path, unchanged.
  - The shaft has to stop at the arrowhead's *base edge*, not at
    `_arrow_length` — that constant is the distance from the tip to the
    base's two *corners*, which sit farther out than the base edge
    itself once the spread angle is factored in. Added
    `_arrow_base_distance = _arrow_length * cos(spread)` for the actual
    cutoff point, computed via a small `_point_toward()` helper that
    walks a given distance from one endpoint toward the other.
  - First attempt used `Qt.PenCapStyle.SquareCap` for the shaft, which
    looked identical to the bug it was meant to fix: `SquareCap` still
    extends half the pen width past the endpoint (a square-shaped
    version of `RoundCap`'s overrun, not a true flat cut).
    `Qt.PenCapStyle.FlatCap` is the one that actually terminates exactly
    at the given point — verified by rendering both to a `QImage` at a
    thick pen width and comparing pixel output before settling on it.
- **2026-07-22** — Follow-up fix (trial-usage report): even with the
  shaft cut exactly at `_arrow_base_distance`, a hairline gap remained —
  two shapes independently anti-aliased along a shared edge don't
  necessarily agree pixel-for-pixel on that edge, a standard seam/
  t-junction problem in vector rendering. Standard fix is the one applied
  here: deliberately overlap the two shapes a little rather than trying
  to align them exactly. Added `ARROW_SHAFT_OVERLAP = 1.5` (scene units),
  subtracted from the cutoff distance in `_shaft_line()` and clamped at
  zero so it can never push the cutoff past the tip on a very short/thin
  arrow. Verified via a zoomed `QImage` render at the default 100%
  opacity (no visible seam) and separately at 60% opacity, where the
  overlap band does very slightly double-composite (reads marginally
  brighter than the rest of the translucent arrow) — a real but far more
  minor artifact than the gap it replaces, and only noticeable zoomed
  in on a heavily transparent arrow. Left as-is rather than fixed, since
  fixing it properly would mean compositing the shaft and head into an
  offscreen buffer at full alpha and applying `Style.opacity` once to
  the merged result, which is more machinery than this warrants unless
  it turns out to matter in practice.
- **2026-07-22** — Dropped Polygon from scope entirely, on direct
  feedback: Freehand/Line/Rectangle already cover what a polygon tool
  would be used for here, and it was the one drawing tool with real
  extra complexity (multi-click vertex placement, double-click/Enter to
  close, editing an existing vertex list) for comparatively little
  payoff in a single-user annotation tool. Its toolbar slot was repurposed
  for Rectangle rather than adding a new button and leaving a dead
  disabled one in place.
- **2026-07-22** — `RectangleItem` uses `Qt.PenJoinStyle.MiterJoin`
  rather than the `RoundJoin` every other pen-stroked item here uses —
  intentional, not an oversight: a highlight/selection-style rectangle
  reads as a rectangle because its corners are sharp; a rounded join
  would make it look like a rounded-rect, a different shape.
- **2026-07-22** — Tool-row icons (`icons.py`) are drawn with `QPainter`
  at startup rather than shipped as SVG/PNG assets, despite §4's original
  target layout comment suggesting "from the mockup SVGs" — no mockup
  file ever landed in the repo, and hand-drawn pictograms avoid adding an
  icon-asset pipeline (files to store, a naming convention, keeping them
  in sync with whatever `main_window.py` wires up) for a toolbar with
  eight buttons. Each icon function reads
  `QApplication.palette().color(QPalette.ColorRole.WindowText)` at build
  time instead of hardcoding a color, so they follow the active Qt style
  (light/dark) the same way native-drawn widgets already do — same
  reasoning as `HighlightItem`/`LineItem`/etc. subclassing standard
  `QGraphicsItem` types to get free behavior rather than reimplementing
  it. `_add_tool_action` keeps each action's text set (`toolbar.addAction(icon,
  label)`) alongside the icon — Qt's default `ToolButtonIconOnly` style
  hides it from the toolbar button itself, but it's what still shows up
  as the hover tooltip, so nothing about "what does this button do" was
  lost by switching from text to icons.
- **2026-07-22** — Chose a dashed rectangle for the Select tool's icon
  over a generic cursor/pointer glyph: `SelectTool` doesn't do anything
  novel of its own (see its class docstring) — it just puts the view into
  Qt's native rubber-band drag mode — so the icon shows literally what
  the tool does (drag out a selection marquee) rather than a generic
  "this is the default tool" pointer icon.
- **2026-07-22** — Undo/redo (`commands.py`) implemented as three
  `QUndoCommand`s covering add/delete/move, on explicit direction that
  keyboard shortcuts are all that's needed — no toolbar buttons. The
  previously-scaffolded but disabled "Undo"/"Redo" toolbar actions
  (present since the very first toolbar layout) were removed rather than
  left in place unused. `QUndoStack.createUndoAction()` /
  `createRedoAction()` build actions that self-enable/disable off the
  stack automatically; `self.addAction()` on `MainWindow` (instead of
  adding to a toolbar) registers the shortcut without showing a button —
  the standard Qt pattern for "an action that exists only for its
  shortcut."
- **2026-07-22** — Immediately after landing the above, `setShortcut()`
  (singular) turned out to be the wrong call for a `StandardKey`: it only
  keeps the *first* of what can be several valid platform bindings.
  `QKeySequence.keyBindings(StandardKey.Redo)` returns `['Ctrl+Y',
  'Alt+Shift+Backspace', 'Ctrl+Shift+Z', 'Redo']` under the `offscreen`
  QPA platform (what the automated test suite runs under) but
  `['Ctrl+Shift+Z', 'Redo']` under Wayland (the real desktop session) —
  different platforms, different first entries, so a shortcut that tested
  fine under `offscreen` (bound to `Ctrl+Y`) didn't match what the actual
  session expected (`Ctrl+Shift+Z`). Switched both Undo and Redo to
  `setShortcuts()` (plural), which takes the whole `StandardKey` and
  registers every binding valid for whatever platform is *actually*
  running, rather than a single one resolved at code-writing time.
  Lesson for later manual verification under `offscreen`: matching
  behavior there is necessary but not sufficient for anything
  keyboard-shortcut-related — cross-check platform-sensitive bindings
  (`QKeySequence.keyBindings`, not just `QKeySequence(StandardKey)`)
  against what the real session reports before calling it verified.
- **2026-07-22** — The `QUndoStack` lives on `CanvasView`
  (`self.undo_stack = QUndoStack(self)` in `__init__`), not on
  `MainWindow`. Every existing tool test constructs a bare `CanvasView`
  directly, with no `MainWindow` involved — if the stack were owned by
  the window instead, `Tool.undo_stack` (which every tool now reads via
  `self.view.undo_stack`) would need `None`-handling for that whole test
  suite, or every test would need updating to wire one up manually.
  Owning it on the view instead means it's simply always present,
  `MainWindow._build_undo_redo_shortcuts()` just reads
  `self.view.undo_stack` rather than constructing its own, and the two
  stay trivially in sync since there's only ever one.
- **2026-07-22** — Every drawing tool's `on_release` now pushes an
  `AddItemCommand` for the item it already added to the scene directly in
  `on_press` (for live feedback while still dragging) — `AddItemCommand.
  redo()` checks `item.scene() is not self._scene` before adding, so
  pushing it doesn't re-add an item that's already there. Considered
  having tools *not* add the item to the scene until release and let the
  command's first `redo()` do it, which would avoid the idempotency
  check, but that would mean the shape being drawn is invisible while
  the user is still dragging it into shape — not an option.
- **2026-07-22** — `TextBoxItem` creation is undoable, but text *content*
  edits are not — undoing after typing "hello world" into a box removes
  the whole box, it doesn't step backward through the typing. Also,
  `TextBoxItem` already deletes itself on blur if left empty (see the
  2026-07-22 entry above about that) — pushing an `AddItemCommand` at
  *creation* time (like every other tool) would leave a dangling command
  on the stack that undoes an item already gone by other means, and worse,
  redoing it would resurrect an empty, invisible-but-clickable ghost box.
  Fixed by adding an optional one-shot `on_commit` callback to
  `TextBoxItem.__init__`: `focusOutEvent` only invokes it (then clears it,
  so it never fires again for that box) in the branch where the box is
  *kept* — i.e., the first time it loses focus with real text in it.
  `TextTool` passes a callback that pushes the `AddItemCommand` at exactly
  that point. An empty abandoned box never triggers it (removed instead,
  never touches the undo stack); re-editing an already-committed box
  later doesn't either (the callback already fired once and cleared
  itself), so it doesn't earn a second, redundant "add" entry.
- **2026-07-22** — Move commands come from a before/after position
  snapshot in `CanvasView`, not from any tool. `SelectTool` doesn't
  handle its own mouse events (`handles_own_events = False`) — Qt's
  native `QGraphicsScene` machinery does the actual dragging via each
  item's `ItemIsMovable` flag, with no hook of ours in that path at all.
  `CanvasView.mousePressEvent`'s default-routing branch snapshots
  `{item: item.pos() for item in scene.selectedItems()}` *after* calling
  `super().mousePressEvent(event)` (not before) — the snapshot has to
  happen after, so that a click on a not-yet-selected item captures the
  selection Qt just changed as part of that same press, not the stale
  selection from before it. `mouseReleaseEvent`'s default-routing branch
  compares current positions against that snapshot afterward and pushes
  one `MoveItemsCommand` for whatever actually moved — nothing is pushed
  for a plain click or a rubber-band-select drag, since no item's
  position changes in either case.
- **2026-07-25** — `io.py` built: `open_image` (thin `QPixmap` wrapper,
  used by both the Open action and the CLI path — the temporary scaffolding
  called out in the 2026-07-21 entry above is gone now), `render_scene`
  (flattens background + every annotation into a `QImage` via
  `QGraphicsScene.render()`), `save_image` (writes that flattened image out
  in PNG/JPG/BMP), `ensure_extension` (appends the selected format's
  default extension when the user-typed save path doesn't already end in a
  valid one for it — `QFileDialog`'s own extension-appending isn't reliable
  across platforms, especially for JPG's two-extension filter). Also wired
  up `main_window.py`'s previously-unconnected New and Save actions:
  New calls a new `CanvasScene.reset()` (clears the background + every
  item, distinct from `set_image()`'s clear-then-repopulate) and also
  clears the undo stack and resets zoom to 100% — a blank canvas with a
  populated undo history or stale zoom level would be a confusing
  half-reset. Save is a no-op with no image loaded (nothing to flatten),
  otherwise opens a save dialog filtered on the toolbar's format dropdown,
  runs the path through `ensure_extension`, and reports failure via a
  `QMessageBox` rather than failing silently. `render_scene` briefly clears
  `setSelected(False)` on every selected item before calling
  `scene.render()` and restores it after — every item's `paint()` only
  draws its dashed selection outline when Qt's style option reports
  `State_Selected`, so without this an exported image would carry
  selection chrome for whatever happened to be selected at save time.
  JPG/BMP export composites the flattened (possibly-translucent, from
  partial-opacity annotations) `QImage` onto opaque white first — neither
  format has an alpha channel, and saving translucent content straight to
  one produces an undefined or black background depending on the writer.

---

## 9. Open questions

- Packaging specifics (PyInstaller vs. Nuitka, icon/desktop-file
  integration) — deferred until there's a working app to package.

---

*Update §7 and §8 as components land — that's what keeps this document
worth reading.*
