"""Build a quad Maya mesh from GNM topology, with UVs and per-part materials.

Fixed topology means we build once, then animate via :func:`set_points`.
"""

from __future__ import annotations

import maya.api.OpenMaya as om2
from maya import cmds as mc

from gnm_maya.scene import material


def _points(verts_flat):
  # Building the MPointArray from a list of (x,y,z) tuples in one call is ~40%
  # faster than appending MPoint objects in a Python loop (matters per drag).
  xs = verts_flat[0::3]
  ys = verts_flat[1::3]
  zs = verts_flat[2::3]
  return om2.MPointArray([(xs[i], ys[i], zs[i]) for i in range(len(xs))])


UDIM_SET = "udim"


def _create(topology, verts_flat):
  """The bare quad mesh. Returns (MFnMesh, face-vertex counts)."""
  num_q = topology.num_quads
  points = _points(verts_flat)

  poly_counts = om2.MIntArray()
  poly_counts.setLength(num_q)
  for i in range(num_q):
    poly_counts[i] = 4  # all quads

  poly_connects = om2.MIntArray()
  poly_connects.setLength(num_q * 4)
  q = topology.quads
  for i in range(num_q * 4):
    poly_connects[i] = q[i]

  fn = om2.MFnMesh()
  fn.create(points, poly_counts, poly_connects)
  return fn, poly_counts


def _set_uvs(fn, poly_counts, uv, uv_set=None):
  """One UV per face-vertex (handles seams correctly); ``uv`` is flat
  [u,v, ...] in face-vertex order. ``uv_set`` None = the default set."""
  num_fv = len(uv) // 2
  us = om2.MFloatArray(); us.setLength(num_fv)
  vs = om2.MFloatArray(); vs.setLength(num_fv)
  for i in range(num_fv):
    us[i] = uv[i * 2]
    vs[i] = uv[i * 2 + 1]
  uv_counts = om2.MIntArray(); uv_counts.copy(poly_counts)
  uv_ids = om2.MIntArray(); uv_ids.setLength(num_fv)
  for i in range(num_fv):
    uv_ids[i] = i
  if uv_set is None:
    fn.setUVs(us, vs)
    fn.assignUVs(uv_counts, uv_ids)
  else:
    uv_set = fn.createUVSet(uv_set)
    fn.setUVs(us, vs, uv_set)
    fn.assignUVs(uv_counts, uv_ids, uv_set)


def _named(fn, name):
  shape_path = fn.getPath(); shape_path.pop()
  return mc.rename(om2.MFnDagNode(shape_path.node()).name(), name)


def build_shape(topology, verts_flat, name):
  """Geometry only (no UVs, no materials): a blendShape target in the making.
  Returns the transform name."""
  fn, _counts = _create(topology, verts_flat)
  return _named(fn, name)


def build_mesh(topology, verts_flat, name="gnm_head"):
  """Create the quad mesh, assign UVs + per-component materials, soft-shade.

  Two UV sets: the default one is GNM's classic layout, where every part
  shares the 0-1 square (what the bundled textures and masks use); ``udim``
  gives each part its own tile, for painting textures without overlaps.

  Returns the transform name.
  """
  fn, poly_counts = _create(topology, verts_flat)
  _set_uvs(fn, poly_counts, topology.quad_uvs)
  if topology.quad_uvs_udim:
    _set_uvs(fn, poly_counts, topology.quad_uvs_udim, UDIM_SET)
  transform = _named(fn, name)

  _assign_materials(transform, topology)

  # Soft normals but keep hard part boundaries (eyes/teeth) via 60-deg angle.
  mc.polySoftEdge(transform, angle=60, constructionHistory=False)
  mc.select(transform, replace=True)
  return transform


def _assign_materials(transform, topology):
  # Face index == quad index (we built purely from quads).
  assigned = set()
  for name, quad_idx in topology.components:
    sg = material.get_or_create(name)
    faces = ["%s.f[%d]" % (transform, i) for i in quad_idx]
    if faces:
      mc.sets(faces, edit=True, forceElement=sg)
      assigned.update(quad_idx)
  # Any unassigned faces -> skin, so nothing stays on the default SG.
  leftover = [i for i in range(topology.num_quads) if i not in assigned]
  if leftover:
    sg = material.get_or_create("skin")
    mc.sets(["%s.f[%d]" % (transform, i) for i in leftover],
              edit=True, forceElement=sg)


def set_points(transform, verts_flat):
  """Push new vertex positions into an existing GNM mesh (topology unchanged)."""
  sel = om2.MSelectionList(); sel.add(transform)
  fn = om2.MFnMesh(sel.getDagPath(0))
  n = len(verts_flat) // 3
  if fn.numVertices != n:
    raise ValueError("vertex count mismatch: %d vs %d" % (fn.numVertices, n))
  fn.setPoints(_points(verts_flat), om2.MSpace.kObject)
