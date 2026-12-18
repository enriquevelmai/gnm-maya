"""Photo / video -> GNM head: optional packages, and running the fit.

The fit is Google's own (``gnm.prediction``) and runs in the module's Python as
a separate process, see ``external/_predict.py``. It needs packages the rest of
the tool does not (JAX, LiteRT, OpenCV, SciPy…), so they are installed the
first time the user asks for a photo or a video.
"""

from __future__ import annotations

import json
import logging
import os
import queue
import subprocess
import tempfile
import threading

from gnm_maya.core import config
from gnm_maya.services import models

logger = logging.getLogger(__name__)

# The exact set the fit was validated with. --no-deps keeps pip from touching
# the numpy the resident worker is using (its DLLs are locked on Windows), so
# the list spells out every dependency.
_PACKAGES = [
    "jax==0.12.1", "jaxlib==0.12.1", "ml_dtypes==0.7.0", "opt_einsum==3.4.0",
    "optax==0.2.9", "chex==0.1.92", "toolz==1.2.0",
    "scipy==1.18.1", "ai-edge-litert==2.5.0", "flatbuffers==26.12.11",
    "protobuf==7.37.0", "backports.strenum==1.2.8", "tqdm==4.70.2",
    "colorama==0.4.6", "opencv-python-headless==5.1.0.95", "pillow==13.0.0",
    "typeguard==2.13.3", "importlib_resources==7.1.0",
]
_MODULES = ("jax", "jaxlib", "optax", "scipy", "ai_edge_litert", "cv2", "PIL",
            "typeguard", "importlib_resources")
DOWNLOAD_MB = 220  # packages, approximate

SCRIPT = os.path.join(config.EXTERNAL_DIR, "_predict.py")
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0


class Cancelled(Exception):
  """The user pressed Esc / Cancel in the progress window."""


def packages_available():
  from gnm_maya.services import bootstrap
  dirs = bootstrap.site_packages_dirs()
  return all(any(os.path.isdir(os.path.join(d, m)) for d in dirs)
             for m in _MODULES)


def available():
  return packages_available() and models.available("prediction")


def install(status=lambda msg: None, tick=lambda msg: None):
  """Install the packages and the detector. Blocking (a few minutes)."""
  from gnm_maya.services import bootstrap
  if not packages_available():
    status("Installing JAX, LiteRT and OpenCV (~%d MB, a few minutes)…"
           % DOWNLOAD_MB)
    cmd = [config.venv_python(), "-m", "pip", "install", "--no-deps"]
    if os.name == "nt":  # the embeddable runtime needs its folder spelled out;
      # --upgrade replaces older copies (the previous photo fit used some).
      cmd += ["--upgrade", "--target",
              os.path.join(bootstrap.RUNTIME_DIR, "Lib", "site-packages")]
    bootstrap._run(cmd + _PACKAGES, "pip install")
  models.ensure("prediction", status, tick)


def ensure_with_dialog():
  """Offer the one-time install. True when photo / video fitting can run."""
  if available():
    return True
  from maya import cmds as mc
  mb = models.megabytes("prediction")
  if not packages_available():
    mb += DOWNLOAD_MB
  ans = mc.confirmDialog(
      title="GNM from Photo / Video", icon="question",
      message="Reading a face from a photo or video needs Google's face "
              "tracker and a few packages (~%d MB, one time).\nEverything "
              "installs inside the module folder and runs on this computer: "
              "your pictures are never uploaded. Install now?" % mb,
      button=["Install", "Cancel"], defaultButton="Install",
      cancelButton="Cancel", dismissString="Cancel")
  if ans != "Install":
    return False
  from gnm_maya.ui.progress import MayaProgress
  steps = {"n": 0}
  try:
    with MayaProgress("GNM from Photo / Video", maximum=3) as prog:
      def status(m):
        steps["n"] += 1
        prog.set(steps["n"], m)
      install(status, lambda m: prog.set(steps["n"], m))
    return True
  except Exception as e:
    logger.exception("prediction install failed")
    mc.confirmDialog(title="GNM from Photo / Video", icon="critical",
                     message="Install failed:\n%s" % e, button=["OK"])
    return False


