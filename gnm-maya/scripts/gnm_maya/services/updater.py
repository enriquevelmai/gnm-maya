"""Check the upstream google/GNM repo for updates and refresh the vendored copy.

The vendored repo lives at ``external/gnm_repo`` and its installed commit is
recorded in ``external/GNM_version.json``. Update = download that commit's zip
from GitHub, replace ``gnm_repo``, check that the model still loads with it
(otherwise the previous copy is put back), and rewrite the version file. Uses
only stdlib (urllib/json/zipfile), so it runs directly under mayapy.

Only Google's CODE comes from here. The model files are pinned separately in
``models.py``, so an update never changes existing heads or the shape gallery.
"""

from __future__ import annotations

import io
import json
import logging
import os
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile

from gnm_maya.core import config

logger = logging.getLogger(__name__)

REPO = "google/GNM"
BRANCH = "main"
# What a fresh install gets: the commit this version of the tool was tested
# with. "Check for GNM Model Updates" offers whatever is newer on BRANCH.
TESTED = {"sha": "8c50a6bcbe1d6288685bf84a17790849b83a9c16",
          "date": "2026-12-17T13:36:18-08:00"}
# Bundled example photos/videos: big, unused here.
_SKIP = ("/gnm/prediction/fitter/sample_data/",)
_UA = {"User-Agent": "gnm-maya-updater"}

_VERSION_FILE = os.path.join(config.EXTERNAL_DIR, "GNM_version.json")
_VENDOR_DIR = os.path.join(config.EXTERNAL_DIR, "gnm_repo")


def short(sha):
  return (sha or "unknown")[:8]


def installed_info():
  try:
    with open(_VERSION_FILE) as f:
      return json.load(f)
  except Exception:
    return {}


def latest_commit(timeout=15):
  url = "https://api.github.com/repos/%s/commits/%s" % (REPO, BRANCH)
  req = urllib.request.Request(url, headers=_UA)
  with urllib.request.urlopen(req, timeout=timeout) as r:
    data = json.load(r)
  return {"sha": data["sha"],
          "date": data["commit"]["committer"]["date"]}


def check():
  """Return dict with installed/latest sha+date and update_available."""
  inst = installed_info()
  latest = latest_commit()
  return {
      "installed_sha": inst.get("sha"),
      "installed_date": inst.get("date"),
      "latest_sha": latest["sha"],
      "latest_date": latest["date"],
      "update_available": inst.get("sha") != latest["sha"],
  }


def _check_loads():
  """Raise if the model does not load with the code now in gnm_repo."""
  from gnm_maya.services import bootstrap, models
  if not (bootstrap.runtime_available() and models.available("head")):
    return  # mid-setup: nothing to load yet
  bootstrap._run([bootstrap.runtime_python(), "-c",
                  "import sys; sys.path.insert(0, sys.argv[1]); "
                  "import _gnm_core as c; c.eval_vertices(c.load_model())",
                  config.EXTERNAL_DIR], "Loading the model with the new code")


def download_and_install(timeout=180, commit=None):
  """Install ``commit`` ({"sha", "date"}; default: the newest one) as the
  vendored repo. Returns that commit."""
  if not os.access(config.EXTERNAL_DIR, os.W_OK):
    raise RuntimeError("Module folder is not writable: %s" % config.EXTERNAL_DIR)

  latest = commit or latest_commit()
  url = "https://github.com/%s/archive/%s.zip" % (REPO, latest["sha"])
  logger.info("Downloading %s ...", url)
  req = urllib.request.Request(url, headers=_UA)
  with urllib.request.urlopen(req, timeout=timeout) as r:
    blob = r.read()

  tmp = tempfile.mkdtemp(prefix="gnm_update_")
  try:
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
      z.extractall(tmp, [n for n in z.namelist()
                         if not any(s in n for s in _SKIP)])
    roots = [d for d in os.listdir(tmp) if os.path.isdir(os.path.join(tmp, d))]
    if not roots:
      raise RuntimeError("Downloaded archive was empty.")
    src = os.path.join(tmp, roots[0])
    if not os.path.isdir(os.path.join(src, "gnm")):
      raise RuntimeError("Downloaded archive is not a GNM repo (no gnm/).")

    # The resident worker runs from the old copy; release it first.
    try:
      from gnm_maya.core import worker
      worker.shutdown_worker()
    except Exception:
      pass

    # Replace the vendored repo atomically-ish: move new in, then drop old.
    old = _VENDOR_DIR + "_old"
    if os.path.isdir(old):
      shutil.rmtree(old, ignore_errors=True)
    if os.path.isdir(_VENDOR_DIR):
      os.rename(_VENDOR_DIR, old)
    try:
      shutil.move(src, _VENDOR_DIR)
      _check_loads()
    except Exception:
      if os.path.isdir(old):  # never leave the tool without a working model
        shutil.rmtree(_VENDOR_DIR, ignore_errors=True)
        os.rename(old, _VENDOR_DIR)
        logger.warning("The new GNM did not work; the previous one is back.")
      raise
    shutil.rmtree(old, ignore_errors=True)
  finally:
    shutil.rmtree(tmp, ignore_errors=True)

  with open(_VERSION_FILE, "w") as f:
    json.dump({"repo": REPO, "branch": BRANCH,
               "sha": latest["sha"], "date": latest["date"]}, f, indent=2)

  logger.info("Updated GNM to %s (%s)", short(latest["sha"]), latest["date"])
  return latest


