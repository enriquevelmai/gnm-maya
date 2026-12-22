# 4. From photo and video

Both use the face tracker Google released with GNM v4. Everything runs on
your computer: your pictures are never uploaded.

The first use asks for a one-time install of about 255 MB (the tracker and
the packages it needs), inside the module folder. Click **Install**.

## A face from a photo

1. Open the panel on a head or a body and go to **Create ▸ Sample**.
2. In the **Photo** row choose:
   - **With expression** (on by default): also copy the face the person is
     making in the first photo. Off gives their neutral face.
   - **Track tongue**: also follow the tongue when it shows. See below.
3. Click **From Photo…**.
4. Pick one photo, or several photos of the same person for a better
   likeness (`.png`, `.jpg`, `.jpeg`, `.bmp`, `.webp`).
5. Wait about half a minute. Press Esc to cancel.

The status line reads "Head rebuilt from the photo." The pose is left as it
was: in a photo it is relative to the camera, not to your scene.

**On a body**, the photo sets the face only. The fitted GNM Head face is
moved onto the body as described in
[Your first body](03-your-first-body.md#give-it-a-face); the body shape does
not change.

## Animation from a video

![The Animate tab on a head](../img/panel_head_animate.png)

1. Open the panel on the head or body you want to animate.
2. Move the time slider to the frame where the animation should start.
3. Go to **Animate ▸ From Video**.
4. Set **Start** (where in the clip to begin, in seconds) and **Length**
   (how many seconds to track; 0 = to the end of the clip, 60 s at most).
5. Choose:
   - **Keep this face**: play the performance on the face you have now.
     Off = the rig gets the face of the person in the video.
   - **Track tongue**: see below.
6. Click **From Video…** and pick the video (`.mp4`, `.mov`, `.avi`,
   `.mkv`, `.webm`, `.m4v`).
7. Wait. Tracking takes about 2 s per video frame. Press Esc to cancel.
8. Press play.

What happens: the face is tracked, a new rig is baked with the **OpenXR 68**
face shapes, and its face shapes, neck, head and eyes are keyed from the
current frame on. Keys are resampled to the scene's frame rate, and the
playback range is set to the clip. Video frames where no face was found are
bridged. The tracked weights are cleaned up with Google's own
postprocessors (smoothing, winks, jaw opening for the tongue).

| | On a head | On a body |
| --- | --- | --- |
| Face shapes (OpenXR 68) | keyed | keyed |
| Neck, head, eyes | keyed | keyed |
| Position | the head moves as in the video | the body stays where it stands |
| Matching camera | added, named `<rig>_camera` | none |

## Track tongue

With **Track tongue** on, the fit starts from the guess of Google's mesh
regressor instead of from a neutral face. That is what finds a tongue that
is sticking out. It is off by default because the model is a one-time
1.9 GB download, asked for the first time. It adds a few seconds per fit.
Click **Without tongue** in that dialog to carry on without it.

The checkbox next to **From Photo…** and the one next to **From Video…**
are the same setting.

## What you get

- From a photo: the head (or the body's face) reshaped to the person, added
  to the history so you can step back.
- From a video: a new rigged mesh named `<mesh>_rig` with keyed face shapes
  and joints, selected and ready to play. Your original head or body is
  untouched. The rig exports to FBX; see
  [Rig and export](05-rig-and-export.md).

## Limits

- Only the face is tracked. There is no body tracking from photo or video.
- From Photo and From Video were validated on Windows. On Linux and macOS
  the same install is attempted and any failure is reported in a dialog;
  the rest of the tool works without it.
- A rig made by **From Video…** has no viseme shapes. For **Lip Sync**,
  bake a rig yourself with **Visemes (lip-sync)** checked.

## If something goes wrong

- **"Install failed"**: the dialog shows the reason. Check the connection
  and click the button again.
- **"The face was found in fewer than two frames."** Move **Start** to a
  part of the clip where the face is clearly visible, or use another clip.
- **The fit is slow**: it runs on the CPU. Shorten **Length**.
- **The tongue is not followed**: check **Track tongue** and accept the
  download.
- **A fit fails with an error dialog**: the reason is in the dialog and the
  end of the tracker's log is printed in the Script Editor.

Next: [Rig and export](05-rig-and-export.md).
