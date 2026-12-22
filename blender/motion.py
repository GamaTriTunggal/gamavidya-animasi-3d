# Gerakan dasar sebagai fungsi murni waktu.
import math
from mathutils import Vector


def clamp(x, a=0.0, b=1.0): return min(b, max(a, x))
def lerp(a, b, p): return a + (b - a) * p


E = dict(
    out=lambda p: 1 - (1 - p) ** 3,
    inn=lambda p: p ** 3,
    inOut=lambda p: 4 * p ** 3 if p < .5 else 1 - (-2 * p + 2) ** 3 / 2,
    back=lambda p: 1 + 2.9 * (p - 1) ** 3 + 1.9 * (p - 1) ** 2,
)


def prog(t, a, b, e='inOut'): return E[e](clamp((t - a) / (b - a)))
def win(t, a, b, fi=.2, fo=.2): return min(prog(t, a, a + fi, 'out'), 1 - prog(t, b - fo, b, 'inn'))
def blinking(t, seed=0): return ((t + seed * 1.37) % 3.4) < .12
def talk_mouth(t, seed=0): return 'talk' if math.sin(t * 23 + seed) + math.sin(t * 37 + seed * 2) > .2 else 'smile'
def face_yaw(a, b): return math.atan2(b[0] - a[0], b[2] - a[2])


def walk_pose(phase, amt=1.0, extra=None):
    s = math.sin(phase); c = math.cos(phase)
    o = dict(extra or {})
    o.update(legL=s * .5 * amt, legR=-s * .5 * amt,
             kneeL=max(0, -c) * .7 * amt + .05, kneeR=max(0, c) * .7 * amt + .05,
             bob=0.0, twist=s * .06 * amt)
    arms = dict(l=(-s * .42 * amt, .14, -.35), r=(s * .42 * amt, .14, -.35))
    arms.update((extra or {}).get('arms', {}))
    o['arms'] = arms
    return o


def along(pts, t, t0, t1):
    """Jalan di sepanjang titik (kecepatan rata): posisi, arah hadap, fase langkah."""
    P = [Vector(p) for p in pts]
    p = clamp((t - t0) / (t1 - t0))
    lens = [(P[i] - P[i - 1]).length for i in range(1, len(P))]; total = sum(lens)
    d, i = p * total, 0
    while i < len(lens) - 1 and d > lens[i]: d -= lens[i]; i += 1
    a, b = P[i], P[i + 1]; f = d / lens[i] if lens[i] else 0
    pos = a.lerp(b, f); dv = b - a
    return dict(pos=tuple(pos), yaw=math.atan2(dv.x, dv.z), phase=p * total / .62 * math.pi, moving=0 < p < 1)
