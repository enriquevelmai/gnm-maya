"""Shared GNM model loading, evaluation, and topology export.

Used by both the one-shot CLI (generate.py) and the persistent worker
(server.py). Runs only in the module venv (needs numpy), never in mayapy.

Wire formats (all little-endian, read by the pure-Python Maya reader):
  vertices.bin    float32  [V*3]           per-vertex xyz
  quads.bin       int32    [Q*4]           quad vertex indices
  quad_uvs.bin    float32  [Q*4*2]         per-face-vertex uv
  comp_<name>.bin int32    [k]             quad indices belonging to a component
  topology.json   metadata: counts, group ranges, joints, components
"""

from __future__ import annotations

import json
import os
import sys

# The GNM package is vendored as the full upstream repo under external/gnm_repo
# (the name avoids a case-insensitive clash with the `gnm` package inside it),
# so the importable `gnm` package lives at external/gnm_repo/gnm.
_GNM_REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gnm_repo")
if _GNM_REPO not in sys.path:
  sys.path.insert(0, _GNM_REPO)

import numpy as np
from gnm.shape import gnm_numpy as G


# Google's v4 model files, downloaded by services/models.py.
WEIGHTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "gnm_weights")


# The two models this tool drives: GNM Head, and GNM Body (body, head and
# hands in one mesh; a preview without pose correctives).
MODEL_FILES = {"head": "gnm_head.npz", "body": "gnm_body.npz"}


def load_model(kind="head"):
  return G.GNM.from_custom_file(os.path.join(WEIGHTS_DIR, MODEL_FILES[kind]))


def kind_of(model):
  return "body" if "hips" in list(model.joint_names) else "head"


def openxr_names():
  with np.load(os.path.join(WEIGHTS_DIR, "gnm_openxr_head.npz"),
               allow_pickle=False) as z:
    return [str(n) for n in z["expression_names"]]


_HEAD = {}


def head_model():
  """GNM Head, for what GNM Body borrows from it. Loaded once."""
  if "model" not in _HEAD:
    _HEAD["model"] = load_model("head")
  return _HEAD["model"]


def head_map(model):
  """Body vertex of every GNM Head vertex (see _body.head_vertex_map)."""
  if "map" not in _HEAD:
    import _body
    _HEAD["map"] = _body.head_vertex_map(model, head_model(), WEIGHTS_DIR)
  return _HEAD["map"]


def load_openxr(model=None):
  """{name: (V, 3) float32 delta}: GNM's 68 OpenXR face blendshapes.

  They come from the OpenXR variant of the head, which has the same mesh and
  template, so its deltas add directly to the head in bind pose. On GNM Body
  they are moved to the body's own vertex numbering."""
  with np.load(os.path.join(WEIGHTS_DIR, "gnm_openxr_head.npz"),
               allow_pickle=False) as z:
    out = dict(zip([str(n) for n in z["expression_names"]],
                   z["expression_basis"].astype(np.float32)))
  if model is not None and kind_of(model) == "body":
    import _body
    out = _body.openxr_on_body(model, out, head_map(model))
  return out


def head_mask(model):
  """bool (V,): the vertices of the head. All of them on GNM Head; on GNM
  Body the part that is the GNM Head mesh."""
  if kind_of(model) == "head":
    return np.ones(int(model.num_vertices), bool)
  return np.asarray(model.vertex_group_mask("head")) > 0.5


def identity_regions(model):
  """{region: [indices]} of GNM Body's identity (skel, body, face, teeth,
  hand, eyes); {} on GNM Head, whose identity is all face."""
  if kind_of(model) == "head":
    return {}
  from gnm.shape import gnm_utils
  regions = gnm_utils.region_to_component_indices_map(
      gnm_utils.BasisType.IDENTITY, model)
  return {k: [int(i) for i in v] for k, v in regions.items()}


def joint_mirror(model):
  """[[joint, its left/right twin, 3x3]]: the twin's rotation that mirrors
  ``joint``'s is the matrix times it (both in the model's own frames; bone
  frames differ per joint on GNM Body). The eyes are the exception: they
  copy the rotation, so both keep looking the same way."""
  import _body
  names = list(model.joint_names)
  orient = _body.joint_orientations(model)
  flip = np.diag([1.0, -1.0, -1.0])  # mirror of a rotation across x = 0
  out = []
  for a, b in _mirror_pairs(names):
    for j, m in ((a, b), (b, a)):
      mid = np.eye(3) if "eye" in names[j] else flip
      out.append([j, m, np.round(orient[m].T @ mid @ orient[j], 6).tolist()])
  return out


