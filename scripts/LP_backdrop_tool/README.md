# LP_backdrop_tool

Rename, recolor, or create Toon Boom Harmony backdrops from one dialog,
with a shared colour picker (browser names, a searchable library, a Qt
colour dialog, and direct RGBA/hex entry).

![The Backdrop Tool dialog](../../docs/assets/backdrop-tool.gif)

- **Documentation page:** <https://naililian.github.io/LP_Harmony_Scripts-JS-PY/backdrop-tool.html>

## Requirements

- Toon Boom Harmony **Premium** — reading the selected nodes/backdrops needs the node-selection scripting API, not available in Advanced
- PySide6 available in Harmony's bundled Python (tested on 24 and 25)
- One or more backdrops selected (to rename/recolor), or one or more nodes selected (to create a backdrop around them)

## What it does

- **Create backdrop:** draws a new backdrop around the bounding box of the selected nodes.
- **Title:** renames the title of every selected backdrop.
- **Background Color:** recolors every selected backdrop using the shared colour picker.

## Files

| File | Purpose |
| --- | --- |
| `LP_backdrop_tool.js` | Toolbar/menu launcher — loads the Python side. |
| `LP_backdrop_tool.py` | The dialog and the backdrop create/rename/recolor logic. |
| [`../_shared/LP_colorpicker.py`](../_shared/LP_colorpicker.py) | Colour-picker widgets shared with other LP tools — single copy, kept in one place so every tool that uses it stays in sync. |

## Install

1. Copy `LP_backdrop_tool.js` and `LP_backdrop_tool.py` from this folder,
   plus [`LP_colorpicker.py`](../_shared/LP_colorpicker.py) from
   [`scripts/_shared/`](../_shared/), into the **same** Harmony scripts
   folder — either your global custom scripts location, or the per-user
   folder (`%APPDATA%\Toon Boom Animation\<edition>\<NNNN>-scripts` on
   Windows).
2. Add `LP_backdrop_tool` to a toolbar or menu (Harmony's Script Manager
   view, or the [Customize Toolbars](../../customize-toolbars/) tool in
   this repository).

## License

MIT — see the repository [`LICENSE`](../../LICENSE).
