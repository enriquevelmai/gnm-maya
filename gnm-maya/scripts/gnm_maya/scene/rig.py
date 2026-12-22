"""Bake a self-sufficient, keyframable Maya rig from a GNM head or body.

Produces a new mesh with:
  - a blendShape node whose targets are face shapes (GNM's 20 named
    expressions, the 52 ARKit blendshapes or GNM's 68 OpenXR ones) and/or
    top-N raw basis modes — native, keyframable, undo-able sliders
  - GNM's skeleton, skinned with GNM's own weights: neck -> head -> eyes on
    the head; on the body its 64 joints plus the limb twist joints

The result needs no GNM runtime: it's plain Maya geometry + deformers, ready
for animation and FBX export.

GNM's pose correctives are zero in the released models, so Maya's plain
skinning reproduces GNM's own posed output.

GNM Body skins the limbs to twist joints (three along each upper arm, forearm,
thigh and shin) so a turned wrist or hip does not pinch the mesh. They are
built here as children of the limb joint and driven by plain Maya nodes, with
the same swing-twist maths as Google's ``gnm_deformation_rig.py``: animate the
64 named joints, the twists follow.
"""

from __future__ import annotations

import array
import logging
import math
import os

import maya.api.OpenMaya as om2
from maya import cmds as mc

from gnm_maya.scene import build as _build
from gnm_maya.core import meshio

logger = logging.getLogger(__name__)


def _read_verts(session_dir, fname):
  return meshio.read_vertices(os.path.join(session_dir, fname))


def _read_weights(session_dir, num_joints, num_vertices):
  w = array.array("f")
  with open(os.path.join(session_dir, "rig_skin_weights.bin"), "rb") as f:
    w.frombytes(f.read())
  if len(w) != num_joints * num_vertices:
    raise ValueError("skin weights size mismatch: %d != %d*%d"
                     % (len(w), num_joints, num_vertices))
  return w  # joint-major: w[j*V + v]


def bake_rig(head, num_modes=0, semantic=True, name=None, arkit=False,
             visemes=False, shapes=None, identity=None, sculpt=None):
  """Bake ``head`` (a GnmHead) into a rigged mesh. Returns the new transform.

  ``shapes`` picks the face targets: "semantic" (GNM's 20 named expressions),
  "arkit" (the 52 ARKit blendshapes, so mocap tools like Live Link Face can
  drive the exported rig by name), "openxr" (GNM's own 68, the ones a video
  is tracked with) or "none". Left out, the older ``semantic`` / ``arkit``
  flags decide. ``visemes`` adds the mouth-shape targets that
  scene/animate.lip_sync keys from audio. ``identity`` bakes another face
  than the head's own (a video's performer); the head's sculpt layer is then
  left out, since it belongs to the head's face, and ``sculpt`` (a residual
  file) is used in its place.
  """
  worker = head.worker
  topo = head.topology
  if shapes is None:
    shapes = "arkit" if arkit and semantic else (
        "semantic" if semantic else "none")
  meta = worker.bake(
      identity=head.identity if identity is None else identity,
      num_modes=num_modes, shapes=None if shapes == "none" else shapes,
      visemes=visemes,
      sculpt=getattr(head, "_sculpt_path", None) if identity is None
      else sculpt)
  sess = worker.session_dir
  name = name or (head.transform + "_rig")

  # --- base mesh at the baked identity (expression/pose neutral) ------------
  neutral = _read_verts(sess, "rig_neutral.bin")
  transform = _build.build_mesh(topo, neutral, name=name)
  # Maya numbers a second rig of the same head (head_rig1); its joints and
  # deformers must carry that name too, or they are not found afterwards.
  name = transform.split("|")[-1]

  # --- blendShape with one target per expression -----------------------------
  from gnm_maya.ui.progress import MayaProgress
  blend = None
  with MayaProgress("Baking GNM rig", maximum=len(meta["targets"]) + 2) as prog:
    if meta["targets"]:
      blend = mc.blendShape(transform, name=name + "_blendShape",
                              frontOfChain=True)[0]
      for i, tgt in enumerate(meta["targets"]):
        prog.set(i, "Target %d/%d: %s" % (i + 1, len(meta["targets"]),
                                          tgt["name"]))
        tgt_verts = _read_verts(sess, tgt["file"])
        tgt_transform = _build.build_shape(topo, tgt_verts,
                                           "%s_tgt_%s" % (name, tgt["name"]))
        mc.blendShape(blend, edit=True,
                        target=(transform, i, tgt_transform, 1.0))
        mc.aliasAttr(tgt["name"], "%s.w[%d]" % (blend, i))
        mc.delete(tgt_transform)  # deltas stored on the blendShape node
      logger.info("Baked %d blendshape targets on '%s'", len(meta["targets"]),
                  blend)

    # --- joints + skinning ---------------------------------------------------
    prog.set(len(meta["targets"]), "Building joints…")
    joints = _build_joints(name, meta)
    skin_joints = _build_skin_joints(name, meta, joints)

    prog.set(len(meta["targets"]) + 1, "Binding skin weights…")
    skin = mc.skinCluster(skin_joints + [transform],
                            name=name + "_skinCluster", toSelectedBones=True,
                            maximumInfluences=8, normalizeWeights=1)[0]
    _set_skin_weights(skin, transform, skin_joints, sess,
                      len(skin_joints), meta["num_vertices"])
    logger.info("Baked skinCluster '%s' with %d joints", skin,
                len(skin_joints))

  mc.select(transform, replace=True)
  return transform


