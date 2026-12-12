# Diagnostic: does the gobo card block light, and how crisp can spec geometry get?
import sys, math, json
import bpy, numpy as np
argv = sys.argv[sys.argv.index("--") + 1:]
src = open("/workspace/quickstage-extension/tests/live_acceptance.py").read()
exec(compile(src.split("# ---------------- 1.4 calibration")[0], "live_head", "exec"))
reset_scene(); make_hero(0.25); cam = make_camera(0.25, (0, -9, 9))
bpy.ops.quickstage.auto_fit(); bpy.ops.quickstage.apply_preset(preset_id="sunlit_window")
qs = bpy.context.scene.quickstage; qs.solo_role = "key"
def stats(tag):
    qs.gobo.enabled = False; off = lum(render(tag + "_off"))
    qs.gobo.enabled = True; on = lum(render(tag + "_on"))
    m = off > np.percentile(off, 60); r = on[m] / off[m]
    return dict(mean_ratio=round(float(r.mean()), 3), p5=round(float(np.percentile(r, 5)), 3), p95=round(float(np.percentile(r, 95)), 3),
                shadow_frac=round(float((r < 0.35).mean()), 3))
out = {}
qs.gobo.pattern = "VENETIAN"; qs.gobo.scale = 6
out["venetian_spec_geometry"] = stats("diag_ven")
qs.gobo.pattern = "MULLIONS"; qs.gobo.scale = 3
out["mullions_spec_geometry"] = stats("diag_mul")
qs.key.size_mult = 0.2
out["mullions_key_size_0.2"] = stats("diag_mul_small")
presets.CONSTANTS["gobo_card_distance_frac"] = 0.25
qs.key.size_mult = 0.2; rig.sync(bpy.context.scene)
out["mullions_key0.2_frac0.25"] = stats("diag_mul_close")
print("DIAG", json.dumps(out))
