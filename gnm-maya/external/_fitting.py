"""GNM's 68 facial landmarks, and fitting identity to 3D targets for them.

The 68 locators the artist drags (Live Sculpt) are the targets: identity is
ridge-solved so the head's landmarks land on them. Feature zones use the same
landmarks as anchors. Runs only in the module runtime (needs numpy), never in
mayapy. (Photos are fitted by Google's own code: see _predict.py.)

GNM landmark definition (external/gnm_repo/gnm/shape/data/landmarks/
head_sparse_68.txt): 68 rows of 3 (vertex_index, barycentric_weight) pairs;
each landmark is a barycentric combination of 3 mesh vertices, in the
dlib/iBUG-68 layout (jaw 0-16, brows 17-26, nose 27-35, eyes 36-47, mouth
48-67) except that the left-jaw segment 2-6 is stored in reverse.
"""

from __future__ import annotations

import os
import sys

_GNM_REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gnm_repo")
if _GNM_REPO not in sys.path:
  sys.path.insert(0, _GNM_REPO)

import numpy as np
from gnm.shape import gnm_landmarks as _L


def load_landmarks_config():
  """Loads the head_sparse_68 barycentric landmark definition.

  Returns:
    LandmarksConfiguration with .indices (68, 3) int32 vertex indices and
    .weights (68, 3) float32 barycentric weights (rows sum to ~1).
  """
  return _L.load_landmarks(_L.GNMLandmarksType.HEAD_SPARSE_68)


def config_for(model):
  """The 68 landmarks on ``model``'s own vertex numbering. They are defined
  on GNM Head's; GNM Body carries that mesh under other indices."""
  import types
  import _gnm_core as core
  cfg = load_landmarks_config()
  if core.kind_of(model) == "head":
    return cfg
  return types.SimpleNamespace(
      indices=core.head_map(model)[np.asarray(cfg.indices)],
      weights=cfg.weights)


def landmarks_3d(vertices, cfg=None):
  """Evaluates the 68 3D landmark positions on a (V, 3) vertex array."""
  if cfg is None:
    cfg = load_landmarks_config()
  vertices = np.asarray(vertices, np.float32)
  return (cfg.weights[:, :, None] * vertices[cfg.indices]).sum(axis=1)


def landmark_matrices(model, cfg=None):
  """Precomputes the landmark-restricted template and identity basis.

  Args:
    model: A gnm_numpy.GNM instance (HEAD variant).
    cfg: Optional LandmarksConfiguration; loaded if omitted.

  Returns:
    (t0, B): t0 float32 (68, 3) template landmark positions; B float32
    (identity_dim, 68, 3) per-coefficient landmark displacement basis, so
    landmarks(identity) = t0 + einsum('k,kld->ld', identity, B).
  """
  if cfg is None:
    cfg = config_for(model)
  t0 = landmarks_3d(model(), cfg)
  basis = np.asarray(model.vertex_identity_basis, np.float32)  # (I, V, 3)
  # Restrict to the landmark support vertices, then blend barycentrically.
  sub = basis[:, cfg.indices]                                  # (I, 68, 3, 3)
  B = np.einsum("kljd,lj->kld", sub, cfg.weights)
  return t0.astype(np.float32), B.astype(np.float32)


def fit_identity_3d(targets, model, expression=None, lam=1.0, clamp=3.0,
                    prior=None):
  """Fits identity coefficients to 68 TARGET 3D landmark positions.

  Used by the 'fit head to edited landmark locators' feature: the artist drags
  the locators in 3D and we ridge-solve the identity basis so the head's
  landmarks match. Linear (no camera), so it is exact up to regularization.

  Args:
    targets: (68, 3) desired landmark positions, GNM landmark order, in the
      model's object space.
    model: gnm_numpy.GNM head model.
    expression: optional current expression coefficients; its landmark
      contribution is subtracted so identity absorbs only identity-shaped
      change.
    lam: Tikhonov strength, normalized by the basis column scale (coefficients
      are ~N(0,1)).
    clamp: clamp the solved coefficients to [-clamp, clamp].
    prior: optional current identity coefficients. The ridge then pulls the
      solution toward THIS face rather than toward the average head, so
      everything the locators don't constrain (gender, ethnicity, overall
      likeness) is preserved and only the dragged features change.

  Returns:
    float32 (identity_dim,) identity coefficients.
  """
  targets = np.asarray(targets, np.float32).reshape(68, 3)
  import _gnm_core as core
  cfg = config_for(model)
  t0, B = landmark_matrices(model, cfg)
  # On GNM Body only the face follows the landmarks: bones, body and hands
  # stay as they are (a longer spine also "moves" a landmark).
  regions = core.identity_regions(model)
  if regions:
    B = B.copy()
    B[[i for k, v in regions.items() if k != "face" for i in v]] = 0.0
  base = t0
  if expression is not None:
    expr = np.asarray(expression, np.float32).reshape(-1)
    base = landmarks_3d(model(expression=expr[None, :])[0], cfg)
  r = (targets - base).reshape(-1)                    # (204,)
  A = B.reshape(B.shape[0], -1).T                     # (204, I)
  scale = float(np.linalg.norm(A, axis=0).mean())
  reg = (lam * scale) ** 2 * np.eye(A.shape[1], dtype=np.float64)
  rhs = A.T.astype(np.float64) @ r.astype(np.float64)
  if prior is not None:
    p0 = np.zeros(A.shape[1], np.float64)
    pv = np.asarray(prior, np.float64).reshape(-1)
    p0[:min(p0.size, pv.size)] = pv[:p0.size]
    rhs = rhs + reg @ p0                     # min ||Ax-r||^2 + lam||x-prior||^2
  sol = np.linalg.solve(A.T.astype(np.float64) @ A.astype(np.float64) + reg,
                        rhs)
  return np.clip(sol, -clamp, clamp).astype(np.float32)
