"""Keyframe helpers for baked GNM rigs: audio lip-sync, idle motion, and a
performance tracked from video.

Works on the blendShape + joints that scene/rig.bake_rig creates (targets are
addressed by their alias names, e.g. ``viseme_C`` or ``eyeBlinkLeft``).
"""

from __future__ import annotations

import logging
import math
import random

from maya import cmds as mc
import maya.mel as mel

logger = logging.getLogger(__name__)

VISEME_NAMES = ["viseme_B", "viseme_C", "viseme_D", "viseme_E", "viseme_F",
                "viseme_G", "viseme_H"]

_FPS = {"game": 15, "film": 24, "pal": 25, "ntsc": 30, "show": 48,
        "palf": 50, "ntscf": 60}


def scene_fps():
  unit = mc.currentUnit(query=True, time=True)
  if unit in _FPS:
    return _FPS[unit]
  try:
    return float(unit.replace("fps", ""))
  except ValueError:
    return 24.0


def blendshape_of(transform):
  nodes = mc.ls(mc.listHistory(transform) or [], type="blendShape")
  if not nodes:
    raise RuntimeError("%s has no blendShape — bake a rig first (Animate "
                       "tab)." % transform)
  return nodes[0]


def target_names(blend):
  return [a for a in (mc.aliasAttr(blend, query=True) or [])[::2]]


def _key(blend, alias, frame, value):
  mc.setKeyframe(blend, attribute=alias, time=frame, value=float(value),
                 inTangentType="linear", outTangentType="linear")


# --- lip-sync ------------------------------------------------------------------

def lip_sync(transform, cues, start_frame=None, hold_frames=1):
  """Key the rig's viseme targets from Rhubarb mouth cues.

  Each cue sets its viseme to 1 and every other viseme to 0 at the cue start
  (Rhubarb cues are contiguous, so the previous shape releases as the next
  one starts). 'A'/'X' are the closed rest pose = all visemes 0.
  Returns the number of cues keyed.
  """
  blend = blendshape_of(transform)
  have = set(target_names(blend))
  visemes = [v for v in VISEME_NAMES if v in have]
  if not visemes:
    raise RuntimeError("Rig has no viseme targets — bake it with 'Visemes' "
                       "enabled.")
  fps = scene_fps()
  start = mc.currentTime(query=True) if start_frame is None else start_frame
  n = 0
  for cue in cues:
    frame = start + float(cue["start"]) * fps
    active = "viseme_%s" % cue["value"]
    for v in visemes:
      _key(blend, v, frame, 1.0 if v == active else 0.0)
    n += 1
  if cues:  # release at the end
    end = start + float(cues[-1]["end"]) * fps + hold_frames
    for v in visemes:
      _key(blend, v, end, 0.0)
  logger.info("Lip-sync: %d cues keyed on %s", n, blend)
  return n


def attach_audio(path):
  """Load the clip into the scene and show its waveform on the time slider."""
  node = mc.sound(file=path, name="gnm_dialogue")
  try:
    slider = mel.eval("$tmp = $gPlayBackSlider")
    mc.timeControl(slider, edit=True, sound=node, displaySound=True)
  except Exception:
    pass
  return node


# --- idle motion ------------------------------------------------------------------

