# GNM-Maya

Generate [Google GNM](https://github.com/google/GNM) parametric human **head**
meshes directly inside Autodesk Maya.

GNM ("Generative aNthropometric Model") is a 3D Morphable Model: a neutral
template plus linear identity (253-dim) and expression (383-dim) bases and a
4-joint pose (neck, head, left/right eye), over a fixed 17,821-vertex /
**17,662-quad** topology with UVs and 6 anatomical parts (skin, left/right eye,
upper/lower teeth+gums, tongue).

The Maya mesh is built as **quads** (not triangulated), carries the model's
**UVs**, and gets **per-part materials** (skin/eyes/teeth/tongue) so it renders
correctly out of the box. A tabbed panel gives live **Identity / Expression /
Pose / Translation** sliders.

## How it's contained

The GNM model needs numpy + the 51 MB `.npz` basis, which don't belong inside
`mayapy`. So this module ships a **self-contained portable Python runtime** and
runs the model there. Maya only reads tiny binary mesh files with a
**pure-Python** reader (no numpy in Maya) and builds the mesh natively with
OpenMaya 2.

For interactive sliders, a **persistent worker** (`external/server.py`) keeps
the model resident so each edit resolves in ~15 ms (vs ~0.5 s if the model
reloaded per change); Maya updates only the vertex positions (topology is
fixed). `external/generate.py` remains for one-shot/batch use.

The bundled interpreter (`runtime/`) is **Maya-version agnostic** (2022–2027+)
with no ABI concerns:

- **Windows** — a portable embeddable CPython: self-contained and relocatable,
  runs **with no Python install** on the machine.
- **Linux/macOS** — a portable, relocatable CPython
  ([python-build-standalone](https://github.com/astral-sh/python-build-standalone),
  the build `uv` uses), also with **no Python install** needed. If that download
  fails, a venv is built from a local Python 3.12+ instead.

The runtime is Python **3.12** (google/GNM needs 3.12+). An older runtime from
a previous gnm-maya version is detected and rebuilt the next time you open the
panel.

```
drag_and_drop_install.py    <- drag into Maya to install (at the repo top)
GNM.mod                     <- module descriptor (copy this into modules/)
gnm-maya/                   <- the Maya module (docs included)
  README.md / NOTICE.md     <- this documentation
  docs/shapes/              <- shape gallery images (~1300 renders, included)
  scripts/
    userSetup.py            <- adds the "GNM" menu on launch
    gnm_maya/               <- Maya-side package (pure python, Qt-optional)
      ui/_icons/            <- Material-style SVG icons (UI/shelf/menu)
  external/
    server.py / generate.py <- run inside the downloaded runtime
    gnm_repo/                <- google/GNM code (downloaded on first run)
    gnm_weights/             <- GNM v4 model files (downloaded on first run)
  runtime/                  <- module's own Python (set up on first run)
  build_module.py           <- dev: rebuilds runtime/ without the dialog
```

## Install (Windows / Linux / macOS)

**Easiest — drag and drop:**

1. Download this repo (Code ▸ Download ZIP) and extract it anywhere.
2. Drag `drag_and_drop_install.py` (at the top of the extracted folder) from
   your file browser into a running Maya viewport.

It **copies the module into `~/Documents/maya/modules/gnm-maya`** and registers
it — so afterwards you can **delete the downloaded zip and the extracted
folder**. It then adds the **GNM** menu + shelf button and runs the
**first-run setup**: the repo ships code + compact preview images only, so the
Python runtime (Windows: ~70 MB portable download; Linux/macOS: a venv built
from your `python3`), Google's GNM code (~50 MB, from GitHub) and the **GNM v4**
model (~90 MB, from Hugging Face) are set up once inside the installed module,
and the full-quality shape images are rendered locally (~5 min, one time).
After that everything runs offline. (**From Photo / From Video** add an
optional ~255 MB download on first use: Google's face tracker and the packages
it needs.)

**Manual alternative — copy into your modules folder:** copy both `GNM.mod` and
the `gnm-maya/` folder into `~/Documents/maya/modules/` (Windows:
`C:\Users\<you>\Documents\maya\modules\`), then restart Maya; opening the
panel offers the same first-run setup.

Per-platform notes:

- **Windows / macOS / Linux** — nothing else needed; the runtime is fully
  self-contained (Apple Silicon and Intel Macs, x86_64/aarch64 Linux).
- Fallback only (offline or blocked download): a local Python 3.12+ is used to
  build a venv — python.org, Homebrew, or Maya's own `mayapy` if it is 3.12+.
  On Debian/Ubuntu that needs `python3-venv`.
- From Photo / From Video were validated on Windows; on Linux/macOS the same
  pip install is attempted and any failure is reported in a dialog —
  everything else works without it.

> Dev rebuild of the runtime without the dialog: `python gnm-maya/build_module.py`
> (Windows) or `python3 gnm-maya/build_module.py` (Linux/macOS)

## Use

- **GNM ▸ GNM Head Panel…** — opens *GNM Head*, docked to the Maya main
  window, with five tabs built from Maya-style collapsible frames:
  - **Create** — *Sample*: identity by **Gender × Ethnicity** (with a
    **Strength** dial), **20 named expressions**, a **Describe** field
    ("a very happy asian woman, winking left") and **From Photo…**.
    *Blend* (collapsed): morph between two classes with a Mix slider.
    *Areas*: everything that randomizes only what you check —
    **Regions** (the model's own basis groups: exact coefficient masks),
    **Zones** (Nose / Mouth / Jaw / Brows / Eyes / Ears / Back head —
    geometric masks; the change stays exactly inside the mask), and your own
    **Painted** maps (below). **Randomize Identity / Expression** re-roll
    just the checked areas, **Variants…** shows a 3×3 contact sheet to pick
    from, **Reset** returns them to neutral, **Show** spotlights the mask on
    the head as a texture.
  - **Identity / Expression** — per-mode sliders grouped by body part (with
    the shape thumbnails; double-click a slider to reset it, **Show all N**
    to expand past the first 12 modes).
  - **Pose** — neck / head / eye rotations and the global translation.
  - **Animate** — *Bake Rig* (face shapes: 20 expressions, **ARKit 52** or
    **OpenXR 68**; **Visemes**; N basis modes per region), *From Video* (a
    filmed face → keyed rig), *Lip Sync* (audio → mouth keys), *Idle motion*
    (blinks + head sway) and *Export* (FBX, static copy).

  Around the tabs: **Symmetry (L/R)**, **Texture** (bundled edgeflow map or
  your own PNG), thumbnail size, **ⓘ** help; bottom row: the **◀ ▶ history
  ladder** (steps through the last 25 looks), **Landmarks** / **Live
  Sculpt** toggles, **Display** (show/hide eyes, teeth, tongue) and
  **Reset**. Re-opening the panel adopts an existing/selected head.
- **Painted zone maps** — author your own masks (forehead, cheeks, whatever
  you need) with Maya's normal selection tools: *Areas ▸ Painted… ▸ New map…*
  names it, then select vertices or faces on the head (**soft selection** gives
  a falloff, **symmetry** mirrors it) and *Add selection to ▸ name* /
  *Remove selection from ▸ name*. Maps are float32 files in
  `~/Documents/maya/gnm_zones` (they persist across scenes and heads), show up
  as checkboxes next to the built-in zones and behave exactly like them: the
  random change is multiplied by your map, so **only what you painted moves**
  — exactly: a hard-edged map gives a hard edge, a soft-selection map a soft
  one, and unpainted vertices don't move at all.
  **Show** spotlights any combination on the head as a UV texture on a
  temporary material. A vertex-colour *Brush* mode is kept under the same
  menu for those who prefer painting strokes — heads are shaded with Maya's
  native `standardSurface` (Arnold renders it natively) precisely so that
  Maya's vertex-colour tools work on them; `aiStandardSurface` blocks them.
- **Bake Rig** (Animate tab) — converts the current head into a
  **self-sufficient rigged asset**: a blendShape with the chosen **face
  shapes** and/or the **first N basis modes of each region** as keyframable
  sliders, plus a neck → head → eyes joint chain skinned with GNM's own
  weights. Face shapes are one of: the **20 named expressions**; **ARKit 52**,
  the full Live Link Face set (eyeBlinkLeft, jawOpen, mouthSmileLeft/Right,
  …), each built from GNM v4's own artist-made shapes for that facial action,
  with the eyeLook shapes also turning the eyeball; or **OpenXR 68**, GNM v4's
  native set (the one *From Video* keys).
  **Visemes** adds seven mouth-shape targets (viseme_B…H) for lip-sync. The
  result needs no GNM runtime and exports to FBX.
- **From Video…** (Animate tab) — pick a video of a face, a start and a length
  in seconds: Google's GNM tracker follows the face (about 2 s per video frame
  on CPU; Esc cancels), then a rig with the OpenXR 68 shapes is baked and its
  face shapes, neck, head and eyes are keyed at the current frame, resampled
  to the scene's frame rate. The rig gets the face of the person in the video,
  or keeps the current head's with **Keep this head's face**. A camera
  matching the video is added (`<rig>_camera`). The weights are cleaned up
  with Google's own postprocessors (smoothing, winks, jaw opening for the
  tongue). **Track tongue** also follows the tongue: the fit then
  starts from the guess of Google's mesh regressor (GMR) instead of from a
  neutral face, which is what Google's own examples do and what finds a
  tongue that is sticking out. It is off by default because that model is a
  one-time 1.9 GB download (asked for the first time); it adds a few seconds
  per fit.
- **Lip Sync** (Animate tab) — pick a dialogue **.wav/.ogg** (and optionally
  its text), select the baked rig, **Generate Keys**: the audio is analysed
  with **Rhubarb Lip Sync** (MIT; ~85 MB, downloaded into the module folder on
  first use), the rig's viseme targets are keyed cue by cue, and the clip is
  dropped onto the time slider. **Idle motion** adds random blinks and a gentle
  head sway over the playback range.
- **From Photo…** (Create tab) — rebuilds the person in a photo with the
  tracker Google released with **GNM v4**: 729 dense face landmarks, then
  Google's optimizer fits identity, expression and camera to them (about half
  a minute on CPU; Esc cancels). Select **several photos of the same person**
  for a better likeness. **With expression** also copies the face they are
  making. Everything runs on your computer; the first use offers a one-click
  ~255 MB install into the module (JAX, LiteRT, OpenCV and the detector).
  **Track tongue** also follows the tongue: the fit then
  starts from the guess of Google's mesh regressor (GMR) instead of from a
  neutral face, which is what Google's own examples do and what finds a
  tongue that is sticking out. It is off by default because that model is a
  one-time 1.9 GB download (asked for the first time); it adds a few seconds
  per fit.
- **UV sets** — every head carries two: the classic layout (current; what the
  bundled texture uses, all parts sharing the 0–1 square) and **`udim`**, new
  in GNM v4, with one UDIM tile per part for painting without overlaps.
- **GNM ▸ Presets…** — save/load/delete named heads (JSON + viewport
  thumbnail). The **Folder…** button picks where presets are stored
  (default `~/Documents/maya/gnm_presets`; remembered across sessions).
- **GNM ▸ Generate Crowd…** — N varied heads laid out in a grid (optional
  random expressions, optional per-head rig bake).
- **GNM ▸ Export Selected Rig (FBX)** — pick the destination in a save
  dialog (folder remembered; default `~/Documents/maya/gnm_exports`), with
  fbxmaya settings for blendshapes + skins.
- **GNM ▸ Landmarks: Create / Update / Fit Head to Locators** — GNM's 68
  facial landmarks as locators. Drag them (optionally with the L/R mirror
  toggle) and **Fit Head to Locators** ridge-solves the identity so the head
  reshapes to match — the landmarks are a sculpting skeleton. The solve is
  anchored to the *current* identity, so the sampled gender/ethnicity and
  likeness survive: only what the locators ask for changes. **Toggle Live
  Fit (drag-to-sculpt)** re-runs the solve automatically every time a locator
  drag ends, so the head follows your hands.
- **Describe** (Semantic tab) — type "a very happy asian woman, winking left"
  and Apply. Local synonym lexicon (instant, offline); if a local **Ollama**
  server is running it is used automatically for free-form phrasing.
- **GNM ▸ Shape Gallery** — **min/max renders of every UI slider shape** plus
  the 20 semantic expressions (1293 images covering ALL 636 modes). Two forms:
  a local page (`docs/shapes/index.html`, opened by the menu item) and
  GitHub-browsable markdown ([`docs/shapes/README.md`](docs/shapes/README.md)
  with one page per region). The repo ships a **compact 96px** set to stay
  light; on first panel open the module **re-renders the full-quality 192px
  set locally** (~5 min, one time), and re-renders again automatically after a
  GNM model update (new/changed shapes). Occluded groups (tongue, teeth,
  pupils) render an isolated zoom of that part so their change is actually
  visible. The same images appear on the sliders and in tooltips; pick their
  size with the panel's image-size dropdown (No images / Small / Medium /
  Large / Huge). Manual regen:
  `runtime\python.exe external\gen_gallery.py --out docs\shapes`.
- **GNM ▸ Quick: Random Head** / **Template Head** — one-click.
- **GNM ▸ Add Shelf Button** — drops a **GNM** button on the active shelf that
  opens the panel. The drag-and-drop installer also adds this automatically.
- **GNM ▸ Licenses…** — view this module's license and every bundled/vendored
  license (GNM, CPython, numpy, …).

To add a shelf button from script (targets the active shelf):

```python
import gnm_maya; gnm_maya.add_shelf_button()
```

Actions are logged to the Script Editor via the `gnm_maya` logger.

## Architecture

The Maya-side package (`scripts/gnm_maya/`) is organized in MVC-style layers,
top-down (each layer only reaches downward; Maya code uses the
`from maya import cmds as mc` convention throughout):

```
gnm_maya/
  __init__.py     public facade: generate_head(), show_ui(), check_updates()…
  ui/             VIEW + CONTROLLER (Qt): panel, widgets, tools (dialogs),
                  progress, shelf, licenses
  scene/          VIEW (Maya scene): build (mesh), material, rig, landmarks,
                  crowd, export_fbx, presets
  core/           MODEL: head (GnmHead coefficient state), worker (resident
                  model subprocess), meshio (pure-python readers), config,
                  settings
  services/       infrastructure: bootstrap (first-run downloads), updater
                  (GNM code), models (GNM v4 weights), prediction
                  (photo/video fit), tool_updater (this tool)
```

The heavy GNM model itself never runs in Maya: `core.worker` talks over
stdin/stdout to `external/server.py`, which runs inside the downloaded
portable runtime (`runtime/`) with numpy + the model weights. One deliberate
MVC exception, documented in `core/__init__.py`: `core.head` pushes evaluated
vertices into the scene via `scene.build` so all edit paths (sliders,
describe, fitting, self-heal) share a single update funnel.

### How the Identity / Expression sliders work (PCA-style basis)

GNM's Identity (253) and Expression (383) controls are a **statistical shape
basis, ordered by importance — like PCA components**, not hand-named blendshapes
such as "smile" or "jaw open":

- **Lower-numbered modes** (`m0`, `m1`, …) capture the largest, most meaningful
  variation in shape/expression.
- **Higher-numbered modes** are progressively finer, subtler adjustments.

The panel groups modes by region (e.g. `head`, `left_eye_region`) and shows the
first 12 per region to stay usable — 253 + 383 = 636 sliders would be
unmanageable. Each slider is labelled `m<local index>`; hover it to see its full
basis name (e.g. `head_017`). Use **Show all N** on a group to reveal the rest.

Every mode is fully drivable from script by its global index regardless of what
the panel shows:

```python
head.set_expression(97, 2.0)   # 98th expression mode
head.set_identity(200, -1.5)   # a fine teeth-region identity mode
```

The **ⓘ** button in the panel shows this same explanation.

From script:

```python
import gnm_maya
panel = gnm_maya.show_ui()                 # tabbed slider panel

head = gnm_maya.generate_template()        # a live GnmHead controller
head.set_identity(0, 2.0)                  # drive coefficient i0
head.set_expression(5, 3.0)                # drive expression 5
head.set_rotation(2, 1, 0.3)              # left_eye, ry (gaze)
head.randomize_identity(scale=1.0)
head.reset_all()
```

Because topology is fixed, edits only push new vertex positions into the
existing mesh (fast) — and the same property makes the output a natural fit for
Maya **blendshape** rigs.

## Test

**Headless core** (no GUI — builds a head, checks quads/UVs/materials/deform):

```
mayapy -c "import sys; sys.path.insert(0, r'<...>/gnm-maya/scripts'); \
           from gnm_maya import smoke_test; smoke_test.run()"
```

**GUI panel** (run inside a running Maya session — Qt needs the full app). In
the Script Editor's **Python** tab:

```python
exec(open(r"<...>/gnm-maya/tests/gui_smoke_test.py").read())
```

It opens the panel, drives sliders/randomize/reset/symmetry/show-all/licenses,
prints PASS/FAIL for each, and leaves the panel open for hand inspection.

## Updating

Two separate update checks (both also run quietly when the panel opens, and
only speak up when something newer exists):

- **GNM ▸ Check for GNM Model Updates** — Google's code at
  `external/gnm_repo` (a fresh install gets the commit this version was tested
  with; this offers whatever is newer). It downloads that exact commit,
  checks that the model still loads with it, and **puts the previous copy
  back if it does not**. The model files themselves are pinned by checksum in
  `external/gnm_weights`, so heads, presets and the shape gallery never
  change under you. You're offered **Restart Maya** and **Run GUI Test**
  afterwards.
- **GNM ▸ Check for gnm-maya Tool Updates** — this tool itself
  (`enriquevelmai/gnm-maya`). Downloads the repo and syncs the code/docs onto
  your install, never touching the downloaded runtime or model. Because the
  tool's code is already loaded in the running Maya, a **restart is required**
  for a tool update to take effect.

  Tool updates follow one of two channels (pick via **Change Channel...** in
  the update dialog; saved in `TOOL_VERSION.json`):

  - **Releases** (default) — stable, tagged
    [GitHub Releases](https://github.com/enriquevelmai/gnm-maya/releases)
    only (e.g. `v1.0.0`).
  - **Dev** — the tip of the `master` branch by commit id: fixes arrive as
    soon as they are pushed, before they are packaged in a release.

## How masked randomization stays exact

GNM's identity/expression bases are global — no combination of coefficients
moves *only* the nose. So a masked randomize does two things: a ridge solve
finds the closest in-model coefficients whose change lives in the mask, and
the difference between that and the exact masked target is stored on the head
as a per-vertex **sculpt layer** (bind-pose residual, applied by the worker
before pose skinning, persisted on the mesh, carried into presets, history,
variants and baked rigs). Coefficients stay editable with the sliders;
unmasked vertices stay bit-for-bit where they were. Any whole-head operation
(Sample, an unmasked Randomize, Describe, Blend, a photo/landmark fit, Reset)
drops the layer — masked edits live on top of a face, not across faces.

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
`external/gnm_repo/LICENSE`; the model files (GNM v4 head, landmark detector,
expression mapper) are downloaded from Google's Hugging Face repositories
under the same license.
The bundled CPython runtime (PSF) and its packages (numpy/etils/absl-py/…)
retain their own licenses — see `NOTICE.md` and the in-app **GNM ▸ Licenses…**
viewer.
