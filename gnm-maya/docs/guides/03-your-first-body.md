# 3. Your first body

New in 2.0.0. [GNM Body](https://google.github.io/GNM/body/) is Google's
full-body model, published as a **preview**: body, head and hands in one
mesh (37,105 vertices, 37,000 quads, 7 UDIM tiles, 64 joints). The template
stands about 1.71 m tall in an A-pose. Its head is the GNM Head mesh, with
the same 383 expressions.

![Three random bodies, posed](../img/bodies.png)

## Create a body

1. Open the panel (**GNM ▸ GNM Panel...**) and go to the **Create** tab.
2. In the **New** row click **Body**. (Or use **GNM ▸ New Body**.)
3. The first time, a **GNM Body** dialog asks for a one-time download of
   about 79 MB (plus about 50 MB of newer Google code on installs made
   before 2.0). Click **Download**.
4. The panel reopens on the new body, named `gnm_body`.

The panel works on one mesh at a time. To switch between a head and a body,
select the one you want and open the panel again.

![The Create tab on a body](../img/panel_body_create.png)

The tabs are the same five as on a head.

## Shape the body

![The Identity tab on a body](../img/panel_body_identity.png)

1. Open the **Identity** tab. The groups are:

   | Group | Sliders | What it changes |
   | --- | --- | --- |
   | skeleton (bone lengths) | 61 | Length of each bone |
   | body | 100 | Body shape |
   | face | 100 | Face shape |
   | teeth | 80 | Teeth |
   | hands | 8 | Hand shape |
   | eyes | 3 | Eyes |

2. Click **Randomize Identity** for a random person. Bone lengths are drawn
   together, the way Google's own sampler does, so proportions stay human.
3. Adjust with the sliders. Bone-length sliders are in standard deviations:
   0 is the average person, 1 is one standard deviation longer.

To re-roll the body and keep the face, go to **Create ▸ Areas**, check
**Skeleton (Bone Lengths)** and **Body**, and click **Identity** in the
**Randomize** row.

## Give it a face

GNM Head and GNM Body do not use the same identity numbers. So the face
tools make a GNM Head face first and then move it onto the body: the
body's face, teeth and eye sliders are fitted to it, and what they cannot
reach is kept as an extra sculpt layer. The face is the same, and the neck
still joins the body.

![A GNM Head face, the same face on the body, and the whole body](../img/face_on_body.png)

In **Create ▸ Sample**, any of these sets the face:

- **Sample Identity** (Gender × Ethnicity, with **Strength**)
- the **Describe** field
- **Blend**
- **From Photo…** (see [From photo and video](04-from-photo-and-video.md))

They change the face only. Body shape, bone lengths and hands come from the
**Identity** tab. There is no gender/ethnicity sampler for the body shape.

Do the body first and the face second: **Randomize Identity** and **Reset
Identity** on the **Identity** tab replace the face as well.

## Expressions

The **Expression** tab, **Sample Expression** and the expression part of
**Describe** work exactly as on a head: same sliders, same images.

## Pose it

![The Pose tab on a body](../img/panel_body_pose.png)

1. Open the **Pose** tab.
2. Pick a part in the drop-down at the left: **Torso and head**, **Left
   arm**, **Right arm**, **Left hand**, **Right hand**, **Left leg** or
   **Right leg**. Only that part's joints are shown.
3. Drag `rx`, `ry`, `rz` (radians). Rotations are about each bone's own
   axes: `rz` twists along the bone.
4. Check **Symmetry (L/R)** to mirror a limb onto the other side.
5. **Randomize Pose** jitters every joint; **Reset Pose** returns to the
   A-pose. The `translation` group moves the whole body.

## Areas, painted maps, landmarks

- **Zones**, **Landmarks** and **Live Sculpt** work on the body's head, as
  in [Your first head](02-your-first-head.md).
- **Painted** maps can be painted anywhere on the body.
- Painted maps and presets are kept per model. Body maps live in
  `~/Documents/maya/gnm_zones/body`. A head preset cannot be loaded on a
  body (or the other way round); the tool tells you so.

## What you get

- A live body mesh with a `udim` UV set (7 tiles), materials, 64 posable
  joints, and a full GNM face.
- Everything in [Rig and export](05-rig-and-export.md) works on it: the rig
  has 88 skinning joints (the 64 plus limb twist joints) and the same face
  shapes as a head rig.

## Limits

- GNM Body is a preview from Google. It has no pose-corrective shapes yet.
- No body tracking from photo or video: only the face is read.
- No gender/ethnicity sampler for the body shape, only for the face.
- Smoke-tested on Windows with Maya 2022–2027. Not tested by the author on
  macOS or Linux.

## If something goes wrong

- **"Download failed"**: check the connection and click **Body** again. The
  download resumes where it stopped.
- **You clicked Cancel in the download dialog**: nothing changes; the panel
  you had stays open.
- **"That preset was saved from a GNM head; this is a GNM body."** Presets
  are per model. Save a new one from the body.
- **A painted map is missing**: maps made on a head are not listed on a
  body. Make the map again on the body.
- **The face changed when you randomized the body**: use the history arrows
  at the bottom left to step back, then randomize through **Areas** as
  described above.

Next: [From photo and video](04-from-photo-and-video.md).
