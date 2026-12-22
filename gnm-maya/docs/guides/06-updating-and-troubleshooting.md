# 6. Updating and troubleshooting

There are two separate things to update: this tool, and Google's GNM code.
Both are checked quietly each time the panel opens; a dialog appears only
when something newer exists. Click **Skip** to decide later.

## Update the tool

1. Click **GNM ▸ Check for gnm-maya Tool Updates...**.
2. If a newer version exists, click **Download**.
3. When "gnm-maya updated" appears, click **Continue**, then close and
   reopen the GNM panel. Restarting Maya is optional (**Restart Maya**).

The update replaces the tool's code and docs. It never touches the
downloaded runtime, Google's code, the model files, or your locally
rendered shape images.

**Channels.** Click **Change Channel...** in the update dialog:

- **Releases (stable)** — the default: tagged
  [GitHub Releases](https://github.com/enriquevelmai/gnm-maya/releases)
  only.
- **Dev (latest commits)** — the tip of the `master` branch, before it is
  packaged in a release.

The same dialog shows the installed version and channel.

## Update Google's GNM code

1. Click **GNM ▸ Check for GNM Model Updates...**.
2. If a newer commit exists, click **Download** (~50 MB).
3. Afterwards choose **Run GUI Test** (recommended), **Restart Maya** or
   **Done**.

A fresh install gets the commit this version of the tool was tested with;
this menu item offers whatever is newer. Only Google's *code* is updated.
The model files are pinned by checksum, so your heads, bodies, presets and
shape images do not change under you.

## Roll back

- **Google's code** rolls back by itself: after the download the tool
  checks that the model still loads, and puts the previous copy back if it
  does not. You see "Update failed" and keep working.
- To return to the tested commit by hand, run in the Script Editor (Python):

  ```python
  from gnm_maya.services import updater
  updater.download_and_install(commit=updater.TESTED)
  ```

- **The tool**: download the ZIP of the release you want from the
  [Releases page](https://github.com/enriquevelmai/gnm-maya/releases),
  drag its `drag_and_drop_install.py` into Maya and click **Replace**.
  Downloaded data is kept. Then click **Skip** when the update is offered.

## Run the tests

**In Maya:** click **GNM ▸ Run GUI Test**. It opens the panel, drives it,
prints `[PASS]` / `[FAIL]` lines and a total in the Script Editor, and
cleans up after itself.

**Headless** (no Maya window), from a terminal:

```
mayapy -c "import sys; sys.path.insert(0, r'<...>/gnm-maya/scripts'); from gnm_maya import smoke_test; smoke_test.run_headless()"
```

It builds a head, checks quads, UVs, materials, masks, rig baking and the
panel, and ends with `SMOKE TEST PASSED`. The body checks run when the GNM
Body model is installed; otherwise they are skipped with a `[skip]` line.

## Where the logs are

- Every action is logged to Maya's **Script Editor**, with lines starting
  `[GNM]`.
- Every failure also opens an error dialog. The full traceback is in the
  Script Editor.
- When a photo or video fit fails, the end of the tracker's log is printed
  in the Script Editor.

When you report a bug, include your OS, Maya version, the gnm-maya version
and the text from the Script Editor.

## Common problems

| Problem | What to do |
| --- | --- |
| No **GNM** menu after starting Maya | Check that `GNM.mod` and `gnm-maya/` are in `~/Documents/maya/modules/`. Run the installer again if not. |
| First-run setup keeps coming back | A download did not finish. Check the connection and click **Download** again; finished steps are skipped. |
| "Could not download … from huggingface.co" | The connection dropped too often. Try again; the download resumes. |
| "Module folder is not writable" | The module is in a folder you cannot write to. Install it with the drag-and-drop installer, which uses your own Maya folder. |
| "Could not remove the old Python runtime" | Close Maya, delete the `runtime` folder named in the message, start Maya again. |
| Linux: "install your distro's python3-venv package" | Install `python3-venv` and open the panel again. |
| "Semantic sampler unavailable" in the Create tab | Run **GNM ▸ Check for GNM Model Updates...**. |
| The shape-images question appears when opening the panel | Click **Render now** (~5 min, once) or **Later**. Later: **GNM ▸ Shape Gallery (min/max images)**. |
| The tool update is offered again after updating | `TOOL_VERSION.json` in the module folder could not be written. Make it writable and update again. |
| The panel still looks the same after a tool update | Close and reopen the panel. If in doubt, restart Maya. |
| **Body** asks for a download on an older install | Expected: ~79 MB for the model, plus ~50 MB of newer Google code. |
| A preset will not load: "saved from a GNM head; this is a GNM body" | Presets are per model. |
| **Ears** / **Back Head** zones act on the base of the neck | Fixed in 2.0.0. Update the tool. |
| From Photo / From Video install fails on Linux or macOS | It was validated on Windows only. The rest of the tool works without it. |

Guide-specific problems are at the end of each guide:
[install](01-install.md#if-something-goes-wrong),
[head](02-your-first-head.md#if-something-goes-wrong),
[body](03-your-first-body.md#if-something-goes-wrong),
[photo and video](04-from-photo-and-video.md#if-something-goes-wrong),
[rig and export](05-rig-and-export.md#if-something-goes-wrong).

## What you get

- A tool and a GNM code base you can update independently, each with a way
  back.
- Two tests that tell you whether an install is healthy.

## If something goes wrong

If none of the above helps, open an issue on
[GitHub](https://github.com/enriquevelmai/gnm-maya/issues) with the Script
Editor text. See also [CONTRIBUTING.md](../../../CONTRIBUTING.md).

Next: [Scripting](07-scripting.md).
