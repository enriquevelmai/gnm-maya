# 5. Rig and export

**Bake Rig** turns the live head or body into a normal Maya asset: a mesh
with a blendShape for the face and a skeleton skinned with GNM's own
weights. The result needs no GNM runtime and exports to FBX.

Everything here is in the panel's **Animate** tab.

![The Animate tab on a body](../img/panel_body_animate.png)

## Bake a rig

1. Shape the head or body first. The rig is baked with the identity it has
   now; its expression and pose are not baked in.
2. In **Animate ▸ Bake Rig**, pick the **Face shapes**:

   | Choice | Targets | Use it for |
   | --- | --- | --- |
   | **20 named expressions** | happy, wink_left, … | Hand keying |
   | **ARKit 52** | eyeBlinkLeft, jawOpen, mouthSmileLeft, … | Live Link Face and other face mocap |
   | **OpenXR 68** | GNM's own set | What **From Video…** keys |
   | **None** | no face shapes | Joints only |

3. Leave **Visemes (lip-sync)** checked if you want **Lip Sync**. It adds
   seven mouth shapes, `viseme_B` … `viseme_H`.
4. Optional: set **Basis modes / region** to N to also add the first N raw
   expression modes of each region as targets (`left_eye_region_000`, …).
   0 = none.
5. Click **Bake Rig**.

A new mesh named `<mesh>_rig` is created and selected. Your live head or
body stays as it is, so you can keep editing it and bake again.

The ARKit shapes are built from GNM v4's own artist-made shapes for each
facial action; the eyeLook shapes also turn the eyeball. The face shapes
work on a body exactly as on a head.

## The joints

Joints are named `<rig>_<joint>`, for example `gnm_head_rig_neck`.

**Head rig**: `neck` → `head` → `left_eye`, `right_eye`.

**Body rig**: GNM Body's 64 joints, plus the limb twist joints — 88
skinning joints in total, with Google's own weights.

- The twist joints sit under the limb joints: three along each upper arm,
  forearm, thigh and shin, plus a `_twist_0` joint under each upper arm
  and thigh. They stop the mesh pinching when a wrist or hip turns.
- You do not animate them. They are driven by plain Maya nodes (from the
  `quatNodes` plug-in, which ships with Maya) that reproduce Google's
  swing-twist rig. Animate the 64 named joints and the twists follow.
- Each joint is oriented like the model's own frame: on the body, Z runs
  along the bone.
- Maya's skinning matches GNM's own posed mesh to under 0.001 mm at random
  poses.

## Lip sync from audio

1. Bake a rig with **Visemes (lip-sync)** checked, and keep it selected.
2. Move the time slider to where the dialogue should start.
3. In **Animate ▸ Lip Sync**, click the folder button and pick a `.wav` or
   `.ogg` file.
4. Optional: type the spoken words into **Text**. It improves the timing.
5. Click **Generate Keys**. The first time, accept the Rhubarb Lip Sync
   download (~85 MB, MIT licence).

The viseme targets are keyed cue by cue and the audio is put on the time
slider.

## Idle motion

1. Select a baked rig and set the playback range.
2. Open the **Idle motion** frame.
3. Check **Blinks** and/or **Head sway**.
4. Click **Add Idle Keys**.

Blinks use the `eyeBlinkLeft`/`eyeBlinkRight` shapes (**ARKit 52**) or
`wink_left`/`wink_right` (**20 named expressions**), so bake the rig with
one of those two sets.

## Export to FBX

1. Select the baked rig.
2. Click **Animate ▸ Export ▸ Export Rig (FBX)…** (or
   **GNM ▸ Export Selected Rig (FBX)**).
3. Choose the file. The folder is remembered; the default is
   `~/Documents/maya/gnm_exports`.

The FBX holds the mesh, the blendShape targets, the skin and the joints —
on a body, all 88.

The twist joints are driven by Maya nodes, which FBX does not carry. For a
body, either bake the animation onto the twist joints before you export
(for example with Maya's **Edit ▸ Keys ▸ Bake Simulation**), or rebuild the
twist in your engine.

## Static copy

**Animate ▸ Export ▸ Static Copy** duplicates the current head or body as
a plain mesh named `<mesh>_copy`, with no link to GNM. Use it to keep a
variant.

## Many heads at once

**GNM ▸ Generate Crowd...** lays out random heads on a grid: **Heads**,
**Columns**, **Spacing**, **Identity scale**, **Expression scale**, and
**Bake rigs** to bake each one (about 15 s per head).

## What you get

- A self-sufficient rigged mesh: blendShape sliders you can key, and a
  skeleton with GNM's weights.
- An FBX that opens in game engines and other 3D software.

## Limits

- GNM Body has no pose-corrective shapes yet (it is a preview from Google).
- Lip sync and idle motion key the face and head; they do not move the
  body.

## If something goes wrong

- **"Nothing to bake (no targets selected)."** Pick face shapes, check
  **Visemes (lip-sync)**, or set **Basis modes / region** above 0.
- **"Select a baked GNM rig (or bake one first)."** Lip Sync, Idle and
  Export work on a baked rig, not on the live head. Select the `_rig` mesh.
- **"Rig has no viseme targets — bake it with 'Visemes' enabled."** Bake
  again with **Visemes (lip-sync)** checked.
- **Idle adds head sway but no blinks**: the rig was baked with **OpenXR
  68** or **None**. Bake with **ARKit 52** or **20 named expressions**.
- **The limbs do not twist in the engine**: the twist drivers are Maya
  nodes. Bake the animation before exporting, or rebuild the twist there.
- **"Select a baked GNM rig first."** on export: nothing is selected.

Next: [Updating and troubleshooting](06-updating-and-troubleshooting.md).
