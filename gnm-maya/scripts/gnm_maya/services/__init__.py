"""SERVICES layer: downloads, updates, and optional-dependency installs.

``bootstrap`` performs the first-run setup (portable runtime, Google's GNM
code, the model files, shape-gallery render). ``updater`` tracks the vendored
google/GNM code and ``models`` holds the pinned GNM v4 weights;
``tool_updater`` self-updates this tool from its GitHub repo; ``prediction``
installs the optional tracking stack and runs photo / video fits. All use
stdlib networking only and install strictly inside the module folder.
"""
