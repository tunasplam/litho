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
  PNG/JPG/BMP/SVG. Opens PNG/JPG/BMP/WebP/GIF and SVG. SVGs stay vector on
  the canvas, so they're sharp at any zoom; small ones are laid out with
  their longer side at 2048 px (which is also their PNG/JPG/BMP export
  size). SVG export keeps annotations — and an SVG background — as vector
  shapes and real text; a raster background is embedded as an image.
- **Zoom**: zoom in/out, percentage display, fit-to-window, Ctrl + mouse
  wheel (zooms around the cursor).
- **Navigation**: middle-click drag, or hold Space and left-drag, to pan;
  mouse wheel scrolls vertically, Shift + wheel horizontally. Transparent
  areas show a checkerboard on screen (not in exports).
