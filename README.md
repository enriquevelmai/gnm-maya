# GNM-Maya

Generate [Google GNM](https://github.com/google/GNM) parametric human head
meshes inside Autodesk Maya — semantic sampling, blending, text descriptions,
heads from photos and animation from video (Google's GNM v4 face tracker),
region/zone/painted-mask randomization with a variants sheet, rig baking
(ARKit-52, OpenXR-68, visemes), audio lip-sync, crowds, and more.

- 📖 Full documentation: [gnm-maya/README.md](gnm-maya/README.md)
- 🖼 Shape gallery (what every slider does, browsable on GitHub):
  [gnm-maya/docs/shapes/README.md](gnm-maya/docs/shapes/README.md)
- ⚖ Licensing & attributions: [gnm-maya/NOTICE.md](gnm-maya/NOTICE.md)

## Quick install (Windows / Linux / macOS)

1. Code ▸ Download ZIP, extract anywhere.
2. Drag `drag_and_drop_install.py` (at the top of the extracted folder) into a
   running Maya viewport.
3. Accept the first-run setup (Python runtime + GNM model). The runtime is a
   portable Python 3.12 downloaded into the module on every OS — no Python
   install needed.

The installer **copies the module into `~/Documents/maya/modules`**, so once
it finishes you can **delete the downloaded zip and the extracted folder**.