def _build_joints(name, meta):
  """GNM's control joints as a Maya hierarchy; returns their names in GNM's
  order. Each joint is oriented like the model's own rotation frame (on the
  body: Z along the bone), so a GNM rotation is the joint's rotation as is."""
  orients = meta.get("joint_orientations")
  small = len(meta["joint_names"]) > 8  # a body: a hand is full of joints
  joints = []
  for j, jname in enumerate(meta["joint_names"]):
    parent = meta["joint_parents"][j]
    has_parent = parent >= 0 and parent != j
    if has_parent:
      mc.select(joints[parent], replace=True)
    else:
      mc.select(clear=True)
    joint = mc.joint(name="%s_%s" % (name, jname),
                       position=meta["joint_positions"][j])
    if orients:
      local = _matrix(orients[j])
      if has_parent:
        local = local * _matrix(orients[parent]).inverse()
      e = om2.MTransformationMatrix(local).rotation()
      mc.setAttr(joint + ".jointOrient", *[math.degrees(a) for a in e])
    if small:
      mc.setAttr(joint + ".radius", 0.01)
    joints.append(joint)
  return joints


def _matrix(columns):
  """MMatrix of a 3x3 rotation given GNM's way (columns = the axes)."""
  c = columns
  return om2.MMatrix([c[0][0], c[1][0], c[2][0], 0.0,
                      c[0][1], c[1][1], c[2][1], 0.0,
                      c[0][2], c[1][2], c[2][2], 0.0,
                      0.0, 0.0, 0.0, 1.0])


def twist_joint_name(name, row, num_control):
  """Scene name of skinning row ``row``. Rows past the control joints are
  GNM's named twist joints; a control joint that is itself un-twisted (upper
  arm, thigh) skins through a ``_twist_0`` child."""
  d = row["index"]
  return "%s_%s%s" % (name, row["name"], "" if d >= num_control else "_twist_0")


def _build_skin_joints(name, meta, joints):
  """The joints the mesh is skinned to, in the order of the weight rows.

  Without twist data (GNM Head, or rig data from an older worker) those are
  the control joints. Otherwise each twisting row becomes a child of the
  control joint it follows, turning about that joint's bone (its local Z) by
  ``scale`` times the twist of the driver joint."""
  rows = meta.get("skin_joints")
  if not rows:
    return list(joints)
  if any(r["driver"] >= 0 for r in rows):
    mc.loadPlugin("quatNodes", quiet=True)  # ships with Maya
  twist_of = {}  # (driver, axis) -> attribute holding that twist angle
  out = []
  for d, row in enumerate(rows):
    if row["driver"] < 0:
      out.append(joints[row["follow"]])
      continue
    row = dict(row, index=d)
    mc.select(joints[row["follow"]], replace=True)
    helper = mc.joint(name=twist_joint_name(name, row, len(joints)))
    mc.setAttr(helper + ".radius", 0.006)
    key = (row["driver"], tuple(round(a, 6) for a in row["axis"]))
    if key not in twist_of:
      twist_of[key] = _twist_angle(joints[row["driver"]], row["axis"])
    # A unitConversion is Maya's own "multiply an angle": one node, no units
    # trouble, present in every version.
    scale = mc.createNode("unitConversion", name=helper + "_share",
                            skipSelect=True)
    mc.setAttr(scale + ".conversionFactor", row["scale"])
    mc.connectAttr(twist_of[key], scale + ".input")
    mc.connectAttr(scale + ".output", helper + ".rotateZ")
    out.append(helper)
  return out


