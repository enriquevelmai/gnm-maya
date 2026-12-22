"""What GNM Body needs on top of GNM Head.

GNM Body (v4 preview) is one mesh for body, head and hands. Its head is the
GNM Head mesh: same topology and the same 383 expressions, but the vertices
are numbered differently and the identity space is another one. This module
bridges the two:

  head_vertex_map   which body vertex is each GNM Head vertex
  openxr_on_body    GNM Head's 68 named blendshapes, moved onto the body
  face_from_head    the body identity whose face is closest to a fitted head
  deformation_rig   the 88 skinning joints (control joints + limb twists)

Runs in the module runtime (numpy), never in mayapy.
"""

from __future__ import annotations

import os

import numpy as np

_MAP_VERSION = 1


def _edge_map(quads):
  """{(a, b): (c, d)} for every quad a-b-c-d, in its four rotations."""
  q = np.asarray(quads, np.int64)
  out = {}
  for k in range(4):
    a, b, c, d = (q[:, (k + i) % 4] for i in range(4))
    out.update(zip(zip(a.tolist(), b.tolist()), zip(c.tolist(), d.tolist())))
  return out


def head_vertex_map(body, head, cache_dir=None):
  """int32 (V_head,): index in ``body`` of every vertex of ``head``.

  The expression bases are the same deltas on both meshes, so a vertex that
  any expression moves is recognised by its deltas (an exact match). The rest
  (back of the head, neck) is reached by walking the quads from those, since
  the two meshes have the same faces. Cached: it only depends on the models.
  """
  path = cache_dir and os.path.join(cache_dir,
                                    "body_head_map_v%d.npy" % _MAP_VERSION)
  n = int(head.num_vertices)
  if path and os.path.isfile(path):
    m = np.load(path)
    if m.shape == (n,):
      return m
  from scipy.spatial import cKDTree
  group = np.flatnonzero(np.asarray(body.vertex_group_mask("head")) > 0.5)
  mix = np.random.default_rng(0).standard_normal(
      (int(head.expression_dim), 24)).astype(np.float32)
  sig_h = np.einsum("kvc,kp->vpc", np.asarray(head.expression_basis),
                    mix).reshape(n, -1)
  sig_b = np.einsum("kvc,kp->vpc",
                    np.asarray(body.expression_basis)[:, group],
                    mix).reshape(len(group), -1)
  dist, near = cKDTree(sig_b).query(sig_h)
  moving = np.abs(sig_h).max(axis=1) > 1e-7
  seeds = moving & (dist < 1e-6)
  out = np.full(n, -1, np.int64)
  out[seeds] = group[near[seeds]]

  in_group = np.zeros(int(body.num_vertices), bool)
  in_group[group] = True
  bq = np.asarray(body.quads)
  edges_b = _edge_map(bq[in_group[bq].all(axis=1)])
  hq = np.asarray(head.quads, np.int64)

  def walk():
    todo = True
    while todo:  # each pass maps the quads that touch an already mapped edge
      todo = False
      for k in range(4):
        a, b, c, d = (hq[:, (k + i) % 4] for i in range(4))
        ready = (out[a] >= 0) & (out[b] >= 0) & ((out[c] < 0) | (out[d] < 0))
        for i in np.flatnonzero(ready):
          hit = edges_b.get((int(out[a[i]]), int(out[b[i]])))
          if hit is not None:
            out[c[i]], out[d[i]] = hit
            todo = True

  walk()
  if (out < 0).any():
    # Loose parts no expression moves (eyeballs, upper teeth) have no seed
    # yet. Their UDIM tiles are laid out the same on both models, so a vertex
    # is recognised by its UV there.
    def vertex_uvs(model):
      uv = np.full((int(model.num_vertices), 2), np.nan)
      uv[np.asarray(model.quads).reshape(-1)] = np.asarray(
          model.quad_uvs_udim, np.float64).reshape(-1, 2)
      return uv
    uv_h, uv_b = vertex_uvs(head), vertex_uvs(body)
    free_b = np.setdiff1d(group, out[out >= 0])
    free_h = np.flatnonzero((out < 0) & (uv_h[:, 0] >= 1.0))  # not the skin
    free_b = free_b[uv_b[free_b, 0] >= 1.0]
    if len(free_h) and len(free_b):
      dist, near = cKDTree(uv_b[free_b]).query(uv_h[free_h], k=2)
      sure = (dist[:, 0] < 1e-6) & (dist[:, 1] > 1e-5)
      out[free_h[sure]] = free_b[near[sure, 0]]
      walk()
  if (out < 0).any() or len(np.unique(out)) != n:
    raise RuntimeError(
        "GNM Body's head does not match GNM Head (%d of %d vertices found). "
        "Update the GNM model files." % (int((out >= 0).sum()), n))
  out = out.astype(np.int32)
  if path:
    try:
      np.save(path, out)
    except OSError:
      pass
  return out


def openxr_on_body(body, openxr, vmap):
  """{name: (V_body, 3)} from GNM Head's {name: (V_head, 3)} blendshapes."""
  out = {}
  for name, delta in openxr.items():
    d = np.zeros((int(body.num_vertices), 3), np.float32)
    d[vmap] = delta
    out[name] = d
  return out


