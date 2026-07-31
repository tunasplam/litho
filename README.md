# Litho

A small, personal image annotation tool: open an image, draw rectangles,
text boxes, highlights, freehand strokes, and lines/arrows on top of it,
then save or export back out with format conversion.

## Installation

Requires [`uv`](https://docs.astral.sh/uv/) and Python 3.13+.

```bash
uv sync
```

To install a standalone system-wide command (no venv needed afterward):

```bash
uv run pyinstaller litho.spec   # builds dist/litho
sudo ./scripts/install.sh       # installs to /usr/local/bin, adds a launcher entry
```

## Running

```bash
litho              # after install.sh, or via `uv run litho`
litho path/to.png  # open an image directly
```

## Features

- **Tools** (top toolbar, row 2): Select, Rectangle, Line, Arrow,
  Double-arrow, Freehand, Highlighter, Text box.
- **Per-tool style controls**: stroke color, fill color, size, opacity —
  only the controls relevant to the active tool are enabled.
- **Undo/redo**: Ctrl+Z / Ctrl+Y.
- **File**: New, Open, Save, and export with format conversion between
  PNG/JPG/BMP.
- **Zoom**: zoom in/out, percentage display, fit-to-window.
