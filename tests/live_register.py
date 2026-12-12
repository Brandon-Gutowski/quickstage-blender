import bpy, addon_utils, sys
M = "bl_ext.user_default.quickstage"
addon_utils.enable(M, default_set=True)
pts = [c for c in ("QUICKSTAGE_PT_stage_setup","QUICKSTAGE_PT_presets","QUICKSTAGE_PT_softboxes","QUICKSTAGE_PT_gobo","QUICKSTAGE_PT_cyc") if hasattr(bpy.types, c)]
ops = [o for o in ("auto_fit","clear_rig","apply_preset","reset_preset","solo_light","switch_to_cycles","enable_film_transparent") if hasattr(bpy.ops.quickstage, o)]
EEVEE = [i.identifier for i in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items if "EEVEE" in i.identifier][0]
bpy.context.scene.render.engine = EEVEE
bpy.ops.object.select_all(action="DESELECT")
r = bpy.ops.quickstage.auto_fit()
eng_untouched = bpy.context.scene.render.engine == EEVEE
bpy.ops.quickstage.switch_to_cycles()
addon_utils.disable(M); gone = not hasattr(bpy.types.Scene, "quickstage")
addon_utils.enable(M); back = hasattr(bpy.types.Scene, "quickstage")
print("BLENDER_VERSION", bpy.app.version_string)
print("REG", len(pts), len(ops), "autofit_no_selection=", r, "engine_untouched=", eng_untouched, "cycles_after_button=", bpy.context.scene.render.engine, "unregister_ok=", gone, "reregister_ok=", back)