def face_from_head(body, head, vmap, head_identity, ridge=1.0):
  """Give the body the face of a GNM Head ``head_identity``.

  The two identity spaces are unrelated, so the body's face, teeth and eye
  modes are fitted (least squares) to the head's shape, after lining the two
  heads up on the face. What those modes cannot reach is returned as a
  bind-pose residual for the sculpt layer, fading out down the neck, so the
  face is the person's own and the neck still joins the body.

  Returns (identity (352,), its indices that were set, residual (V_body, 3),
  mean and max distance in metres left to the residual).
  """
  s = _face_solver(body, head, vmap, ridge)
  cols, basis, share, face = s["cols"], s["basis"], s["share"], s["face"]
  target = np.asarray(head.vertex_positions_bind_pose(
      np.asarray(head_identity, np.float32), s["zero_e"]), np.float64)
  want = target - s["base"]
  want = want - want[face].mean(axis=0)  # the heads sit at different heights
  coef = s["solve"] @ (want * np.sqrt(share)[:, None]).reshape(-1)
  left = want - np.einsum("k,kvc->vc", coef, basis)
  out = np.zeros(int(body.identity_dim), np.float32)
  out[cols] = coef
  residual = np.zeros((int(body.num_vertices), 3), np.float32)
  residual[vmap] = left * share[:, None]
  miss = np.linalg.norm(left[face], axis=1)
  return out, cols, residual, float(miss.mean()), float(miss.max())


_FACE_SOLVER = {}


def _face_solver(body, head, vmap, ridge):
  """What face_from_head needs that only depends on the models (kept: the
  blend sliders call it on every tick)."""
  if _FACE_SOLVER.get("ridge") == ridge:
    return _FACE_SOLVER
  from gnm.shape import gnm_utils
  idx = gnm_utils.region_to_component_indices_map(
      gnm_utils.BasisType.IDENTITY, body)
  cols = np.concatenate([np.asarray(idx[k]) for k in ("face", "teeth", "eyes")
                         if k in idx])
  zero_e = np.zeros(int(head.expression_dim), np.float32)
  base = np.asarray(body.vertex_positions_bind_pose(
      np.zeros(int(body.identity_dim), np.float32), zero_e),
                    np.float64)[vmap]
  skin = np.asarray(head.vertex_group_mask("skin")) > 0.5
  # How much of the head each vertex is: 1 on the skull and face, fading to 0
  # down the neck (the share of the head and eye joints in its skinning).
  names = list(body.joint_names)
  weights = np.asarray(body.skinning_weights, np.float64)
  share = sum(weights[names.index(j)] for j in ("head", "left_eye",
                                                "right_eye"))[vmap]
  share = share * share * (3.0 - 2.0 * share)
  basis = np.asarray(body.vertex_identity_basis, np.float64)[cols][:, vmap]
  a = (basis * np.sqrt(share)[None, :, None]).reshape(len(cols), -1).T
  solve = np.linalg.solve(a.T @ a + ridge * 1e-4 * np.eye(len(cols)), a.T)
  _FACE_SOLVER.update(ridge=ridge, cols=cols, zero_e=zero_e, base=base,
                      share=share, face=skin & (share > 0.99), basis=basis,
                      solve=solve)
  return _FACE_SOLVER


def deformation_rig(model):
  """The skinning joints of ``model`` as plain data, for scene/rig.py.

  GNM Body skins to 88 joints: its 64 control joints plus 24 limb twist
  helpers. A helper sits at a control joint (``follow``) and turns about that
  joint's bone by a share of the twist of a ``driver`` joint (the forearm
  follows the hand, the thigh un-twists against the hip…). Returns a list of
  {name, follow, driver, scale, axis}: ``scale`` times the driver's twist about
  ``axis`` (given in the driver's own rotation frame); driver -1 = no twist.
  """
  rig = getattr(model, "deformation_rig", None)
  if rig is None:  # GNM Head: the control joints are the skinning joints
    return [{"name": n, "follow": i, "driver": -1, "scale": 0.0,
             "axis": [0.0, 0.0, 1.0]}
            for i, n in enumerate(model.joint_names)]
  names = list(rig.joint_names)
  follow = np.asarray(rig.control_joint_indices)
  driver = np.asarray(rig.twist_driver_indices)
  frac = np.asarray(rig.twist_fractions, np.float64)
  orient = joint_orientations(model)
  out = []
  for d, name in enumerate(names):
    c, k = int(follow[d]), int(driver[d])
    row = {"name": name, "follow": c, "driver": k, "scale": 0.0,
           "axis": [0.0, 0.0, 1.0]}
    if k >= 0:
      row["scale"] = float(frac[d] - (1.0 if k == c else 0.0))
      row["axis"] = (orient[k].T @ orient[c][:, 2]).tolist()
    out.append(row)
  return out


def joint_orientations(model):
  """(J, 3, 3) rest orientation of each joint's rotation frame (columns =
  its axes in world space). Identity for a world-aligned model (GNM Head)."""
  o = getattr(model, "bone_aligned_template_joint_orientations", None)
  frame = str(getattr(model, "rotation_frame", "")).lower()
  if o is None or "bone" not in frame:
    return np.tile(np.eye(3), (int(model.num_joints), 1, 1))
  return np.asarray(o, np.float64)
