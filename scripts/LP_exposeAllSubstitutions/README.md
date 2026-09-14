# LP_exposeAllSubstitutions

Expose every drawing substitution of the selected READ node(s) one after
another on the timeline, starting from the current frame — instead of
setting each one by hand.

![Exposing every substitution of a drawing element in sequence](../../docs/assets/expose-all-substitutions.gif)

- **Documentation page:** <https://naililian.github.io/LP_Harmony_Scripts-JS-PY/expose-all-substitutions.html>

## Requirements

- Toon Boom Harmony **Premium** — reading the selected nodes uses the node-selection scripting API, not available in Advanced
- One or more READ (drawing) nodes selected

## What it does

Assigns each drawing in the element to a consecutive frame, starting at the
playhead, so every substitution becomes visible and reachable on the
timeline without opening the Drawing Substitutions view and exposing them
one by one. Non-READ selections are skipped and logged. The whole operation
runs in a single undo step.

## Install

1. Copy `LP_exposeAllSubstitutions.js` into a Harmony scripts folder —
   either your global custom scripts location, or the per-user folder
   (`%APPDATA%\Toon Boom Animation\<edition>\<NNNN>-scripts` on Windows).
2. Add it to a toolbar or menu (Harmony's Script Manager view, or the
   [Customize Toolbars](../../customize-toolbars/) tool in this repository).

## License

MIT — see the repository [`LICENSE`](../../LICENSE).
