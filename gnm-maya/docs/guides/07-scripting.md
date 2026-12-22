# 7. Scripting

Everything the panel does is available from Python. Run these in Maya's
Script Editor (Python tab). The package never imports numpy, so it also
runs under `mayapy` once the first-run setup has been done.

## Create

```python
import gnm_maya

head = gnm_maya.generate_head()             # random head
head = gnm_maya.generate_head(seed=7, identity_scale=1.0, name="gnm_head")
tmpl = gnm_maya.generate_template()         # neutral template head
body = gnm_maya.generate_body(seed=7)       # random GNM Body

panel = gnm_maya.show_ui()                  # panel on the selected GNM mesh
panel = gnm_maya.show_ui(new="body")        # new body ("head" for a head)
```

Each `generate_*` call returns a `GnmHead` controller. `generate_body()`
needs the body model: download it once with the panel's **Body** button,
otherwise it raises "The GNM Body model is not installed yet."

## The controller

One class drives both models.

```python
from gnm_maya.core.head import GnmHead, find_heads, kind_of

head = GnmHead()                    # new template head
body = GnmHead(kind="body")         # new template body
body = GnmHead(name="hero", kind="body")

find_heads()                        # all GNM meshes in the scene
find_heads(selected_only=True)
kind_of("gnm_body")                 # "head" or "body"
again = GnmHead.adopt("gnm_body")   # controller for an existing mesh
```

| Attribute | What |
| --- | --- |
| `head.kind` | `"head"` or `"body"` |
| `head.transform` | Name of the Maya mesh |
| `head.identity`, `head.expression` | Coefficient lists |
| `head.rotations` | One `[rx, ry, rz]` per joint (radians) |
| `head.translation` | `[tx, ty, tz]` |
| `head.topology.meta` | Model facts: `"joint_names"`, `"identity_groups"`, `"expression_groups"`, `"semantic"`, … |

## Set values

```python
head.set_identity(0, 2.0)                    # identity coefficient 0
head.set_expression(5, 3.0)                  # expression coefficient 5
head.set_expression(5, 3.0, symmetry=True)   # and its left/right twin
head.set_translation(1, 0.1)                 # axis 0/1/2 = x/y/z

joints = head.topology.meta["joint_names"]   # neck, head, left_eye, right_eye
head.set_rotation(joints.index("left_eye"), 1, 0.3)       # joint, axis, rad

joints = body.topology.meta["joint_names"]   # 64 names
body.set_rotation(joints.index("left_arm"), 2, 0.5, symmetry=True)
```

Every mode is reachable by its global index, whatever the panel shows:

```python
head.set_expression(97, 2.0)    # 98th expression mode
head.set_identity(200, -1.5)    # a fine teeth-region identity mode
```

To batch several edits and redraw once, pass `update=False` and finish with
`head.refresh()`.

On a body, the panel's bone-length sliders are in standard deviations. The
stored value is the slider value times `body.identity_unit[i]`:

```python
i = body.skeleton["indices"][0]
body.set_identity(i, 1.0 * body.identity_unit[i])   # +1 standard deviation
```

## Randomize and reset

```python
head.randomize_identity(scale=1.0, seed=None)
head.randomize_expression(scale=1.0, seed=None, symmetric=False)
head.randomize_pose(scale=0.3, seed=None, symmetric=False)
head.randomize_zones("identity", ["nose", "jaw"], scale=1.0)   # masked

head.reset_identity(); head.reset_expression()
head.reset_pose(); head.reset_translation()
head.reset_all()
```

Zone names: `nose`, `mouth`, `jaw`, `brows`, `eyes`, `ears`, `back_head`.

## Sample, describe, face on a body

```python
sem = head.topology.meta["semantic"]    # "gender", "ethnicity", "expression"
head.semantic_identity(gender=0, ethnicity=2, seed=None, strength=1.0)
head.semantic_expression(sem["expression"].index("happy"))
head.describe("a very happy asian woman, winking left")

mm = body.face_from_head(head.identity)   # put a GNM Head face on a body
```

`semantic_identity` and `semantic_expression` take indices into the lists
in `sem`. On a body, `semantic_identity` and `describe` change the face
only. `face_from_head` returns how far (mean, in mm) the body's face modes
alone were from that face before the sculpt layer made up the rest.

## Rig, animate, export

```python
from gnm_maya.scene import rig, animate, export_fbx

r = rig.bake_rig(head, shapes="arkit", visemes=True)   # returns the mesh
r = rig.bake_rig(body, shapes="openxr", num_modes=0, name="hero_rig")
```

`shapes` is `"semantic"` (20 named expressions), `"arkit"` (52),
`"openxr"` (68) or `"none"`. `num_modes` adds the first N basis modes of
each region.

```python
# Put the live body's pose on its rig (what the Pose tab shows).
rig.set_pose(r, body.topology.meta["joint_names"], body.rotations)
rig.control_joints(r)        # {GNM joint name: Maya joint}, twists left out

animate.idle(r, start=1, end=240, blinks=True, sway=True, seed=0)
animate.lip_sync(r, cues)    # cues: Rhubarb's "mouthCues" list
export_fbx.export_rigged_fbx(r, path=None)   # returns the .fbx path
```

`rig.set_pose(transform, joint_names, rotations)` takes GNM rotations: one
axis-angle vector per joint, in the model's own frame and order.

## Presets and crowds

```python
from gnm_maya.scene import presets, crowd

presets.save_preset(head, "my_face")
presets.load_preset(head, "my_face")    # raises on a head/body mismatch
presets.list_presets()
presets.delete_preset("my_face")

crowd.generate_crowd(count=10, columns=5, spacing=0.5, identity_scale=1.0,
                     expression_scale=0.0, seed=None, bake=False)
```

## Tool functions

```python
gnm_maya.add_shelf_button()      # GNM button on the active shelf
gnm_maya.check_updates()         # Google's GNM code
gnm_maya.check_tool_updates()    # this tool
gnm_maya.run_gui_test()
gnm_maya.show_licenses()
gnm_maya.__version__
```

## What you get

- The same results as the panel, reproducible with `seed`.
- Controllers that keep working after the scene is saved and reopened:
  call `GnmHead.adopt(name)`.

## If something goes wrong

- **"The GNM Body model is not installed yet."** Open the panel and click
  **Body** in the **Create** tab once.
- **"That preset was saved from a GNM head; this is a GNM body."** Presets
  are per model.
- **`ImportError: No module named gnm_maya`** under `mayapy`: add
  `<...>/gnm-maya/scripts` to `sys.path` first.
- Errors are raised as normal Python exceptions; actions are logged with a
  `[GNM]` prefix.
