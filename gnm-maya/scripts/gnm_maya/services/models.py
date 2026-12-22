"""Google's GNM v4 model files: what they are, where they live, fetching them.

Since v4 the google/GNM repo holds only code; the weights are published on
Hugging Face (Apache-2.0, no account needed). Upstream would download them to
a cache in the user's home; here they go inside the module, like everything
else, to ``external/gnm_weights/``.

Each file is pinned to an exact revision and SHA-256, so every install runs the
weights this version was tested with. Downloads resume after a dropped
connection (Hugging Face's CDN does stall now and then on big files).
"""

from __future__ import annotations

import hashlib
import logging
import os
import time
import urllib.error
import urllib.request

from gnm_maya.core import config

logger = logging.getLogger(__name__)

WEIGHTS_DIR = os.path.join(config.EXTERNAL_DIR, "gnm_weights")

_GNM = "gnm-v4/resolve/e79c193317f634d9d608118cd15035fe7ed69a03/v4_0/"
_GLR = ("glr-v4/resolve/e7139c988ea7c1c6f0fc481fc0a5d7198f0f217a/"
        "v4_0/tflite/glr_head_small/")
_MAP = ("gnm-expression-mapper-v4/resolve/"
        "90363294a9c1d3cefc2e983c6ab9e75ae34d178f/"
        "v4_0/tflite/gnm_head_pca_to_openxr/")

_BODY = "gnm-v4/resolve/8d61589a34a9d2edbaf29a36bf280421f3aab632/v4_0/"

_GMR = ("gmr-v4/resolve/d035e2875e132e7b82924862c5e05974b041364c/"
        "v4_0/tflite/gmr_head/")

# group -> [(local path, Hugging Face path, bytes, sha256)]
FILES = {
    # The head itself, and the same head with 68 named face blendshapes.
    "head": [
        ("gnm_head.npz", _GNM + "gnm_head.npz", 53838789,
         "89bfb586614cf9baf7afbbe552877d6e96ea9d1877117fb8d01ebca0b0a2fc44"),
        ("gnm_openxr_head.npz", _GNM + "gnm_openxr_head.npz", 33613623,
         "92b12b276fa9612c529ff58ff68847691ba31ec3551f498f8f7e32a5dc544229"),
    ],
    # Optional: GNM Body (preview), body + head + hands in one mesh. Fetched
    # the first time a body is created.
    "body": [
        ("gnm_body.npz", _BODY + "gnm_body.npz", 78725750,
         "262c7a3ff1a3b28926b3b251324a58c465eace7a8d1950c9da28f41db3556353"),
    ],
    # Photo / video only: the face landmark detector, and the model that turns
    # a GNM expression into those 68 blendshape weights.
    "prediction": [
        ("glr_small/metadata.json", _GLR + "metadata.json", 74506,
         "6e3426d4e9d84eeef0fc6fd29b00ed01ce7ea57d7da85e729a00c16bf41102b2"),
        ("glr_small/model.tflite", _GLR + "model.tflite", 33359088,
         "3bc19356b095dd4973e9781c771eb0838787f7dc5c3e1544b56c7670d01cb174"),
        ("openxr_mapper/model.tflite", _MAP + "model.tflite", 2707332,
         "3ad858ea7c74dc6f01af3a76f442717d99de555d19616254a2271d0b5df97ea1"),
    ],
    # Optional: Google's mesh regressor. It guesses the whole face, tongue
    # included, from the picture; the fit then starts from that guess instead
    # of from a neutral face. Without it the optimizer never finds a tongue
    # that is sticking out (measured on Google's sample clips).
    "tongue": [
        ("gmr/metadata.json", _GMR + "metadata.json", 1615,
         "2f5a27643cbf29a6d534668f2228aa8b86e2d701e61c9c78d19225025dad15e8"),
        ("gmr/model.tflite", _GMR + "model.tflite", 1872660656,
         "6ad55f8ce0404940b7ac1da758ec7a663f7b433de20f6d3146c41506ddf7e877"),
    ],
}

_RETRIES = 8
_STALL_SECONDS = 20  # no data for this long = dropped; reconnect and resume


def path(name):
  return os.path.join(WEIGHTS_DIR, *name.split("/"))


def available(group):
  """Files are verified when downloaded, so the size is enough here."""
  return all(os.path.isfile(path(n)) and os.path.getsize(path(n)) == size
             for n, _url, size, _sha in FILES[group])


def megabytes(group):
  return round(sum(f[2] for f in FILES[group]) / 1e6)


def _sha256(p):
  h = hashlib.sha256()
  with open(p, "rb") as f:
    for block in iter(lambda: f.read(1 << 20), b""):
      h.update(block)
  return h.hexdigest()


def _fetch(url, dest, size, sha, progress):
  """Download ``url`` to ``dest``: resumes, retries, verifies, then renames."""
  os.makedirs(os.path.dirname(dest), exist_ok=True)
  part = dest + ".part"
  error = None
  for attempt in range(_RETRIES):
    have = os.path.getsize(part) if os.path.isfile(part) else 0
    if have > size:
      os.remove(part)
      have = 0
    if have < size:
      req = urllib.request.Request(url, headers={"User-Agent": "gnm-maya"})
      if have:
        req.add_header("Range", "bytes=%d-" % have)
      try:
        with urllib.request.urlopen(req, timeout=_STALL_SECONDS) as r:
          if have and r.status != 206:  # server ignored the range
            have = 0
          with open(part, "ab" if have else "wb") as f:
            while True:
              block = r.read(1 << 18)
              if not block:
                break
              f.write(block)
              have += len(block)
              progress(have)
      except OSError as e:  # URLError, timeouts and resets are all OSError
        error = e
        logger.warning("Download interrupted (%s); resuming…", e)
        time.sleep(min(2 ** attempt, 10))
        continue
    if os.path.getsize(part) != size:
      error = RuntimeError("the connection closed early")
      continue
    if _sha256(part) != sha:
      os.remove(part)
      error = RuntimeError("the file arrived damaged (checksum mismatch)")
      continue
    os.replace(part, dest)
    return
  raise RuntimeError("Could not download %s from huggingface.co:\n%s"
                     % (os.path.basename(dest), error))


def ensure(group, status=lambda msg: None, tick=lambda msg: None):
  """Download whatever is missing in ``group``. ``status`` announces a step,
  ``tick`` refreshes its text (megabytes so far). Returns True if it did."""
  if available(group):
    return False
  total = megabytes(group)
  label = {"head": "GNM v4 model",
           "body": "GNM Body model",
           "prediction": "face tracking models",
           "tongue": "tongue tracking model"}[group]
  status("Downloading the %s (%d MB)…" % (label, total))
  done = 0
  for name, rel, size, sha in FILES[group]:
    dest = path(name)
    if not (os.path.isfile(dest) and os.path.getsize(dest) == size):
      shown = {"mb": -1}

      def progress(have, base=done, shown=shown):
        mb = int((base + have) / 1e6)
        if mb != shown["mb"]:
          shown["mb"] = mb
          tick("Downloading the %s (%d / %d MB)…" % (label, mb, total))

      _fetch("https://huggingface.co/google/" + rel, dest, size, sha, progress)
    done += size
  logger.info("%s ready in %s", label, WEIGHTS_DIR)
  return True
