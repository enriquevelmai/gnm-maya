# GNM-Maya

[Google GNM](https://github.com/google/GNM) parametric humans inside
Autodesk Maya: the **GNM Head** and the
[**GNM Body**](https://google.github.io/GNM/body/) (preview: body, head and
hands in one mesh).

GNM ("Generative aNthropometric Model") is a 3D Morphable Model: a neutral
template plus linear identity and expression bases and a posable skeleton,
over a fixed quad topology. This module builds the model as a native Maya
mesh — **quads**, the model's **UVs** (a classic layout plus a `udim` set
with one tile per part) and **per-part materials** — and gives you a docked
panel with five tabs: **Create**, **Identity**, **Expression**, **Pose**,
**Animate**.

![A GNM Head face, the same face on a GNM Body, and the whole body](docs/img/face_on_body.png)

## Requirements

- Autodesk Maya 2022–2027, on Windows, Linux or macOS.
- Internet on the first run (about 210 MB; then everything works offline).
- No Python install: the module downloads its own Python 3.12.

## Guides

Step-by-step, one task each, in [`docs/guides/`](docs/guides/):

1. [Install](docs/guides/01-install.md)
2. [Your first head](docs/guides/02-your-first-head.md)
3. [Your first body](docs/guides/03-your-first-body.md)
4. [From photo and video](docs/guides/04-from-photo-and-video.md)
5. [Rig and export](docs/guides/05-rig-and-export.md)
6. [Updating and troubleshooting](docs/guides/06-updating-and-troubleshooting.md)
7. [Scripting](docs/guides/07-scripting.md)

What every slider does: the [shape gallery](docs/shapes/README.md)
(**GNM ▸ Shape Gallery (min/max images)** opens the local copy).

## Head and Body

| | GNM Head | GNM Body (preview) |
| --- | --- | --- |
| Mesh | 17,821 vertices, 17,662 quads | 37,105 vertices, 37,000 quads |
| Joints | 4: neck, head, left/right eye | 64 |
| Identity | 253 modes | skeleton (bone lengths) 61, body 100, face 100, teeth 80, hands 8, eyes 3 |
| Expression | 383 modes | the same 383 |
| Sample Identity, Describe, Blend | whole head | face only |
| From Photo… | whole head | face only |
| Regions, Zones, Landmarks, Live Sculpt | yes | yes, on the head |
| Painted maps, presets | yes | yes, kept separately from the head's |
| Bake Rig | 4 joints | 88 skinning joints (64 + limb twists) |
| Face shapes: 20 named / ARKit 52 / OpenXR 68, visemes | yes | yes |
| From Video… | face, neck, head, eyes, matching camera | face, neck, head, eyes; the body stays put, no camera |
| Lip Sync, Idle motion, FBX export | yes | yes |
| Extra download | — | ~79 MB, asked for once |

Limits of the body: it is a preview from Google with no pose-corrective
shapes yet; nothing tracks the body from a photo or video; there is no
gender/ethnicity sampler for the body shape; and it was smoke-tested on
Windows (Maya 2022–2027) only.

## How it's contained

The GNM model needs numpy and model files of 50–80 MB, which don't belong
inside `mayapy`. So the module downloads a **self-contained Python 3.12**
into `runtime/` and runs the model there. Maya only reads small binary mesh
files with a pure-Python reader (no numpy in Maya) and builds the mesh with
OpenMaya 2.

A **persistent worker** (`external/server.py`, one per model) keeps the
model loaded, so a slider edit resolves in milliseconds; Maya updates only
the vertex positions, since the topology is fixed. From Photo / From Video
run Google's fitting code as a separate process in the same runtime.

