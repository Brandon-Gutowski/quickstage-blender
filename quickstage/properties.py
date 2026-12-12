# SPDX-License-Identifier: GPL-3.0-or-later
"""scene.quickstage PropertyGroups. Update callbacks push values onto rig objects."""

import bpy
from bpy.props import (BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty,
                       IntProperty, PointerProperty, StringProperty)
from bpy.types import PropertyGroup

from . import rig, rigmath


def _edit(self, context):
    rig.on_property_edit(self.id_data, mark_modified=True)


def _edit_nomark(self, context):
    rig.on_property_edit(self.id_data, mark_modified=False)


def _kelvin_preview(self):
    return rigmath.kelvin_to_display_rgb(self.kelvin)


class QS_LightSettings(PropertyGroup):
    mute: BoolProperty(name="Mute", default=False, update=_edit_nomark)
    intensity_ratio: FloatProperty(name="Intensity", min=0.0, max=4.0, default=1.0, precision=2, update=_edit)
    kelvin: FloatProperty(name="Kelvin", min=1500.0, max=12000.0, default=6500.0, step=1000, precision=0, update=_edit)
    kelvin_preview: FloatVectorProperty(name="Kelvin Preview", subtype="COLOR_GAMMA", size=3, get=_kelvin_preview)
    spread_deg: FloatProperty(name="Beam Spread", min=10.0, max=180.0, default=180.0, precision=0, update=_edit)
    azimuth_deg: FloatProperty(name="Orbit (Azimuth)", min=-180.0, max=180.0, default=0.0, precision=0, update=_edit)
    elevation_deg: FloatProperty(name="Elevation", min=-10.0, max=89.0, default=30.0, precision=0, update=_edit)
    distance_mult: FloatProperty(name="Distance", min=1.5, max=10.0, default=3.0, precision=2, update=_edit)
    size_mult: FloatProperty(name="Size", min=0.2, max=4.0, default=1.0, precision=2, update=_edit)
    size_x_mult: FloatProperty(name="Shape Width (xR)", min=0.01, max=20.0, default=2.2, update=_edit)
    size_y_mult: FloatProperty(name="Shape Height (xR)", min=0.01, max=20.0, default=2.2, update=_edit)
    edge_feathering: FloatProperty(name="Edge Feathering", min=0.0, max=1.0, default=0.5, subtype="FACTOR", update=_edit)
    gradient_type: EnumProperty(name="Gradient Mode", items=(
        ("LINEAR", "Linear", "Linear gradient across the softbox"),
        ("RADIAL", "Radial", "Bright center, dimmer edges"),
    ), default="LINEAR", update=_edit)
    gradient_rolloff: FloatProperty(name="Gradient Rolloff", min=0.0, max=1.0, default=0.0, subtype="FACTOR", update=_edit)
    gradient_angle_deg: FloatProperty(name="Gradient Direction", min=0.0, max=360.0, default=180.0, precision=0, update=_edit)


class QS_GoboSettings(PropertyGroup):
    enabled: BoolProperty(name="Enable Gobo", default=False, update=_edit)
    pattern: EnumProperty(name="Pattern", items=(
        ("VENETIAN", "Venetian Blinds", "Horizontal slats"),
        ("MULLIONS", "Window Mullions", "Window pane grid"),
        ("FOLIAGE", "Dappled Foliage", "Organic leaf breakup"),
    ), default="VENETIAN", update=_edit)
    scale: FloatProperty(name="Scale", min=1.0, max=30.0, default=9.0, update=_edit)
    rotation_deg: FloatProperty(name="Rotation", min=-180.0, max=180.0, default=0.0, precision=0, update=_edit)
    edge_softness: FloatProperty(name="Edge Softness", min=0.0, max=1.0, default=0.3, subtype="FACTOR", update=_edit)


class QS_CycSettings(PropertyGroup):
    color: FloatVectorProperty(name="Sweep Color", subtype="COLOR", size=3, min=0.0, max=1.0,
                               default=(0.3419, 0.3419, 0.3419), update=_edit)
    roughness: FloatProperty(name="Roughness", min=0.0, max=1.0, default=0.65, subtype="FACTOR", update=_edit)
    shadow_catcher: BoolProperty(name="Shadow Catcher (Cycles)", default=False, update=_edit)
    visible: BoolProperty(name="Visible", default=True, update=_edit_nomark)


class QuickStageSettings(PropertyGroup):
    active_preset: StringProperty(name="Active Preset", default="")
    preset_modified: BoolProperty(name="Preset Modified", default=False)
    rig_exposure_ev: FloatProperty(name="Rig Exposure", min=-3.0, max=3.0, default=0.0, precision=1, update=_edit)
    selected_light: EnumProperty(name="Light", items=(
        ("key", "Key", ""), ("fill", "Fill", ""), ("rim", "Rim", "")), default="key")
    solo_role: EnumProperty(name="Solo", items=(
        ("NONE", "None", ""), ("key", "Key", ""), ("fill", "Fill", ""), ("rim", "Rim", "")),
        default="NONE", update=_edit_nomark)
    key: PointerProperty(type=QS_LightSettings)
    fill: PointerProperty(type=QS_LightSettings)
    rim: PointerProperty(type=QS_LightSettings)
    gobo: PointerProperty(type=QS_GoboSettings)
    cyc: PointerProperty(type=QS_CycSettings)
    hero_radius: FloatProperty(name="Hero R", default=0.5, min=0.0, unit="LENGTH")
    hero_center: FloatVectorProperty(name="Hero Center", size=3, default=(0.0, 0.0, 0.0), subtype="TRANSLATION")
    floor_z: FloatProperty(name="Floor Z", default=0.0, unit="LENGTH")
    hero_count: IntProperty(name="Hero Objects", default=0)


CLASSES = (QS_LightSettings, QS_GoboSettings, QS_CycSettings, QuickStageSettings)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Scene.quickstage = PointerProperty(type=QuickStageSettings)


def unregister():
    del bpy.types.Scene.quickstage
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
