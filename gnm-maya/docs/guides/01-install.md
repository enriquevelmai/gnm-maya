# 1. Install

Works with Maya 2022–2027 on Windows, Linux and macOS. You need an internet
connection the first time; after that everything runs offline.

## Install by drag and drop

1. On the GitHub page click **Code ▸ Download ZIP** and extract it anywhere.
2. Start Maya.
3. Drag `drag_and_drop_install.py` (at the top of the extracted folder) from
   your file browser into the Maya viewport.
4. A **GNM first-run setup** dialog lists what will be downloaded. Click
   **Download** and wait for "Setup complete — GNM is ready."
5. Click **OK** on the **GNM installed** dialog.

The installer copies the module into your Maya `modules` folder, so you can
now delete the ZIP and the extracted folder.

If a GNM install already exists, the installer asks before it replaces the
code and docs. Click **Replace**; the downloaded runtime and model data are
kept.

## What the first run downloads

The repo ships code and small preview images only. The rest is set up once,
inside the installed module:

| What | Size | From |
| --- | --- | --- |
| Python 3.12 runtime (the module's own, no Python install needed) | ~70 MB | python.org (Windows), python-build-standalone (Linux/macOS) |
| Google's GNM code | ~50 MB | GitHub `google/GNM` |
| GNM v4 head model | ~87 MB | Hugging Face `google/gnm-v4` |
| Shape images for the sliders | rendered locally, ~5 min | — |

Asked for later, only when you first use the feature:

| Feature | Size |
| --- | --- |
| **Body** (GNM Body model) | ~79 MB (plus ~50 MB of newer Google code on installs made before 2.0) |
| **From Photo…** / **From Video…** (face tracker and its packages) | ~255 MB |
| **Track tongue** (Google's large face model) | 1.9 GB |
| **Lip Sync** (Rhubarb Lip Sync) | ~85 MB |

Model downloads resume after a dropped connection and are checked against a
checksum.

## Where things are stored

| Path | What |
| --- | --- |
| `~/Documents/maya/modules/gnm-maya/` | The module: code, docs, and everything downloaded |
| `~/Documents/maya/modules/GNM.mod` | Tells Maya to load the module |
| `…/gnm-maya/runtime/` | The module's Python |
| `…/gnm-maya/external/gnm_repo/` | Google's GNM code |
| `…/gnm-maya/external/gnm_weights/` | Model files |
| `…/gnm-maya/docs/shapes/` | Shape images |
| `~/Documents/maya/gnm_presets/` | Your presets (the folder can be changed) |
| `~/Documents/maya/gnm_zones/` | Your painted maps (body maps in `gnm_zones/body/`) |
| `~/Documents/maya/gnm_exports/` | Default FBX export folder |

On Windows `~/Documents/maya` is `C:\Users\<you>\Documents\maya`. Nothing is
installed outside these folders.

## Install by hand (alternative)

1. Copy `GNM.mod` and the `gnm-maya/` folder into
   `~/Documents/maya/modules/`.
2. Restart Maya.
3. Open **GNM ▸ GNM Panel...**. It offers the same first-run setup.

## Uninstall

1. Close Maya.
2. Delete `~/Documents/maya/modules/gnm-maya/` and
   `~/Documents/maya/modules/GNM.mod`.
3. Optional: delete `gnm_presets`, `gnm_zones` and `gnm_exports` in
   `~/Documents/maya/` if you do not want to keep your presets, painted maps
   and exports.
4. Start Maya and remove the **GNM** shelf button (right-click it ▸
   **Delete**).

## What you get

- A **GNM** menu in Maya's main menu bar and a **GNM** button on the active
  shelf. Both load again on every Maya start.
- A self-contained install: the module's own Python, Google's code and the
  model, all in one folder.

## If something goes wrong

- **"Could not find the gnm-maya module next to this installer."** Keep
  `drag_and_drop_install.py` in the extracted folder, beside `gnm-maya/`.
- **"Installed, but live-load failed"**: restart Maya.
- **You clicked Cancel in the setup**: open **GNM ▸ GNM Panel...**; the
  setup is offered again.
- **You clicked Later for the shape images**: the panel works with the small
  images. Render the full set any time from
  **GNM ▸ Shape Gallery (min/max images)** ▸ **Render now**.
- **"Setup failed"**: the dialog shows the reason and the Script Editor has
  the details. Check the connection and open the panel again; finished steps
  are not repeated.
- **Linux/macOS, portable Python download blocked**: the setup falls back to
  a Python 3.12+ found on the machine (python.org, Homebrew, or Maya's own
  `mayapy` if it is 3.12+). On Debian/Ubuntu install `python3-venv` first.
- **"Could not remove the old Python runtime"**: close Maya, delete the
  `runtime` folder named in the message, start Maya again.

More in [Updating and troubleshooting](06-updating-and-troubleshooting.md).

Next: [Your first head](02-your-first-head.md).
