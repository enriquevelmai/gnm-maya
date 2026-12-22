"""Headless validation under mayapy of the quad/material/expression pipeline.

    mayapy -c "import sys; sys.path.insert(0, r'<module>/scripts'); \
               from gnm_maya import smoke_test; smoke_test.run_headless()"
"""

from __future__ import annotations

import sys


def _poly0_vert_count(name):
  import maya.api.OpenMaya as om2
  sel = om2.MSelectionList(); sel.add(name)
  fn = om2.MFnMesh(sel.getDagPath(0))
  return fn.polygonVertexCount(0), fn.numUVs(), fn.numVertices


def _sum_points(name):
  import maya.api.OpenMaya as om2
  sel = om2.MSelectionList(); sel.add(name)
  fn = om2.MFnMesh(sel.getDagPath(0))
  pts = fn.getPoints()
  # Sum all vertices so localized deformations (e.g. one eye region) register.
  return sum(p.x + p.y + p.z for p in pts)


def _world_points(name):
  import maya.api.OpenMaya as om2
  sel = om2.MSelectionList(); sel.add(name)
  return om2.MFnMesh(sel.getDagPath(0)).getPoints(om2.MSpace.kWorld)


def _check_body(mc):
  """GNM Body: mesh, identity, the head's face tools, the twist-joint rig.
  Skipped where the body model is not installed (it is an optional download).
  """
  from gnm_maya.services import bootstrap
  if not bootstrap.body_available():
    print("[skip] GNM Body model not installed: body checks not run")
    return
  import random
  from gnm_maya.core.head import GnmHead, kind_of
  from gnm_maya.scene import animate, rig

  body = GnmHead(name="gnm_smoke_body", kind="body")
  name = body.transform
  meta = body.topology.meta
  assert mc.polyEvaluate(name, vertex=True) == meta["num_vertices"] == 37105
  assert mc.polyEvaluate(name, face=True) == 37000, "body faces"
  assert "udim" in (mc.polyUVSet(name, query=True, allUVSets=True) or [])
  assert kind_of(name) == "body" and GnmHead.adopt(name).kind == "body"
  joints = meta["joint_names"]
  assert len(joints) == 64 and "hips" in joints, "body joints"
  print("[ok] body mesh: %d verts, %d joints, state round trip"
        % (meta["num_vertices"], len(joints)))

  # Identity: bone lengths are drawn together and stay human.
  body.randomize_identity(scale=1.0, seed=3)
  bones = body.skeleton["indices"]
  assert max(abs(body.identity[i]) for i in bones) < 1.0, "bone lengths"
  box = mc.exactWorldBoundingBox(name)
  assert 1.3 < box[4] - box[1] < 2.1, "body height %.2f m" % (box[4] - box[1])
  # A sampled face changes the face coefficients and nothing else.
  before = list(body.identity)
  if meta.get("semantic", {}).get("available"):
    body.semantic_identity(0, 0, seed=1)
    lo, hi = [(a, b) for label, a, b in meta["identity_groups"]
              if label == "face"][0]
    changed = [i for i, (a, b) in enumerate(zip(before, body.identity))
               if abs(a - b) > 1e-6]
    assert changed and all(i >= lo for i in changed) and \
        not set(changed) & set(bones), "a sampled face must leave the body"
    assert body.sculpt, "the face keeps a residual layer"
  print("[ok] body identity: skeleton sampling, face from GNM Head's sampler")

  # Symmetry mirrors a limb across the body (bone frames differ per side).
  body.reset_all()
  arm = joints.index("left_arm")
  for axis, value in enumerate((0.3, -0.4, 0.5)):
    body.set_rotation(arm, axis, value, symmetry=True, update=False)
  body.refresh()
  box = mc.exactWorldBoundingBox(name)
  assert abs(box[0] + box[3]) < 0.004, "mirrored arms: %s" % (box,)
  print("[ok] body pose: symmetry mirrors the arms")

  # Rig: 88 skinning joints (64 + limb twists), and Maya's skinning gives
  # the mesh GNM computes, twists included.
  rng = random.Random(5)
  body.rotations = [[rng.gauss(0.0, 0.5) for _ in range(3)] for _ in joints]
  body.rotations[joints.index("left_hand")] = [0.0, 0.0, 1.3]
  body.rotations[joints.index("right_arm")] = [0.2, 0.1, -1.1]
  body.refresh()
  rig_name = rig.bake_rig(body, shapes="openxr", name="gnm_smoke_body_rig")
  skin = [n for n in mc.listHistory(rig_name)
          if mc.nodeType(n) == "skinCluster"][0]
  assert len(mc.skinCluster(skin, query=True, influence=True)) == 88, \
      "skinning joints"
  rig.set_pose(rig_name, joints, body.rotations)
  worst = max((p - q).length() for p, q in zip(_world_points(name),
                                               _world_points(rig_name)))
  assert worst < 5e-5, "rig differs from GNM by %.3f mm" % (worst * 1000)
  print("[ok] body rig: 88 joints, matches GNM's skinning (%.4f mm)"
        % (worst * 1000))

  # A tracked performance keys the face, neck, head and eyes; the body
  # stays where it stands and gets no camera.
  xr = meta["openxr_names"]
  n = 6
  perf = {
      "openxr_names": xr, "fps": 24.0, "focal": 1200.0,
      "image_size": [960, 540], "valid": [True] * n,
      "openxr": [[i / float(n - 1) if c == xr.index("jaw_drop") else 0.0
                  for c in range(68)] for i in range(n)],
      "rotations": [[[0.0, 0.05 * i, 0.0]] * 4 for i in range(n)],
      "translation": [[0.01 * i, 0.0, -0.5] for i in range(n)],
  }
  mc.currentUnit(time="film")
  first, last, cam = animate.apply_performance(rig_name, perf, start_frame=1)
  assert cam is None, "a body rig gets no matching camera"
  assert mc.keyframe(rig_name + "_neck", attribute="rotateX", query=True)
  assert not mc.keyframe(rig_name + "_hips", query=True), "hips keyed"
  mc.currentTime(last)
  blend = animate.blendshape_of(rig_name)
  assert abs(mc.getAttr(blend + ".jaw_drop") - 1.0) < 1e-4, "jaw_drop key"
  print("[ok] body rig: video performance keyed on face and neck")

  try:
    try:
      from PySide6 import QtWidgets
    except ImportError:
      from PySide2 import QtWidgets
    if isinstance(QtWidgets.QApplication.instance(), QtWidgets.QApplication):
      from gnm_maya.ui import panel as ui
      p = ui.GnmPanel(parent=None, adopt_transform=name)
      assert p.tabs.count() == 5 and p.pose_part.count() == 7, "body panel"
      p._randomize_kind("identity")
      p._reset_all()
      p.close(); p.deleteLater()
      print("[ok] GnmPanel builds on a body (5 tabs, pose by part)")
  except ImportError:
    pass
  mc.delete(name, rig_name)
  mc.delete(mc.ls(rig_name + "_*", type="joint") or [])