def identity_layout(model):
  """(groups, unit, skeleton) of the identity coefficients.

  groups: [(label, first, last)] for the UI. unit: what one slider step of 1
  means for each coefficient - 1 for the statistical modes, and for GNM Body's
  bone lengths their own standard deviation (a raw 1.0 would double the
  bone). skeleton: {"indices", "mapping"} to draw bone lengths that go
  together like in real people, or None.
  """
  names = list(model.identity_names)
  unit = [1.0] * len(names)
  if kind_of(model) == "head":
    return _group_ranges(names), unit, None
  regions = identity_regions(model)
  label = {"skel": "skeleton (bone lengths)", "hand": "hands"}
  groups = [(label.get(k, k), v[0], v[-1]) for k, v in regions.items()]
  mapping = np.asarray(model.skeletal_pca_mapping, np.float64)
  skel = regions["skel"]
  for i, sigma in zip(skel, np.linalg.norm(mapping, axis=0)):
    unit[i] = float(sigma)
  return groups, unit, {"indices": skel,
                        "mapping": np.round(mapping, 6).tolist()}


def _group_ranges(names):
  """Contiguous [start, end] index range per name prefix (e.g. 'head_017')."""
  ranges = {}
  order = []
  for i, n in enumerate(names):
    prefix = n.rsplit("_", 1)[0]
    if prefix not in ranges:
      ranges[prefix] = [i, i]
      order.append(prefix)
    ranges[prefix][1] = i
  return [(p, ranges[p][0], ranges[p][1]) for p in order]


def _mirror_pairs(names):
  """[[left_idx, right_idx], ...] for names differing only by left<->right."""
  idx = {n: i for i, n in enumerate(names)}
  pairs = []
  for i, n in enumerate(names):
    if "left" in n:
      r = n.replace("left", "right")
      if r in idx:
        pairs.append([i, idx[r]])
  return pairs


def eval_vertices(model, identity=None, expression=None, rotations=None,
                  translation=None, sculpt=None):
  """Evaluate the mesh; returns float32 (V, 3).

  ``sculpt`` is an optional (V, 3) BIND-POSE residual (the exact-mask layer
  from masked randomization). It is added after the identity/expression
  blend and before pose correctives + skinning — i.e. exactly where a hand
  sculpt of the neutral head would live — so it follows joint rotations.
  """
  def arr(x, dim):
    if x is None:
      return None
    a = np.asarray(x, dtype=np.float32)
    return a if a.size else None

  ident = arr(identity, model.identity_dim)
  expr = arr(expression, model.expression_dim)
  rot = None if rotations is None else np.asarray(rotations, np.float32)
  trans = None if translation is None else np.asarray(translation, np.float32)
  if sculpt is None:
    verts = model(identity=ident, expression=expr, rotations=rot,
                  translation=trans)
    return np.asarray(verts, dtype=np.float32).reshape(-1, 3)

  # Mirror of GNM.__call__ with the residual injected in bind pose.
  dt = model.template_vertex_positions.dtype
  if ident is None:
    ident = np.zeros(model.identity_dim, dt)
  if expr is None:
    expr = np.zeros(model.expression_dim, dt)
  if rot is None:
    rot = np.zeros((model.num_joints, 3), dt)
  if trans is None:
    trans = np.zeros(3, dt)
  verts = np.asarray(model.vertex_positions_bind_pose(ident, expr), np.float32)
  joints = model.joint_positions_bind_pose(ident)
  verts = verts + np.asarray(model.compute_pose_correctives(rot), np.float32)
  verts = verts + np.asarray(sculpt, np.float32).reshape(verts.shape)
  out = model.vertex_positions_world(verts, joints, rot, trans)
  return np.asarray(out, dtype=np.float32).reshape(-1, 3)


def eval_bind(model, identity=None, expression=None):
  """Bind-pose vertices (no pose, no skinning) — the space the sculpt
  residual lives in."""
  def arr(x, dim):
    return np.zeros(dim, np.float32) if x is None else np.asarray(x, np.float32)
  v = model.vertex_positions_bind_pose(arr(identity, model.identity_dim),
                                       arr(expression, model.expression_dim))
  return np.asarray(v, np.float32).reshape(-1, 3)


def write_vertices(verts, path):
  np.asarray(verts, dtype="<f4").reshape(-1).tofile(path)


