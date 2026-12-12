# Measures Cycles on-axis spread gain for a small area emitter -> spread_comp table.
import sys, math, json, importlib
import bpy
argv = sys.argv[sys.argv.index("--") + 1:]
MOD = argv[0]
sys.argv = [sys.argv[0], "--", MOD, "128"]
import addon_utils
addon_utils.enable(MOD, default_set=True)
src = open("/workspace/quickstage-extension/tests/live_acceptance.py").read()
head = src.split("# ---------------- 1.4 calibration")[0]
exec(compile(head, "live_head", "exec"))
cam = calib_setup(0.5)
qs = bpy.context.scene.quickstage
qs.key.size_mult = 0.2
qs.key.size_x_mult = 0.5
qs.key.size_y_mult = 0.5
qs.key.distance_mult = 6.0
qs.key.edge_feathering = 0.0
qs.key.gradient_rolloff = 0.0
presets.CONSTANTS["spread_comp_table"] = None
table = {}
for s in (10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 70, 80, 90, 100, 120, 140, 160, 170, 180):
    qs.key.spread_deg = s
    table[s] = sample(render("sp%d" % s), cam, key_point(0.5))
ref = table[180]
comp = {s: round(ref / v, 5) for s, v in table.items()}
print("SPREADTABLE", json.dumps(comp))
