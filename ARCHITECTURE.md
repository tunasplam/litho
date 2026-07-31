# Litho — Architecture

A small, personal image annotation tool: open an image, draw rectangles,
text boxes, highlights, freehand strokes, and lines/arrows on top of it,
adjust their color/size/opacity, and save/export back out (with format
conversion between PNG/JPG/BMP/etc.).

**Status snapshot** (update this line each session)
`2026-07-31` — Packaging (§9) is done, which was the one remaining piece
called out at the end of the last session — the app is now complete
end to end, including distribution: `uv run pyinstaller litho.spec`
builds a standalone `dist/litho` executable, and `scripts/install.sh`
puts it (plus an icon and `.desktop` launcher entry) at
`/usr/local/bin/litho`, system-wide. Getting there needed a `[project.scripts]`
entry point too, which needed a `[build-system]` table added to
`pyproject.toml` first — the project had none, so it was a uv "virtual"
root that never built/installed itself, silently no-oping any
`[project.scripts]` entry on its own. A new `icons.app_icon()` (fixed-color,
unlike every other icon in that file — see §9) backs both the window icon
and, rendered to a file by `scripts/render_app_icon.py`, the desktop icon.
Two known, unfixed cosmetic loose ends remain open:
arrowheads fill with the Stroke color despite being a filled shape, and
Highlighter's Opacity is capped at a 0.4× multiplier while every other
tool applies it directly. Everything else from prior sessions (icons,
every drawing tool, undo/redo via `commands.py`, `io.py`) is unchanged —
see §8 for that history.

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
| `icons.py` | Done | One function per tool action, each drawing a small pictogram with `QPainter` (dashed rect for Select, solid rect for Rectangle, line/arrow/double-arrow, a squiggle for Freehand, a chisel-tip marker for Highlighter, a bold "T" for Text). Recolors from `QApplication.palette()` at build time rather than being baked into fixed-color pixmaps. `app_icon_pixmap`/`app_icon` are the one exception — a fixed-color mark (rectangle + arrow) used as the window icon and, via `scripts/render_app_icon.py`, rendered to `assets/litho.png` for the `.desktop` file. |
| CLI image argument (`litho <path>`) | Done | `litho/__main__.py:parse_args`; `MainWindow(initial_image=...)` and `open_image_from_path()` shared with the Open action. |
| Test scaffold (`conftest.py`, fixtures) | Partial | `test_main_window.py` in place, using pytest-qt's built-in `qtbot`/`qapp` fixtures directly — no hand-rolled `conftest.py` needed yet. Will add one once tests need shared fixtures (e.g. sample images for `io.py`). |
| Packaging (PyInstaller) | Done | `litho.spec` builds a standalone onefile executable (`dist/litho`, ~68 MB, no venv needed at runtime). `scripts/install.sh` installs it system-wide — see §9. |


## 9. Packaging

PyInstaller, onefile mode, built via the committed `litho.spec`:

```
uv run pyinstaller litho.spec
```

produces `dist/litho` — a standalone ~68 MB executable with the
interpreter and Qt libs bundled in, no venv needed at runtime. Nuitka was
the other option on the table (smaller/faster output) but PyInstaller's
Qt bundling is much less fiddly, and startup time isn't a concern for a
single-user desktop tool — see the tradeoff note in §2's table.

No `--icon` flag: PyInstaller only embeds an icon into the executable on
Windows/macOS, so on Linux it's a no-op. The window icon comes instead
from `icons.app_icon()` (set in `MainWindow.__init__`) at runtime, and
the launcher/taskbar icon from the `.desktop` file below.

**System-wide install** — `scripts/install.sh` (needs `sudo`):
- `dist/litho` → `/usr/local/bin/litho`
- `assets/litho.png` (rendered by `scripts/render_app_icon.py`) →
  `/usr/share/icons/hicolor/256x256/apps/litho.png`
- `assets/litho.desktop` → `/usr/share/applications/litho.desktop`, so
  it shows up in the application launcher and as the default opener for
  PNG/JPG/BMP files (`Exec=litho %f`)

Chosen over a `~/.local` (single-user) install since the goal was a
command available system-wide without needing a venv active. Uninstall
is the reverse three `rm`s, listed in a comment at the top of
`install.sh`.

`main.py` stays as PyInstaller's entry point (`Analysis(['main.py'])`)
and as the `python main.py` fallback; `uv run litho` and the packaged
`dist/litho` binary both go through `litho.__main__:main` via the
`[project.scripts]` entry in `pyproject.toml` (added alongside a
`[build-system]` table — the project was previously a uv "virtual" root
with no build backend, which silently no-ops `[project.scripts]`).

---

## 10. Versioning

`pyproject.toml`'s `version` follows `MAJOR.MEDIUM.MINOR`, bumped by hand
per release:

| Segment | Bump when | Example |
|---|---|---|
| **Major** | A change breaks an existing workflow — a saved/exported file becomes unreadable by an older `litho`, a CLI argument is removed or changes meaning, the install layout moves | Dropping a supported export format |
| **Medium** | A feature is added; every workflow that worked before still works the same way | A new drawing tool, a new export format |
| **Minor** | A bug fix, with no workflow change | Fixing the arrowhead fill color |

Currently `1.0.0` — the first version with the app functionally complete
and packaged for install (§9).

---
