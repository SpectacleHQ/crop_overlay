# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**crop-overlay** — a desktop GUI tool for cropping regions from a source image and compositing them onto a destination image. Built with Python's tkinter and Pillow.

## Commands

```bash
# Run the application
python main.py

# Install dependencies (using uv)
uv sync

# Run with uv
uv run python main.py
```

## Tech Stack

- **Python 3.14**, managed with **uv** (pyproject.toml + uv.lock)
- **tkinter** for the GUI
- **Pillow (PIL)** for image loading, cropping, resizing, and alpha compositing

## Architecture

Single-file application (`main.py`) with one class `CropOverlayApp`:

- **Dual-panel UI**: left canvas for source image (crop selection), right canvas for destination image (overlay placement)
- **Coordinate system**: images are fit to canvas with scale/offset transforms (`_fit`, `_i2c`, `_c2i` static methods) — all internal coordinates are in image-pixel space
- **Interaction model**: source canvas uses click-drag for rectangular selection; destination canvas supports drag-to-move and wheel/handle-to-resize the overlay
- **Export**: composites crop region onto destination using `Image.alpha_composite`, saves as PNG/JPEG

## Key Design Details

- All PIL images are converted to RGBA on load for consistent alpha compositing
- `_photos` dict holds `ImageTk.PhotoImage` references to prevent garbage collection
- Window resize is debounced (80ms) via `_on_cfg` → `_render`
- Overlay state: `ov_x`, `ov_y` (position in destination image coords), `ov_s` (scale multiplier, clamped 0.05–10.0)
- UI text and color theme are Catppuccin-style dark theme, colors defined in `CropOverlayApp.C`
