# SPDX-License-Identifier: GPL-3.0-or-later
"""Studio Softbox & Gobo Quick-Stage: procedural Cycles studio rig (Blender 4.2+ extension)."""

from . import operators, properties, ui

_MODULES = (properties, operators, ui)


def register():
    for m in _MODULES:
        m.register()


def unregister():
    for m in reversed(_MODULES):
        m.unregister()
