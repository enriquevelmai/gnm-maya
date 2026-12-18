"""Photo / video -> GNM parameters (identity, expression, pose), one-shot CLI.

Runs Google's own fitting code (``gnm.prediction``, released with GNM v4):
dense face landmarks (729 points, the small GLR model) and then an optimizer
that moves the 3D head until its vertices land on them, with Google's losses
and priors. It replaces the 68-point identity-only fit of earlier versions.

Google's examples also load a 1.9 GB regressor (GMR) as a starting point. It is
left out on purpose: starting from the neutral head ends on practically the
same face (about 1 mm apart), for a 33 MB download instead of 1.9 GB.

This is a separate short-lived process, not a server.py command, because JAX
and the detector hold a lot of memory that should go away when the fit ends,
and because a fit can be cancelled by killing it.

  python _predict.py --repo gnm_repo --gnm gnm_head.npz --glr glr_dir
      --mapper model.tflite --out result.json (--photos a.jpg [b.jpg ...] |
      --video clip.mp4 [--start SECONDS] [--seconds LENGTH])

stdout protocol, one line each: ``PROGRESS <0..1> <message>``, then ``DONE`` or
``FAIL <message>``. Several photos share one identity (the same person).

result.json: identity (253), expression (F, 383), rotations (F, 4, 3) and
translation (F, 3), already in GNM's own space (Y up, the camera at the origin
looking down -Z), plus valid (F), fps, openxr (F, 68: the expression as weights
of GNM's OpenXR blendshapes, from Google's mapper) and the camera as focal
(pixels) + image_size (w, h).
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import os
import sys

import numpy as np

MAX_SIDE_PHOTO = 1600   # the detector works on 448 px face crops
MAX_SIDE_VIDEO = 960
MAX_FRAMES = 1800
PHOTO_STEPS = 1000
CALIB_STEPS = 600       # video: shared identity + camera on key frames
CALIB_FRAMES = 32
CHUNK = 65              # video: frames optimized together (Google's preset)
CHUNK_STEPS = 400
# The detector always answers, with a confidence: clear faces score above
# 0.99, a wall or a blurred patch of skin below 0.85.
MIN_CONFIDENCE = 0.9

# GNM's frame -> OpenCV camera frame is a half turn about X.
FLIP = np.diag([1.0, -1.0, -1.0])


class UserError(RuntimeError):
  """A problem with the input, worded for the person at the keyboard."""


def say(frac, msg):
  print("PROGRESS %.3f %s" % (frac, msg), flush=True)


# --- input ---------------------------------------------------------------------

def _shrink(img, max_side):
  import cv2
  h, w = img.shape[:2]
  s = max_side / float(max(h, w))
  if s >= 1.0:
    return img
  return cv2.resize(img, (max(1, round(w * s)), max(1, round(h * s))),
                    interpolation=cv2.INTER_AREA)


def read_photos(paths):
  """RGB photos, upright. Photos of different sizes are padded (right/bottom)
  to a common one, because the fitter stacks them in one array."""
  import PIL.Image
  import PIL.ImageOps
  out = []
  for p in paths:
    try:
      with PIL.Image.open(p) as im:
        rgb = np.asarray(PIL.ImageOps.exif_transpose(im).convert("RGB"),
                         np.uint8)
    except Exception:
      raise UserError("Could not read the image: %s" % os.path.basename(p))
    out.append(_shrink(rgb, MAX_SIDE_PHOTO))
  return out


def read_video(path, start_s, length_s):
  """(frames, fps) for ``length_s`` seconds from ``start_s`` (0 = to the end),
  shrunk as they are read."""
  import cv2
  cap = cv2.VideoCapture(path)
  if not cap.isOpened():
    raise UserError("Could not open the video: %s" % os.path.basename(path))
  fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
  fps = fps if 1.0 <= fps <= 240.0 else 24.0
  start = int(round(start_s * fps))
  end = start + int(round(length_s * fps)) if length_s > 0 else None
  frames, i = [], 0
  try:
    while end is None or i < end:
      ok, bgr = cap.read()
      if not ok:
        break
      if i >= start:
        frames.append(_shrink(bgr, MAX_SIDE_VIDEO)[:, :, ::-1].copy())
        if len(frames) > MAX_FRAMES:
          raise UserError(
              "That is more than %d frames. Track a shorter part of the clip."
              % MAX_FRAMES)
      i += 1
  finally:
    cap.release()
  if not frames:
    raise UserError("The video has no frames in that range.")
  return frames, fps


# --- fit -----------------------------------------------------------------------

def _value(p):
  return np.asarray(p.value if hasattr(p, "value") else p, np.float64)


def _load(args):
  from gnm.prediction import gnm_loader
  from gnm.prediction.predictors import landmarks
  from gnm.shape import gnm_jax, gnm_numpy
  model = gnm_numpy.GNM.from_custom_file(args.gnm)
  model = gnm_loader.register_fitter_vertex_groups(model) or model
  return (landmarks.LandmarkModel.from_custom_dir(args.glr), model,
          gnm_jax.GNM.from_gnm(model))


def _fitter(stages, gnm_np, gnm_j, lo, hi):
  """Google's fitter, reporting progress between ``lo`` and ``hi``."""
  from gnm.prediction.fitter import first_order_fitter, forward, loggers
  from gnm.prediction.fitter.losses import face_losses

  class Progress(loggers.Logger):
    done = 0
    total = 1

    def on_step_end(self, *a, **kw):
      self.done += 1
      if self.done % 20 == 0:
        f = min(self.done / float(self.total), 1.0)
        say(lo + (hi - lo) * f, "Fitting the head… %d%%" % round(100 * f))

  log = Progress()
  fit = first_order_fitter.FirstOrderFitter(
      stages=stages,
      forward_fn=lambda parameters, collection: (
          forward.landmark_fitting_forward(
              gnm_jnp=gnm_j, parameters=parameters, collection=collection)),
      losses=face_losses.build_face_loss(gnm_np=gnm_np),
      logger=log, verbose=False)
  return fit, log