def _twist_angle(driver, axis):
  """Attribute with the twist of ``driver``'s rotation about ``axis`` (given
  in the driver's own frame): swing-twist decomposition. With q = (w, v) the
  rotation's quaternion, the twist is the rotation (w, (v . axis) axis),
  i.e. an angle of 2 atan2(v . axis, w)."""
  quat = mc.createNode("eulerToQuat", name=driver + "_quat", skipSelect=True)
  mc.connectAttr(driver + ".rotate", quat + ".inputRotate")
  mc.connectAttr(driver + ".rotateOrder", quat + ".inputRotateOrder")
  dot = mc.createNode("vectorProduct", name=driver + "_alongBone",
                        skipSelect=True)
  mc.setAttr(dot + ".operation", 1)  # dot product
  for a, c in zip("XYZ", axis):
    mc.connectAttr("%s.outputQuat%s" % (quat, a), "%s.input1%s" % (dot, a))
    mc.setAttr("%s.input2%s" % (dot, a), c)
  unit = mc.createNode("quatNormalize", name=driver + "_twistQuat",
                         skipSelect=True)
  mc.setAttr(unit + ".inputQuatX", 0.0)
  mc.setAttr(unit + ".inputQuatY", 0.0)
  mc.connectAttr(dot + ".outputX", unit + ".inputQuatZ")
  mc.connectAttr(quat + ".outputQuatW", unit + ".inputQuatW")
  euler = mc.createNode("quatToEuler", name=driver + "_twist",
                          skipSelect=True)
  mc.connectAttr(unit + ".outputQuat", euler + ".inputQuat")
  return euler + ".outputRotateZ"


def control_joints(transform):
  """{GNM joint name: scene joint} of a baked rig's animatable joints."""
  prefix = transform.split("|")[-1] + "_"
  out = {}
  for j in mc.ls(prefix + "*", type="joint") or []:
    short = j[len(prefix):]
    if "_twist_" not in short:
      out[short] = j
  return out


def set_pose(transform, joint_names, rotations):
  """Pose a baked rig with GNM rotations (axis-angle per joint, in the model's
  own frame and order): what the panel's Pose tab shows, on the rig."""
  joints = control_joints(transform)
  for jname, rot in zip(joint_names, rotations):
    angle = math.sqrt(sum(c * c for c in rot))
    e = om2.MEulerRotation(0.0, 0.0, 0.0)
    if angle > 1e-9:
      e = om2.MQuaternion(
          angle, om2.MVector(*[c / angle for c in rot])).asEulerRotation()
    if jname in joints:
      mc.setAttr(joints[jname] + ".rotate", *[math.degrees(a) for a in e])


def _set_skin_weights(skin, transform, joints, session_dir, num_joints,
                      num_vertices):
  """Bulk-load GNM's (J, V) weights into the skinCluster via the API."""
  w = _read_weights(session_dir, num_joints, num_vertices)

  sel = om2.MSelectionList()
  sel.add(skin)
  sel.add(transform)
  skin_obj = sel.getDependNode(0)
  dag = sel.getDagPath(1)
  dag.extendToShape()

  import maya.api.OpenMayaAnim as oma
  fn = oma.MFnSkinCluster(skin_obj)

  # Influence order in the cluster may differ from our joint order — map it.
  influences = [p.partialPathName() for p in fn.influenceObjects()]
  inf_index = {n: i for i, n in enumerate(influences)}
  order = [inf_index[j] for j in joints]

  # Vertex-major weight array in the cluster's influence order.
  flat = om2.MDoubleArray(num_vertices * num_joints, 0.0)
  for j in range(num_joints):
    dst = order[j]
    base = j * num_vertices
    for v in range(num_vertices):
      flat[v * num_joints + dst] = w[base + v]

  comps = om2.MFnSingleIndexedComponent()
  comp_obj = comps.create(om2.MFn.kMeshVertComponent)
  comps.addElements(list(range(num_vertices)))

  inf_indices = om2.MIntArray(list(range(num_joints)))
  # GNM's weights already add up to one (to float precision): written as
  # they are, without Maya renormalizing them and warning about it.
  mc.setAttr(skin + ".normalizeWeights", 0)
  fn.setWeights(dag, comp_obj, inf_indices, flat, normalize=False)
  mc.setAttr(skin + ".normalizeWeights", 1)