def show_update_dialog(parent=None):
  """Interactive check + optional download, via Maya confirm dialogs."""
  from maya import cmds as mc

  try:
    info = check()
  except Exception as e:
    logger.exception("update check failed")
    mc.confirmDialog(title="GNM Update", icon="critical",
                       message="Could not check for updates:\n%s" % e,
                       button=["OK"])
    return

  if not info["update_available"]:
    mc.confirmDialog(
        title="GNM Update",
        message="You already have the latest GNM.\n\nVendored: %s (%s)"
                % (short(info["installed_sha"]), info["installed_date"] or "?"),
        button=["OK"])
    return

  ans = mc.confirmDialog(
      title="GNM Update available",
      message=("A newer GNM is available.\n\n"
               "Installed: %s (%s)\nLatest:    %s (%s)\n\n"
               "Download (~50 MB) and install now?"
               % (short(info["installed_sha"]), info["installed_date"] or "?",
                  short(info["latest_sha"]), info["latest_date"])),
      button=["Download", "Cancel"], defaultButton="Download",
      cancelButton="Cancel", dismissString="Cancel")
  if ans != "Download":
    return

  mc.waitCursor(state=True)
  try:
    latest = download_and_install()
  except Exception as e:
    logger.exception("update download failed")
    mc.waitCursor(state=False)
    mc.confirmDialog(title="GNM Update", icon="critical",
                       message="Update failed:\n%s" % e, button=["OK"])
    return
  mc.waitCursor(state=False)
  _post_update_dialog(latest)


def _post_update_dialog(latest):
  """Shown after a successful download: offer restart + suggest running tests."""
  from maya import cmds as mc

  msg = (
      "GNM updated to %s (%s).\n\n"
      "The model reloads automatically on next use, so a restart usually "
      "isn't required — but restarting Maya guarantees a clean state.\n\n"
      "Recommended: run the tests to verify the new version works "
      "(GNM ▸ Run GUI Test, or gnm-maya/tests/gui_smoke_test.py)."
      % (short(latest["sha"]), latest["date"]))
  ans = mc.confirmDialog(
      title="GNM updated",
      message=msg,
      button=["Restart Maya", "Run GUI Test", "Done"],
      defaultButton="Run GUI Test", cancelButton="Done", dismissString="Done")
  if ans == "Restart Maya":
    restart_maya()
  elif ans == "Run GUI Test":
    try:
      from gnm_maya import run_gui_test
      run_gui_test()
    except Exception as e:
      logger.exception("running GUI test failed")
      mc.confirmDialog(title="GUI Test", icon="critical",
                         message="Could not run test:\n%s" % e, button=["OK"])


def maya_binary():
  """Path to the running Maya executable, via MAYA_LOCATION."""
  loc = os.environ.get("MAYA_LOCATION")
  if not loc:
    return None
  exe = "maya.exe" if os.name == "nt" else "maya"
  path = os.path.join(loc, "bin", exe)
  return path if os.path.isfile(path) else None


def restart_maya():
  """Best-effort: launch a fresh Maya, then quit this one (handles unsaved)."""
  from maya import cmds as mc

  binp = maya_binary()
  if not binp:
    mc.confirmDialog(
        title="Restart Maya", icon="warning",
        message="Couldn't locate the Maya executable (MAYA_LOCATION unset).\n"
                "Please restart Maya manually.", button=["OK"])
    return

  if mc.file(query=True, modified=True):
    ans = mc.confirmDialog(
        title="Unsaved changes",
        message="Your scene has unsaved changes that may be lost on restart.",
        button=["Save & Restart", "Restart Anyway", "Cancel"],
        cancelButton="Cancel", dismissString="Cancel")
    if ans == "Cancel":
      return
    if ans == "Save & Restart":
      if not mc.file(query=True, sceneName=True):
        mc.confirmDialog(
            title="Save first",
            message="Scene is untitled — save it manually, then restart.",
            button=["OK"])
        return
      try:
        mc.file(save=True)
      except Exception as e:
        mc.confirmDialog(title="Save failed", icon="critical",
                           message=str(e), button=["OK"])
        return

  try:
    subprocess.Popen([binp])
  except Exception as e:
    logger.exception("relaunch failed")
    mc.confirmDialog(title="Restart Maya", icon="critical",
                       message="Could not launch a new Maya:\n%s" % e,
                       button=["OK"])
    return
  # Quit after the new instance has been spawned; force since save is handled.
  mc.evalDeferred(lambda: mc.quit(force=True))
