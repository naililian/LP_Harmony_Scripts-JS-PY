# LP_exactDrawingTransform

Apply an exact 2D transform (move / scale / rotate / skew) directly to
selected vector strokes — without touching the READ node's own attributes.

![Transforming a selected vector shape](../../docs/assets/exact-drawing-transform.gif)

- **Documentation page:** <https://naililian.github.io/LP_Harmony_Scripts-JS-PY/exact-drawing-transform.html>

## Requirements

- Toon Boom Harmony **Premium** — scanning READ nodes for a selection uses the node-selection scripting API, not available in Advanced
- Toon Boom Harmony 24+
- Vector artwork selected with the Select tool, in Camera or Drawing view

## What it does

Opens a small dialog (Move X/Y, Scale X/Y, Rotation Z, Skew X/Y) and applies
the transform to the selected strokes' actual point data, pivoting on the
centre of the selection. Supports "Apply to All Frames" (every drawing
substitution containing the selection), multiple READ nodes at once, and
"Apply to Line Art and Colour Art". Pencil centre-lines are transformed
without changing their line thickness. Values persist between runs.

## Install

1. Copy `LP_exactDrawingTransform.js` into a Harmony scripts folder —
   either your global custom scripts location, or the per-user folder
   (`%APPDATA%\Toon Boom Animation\<edition>\<NNNN>-scripts` on Windows).
2. Add it to a toolbar or menu (Harmony's Script Manager view, or the
   [Customize Toolbars](../../customize-toolbars/) tool in this repository).

## License

MIT — see the repository [`LICENSE`](../../LICENSE).