def idle(transform, start, end, blinks=True, sway=True, seed=0):
  """Procedural idle: periodic blinks (eyeBlink*/wink_* targets) and a gentle
  head sway on the rig's head joint. Returns the number of keys set."""
  rng = random.Random(seed)
  fps = scene_fps()
  keys = 0
  if blinks:
    blend = blendshape_of(transform)
    names = target_names(blend)
    eyes = [a for a in ("eyeBlinkLeft", "eyeBlinkRight", "wink_left",
                        "wink_right") if a in names]
    t = float(start) + rng.uniform(0.5, 2.0) * fps
    while t < end and eyes:
      close, open_ = max(2.0, fps * 0.08), max(3.0, fps * 0.14)
      for a in eyes:
        _key(blend, a, t, 0.0)
        _key(blend, a, t + close, 1.0)
        _key(blend, a, t + close + open_, 0.0)
        keys += 3
      t += rng.uniform(2.0, 5.5) * fps
  if sway:
    head = [j for j in (mc.ls(transform + "_head", type="joint") or [])]
    if head:
      j = head[0]
      t = float(start)
      while t <= end:
        for axis, amp in (("rotateX", 1.5), ("rotateY", 2.5), ("rotateZ", 1.0)):
          mc.setKeyframe(j, attribute=axis, time=t,
                         value=rng.uniform(-amp, amp),
                         inTangentType="spline", outTangentType="spline")
          keys += 1
        t += rng.uniform(1.5, 3.0) * fps
  logger.info("Idle: %d keys on %s", keys, transform)
  return keys


# --- performance from video ---------------------------------------------------

JOINTS = ("neck", "head", "left_eye", "right_eye")  # GNM's order


def _euler(rotvec, near=None):
  """GNM axis-angle -> Maya XYZ euler (radians), continuous with ``near``."""
  import maya.api.OpenMaya as om2
  angle = math.sqrt(sum(c * c for c in rotvec))
  if angle < 1e-9:
    e = om2.MEulerRotation(0.0, 0.0, 0.0)
  else:
    axis = om2.MVector(*[c / angle for c in rotvec])
    e = om2.MQuaternion(angle, axis).asEulerRotation()
  if near is not None:
    e = e.closestSolution(om2.MEulerRotation(*near))
  return (e.x, e.y, e.z)


def _rest_orientation(joint):
  """World orientation of ``joint`` at rest: its joint orients, up the chain
  (GNM Body's joints are bone-aligned; the head's are world-aligned)."""
  import maya.api.OpenMaya as om2
  m = om2.MMatrix()
  while joint and mc.nodeType(joint) == "joint":
    o = [math.radians(a) for a in mc.getAttr(joint + ".jointOrient")[0]]
    m = m * om2.MEulerRotation(*o).asMatrix()
    joint = (mc.listRelatives(joint, parent=True, fullPath=True) or [None])[0]
  return m


def _curve(node, attr, frames, values):
  """Key ``node.attr`` at whole ``frames`` in one call (replaces old keys).
  Rotations are radians, as the API expects."""
  import maya.api.OpenMaya as om2
  import maya.api.OpenMayaAnim as oma
  mc.cutKey(node, attribute=attr, clear=True)
  sel = om2.MSelectionList()
  sel.add("%s.%s" % (node, attr))
  fn = oma.MFnAnimCurve()
  fn.create(sel.getPlug(0))
  unit = om2.MTime.uiUnit()
  times = om2.MTimeArray()
  for f in frames:
    times.append(om2.MTime(float(f), unit))
  fn.addKeys(times, om2.MDoubleArray([float(v) for v in values]),
             oma.MFnAnimCurve.kTangentLinear, oma.MFnAnimCurve.kTangentLinear)


