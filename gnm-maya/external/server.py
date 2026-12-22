#!/usr/bin/env python
"""Persistent GNM worker: load the model once, serve mesh evals on stdin.

Protocol (line-oriented, one JSON object per line):

  startup   -> writes topology into --session dir, prints:  READY <session_dir>
  request   <- {"identity":[...], "expression":[...], "rotations":[[..]x4],
                "translation":[...], "out":"<path/vertices.bin>"}
  response  -> OK <out>                 on success
               ERR <message>            on failure (request kept alive)
  shutdown  <- {"cmd":"quit"}  ->  prints BYE and exits

Missing params default to zeros. Keeping the 51 MB model resident makes each
eval ~15 ms, so Maya sliders update interactively via set_points.

Run inside the module venv, driven by gnm_maya.worker.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gnm_core as core


def _log(*a):
  print(*a, file=sys.stderr, flush=True)


def main():
  p = argparse.ArgumentParser()
  p.add_argument("--session", required=True, help="Dir for topology + meshes.")
  p.add_argument("--model", default="head", choices=sorted(core.MODEL_FILES))
  args = p.parse_args()

  _log("Loading GNM %s..." % args.model)
  model = core.load_model(args.model)
  core.export_topology(model, args.session)

  sampler = {"obj": None}  # lazy: only built on first semantic request
  frames = {}              # per-size neutral framing for the render op
  sculpt_cache = {}        # path -> ((mtime, size), array): residual layer

  def load_sculpt(path):
    """float32 (V,3) residual from a file written by the Maya side, cached
    by mtime+size so slider ticks don't re-read 200 KB each time."""
    if not path:
      return None
    import numpy as np
    try:
      st = os.stat(path)
    except OSError:
      return None
    key = (st.st_mtime, st.st_size)
    hit = sculpt_cache.get(path)
    if hit is None or hit[0] != key:
      hit = (key, np.fromfile(path, "<f4").reshape(-1, 3))
      sculpt_cache[path] = hit
    return hit[1]

  def get_sampler():
    if sampler["obj"] is None:
      import _semantic
      repo = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gnm_repo")
      sampler["obj"] = _semantic.Sampler(repo)
    return sampler["obj"]

  # Handshake: caller waits for this exact line.
  print("READY %s" % args.session, flush=True)

  for line in sys.stdin:
    line = line.strip()
    if not line:
      continue
    try:
      req = json.loads(line)
    except ValueError as e:
      print("ERR bad json: %s" % e, flush=True)
      continue

    cmd = req.get("cmd")
    if cmd == "quit":
      print("BYE", flush=True)
      return

    if cmd == "fit_landmarks3d":
      try:
        import numpy as np
        import _fitting
        vec = _fitting.fit_identity_3d(
            np.asarray(req["targets"], np.float64).reshape(68, 3), model,
            expression=req.get("expression"), lam=req.get("lam", 1.0),
            prior=req.get("prior"))
        print("COEFF " + json.dumps([float(x) for x in vec]), flush=True)
      except Exception as e:
        print("ERR %s" % e, flush=True)
      continue

    if cmd == "face_from_head":  # a GNM Head identity -> this body's face
      try:
        import numpy as np
        import _body
        vec, cols, residual, mean, worst = _body.face_from_head(
            model, core.head_model(), core.head_map(model), req["identity"],
            ridge=req.get("ridge", 10.0))
        residual.astype("<f4").reshape(-1).tofile(req["sculpt_out"])
        print("FACE " + json.dumps({
            "indices": [int(i) for i in cols],
            "values": [float(vec[i]) for i in cols],
            "sculpt": req["sculpt_out"], "mean_mm": 1000.0 * mean,
            "max_mm": 1000.0 * worst}), flush=True)
      except Exception as e:
        print("ERR %s" % e, flush=True)
      continue

    if cmd == "bake":
      try:
        shapes = req.get("shapes")
        need = shapes == "semantic" or req.get("visemes")
        sampler_obj = get_sampler() if need else None
        meta = core.export_rig_data(
            model, args.session,
            identity=req.get("identity"),
            num_modes=req.get("num_modes", 0),
            sampler=sampler_obj,
            seed=req.get("seed", 0),
            shapes=shapes,
            visemes=req.get("visemes", False),
            sculpt=load_sculpt(req.get("sculpt")),
        )
        print("BAKED %d" % len(meta["targets"]), flush=True)
      except Exception as e:
        print("ERR %s" % e, flush=True)
      continue

    if cmd == "zone_randomize":
      try:
        import _zones
        prev = load_sculpt(req.get("sculpt"))
        vec, draw = _zones.zone_randomize(
            model, req["kind"], req["zones"],
            identity=req.get("identity"), expression=req.get("expression"),
            scale=req.get("scale", 1.0), seed=req.get("seed"),
            maps=req.get("maps"), return_draw=True, sculpt_prev=prev)
        sculpt_out = req.get("sculpt_out")
        if sculpt_out:  # exact-mask layer: unmasked verts move by ZERO
          res = _zones.masked_residual(
              model, req["kind"], req["zones"], req.get("identity"),
              req.get("expression"), vec, draw,
              sculpt_prev=prev, maps=req.get("maps"))
          res.astype("<f4").reshape(-1).tofile(sculpt_out)
        print("ZONE " + json.dumps({"coeffs": vec, "sculpt": sculpt_out}),
              flush=True)
      except Exception as e:
        print("ERR %s" % e, flush=True)
      continue

    if cmd == "mask_texture":  # UV-space PNG of the mask for the viewport
      try:
        import _zones
        path = _zones.mask_texture(model, req.get("zones", []), req["out"],
                                   maps=req.get("maps"),
                                   size=req.get("size", 1024))
        print("OK %s" % path, flush=True)
      except Exception as e:
        print("ERR %s" % e, flush=True)
      continue

    if cmd == "zone_weights":  # per-vertex mask preview for the viewport
      try:
        import _zones
        w = _zones.zone_weights(model, req.get("zones", []),
                                maps=req.get("maps"))
        print("COEFF " + json.dumps([round(float(x), 4) for x in w]),
              flush=True)
      except Exception as e:
        print("ERR %s" % e, flush=True)
      continue

    if cmd == "render":
      try:
        import numpy as np
        import _render
        size = int(req.get("size", 128))
        if size not in frames:
          frames[size] = _render.compute_frame(core.eval_vertices(model),
                                               size=size)
        verts = core.eval_vertices(model,
                                   identity=req.get("identity"),
                                   expression=req.get("expression"),
                                   sculpt=load_sculpt(req.get("sculpt")))
        img = _render.render_head(verts, np.asarray(model.triangles, np.int32),
                                  frame=frames[size])
        _render.write_png(req["out"], img)
        print("OK %s" % req["out"], flush=True)
      except Exception as e:
        print("ERR %s" % e, flush=True)
      continue

    if cmd in ("sample_identity", "sample_expression",
               "blend_identity", "blend_expression"):
      try:
        s = get_sampler()
        if cmd == "sample_expression":
          vec = s.sample_expression(req["class"], req.get("seed"))
        elif cmd == "sample_identity":
          vec = s.sample_identity(req["gender"], req["ethnicity"],
                                  req.get("seed"))
        elif cmd == "blend_expression":
          vec = s.blend_expression(req["weights"], req.get("seed"))
        else:  # blend_identity
          vec = s.blend_identity(req["gender_weights"], req["ethnicity_weights"],
                                 req.get("seed"))
        print("COEFF " + json.dumps([float(x) for x in vec]), flush=True)
      except Exception as e:
        print("ERR %s" % e, flush=True)
      continue

    if cmd == "text2face":
      try:
        import numpy as np
        import _text2face
        d = _text2face.describe(req["text"],
                                prefer_ollama=req.get("prefer_ollama", True))
        seed = req.get("seed")
        s = get_sampler()
        expression = None
        if d["expression_weights"]:
          expression = [float(x) for x in
                        s.blend_expression(d["expression_weights"], seed)]
        identity = None
        if d["gender"] is not None or d["ethnicity"] is not None:
          rng = np.random.default_rng(seed)
          gender = (d["gender"] if d["gender"] is not None
                    else int(rng.integers(len(_text2face.GENDER))))
          ethnicity = (d["ethnicity"] if d["ethnicity"] is not None
                       else int(rng.integers(len(_text2face.ETHNICITY))))
          identity = [float(x) for x in s.sample_identity(gender, ethnicity,
                                                          seed)]
        print("T2F " + json.dumps({"expression": expression,
                                   "identity": identity, "parsed": d}),
              flush=True)
      except Exception as e:
        print("ERR %s" % e, flush=True)
      continue

    try:
      out = req["out"]
      verts = core.eval_vertices(
          model,
          identity=req.get("identity"),
          expression=req.get("expression"),
          rotations=req.get("rotations"),
          translation=req.get("translation"),
          sculpt=load_sculpt(req.get("sculpt")),
      )
      core.write_vertices(verts, out)
      print("OK %s" % out, flush=True)
    except Exception as e:  # keep the server alive on a bad request
      print("ERR %s" % e, flush=True)


if __name__ == "__main__":
  main()
