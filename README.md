# Distance Measure for Rhino

Measure the **shortest and longest distance** between objects in Rhino 8 / 9 – between groups of objects,
from points picked on them, along the X / Y / Z axis, along the camera view or a curve, plus two rulers.

**Version 1.2** · free · © Peter Mašek · [web page](https://www.petermasek.com/distancemeasure.html) · [slovenská verzia ↓](#slovensky)

<img src="docs/window.webp" width="380" alt="The Distance Measure window">

## What it can do

- All kinds of geometry – breps (solids, surfaces, polysurfaces), extrusions, SubD, meshes, curves, points and blocks (nested too)
- Shortest and longest distance between two **groups** of objects, or from a **point** clicked on an object
- Measuring along the **X / Y / Z axis**, along the **camera view** or along a **curve** – where the objects overlap
- **Points on a curve** – distance of a curve from a solid at any number of points, with projection too
- **Surface colouring** with Min / Max sliders and **distance curves** on the boundary
- **Camera ruler** – the distance as you see it in the view, glued to the screen until the command ends
- **3D ruler** – point on an object to a point on another object, with baking to the scene
- Automatic recompute after moving an object, baking results to the scene

| | |
|---|---|
| <img src="docs/min-max.webp" alt="Shortest and longest distance"> | <img src="docs/ruler-3d.webp" alt="3D ruler"> |
| <img src="docs/camera-ruler.webp" alt="Camera ruler"> | <img src="docs/surface-colouring.webp" alt="Surface colouring"> |

## Install

**Package Manager (easiest):** in Rhino run `PackageManager`, search for **DistanceMeasure**, install, restart Rhino.
Commands: `DistanceMeasure`, `CameraRuler`, `Ruler3D`.

**From this repository / the release ZIP:** download the `en` folder (or the ZIP from
[Releases](../../releases)), then in Rhino run `RunPythonScript` and pick `Install.py`.
The full guide is in [`en/Guide.pdf`](en/Guide.pdf).

Requirements: Rhino 8 or 9 (Python 3). Tested on macOS; Windows should work but has not been tested yet.

## Repository layout

- `en/` – English plugin, ruler launchers, installer, guide
- `sk/` – Slovak plugin (*Meranie vzdialenosti*), installer, guide (*Návod*)
- `tools/` – `preloz_plugin.py` generates the English plugin from the Slovak one; `priprav_yak.py` prepares the Package Manager build
- `docs/` – pictures

## License

All rights reserved – see [LICENSE](LICENSE). You may use the plugin for your own work;
redistributing or modifying the code needs the author's permission.

---

<a id="slovensky"></a>
## Slovensky – Meranie vzdialenosti

Plugin pre Rhino 8 / 9 na meranie **najkratšej a najdlhšej vzdialenosti** medzi objektmi, s pravítkom na kameru
a pravítkom 3D. Slovenská verzia je v priečinku [`sk/`](sk/): v Rhine spusti `RunPythonScript` a vyber
`Nainstaluj.py`. Príkazy: `Vzdialenost`, `Pravitko`, `Pravitko3D`. Návod: [`sk/Navod.pdf`](sk/Navod.pdf).
Viac na [webe](https://www.petermasek.com/meranievzdialenosti.html).