def ensure_tongue_with_dialog():
  """Offer the one-time download of the tongue model. True when it is there
  (False = carry on without the tongue)."""
  if models.available("tongue"):
    return True
  from maya import cmds as mc
  title = "GNM Tongue Tracking"
  ans = mc.confirmDialog(
      title=title, icon="question",
      message="Tracking the tongue needs Google's large face model "
              "(%.1f GB, one time, several minutes).\nDownload it now?"
              % (models.megabytes("tongue") / 1000.0),
      button=["Download", "Without tongue"], defaultButton="Download",
      cancelButton="Without tongue", dismissString="Without tongue")
  if ans != "Download":
    return False
  from gnm_maya.ui.progress import MayaProgress
  try:
    with MayaProgress(title, maximum=1) as prog:
      models.ensure("tongue", lambda m: prog.set(0, m),
                    lambda m: prog.set(0, m))
    return True
  except Exception as e:
    logger.exception("tongue model download failed")
    mc.confirmDialog(title=title, icon="critical",
                     message="Download failed:\n%s\n\nContinuing without "
                             "the tongue." % e, button=["OK"])
    return False


def run(photos=None, video=None, start=0.0, seconds=0.0, steps=0,
        tongue=False, progress=lambda frac, msg: None, cancelled=lambda: False):
  """Fit ``photos`` (several = the same person) or ``seconds`` of a ``video``
  from ``start`` (0 seconds = to the end).

  Returns the result dict of external/_predict.py. ``progress`` and
  ``cancelled`` are called a few times per second from this thread, so they may
  use Maya commands. ``tongue`` starts the fit from Google's mesh regressor
  (if it is downloaded), which is what finds the tongue. Raises Cancelled, or RuntimeError with a readable reason.
  """
  tmp = tempfile.mkdtemp(prefix="gnm_predict_")
  out = os.path.join(tmp, "result.json")
  log_path = os.path.join(tmp, "log.txt")
  cmd = [config.venv_python(), "-X", "utf8", SCRIPT,
         "--repo", os.path.join(config.EXTERNAL_DIR, "gnm_repo"),
         "--gnm", models.path("gnm_head.npz"),
         "--glr", models.path("glr_small"),
         "--mapper", models.path("openxr_mapper/model.tflite"),
         "--out", out, "--start", str(float(start)),
         "--seconds", str(float(seconds)), "--steps", str(int(steps))]
  if tongue and models.available("tongue"):
    cmd += ["--gmr", models.path("gmr")]
  cmd += (["--video", str(video)] if video
          else ["--photos"] + [str(p) for p in photos])
  env = dict(os.environ, JAX_PLATFORMS="cpu")
  # Maya's own Python settings must not leak into the module's interpreter.
  for k in ("PYTHONHOME", "PYTHONPATH"):
    env.pop(k, None)
  proc = None
  try:
    with open(log_path, "wb") as log:  # a file: an unread pipe can fill up
      proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=log,
                              stdin=subprocess.DEVNULL, env=env,
                              creationflags=_NO_WINDOW)
      lines = queue.Queue()

      def pump():
        for raw in proc.stdout:
          lines.put(raw.decode("utf-8", "replace").strip())
        lines.put(None)

      threading.Thread(target=pump, daemon=True).start()
      last, verdict = (0.0, "Starting…"), ""
      while True:
        if cancelled():
          raise Cancelled()
        try:
          line = lines.get(timeout=0.2)
        except queue.Empty:
          progress(*last)  # keeps the window painted and Esc responsive
          continue
        if line is None:
          break
        if line.startswith("PROGRESS "):
          _tag, frac, msg = line.split(" ", 2)
          last = (float(frac), msg)
          progress(*last)
        elif line == "DONE" or line.startswith("FAIL "):
          verdict = line
      proc.wait()
    if verdict != "DONE":
      with open(log_path, "rb") as f:
        tail = f.read().decode("utf-8", "replace")[-4000:]
      logger.error("photo/video fit failed (exit %s)\n%s", proc.returncode,
                   tail)
      raise RuntimeError(verdict[5:] or "The fit stopped unexpectedly (exit "
                         "code %s). Details are in the Script Editor."
                         % proc.returncode)
    with open(out) as f:
      return json.load(f)
  finally:
    if proc is not None and proc.poll() is None:
      proc.kill()
      proc.wait()
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)