The runtime works with every Maya version (no ABI concerns): a portable
embeddable CPython on Windows, a relocatable CPython from
[python-build-standalone](https://github.com/astral-sh/python-build-standalone)
on Linux/macOS (a venv from a local Python 3.12+ is the fallback). A runtime
left by an older gnm-maya is rebuilt the next time the panel opens.

```
drag_and_drop_install.py    <- drag into Maya to install (at the repo top)
GNM.mod                     <- module descriptor
gnm-maya/                   <- the Maya module
  README.md / NOTICE.md
  docs/guides/              <- the guides
  docs/shapes/              <- shape gallery images
  scripts/userSetup.py      <- adds the "GNM" menu on launch
  scripts/gnm_maya/         <- Maya-side package (pure Python)
  external/*.py             <- model code, runs in the downloaded runtime
  external/gnm_repo/        <- google/GNM code (downloaded)
  external/gnm_weights/     <- GNM v4 model files (downloaded)
  runtime/                  <- the module's Python (downloaded)
  build_module.py           <- dev: rebuilds runtime/ without the dialog
```

## Architecture

`scripts/gnm_maya/` is layered; each layer only reaches downward:

```
gnm_maya/
  __init__.py   facade: generate_head(), generate_body(), show_ui()…
  ui/           Qt: panel, widgets, tools (dialogs), progress, shelf, licenses
  scene/        Maya scene: build (mesh), material, rig, animate, landmarks,
                zones, crowd, export_fbx, presets
  core/         head (GnmHead: coefficient state for a head or a body),
                worker (resident model process), meshio, config, settings
  services/     bootstrap (first-run downloads), models (model files),
                updater (GNM code), tool_updater (this tool), prediction
                (photo/video fit), rhubarb (lip sync)
```

One class, `GnmHead(kind="head" | "body")`, drives both models; what differs
between them is read from the model. One deliberate exception to the
layering, documented in `core/__init__.py`: `core.head` pushes evaluated
vertices into the scene through `scene.build`, so every edit path shares a
single update funnel.

**Sliders.** Identity and Expression are a statistical shape basis ordered
by importance, like PCA components — not hand-named blendshapes. `m0` is the
broadest change in its group; higher modes are finer. The panel shows the
first 12 per group (**Show all N** for the rest); every mode is reachable
from script by its global index. On a body, bone-length sliders are in
standard deviations.

**Exact masks.** GNM's bases are global: no combination of coefficients
moves only the nose. A masked randomize therefore solves for the closest
in-model coefficients and stores the remaining difference on the mesh as a
per-vertex **sculpt layer** (applied before skinning; carried into presets,
history, variants and baked rigs). Unmasked vertices stay exactly where they
were. A whole-face operation (Sample, an unmasked Randomize, Describe,
Blend, a photo fit, Reset) drops the layer.

**A face on a body.** GNM Head and GNM Body do not share identity numbers.
A sampled, described or photo-fitted GNM Head face is moved onto a body by
fitting the body's face, teeth and eye modes to it (about 3–6 mm mean
distance on their own) and keeping the rest in the same sculpt layer, so the
face matches and the neck still joins the body.

**Body rig.** 88 skinning joints: GNM's 64 plus limb twist joints driven by
plain Maya nodes; see [Rig and export](docs/guides/05-rig-and-export.md).

## Test

**Headless** (no GUI — head, masks, rig, panel, and the body when its model
is installed):

```
mayapy -c "import sys; sys.path.insert(0, r'<...>/gnm-maya/scripts'); \
           from gnm_maya import smoke_test; smoke_test.run_headless()"
```

**GUI panel**, inside a running Maya: **GNM ▸ Run GUI Test**, or in the
Script Editor's **Python** tab:

```python
exec(open(r"<...>/gnm-maya/tests/gui_smoke_test.py").read())
```

It opens the panel, drives sliders/randomize/reset/symmetry/show-all/licenses
and prints PASS/FAIL for each.

## Community & inspiration

GNM Head shipped in July 2026 and the community built around it fast. Ideas
adopted here, with thanks:

- [GNM Head Add-on for Blender](https://github.com/derQwertzus/GNM-Head-Add-on-for-Blender)
  (derQwertzus) — region-masked randomization with weight-painted masks,
  the viewport "spotlight" of a mask, and per-part visibility toggles.
- [GNM-Studio](https://github.com/Saganaki22/GNM-Studio) (Saganaki22) — ARKit
  52 morph targets for webcam/mocap workflows.
- [gnm-houdini](https://github.com/chordee/gnm-houdini) (chordee) — a
  "semantic strength" dial that scales a sampled identity.
- [projectdome](https://github.com/mainza-ai/projectdome) (mainza-ai) and
  [GNM-Bridge-for-3ds-Max](https://github.com/imanshirani/GNM-Bridge-for-3ds-Max)
  (Iman Shirani) — phoneme-driven lip-sync and idle blinks; here via
  [Rhubarb Lip Sync](https://github.com/DanielSWolf/rhubarb-lip-sync).
- [GNM Head Importer for Blender](https://nathandickson365.gumroad.com/l/GNMImporter)
  (Nathan Dickson) — the reference for a slider-first artist UI.

## Citation

If you use GNM (via this tool) in your work, please cite the GNM Ecosystem as
requested by its authors — see the
[Citation section of the upstream README](https://github.com/google/GNM#citation).
As of the vendored version, the official **GNM Head** BibTeX entry is marked
*"coming soon"* upstream; check there for the final entry. This Maya
integration is not affiliated with Google.

## Licensing

GNM is Apache-2.0 — its license ships with the downloaded repo at
`external/gnm_repo/LICENSE`; the model files (GNM v4 head and body, landmark
detector, expression mapper, mesh regressor) are downloaded from Google's
Hugging Face repositories under the same license.
The bundled CPython runtime (PSF) and its packages (numpy/etils/absl-py/…)
retain their own licenses — see `NOTICE.md` and the in-app **GNM ▸ Licenses…**
viewer.
