"""bq_real.py -- Z-Boutique 2.0's photo-style renderer. Everything is drawn here from height maps and a studio light
(numpy shading: Lambert diffuse, Blinn specular, a soft-box reflection for metal and gloss), so knobs, toggles,
stomp switches, LEDs, enclosures, cables and the scene each pedal sits on read like a photograph. All original:
no photo, logo or maker's artwork is used.

    knob_strip(style, r, n)  -> (path, size)    64 frames, the light stays put while the knob turns
    toggle_strip(n)          -> (path, (w, h))
    footswitch()             -> ({"off","on"}, size)
    led_strip(col, name)     -> (path, size)
    composite(p, motif_fn, area) -> RGB image of the face area: scene, cables, shadow, the pedal itself
"""
import math, os, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import bq_art as B

Z = B.Z
LIGHT = np.array([-0.42, -0.62, 0.66], np.float32); LIGHT /= np.linalg.norm(LIGHT)
HALF = LIGHT + np.array([0, 0, 1], np.float32); HALF /= np.linalg.norm(HALF)

# ------------------------------------------------------------------ basic tools
def arr(img): return np.asarray(img).astype(np.float32) / 255.0
def img_rgb(a): return Image.fromarray(np.clip(a * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB")
def img_rgba(rgb, alpha):
    a = np.dstack([np.clip(rgb, 0, 1), np.clip(alpha, 0, 1)[..., None]])
    return Image.fromarray((a * 255 + 0.5).astype(np.uint8), "RGBA")
from scipy.ndimage import gaussian_filter
def blur(a, s):
    if s <= 0: return a
    return gaussian_filter(a.astype(np.float32), s, mode="nearest", truncate=3.0)
def noise(h, w, seed, sigma=0.0, amp=1.0):
    n = np.random.default_rng(seed).standard_normal((h, w)).astype(np.float32)
    if sigma: n = blur(n, sigma); n /= (n.std() + 1e-6)
    return n * amp
def streaks(h, w, seed, length=40, amp=1.0, vertical=False):
    """brushed-metal grain: noise stretched along one axis"""
    rng = np.random.default_rng(seed)
    if vertical:
        n = rng.standard_normal((max(2, h // length), w)).astype(np.float32)
        n = np.asarray(Image.fromarray(n, "F").resize((w, h), Image.BILINEAR), np.float32)
    else:
        n = rng.standard_normal((h, max(2, w // length))).astype(np.float32)
        n = np.asarray(Image.fromarray(n, "F").resize((w, h), Image.BILINEAR), np.float32)
    return n / (n.std() + 1e-6) * amp
def col(c): return np.array(c[:3], np.float32) / 255.0
def smooth(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)

def normals(h):
    gy, gx = np.gradient(h)
    n = np.dstack([-gx, -gy, np.ones_like(h)])
    return n / np.linalg.norm(n, axis=2, keepdims=True)

def shade(alb, h, metal=0.0, spec=0.35, shin=40.0, env=0.25, sheen=0.0, spec_map=None, tint_spec=None, amb=0.42):
    """light an albedo (H x W x 3, 0..1) over a height map (pixels). metal: 0 paint/plastic .. 1 chrome"""
    n = normals(h)
    nd = np.clip(n @ LIGHT, 0, 1)
    nh = np.clip(n @ HALF, 0, 1)
    sky = np.clip(0.5 - n[..., 1] * 0.9, 0, 1)                    # tilted toward the top: sees the bright ceiling
    s = spec * nh ** shin
    if spec_map is not None: s = s * spec_map
    # the soft box: a big light up-left reflected in shiny surfaces (normal-dependent, so curves catch it)
    rx, ry = n[..., 0], n[..., 1]
    box = np.exp(-(((rx + 0.30) / 0.22) ** 2 + ((ry + 0.38) / 0.20) ** 2))
    diffuse = alb * (amb + 0.62 * nd + 0.12 * sky)[..., None]
    if metal > 0:
        mcol = alb if tint_spec is None else tint_spec
        refl = mcol * (0.18 + 0.75 * sky[..., None] * 0.7 + 1.1 * box[..., None])
        base = diffuse * (1 - metal) + refl * metal
        spec_rgb = (mcol * metal + (1 - metal)) * s[..., None]
    else:
        base = diffuse
        spec_rgb = s[..., None] * np.ones(3, np.float32)
    out = base + spec_rgb + env * box[..., None] * 0.5
    if sheen:
        H, W = h.shape
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = (xx / W * 0.8 + yy / H * 0.6 - 0.45)
        out = out + sheen * np.exp(-(d / 0.16) ** 2)[..., None] * 0.22
    return out

def disc_mask(S, cx, cy, r, soft=1.0):
    yy, xx = np.mgrid[0:S[0], 0:S[1]].astype(np.float32)
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    return np.clip((r - d) / soft + 0.5, 0, 1), d

def save(im, name):
    im.save(os.path.join(B.ART, name), optimize=True); return "art/" + name

# ------------------------------------------------------------------ knobs
KNOBS = {
    #  kind, body colour, top/cap colour, pointer colour, gloss
    "black": ("dome", (22, 22, 24), (30, 30, 33), (245, 245, 242), 0.9),
    "black_red": ("dome", (22, 22, 24), (30, 30, 33), (232, 56, 40), 0.9),
    "white": ("fluted", (232, 230, 222), (240, 238, 232), (28, 28, 30), 0.6),
    "cream": ("fluted", (222, 208, 178), (232, 222, 198), (70, 40, 26), 0.6),
    "red_dome": ("dome", (170, 24, 24), (186, 30, 28), (255, 244, 232), 1.0),
    "chicken": ("chicken", (18, 18, 20), (26, 26, 28), (246, 246, 246), 0.8),
    "mini": ("dome", (26, 26, 30), (34, 34, 38), (250, 250, 250), 0.8),
    "skirt": ("skirt", (20, 20, 22), (200, 202, 208), (250, 250, 250), 1.0),
}
def _knob_frame(kind, body, top, ptr, gloss, r, a, z, pad):
    S = int((2 * r + 2 * pad) * z); c = S / 2; R = r * z
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    dx, dy = xx - c, yy - c; d = np.sqrt(dx * dx + dy * dy); th = np.arctan2(dx, -dy)   # th: 0 up, clockwise
    rel = th - a
    alb = np.zeros((S, S, 3), np.float32) + col(body)
    if kind == "chicken":
        # a round base and a pointed bar on top, the bar turning
        base = np.clip((R * 0.66 - d) / z + 0.5, 0, 1)
        ux, uy = math.sin(a), -math.cos(a)
        along = dx * ux + dy * uy; across = -dx * uy + dy * ux
        half = np.where(along > 0, R * 0.30 * (1 - along / (R * 1.02)), R * 0.30 * (1 + along / (R * 0.75)))
        bar = np.clip((half - np.abs(across)) / z + 0.5, 0, 1) * (along < R * 1.02) * (along > -R * 0.75)
        m = np.maximum(base, bar)
        h = base * (R * 0.18) * np.sqrt(np.clip(1 - (d / (R * 0.66)) ** 2, 0, 1)) + bar * (R * 0.34 * np.clip(1 - np.abs(across) / (np.maximum(half, 1)), 0, 1) ** 0.5 + R * 0.12)
        h = blur(h, 0.8 * z)
        line = (np.abs(across) < 1.3 * z) * (along > R * 0.15) * (along < R * 0.92)
        alb[line > 0] = col(ptr)
        rgb = shade(alb, h, metal=0, spec=0.6 * gloss, shin=60, env=0.15 * gloss)
        return rgb, m, S
    if kind == "skirt":
        skirt = np.clip((R - d) / z + 0.5, 0, 1)
        capr = R * 0.64
        cap = np.clip((capr - d) / z + 0.5, 0, 1)
        knurl = 0.5 + 0.5 * np.cos((th - a) * 40)
        h = skirt * (R * 0.12 + (d < R * 0.97) * R * 0.06 * knurl) + cap * R * 0.28
        h = blur(h, 0.6 * z)
        alb = alb * (1 - cap[..., None]) + col(top) * cap[..., None]
        brushed = (0.5 + 0.5 * np.cos(d / z * 2.2)) * cap
        alb += (brushed[..., None] * 0.05)
        # the white line on the skirt and the cap
        line = (np.abs(np.sin(rel)) * d < 1.4 * z) * (np.cos(rel) > 0) * (d > R * 0.1) * (d < R * 0.97)
        alb[line > 0] = col(ptr) if True else alb[line > 0]
        rgb = shade(alb, h, metal=0.0, spec=0.5, shin=50, env=0.12)
        capm = shade(alb, h, metal=0.9, spec=0.6, shin=90, tint_spec=col(top))
        rgb = rgb * (1 - cap[..., None]) + capm * cap[..., None]
        rgb[line > 0] = col(ptr) * 0.95
        return rgb, skirt, S
    # dome and fluted
    if kind == "fluted":
        edge = R * (0.972 + 0.028 * np.cos((th - a) * 32))
    else:
        edge = R * (0.985 + 0.015 * np.cos((th - a) * 60))   # fine ribs on the skirt
    m = np.clip((edge - d) / z + 0.5, 0, 1)
    rt = R * (0.80 if kind == "dome" else 0.70)
    topm = np.clip((rt - d) / (1.5 * z) + 0.5, 0, 1)
    side = np.clip((edge - d) / (R * 0.22), 0, 1) ** 0.6
    h = m * (side * R * 0.26 + topm * R * 0.12 * np.sqrt(np.clip(1 - (d / rt) ** 2, 0, 1)))
    h = blur(h, 0.7 * z)
    alb = alb * (1 - topm[..., None]) + col(top) * topm[..., None]
    w = max(1.6 * z, r * 0.11 * z)
    line = (np.abs(np.sin(rel)) * d < w / 2) * (np.cos(rel) > 0) * (d > R * (0.12 if kind == "dome" else 0.05)) * (d < R * 0.9)
    alb[line > 0] = col(ptr)
    rgb = shade(alb, h, metal=0, spec=0.55 * gloss, shin=55, env=0.2 * gloss)
    return rgb, m, S

_kc = {}
def knob_strip(style, r, n=None, span=270, frames=64):
    key = (style, r, n, span)
    if key in _kc: return _kc[key]
    kind, body, top, ptr, gloss = KNOBS[style]
    pad = 10; z = 3; size = 2 * (r + pad)
    out = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    for f in range(frames):
        a = B._pointer_angle(f / (frames - 1), n, span)
        rgb, m, S = _knob_frame(kind, body, top, ptr, gloss, r, a, z, pad)
        # the shadow it casts down-right, and the contact shadow right under it
        sh = blur(np.roll(np.roll(m, int(2.5 * z), 0), int(1.5 * z), 1), 3.5 * z) * 0.65 + blur(m, 1.2 * z) * 0.3
        a_ = np.maximum(m, np.clip(sh, 0, 0.85))
        im = img_rgba(np.clip(rgb * m[..., None] / np.maximum(a_[..., None], 1e-4), 0, 1), a_).resize((size, size), Image.LANCZOS)
        out.paste(im, (0, f * size))
    name = "rk_%s_%d%s.png" % (style, r, "_n%d_%d" % (n, span) if n else "")
    _kc[key] = (save(out, name), size)
    return _kc[key]

# ------------------------------------------------------------------ toggles: a chrome hex nut, a washer and a bat
def toggle_strip(n, frames=64):
    ow, oh = 30, 54; z = 4; W, H = ow * z, oh * z; cx, cy = W / 2, H / 2
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dx, dy = xx - cx, yy - cy
    # the nut (hexagon) and washer
    ang = np.arctan2(dy, dx); rr = np.sqrt(dx * dx + dy * dy)
    hexr = 11.5 * z / np.cos(((ang + math.pi / 6) % (math.pi / 3)) - math.pi / 6)
    nut = np.clip((hexr - rr) / z + 0.5, 0, 1)
    washer = np.clip((13.5 * z - rr) / z + 0.5, 0, 1)
    hole = np.clip((6.0 * z - rr) / z + 0.5, 0, 1)
    pos = [-1, 1] if n == 2 else [-1, 0, 1]
    out = Image.new("RGBA", (ow, oh * frames), (0, 0, 0, 0))
    cache = {}
    for f in range(frames):
        k = round(f / (frames - 1) * (n - 1)); p = pos[k]
        if p not in cache:
            h = washer * 1.0 * z + nut * 3.0 * z * (1 - 0.15 * np.clip(rr / (11 * z), 0, 1)) - hole * 2.0 * z
            # the bat: a tapered chrome cylinder leaning toward its position, with a ball tip
            L = 20 * z
            ex, ey = cx, cy + p * L * (0.25 if p == 0 else 1.0)
            t = np.clip(((xx - cx) * (ex - cx) + (yy - cy) * (ey - cy)) / max(1.0, (ex - cx) ** 2 + (ey - cy) ** 2), 0, 1)
            px, py = cx + t * (ex - cx), cy + t * (ey - cy)
            dd = np.sqrt((xx - px) ** 2 + (yy - py) ** 2)
            rad = (3.6 - 1.2 * t) * z
            bat = np.clip((rad - dd) / z + 0.5, 0, 1)
            tip = np.clip((4.6 * z - np.sqrt((xx - ex) ** 2 + (yy - ey) ** 2)) / z + 0.5, 0, 1)
            hb = np.maximum(bat * (np.sqrt(np.clip(1 - (dd / rad) ** 2, 0, 1)) * rad + 4 * z + t * 6 * z),
                            tip * (np.sqrt(np.clip(1 - ((xx - ex) ** 2 + (yy - ey) ** 2) / (4.6 * z) ** 2, 0, 1)) * 4.6 * z + 10 * z))
            h = np.maximum(h, hb)
            m = np.maximum(washer, np.maximum(bat, tip))
            alb = np.zeros((H, W, 3), np.float32) + col((150, 152, 158))
            rgb = shade(alb, blur(h, 0.5 * z), metal=1.0, spec=1.0, shin=80, tint_spec=col((210, 212, 218)))
            sh = blur(np.roll(np.roll(m, int(3 * z), 0), int(2 * z), 1), 3 * z) * 0.75
            a_ = np.maximum(m, sh)
            cache[p] = img_rgba(np.clip(rgb * m[..., None] / np.maximum(a_[..., None], 1e-4), 0, 1), a_).resize((ow, oh), Image.LANCZOS)
        out.paste(cache[p], (0, f * oh))
    return save(out, "rtog%d.png" % n), (ow, oh)

# ------------------------------------------------------------------ the stomp switch: a knurled chrome ring nut and a domed cap
def footswitch():
    size = 64; z = 4; S = size * z; c = S / 2; res = {}
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    dx, dy = xx - c, yy - c; d = np.sqrt(dx * dx + dy * dy); th = np.arctan2(dy, dx)
    for st in ("off", "on"):
        ring = np.clip((25 * z - d) / z + 0.5, 0, 1)
        knurl = 0.5 + 0.5 * np.cos(th * 48)
        capr = 17.5 * z
        cap = np.clip((capr - d) / z + 0.5, 0, 1)
        lift = 0.75 if st == "on" else 1.0
        h = ring * (3 * z + (d > 21 * z) * 0.8 * z * knurl) + cap * (np.sqrt(np.clip(1 - (d / capr) ** 2, 0, 1)) * 7 * z * lift + 4 * z)
        h = blur(h, 0.5 * z)
        alb = np.zeros((S, S, 3), np.float32) + col((168, 170, 176))
        rgb = shade(alb, h, metal=1.0, spec=1.0, shin=110, tint_spec=col((220, 222, 228) if st == "off" else (180, 182, 188)))
        sh = blur(np.roll(np.roll(ring, int(4 * z), 0), int(2.5 * z), 1), 5 * z) * 0.8
        a_ = np.maximum(ring, sh)
        im = img_rgba(np.clip(rgb * ring[..., None] / np.maximum(a_[..., None], 1e-4), 0, 1), a_).resize((size, size), Image.LANCZOS)
        res[st] = save(im, "rfsw_%s.png" % st)
    return res, size

# ------------------------------------------------------------------ LEDs: a chrome bezel and a jewel lens that glows when lit
def led_strip(color, name):
    n = 30; z = 4; S = n * z; c = S / 2
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    d = np.sqrt((xx - c) ** 2 + (yy - c) ** 2)
    out = Image.new("RGBA", (n, n * 2), (0, 0, 0, 0))
    for k in (0, 1):
        bez = np.clip((7.0 * z - d) / z + 0.5, 0, 1)
        lens = np.clip((4.6 * z - d) / z + 0.5, 0, 1)
        facet = 0.5 + 0.5 * np.cos(np.arctan2(yy - c, xx - c) * 8)
        h = bez * 1.5 * z + lens * (np.sqrt(np.clip(1 - (d / (4.6 * z)) ** 2, 0, 1)) * 3.5 * z + facet * 0.4 * z)
        alb = np.zeros((S, S, 3), np.float32) + col((150, 152, 158))
        metal = shade(alb, blur(h, 0.4 * z), metal=1.0, spec=1.0, shin=90, tint_spec=col((210, 212, 218)))
        lc = col(color) * (1.25 if k else 0.22) + (0.0 if k else 0.03)
        glass = shade(np.zeros((S, S, 3), np.float32) + np.clip(lc, 0, 1), h, metal=0, spec=0.9, shin=120, amb=0.9 if k else 0.4)
        if k: glass = glass + np.clip(1 - d / (3.0 * z), 0, 1)[..., None] * 0.6   # the hot centre
        rgb = metal * (1 - lens[..., None]) + glass * lens[..., None]
        a_ = bez.copy()
        if k:   # the glow around it
            g = np.clip(1 - d / (14.0 * z), 0, 1) ** 2 * 0.75
            rgb = rgb * bez[..., None] + col(color)[None, None, :] * (1 - bez[..., None])
            a_ = np.maximum(bez, g)
        im = img_rgba(np.clip(rgb, 0, 1), a_).resize((n, n), Image.LANCZOS)
        out.paste(im, (0, k * n))
    return save(out, "rled_%s.png" % name), n

# ------------------------------------------------------------------ the enclosure
FINISH = {
    #           metal, spec, shin, sheen, micro (height noise px), flakes, brushed
    "powder":   (0.00, 0.22, 18, 0.10, 0.35, 0, 0),
    "gloss":    (0.00, 0.75, 90, 0.80, 0.05, 0, 0),
    "matte":    (0.00, 0.10, 10, 0.00, 0.25, 0, 0),
    "hammer":   (0.55, 0.55, 40, 0.20, 0.0, 0, 0),
    "brushed":  (0.80, 0.70, 60, 0.15, 0.0, 0, 1),
    "anodized": (0.55, 0.55, 50, 0.20, 0.0, 0, 1),
    "sparkle":  (0.10, 0.80, 80, 0.70, 0.05, 1, 0),
    "gold":     (0.85, 0.80, 70, 0.20, 0.0, 0, 1),
    "brass":    (0.80, 0.60, 45, 0.15, 0.0, 0, 1),
}
def enclosure(p, motif_fn, seed):
    """the painted, lit pedal top at Z x: returns (rgb, mask) as numpy arrays"""
    w, h = p["size"]; W, H = w * Z, h * Z
    fin = p.get("finish") or "powder"
    metal, spec, shin, sheen, micro, flakes, brushed = FINISH[fin]
    # the artwork: the old face pipeline paints colour, the illustration and the lettering (flat, as printed)
    cc = p["col"]
    body = B.vgrad(W, H, B.lighten(cc, 0.06), B.darken(cc, 0.08)).convert("RGBA")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    motif_fn(body, layer, p)
    body.alpha_composite(layer)
    bare = arr(body.convert("RGB"))
    B.deco(body, p)
    alb = arr(body.convert("RGB"))
    printed = np.clip(np.abs(alb - bare).sum(axis=2) * 4, 0, 1)   # where ink went on (lettering)
    # the box: a rounded top with a soft bevel
    m = Image.new("L", (W, H), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, W - 1, H - 1), 20 * Z, fill=255)
    mask = arr(m)
    hgt = blur(mask, 8 * Z) ** 0.5 * 14 * Z
    rng = np.random.default_rng(seed)
    if micro: hgt = hgt + noise(H, W, seed, 0.6, micro * Z * 0.3)
    spec_map = None
    if fin == "hammer":
        hn = noise(H, W, seed + 1, 2.5 * Z); hgt = hgt + np.tanh(hn * 1.2) * 0.45 * Z
        alb = alb * (0.92 + 0.08 * np.tanh(hn)[..., None])
    if brushed:
        st = streaks(H, W, seed + 2, length=60)
        spec_map = 0.75 + 0.25 * st
        alb = alb * (0.97 + 0.03 * st[..., None])
    hgt = hgt + printed * 0.25 * Z   # the ink stands a hair proud
    tint = None
    if metal:
        tint = np.clip(np.array(cc, np.float32) / 255.0 * 0.85 + 0.15, 0, 1)
        if fin in ("brushed",): tint = np.clip(np.array(cc, np.float32) / 255.0 * 0.4 + 0.55, 0, 1)
        if fin in ("gold", "brass"): tint = np.clip(np.array(cc, np.float32) / 255.0 * 1.1, 0, 1)
    # ink is paint, not metal: print areas get a dielectric shade
    rgb_m = shade(alb, hgt, metal=metal, spec=spec, shin=shin, sheen=sheen, spec_map=spec_map, tint_spec=tint)
    if metal:
        rgb_p = shade(alb, hgt, metal=0, spec=0.25, shin=25, sheen=0)
        rgb = rgb_m * (1 - printed[..., None]) + rgb_p * printed[..., None]
    else:
        rgb = rgb_m
    if flakes:
        fl = (rng.random((H, W)) > 0.985).astype(np.float32) * rng.random((H, W)).astype(np.float32)
        fl = blur(fl, 0.5 * Z) * 3.0
        nd = np.clip(normals(hgt) @ HALF, 0, 1)
        rgb = rgb + fl[..., None] * (0.35 + 0.65 * nd[..., None] ** 8) * (np.clip(np.array(cc) / 255.0, 0.3, 1.0) * 0.6 + 0.4)
    # a little dust and the odd scuff: a real pedal has been played
    dust = (rng.random((H, W)) > 0.9993).astype(np.float32); dust = blur(dust, 0.6 * Z) * 1.5
    rgb = rgb + dust[..., None] * 0.25
    # a dark line where the top meets the sides
    rim = np.clip(mask - blur(mask, 0.8 * Z) * 1.0, 0, 1)
    rgb = rgb * (1 - rim[..., None] * 0.6)
    return np.clip(rgb, 0, 1), mask

# ------------------------------------------------------------------ the scenes (what the pedal sits on)
def scene(kind, W, H, seed, tint):
    """a surface at W x H (already Z x): wood, carpet, concrete, tolex, velvet, steel, stone, rug"""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    t = np.array(tint, np.float32) / 255.0
    hgt = np.zeros((H, W), np.float32)
    if kind == "wood":
        plank = H / float(rng.integers(3, 5))
        row = np.floor(yy / plank); off = (row * 397.0) % W
        # grain runs along the plank: a slow sideways wander, fine fibres, and the odd knot
        wander = streaks(H, W, seed, length=int(220 * Z), amp=1.0) * 6 * Z + streaks(H, W, seed + 5, length=int(60 * Z), amp=1.0) * 1.2 * Z
        fib = streaks(H, W, seed + 1, length=int(30 * Z), amp=1.0)
        grain = np.sin((yy + wander) / (2.3 * Z) + row * 2.1) * 0.5 + np.sin((yy + wander * 1.7) / (0.9 * Z)) * 0.25
        figure = 0.5 + 0.5 * np.sin((xx + off) / (140 * Z) + wander / (12 * Z))
        base = col(rng.choice([(122, 74, 40), (96, 58, 32), (150, 102, 60), (84, 52, 30)]))
        alb = base * (0.78 + 0.08 * grain[..., None] + 0.08 * figure[..., None] + 0.05 * fib[..., None] + 0.07 * (row % 2)[..., None])
        gap = (np.abs((yy % plank) - 1) < 1.2 * Z).astype(np.float32)
        joint = (np.abs(((xx + off) % (W * 0.9)) - 2) < 1.2 * Z).astype(np.float32)
        hgt = -(np.maximum(gap, joint)) * 3 * Z + fib * 0.12 * Z
        alb = alb * (1 - 0.6 * np.maximum(gap, joint)[..., None])
        rgb = shade(alb, hgt, spec=0.35, shin=30, sheen=0.3, spec_map=0.7 + 0.3 * np.clip(fib, -1, 1))
    elif kind == "carpet":
        f = noise(H, W, seed, 0.7 * Z, 1.0); g = noise(H, W, seed + 1, 6 * Z, 1.0)
        base = np.clip(t * 0.45 + 0.03, 0, 1)
        alb = base * (0.75 + 0.18 * f[..., None] + 0.12 * g[..., None])
        hgt = f * 0.8 * Z
        rgb = shade(alb, hgt, spec=0.05, shin=8, amb=0.5)
    elif kind == "concrete":
        f = noise(H, W, seed, 0.6 * Z, 1.0); g = noise(H, W, seed + 1, 20 * Z, 1.0); k = noise(H, W, seed + 2, 4 * Z, 1.0)
        pits = (noise(H, W, seed + 3, 1.0 * Z, 1.0) > 2.6).astype(np.float32)
        base = col((128, 128, 126)) * 0.75 + t * 0.06
        alb = base * (0.86 + 0.05 * f[..., None] + 0.08 * g[..., None] + 0.04 * k[..., None]) * (1 - 0.35 * pits[..., None])
        hgt = f * 0.3 * Z - pits * 1.5 * Z
        rgb = shade(alb, hgt, spec=0.08, shin=10)
    elif kind == "tolex":
        n1 = noise(H, W, seed, 1.4 * Z, 1.0)
        cell = np.abs(n1) ** 0.5 * np.sign(n1)
        base = col(rng.choice([(26, 26, 26), (34, 30, 26), (40, 30, 24)]))
        alb = base * (0.9 + 0.12 * cell[..., None])
        hgt = blur(cell, 0.5 * Z) * 1.2 * Z
        rgb = shade(alb, hgt, spec=0.35, shin=25, amb=0.5)
        # a piping seam and a corner of the amp's grille cloth
        seam = (np.abs(yy - H * 0.86) < 3 * Z).astype(np.float32)
        rgb = rgb * (1 - seam[..., None] * 0.3) + seam[..., None] * col((200, 190, 160)) * 0.25
    elif kind == "velvet":
        folds = noise(H, W, seed, 70 * Z, 1.0) + 0.5 * streaks(H, W, seed + 3, length=int(160 * Z), vertical=True)
        f = noise(H, W, seed + 1, 0.5 * Z, 1.0)
        base = np.clip(t * 0.35 + col((20, 10, 24)) * 0.4, 0, 1)
        hgt = blur(folds, 10 * Z) * 40 * Z
        n = normals(hgt)
        rim = np.clip(1 - n[..., 2], 0, 1) ** 0.5     # velvet glows where it turns away (the pile catches the light)
        alb = base * (0.7 + 0.08 * f[..., None])
        rgb = shade(alb, hgt, spec=0.0, amb=0.45) + base * rim[..., None] * 1.4
    elif kind == "steel":
        st = streaks(H, W, seed, 80)
        alb = col((120, 124, 130)) * (0.9 + 0.06 * st[..., None])
        hgt = np.zeros((H, W), np.float32)
        # diamond plate
        u, v = (xx + yy) / (26 * Z), (xx - yy) / (26 * Z)
        du, dv = (u % 1) - 0.5, (v % 1) - 0.5
        lozenge = np.clip(1 - (np.abs(du) / 0.42) ** 2 - (np.abs(dv) / 0.12) ** 2, 0, 1)
        hgt = lozenge * 3 * Z
        rgb = shade(alb, blur(hgt, 0.6 * Z), metal=0.8, spec=0.6, shin=50, spec_map=0.8 + 0.2 * st, tint_spec=col((170, 174, 180)))
    elif kind == "stone":
        tiles = 3
        tw = W / tiles
        cx = np.floor(xx / tw); cy = np.floor(yy / tw)
        g = noise(H, W, seed, 10 * Z, 1.0); f = noise(H, W, seed + 1, 0.8 * Z, 1.0)
        tone = ((cx * 7 + cy * 3) % 3)[..., None] * 0.04
        base = col((56, 60, 64)) + t * 0.05
        alb = base * (0.8 + 0.1 * g[..., None] + 0.05 * f[..., None] + tone)
        grout = ((np.abs(xx % tw) < 2.5 * Z) | (np.abs(yy % tw) < 2.5 * Z)).astype(np.float32)
        hgt = g * 1.5 * Z + f * 0.3 * Z - grout * 3 * Z
        alb = alb * (1 - 0.5 * grout[..., None])
        rgb = shade(alb, hgt, spec=0.25, shin=30)
    else:   # rug: a woven pattern
        u = (xx + yy * 0.0) / (5 * Z); v = yy / (5 * Z)
        weave = 0.5 + 0.5 * np.sin(u * math.pi) * np.sin(v * math.pi)
        band = np.floor(yy / (H / 9))
        pal = [np.clip(t * 0.7, 0, 1), col((150, 60, 40)), col((210, 180, 120)), col((40, 60, 90)), col((120, 40, 50))]
        alb = np.zeros((H, W, 3), np.float32)
        for k in range(9):
            mk = (band == k)[..., None]
            alb = np.where(mk, pal[(k * 2 + seed) % len(pal)], alb)
        # a stepped diamond in each band
        dz = (np.abs(((xx / (40 * Z)) % 1) - 0.5) + np.abs(((yy / (H / 9)) % 1) - 0.5) < 0.3)[..., None]
        alb = np.where(dz, alb * 0.6 + col((230, 210, 170)) * 0.4, alb)
        f = noise(H, W, seed, 0.6 * Z, 1.0)
        alb = alb * (0.75 + 0.15 * weave[..., None] + 0.06 * f[..., None])
        hgt = weave * 0.8 * Z
        rgb = shade(alb, hgt, spec=0.03, shin=8, amb=0.5)
    return np.clip(rgb, 0, 1)

# ------------------------------------------------------------------ patch cables and a power lead
def cable(d, pts, width, color=(22, 22, 24)):
    """a round rubber cable along pts: dark, then lit core, then a highlight off-centre toward the light"""
    for wk, ck, off in ((1.0, B.darken(color, 0.4), 0.0), (0.72, color, -0.08), (0.36, B.lighten(color, 0.25), -0.18), (0.14, B.lighten(color, 0.55), -0.24)):
        o = off * width
        d.line([(x + o, y + o) for x, y in pts], fill=B.rgba(ck), width=max(1, int(width * wk)), joint="curve")
def bezier(p0, p1, p2, p3, n=40):
    out = []
    for i in range(n + 1):
        t = i / n; a = (1 - t) ** 3; b = 3 * (1 - t) ** 2 * t; c = 3 * (1 - t) * t * t; e = t ** 3
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + e * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + e * p3[1]))
    return out
def plug(im, x, y, horiz, sign, z):
    """a right-angle chrome plug head where a cable meets a jack: a metal barrel and a black strain relief"""
    w, h = (30 * z, 18 * z) if horiz else (18 * z, 30 * z)
    S = (int(h + 8 * z), int(w + 8 * z))
    yy, xx = np.mgrid[0:S[0], 0:S[1]].astype(np.float32)
    cx, cy = S[1] / 2, S[0] / 2
    if horiz:
        across = np.abs(yy - cy) / (h / 2); along = np.abs(xx - cx) / (w / 2)
    else:
        across = np.abs(xx - cx) / (w / 2); along = np.abs(yy - cy) / (h / 2)
    m = np.clip((1 - np.maximum(across, along ** 6)) * 8, 0, 1)
    hgt = np.sqrt(np.clip(1 - across ** 2, 0, 1)) * 7 * z * m
    alb = np.zeros(S + (3,), np.float32) + col((160, 162, 168))
    rgb = shade(alb, blur(hgt, 0.6 * z), metal=1.0, spec=1.0, shin=70, tint_spec=col((205, 207, 212)))
    pos = (xx - cx) * sign if horiz else (yy - cy) * sign
    boot = (pos > 0.15 * (w if horiz else h)).astype(np.float32)
    rgb = rgb * (1 - boot[..., None]) + shade(np.zeros(S + (3,), np.float32) + 0.08, hgt, spec=0.3, shin=20) * boot[..., None]
    shadow = blur(np.roll(np.roll(m, int(4 * z), 0), int(3 * z), 1), 4 * z) * 0.7
    a_ = np.maximum(m, shadow)
    tile = img_rgba(np.clip(rgb * m[..., None] / np.maximum(a_[..., None], 1e-4), 0, 1), a_)
    im.alpha_composite(tile, (int(x - S[1] / 2), int(y - S[0] / 2)))

# ------------------------------------------------------------------ the whole picture
SCENE_TINTS = {"carpet": None, "velvet": None, "rug": None}
def composite(p, motif_fn, area, at):
    """area: (w, h) of the face area; at: (x, y) of the pedal's top-left corner inside it (plugin pixels)"""
    AW, AH = area; W, H = AW * Z, AH * Z
    seed = sum(ord(ch) * (k + 1) for k, ch in enumerate(p["key"])) & 0xffff
    tint = B.mix(p["col"], p["acc"], 0.35)
    rgb = scene(p.get("scene") or "wood", W, H, seed, tint)
    # the light: a pool on the pedal, falling off to the corners
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    px, py = (at[0] + p["size"][0] / 2) * Z, (at[1] + p["size"][1] / 2) * Z
    dist = np.sqrt(((xx - px) / W) ** 2 + ((yy - py) / H) ** 2)
    rgb = rgb * (1.08 - 0.9 * smooth(dist / 0.85))[..., None]
    base = img_rgb(rgb).convert("RGBA")
    d = ImageDraw.Draw(base)
    w, h = p["size"]; x0, y0 = at[0] * Z, at[1] * Z
    portrait = h > w
    # cables first (under the pedal's shadow): in on the right, out on the left (side jacks) or both on top
    cw = 9 * Z
    if portrait:
        jy = y0 + h * 0.24 * Z
        cable(d, bezier((x0 + w * Z + 26 * Z, jy), (x0 + w * Z + 80 * Z, jy), (W - 30 * Z, jy + 120 * Z), (W + 20 * Z, H * 0.8)), cw)
        cable(d, bezier((x0 - 26 * Z, jy), (x0 - 80 * Z, jy), (30 * Z, jy + 140 * Z), (-20 * Z, H * 0.75)), cw)
        cable(d, bezier((x0 + w * Z / 2, y0 - 14 * Z), (x0 + w * Z / 2, y0 - 40 * Z), (x0 + w * Z * 0.8, -10 * Z), (x0 + w * Z * 0.9, -30 * Z)), 6 * Z, (30, 30, 34))
    else:
        for fx, c2 in ((0.82, (W + 10 * Z, -20 * Z)), (0.18, (-10 * Z, -20 * Z))):
            sx = x0 + w * Z * fx
            cable(d, bezier((sx, y0 - 26 * Z), (sx, y0 - 70 * Z), ((sx + c2[0]) / 2, 0), c2), cw)
    # the pedal's shadow: soft and long down-right, and a tight contact shadow
    pedal, mask = enclosure(p, motif_fn, seed)
    pm = np.zeros((H, W), np.float32)
    ix, iy = int(x0), int(y0); ph, pw = mask.shape
    pm[iy:iy + ph, ix:ix + pw] = mask[:H - iy, :W - ix] if iy + ph > H or ix + pw > W else mask
    soft = blur(np.roll(np.roll(pm, int(16 * Z), 0), int(10 * Z), 1), 14 * Z)
    tight = blur(np.roll(np.roll(pm, int(4 * Z), 0), int(3 * Z), 1), 3 * Z)
    shadow = np.clip(soft * 0.55 + tight * 0.55, 0, 0.85)
    b = arr(base.convert("RGB")) * (1 - shadow[..., None])
    base = img_rgb(b).convert("RGBA")
    # the plugs at the jacks
    if portrait:
        jy = y0 + h * 0.24 * Z
        plug(base, x0 + w * Z + 14 * Z, jy, True, 1, Z); plug(base, x0 - 14 * Z, jy, True, -1, Z)
        plug(base, x0 + w * Z / 2, y0 - 8 * Z, False, -1, Z * 0.7)
    else:
        for fx in (0.82, 0.18):
            plug(base, x0 + w * Z * fx, y0 - 14 * Z, False, -1, Z)
    # the pedal itself
    pim = img_rgba(pedal, mask)
    base.alpha_composite(pim, (ix, iy))
    return base.convert("RGB").resize((AW, AH), Image.LANCZOS)
