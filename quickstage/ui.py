# SPDX-License-Identifier: GPL-3.0-or-later
"""View3D > Sidebar > QuickStage: five panels."""

import bpy
from bpy.types import Panel

from . import presets, rig, rigmath

NO_RIG_MSG = "Run Auto-Fit to create the rig"


def _mode_ok(context):
    m = context.mode
    return m == "OBJECT" or m == "POSE" or m.startswith("EDIT")


class _QSPanel:
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "QuickStage"

    @classmethod
    def poll(cls, context):
        return _mode_ok(context) and hasattr(context.scene, "quickstage")


def _gate(layout):
    if not rig.rig_exists():
        layout.enabled = False
        layout.label(text=NO_RIG_MSG, icon="INFO")
        return False
    return True


class QUICKSTAGE_PT_stage_setup(_QSPanel, Panel):
    bl_idname = "QUICKSTAGE_PT_stage_setup"
    bl_label = "Stage Setup"
    bl_options = {"HIDE_HEADER"}
    bl_order = 0

    def draw(self, context):
        layout = self.layout
        qs = context.scene.quickstage
        layout.label(text="STAGE SETUP")
        engine = context.scene.render.engine
        if engine != "CYCLES":
            box = layout.box()
            row = box.row()
            row.alert = True
            nice = {"BLENDER_EEVEE_NEXT": "EEVEE", "BLENDER_EEVEE": "EEVEE",
                    "BLENDER_WORKBENCH": "Workbench"}.get(engine, engine)
            row.label(text="Render engine is %s" % nice, icon="ERROR")
            box.operator("quickstage.switch_to_cycles")
        col = layout.column()
        col.scale_y = 1.6
        col.operator("quickstage.auto_fit", text="Auto-Fit Studio Rig", icon="MOD_BUILD")
        layout.operator("quickstage.clear_rig", text="Clear Rig", icon="TRASH")
        row = layout.row()
        row.active = False
        if rig.rig_exists():
            row.label(text="Rig: Active \u00b7 Hero R = %.2f m \u00b7 %d objects" % (qs.hero_radius, qs.hero_count))
        else:
            row.label(text="Rig: none \u2014 select hero objects")


class QUICKSTAGE_PT_presets(_QSPanel, Panel):
    bl_idname = "QUICKSTAGE_PT_presets"
    bl_label = "Lighting Presets"
    bl_order = 1

    def draw(self, context):
        layout = self.layout
        qs = context.scene.quickstage
        if not _gate(layout):
            pass
        grid = layout.grid_flow(row_major=True, columns=2, even_columns=True, align=True)
        for pid in presets.PRESET_ORDER:
            active = pid == qs.active_preset
            text = presets.label(pid) + ("*" if active and qs.preset_modified else "")
            op = grid.operator("quickstage.apply_preset", text=text, depress=active)
            op.preset_id = pid
        row = layout.row()
        row.scale_x = 0.8
        row.operator("quickstage.reset_preset", text="Reset Preset", icon="LOOP_BACK")


class QUICKSTAGE_PT_softboxes(_QSPanel, Panel):
    bl_idname = "QUICKSTAGE_PT_softboxes"
    bl_label = "Softbox Lights"
    bl_order = 2

    def draw(self, context):
        layout = self.layout
        qs = context.scene.quickstage
        _gate(layout)
        layout.prop(qs, "rig_exposure_ev", text="Rig Exposure", slider=True)
        role = qs.selected_light
        s = getattr(qs, role)
        row = layout.row(align=True)
        row.prop(qs, "selected_light", expand=True)
        row.separator()
        row.prop(s, "mute", text="", icon="HIDE_ON" if s.mute else "HIDE_OFF", toggle=True)
        op = row.operator("quickstage.solo_light", text="", icon="SOLO_ON" if qs.solo_role == role else "SOLO_OFF",
                          depress=qs.solo_role == role)
        op.role = role
        col = layout.column(align=True)
        col.prop(s, "intensity_ratio", slider=True)
        krow = col.row(align=True)
        krow.prop(s, "kelvin", slider=True)
        sw = krow.row(align=True)
        sw.enabled = False
        sw.scale_x = 0.35
        sw.prop(s, "kelvin_preview", text="")
        col.prop(s, "spread_deg", slider=True)
        if role == "key" and qs.gobo.enabled and s.spread_deg > presets.gobo_max_spread():
            col.label(text="Spread limited to 60\u00b0 while Gobo is on", icon="INFO")
        col.prop(s, "azimuth_deg", slider=True)
        col.prop(s, "elevation_deg", slider=True)
        col.prop(s, "distance_mult", slider=True)
        col.prop(s, "size_mult", slider=True)
        col.prop(s, "edge_feathering", slider=True)
        layout.row().prop(s, "gradient_type", expand=True)
        col = layout.column(align=True)
        col.prop(s, "gradient_rolloff", slider=True)
        if s.gradient_type == "LINEAR":
            col.prop(s, "gradient_angle_deg", slider=True)


class QUICKSTAGE_PT_gobo(_QSPanel, Panel):
    bl_idname = "QUICKSTAGE_PT_gobo"
    bl_label = "Procedural Gobo"
    bl_options = {"DEFAULT_CLOSED"}
    bl_order = 3

    def draw_header(self, context):
        self.layout.prop(context.scene.quickstage.gobo, "enabled", text="")

    def draw(self, context):
        layout = self.layout
        g = context.scene.quickstage.gobo
        _gate(layout)
        col = layout.column()
        col.active = g.enabled
        col.prop(g, "pattern")
        col.prop(g, "scale", slider=True)
        col.prop(g, "rotation_deg", slider=True)
        col.prop(g, "edge_softness", slider=True)
        if g.enabled:
            layout.label(text="Key spread limited to 60\u00b0 while Gobo is on", icon="INFO")


class QUICKSTAGE_PT_cyc(_QSPanel, Panel):
    bl_idname = "QUICKSTAGE_PT_cyc"
    bl_label = "Cyclorama Sweep"
    bl_options = {"DEFAULT_CLOSED"}
    bl_order = 4

    def draw(self, context):
        layout = self.layout
        c = context.scene.quickstage.cyc
        _gate(layout)
        row = layout.row()
        row.prop(c, "color")
        row.label(text=rigmath.linear_to_hex(c.color))
        layout.prop(c, "roughness", slider=True)
        row = layout.row()
        row.prop(c, "shadow_catcher")
        if c.shadow_catcher and not context.scene.render.film_transparent:
            row.operator("quickstage.enable_film_transparent", text="Enable Film Transparent")
        layout.prop(c, "visible")


CLASSES = (QUICKSTAGE_PT_stage_setup, QUICKSTAGE_PT_presets, QUICKSTAGE_PT_softboxes,
           QUICKSTAGE_PT_gobo, QUICKSTAGE_PT_cyc)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
