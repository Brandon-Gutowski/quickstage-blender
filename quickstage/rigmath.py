# SPDX-License-Identifier: GPL-3.0-or-later
"""Pure math for QuickStage (no bpy). Mirrors spec sections 1.1-1.7."""

import math

AUTO_FIT_MIN_DISTANCE_MULT = 1.6
GOBO_MIN_DISTANCE_R = 1.5


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def hero_radius(bbox_min, bbox_max, r_min=0.05):
    """R = max(half the bbox diagonal, r_min)."""
    d = math.sqrt(sum((b - a) ** 2 for a, b in zip(bbox_min, bbox_max)))
    return max(0.5 * d, r_min)


def bbox_center(bbox_min, bbox_max):
    return tuple(0.5 * (a + b) for a, b in zip(bbox_min, bbox_max))


def direction(az_deg, el_deg, el_limits=(-10.0, 89.0)):
    """Unit vector from hero center toward the light (world axes, camera at -Y)."""
    el = math.radians(clamp(el_deg, el_limits[0], el_limits[1]))
    az = math.radians(az_deg)
    return (math.cos(el) * math.sin(az), -math.cos(el) * math.cos(az), math.sin(el))


def light_position(center, R, az_deg, el_deg, distance_mult, el_limits=(-10.0, 89.0)):
    D = distance_mult * R
    d = direction(az_deg, el_deg, el_limits)
    return (center[0] + D * d[0], center[1] + D * d[1], center[2] + D * d[2])


def light_size(size_x_mult, size_y_mult, size_mult, R):
    return (size_x_mult * size_mult * R, size_y_mult * size_mult * R)


def mute_factor(role, muted, solo_role):
    if muted:
        return 0.0
    if solo_role not in (None, "", "NONE") and solo_role != role:
        return 0.0
    return 1.0


def light_energy(base_w, intensity_ratio, distance_mult, R, rig_exposure_ev, mute):
    """energy_W = BASE * ratio * (distance_mult*R)^2 * 2^EV * mute_factor."""
    return base_w * intensity_ratio * (distance_mult * R) ** 2 * (2.0 ** rig_exposure_ev) * mute


def spread_comp(spread_deg, table):
    """Interpolate (log-linear) the measured spread compensation table {deg: factor}."""
    if not table:
        return 1.0
    pts = sorted((float(k), float(v)) for k, v in table.items())
    if spread_deg <= pts[0][0]:
        return pts[0][1]
    if spread_deg >= pts[-1][0]:
        return pts[-1][1]
    for (s0, v0), (s1, v1) in zip(pts, pts[1:]):
        if s0 <= spread_deg <= s1:
            t = (spread_deg - s0) / (s1 - s0)
            return math.exp(math.log(v0) + t * (math.log(v1) - math.log(v0)))
    return 1.0


def irradiance_proxy(energy_w, distance_mult, R):
    """~P/D^2: the quantity that must be R-invariant."""
    return energy_w / (distance_mult * R) ** 2


def effective_key_spread(spread_deg, gobo_enabled, cap_deg=60.0):
    return min(spread_deg, cap_deg) if gobo_enabled else spread_deg


def gobo_card_distance(distance_mult, R, frac=0.6):
    return max(frac * distance_mult * R, GOBO_MIN_DISTANCE_R * R)


def gobo_card_size(size_x_mult, size_y_mult, size_mult, R):
    w = 1.3 * R * (0.6 * size_x_mult * size_mult + 0.8)
    h = 1.3 * R * (0.6 * size_y_mult * size_mult + 0.8)
    return (w, h)


def gobo_softness_h(edge_softness):
    return 0.01 + 0.20 * edge_softness


def feather_width(f):
    return max(0.9 * f, 0.001)


# ---- reference implementations of the node math (used by tests) ----

def smoothstep(e0, e1, x):
    if e1 == e0:
        return 0.0 if x < e0 else 1.0
    t = clamp((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def softbox_edge_mask(px, py, f):
    e = 1.0 - max(abs(px), abs(py))
    return smoothstep(0.0, feather_width(f), e)


def softbox_gradient(px, py, gradient_type, rolloff, angle_deg):
    if gradient_type == "LINEAR":
        th = math.radians(angle_deg or 0.0)
        t = (px * math.sin(th) + py * math.cos(th) + 1.0) / 2.0
        return 1.0 - rolloff * smoothstep(0.0, 1.0, t)
    if gradient_type == "RADIAL":
        r = clamp(math.hypot(px, py), 0.0, 1.0)
        return 1.0 - rolloff * smoothstep(0.0, 1.0, r)
    return 1.0


def _fract(x):
    return x - math.floor(x)


def gobo_rotate_uv(u, v, rotation_deg):
    """Clockwise rotation as seen from the light about (0.5, 0.5)."""
    a = -math.radians(rotation_deg)
    du, dv = u - 0.5, v - 0.5
    return (0.5 + du * math.cos(a) - dv * math.sin(a), 0.5 + du * math.sin(a) + dv * math.cos(a))


def gobo_venetian(u, v, scale, edge_softness):
    h = gobo_softness_h(edge_softness)
    s = _fract(v * scale)
    return smoothstep(0.0, h, s) * (1.0 - smoothstep(0.55, 0.55 + h, s))


def gobo_mullions(u, v, scale, edge_softness):
    h = gobo_softness_h(edge_softness)

    def bar(x):
        f = _fract(x * scale)
        d = min(f, 1.0 - f)
        return 1.0 - smoothstep(0.04, 0.04 + h, d)
    return max(bar(u), bar(v))


def cyc_profile(cy, floor_z, R, segments=16):
    """(y, z) profile points: floor -> cove (radius 2R) -> wall, extruded along X."""
    y_front = cy - 12.0 * R
    y_wall = cy + 7.0 * R
    rc = 2.0 * R
    pts = [(y_front, floor_z)]
    yc, zc = y_wall - rc, floor_z + rc
    for i in range(segments + 1):
        a = -math.pi / 2.0 + (math.pi / 2.0) * i / segments
        pts.append((yc + rc * math.cos(a), zc + rc * math.sin(a)))
    pts.append((y_wall, floor_z + 10.0 * R))
    return pts


def cyc_x_extent(cx, R):
    return (cx - 10.0 * R, cx + 10.0 * R)


# ---- color helpers ----

def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def linear_to_srgb(c):
    c = max(c, 0.0)
    return c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1.0 / 2.4) - 0.055


def hex_to_linear(hex_str):
    h = hex_str.lstrip("#")
    return tuple(srgb_to_linear(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4))


def linear_to_hex(rgb):
    return "#" + "".join("%02X" % int(round(clamp(linear_to_srgb(c), 0, 1) * 255)) for c in rgb)


def kelvin_to_display_rgb(kelvin):
    """Approximate blackbody color (display sRGB 0..1) for the UI swatch only."""
    t = clamp(kelvin, 1000.0, 40000.0) / 100.0
    if t <= 66:
        r = 255.0
        g = 99.4708025861 * math.log(t) - 161.1195681661
        b = 0.0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307
    else:
        r = 329.698727446 * (t - 60) ** -0.1332047592
        g = 288.1221695283 * (t - 60) ** -0.0755148492
        b = 255.0
    return tuple(clamp(x, 0.0, 255.0) / 255.0 for x in (r, g, b))