def run_headless():
  """Entry point for CI: create the GUI QApplication BEFORE Maya standalone
  initializes (the other order aborts), then run the full test."""
  import sys as _sys
  try:
    from PySide6 import QtWidgets
  except ImportError:
    from PySide2 import QtWidgets
  QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
  try:
    _sys.stdout.reconfigure(line_buffering=True)
  except Exception:
    pass
  return run()


def run():
  import maya.standalone
  maya.standalone.initialize(name="python")
  try:
    from maya import cmds as mc
    from gnm_maya.core.head import GnmHead
    from gnm_maya.core import worker

    mc.file(new=True, force=True)

    head = GnmHead(name="gnm_smoke")
    name = head.transform
    assert mc.objExists(name), "mesh not created"

    faces = mc.polyEvaluate(name, face=True)
    verts = mc.polyEvaluate(name, vertex=True)
    exp_q = head.topology.num_quads
    assert faces == exp_q, "face count %d != quads %d" % (faces, exp_q)
    print("[ok] quad mesh: %d verts, %d faces" % (verts, faces))

    vcount, nuv, nv = _poly0_vert_count(name)
    assert vcount == 4, "polygon 0 is not a quad (has %d verts)" % vcount
    assert nuv > 0, "no UVs assigned"
    print("[ok] topology is quads + %d UVs" % nuv)

    for sg in ("gnm_skin_matSG", "gnm_left_eye_matSG", "gnm_tongue_matSG"):
      assert mc.objExists(sg), "missing shading group %s" % sg
    print("[ok] per-part materials assigned")

    # expression must move geometry
    before = _sum_points(name)
    head.set_expression(0, 6.0)
    after_expr = _sum_points(name)
    assert abs(after_expr - before) > 1e-4, "expression did not change mesh"
    print("[ok] expression drives mesh (delta=%.4f)" % (after_expr - before))

    # identity must move geometry
    head.reset_all()
    base = _sum_points(name)
    head.set_identity(0, 6.0)
    after_id = _sum_points(name)
    assert abs(after_id - base) > 1e-4, "identity did not change mesh"
    print("[ok] identity drives mesh (delta=%.4f)" % (after_id - base))

    # area mask: randomize_range must touch ONLY the given region's coeffs
    head.reset_all()
    groups = head.topology.meta.get("identity_groups", [])
    assert groups, "no identity groups in topology meta"
    label, start, end = groups[0]
    head.randomize_range("identity", start, end, scale=1.0, seed=7)
    inside = any(abs(x) > 1e-9 for x in head.identity[start:end + 1])
    outside = all(abs(head.identity[i]) < 1e-9
                  for i in range(len(head.identity))
                  if not (start <= i <= end))
    assert inside, "area randomize left the masked region untouched"
    assert outside, "area randomize leaked outside the mask"
    head.clear("identity", range(start, end + 1))
    assert all(abs(x) < 1e-9 for x in head.identity), "area clear incomplete"
    print("[ok] area mask randomize/reset confined to '%s' [%d..%d]"
          % (label, start, end))

    # feature-zone randomize (worker roundtrip; confinement is unit-tested
    # in external/_zones — here we verify the wiring end to end)
    head.reset_all()
    head.randomize_zones("identity", ["nose"], scale=1.0, seed=3)
    assert any(abs(x) > 1e-6 for x in head.identity), \
        "zone randomize produced no coefficients"
    zoned = _sum_points(name)
    head.randomize_zones("identity", ["nose"], scale=0.0)  # zone reset
    print("[ok] feature-zone randomize + reset roundtrip (delta=%.4f)"
          % (zoned - base))

    # painted zone maps: Maya colour set <-> float32 file <-> solver
    import os
    import tempfile
    from gnm_maya.scene import zones as zn
    from gnm_maya.core import settings as _settings
    _settings_dir = _settings.zones_dir()
    nv = head.topology.num_vertices
    paint = [1.0 if i % 7 == 0 else 0.0 for i in range(nv)]  # fake strokes
    zn.write_colorset(name, zn.PREFIX + "smoketest", paint)
    back = zn.read_colorset(name, zn.PREFIX + "smoketest")
    assert sum(abs(a - b) for a, b in zip(paint, back)) < 1e-3, \
        "colour set roundtrip lost the painted weights"
    zn.save_paint(head, "smoketest")
    assert os.path.isfile(zn.map_path("smoketest")), "map file not written"
    head.reset_all()
    import maya.api.OpenMaya as om2

    def _pts():
      sel = om2.MSelectionList()
      sel.add(name)
      return [(p.x, p.y, p.z)
              for p in om2.MFnMesh(sel.getDagPath(0)).getPoints()]

    before = _pts()
    head.randomize_zones("identity", [], scale=1.0, seed=2,
                         maps=[zn.map_path("smoketest")])
    assert any(abs(x) > 1e-6 for x in head.identity), (
        "painted-map randomize produced nothing")
    assert head.sculpt is not None and len(head.sculpt) == 3 * nv, (
        "exact-mask sculpt layer missing")
    after = _pts()
    painted_ids = {k for k, wv in enumerate(paint) if wv > 0.5}
    moved_in = max(abs(a - b) for k in painted_ids
                   for a, b in zip(after[k], before[k]))
    moved_out = max(abs(a - b) for k in range(nv) if k not in painted_ids
                    for a, b in zip(after[k], before[k]))
    assert moved_in > 1e-4, "painted vertices did not move"
    assert moved_out < 1e-6, "UNPAINTED vertices moved by %.2e" % moved_out
    print("[ok] painted map is exact: painted moved %.4f, unpainted %.1e"
          % (moved_in, moved_out))
    # repeated masked clicks RE-ROLL the area; they must not pile up
    mags = []
    for k in range(6):
      head.randomize_zones("identity", [], scale=1.0, seed=10 + k,
                           maps=[zn.map_path("smoketest")])
      mags.append(max(abs(v) for v in head.sculpt))
    assert mags[-1] < 3.0 * max(mags[:2]) + 1e-6, (
        "masked randomize accumulates: %s" % ["%.4f" % m for m in mags])
    print("[ok] repeated masked randomize does not accumulate (%s)"
          % " ".join("%.3f" % m for m in mags))
    # the layer persists on the mesh and comes back on adopt
    head._save_state()
    twin = GnmHead.adopt(name)
    assert twin.sculpt is not None and len(twin.sculpt) == 3 * nv, (
        "sculpt layer not restored on adopt")
    head.randomize_identity(scale=0.5, seed=3)  # whole-head op
    assert head.sculpt is None, "unmasked randomize should drop the sculpt layer"
    head.randomize_zones("identity", [], scale=1.0, seed=4,
                         maps=[zn.map_path("smoketest")])
    assert head.sculpt is not None
    head.reset_all()
    assert head.sculpt is None, "reset_all should drop the sculpt layer"
    w = worker.get_worker().zone_weights(["ears"],
                                         maps=[zn.map_path("smoketest")])
    assert len(w) == nv and max(w) > 0.99, "zone_weights preview op failed"
    # selection-based painting (soft selection off here -> weights of 1)
    mc.select(["%s.vtx[%d]" % (name, i) for i in range(0, 300)], replace=True)
    painted = zn.apply_selection(head, "smoketest", "replace")
    assert painted == 300, "apply_selection painted %d, expected 300" % painted
    mc.select(["%s.vtx[%d]" % (name, i) for i in range(0, 100)], replace=True)
    painted = zn.apply_selection(head, "smoketest", "remove")
    assert painted == 200, "remove selection left %d, expected 200" % painted
    mc.select(clear=True)
    # texture preview: UV-space PNG on a temporary lambert (VP2-safe)
    png = zn.preview_mask(head, ["nose"], maps=[zn.map_path("smoketest")])
    assert os.path.isfile(png) and os.path.getsize(png) > 1000, "mask PNG missing"
    assert (mc.sets(zn.PAINT_SG, query=True) or []),         "preview did not swap to the display material"
    assert mc.listConnections("gnm_paintDisplay_mat.color", source=True),         "mask texture not connected to the display material"
    zn.clear_mask_preview(head)
    assert (mc.sets("gnm_skin_matSG", query=True) or []),         "per-part materials not restored after preview"
    zn.delete_map("smoketest")
    head.reset_all()
    print("[ok] painted zone map: colour set/selection -> file -> solver -> texture preview")

    # thumbnail render op (drives the Variants contact sheet)
    png = os.path.join(tempfile.gettempdir(), "gnm_smoke_thumb.png")
    from gnm_maya.core import worker as _worker_mod
    _worker_mod.get_worker().render(png, identity=head.identity, size=96)
    assert os.path.isfile(png) and os.path.getsize(png) > 1000, \
        "render op produced no thumbnail"
    os.remove(png)
    print("[ok] worker render op writes thumbnails")

    # ARKit bake: the full 52, built from GNM's own OpenXR shapes
    meta_rig = _worker_mod.get_worker().bake(identity=head.identity,
                                             shapes="arkit")
    names = {t["name"] for t in meta_rig["targets"]}
    assert len(names) == 52, "expected 52 ARKit targets, got %d" % len(names)
    for expect in ("eyeBlinkLeft", "eyeBlinkRight", "mouthSmileLeft",
                   "mouthSmileRight", "mouthPucker", "cheekPuff",
                   "tongueOut", "jawOpen", "eyeLookOutLeft", "browInnerUp"):
      assert expect in names, "missing ARKit target %s (have %s)" % (
          expect, sorted(names))
    print("[ok] ARKit bake: %d targets" % len(names))

    # Second UV set: one UDIM tile per part.
    assert "udim" in (mc.polyUVSet(name, query=True, allUVSets=True) or []), \
        "udim UV set missing"
    assert mc.polyUVSet(name, query=True, currentUVSet=True)[0] != "udim", \
        "the classic layout must stay the current UV set"
    print("[ok] udim UV set present, classic layout still current")

    # OpenXR rig + a tracked performance (synthetic: 12 video frames at 12
    # fps, one of them without a face) keyed on it.
    from gnm_maya.scene import animate as _animate, rig as _rig
    head.reset_all()
    xr = head.topology.meta["openxr_names"]
    assert len(xr) == 68, "expected 68 OpenXR names, got %d" % len(xr)
    rig_name = _rig.bake_rig(head, shapes="openxr", name="gnm_smoke_xr")
    blend = _animate.blendshape_of(rig_name)
    assert set(xr) <= set(_animate.target_names(blend)), "OpenXR targets missing"
    n = 12
    jaw = xr.index("jaw_drop")
    perf = {
        "openxr_names": xr, "fps": 12.0, "focal": 1200.0,
        "image_size": [960, 540], "valid": [i != 5 for i in range(n)],
        "openxr": [[i / float(n - 1) if c == jaw else 0.0
                    for c in range(68)] for i in range(n)],
        "rotations": [[[0.0, 0.02 * i, 0.0]] + [[0.0, 0.0, 0.0]] * 3
                      for i in range(n)],
        "translation": [[0.001 * i, 0.0, -0.5] for i in range(n)],
    }
    mc.currentUnit(time="film")
    first, last, cam = _animate.apply_performance(rig_name, perf,
                                                  start_frame=10)
    assert (first, last) == (10.0, 32.0), "frame range %s-%s" % (first, last)
    mc.currentTime(last)
    assert abs(mc.getAttr(blend + ".jaw_drop") - 1.0) < 1e-4, "jaw_drop key"
    ry = mc.getAttr(rig_name + "_neck.rotateY")
    assert abs(ry - 57.29578 * 0.22) < 1e-3, "neck rotation key: %s" % ry
    mc.currentTime(first)
    moved = mc.getAttr(rig_name + "_neck.translateX")
    mc.currentTime(last)
    assert abs(mc.getAttr(rig_name + "_neck.translateX") - moved - 0.011) \
        < 1e-5, "root translation is relative to the first frame"
    assert not mc.keyframe(blend, attribute="tongue_out", query=True), \
        "unused shapes must stay unkeyed"
    assert cam and abs(mc.getAttr(cam + ".translateZ") - 0.5) < 1e-6, "camera"
    mc.delete(rig_name, cam)
    mc.delete(mc.ls(rig_name + "_*", type="joint") or [])
    print("[ok] OpenXR rig + video performance keyed (%d-%d)" % (first, last))

    # Build the real panel headlessly (mayapy ships PySide): catches missing
    # slots / broken layouts that only show up when the window is created.
    try:
      try:
        from PySide6 import QtWidgets
      except ImportError:
        from PySide2 import QtWidgets
      app = QtWidgets.QApplication.instance()
      # Creating a QApplication AFTER maya.standalone.initialize aborts the
      # process, so the runner must create it first (see run_headless below);
      # a bare QCoreApplication can't host widgets either.
      if not isinstance(app, QtWidgets.QApplication):
        raise ImportError("no GUI QApplication")
      from gnm_maya.ui import panel as ui
      p = ui.GnmPanel(parent=None, adopt_transform=name)
      assert p.tabs.count() == 5, "panel tabs: %d" % p.tabs.count()
      p._set_all_areas(False)
      p._reset_areas()            # no-op path; must exist and not raise
      p._randomize_areas("identity")  # nothing checked -> full randomize
      assert any(abs(x) > 1e-6 for x in p.head.identity),           "panel randomize no-op"
      p._reset_all()
      p.close(); p.deleteLater()
      print("[ok] GnmPanel builds headlessly (5 tabs, area actions wired)")
    except ImportError:
      print("[skip] Qt not available: panel construction not exercised")

    _check_body(mc)

    worker.shutdown_worker()
    print("SMOKE TEST PASSED")
  finally:
    try:
      from gnm_maya.core import worker
      worker.shutdown_worker()
    except Exception:
      pass
    maya.standalone.uninitialize()


if __name__ == "__main__":
  try:
    run_headless()
  except Exception as e:
    sys.stderr.write("SMOKE TEST FAILED: %s\n" % e)
    sys.exit(1)
