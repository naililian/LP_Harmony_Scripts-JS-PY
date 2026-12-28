# LP_delete_deformer_points

Delete points from an existing Toon Boom Harmony deformation curve — the
chain is reconnected and the remaining curve refitted for you.

![Deleting points from a deformer curve](../../docs/assets/delete-deformer-points.gif)

- **Documentation page:** <https://naililian.github.io/LP_Harmony_Scripts-JS-PY/delete-deformer-points.html>

## Requirements

- Toon Boom Harmony **Premium** (the Deformation toolset is not available in Advanced)
- Harmony's Python scripting support (no extra packages needed)
- A deformation chain that already exists (built by hand, or by another tool)

## What it does

Select one or more `CurveModule` points on a deformer curve and run the
script: each selected point is deleted, the node before it is reconnected
to the node after it, and the handles of the next remaining point are
recalculated so the new, longer segment follows the original curve as
closely as a single Bezier segment can. Neighbouring points can be deleted
together, and closed curves stay closed.

Run it on the rig's setup pose, before animating: handles are refitted at
the current frame only.

## Install

1. Copy `LP_delete_deformer_points.js` and `LP_delete_deformer_points.py`
   into the same Harmony scripts folder — either your global custom scripts
   location, or the per-user folder
   (`%APPDATA%\Toon Boom Animation\<edition>\<NNNN>-scripts` on Windows).
2. Add `LP_delete_deformer_points` to a toolbar or menu (Harmony's Script
   Manager view, or the [Customize Toolbars](../../customize-toolbars/) tool
   in this repository).

## License

MIT — see the repository [`LICENSE`](../../LICENSE).