def export_topology(model, out_dir):
  """Write constant topology (quads, uvs, components) + topology.json once."""
  os.makedirs(out_dir, exist_ok=True)

  quads = np.asarray(model.quads, dtype="<i4")
  quads.reshape(-1).tofile(os.path.join(out_dir, "quads.bin"))

  quad_uvs = np.asarray(model.quad_uvs, dtype="<f4")  # (Q,4,2)
  quad_uvs.reshape(-1).tofile(os.path.join(out_dir, "quad_uvs.bin"))

  # Second layout, one UDIM tile per part (skin, eyes, teeth, tongue…).
  udim = np.asarray(model.quad_uvs_udim, dtype="<f4")
  udim.reshape(-1).tofile(os.path.join(out_dir, "quad_uvs_udim.bin"))

  components = []
  for name in model.mesh_component_names:
    idx = np.asarray(model.quad_indices_for_group(name), dtype="<i4")
    fname = "comp_%s.bin" % name
    idx.reshape(-1).tofile(os.path.join(out_dir, fname))
    components.append({"name": name, "file": fname, "count": int(idx.size)})

  kind = kind_of(model)
  groups, unit, skeleton = identity_layout(model)
  semantic = _semantic_meta()
  import _fitting
  marks = _fitting.config_for(model)
  meta = {
      "format": "gnm-topology/1",
      "model": kind,
      "identity_unit": unit,
      "skeleton": skeleton,
      # The 68 face landmarks as [[vertex, weight] x 3] on this mesh.
      "landmarks": [[[int(i), float(w)] for i, w in zip(row_i, row_w)]
                    for row_i, row_w in zip(np.asarray(marks.indices),
                                            np.asarray(marks.weights))],
      "joint_parents": [int(p) for p in np.asarray(model.joint_parent_indices)],
      "num_vertices": int(model.num_vertices),
      "num_quads": int(quads.shape[0]),
      "identity_dim": int(model.identity_dim),
      "expression_dim": int(model.expression_dim),
      "identity_groups": groups,
      "expression_groups": _group_ranges(list(model.expression_names)),
      # Full per-mode names, so the UI can label/tooltip each slider.
      "identity_names": list(model.identity_names),
      "expression_names": list(model.expression_names),
      "joint_names": list(model.joint_names),
      "num_joints": int(model.num_joints),
      "components": components,
      # Left<->right pairs for the UI symmetry toggle.
      "expression_mirror": _mirror_pairs(list(model.expression_names)),
      "identity_mirror": _mirror_pairs(list(model.identity_names)),
      "joint_mirror": _mirror_pairs(list(model.joint_names)),
      "joint_mirror_matrices": joint_mirror(model),
      "semantic": semantic,
      "openxr_names": openxr_names(),
  }

  with open(os.path.join(out_dir, "topology.json"), "w") as f:
    json.dump(meta, f, indent=2)
  return meta


# ARKit-52 blendshape -> the OpenXR shapes (same facial actions, finer split)
# that add up to it. Mocap tools like Live Link Face match by the ARKit names.
# Left/right are the subject's own in both sets.
def _arkit_recipes():
  one = {
      "jawOpen": "jaw_drop", "jawForward": "jaw_thrust",
      "jawLeft": "jaw_sideways_left", "jawRight": "jaw_sideways_right",
      "mouthClose": "lips_toward", "mouthLeft": "mouth_left",
      "mouthRight": "mouth_right", "mouthShrugLower": "chin_raiser_b",
      "mouthShrugUpper": "chin_raiser_t", "tongueOut": "tongue_out",
  }
  both = {
      "browInnerUp": "inner_brow_raiser", "cheekPuff": "cheek_puff",
      "mouthPucker": "lip_pucker",
  }
  sided = {
      "eyeBlink": "eyes_closed", "eyeSquint": "lid_tightener",
      "eyeWide": "upper_lid_raiser", "eyeLookUp": "eyes_look_up",
      "eyeLookDown": "eyes_look_down", "browDown": "brow_lowerer",
      "browOuterUp": "outer_brow_raiser", "cheekSquint": "cheek_raiser",
      "noseSneer": "nose_wrinkler", "mouthSmile": "lip_corner_puller",
      "mouthFrown": "lip_corner_depressor", "mouthDimple": "dimpler",
      "mouthStretch": "lip_stretcher", "mouthPress": "lip_pressor",
      "mouthLowerDown": "lower_lip_depressor",
      "mouthUpperUp": "upper_lip_raiser",
  }
  out = {k: [v] for k, v in one.items()}
  out.update({k: [v + "_l", v + "_r"] for k, v in both.items()})
  for k, v in sided.items():
    out[k + "Left"], out[k + "Right"] = [v + "_l"], [v + "_r"]
  out["mouthFunnel"] = ["lip_funneler_" + c for c in ("lb", "lt", "rb", "rt")]
  out["mouthRollLower"] = ["lip_suck_lb", "lip_suck_rb"]
  out["mouthRollUpper"] = ["lip_suck_lt", "lip_suck_rt"]
  out["eyeLookInLeft"], out["eyeLookOutLeft"] = (
      ["eyes_look_right_l"], ["eyes_look_left_l"])
  out["eyeLookInRight"], out["eyeLookOutRight"] = (
      ["eyes_look_left_r"], ["eyes_look_right_r"])
  return out


