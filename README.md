# LP Harmony Scripts

Personal tools for Toon Boom Harmony: JavaScript and Python scripts, toolbars, menus, and future compiled plugins.

The repository includes tools I choose to share publicly. Some tools are lightweight scripts; others will be distributed as compiled Harmony plugins so artists do not need to install Python or additional libraries. Every tool includes its own installation instructions and required files.

## Tools

| Tool | What it does |
| --- | --- |
| [**Customize Toolbars**](customize-toolbars/) | Build Harmony toolbars from your scripts — buttons, shortcuts and an optional menu — in a small desktop app, without writing `configure.js`. [Documentation page](https://naililian.github.io/LP_Harmony_Scripts-JS-PY/customize-toolbars.html). |
| [**LP_add_deformer_point**](scripts/LP_add_deformer_point/) | Insert a new point into an existing Harmony deformation curve at the exact midpoint of a segment, without the curve's shape shifting. [Documentation page](https://naililian.github.io/LP_Harmony_Scripts-JS-PY/add-deformer-point.html). |
| [**LP_backdrop_tool**](scripts/LP_backdrop_tool/) | Rename, recolor, or create backdrops from one dialog, with a shared colour picker. [Documentation page](https://naililian.github.io/LP_Harmony_Scripts-JS-PY/backdrop-tool.html). |
| [**LP_delete_deformer_points**](scripts/LP_delete_deformer_points/) | Delete points from a Harmony deformation curve; the chain is reconnected and the curve refitted. [Documentation page](https://naililian.github.io/LP_Harmony_Scripts-JS-PY/delete-deformer-points.html). |
| [**LP_exactDrawingTransform**](scripts/LP_exactDrawingTransform/) | Move, scale, rotate or skew selected vector strokes by an exact amount, without touching the READ node's attributes. [Documentation page](https://naililian.github.io/LP_Harmony_Scripts-JS-PY/exact-drawing-transform.html). |
| [**LP_exposeAllSubstitutions**](scripts/LP_exposeAllSubstitutions/) | Expose every drawing substitution of the selected READ node(s) in sequence on the timeline. [Documentation page](https://naililian.github.io/LP_Harmony_Scripts-JS-PY/expose-all-substitutions.html). |
| [**LP_line_thickness**](scripts/LP_line_thickness/) | Animate or set a static line thickness on selected READ nodes from one dialog. [Documentation page](https://naililian.github.io/LP_Harmony_Scripts-JS-PY/line-thickness.html). |

## Documentation

The visual documentation lives in [`docs/`](docs/) and at
<https://naililian.github.io/LP_Harmony_Scripts-JS-PY/>. It explains installation,
toolbar use, and each public tool with screenshots.

## Repository structure

```text
customize-toolbars/   The Customize Toolbars builder (desktop app + engine)
scripts/              Public JavaScript and Python scripts, one folder per tool
scripts/_shared/      Python modules shared by more than one tool (e.g. the colour picker)
plugins/              Compiled Harmony plugins and their installers
resources/            Public icons, example files, and media
docs/                 Documentation website
```

## Installation

Always use the installer or installation instructions supplied with each tool, toolbar, menu, or plugin.

## License

MIT — see [`LICENSE`](LICENSE). The conditions of use for each tool are also noted on its own page.