def apply_performance(transform, result, start_frame=None, camera=True):
  """Key a tracked ``result`` (services/prediction.run on a video) on a rig
  baked with the OpenXR shapes: its 68 targets, and the neck / head / eye
  joints. Returns (first frame, last frame, camera or None).

  The clip is resampled to the scene's frame rate so keys land on whole
  frames. The head starts where the rig stands, facing the camera as it did
  in the first tracked frame; ``camera`` adds the matching camera, which sees
  the head the way the video does.

  On a body rig the face and the neck / head / eyes are keyed the same way,
  but the body stays where it stands (a head moving in a video says nothing
  about the feet), so there is no matching camera.
  """
  blend = blendshape_of(transform)
  have = set(target_names(blend))
  names = [n for n in result["openxr_names"] if n in have]
  if not names:
    raise RuntimeError("That rig has no OpenXR targets. Bake it with "
                       "'OpenXR 68' face shapes.")
  joints = ["%s_%s" % (transform, j) for j in JOINTS]
  missing = [j for j in joints if not mc.objExists(j)]
  if missing:
    raise RuntimeError("Rig joint not found: %s" % missing[0])

  good = [i for i, ok in enumerate(result["valid"]) if ok]
  if len(good) < 2:
    raise RuntimeError("The face was found in fewer than two frames.")
  first, last = good[0], good[-1]
  fps, clip_fps = scene_fps(), float(result["fps"]) or 24.0
  start = (float(round(mc.currentTime(query=True))) if start_frame is None
           else float(start_frame))
  count = int(math.floor((last - first) / clip_fps * fps)) + 1

  def sample(rows, k):
    """Row at scene frame ``k``: linear between the two nearest good frames
    (also across frames where the face was lost)."""
    x = first + k * clip_fps / fps
    hi = next(i for i in good if i >= x - 1e-6)
    lo = max(i for i in good if i <= hi and i <= x + 1e-6)
    if hi == lo:
      return list(rows[lo])
    t = (x - lo) / float(hi - lo)
    return [a + (b - a) * t for a, b in zip(rows[lo], rows[hi])]

  frames = [start + k for k in range(count)]
  column = {n: i for i, n in enumerate(result["openxr_names"])}
  weights = [sample(result["openxr"], k) for k in range(count)]
  for n in names:
    vals = [w[column[n]] for w in weights]
    if max(vals) < 0.02:  # never used in this clip: keep the curve list short
      mc.cutKey(blend, attribute=n, clear=True)
      mc.setAttr("%s.%s" % (blend, n), 0.0)
      continue
    _curve(blend, n, frames, vals)

  import maya.api.OpenMaya as om2
  for j, joint in enumerate(joints):
    # The tracker's rotations are about the world axes; the joint may not be.
    to_joint = _rest_orientation(joint).inverse()
    near, rows = None, []
    for k in range(count):
      rot = om2.MVector(*sample([r[j] for r in result["rotations"]], k))
      near = _euler(list(rot * to_joint), near)
      rows.append(near)
    for a, axis in enumerate("XYZ"):
      _curve(joint, "rotate" + axis, frames, [r[a] for r in rows])

  cam = None
  if not mc.objExists(transform + "_hips"):  # a head rig: the neck is its root
    # The root moves relative to the first tracked frame, in scene units.
    rest = mc.getAttr(joints[0] + ".translate")[0]
    origin = result["translation"][first]
    moves = [sample(result["translation"], k) for k in range(count)]
    for a, axis in enumerate("XYZ"):
      _curve(joints[0], "translate" + axis, frames,
             [rest[a] + m[a] - origin[a] for m in moves])
    if camera:
      cam = _matching_camera(transform, result, origin)
  mc.playbackOptions(minTime=frames[0], maxTime=frames[-1])
  mc.currentTime(frames[0])
  logger.info("Performance: %d frames keyed on %s", count, transform)
  return frames[0], frames[-1], cam


def _matching_camera(transform, result, origin):
  """A camera standing where the video's camera was, relative to the head."""
  name = transform + "_camera"
  if mc.objExists(name):
    mc.delete(name)
  cam = mc.rename(mc.camera()[0], name)
  shape = mc.listRelatives(cam, shapes=True)[0]
  w, h = result["image_size"]
  aperture = mc.getAttr(shape + ".horizontalFilmAperture")  # inches
  mc.setAttr(shape + ".verticalFilmAperture", aperture * h / float(w))
  mc.setAttr(shape + ".focalLength",
             float(result["focal"]) / w * aperture * 25.4)
  mc.setAttr(shape + ".filmFit", 1)  # horizontal
  mc.setAttr(shape + ".nearClipPlane", 0.01)
  # GNM's camera sits at the origin looking down -Z, like Maya's default.
  mc.setAttr(cam + ".translate", *[-c for c in origin])
  return cam