ARKIT_RECIPES = _arkit_recipes()

# GNM's eyes_look_* move the eyelids only (its eyeballs turn with joints), but
# an ARKit eyeLook* is expected to turn the eye: (axis, degrees at weight 1),
# +X = subject's left, so "Out" for the left eye is a turn towards +X.
# GNM's eyes_closed is modelled on the average head. On other faces the
# cornea can show through the closed lid, so ARKit's eyeBlink also brings the
# lid forward, by this much (metres) where it moves most. Measured on 40
# random heads: eyeball still visible 2-5% of its open area without it, under
# 0.5% with it.
_BLINK_FORWARD = 0.003

_EYE_TURN = {"Up": ((-1, 0, 0), 15.0), "Down": ((1, 0, 0), 20.0),
             "ToLeft": ((0, 1, 0), 22.0), "ToRight": ((0, -1, 0), 22.0)}


def _eye_turn(model, neutral, joints, arkit_name):
  """(V, 3) delta that turns one eyeball for an ARKit ``eyeLook*`` shape."""
  side = "Left" if arkit_name.endswith("Left") else "Right"
  way = arkit_name[len("eyeLook"):-len(side)]
  if way in ("In", "Out"):
    way = "ToLeft" if (way == "Out") == (side == "Left") else "ToRight"
  axis, deg = _EYE_TURN[way]
  part = side.lower() + "_eye"
  x, y, z = axis
  k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]], np.float32)
  a = np.deg2rad(deg)
  rot = np.eye(3) + np.sin(a) * k + (1 - np.cos(a)) * (k @ k)
  sel = np.asarray(model.vertex_group(part)) > 0.5
  p = neutral[sel] - joints[list(model.joint_names).index(part)]
  out = np.zeros_like(neutral)
  out[sel] = p @ rot.T - p
  return out


def arkit_deltas(model, openxr, neutral, joints):
  """[(ARKit name, (V, 3) delta)] for the 52 shapes, alphabetical."""
  out = []
  for name in sorted(ARKIT_RECIPES):
    d = sum(openxr[src] for src in ARKIT_RECIPES[name])
    if name.startswith("eyeLook"):
      d = d + _eye_turn(model, neutral, joints, name)
    elif name.startswith("eyeBlink"):
      move = np.linalg.norm(d, axis=1)
      d = d + np.outer(move / move.max(), [0.0, 0.0, _BLINK_FORWARD])
    out.append((name, d))
  return out


# Mouth-shape (viseme) targets for audio lip-sync, as weighted recipes over
# the semantic expressions, masked to the mouth/jaw. Names follow Rhubarb
# Lip Sync's shape set (A/X = closed rest, so no target): B slightly open,
# C open, D wide open, E rounded, F puckered, G teeth on lip, H tongue up.
VISEMES = {
    "viseme_B": [("surprise", 0.35)],
    "viseme_C": [("surprise", 0.70)],
    "viseme_D": [("surprise", 1.00), ("stretch_face", 0.50)],
    "viseme_E": [("funneler", 0.80), ("surprise", 0.30)],
    "viseme_F": [("pucker", 1.00)],
    "viseme_G": [("lips_roll_in", 0.60), ("surprise", 0.15)],
    "viseme_H": [("surprise", 0.50), ("tongue_center", 0.70)],
}


