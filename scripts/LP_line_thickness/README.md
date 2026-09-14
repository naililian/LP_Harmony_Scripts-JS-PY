# LP_line_thickness

Animate or set a static line thickness on selected READ nodes from one
dialog — instead of hand-linking a column to `multLineArtThickness`.

![Animating line thickness on a selected drawing](../../docs/assets/line-thickness.gif)

- **Documentation page:** <https://naililian.github.io/LP_Harmony_Scripts-JS-PY/line-thickness.html>

## Requirements

- Toon Boom Harmony **Premium** — reading the selected nodes uses the node-selection scripting API, not available in Advanced
- PySide6 available in Harmony's bundled Python (tested on 24 and 25)
- One or more READ nodes selected (groups are expanded to their READ nodes)

## What it does

- **Animate:** creates (or reuses) a shared `BEZIER` column, writes a
  keyframe at the current value/frame, linearly interpolates between
  existing keyframes, and links every selected node's thickness attribute
  to that column.
- **Constant:** unlinks any column and sets a fixed thickness value.
- **Reset Values:** restores Harmony's default thickness attributes and
  deletes the tool's own columns where possible.

## Install

1. Copy `LP_line_thickness.js` and `LP_line_thickness.py` into a Harmony
   scripts folder — either your global custom scripts location, or the
   per-user folder (`%APPDATA%\Toon Boom Animation\<edition>\<NNNN>-scripts`
   on Windows).
2. Add `LP_line_thickness` to a toolbar or menu (Harmony's Script Manager
   view, or the [Customize Toolbars](../../customize-toolbars/) tool in
   this repository).

## License

MIT — see the repository [`LICENSE`](../../LICENSE).
