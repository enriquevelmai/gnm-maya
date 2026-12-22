"""GNM-Maya: generate Google GNM head meshes inside Autodesk Maya.

The heavy GNM model runs in a self-contained portable Python runtime shipped
with this module (``<module>/runtime``); Maya only reads the resulting mesh and
builds it natively via OpenMaya. Nothing here imports numpy, so it is safe under
mayapy.

Public entry points:
    generate_head(...)    -> builds a random head, returns a GnmHead controller
    generate_body(...)    -> the same for a GNM Body (body + head + hands)
    generate_template()   -> builds the neutral template head
    show_ui()             -> opens the tabbed slider panel on the selection;
                             show_ui(new="body") starts a fresh body
    show_licenses()       -> opens the bundled-licenses viewer
"""

import logging as _logging

from gnm_maya.core.head import (generate_body, generate_head,
                                generate_template)

__all__ = ["generate_body", "generate_head", "generate_template", "show_ui", "show_licenses",
           "add_shelf_button", "check_updates", "check_tool_updates",
           "run_gui_test", "reload_package", "logger"]

__version__ = "2.0.0"


def _configure_logger():
  """One INFO stream handler so actions surface in Maya's Script Editor."""
  lg = _logging.getLogger("gnm_maya")
  if not lg.handlers:
    h = _logging.StreamHandler()
    h.setFormatter(_logging.Formatter("[GNM] %(levelname)s: %(message)s"))
    lg.addHandler(h)
    lg.setLevel(_logging.INFO)
    lg.propagate = False
  return lg


logger = _configure_logger()


def _disk_version():
  """The __version__ written in this package's __init__.py ON DISK (may be
  newer than the imported one right after a tool update)."""
  import os
  import re
  try:
    with open(os.path.join(os.path.dirname(__file__), "__init__.py")) as f:
      m = re.search(r'__version__\s*=\s*"([^"]+)"', f.read())
    return m.group(1) if m else __version__
  except Exception:
    return __version__


def reload_package():
  """Drop every gnm_maya submodule (and userSetup) from sys.modules so the
  next import loads the code currently on disk — used right after a tool
  update instead of forcing a Maya restart. Open panels keep working on the
  old code; re-open them to get the new one."""
  import sys
  for name in list(sys.modules):
    if name == "gnm_maya" or name.startswith("gnm_maya.") or name == "userSetup":
      del sys.modules[name]
  try:
    import userSetup
    userSetup.build_menu()
  except Exception:
    pass


def show_ui(new=None):
  """Open the panel on the selected GNM mesh; ``new`` = "head" / "body"
  starts a fresh one. Lazy import so importing the package never requires Qt.

  Self-heals after an update: if the code on disk is newer than what this
  session imported, the package is reloaded first (no restart needed)."""
  if _disk_version() != __version__:
    logger.info("gnm-maya %s on disk, %s loaded — reloading package",
                _disk_version(), __version__)
    reload_package()
    import gnm_maya as fresh
    return fresh.show_ui(new=new)
  from gnm_maya.ui import panel as ui
  return ui.show(new=new)


def show_licenses():
  """Open a dialog listing this module's and all bundled licenses."""
  from gnm_maya.ui import licenses
  return licenses.show()


def add_shelf_button(shelf=None):
  """Add a 'GNM Head' button to the active (or named) Maya shelf."""
  from gnm_maya.ui import shelf as _shelf
  return _shelf.add_shelf_button(shelf)


def check_updates():
  """Check google/GNM (the vendored model) for updates and offer to
  download them."""
  from gnm_maya.services import updater
  return updater.show_update_dialog()


def check_tool_updates():
  """Check gnm-maya (this tool) for updates and offer to self-update.

  Unlike check_updates() (the GNM model), an update here changes the tool's
  own code, so applying it requires restarting Maya afterwards.
  """
  from gnm_maya.services import tool_updater
  return tool_updater.show_update_dialog()


def run_gui_test():
  """Execute the GUI smoke test in this Maya session (opens the panel)."""
  import os
  from gnm_maya.core import config
  path = os.path.join(config.MODULE_ROOT, "tests", "gui_smoke_test.py")
  with open(path) as f:
    code = f.read()
  namespace = {"__file__": path, "__name__": "__gnm_gui_test__"}
  exec(compile(code, path, "exec"), namespace)
  return namespace.get("_PANEL")
