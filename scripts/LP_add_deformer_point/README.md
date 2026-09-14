# LP_add_deformer_point

Insert a new point into an existing Toon Boom Harmony deformation curve —
without the shape shifting.

![Adding a point to a deformer curve](../../docs/assets/add-deformer-point.gif)

- **Documentation page:** <https://naililian.github.io/LP_Harmony_Scripts-JS-PY/add-deformer-point.html>

## Requirements

- Toon Boom Harmony **Premium** (the Deformation toolset is not available in Advanced)
- A deformation chain that already exists (built by hand, or by another tool)

## What it does

Select one or more `CurveModule` points on a deformer curve and run the
script: a new point is inserted exactly at the midpoint of the segment
ending at each selected point, using an exact cubic Bezier subdivision
(De Casteljau) so the curve keeps its original shape — the same guarantee
you get when inserting a point on a vector line.

## Install

1. Copy `LP_add_deformer_point.js` into a Harmony scripts folder — either
   your global custom scripts location, or the per-user folder
   (`%APPDATA%\Toon Boom Animation\<edition>\<NNNN>-scripts` on Windows).
2. Add it to a toolbar or menu (Harmony's Script Manager view, or the
   [Customize Toolbars](../../customize-toolbars/) tool in this repository).

## License

MIT — see the repository [`LICENSE`](../../LICENSE).
