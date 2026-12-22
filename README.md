# GNM-Maya

[Google GNM](https://github.com/google/GNM) parametric humans inside
Autodesk Maya: the **GNM Head** and, new in 2.0, the
[**GNM Body**](https://google.github.io/GNM/body/) (body, head and hands in
one mesh). Shape them with sliders, a text description or a photo, animate
the face from a video, and bake a rig that exports to FBX.

![Three random GNM bodies, posed](gnm-maya/docs/img/bodies.png)

## Install (Windows / Linux / macOS, Maya 2022–2027)

1. **Code ▸ Download ZIP**, extract anywhere.
2. Drag `drag_and_drop_install.py` (at the top of the extracted folder) into
   a running Maya viewport.
3. Click **Download** in the first-run setup (the module's own Python 3.12
   and the GNM model; no Python install needed).

The installer copies the module into `~/Documents/maya/modules`, so you can
delete the ZIP and the extracted folder afterwards. Then open
**GNM ▸ GNM Panel...**.

## Guides

1. [Install](gnm-maya/docs/guides/01-install.md) — downloads, where things
   are stored, uninstall
2. [Your first head](gnm-maya/docs/guides/02-your-first-head.md) — sample,
   describe, sliders, areas, variants, presets, landmarks
3. [Your first body](gnm-maya/docs/guides/03-your-first-body.md) — GNM
   Body: shape, face, pose
4. [From photo and video](gnm-maya/docs/guides/04-from-photo-and-video.md)
   — a face from photos, face animation from a video
5. [Rig and export](gnm-maya/docs/guides/05-rig-and-export.md) — Bake Rig,
   joints, lip sync, FBX
6. [Updating and troubleshooting](gnm-maya/docs/guides/06-updating-and-troubleshooting.md)
7. [Scripting](gnm-maya/docs/guides/07-scripting.md) — the Python API

## More

- 📖 Reference (features, architecture, credits):
  [gnm-maya/README.md](gnm-maya/README.md)
- 🖼 Shape gallery (what every slider does, browsable on GitHub):
  [gnm-maya/docs/shapes/README.md](gnm-maya/docs/shapes/README.md)
- ⚖ Licensing & attributions: [gnm-maya/NOTICE.md](gnm-maya/NOTICE.md)

This project is not affiliated with Google.