def _stage(stage, steps, **kw):
  from gnm.prediction.fitter.scenarios import presets
  return dataclasses.replace(
      stage, num_steps=steps,
      learning_rate=presets.warmup_cosine_schedule(steps), **kw)


def _observe(args, frames, scen, box, refine, glr, gnm_np):
  """Everything before the optimizer: detect, landmarks, camera, rough pose."""
  from gnm.prediction.fitter import collection, parameters
  from gnm.prediction.fitter.processors import (
      image_io, intrinsics, landmark_weights, landmarks, pipeline,
      pnp_initializer)
  from gnm.prediction.fitter.scenarios import collection_builder
  start = ()
  if getattr(args, "gmr", None):
    from gnm.prediction.fitter.processors import gmr as gmr_processor
    from gnm.prediction.predictors import gmr
    start = (gmr_processor.GMRProcessor(
        model=gmr.GMRModel.from_custom_dir(args.gmr), gnm_np=gnm_np),)
  build = collection_builder.CollectionBuilder.from_scenario(
      scen, gnm_np=gnm_np,
      image_processor=image_io.ImageProcessor.from_images(frames))
  return pipeline.ProcessorPipeline(processors=(
      build.processors[0], box,
      landmarks.DenseLandmarksProcessor(model=glr, refinement_steps=refine),
      *build.processors[1:],
      landmark_weights.OutOfFrameWeightsProcessor(),
      intrinsics.IntrinsicsFromImageSizeProcessor(), *start,
      pnp_initializer.GNMPnPInitializer(gnm_np=gnm_np),
  )).process(collection.Collection(), parameters.FittingParameters())


def fit_photos(args, frames):
  from gnm.prediction.fitter.processors import box
  from gnm.prediction.fitter.scenarios import presets, scenario
  from gnm.prediction.predictors.detectors import iterative_detector
  glr, gnm_np, gnm_j = _load(args)
  det = iterative_detector.IterativeDetector(model=glr)
  good = []
  for i, im in enumerate(frames):
    say(0.10 + 0.05 * i / len(frames), "Looking for the face…")
    if any(b.confidence >= MIN_CONFIDENCE for b in det.predict_from_image(im)):
      good.append(im)
  if not good:
    raise UserError("No face found. Use a photo where the whole face is "
                    "visible and well lit.")
  h = max(im.shape[0] for im in good)
  w = max(im.shape[1] for im in good)
  if any(im.shape[:2] != (h, w) for im in good):
    good = [np.pad(im, ((0, h - im.shape[0]), (0, w - im.shape[1]), (0, 0)))
            for im in good]
  one = len(good) == 1
  scen = (scenario.Scenario.SINGLE_PERSON_IMAGE if one
          else scenario.Scenario.SINGLE_PERSON_IMAGES)
  obs, par = _observe(args, good, scen,
                      box.IndependentImageBoxProcessor(detector=det), 0, glr,
                      gnm_np)
  say(0.2, "Fitting the head…")
  steps = args.steps or PHOTO_STEPS
  preset = (presets.single_image_preset() if one
            else presets.same_person_preset())
  fit, log = _fitter(tuple(_stage(s, steps) for s in preset), gnm_np, gnm_j,
                     0.2, 0.98)
  log.total = steps
  obs, par = fit.process(obs, par)
  return obs, par, gnm_np