def export_rig_data(model, out_dir, identity, num_modes=0, sampler=None,
                    mode_scale=2.0, seed=0, shapes="semantic", visemes=False,
                    sculpt=None):
  """Write everything Maya needs to bake a self-sufficient rig.

  ``shapes`` picks the face targets: "semantic" (GNM's 20 named expressions),
  "arkit" (the 52 ARKit blendshapes), "openxr" (GNM's own 68) or None.
  Targets are evaluated at the CURRENT identity with zero pose, so blendshape
  deltas layer correctly under Maya's own LBS. Written to ``out_dir``:

    rig_neutral.bin           float32 [V*3]  neutral (identity, no expression)
    target_<name>.bin         float32 [V*3]  one per blendshape target
    rig_skin_weights.bin      float32 [J*V]  GNM skinning weights
    rig.json                  joints (positions/parents/names), target list
  """
  identity = None if identity is None else np.asarray(identity, np.float32)
  sculpt = None if sculpt is None else np.asarray(sculpt, np.float32)
  neutral = eval_vertices(model, identity=identity, sculpt=sculpt)
  write_vertices(neutral, os.path.join(out_dir, "rig_neutral.bin"))

  # Joints at THIS identity: template + identity basis (what GNM's own LBS
  # uses — joint_regressor exists in the npz but is unused by the pipeline).
  joints = np.asarray(model.template_joint_positions, np.float32)  # (J, 3)
  if identity is not None:
    jib = np.asarray(model.joint_identity_basis, np.float32)       # (I, J, 3)
    joints = joints + np.einsum("i,ijk->jk", identity, jib)
  import _body
  rig = _body.deformation_rig(model)

  targets = []

  def write_target(name, verts):
    fname = "target_%s.bin" % name
    write_vertices(verts, os.path.join(out_dir, fname))
    targets.append({"name": name, "file": fname})

  def add_target(name, expr_vec):
    write_target(name, eval_vertices(model, identity=identity,
                                     expression=expr_vec, sculpt=sculpt))

  if shapes in ("arkit", "openxr"):
    openxr = load_openxr(model)
    for name, d in (openxr.items() if shapes == "openxr"
                    else arkit_deltas(model, openxr, neutral, joints)):
      write_target(name, neutral + d)

  if sampler is not None and (shapes == "semantic" or visemes):
    import _semantic

    def semantic_vec(name):  # fixed per-class seed => reproducible bake
      i = _semantic.EXPRESSION.index(name)
      return sampler.sample_expression(i, seed=seed + i)

    if shapes == "semantic":
      for name in _semantic.EXPRESSION:
        add_target(name, semantic_vec(name))

    if visemes:  # mouth shapes for audio lip-sync (scene/animate.py)
      import _zones
      zw = _zones.zone_weights(model, ["mouth", "jaw"], shrink=0.85)
      for vname, recipe in VISEMES.items():
        vec = np.zeros(model.expression_dim, np.float32)
        for src, wgt in recipe:
          vec += float(wgt) * np.asarray(semantic_vec(src), np.float32)
        verts = eval_vertices(model, identity=identity, expression=vec,
                              sculpt=sculpt)
        write_target(vname, neutral + (verts - neutral) * zw[:, None])

  # Optional: the first N raw basis modes OF EACH REGION as individual
  # targets (unit coefficient * mode_scale), named by their basis names.
  # Per-region (not first-N-global) so a small N still covers every region —
  # the global ordering starts with 100 left_eye_region modes.
  expr_names = list(model.expression_names)
  if num_modes:
    for _prefix, start, end in _group_ranges(expr_names):
      for k in range(start, min(start + int(num_modes), end + 1)):
        vec = np.zeros(model.expression_dim, np.float32)
        vec[k] = float(mode_scale)
        add_target(expr_names[k], vec)

  # One row per skinning joint: the control joints, then GNM Body's limb
  # twist helpers.
  source = getattr(model, "deformation_rig", None) or model
  weights = np.asarray(source.skinning_weights, "<f4")            # (D, V)
  weights.reshape(-1).tofile(os.path.join(out_dir, "rig_skin_weights.bin"))

  meta = {
      "format": "gnm-rig/1",
      "num_vertices": int(model.num_vertices),
      "joint_names": list(model.joint_names),
      "joint_parents": [int(p) for p in np.asarray(model.joint_parent_indices)],
      "joint_positions": joints.tolist(),
      "joint_orientations": _body.joint_orientations(model).tolist(),
      "skin_joints": rig,
      "targets": targets,
  }
  with open(os.path.join(out_dir, "rig.json"), "w") as f:
    json.dump(meta, f, indent=2)
  return meta


def _semantic_meta():
  """Availability + label lists for the semantic sampler (empty if absent)."""
  try:
    import _semantic
    return {
        "available": bool(_semantic.available(_GNM_REPO)),
        "gender": list(_semantic.GENDER),
        "ethnicity": list(_semantic.ETHNICITY),
        "expression": list(_semantic.EXPRESSION),
    }
  except Exception:
    return {"available": False}
