# NOTICE

This repo ships **code and documentation only**. The pieces below are
**not stored in this repository** — the module downloads them into itself on
first run (see `gnm_maya/services/bootstrap.py`), so the notices here describe what
gets installed on your machine, not what's tracked in git.

## Google GNM (downloaded, unmodified)

On first run, `gnm-maya/external/gnm_repo/` is populated with an **unmodified
copy** of Google's GNM ("Generative aNthropometric Model") repository,
including its `LICENSE` (the bundled example photos and videos are skipped),
and `gnm-maya/external/gnm_weights/` with the **GNM v4** model files from
Google's Hugging Face repositories, each pinned to an exact revision and
SHA-256:

- https://huggingface.co/google/gnm-v4 — `gnm_head.npz`, `gnm_openxr_head.npz`
- https://huggingface.co/google/gnm-v4 — `v4_0/gnm_body.npz`, GNM Body
  (preview; only when you create a **Body**)
- https://huggingface.co/google/glr-v4 — the small face landmark detector
  (only with **From Photo / From Video**)
- https://huggingface.co/google/gnm-expression-mapper-v4 — expression →
  OpenXR blendshape weights (only with **From Photo / From Video**)
- https://huggingface.co/google/gmr-v4 — the mesh regressor (only with
  **Track tongue**)

- Source: https://github.com/google/GNM
- Copyright 2026 Google LLC
- Licensed under the Apache License, Version 2.0 — full text at
  https://github.com/google/GNM/blob/main/LICENSE (also present locally at
  `gnm-maya/external/gnm_repo/LICENSE` once downloaded).

The head runs on the NumPy code path alone. Google's fitting code
(`gnm.prediction`, JAX) is loaded only by **From Photo / From Video**. The
**GNM ▸ Check for GNM Model Updates** menu item refreshes the code folder from
the upstream repo.

This project is **not affiliated with, sponsored by, or endorsed by Google**.
"GNM" and "Google" are used only to describe the model this tool loads
(Apache-2.0 grants no trademark rights, §6).

## Bundled Python runtime (set up on first run)

On first run, `gnm-maya/runtime/` is populated with the module's own Python.
On **Windows** this is the official **embeddable CPython 3.12**
(https://www.python.org/downloads/), redistributed under the **PSF License
Agreement** (full text at https://docs.python.org/3/license.html, also present
locally at `gnm-maya/runtime/LICENSE.txt` once downloaded), so the module runs
without a system Python install. On **Linux/macOS** it is a portable CPython
3.12 from python-build-standalone (same license), or, if that download fails,
a venv created from the machine's own `python3`.

Its site-packages contains these dependencies (installed by
`gnm_maya/services/bootstrap.py` / `gnm-maya/build_module.py`), each retaining its own
license: NumPy (BSD-3-Clause), etils (Apache-2.0), absl-py (Apache-2.0),
immutabledict (MIT), einops (MIT), typing_extensions (PSF-2.0), jaxtyping
(MIT).

**From Photo / From Video** add, on first use: JAX and jaxlib (Apache-2.0),
Optax and Chex (Apache-2.0), ml_dtypes (Apache-2.0), opt_einsum (MIT), toolz
(BSD-3-Clause), SciPy (BSD-3-Clause), LiteRT `ai-edge-litert` (Apache-2.0),
FlatBuffers (Apache-2.0), protobuf (BSD-3-Clause), OpenCV
`opencv-python-headless` (Apache-2.0), Pillow (MIT-CMU), typeguard (MIT),
tqdm (MPL-2.0 / MIT), importlib_resources (Apache-2.0), backports.strenum
(MIT), colorama (BSD-3-Clause).

## In-app license viewer

**GNM ▸ Licenses…** lists this module's license plus every license actually
installed on your machine (the ones above, including the photo / video
packages once you have used them).
