# 2. Your first head

A GNM Head is a quad mesh (17,821 vertices, 17,662 quads) with UVs and
per-part materials. You shape it with the panel; the mesh updates as you go.

![The Create tab on a head](../img/panel_head_create.png)

## Open the panel

1. Click **GNM ▸ GNM Panel...** (or the **GNM** shelf button).
2. With no GNM mesh in the scene, a new head is created and framed in the
   viewport. Otherwise the panel opens on the selected GNM mesh.

The panel works on one mesh at a time. To add another head, click **Head** in
the **New** row of the **Create** tab. To go back to an earlier one, select
it and open the panel again.

The five tabs are **Create**, **Identity**, **Expression**, **Pose** and
**Animate**. This guide covers the first four; **Animate** is in
[Rig and export](05-rig-and-export.md).

## Sample a face and an expression

In **Create ▸ Sample**:

1. Pick a **Gender** and an **Ethnicity**.
2. Click **Sample Identity**. Click again for another face of the same kind.
3. Optional: lower **Strength** towards 0 to tone the face down, or raise it
   above 1 to push it.
4. Pick an **Expression** (20 named ones) and click **Sample Expression**.

The small round-arrow button next to each resets the identity or the
expression.

## Describe a face with text

1. Type into the **Describe** field, for example
   `a very happy asian woman, winking left`.
2. Press Enter or click **Apply**.

A built-in word list is used, so this works offline. If a local Ollama
server is running it is used instead, for free-form wording.

## Blend two classes

1. Open the **Blend** frame.
2. Pick **Expr 1** and **Expr 2** and drag **Mix** to morph between them.
3. Pick **Ethn 1** and **Ethn 2** and drag their **Mix**. The gender comes
   from the **Gender** box above.
4. **Re-roll** picks a new random face for the same mix. **Reset Mixes**
   puts both sliders back to 0.

## Fine-tune with sliders

![The Identity tab on a head](../img/panel_head_identity.png)

1. Open **Identity** or **Expression**. Sliders are grouped by region and
   named `m0`, `m1`, …; `m0` is the broadest change, higher numbers are
   finer.
2. Drag a slider. The images above and below it show its maximum and its
   minimum. Double-click a slider to reset it.
3. Each group shows 12 sliders. Click **Show all N** for the rest, or the
   group's **Reset** to zero it.
4. **Randomize Identity** / **Randomize Expression** re-roll everything,
   scaled by **random scale**. **Reset Identity** / **Reset Expression**
   zero everything.

In **Pose**, the `neck`, `head`, `left_eye` and `right_eye` groups rotate
the joints (`rx`, `ry`, `rz`, in radians) and `translation` moves the head.

Around the tabs:

- **Symmetry (L/R)** mirrors each edit between the left and right eye.
- **Texture** applies the bundled edgeflow map; the folder button next to it
  picks your own image.
- The size drop-down (**No images** … **Huge**) sets the slider image size.
- The info button explains how the sliders are ordered.
- **Display** shows or hides **Skin**, **Eyes**, **Teeth** and **Tongue**.
- **Reset Selected / All** returns the selected GNM meshes (or this one) to
  the average template.

## Change only one area

In **Create ▸ Areas**, check what may change; everything else stays put.

- **Regions** are the model's own groups (Head, Eyes, Teeth, Left Eye, …).
  Only those sliders change.
- **Zones** (Nose, Mouth, Jaw, Brows, Eyes, Ears, Back Head) are areas on
  the surface. Vertices outside the zone do not move at all.
- **Painted** lists your own maps (next section).

Then:

1. Click **Identity** or **Expression** in the **Randomize** row. With
   nothing checked, the whole head is randomized.
2. Click **Show** to see the checked zones and maps on the head (white =
   fully affected). Click it again to get the materials back.
3. **Reset** returns only the checked areas to neutral. **None** unchecks
   everything.

## Paint your own map

1. Click **Painted… ▸ New map…** and name it (for example `forehead`).
2. Select vertices or faces on the head with Maya's normal selection tools.
   Soft selection gives a falloff; symmetry mirrors it.
3. Click **Painted… ▸ Add selection to ▸** *name*. Use **Remove selection
   from** or **Replace with selection** to correct it.
4. Check the map's box in the **Painted** row and randomize as above. Only
   what you painted moves; a hard-edged selection gives a hard edge.

Maps are saved in `~/Documents/maya/gnm_zones` and are available in every
scene. To paint with a brush instead, use **Painted… ▸ Brush (vertex
colours) ▸** *name*, then **Brush: save strokes** and **Brush: stop**.

## Pick from variants

1. Check the areas you want to explore (or none, for the whole head).
2. Click **Variants…**. A 3×3 sheet of candidates opens.
3. Choose **Identity** or **Expression** at the top; **Re-roll** makes nine
   new ones.
4. Click a face to apply it.

## Step back: history

The two arrow buttons at the bottom left step back and forward through the
last 25 looks (sample, randomize, variant, reset, photo). Slider drags are
not recorded.

## Save and load presets

1. Click **GNM ▸ Presets...**.
2. **Save current…** stores the head under a name, with a thumbnail.
3. Select a preset and click **Load** to apply it to the current head.
   **Delete** removes it from disk.
4. **Folder…** changes where presets are kept (default
   `~/Documents/maya/gnm_presets`).

## Sculpt with landmarks

1. Click **Landmarks** at the bottom of the panel. 68 locators appear on
   the face.
2. Click **Live Sculpt**.
3. Drag a locator. When you release it, the head reshapes to follow, and
   stays the same person: only what the locators ask for changes.
4. For mirrored edits, turn on **GNM ▸ Landmarks: Toggle L/R Mirror**.

Without **Live Sculpt**, move several locators and then click
**GNM ▸ Landmarks: Fit Head to Locators**. **GNM ▸ Landmarks: Update**
snaps the locators back onto the current head.

## What you get

- A live head named `gnm_head`: quads, two UV sets (the classic layout and
  `udim`, one tile per part) and materials for skin, eyes, teeth and
  tongue.
- Its shape is stored on the mesh, so the panel picks it up again after you
  save and reopen the scene.
- For a plain mesh with no link to GNM, use **Animate ▸ Export ▸ Static
  Copy**.

## If something goes wrong

- **"Semantic sampler unavailable"** in the Create tab: run
  **GNM ▸ Check for GNM Model Updates...**.
- **Sliders have no images**: the size drop-down is on **No images**, or
  the shape images were never rendered — use
  **GNM ▸ Shape Gallery (min/max images)** ▸ **Render now**.
- **You deleted the head by accident**: move a slider in the panel; the
  mesh is rebuilt with the same shape.
- **A masked edit disappeared**: Sample, an unmasked Randomize, Describe,
  Blend, From Photo and Reset replace the whole face, including earlier
  masked edits. Use the history arrows to go back.
- **The Ears or Back Head zone moved the base of the neck**: fixed in
  2.0.0; update the tool.
- Any other error opens a dialog; the full text is in the Script Editor.

Next: [Your first body](03-your-first-body.md).
