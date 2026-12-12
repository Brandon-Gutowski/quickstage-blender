# SPDX-License-Identifier: GPL-3.0-or-later
"""QuickStage operators. No timers, no modal operators."""

import bpy
from bpy.props import EnumProperty, StringProperty
from bpy.types import Operator

from . import presets, rig


class QUICKSTAGE_OT_auto_fit(Operator):
    bl_idname = "quickstage.auto_fit"
    bl_label = "Auto-Fit Studio Rig"
    bl_description = "Build or refit the studio rig around the selected hero objects"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        ok, msg = rig.auto_fit(context)
        if not ok:
            self.report({"WARNING"}, msg)
            return {"CANCELLED"}
        self.report({"INFO"}, msg)
        return {"FINISHED"}


class QUICKSTAGE_OT_clear_rig(Operator):
    bl_idname = "quickstage.clear_rig"
    bl_label = "Clear Rig"
    bl_description = "Delete the QuickStage rig and purge orphaned QS_ data only"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        n, purged = rig.clear_rig(context.scene)
        self.report({"INFO"}, "Removed %d rig objects, purged %d QS_ data-blocks" % (n, purged))
        return {"FINISHED"}


class QUICKSTAGE_OT_apply_preset(Operator):
    bl_idname = "quickstage.apply_preset"
    bl_label = "Apply Preset"
    bl_description = "Apply a lighting preset (only changes values, never creates objects)"
    bl_options = {"REGISTER", "UNDO"}

    preset_id: StringProperty(name="Preset")

    @classmethod
    def description(cls, context, props):
        p = presets.PRESETS.get(props.preset_id)
        return p["intent"] if p else cls.bl_description

    def execute(self, context):
        if self.preset_id not in presets.PRESETS:
            self.report({"ERROR"}, "Unknown preset %r" % self.preset_id)
            return {"CANCELLED"}
        rig.apply_preset(context.scene, self.preset_id)
        return {"FINISHED"}


class QUICKSTAGE_OT_reset_preset(Operator):
    bl_idname = "quickstage.reset_preset"
    bl_label = "Reset Preset"
    bl_description = "Re-apply the active preset's exact numbers"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        pid = context.scene.quickstage.active_preset or presets.DEFAULT_PRESET
        rig.apply_preset(context.scene, pid)
        return {"FINISHED"}


class QUICKSTAGE_OT_solo_light(Operator):
    bl_idname = "quickstage.solo_light"
    bl_label = "Solo Light"
    bl_description = "Toggle solo for this light (others go dark)"
    bl_options = {"REGISTER", "UNDO"}

    role: EnumProperty(items=(("key", "Key", ""), ("fill", "Fill", ""), ("rim", "Rim", "")))

    def execute(self, context):
        qs = context.scene.quickstage
        qs.solo_role = "NONE" if qs.solo_role == self.role else self.role
        return {"FINISHED"}


class QUICKSTAGE_OT_switch_to_cycles(Operator):
    bl_idname = "quickstage.switch_to_cycles"
    bl_label = "Switch to Cycles"
    bl_description = "Set the render engine to Cycles"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        context.scene.render.engine = "CYCLES"
        return {"FINISHED"}


class QUICKSTAGE_OT_enable_film_transparent(Operator):
    bl_idname = "quickstage.enable_film_transparent"
    bl_label = "Enable Film Transparent"
    bl_description = "Turn on Render > Film > Transparent so the shadow catcher outputs alpha"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        context.scene.render.film_transparent = True
        return {"FINISHED"}


CLASSES = (
    QUICKSTAGE_OT_auto_fit, QUICKSTAGE_OT_clear_rig, QUICKSTAGE_OT_apply_preset,
    QUICKSTAGE_OT_reset_preset, QUICKSTAGE_OT_solo_light, QUICKSTAGE_OT_switch_to_cycles,
    QUICKSTAGE_OT_enable_film_transparent,
)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