def fit_video(args, frames):
  from gnm.prediction.fitter import sampling
  from gnm.prediction.fitter.processors import box
  from gnm.prediction.fitter.scenarios import presets, scenario
  from gnm.prediction.predictors.detectors import sliding_window_detector
  from gnm.prediction.predictors.trackers import landmark_tracker
  glr, gnm_np, gnm_j = _load(args)
  probe = sliding_window_detector.SlidingWindowDetector(model=glr)
  if not any(b.confidence >= MIN_CONFIDENCE
             for i in sorted({0, len(frames) // 2, len(frames) - 1})
             for b in probe.predict_from_image(frames[i])):
    raise UserError("No face found in the video. Check the start and length, "
                    "and that the face is visible and well lit.")
  say(0.05, "Tracking the face (%d frames)…" % len(frames))
  tracker = landmark_tracker.LandmarkTracker(
      model=glr, verbose=False,
      detector=sliding_window_detector.SlidingWindowDetector(model=glr))
  try:
    obs, par = _observe(args, frames, scenario.Scenario.SINGLE_PERSON_VIDEO,
                        box.DetectorTrackerBoxProcessor(tracker=tracker), 1,
                        glr, gnm_np)
  except ValueError as e:
    if "boxes.mask" in str(e) or "active" in str(e).lower():
      raise UserError("No face found in the video.")
    raise
  say(0.3, "Fitting the head…")
  calib, temporal = presets.video_preset()
  chunk_steps = args.steps or CHUNK_STEPS
  stages = (
      _stage(calib, CALIB_STEPS,
             sampler=sampling.UniformFrameSampler(max_frames=CALIB_FRAMES)),
      _stage(temporal, chunk_steps, sampler=sampling.ChunkSampler(
          chunk_size=CHUNK, overlap=1, steps_per_chunk=chunk_steps,
          freeze_overlap=True)))
  fit, log = _fitter(stages, gnm_np, gnm_j, 0.3, 0.98)
  chunks = max(1, int(np.ceil((len(frames) - 1) / float(CHUNK - 1))))
  log.total = CALIB_STEPS + chunks * chunk_steps
  obs, par = fit.process(obs, par)
  return obs, par, gnm_np


# --- output --------------------------------------------------------------------

def to_gnm_space(gnm_np, identity, rotations, translation):
  """Camera-space pose (OpenCV: Y down, Z forward) -> GNM's Y-up frame.

  GNM rotates about the neck joint j0 of this identity and then translates:
  x' = R (x - j0) + j0 + t. Applying the half turn F to the posed head gives
  R' = F R and t' = F (j0 + t) - j0; the other joints are local to their
  parents, so they do not change.
  """
  from scipy.spatial.transform import Rotation
  j0 = np.asarray(gnm_np.joint_positions_bind_pose(
      identity[None].astype(np.float32)), np.float64)[0, 0]
  rot = rotations.copy()
  rot[:, 0] = Rotation.from_matrix(
      FLIP @ Rotation.from_rotvec(rotations[:, 0]).as_matrix()).as_rotvec()
  return rot, (j0 + translation) @ FLIP.T - j0


def to_openxr(mapper, expression):
  """(F, 383) expression -> (F, 68) OpenXR weights in 0..1, one by one (the
  model has a fixed batch of 1). Google's wrapper needs TensorFlow; the model
  itself does not."""
  from ai_edge_litert import interpreter
  it = interpreter.Interpreter(model_path=mapper)
  it.allocate_tensors()
  i, o = it.get_input_details()[0]["index"], it.get_output_details()[0]["index"]
  out = []
  for e in expression.astype(np.float32):
    it.set_tensor(i, e[None])
    it.invoke()
    out.append(it.get_tensor(o)[0].copy())
  return np.clip(np.asarray(out), 0.0, 1.0)


def steady(openxr):
  """Google's clean-up for a filmed sequence, frame by frame: smooth the
  channels that jitter, open the jaw for a tongue that comes out (so it does
  not cross the lips) and keep a wink from dragging the other eye."""
  from gnm.shape.conversion.openxr.pca_to_openxr.postprocessing import (
      animation_signal_postprocessor as post)
  steps = (post.SelectiveSmoothingPostprocessor(), post.TonguePostprocessor(),
           post.EyeWinkPostprocessor())
  out = []
  for frame in openxr:
    for step in steps:
      frame = step.postprocess(frame)
    out.append(np.asarray(frame, np.float32))
  return np.clip(np.asarray(out), 0.0, 1.0)


def pack(args, gnm_np, obs, par, n, fps, size):
  g = par.gnm
  identity = _value(g.identity).reshape(-1, gnm_np.identity_dim)[0]
  shape = lambda p, *tail: np.broadcast_to(
      _value(p).reshape((-1,) + tail), (n,) + tail).copy()
  ex = shape(g.expression, gnm_np.expression_dim)
  ro, tr = to_gnm_space(gnm_np, identity,
                        shape(g.rotations, gnm_np.num_joints, 3),
                        shape(g.translation, 3))
  mask = np.asarray(obs.landmarks.mask).reshape(n, -1).any(axis=1)
  if not all(np.isfinite(a).all() for a in (identity, ex[mask], ro[mask],
                                            tr[mask])):
    raise UserError("The fit did not converge. Try a clearer picture.")
  _ext, cam = par.camera.get_opencv_matrices()
  openxr = to_openxr(args.mapper, np.where(mask[:, None], ex, 0.0))
  if args.video:
    openxr = steady(openxr)
  return dict(identity=identity.astype(np.float32), openxr=openxr,
              focal=np.float32(np.asarray(cam).reshape(-1, 3, 3)[0, 0, 0]),
              image_size=np.asarray(size, np.int32),
              expression=ex.astype(np.float32), rotations=ro.astype(np.float32),
              translation=tr.astype(np.float32), valid=mask,
              fps=np.float32(fps))


def main(argv=None):
  ap = argparse.ArgumentParser()
  ap.add_argument("--repo", required=True)
  ap.add_argument("--gnm", required=True)
  ap.add_argument("--glr", required=True)
  ap.add_argument("--mapper", required=True)
  ap.add_argument("--gmr")
  ap.add_argument("--out", required=True)
  ap.add_argument("--photos", nargs="+")
  ap.add_argument("--video")
  ap.add_argument("--start", type=float, default=0.0)
  ap.add_argument("--seconds", type=float, default=0.0)
  ap.add_argument("--steps", type=int, default=0)
  args = ap.parse_args(argv)
  if bool(args.photos) == bool(args.video):
    ap.error("give either --photos or --video")
  sys.path.insert(0, args.repo)
  try:
    say(0.0, "Loading the models…")
    if args.video:
      frames, fps = read_video(args.video, args.start, args.seconds)
      if len(frames) < 2:
        raise UserError("The video needs at least two frames.")
      obs, par, gnm_np = fit_video(args, frames)
    else:
      frames, fps = read_photos(args.photos), 0.0
      obs, par, gnm_np = fit_photos(args, frames)
    n = int(np.asarray(obs.landmarks.mask).shape[1])
    size = np.asarray(obs.image).shape[-2:-4:-1]
    data = pack(args, gnm_np, obs, par, n, fps, size)
    # JSON because the reader is mayapy, which has no numpy.
    with open(args.out, "w") as f:
      json.dump({k: np.round(np.asarray(v, np.float64), 6).tolist()
                 if np.asarray(v).dtype != bool else np.asarray(v).tolist()
                 for k, v in data.items()}, f)
  except UserError as e:
    print("FAIL %s" % e, flush=True)
    return 2
  except Exception as e:
    import traceback
    traceback.print_exc()
    print("FAIL %s: %s" % (type(e).__name__, str(e).replace("\n", " ")[:400]),
          flush=True)
    return 1
  print("DONE", flush=True)
  return 0


if __name__ == "__main__":
  sys.exit(main())
