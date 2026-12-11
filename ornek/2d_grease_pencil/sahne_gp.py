# ÖRNEK MOTOR (video-studyosu skill'i) — Blender Grease Pencil (v3) 2D kesme-kâğıt (cut-out) sahnesi, tamamen prosedürel.
# Örnek içerik: "Pırıl" dizisi, "Dolma Gibi Babaanne". Karakter/mekân/poz bölümleri projeye göre yeniden yazılır (referans/grease_pencil.md).
# Çizim: GP fırça darbesi (kalınlığı değişen mürekkep konturu + düz renk dolgu), multiply kâğıt dokusu. Rig: her karakter birkaç GP nesnesi
#      (derinlik grubu), her uzuv/parça ayrı GP KATMANI (pivot katman orijininde); hiyerarşi ve iki kemikli 2D IK Python'da (X sınıfı).
# Kullanım (yollar göreli: proje kökünden, betik sahne/ altına kopyalanmışken; <bpy-env> = bpy kurulu Python ortamı):
#   <bpy-env>/bin/python sahne/sahne_gp.py -- still <t1,t2,..> <dir>    -> still_<t>.png
#   <bpy-env>/bin/python sahne/sahne_gp.py -- frames <a> <b> <dir>      -> f_%05d.jpg (var olanı atlar; 0-indeksli, t=kare/30)
#   <bpy-env>/bin/python sahne/sahne_gp.py -- shots <dir>               -> shot_NN.png (her çekimden 1 kare, frac=0.55)
#   seçenekler: retime=sahne/retime.json  timeline=<yol> (varsayılan: betiğin klasöründeki timeline.json)  w=720 h=1280  frac=0.55  q=90
#               boil=0 (1 = çizgi titremesi: 3 karede bir Noise tohumu; kapalı tut)  paper=1  aa=8
#               isik=1 (varsayılan; sinematik ışık: pencere huzmeleri + zemin lekesi, cel gölge + kenar ışığı, temas gölgeleri, ekran/halka
#                       parlaması, yakın planda alan derinliği, vinyet/sıcak derecelendirme, toz; hepsi gerçek zamanın sürekli fonksiyonu)
#               isik=0 = ışıksız görünüm  isikx=cel,huzme,toz,temas,vin,dof,glow (hata ayıklama: öğe kapat)  fxs=2 (BLUR örnek sayısı)
# Animasyon t'nin saf fonksiyonu (apply(t)); rastgelelik sabit tohumlu. Jest zamanları timeline zamanında yazılır
# (T/WT); retime verilirse warp() bunları gerçek ses sürelerine esnetir, ağız retime["mouth"]'tan gelir.
import bpy, math, sys, os, json, time, random
import numpy as np
from math import sin, cos, pi, atan2, sqrt

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 30
OPT = dict(w=720, h=1280, retime='', timeline=os.path.join(HERE, 'timeline.json'), q=90, frac=0.55, boil=0.0,
           paper=1, aa='8', engine='BLENDER_WORKBENCH', nzf=0.14, nzs=0.1, nzt=0.15, paperk=0.28, isik=1, isikx='', fxs=2)

# ============================================================================ zaman çizelgesi
SHOTS = []
TOTAL = 0.0
NFRAMES = 0
RETIME = None


def load_timeline(path):
    global SHOTS, TOTAL, NFRAMES
    tl = json.load(open(path, encoding='utf-8'))
    SHOTS = [tuple(s) for s in tl['shots']]
    TOTAL = SHOTS[-1][1]
    NFRAMES = int(round(TOTAL * FPS))


def shot_index(t):
    for i, s in enumerate(SHOTS):
        if s[0] <= t < s[1]:
            return i
    return len(SHOTS) - 1


def warp(tr):
    """Gerçek video zamanı -> özgün timeline zamanı (konuşma bölümü ses süresine esner)."""
    if RETIME is None:
        return tr, shot_index(tr)
    shots = RETIME['shots']
    for i, sh in enumerate(shots):
        if tr < sh['n1'] or i == len(shots) - 1:
            s0, s1, cam, spk, text, a, b = SHOTS[i]
            n0, na, nb, n1 = sh['n0'], sh['na'], sh['nb'], sh['n1']
            if not spk or nb - na < 1e-3:
                ta = s0 + (tr - n0) * (s1 - s0) / max(n1 - n0, 1e-6)
            elif tr < na:
                ta = s0 + (tr - n0) * (a - s0) / max(na - n0, 1e-6)
            elif tr < nb:
                ta = a + (tr - na) * (b - a) / max(nb - na, 1e-6)
            else:
                ta = b + (tr - nb) * (s1 - b) / max(n1 - nb, 1e-6)
            return min(max(ta, s0), s1 - 1e-4), i


# ---------------------------------------------------------------------------- konuşma (hece tahmini, retime yoksa)
VOW = {'a': 1.0, 'e': 0.8, 'ı': 0.5, 'i': 0.55, 'o': 0.92, 'ö': 0.8, 'u': 0.6, 'ü': 0.6}


def _low(text):
    return text.replace('İ', 'i').replace('I', 'ı').lower()


def speech_slots(text):
    slots = []
    low = _low(text)
    for i, ch in enumerate(low):
        if ch in VOW:
            slots.append((i, 'syl', VOW[ch], 1.0))
        elif ch in '.,!?' and i < len(low) - 1:
            slots.append((i, 'pause', 0.0, 1.5))
        elif ch == ' ':
            slots.append((i, 'gap', 0.0, 0.22))
    return slots


def speech_open(text, t0, t1, t):
    if not text or t < t0 or t > t1:
        return 0.0
    slots = speech_slots(text)
    tot = sum(s[3] for s in slots)
    x = (t - t0) / (t1 - t0) * tot
    acc = 0.0
    for ci, kind, amp, wgt in slots:
        if x <= acc + wgt:
            u = (x - acc) / wgt
            if kind == 'syl':
                return amp * (0.28 + 0.72 * sin(pi * u))
            return 0.06
        acc += wgt
    return 0.0


def T(i, f):
    s = SHOTS[i]
    return s[0] + f * (s[1] - s[0])


def WT(i, word, f=0.0):
    """Çekim i repliğinde kelimenin başladığı an (hece ağırlıklarından)."""
    s = SHOTS[i]
    text = s[4] or ''
    low = _low(text)
    ci = low.find(_low(word))
    if ci < 0:
        print('UYARI: kelime yok', i, word)
        return s[5]
    ce = ci + len(word)
    slots = speech_slots(text)
    tot = sum(x[3] for x in slots) or 1.0
    before = sum(x[3] for x in slots if x[0] < ci)
    inside = sum(x[3] for x in slots if ci <= x[0] < ce)
    return s[5] + (before + f * inside) / tot * (s[6] - s[5])


# ============================================================================ küçük matematik
def clamp(x, a, b):
    return a if x < a else b if x > b else x


def ss(x):
    x = clamp(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def ramp(t, a, b):
    return ss((t - a) / max(b - a, 1e-6))


def win(t, a, b, e=0.2):
    return ss((t - a) / e) * (1 - ss((t - b) / e))


def lerp(a, b, w):
    if isinstance(a, tuple):
        return tuple(x + (y - x) * w for x, y in zip(a, b))
    return a + (b - a) * w


def track(t, keys, e=0.3):
    """keys: (t_k, değer[, geçiş]); değer t_k anından itibaren yumuşakça hedefe gider."""
    v = keys[0][1]
    for k in keys[1:]:
        w = ss((t - k[0]) / (k[2] if len(k) > 2 else e))
        if w <= 0:
            break
        v = lerp(v, k[1], w)
    return v


def wob(t, seed, f=1.0):
    """Yumuşak deterministik gürültü, ~[-1,1]."""
    return 0.5 * sin(t * f * 1.13 + seed * 1.7) + 0.3 * sin(t * f * 2.37 + seed * 3.1) + 0.2 * sin(t * f * 4.21 + seed * 5.3)


def blink_val(seed, t):
    rnd = random.Random(seed)
    tb = rnd.uniform(0.5, 1.8)
    v = 0.0
    while tb < TOTAL + 2:
        u = (t - tb) / 0.16
        if 0 <= u <= 1:
            v = max(v, 1 - abs(2 * u - 1))
        tb += rnd.uniform(1.9, 3.9)
    return min(1.0, v * 1.7)


class X:
    """2D benzerlik dönüşümü (konum, açı, ölçek) — kesme-kâğıt hiyerarşisi."""
    __slots__ = ('x', 'y', 'a', 's')

    def __init__(s, x=0.0, y=0.0, a=0.0, sc=1.0):
        s.x, s.y, s.a, s.s = x, y, a, sc

    def pt(s, lx, ly):
        c, n = cos(s.a) * s.s, sin(s.a) * s.s
        return (s.x + c * lx - n * ly, s.y + n * lx + c * ly)

    def ch(s, lx=0.0, ly=0.0, da=0.0, ds=1.0):
        x, y = s.pt(lx, ly)
        return X(x, y, s.a + da, s.s * ds)


# ============================================================================ renk / malzeme
INK = '#2a1d18'
INK2 = '#5b4334'      # arka plan için daha açık mürekkep
CYAN = '#5ff2ff'


def lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rgba(h, a=1.0):
    h = h.lstrip('#')
    return (*(lin(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)), a)


def mixhex(a, b, w):
    pa = [int(a.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)]
    pb = [int(b.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)]
    return '#' + ''.join('%02x' % int(round(x + (y - x) * w)) for x, y in zip(pa, pb))


MATS = {}


def gmat(key):
    """key = (kontur_hex|None, dolgu_hex|None, dolgu_alfa, etiket)"""
    if key in MATS:
        return MATS[key]
    st, fi, fa, tag = key
    m = bpy.data.materials.new('gp%03d_%s' % (len(MATS), tag or ''))
    bpy.data.materials.create_gpencil_data(m)
    g = m.grease_pencil
    g.show_stroke = st is not None
    g.show_fill = fi is not None
    if st:
        g.color = rgba(st)
    if fi:
        g.fill_color = rgba(fi, fa)
    MATS[key] = m
    return m


# ============================================================================ geometri
STEP = 0.028        # nokta aralığı (dünya birimi; geniş planda ~2.8 px)
W = 0.017           # karakter konturu yarıçapı
WB = 0.012          # arka plan konturu


def A(p):
    return np.asarray(p, dtype=float).reshape(-1, 2)


def ell(cx, cy, rx, ry, a0=0.0, a1=2 * pi, rot=0.0, n=72):
    full = abs(a1 - a0) >= 2 * pi - 1e-6
    a = np.linspace(a0, a1, n, endpoint=not full)
    x, y = rx * np.cos(a), ry * np.sin(a)
    if rot:
        x, y = x * cos(rot) - y * sin(rot), x * sin(rot) + y * cos(rot)
    return np.stack([x + cx, y + cy], 1)


def bez(*c, n=32):
    c = A(c)
    k = len(c) - 1
    t = np.linspace(0, 1, n)[:, None]
    out = np.zeros((n, 2))
    for i in range(k + 1):
        out += math.comb(k, i) * (t ** i) * ((1 - t) ** (k - i)) * c[i]
    return out


def cat(pts, closed=False, n=12):
    """Catmull-Rom: noktalardan geçen yumuşak eğri."""
    P = A(pts)
    m = len(P)
    if closed:
        Q = np.vstack([P[-1:], P, P[:2]])
        segs = m
    else:
        Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
        segs = m - 1
    out = []
    for i in range(segs):
        p0, p1, p2, p3 = Q[i], Q[i + 1], Q[i + 2], Q[i + 3]
        for t in np.linspace(0, 1, n, endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    if not closed:
        out.append(P[-1])
    return A(out)


def rrect(x0, y0, x1, y1, r):
    r = min(r, abs(x1 - x0) / 2, abs(y1 - y0) / 2)
    out = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -pi / 2), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, pi / 2), (x0 + r, y0 + r, pi)):
        out.append(ell(cx, cy, r, r, a0, a0 + pi / 2, n=10))
    return np.vstack(out)


def cap(x0, y0, x1, y1, r0, r1, n=14):
    """Kapsül (uçları yuvarlak, inceltilebilir uzuv)."""
    d = np.array([x1 - x0, y1 - y0])
    L = np.linalg.norm(d) or 1.0
    ang = atan2(d[1], d[0])
    a1 = ell(x1, y1, r1, r1, ang - pi / 2, ang + pi / 2, n=n)
    a0 = ell(x0, y0, r0, r0, ang + pi / 2, ang + 3 * pi / 2, n=n)
    return np.vstack([a1, a0])


def xf(P, dx=0.0, dy=0.0, a=0.0, sx=1.0, sy=1.0):
    P = A(P) * [sx, sy]
    if a:
        c, s = cos(a), sin(a)
        P = P @ np.array([[c, s], [-s, c]])
    return P + [dx, dy]


def mx(P):
    return A(P) * [-1, 1]


def resample(P, closed, step):
    P = A(P)
    Q = np.vstack([P, P[:1]]) if closed else P
    seg = np.linalg.norm(np.diff(Q, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    tot = cum[-1]
    if tot < 1e-9:
        return P
    n = max(8 if closed else 3, int(tot / step) + 1)
    s = np.linspace(0, tot, n, endpoint=not closed)
    return np.stack([np.interp(s, cum, Q[:, 0]), np.interp(s, cum, Q[:, 1])], 1)


def inpoly(x, y, P):
    P = A(P)
    xs, ys = P[:, 0], P[:, 1]
    xj, yj = np.roll(xs, 1), np.roll(ys, 1)
    c = ((ys > y) != (yj > y)) & (x < (xj - xs) * (y - ys) / (yj - ys + 1e-12) + xs)
    return bool(np.count_nonzero(c) % 2)


class Sk:
    """Bir katmanın çizimi: (noktalar, yarıçaplar, opaklık, malzeme anahtarı, kapalı) listesi."""

    def __init__(s, seed=1, step=STEP, amp=0.006):
        s.S = []
        s.rng = np.random.default_rng(seed)
        s.step = step
        s.amp = amp

    def _wobble(s, P, closed, k):
        if k <= 0 or s.amp <= 0 or len(P) < 4:
            return P
        Tn = (np.roll(P, -1, 0) - np.roll(P, 1, 0)) if closed else np.gradient(P, axis=0)
        N = np.stack([-Tn[:, 1], Tn[:, 0]], 1)
        N /= (np.linalg.norm(N, axis=1)[:, None] + 1e-12)
        sarc = np.arange(len(P)) * s.step
        f1, f2 = s.rng.uniform(0, 2 * pi, 2)
        off = s.amp * k * (0.65 * np.sin(sarc * 2 * pi / 0.85 + f1) + 0.35 * np.sin(sarc * 2 * pi / 0.31 + f2))
        return P + N * off[:, None]

    def _prof_closed(s, n):
        u = np.linspace(0, 1, n, endpoint=False)
        f = s.rng.uniform(0, 2 * pi)
        p = 0.8 + 0.2 * np.sin(2 * pi * 2 * u + f)
        p *= (0.45 + 0.55 * np.clip(u / 0.07, 0, 1)) * (0.45 + 0.55 * np.clip((1 - u) / 0.07, 0, 1))
        return p

    def _prof_open(s, n, taper):
        u = np.linspace(0, 1, n)
        if not taper:
            return np.ones(n)
        a, b = taper if isinstance(taper, tuple) else (0.2, 0.32)
        p = np.minimum(1, u / a) ** 0.7 * np.minimum(1, (1 - u) / b) ** 0.8
        return 0.14 + 0.86 * p

    def shape(s, pts, fill, ink=INK, w=W, fa=1.0, wk=1.0, line=True, tag=None, op=1.0):
        P = s._wobble(resample(pts, True, s.step), True, wk)
        P = np.roll(P, int(s.rng.integers(0, len(P))), 0)
        R = w * s._prof_closed(len(P)) if line else np.full(len(P), 0.004)
        s.S.append((P, R, np.full(len(P), op), (ink if line else None, fill, fa, tag), True))

    def fill(s, pts, col, fa=1.0, wk=1.0, tag=None):
        s.shape(pts, col, None, 0.0, fa, wk, line=False, tag=tag)

    def line(s, pts, w=W, col=INK, op=1.0, closed=False, wk=1.0, taper=True, tag=None, prof=None):
        P = s._wobble(resample(pts, closed, s.step), closed, wk)
        if closed:
            P = np.roll(P, int(s.rng.integers(0, len(P))), 0)
            R = w * s._prof_closed(len(P))
        else:
            R = w * (s._prof_open(len(P), taper) if prof is None else prof(np.linspace(0, 1, len(P))))
        s.S.append((P, R, np.full(len(P), op), (col, None, 1.0, tag), closed))

    def glow(s, pts, w, col=CYAN, closed=False, tag=None, gk=1.0):
        """Ekran ikonu: geniş saydam hale + parlak çizgi."""
        s.line(pts, w * 2.8, col, op=0.22 * gk, closed=closed, wk=0, taper=False, tag=tag)
        s.line(pts, w, col, op=1.0, closed=closed, wk=0, taper=False, tag=tag)

    def dot(s, x, y, r, col, ink=None, w=W * 0.6):
        if ink:
            s.shape(ell(x, y, r, r, n=20), col, ink, w, wk=0)
        else:
            s.fill(ell(x, y, r, r, n=20), col, wk=0)


# ============================================================================ GP nesneleri
COL = None
OBJS = []
NOISE_SEED = [0]
ISIK = [False]
_n = sqrt(1.0 ** 2 + 0.85 ** 2)
LDIR = (1.0 / _n, 0.85 / _n)          # ışığa doğru (pencere sağ üstte): kenar ışığı sağ-üstte, gölge sol-altta
SHADE_KEY = ('#6b3340', None, 1.0, 'cel')    # darbe malzemeleri; saydamlık nokta opaklığından
RIM_KEY = ('#ffe6b8', None, 1.0, 'rim')
SHADE_OP, RIM_OP = 0.2, 0.55
# İki tonlu cel gölge + kenar ışığı. Parça silüetinin kenarı boyunca, içe kaydırılmış değişken yarıçaplı darbe:
#   kalınlık = D * max(0, -n.L) (gölge) / d * max(0, n.L) (kenar ışığı)  -> dışbükey parçada "ışığa kaydırılmış silüetin
#   dışında kalan hilal" ile aynı. Üstte çizilen parçaların altında kalan kenar noktaları yumuşakça söner (titreme yok).
#   Maske katmanı yok (llvmpipe'ta maske ~0.1 sn/katman); her karede dünya uzayında yeniden yazılır, nokta sayısı sabit.
#   nesne -> (hangi katmandan hemen sonra [None = en üste], gölgelenen parçalar, gölge kalınlığı D, kenar kalınlığı d)
CELO = {'can_body': ('bas', ('govde', 'sac_arka', 'bas'), 0.26, 0.04),
        'nad_body': ('bas', ('govde', 'sac_arka', 'bas'), 0.26, 0.04),     # yüz ('bas') bandı CEL_K ile inceltilir
        'can_arms': (None, ('ust_a', 'on_a', 'ust_b', 'on_b'), 0.12, 0.022),
        'nad_arms': (None, ('ust_a', 'on_a', 'ust_b', 'on_b'), 0.12, 0.022),
        'piril': ('govde', ('govde',), 0.3, 0.04),
        'ins_hand': ('kol', ('kol',), 0.25, 0.06)}


CEL_K = {'bas': 0.45}                  # parça başına gölge kalınlık çarpanı (yüz gölgesi "sakal" gibi durmasın)


def poly_area(P):
    return 0.5 * float(np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]))


def pip(X, Q):
    """Noktalar X (N,2) çokgen Q içinde mi (vektörel ışın atma)."""
    x, y = X[:, :1], X[:, 1:2]
    xi, yi = Q[None, :, 0], Q[None, :, 1]
    xj, yj = np.roll(Q[:, 0], 1)[None], np.roll(Q[:, 1], 1)[None]
    c = ((yi > y) != (yj > y)) & (x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi)
    return (np.count_nonzero(c, axis=1) % 2) == 1


def seg_dist(X, Q):
    a = Q[None]
    ab = (np.roll(Q, -1, 0) - Q)[None]
    ap = X[:, None, :] - a
    t = np.clip(np.sum(ap * ab, 2) / (np.sum(ab * ab, 2) + 1e-12), 0, 1)
    d = ap - ab * t[..., None]
    return np.sqrt(np.min(np.sum(d * d, 2), 1))


class GPO:
    def __init__(s, name, z, boil=1.0):
        s.gp = bpy.data.grease_pencils.new(name)
        s.gp.stroke_depth_order = '2D'
        s.ob = bpy.data.objects.new(name, s.gp)
        COL.objects.link(s.ob)
        s.ob.location = (0, 0, z * 10.0)       # GP nesneleri kameraya uzaklıkla sıralanır: geniş aralık
        s.L = {}
        s.sil = {}
        s.order = []
        s.celx = None
        s.midx = {}
        s.boil = boil
        s.nz = s.ob.modifiers.new('boil', 'GREASE_PENCIL_NOISE')
        s.nz.factor = 0.0
        s.nz.factor_strength = 0.0
        s.nz.factor_thickness = 0.0
        s.nz.factor_uvs = 0.0
        s.nz.noise_scale = 0.35
        s.nz.use_random = False
        s.th = s.ob.modifiers.new('kalinlik', 'GREASE_PENCIL_THICKNESS')
        s.th.use_uniform_thickness = False
        s.th.thickness_factor = 1.0
        s.seed0 = len(OBJS) * 17 + 3
        OBJS.append(s)

    def mi(s, key):
        if key not in s.midx:
            s.gp.materials.append(gmat(key))
            s.midx[key] = len(s.gp.materials) - 1
        return s.midx[key]

    def layer(s, name, sk=None):
        L = s.gp.layers.new(name)
        L.use_lights = False
        d = L.frames.new(0).drawing
        s.L[name] = (L, d)
        if sk is not None:
            s.write(name, sk)
        cfg = CELO.get(s.ob.name) if ISIK[0] and 'cel' not in OPT['isikx'] else None
        if cfg:
            s.order.append(name)
            if sk is not None:
                s.sil[name] = [P for (P, R, O, k, c) in sk.S if c and k[1] is not None and k[2] >= 0.99
                               and abs(poly_area(P)) > 0.02]
            if cfg[0] == name:
                s.make_cel()
        return L

    def make_cel(s):
        _, parts, D, dr = CELO[s.ob.name]
        polys = []
        for p in parts:
            Ps = s.sil.get(p, [])
            for j, P in enumerate(Ps):        # iç süs dolguları (gölge bandı, benek, ekran...) atlanır
                ar = abs(poly_area(P))
                if any(abs(poly_area(Q)) > ar and np.mean(pip(P, Q)) > 0.75 for k, Q in enumerate(Ps) if k != j):
                    continue
                ext = P.max(0) - P.min(0)
                polys.append((p, j, P, 0.22 * float(min(ext)), CEL_K.get(p, 1.0)))     # ince parçada bant taşmasın: yarıçap sınırı
        if not polys:
            return
        L = s.gp.layers.new('cel')
        L.use_lights = False
        d = L.frames.new(0).drawing
        s.L['cel'] = (L, d)
        sizes = [len(x[2]) for x in polys] * 2
        d.add_strokes(sizes)
        at = d.attributes
        for nm, typ, dom in (('radius', 'FLOAT', 'POINT'), ('opacity', 'FLOAT', 'POINT'),
                             ('cyclic', 'BOOLEAN', 'CURVE'), ('material_index', 'INT', 'CURVE')):
            if nm not in at:
                at.new(nm, typ, dom)
        at['cyclic'].data.foreach_set('value', [True] * len(sizes))
        at['material_index'].data.foreach_set('value', [s.mi(SHADE_KEY)] * len(polys) + [s.mi(RIM_KEY)] * len(polys))
        s.celx = (polys, D, dr)
        s.order.append('cel')

    def wpoly(s, name, P):
        L = s.L[name][0]
        a = L.rotation[2]
        c, n = cos(a), sin(a)
        x, y = P[:, 0] * L.scale[0], P[:, 1] * L.scale[1]
        return np.stack([c * x - n * y + L.translation[0], n * x + c * y + L.translation[1]], 1)

    def cel_update(s):
        if not s.celx:
            return
        polys, D, dr = s.celx
        oi = {nm: k for k, nm in enumerate(s.order)}
        occ_cache = {}
        PS, RS, OS = [], [], []
        RR, OR = [], []
        for (p, j, P, cap_, kD) in polys:
            W_ = s.wpoly(p, P)
            cap_ *= s.L[p][0].scale[0]
            T_ = np.roll(W_, -1, 0) - np.roll(W_, 1, 0)
            T_ /= (np.linalg.norm(T_, axis=1)[:, None] + 1e-12)
            N_ = np.stack([T_[:, 1], -T_[:, 0]], 1) * (1.0 if poly_area(W_) > 0 else -1.0)   # dışa normal
            f = N_[:, 0] * LDIR[0] + N_[:, 1] * LDIR[1]
            occ = np.ones(len(W_))               # gölge: üstte çizilen parçalar örter
            occr = np.ones(len(W_))              # kenar ışığı: yalnız birleşik silüetin dış kenarında (tüm parçalar)
            dl = D * kD                          # başka parçaya bant genişliği kadar yaklaşınca sön
            lo, hi = W_.min(0) - dl, W_.max(0) + dl
            for nm in s.order:
                if nm == 'cel' or s.L[nm][0].hide or nm not in s.sil:
                    continue
                above = oi[nm] > oi[p]
                for k, Q in enumerate(s.sil[nm]):
                    if nm == p and k == j:
                        continue
                    above_k = above or (nm == p and k > j)
                    key = (nm, k)
                    if key not in occ_cache:
                        occ_cache[key] = s.wpoly(nm, Q)
                    Qw = occ_cache[key]
                    if (Qw.max(0) < lo).any() or (Qw.min(0) > hi).any():
                        continue
                    ins = pip(W_, Qw)
                    dist = seg_dist(W_, Qw)
                    w = np.clip(dist / dl, 0, 1)
                    w = np.where(ins, 0.0, w * w * (3 - 2 * w))
                    wr = np.clip(dist / (2.5 * dr), 0, 1)
                    occr *= np.where(ins, 0.0, wr * wr * (3 - 2 * wr))
                    if above_k:
                        occ *= w
            rs = np.minimum(0.5 * D * kD * np.clip(-f, 0, 1) ** 0.85, cap_) * occ
            rr = np.minimum(0.5 * dr * np.clip((f - 0.15) / 0.6, 0, 1), cap_) * occ * occr
            PS.append((W_, N_, rs, rr))
        pos = []
        rad = []
        for W_, N_, rs, rr in PS:
            pos.append(W_ - N_ * rs[:, None])
            rad.append(rs)
        for W_, N_, rs, rr in PS:
            pos.append(W_ - N_ * rr[:, None])
            rad.append(rr)
        Q = np.concatenate(pos)
        n1 = sum(len(x[0]) for x in PS)
        pos3 = np.zeros((len(Q), 3), dtype=np.float32)
        pos3[:, :2] = Q
        op = np.concatenate([np.full(n1, SHADE_OP), np.full(n1, RIM_OP)]).astype(np.float32)
        d = s.L['cel'][1]
        d.attributes['position'].data.foreach_set('vector', pos3.ravel())
        kk = S.get('kk', 1.0)            # nesnenin kalınlık değiştiricisi yarıçapı kk ile çarpar: telafi
        d.attributes['radius'].data.foreach_set('value', (np.concatenate(rad) / kk).astype(np.float32))
        d.attributes['opacity'].data.foreach_set('value', op)
        d.tag_positions_changed()

    def write(s, name, sk):
        L, d = s.L[name]
        if len(d.strokes):
            d.remove_strokes()
        S = sk.S
        if not S:
            return
        d.add_strokes([len(x[0]) for x in S])
        P = np.concatenate([x[0] for x in S])
        pos = np.zeros((len(P), 3), dtype=np.float32)
        pos[:, :2] = P
        at = d.attributes
        for nm, typ, dom in (('radius', 'FLOAT', 'POINT'), ('opacity', 'FLOAT', 'POINT'),
                             ('cyclic', 'BOOLEAN', 'CURVE'), ('material_index', 'INT', 'CURVE')):
            if nm not in at:
                at.new(nm, typ, dom)
        at['position'].data.foreach_set('vector', pos.ravel())
        at['radius'].data.foreach_set('value', np.concatenate([x[1] for x in S]).astype(np.float32))
        at['opacity'].data.foreach_set('value', np.concatenate([x[2] for x in S]).astype(np.float32))
        at['cyclic'].data.foreach_set('value', [bool(x[4]) for x in S])
        at['material_index'].data.foreach_set('value', [s.mi(x[3]) for x in S])
        d.tag_positions_changed()

    def put(s, name, Xf, sx=1.0, sy=1.0, hide=False):
        L = s.L[name][0]
        L.hide = bool(hide)
        if hide:
            return
        L.translation = (Xf.x, Xf.y, 0.0)
        L.rotation = (0.0, 0.0, Xf.a)
        L.scale = (Xf.s * sx, Xf.s * sy, 1.0)

    def hide(s, name, h=True):
        s.L[name][0].hide = h


# ============================================================================ çizim kütüphanesi
SKIN_C, SKIN_C2 = '#efb48a', '#d98f66'
SKIN_N, SKIN_N2 = '#f3cdb0', '#dba383'
HOOD, HOOD2, HOOD3 = '#f29e45', '#d9822e', '#b8641f'
HAIR_C, HAIR_C2 = '#3b2418', '#6e4a33'
DRESS, DRESS2 = '#3f7fa6', '#2d6286'
CARD, CARD2 = '#7a4c8d', '#5e3472'
GRAY, GRAY2, GRAY3 = '#cfccc6', '#b3afa8', '#8f8b86'
PIR, PIR2, PIR3 = '#8a9cc0', '#64749a', '#b9c8e2'
PAPER = '#fbf6ea'
GRAPH = '#3a3436'
ORANGE_RING = '#ff8a1a'


def hand_shape(sk, kind, th, skin, s=1.0, w=W):
    """El, bilekte pivot, parmaklar -y yönünde. th: başparmak tarafı (+1/-1)."""
    def S(P):
        return xf(P, sx=s, sy=s)
    if kind == 'open':
        for i, fx in enumerate((-0.09, -0.032, 0.026, 0.082)):
            fx = fx * -th
            L = (0.36, 0.40, 0.38, 0.32)[i if th > 0 else 3 - i]
            sk.shape(S(cap(fx * 0.8, -0.12, fx * 1.25, -L, 0.036, 0.032)), skin, w=w * 0.8)
        sk.shape(S(rrect(-0.125, -0.22, 0.125, 0.02, 0.09)), skin, w=w)
        sk.shape(S(cap(th * 0.08, -0.05, th * 0.22, -0.17, 0.04, 0.034)), skin, w=w * 0.8)
    elif kind in ('fist', 'pen', 'hold'):
        sk.shape(S(rrect(-0.125, -0.26, 0.125, 0.02, 0.095)), skin, w=w)
        for yy in (-0.1, -0.165, -0.225):
            sk.line(S([(-th * 0.125, yy), (-th * 0.06, yy - 0.012)]), w * 0.55, taper=(0.1, 0.5))
        sk.shape(S(cap(th * 0.085, -0.04, th * 0.01, -0.16, 0.042, 0.036)), skin, w=w * 0.8)
    elif kind == 'point':
        sk.shape(S(cap(th * 0.02, -0.12, th * 0.035, -0.44, 0.04, 0.034)), skin, w=w * 0.8)
        sk.shape(S(rrect(-0.125, -0.24, 0.125, 0.02, 0.095)), skin, w=w)
        for yy in (-0.15, -0.205):
            sk.line(S([(-th * 0.125, yy), (-th * 0.05, yy - 0.012)]), w * 0.55, taper=(0.1, 0.5))
        sk.shape(S(cap(th * 0.09, -0.04, th * 0.03, -0.15, 0.042, 0.036)), skin, w=w * 0.8)
        sk.line(S([(th * 0.01, -0.43), (th * 0.045, -0.425)]), w * 0.4, taper=False)


def pencil_shape(sk, s=1.0):
    """Kurşun kalem: uç (0,0), gövde +y boyunca."""
    S = lambda P: xf(P, sx=s, sy=s)
    sk.shape(S([(-0.032, 0.09), (0.0, -0.005), (0.032, 0.09)]), '#f3d3a6', w=W * 0.55)
    sk.fill(S([(-0.011, 0.03), (0.0, 0.0), (0.011, 0.03)]), GRAPH)
    sk.shape(S(rrect(-0.032, 0.085, 0.032, 0.56, 0.006)), '#f7c843', w=W * 0.6)
    sk.line(S([(0.0, 0.1), (0.0, 0.55)]), W * 0.3, col='#d9a521', taper=False)
    sk.shape(S(rrect(-0.034, 0.55, 0.034, 0.6, 0.005)), '#c9c9c9', w=W * 0.5)
    sk.shape(S(rrect(-0.032, 0.6, 0.032, 0.67, 0.025)), '#f06a62', w=W * 0.55)


def portrait(sk, sc=1.0, ox=0.0, oy=0.0, w=0.036, stage=3):
    """Can'ın çizimi: büyük yuvarlak gövde (dolma), tepede küçük daire, iki nokta, yatay çizgi. Gözlük YOK."""
    def S(P):
        return xf(P, ox, oy, sx=sc, sy=sc)
    amp0 = sk.amp
    sk.amp = 0.014 * sc
    body = [(0.0, 0.72), (0.5, 0.62), (0.8, 0.15), (0.76, -0.5), (0.42, -0.95), (-0.05, -1.08), (-0.5, -0.92),
            (-0.8, -0.42), (-0.78, 0.2), (-0.46, 0.63)]
    if stage >= 1:
        sk.line(S(cat(body, True, 10)), w * sc, col=GRAPH, closed=True, wk=1.0)
    if stage >= 2:
        sk.line(S(ell(0.02, 0.95, 0.22, 0.2, n=40)), w * sc, col=GRAPH, closed=True)
        sk.dot(*S([(-0.27, -0.05)])[0], 0.065 * sc, GRAPH)
        sk.dot(*S([(0.27, -0.02)])[0], 0.065 * sc, GRAPH)
    if stage >= 3:
        sk.line(S([(-0.3, -0.48), (-0.05, -0.5), (0.3, -0.47)]), w * 0.95 * sc, col=GRAPH, taper=(0.08, 0.15))
    sk.amp = amp0


def face_poly(rx, cy, ry, taper, a_cut, hair_y, hair_arch, scallops=0, sc_depth=0.0, seed=0):
    """Yüz derisi: yumurtanın alt kısmı + üstte saç çizgisi (kendini kesmeyen, sağlam dolgu poligonu)."""
    def egg(a):
        return (rx * cos(a) * (1 - taper * max(0, -sin(a))), cy + ry * sin(a))
    low = [egg(a) for a in np.linspace(pi - a_cut, 2 * pi + a_cut, 60)]
    xr = low[-1][0]
    xs = np.linspace(xr, -xr, 80)
    u = xs / xr
    y = hair_y + hair_arch * (1 - u ** 2) + (low[-1][1] - hair_y) * (u ** 2) * 0
    y = low[-1][1] + (hair_y + hair_arch - low[-1][1]) * (1 - u ** 4)
    if scallops:
        f = (u + 1) / 2 * scallops
        y = y - sc_depth * np.sin(pi * (f - np.floor(f))) * (1 - u ** 6)
    top = np.stack([xs, y], 1)
    return np.vstack([A(low), top[1:-1]]), top


def paper_sheet(sk, wdt, hgt, drawing=True, shadow=True, stage=3):
    if shadow:
        sk.fill(xf(rrect(-wdt / 2, -hgt / 2, wdt / 2, hgt / 2, 0.02), 0.05 * wdt, -0.04 * wdt), '#000000', fa=0.16, wk=0)
    sk.shape(rrect(-wdt / 2, -hgt / 2, wdt / 2, hgt / 2, 0.015), PAPER, w=W * 0.7 * max(0.6, wdt / 1.0) ** 0.3)
    if drawing:
        portrait(sk, sc=wdt / 2.5 * 1.15, oy=-0.02 * hgt, w=0.036, stage=stage)


# ============================================================================ kurulum
S = {}
CX = 0.15            # Can'ın oturduğu x (çekim 1-9)
FLOOR = -5.0
TABLE_Y = -1.2       # masa üst yüzeyi arka kenarı
TABLE_F = -1.95      # masa ön kenarı
PIR_X, PIR_Y = 2.45, -1.5
X_INS = 40.0         # INSERT seti


def build_bg():
    o = GPO('bg', -5.0, boil=0.6)
    sk = Sk(5, step=0.05, amp=0.01)
    # duvar + duvar kâğıdı çizgileri
    sk.fill(rrect(-7, -4.25, 7, 8, 0.0), '#f2dfba')
    for x in np.arange(-6.6, 6.8, 0.62):
        sk.fill(rrect(x, -2.3, x + 0.07, 8, 0.0), '#ead3a8', wk=0)
        for yy in np.arange(-1.9, 7.5, 0.9):
            sk.fill(ell(x + 0.31, yy + (0.45 if int(round(x / 0.62)) % 2 else 0), 0.035, 0.05, n=10), '#e3c79a', wk=0)
    # pencereden duvara düşen ışık
    if not ISIK[0]:      # isik=1: yerine pencere huzmeleri + zemin lekesi (build_light)
        sk.fill([(0.6, 0.2), (3.5, 0.2), (4.6, -2.3), (1.2, -2.3)], '#fff8e4', fa=0.35, wk=0)
    # lambri (alt duvar)
    sk.shape(rrect(-7, -4.25, 7, -2.35, 0.0), '#d8b88c', ink=INK2, w=WB)
    for x0 in np.arange(-6.4, 6.5, 1.6):
        sk.line(rrect(x0 + 0.12, -4.0, x0 + 1.48, -2.6, 0.06), WB * 0.8, col='#a37a50', closed=True)
    sk.shape(rrect(-7, -2.42, 7, -2.22, 0.03), '#b07a4c', ink=INK2, w=WB)
    sk.shape(rrect(-7, -4.42, 7, -4.18, 0.0), '#9a643c', ink=INK2, w=WB)
    # zemin + halı
    sk.fill(rrect(-7, -9, 7, -4.3, 0.0), '#c99d6c')
    for k, yy in enumerate((-4.6, -5.05, -5.6, -6.3, -7.2)):
        sk.line([(-7, yy), (7, yy)], WB * 0.7, col='#a5774a', taper=False)
    sk.shape(ell(0.6, -5.6, 4.6, 0.95, n=120), '#b5524a', ink=INK2, w=WB)
    sk.line(ell(0.6, -5.6, 4.25, 0.75, n=120), WB * 0.9, col='#f2c46b', closed=True, wk=0.5)
    for a in np.linspace(0, 2 * pi, 22, endpoint=False):
        sk.fill(xf([(0, 0.09), (0.09, 0), (0, -0.09), (-0.09, 0)], 0.6 + 3.85 * cos(a), -5.6 + 0.62 * sin(a)), '#f2c46b', wk=0)
    # pencere
    sk.shape(rrect(0.85, 0.55, 3.25, 4.45, 0.04), '#fff6e0', ink=INK2, w=WB)
    sk.fill(rrect(1.05, 0.75, 3.05, 4.25, 0.0), '#bfe3ef')
    sk.fill(cat([(1.05, 1.9), (1.6, 2.35), (2.2, 2.0), (2.7, 2.5), (3.05, 2.2), (3.05, 0.75), (1.05, 0.75)], True, 8), '#a8c98f', wk=0.5)
    sk.fill(cat([(1.05, 1.3), (1.8, 1.7), (2.5, 1.45), (3.05, 1.75), (3.05, 0.75), (1.05, 0.75)], True, 8), '#8fb87a', wk=0.5)
    sk.fill(ell(2.55, 3.65, 0.28, 0.28), '#fff1a8')
    sk.shape(cat([(1.3, 3.2), (1.5, 3.42), (1.8, 3.4), (1.95, 3.25), (1.8, 3.1), (1.4, 3.08)], True, 8), '#ffffff', ink=INK2, w=WB * 0.6)
    sk.line(rrect(1.05, 0.75, 3.05, 4.25, 0.0), WB, col=INK2, closed=True, wk=0.5)
    sk.shape(rrect(2.0, 0.75, 2.1, 4.25, 0.0), '#fff6e0', ink=INK2, w=WB * 0.8)
    sk.shape(rrect(1.05, 2.45, 3.05, 2.55, 0.0), '#fff6e0', ink=INK2, w=WB * 0.8)
    sk.shape(rrect(0.65, 0.38, 3.45, 0.62, 0.03), '#fff6e0', ink=INK2, w=WB)
    # saksı (pencere pervazında)
    sk.shape([(2.72, 0.62), (3.12, 0.62), (3.07, 0.9), (2.77, 0.9)], '#c4643c', ink=INK2, w=WB)
    for a, L in ((-0.5, 0.45), (-0.15, 0.6), (0.25, 0.55), (0.6, 0.4)):
        bx, by = 2.92, 0.9
        tip = (bx + L * sin(a), by + L * cos(a))
        mid = (bx + 0.5 * L * sin(a) - 0.08 * cos(a), by + 0.5 * L * cos(a) + 0.08 * sin(a))
        lf = np.vstack([bez((bx, by), mid, tip, n=12), bez(tip, (mid[0] + 0.16 * cos(a), mid[1] - 0.16 * sin(a)), (bx, by), n=12)])
        sk.shape(lf, '#6f9160', ink=INK2, w=WB * 0.8)
    sk.shape(rrect(2.68, 0.86, 3.16, 0.95, 0.02), '#a85032', ink=INK2, w=WB * 0.8)
    # perdeler + korniş
    for x0, x1, sgn in ((0.45, 1.3, 1), (2.8, 3.65, -1)):
        xs = np.linspace(x0, x1, 7)
        bot = [(x, 0.1 + 0.08 * sin(i * 2.1)) for i, x in enumerate(xs)]
        poly = [(x0, 4.75), (x1, 4.75)] + bot[::-1]
        sk.shape(cat(poly, True, 6) if False else poly, '#d98494', ink=INK2, w=WB)
        for x in xs[1:-1]:
            sk.line([(x, 4.6), (x + 0.03 * sgn, 2.4), (x - 0.02 * sgn, 0.3)], WB * 0.7, col='#b0606f')
        sk.shape(rrect(x0 - 0.02, 2.2, x1 + 0.02, 2.38, 0.05), '#f2c46b', ink=INK2, w=WB * 0.7)
    sk.shape(rrect(0.25, 4.72, 3.85, 4.84, 0.05), '#8a6040', ink=INK2, w=WB)
    sk.dot(0.25, 4.78, 0.1, '#8a6040', ink=INK2, w=WB)
    sk.dot(3.85, 4.78, 0.1, '#8a6040', ink=INK2, w=WB)
    # tablo (sol üst)
    sk.fill(xf(rrect(-3.35, 3.0, -1.45, 4.55, 0.02), 0.06, -0.06), '#000000', fa=0.12, wk=0)
    sk.shape(rrect(-3.35, 3.0, -1.45, 4.55, 0.02), '#d9a441', ink=INK2, w=WB)
    sk.shape(rrect(-3.18, 3.17, -1.62, 4.38, 0.0), '#cfe6ef', ink=INK2, w=WB * 0.7)
    sk.fill([(-3.18, 3.17), (-3.18, 3.6), (-2.7, 4.02), (-2.35, 3.7), (-2.0, 3.98), (-1.62, 3.55), (-1.62, 3.17)], '#7fa36a', wk=0.6)
    sk.dot(-2.0, 4.12, 0.13, '#f7d46b')
    # duvar saati (sol üst köşe)
    sk.shape(ell(-2.4, 5.55, 0.42, 0.42), '#fff6e0', ink=INK2, w=WB * 1.2)
    sk.line([(-2.4, 5.55), (-2.4, 5.83)], WB, col=INK2, taper=False)
    sk.line([(-2.4, 5.55), (-2.22, 5.47)], WB, col=INK2, taper=False)
    o.layer('oda', sk)
    # masa altı / Nadide ayak gölgeleri
    sk2 = Sk(6, step=0.05)
    sk2.fill(ell(1.3, -4.95, 3.6, 0.32), '#000000', fa=0.12, wk=0)
    o.layer('golge', sk2)
    S['bg'] = o
    # INSERT: masa yüzeyi (yukarıdan)
    ib = GPO('ins_bg', -5.0, boil=0.6)
    sk = Sk(7, step=0.05, amp=0.01)
    sk.fill(rrect(X_INS - 4, -6, X_INS + 4, 6, 0), '#c8925e')
    for k, x in enumerate(np.arange(X_INS - 3.6, X_INS + 4, 1.05)):
        sk.line([(x, -6), (x, 6)], WB * 1.1, col='#8a5634', taper=False)
        for j in range(4):
            xx = x + 0.2 + 0.2 * j
            yy = np.linspace(-6, 6, 40)
            sk.line(np.stack([xx + 0.04 * np.sin(yy * 1.3 + k * 2 + j), yy], 1), WB * 0.5, col='#b07a4c', op=0.8)
    sk.fill(ell(X_INS + 0.4, -0.2, 0.05, 0.03), '#f06a62', wk=0)
    sk.fill(ell(X_INS - 1.5, 1.4, 0.04, 0.025), '#f06a62', wk=0)
    ib.layer('masa', sk)
    S['ins_bg'] = ib


def build_table():
    top = GPO('tbl_top', 0.0)
    sk = Sk(11, step=0.035)
    sk.shape([(-2.15, TABLE_F), (-1.95, TABLE_Y), (4.6, TABLE_Y), (4.8, TABLE_F)], '#c8925e', w=W)
    for k, yy in enumerate((-1.35, -1.52, -1.7, -1.85)):
        xs = np.linspace(-1.9, 4.5, 60)
        sk.line(np.stack([xs, yy + 0.012 * np.sin(xs * 2.3 + k)], 1), W * 0.35, col='#a8744a', op=0.8)
    # arka bacaklar (masa altında görünür)
    sk.shape(rrect(-1.6, -4.45, -1.42, -2.25, 0.02), '#7a4c2c', w=W * 0.8)
    top.layer('ust', sk)
    S['tbl_top'] = top
    fr = GPO('tbl_front', 1.5)
    sk = Sk(12, step=0.035)
    sk.shape(rrect(-2.15, -2.35, 4.8, TABLE_F + 0.02, 0.03), '#9a643c', w=W)
    sk.line([(-2.05, -2.27), (4.7, -2.27)], W * 0.4, col='#7a4c2c')
    sk.shape(rrect(-2.08, -4.95, -1.82, -2.33, 0.03), '#8a5634', w=W)
    sk.shape(rrect(4.3, -4.95, 4.56, -2.33, 0.03), '#8a5634', w=W)
    fr.layer('on', sk)
    S['tbl_front'] = fr
    # masadaki kâğıt + kalem
    tp = GPO('tbl_paper', 0.2)
    for st in (0, 1, 3):
        sk = Sk(13 + st, step=0.02)
        quad = [(-0.55, -0.27), (0.55, -0.27), (0.62, 0.27), (-0.48, 0.27)]
        quad = [(x, y) for x, y in [(-0.56, -0.25), (0.56, -0.25), (0.48, 0.25), (-0.48, 0.25)]]
        sk.fill(xf(quad, 0.03, -0.03), '#000000', fa=0.14, wk=0)
        sk.shape(quad, PAPER, w=W * 0.7)
        if st:
            sk2 = Sk(99 + st, step=0.015)
            portrait(sk2, sc=0.2, w=0.05, stage=st)
            for P, R, O, key, cyc in sk2.S:      # perspektif: dikey bas
                P2 = P * [1.0, 0.42]
                sk.S.append((P2, R * 0.6, O, key, cyc))
        tp.layer('kagit%d' % st, sk)
    sk = Sk(17)
    pencil_shape(sk, 1.0)
    tp.layer('kalem', sk)
    S['tbl_paper'] = tp


def head_features(sk_dict, who):
    pass


def build_can():
    body = GPO('can_body', -0.2)
    # bacaklar + sandalye (masa altında)
    sk = Sk(21)
    sk.shape(rrect(-0.62, -0.25, -0.45, 1.0, 0.02), '#8a5634', w=W * 0.8)
    sk.shape(rrect(0.45, -0.25, 0.62, 1.0, 0.02), '#8a5634', w=W * 0.8)
    for sx in (-1, 1):
        sk.shape(cap(sx * 0.22, 1.0, sx * 0.24, -0.15, 0.16, 0.13), '#35507e', w=W)
        sk.shape(cat([(sx * 0.08, -0.1), (sx * 0.4, -0.12), (sx * 0.42, -0.28), (sx * 0.1, -0.3)], True, 6), '#ffffff', w=W)
        sk.line([(sx * 0.14, -0.2), (sx * 0.38, -0.2)], W * 0.4, col='#c0c0c0')
    body.layer('bacak', sk)
    # kapüşon (boyun arkası)
    sk = Sk(22)
    sk.shape(cat([(-0.55, 1.42), (-0.5, 1.78), (0.0, 1.92), (0.5, 1.78), (0.55, 1.42), (0.0, 1.5)], True, 8), HOOD3, w=W)
    body.layer('kapuson', sk)
    sk = Sk(23)
    tor = [(-0.62, -0.1), (-0.68, 0.9), (-0.66, 1.3), (-0.52, 1.52), (-0.2, 1.6), (0.2, 1.6), (0.52, 1.52), (0.66, 1.3),
           (0.68, 0.9), (0.62, -0.1)]
    sk.shape(cat(tor, True, 8), HOOD, w=W)
    sk.fill(cat([(-0.62, -0.05), (-0.67, 0.9), (-0.64, 1.3), (-0.5, 1.5), (-0.44, 1.2), (-0.5, 0.5), (-0.48, -0.05)], True, 6), HOOD2, wk=0)
    sk.shape([(-0.25, 1.58), (0.0, 1.22), (0.25, 1.58)], HOOD3, w=W * 0.8)
    for sx in (-1, 1):
        sk.line([(sx * 0.12, 1.42), (sx * 0.13, 1.1), (sx * 0.15, 0.85)], W * 0.75, col='#fffaf0', taper=False)
        sk.dot(sx * 0.15, 0.83, 0.03, '#fffaf0', ink=INK, w=W * 0.4)
    sk.line([(-0.42, 0.45), (-0.3, 0.2), (0.3, 0.2), (0.42, 0.45)], W * 0.6, col=HOOD3)
    body.layer('govde', sk)
    sk = Sk(24)
    sk.shape(rrect(-0.15, -0.12, 0.15, 0.32, 0.06), SKIN_C2, w=W * 0.9)
    body.layer('boyun', sk)
    # saç arkası
    sk = Sk(25)
    pts = []
    for k, a in enumerate(np.linspace(-0.55, pi + 0.55, 15)):
        r = 1.0 if k % 2 == 0 else 0.86
        pts.append((0.92 * r * cos(a), 1.08 + 0.92 * r * sin(a)))
    sk.shape(cat(pts + [(-0.6, 0.6), (0.6, 0.6)][::-1][::-1], True, 6), HAIR_C, w=W)
    body.layer('sac_arka', sk)
    # baş (yüz derisi + kulaklar)
    sk = Sk(26)
    for sx in (-1, 1):
        sk.shape(ell(sx * 0.74, 0.86, 0.14, 0.18), SKIN_C, w=W * 0.9)
        sk.line(bez((sx * 0.78, 0.95), (sx * 0.7, 0.88), (sx * 0.76, 0.76)), W * 0.5, col=SKIN_C2)
    face, CAN_TOP = face_poly(0.76, 0.92, 0.84, 0.16, 0.22, 1.24, 0.24, scallops=6, sc_depth=0.07)
    sk.shape(face, SKIN_C, w=W)
    sk.fill(cat([(-0.7, 0.9), (-0.62, 0.45), (-0.3, 0.12), (-0.45, 0.4), (-0.6, 0.8)], True, 6), SKIN_C2, fa=0.45, wk=0)
    body.layer('bas', sk)
    sk = Sk(27)
    for sx in (-1, 1):
        sk.fill(ell(sx * 0.47, 0.6, 0.15, 0.09), '#f07f7a', fa=0.35, wk=0)
    body.layer('yanak', sk)
    sk = Sk(28)
    sk.line(bez((-0.02, 0.86), (0.07, 0.72), (-0.05, 0.68)), W * 0.7, taper=(0.2, 0.4))
    body.layer('burun', sk)
    for side, sx in (('a', -1), ('b', 1)):
        sk = Sk(30 + sx)
        sk.shape(ell(0, 0, 0.16, 0.19), '#ffffff', w=W * 0.8)
        sk.line(ell(0, 0, 0.165, 0.195, pi * 0.12, pi * 0.88, n=24), W * 1.25, taper=(0.15, 0.25))
        sk.line([(sx * 0.15, 0.1), (sx * 0.23, 0.16)], W * 0.7, taper=(0.1, 0.6))
        body.layer('goz_' + side, sk)
        sk = Sk(32 + sx)
        sk.shape(ell(0, 0, 0.1, 0.11), '#7a4a26', w=W * 0.5)
        sk.fill(ell(0, 0, 0.055, 0.06), '#150a04', wk=0)
        sk.fill(ell(-0.03, 0.035, 0.028, 0.028), '#ffffff', wk=0)
        body.layer('iris_' + side, sk)
        sk = Sk(34 + sx)
        sk.fill(rrect(-0.21, -0.43, 0.21, 0.02, 0.0), SKIN_C, wk=0)
        sk.line(bez((-0.18, -0.4), (0.0, -0.47), (0.18, -0.4)), W * 1.2, taper=(0.15, 0.2))
        body.layer('kapak_' + side, sk)
        sk = Sk(36 + sx)
        sk.line(bez((-0.17, -0.02), (0.0, 0.05), (0.17, 0.0)), 0.034, col='#2a1408', taper=(0.15, 0.5) if sx > 0 else (0.5, 0.15))
        body.layer('kas_' + side, sk)
    body.layer('agiz')
    sk = Sk(38)
    for k in range(6):          # kâkül bukleleri: saç çizgisi boyunca küçük dışbükey daireler
        j = int((k + 0.5) / 6 * (len(CAN_TOP) - 1))
        x, y = CAN_TOP[j]
        sk.shape(ell(x, y + 0.07, 0.13, 0.11, rot=0.3 * (k % 3 - 1)), HAIR_C, w=W * 0.9)
    for (x, y, r) in ((-0.4, 1.62, 0.12), (0.05, 1.7, 0.13), (0.45, 1.6, 0.11), (-0.15, 1.88, 0.11), (0.3, 1.9, 0.1),
                      (-0.62, 1.42, 0.08), (0.66, 1.4, 0.08)):
        sp = [(x + r * (1 - u * 0.7) * cos(6 * u + 1), y + r * (1 - u * 0.7) * sin(6 * u + 1)) for u in np.linspace(0, 1, 24)]
        sk.line(sp, W * 0.55, col=HAIR_C2)
    for k, a in enumerate(np.linspace(-0.3, pi + 0.3, 9)):
        x, y = 0.86 * cos(a), 1.08 + 0.86 * sin(a)
        sp = [(x + 0.09 * (1 - u * 0.6) * cos(6 * u + a), y + 0.09 * (1 - u * 0.6) * sin(6 * u + a)) for u in np.linspace(0, 1, 18)]
        sk.line(sp, W * 0.5, col=HAIR_C2)
    body.layer('sac_on', sk)
    sk = Sk(39)
    sk.shape(ell(0, 0, 0.06, 0.04), '#e0707a', w=W * 0.6)
    sk.line([(-0.0, 0.035), (0.0, -0.01)], W * 0.3, col='#b04a55', taper=False)
    body.layer('dil')
    S['can_body'] = body
    body.write('dil', sk)
    # kollar
    arms = GPO('can_arms', 0.5)
    for side, th in (('a', 1), ('b', -1)):
        sk = Sk(40 + th)
        sk.shape(cap(0, 0.05, 0, -0.62, 0.17, 0.15), HOOD, w=W)
        sk.line(bez((-0.13 * th, -0.1), (-0.15 * th, -0.3), (-0.12 * th, -0.5)), W * 0.4, col=HOOD3)
        arms.layer('ust_' + side, sk)
        sk = Sk(42 + th)
        sk.shape(cap(0, 0.0, 0, -0.5, 0.15, 0.13), HOOD, w=W)
        sk.shape(rrect(-0.14, -0.6, 0.14, -0.46, 0.05), HOOD2, w=W * 0.8)
        for x in (-0.07, 0.0, 0.07):
            sk.line([(x, -0.48), (x, -0.58)], W * 0.3, col=HOOD3, taper=False)
        arms.layer('on_' + side, sk)
        if side == 'b':
            sk = Sk(45)
            pencil_shape(sk, 1.0)
            arms.layer('kalem', sk)
        for kind in ('fist', 'open', 'point'):
            sk = Sk(46 + th + len(kind))
            hand_shape(sk, kind, th, SKIN_C)
            arms.layer('el_%s_%s' % (side, kind), sk)
    S['can_arms'] = arms


def build_nadide():
    body = GPO('nad_body', -0.6)
    sk = Sk(51)
    for sx in (-1, 1):
        sk.shape(cap(sx * 0.26, -1.4, sx * 0.25, -2.72, 0.12, 0.09), '#d6ad93', w=W)
        sk.shape(cat([(sx * 0.1, -2.72), (sx * 0.2, -2.62), (sx * 0.42, -2.66), (sx * 0.5, -2.85), (sx * 0.08, -2.88)], True, 6),
                 '#5a3a2a', w=W)
    body.layer('bacak', sk)
    sk = Sk(52)
    skirt = [(-0.6, 0.1), (-0.72, -0.8), (-0.9, -1.72), (-0.45, -1.8), (0.0, -1.74), (0.45, -1.8), (0.9, -1.72), (0.72, -0.8), (0.6, 0.1)]
    sk.shape(cat(skirt, True, 8), DRESS, w=W)
    bod = [(-0.58, 0.0), (-0.68, 1.3), (-0.62, 2.15), (-0.42, 2.42), (0.0, 2.45), (0.42, 2.42), (0.62, 2.15), (0.68, 1.3), (0.58, 0.0)]
    sk.shape(cat(bod, True, 8), DRESS, w=W)
    SP = cat(skirt, True, 8)
    BP = cat(bod, True, 8)
    for j, yy in enumerate(np.arange(-1.65, 2.4, 0.2)):
        for xx in np.arange(-0.9, 0.95, 0.22) + (0.11 if j % 2 else 0):
            if inpoly(xx, yy, xf(SP, sx=0.9, sy=0.95)) or inpoly(xx, yy, xf(BP, sx=0.88, sy=0.96)):
                sk.dot(xx, yy, 0.04, '#f4f1ea')
    sk.line([(-0.6, 0.02), (0.6, 0.02)], W * 0.6, col=DRESS2)
    for sx in (-1, 1):
        cp = [(-0.76, -0.5), (-0.74, 0.6), (-0.72, 1.6), (-0.66, 2.2), (-0.45, 2.44), (-0.2, 2.42), (-0.2, 1.7), (-0.27, 0.6), (-0.3, -0.5)]
        cp = [(sx * x, y) for x, y in cp]
        sk.shape(cat(cp, True, 6), CARD, w=W)
        sk.fill(cat([(sx * x, y) for x, y in [(-0.74, -0.45), (-0.72, 1.6), (-0.6, 2.2), (-0.56, 1.5), (-0.6, -0.45)]], True, 6), CARD2, fa=0.6, wk=0)
        for yy in (0.25, 0.8, 1.35, 1.9):
            sk.dot(sx * 0.29, yy, 0.04, '#e8d5f0', ink=INK, w=W * 0.4)
        sk.line([(sx * 0.4, -0.05), (sx * 0.65, -0.05)], W * 0.5, col=CARD2)
        sk.shape(ell(sx * 0.13, 2.36, 0.16, 0.1, rot=-sx * 0.3), '#fdfaf2', w=W * 0.7)
    body.layer('govde', sk)
    sk = Sk(53)
    sk.shape(rrect(-0.17, 2.2, 0.17, 2.58, 0.06), SKIN_N2, w=W * 0.9)
    body.layer('boyun', sk)
    # saç arkası + topuz
    sk = Sk(54)
    sk.shape(ell(0, 1.95, 0.33, 0.29), GRAY2, w=W)
    sk.line([(0.3 * (1 - u * 0.75) * cos(9 * u), 1.95 + 0.26 * (1 - u * 0.75) * sin(9 * u)) for u in np.linspace(0, 1, 40)], W * 0.5, col=GRAY3)
    sk.shape(ell(0, 1.08, 0.82, 0.8), GRAY, w=W)
    for k in range(6):
        a0 = 0.35 + k * 0.48
        sk.line(bez((0.78 * cos(a0), 1.08 + 0.76 * sin(a0)), (0.45 * cos(a0 + 0.25), 1.5 + 0.3 * sin(a0)), (0.12 * cos(a0), 1.62)), W * 0.45, col=GRAY3)
    body.layer('sac_arka', sk)
    sk = Sk(55)
    for sx in (-1, 1):
        sk.shape(ell(sx * 0.71, 0.86, 0.13, 0.17), SKIN_N, w=W * 0.9)
        sk.dot(sx * 0.74, 0.68, 0.055, '#ffffff', ink=INK, w=W * 0.45)
    face, _ = face_poly(0.72, 0.9, 0.8, 0.14, 0.28, 1.1, 0.3, scallops=2, sc_depth=0.06)
    sk.shape(face, SKIN_N, w=W)
    sk.fill(cat([(-0.66, 0.9), (-0.58, 0.45), (-0.28, 0.14), (-0.42, 0.4), (-0.56, 0.8)], True, 6), SKIN_N2, fa=0.25, wk=0)
    for sx in (-1, 1):
        sk.line(bez((sx * 0.3, 0.55), (sx * 0.37, 0.45), (sx * 0.32, 0.33)), W * 0.45, col='#c98f72')
        for k in (-1, 0, 1):
            sk.line([(sx * 0.5, 0.95 + k * 0.05), (sx * 0.58, 0.95 + k * 0.08)], W * 0.35, col='#c98f72')
    body.layer('bas', sk)
    sk = Sk(56)
    for sx in (-1, 1):
        sk.fill(ell(sx * 0.45, 0.58, 0.14, 0.08), '#f07f7a', fa=0.3, wk=0)
    body.layer('yanak', sk)
    sk = Sk(57)
    sk.line(bez((0.02, 0.82), (0.08, 0.68), (-0.04, 0.65)), W * 0.65, taper=(0.2, 0.4))
    body.layer('burun', sk)
    for side, sx in (('a', -1), ('b', 1)):
        sk = Sk(60 + sx)
        sk.shape(ell(0, 0, 0.11, 0.12), '#ffffff', w=W * 0.7)
        sk.line(ell(0, 0, 0.115, 0.125, pi * 0.15, pi * 0.85, n=20), W * 1.0, taper=(0.15, 0.25))
        body.layer('goz_' + side, sk)
        sk = Sk(62 + sx)
        sk.fill(ell(0, 0, 0.068, 0.08), '#3a2418', wk=0)
        sk.fill(ell(-0.02, 0.03, 0.022, 0.022), '#ffffff', wk=0)
        body.layer('iris_' + side, sk)
        sk = Sk(64 + sx)
        sk.fill(rrect(-0.15, -0.27, 0.15, 0.02, 0.0), SKIN_N, wk=0)
        sk.line(bez((-0.12, -0.25), (0.0, -0.3), (0.12, -0.25)), W * 1.0, taper=(0.15, 0.2))
        body.layer('kapak_' + side, sk)
    # gözlük
    sk = Sk(66)
    for sx in (-1, 1):
        sk.fill(ell(sx * 0.27, 0.95, 0.2, 0.19), '#e8f4ff', fa=0.22, wk=0)
        sk.line(ell(sx * 0.27, 0.95, 0.2, 0.19, n=60), W * 1.05, closed=True, wk=0.4)
        sk.line([(sx * 0.47, 0.98), (sx * 0.7, 1.02)], W * 0.6, taper=False)
        sk.fill(ell(sx * 0.27 - 0.08, 1.03, 0.04, 0.02, rot=0.6), '#ffffff', fa=0.7, wk=0)
    sk.line(bez((-0.08, 0.98), (0.0, 1.04), (0.08, 0.98)), W * 0.8, taper=False)
    body.layer('gozluk', sk)
    sk = Sk(67)
    star = []
    for k in range(8):
        r = 0.13 if k % 2 == 0 else 0.035
        a = k * pi / 4
        star.append((r * cos(a), r * sin(a)))
    sk.shape(star, '#ffffff', w=W * 0.5, wk=0)
    body.layer('parilti', sk)
    for side, sx in (('a', -1), ('b', 1)):
        sk = Sk(68 + sx)
        sk.line(bez((-0.14, -0.03), (0.0, 0.04), (0.14, -0.01)), 0.028, col=GRAY3, taper=(0.2, 0.4))
        body.layer('kas_' + side, sk)
    body.layer('agiz')
    # ön saç (kâkül + yan kabarıklar)
    sk = Sk(70)
    for sx in (-1, 1):
        sk.shape(ell(sx * 0.74, 1.12, 0.17, 0.2), GRAY, w=W)
    body.layer('sac_on', sk)
    S['nad_body'] = body
    # tutulan kâğıt
    pp = GPO('nad_paper', -0.5)
    sk = Sk(71, step=0.02)
    paper_sheet(sk, 1.0, 1.41)
    pp.layer('kagit', sk)
    S['nad_paper'] = pp
    arms = GPO('nad_arms', -0.4)
    for side, th in (('a', 1), ('b', -1)):
        sk = Sk(72 + th)
        sk.shape(cap(0, 0.05, 0, -0.74, 0.17, 0.14), CARD, w=W)
        sk.line(bez((-0.12 * th, -0.1), (-0.14 * th, -0.35), (-0.1 * th, -0.6)), W * 0.4, col=CARD2)
        arms.layer('ust_' + side, sk)
        sk = Sk(74 + th)
        sk.shape(cap(0, 0.0, 0, -0.6, 0.14, 0.12), CARD, w=W)
        sk.shape(rrect(-0.13, -0.7, 0.13, -0.57, 0.05), CARD2, w=W * 0.8)
        arms.layer('on_' + side, sk)
        for kind in ('fist', 'open', 'point'):
            sk = Sk(76 + th + len(kind))
            hand_shape(sk, kind, th, SKIN_N, s=0.95)
            arms.layer('el_%s_%s' % (side, kind), sk)
    S['nad_arms'] = arms


def build_piril():
    o = GPO('piril', 0.4)
    sk = Sk(81)
    sk.fill(ell(0.02, 0.0, 0.78, 0.1), '#000000', fa=0.2, wk=0)
    body = rrect(-0.62, 0.0, 0.62, 1.72, 0.36)
    sk.shape(body, PIR, w=W)
    B = resample(body, True, 0.02)
    sh = B[B[:, 0] < -0.36]
    sk.fill(np.vstack([sh, [(-0.36, sh[-1, 1]), (-0.36, sh[0, 1])]]), PIR2, fa=0.8, wk=0)
    sk.fill(rrect(0.36, 0.25, 0.46, 1.45, 0.05), PIR3, fa=0.8, wk=0)
    for j, yy in enumerate(np.arange(0.14, 0.6, 0.085)):
        for xx in np.arange(-0.44, 0.46, 0.085) + (0.0425 if j % 2 else 0):
            if abs(xx) < 0.5 - (0.12 if yy < 0.2 else 0):
                sk.dot(xx, yy, 0.018, '#3d4760')
    sk.shape(rrect(-0.48, 0.7, 0.48, 1.52, 0.2), '#121722', w=W * 1.1)
    sk.fill([(-0.3, 1.5), (-0.1, 1.5), (-0.42, 0.95), (-0.47, 1.2)], '#ffffff', fa=0.07, wk=0)
    sk.shape(ell(0, 1.72, 0.56, 0.11), '#56648a', w=W * 0.9)
    o.layer('govde', sk)
    sk = Sk(82)
    o.layer('yuz')
    o.layer('ikon')
    if ISIK[0]:
        o.layer('yuz_hale').blend_mode = 'ADD'
    sk.line(ell(0, 1.72, 0.52, 0.09, n=60), 0.09, col=CYAN, op=0.25, closed=True, wk=0, tag='ringglow')
    sk.line(ell(0, 1.72, 0.52, 0.09, n=60), 0.032, col=CYAN, closed=True, wk=0, tag='ring')
    o.layer('halka', sk)
    if ISIK[0]:              # isik=1: halkanın geniş, ADD karışımlı parlaması (renk halka malzemesiyle birlikte döner)
        sk = Sk(83)
        for k in range(4):
            sk.line(ell(0, 1.73, 0.52 + 0.02 * k, 0.09 + 0.012 * k, n=60), 0.07 + 0.06 * k, col=CYAN, op=0.16, closed=True,
                    wk=0, tag='ringglow')
        o.layer('halka_hale', sk).blend_mode = 'ADD'
    S['piril'] = o
    for k, m in MATS.items():
        if k[3] in ('ring', 'ringglow'):
            S.setdefault('ringmats', []).append(m)


def build_insert():
    p = GPO('ins_paper', 0.0)
    sk = Sk(91, step=0.025)
    paper_sheet(sk, 2.5, 3.54)
    p.layer('kagit', sk)
    S['ins_paper'] = p
    h = GPO('ins_hand', 1.0)
    sk = Sk(93)
    sk.shape(cap(0, 0.0, 0, -1.2, 0.32, 0.27), HOOD, w=W * 1.3)
    sk.shape(rrect(-0.29, -1.35, 0.29, -1.08, 0.08), HOOD2, w=W * 1.1)
    h.layer('kol', sk)
    for kind in ('fist', 'open'):
        sk = Sk(94 + len(kind))
        hand_shape(sk, kind, -1, SKIN_C, s=2.0, w=W * 1.3)
        h.layer('el_' + kind, sk)
    sk = Sk(92)
    pencil_shape(sk, 1.7)
    h.layer('kalem', sk)          # kalem elin üstünde: tutuluyor gibi okunur
    S['ins_hand'] = h


def build_fx():
    # kâğıt dokusu (multiply) + kararma
    img = bpy.data.images.new('kagit_doku', 512, 512)
    rng = np.random.default_rng(7)
    n = rng.random((512, 512))
    k = np.ones(5) / 5
    sm = np.apply_along_axis(lambda r: np.convolve(r, k, 'same'), 1, rng.random((512, 512)))
    fib = np.apply_along_axis(lambda r: np.convolve(r, np.ones(9) / 9, 'same'), 0, rng.random((512, 512)))
    v = 0.94 + 0.06 * n + 0.07 * (sm - 0.5) + 0.1 * (fib - 0.5)
    v = np.clip(v, 0, 1)
    px = np.ones((512, 512, 4), dtype=np.float32)
    px[..., 0] = v
    px[..., 1] = v * 0.985
    px[..., 2] = v * 0.95
    img.pixels.foreach_set(px.ravel())
    img.pack()
    o = GPO('kagit_fx', 10.0, boil=0.0)
    m = bpy.data.materials.new('kagit_tex')
    bpy.data.materials.create_gpencil_data(m)
    g = m.grease_pencil
    g.show_stroke = False
    g.show_fill = True
    g.fill_style = 'TEXTURE'
    g.fill_image = img
    g.texture_scale = (3.0, 3.0)
    o.gp.materials.append(m)
    L = o.gp.layers.new('doku')
    L.use_lights = False
    L.blend_mode = 'MULTIPLY'
    L.opacity = float(OPT['paperk'])          # GP multiply beklenenden koyu: opaklıkla yumuşat
    d = L.frames.new(0).drawing
    d.add_strokes([4])
    for i, (x, y) in enumerate([(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]):
        d.strokes[0].points[i].position = (x, y, 0)
        d.strokes[0].points[i].radius = 0.001
    d.strokes[0].cyclic = True
    o.L['doku'] = (L, d)
    o.ob.hide_render = not int(OPT['paper'])
    S['kagit_fx'] = o
    f = GPO('karar', 11.0, boil=0.0)
    sk = Sk(1)
    sk.fill(rrect(-0.5, -0.5, 0.5, 0.5, 0), '#000000', wk=0)
    f.layer('siyah', sk)
    S['karar'] = f


# ============================================================================ ışık (isik=1)
# Tümü dünya uzayında ve gerçek video zamanı tr'nin sürekli fonksiyonu: kamera kesmelerinde pencere/huzme tutarlı,
# kareler arası yeniden rastgele üretim yok (tohumlar build'de sabit), huzme/toz/cel nokta sayıları sabit.
# Yumuşaklık bulanıklık FX'i yerine üst üste binen saydam geometriyle (llvmpipe'ta FX pahalı: ~0.4 sn/FX/kare);
# FX yalnız yakın planlarda: arka plan alan derinliği (BLUR) ve CU_PIRIL'de ekran/halka parlaması (GLOW).
WARM = '#ffd08a'
WIN_C = (2.05, 2.5)                     # pencere camı merkezi (dünya)
LIGHT = {}
LIGHT_OBJS = []
# huzmeler: (başlangıç x, y [pencere camında], yarıçap başta, uçta, uzunluk, alfa, faz, açı sapması)
BEAMS = [(1.30, 3.40, 0.16, 0.55, 7.6, 0.55, 0.0, 0.035), (1.65, 1.90, 0.26, 0.85, 8.4, 0.70, 1.3, 0.0),
         (2.25, 3.05, 0.12, 0.38, 7.0, 0.45, 2.1, -0.02), (2.55, 1.30, 0.22, 0.70, 8.0, 0.65, 3.7, -0.04),
         (2.90, 2.70, 0.09, 0.28, 6.4, 0.40, 4.4, 0.012), (1.20, 1.00, 0.10, 0.32, 6.0, 0.45, 5.2, 0.055)]
BEAM_RINGS = (1.0, 0.72, 0.46, 0.24)    # eş eksenli darbeler: yumuşak kenar
NB = 24                                 # darbe başına sabit nokta sayısı
NDUST = 70


def beam_state(tr):
    """Her huzme için (başlangıç, yön, uzunluk, r0, r1, güç); tr'nin yavaş ve sürekli fonksiyonu."""
    base = atan2(-LDIR[1], -LDIR[0])
    out = []
    for (bx, by, r0, r1, L, a, ph, da) in BEAMS:
        ang = base + da + 0.01 * sin(2 * pi * tr / 13.0 + ph)
        st = a * (0.8 + 0.2 * sin(2 * pi * tr / 8.5 + ph))
        out.append((bx, by, cos(ang), sin(ang), L, r0, r1, st))
    return out


def beam_prof(u):
    u = np.clip(u, 0.0, 1.0)
    return np.clip(u / 0.08, 0, 1) ** 1.5 * (1 - u) ** 1.2


def beam_field(x, y, bs):
    v = np.zeros_like(x)
    for (bx, by, dx, dy, L, r0, r1, st) in bs:
        px, py = x - bx, y - by
        u = (px * dx + py * dy) / L
        d = np.abs(-px * dy + py * dx)
        r = r0 + (r1 - r0) * np.clip(u, 0, 1)
        v += st * beam_prof(u) * np.exp(-(d / (0.8 * r)) ** 2) * (u > 0)
    return np.clip(v * 1.6, 0, 1)


def soft_ell(sk, cx, cy, rx, ry, a, col='#2a1a10', n=10):
    for k in range(n):
        f = 1.0 - 0.7 * k / (n - 1)
        sk.fill(ell(cx, cy, rx * f, ry * f, n=56), col, fa=a / n, wk=0)


def soft_poly(sk, P, col, a, n=4, grow=0.12):
    P = A(P)
    c = P.mean(0)
    for k in range(n):
        f = 1.0 + grow * (1 - 2 * k / max(n - 1, 1))
        sk.fill(c + (P - c) * f, col, fa=a / n, wk=0)


def stroke_buf(o, lname, sizes, key, cyclic=False):
    L = o.layer(lname)
    d = o.L[lname][1]
    d.add_strokes(sizes)
    for nm, typ, dom in (('radius', 'FLOAT', 'POINT'), ('opacity', 'FLOAT', 'POINT'),
                         ('cyclic', 'BOOLEAN', 'CURVE'), ('material_index', 'INT', 'CURVE')):
        if nm not in d.attributes:
            d.attributes.new(nm, typ, dom)
    d.attributes['material_index'].data.foreach_set('value', [o.mi(key)] * len(sizes))
    d.attributes['cyclic'].data.foreach_set('value', [cyclic] * len(sizes))
    return L, d


def build_light():
    for o in OBJS:                                   # en üste konan cel katmanları (kollar)
        cfg = CELO.get(o.ob.name)
        if cfg and cfg[0] is None and 'cel' not in OPT['isikx']:
            o.make_cel()
    # 1) pencere halesi + zemin lekesi + huzmeler (duvar ile karakterler arasında, ADD karışım)
    o = GPO('isik_huzme', -4.5, boil=0.0)
    sk = Sk(501, step=0.05, amp=0.0)
    soft_ell(sk, WIN_C[0], WIN_C[1] - 0.1, 2.3, 2.9, 0.22, col=WARM, n=10)
    L = o.layer('hale', sk)
    L.blend_mode = 'ADD'
    sk = Sk(502, step=0.05, amp=0.0)

    def F(x, y):            # pencere camı -> zemin (eğik izdüşüm: ışık sol-aşağı ve kameraya doğru)
        return (x - 2.75 - 0.62 * (y - 0.75), -4.62 - 0.34 * (y - 0.75))
    for (x0, x1, y0, y1) in ((1.05, 2.0, 0.75, 2.45), (2.1, 3.05, 0.75, 2.45), (1.05, 2.0, 2.55, 4.25), (2.1, 3.05, 2.55, 4.25)):
        soft_poly(sk, [F(x0, y0), F(x1, y0), F(x1, y1), F(x0, y1)], '#ffdc9c', 0.5, n=4, grow=0.08)
    L = o.layer('leke', sk)
    L.blend_mode = 'ADD'
    sk = Sk(508, step=0.05, amp=0.0)          # INSERT (masa üstü, yukarıdan): pencereden düşen yumuşak sıcak leke
    soft_ell(sk, X_INS + 1.6, 1.4, 3.2, 4.2, 0.3, col=WARM, n=8)
    L = o.layer('ins_isik', sk)
    L.blend_mode = 'ADD'
    stroke_buf(o, 'huzme', [NB] * (len(BEAMS) * len(BEAM_RINGS)), (WARM, None, 1.0, 'huzme'))
    o.L['huzme'][0].blend_mode = 'ADD'
    LIGHT['huzme'] = o
    # 2) toz: sabit sayıda tek noktalı darbe, huzmelerin içinde görünür, yavaş Lissajous salınım (sarma/sıçrama yok)
    t = GPO('isik_toz', -4.4, boil=0.0)
    stroke_buf(t, 'toz', [1] * NDUST, ('#fff1cf', None, 1.0, 'toz'))
    t.L['toz'][0].blend_mode = 'ADD'
    rng = np.random.default_rng(4711)
    bs = beam_state(0.0)
    P = []
    for k in range(NDUST):
        bx, by, dx, dy, Lb, r0, r1, st = bs[k % len(bs)]
        u = rng.uniform(0.05, 0.7)
        off = rng.uniform(-0.8, 0.8) * (r0 + (r1 - r0) * u)
        P.append((bx + dx * u * Lb - dy * off, by + dy * u * Lb + dx * off))
    LIGHT['dust'] = dict(P=np.array(P), A=rng.uniform(0.05, 0.2, (NDUST, 2)), W=rng.uniform(0.1, 0.3, (NDUST, 3)),
                         PH=rng.uniform(0, 2 * pi, (NDUST, 3)), R=rng.uniform(0.011, 0.022, NDUST),
                         OP=rng.uniform(0.5, 1.0, NDUST))
    LIGHT['toz'] = t
    # 3) temas gölgeleri (yumuşak: üst üste saydam elipsler)
    g = GPO('isik_temas', -4.6, boil=0.0)
    sk = Sk(503, step=0.05, amp=0.0)
    soft_ell(sk, 1.3, -4.95, 3.9, 0.42, 0.3)
    for lx in (-1.95, 4.43, -1.51):
        soft_ell(sk, lx, -4.96, 0.34, 0.09, 0.5)
    g.layer('masa', sk)
    sk = Sk(504, step=0.05, amp=0.0)
    soft_ell(sk, 0.0, -4.9, 0.85, 0.15, 0.55)
    g.layer('nad', sk)
    sk = Sk(505, step=0.05, amp=0.0)
    soft_ell(sk, 0.0, -2.68, 0.55, 0.09, 0.35)       # Can'ın ayakları
    g.layer('can', sk)
    LIGHT['temas'] = g
    g2 = GPO('isik_temas2', 0.3, boil=0.0)          # masa üstü (masa 0.0 ile Pırıl 0.4 arası)
    sk = Sk(506, step=0.02, amp=0.0)
    soft_ell(sk, 0.03, 0.03, 0.82, 0.14, 0.5)
    g2.layer('piril', sk)
    sk = Sk(507, step=0.02, amp=0.0)                # Can'ın kolları masada
    soft_ell(sk, 0.0, 0.0, 0.3, 0.07, 0.25)
    g2.layer('kol_a', sk)
    g2.layer('kol_b', sk)
    LIGHT['temas2'] = g2
    # 4) Pırıl parlaması: ADD karışımlı geometri haleleri (halka: build_piril 'halka_hale', ekran: rig_piril 'yuz_hale').
    #    GLOW FX Workbench'te çalışıyor ama samples=2'de hayalet kopyalar veriyor, 8'de ~0.4 sn/kare -> kullanılmadı.
    # 5) alan derinliği: yakın planlarda arka plan bulanık
    fx = S['bg'].ob.shader_effects.new('alan_derinligi', 'FX_BLUR')
    fx.size = (0.0, 0.0)
    LIGHT['dof'] = fx
    for ob in OBJS:
        for f in ob.ob.shader_effects:
            f.samples = int(OPT['fxs'])
    # 6) vinyet + sıcak derecelendirme: ekrana kilitli MULTIPLY doku
    n = 256
    yy, xx = np.mgrid[0:n, 0:n] / (n - 1.0)
    r = np.sqrt(((xx - 0.5) / 0.5) ** 2 + ((yy - 0.5) / 0.5) ** 2)
    v = np.clip((r - 0.7) / 0.75, 0, 1)
    v = v * v * (3 - 2 * v)
    px = np.ones((n, n, 4), dtype=np.float32)
    edge = np.array([0.66, 0.53, 0.46])
    warm = np.array([1.0, 0.985, 0.95])
    for c in range(3):
        px[..., c] = warm[c] * (1 - v) + edge[c] * v
    img = bpy.data.images.new('vinyet', n, n)
    img.pixels.foreach_set(px.ravel())
    img.pack()
    vo = GPO('isik_vinyet', 10.5, boil=0.0)
    m = bpy.data.materials.new('vinyet_tex')
    bpy.data.materials.create_gpencil_data(m)
    gm = m.grease_pencil
    gm.show_stroke = False
    gm.show_fill = True
    gm.fill_style = 'TEXTURE'
    gm.fill_image = img
    gm.texture_clamp = True
    gm.texture_offset = (-0.5, -0.5)          # birim kare = tam doku (ölçüldü)
    gm.mix_factor = 0.0
    vo.gp.materials.append(m)
    L = vo.gp.layers.new('vin')
    L.use_lights = False
    L.blend_mode = 'MULTIPLY'
    d = L.frames.new(0).drawing
    d.add_strokes([4])
    for k, (x, y) in enumerate([(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]):
        d.strokes[0].points[k].position = (x, y, 0)
        d.strokes[0].points[k].radius = 0.001
    d.strokes[0].cyclic = True
    vo.L['vin'] = (L, d)
    LIGHT['vin'] = vo
    LIGHT_OBJS.extend([o, t, g, g2, vo])


def apply_light(tr, t, i, cx, cy, s):
    cam = SHOTS[i][2]
    # cel gölge / kenar ışığı silüetleri (rig sonrası katman dönüşümlerinden)
    for o in OBJS:
        o.cel_update()
    # huzmeler
    o = LIGHT['huzme']
    d = o.L['huzme'][1]
    bs = beam_state(tr)
    u = np.linspace(0, 1, NB)
    nr = len(BEAM_RINGS)
    pos = np.zeros((len(bs) * nr * NB, 3), dtype=np.float32)
    rad = np.zeros(len(bs) * nr * NB, dtype=np.float32)
    opa = np.zeros(len(bs) * nr * NB, dtype=np.float32)
    k = 0
    for (bx, by, dx, dy, L, r0, r1, st) in bs:
        for rf in BEAM_RINGS:
            sl = slice(k * NB, (k + 1) * NB)
            pos[sl, 0] = bx + dx * u * L
            pos[sl, 1] = by + dy * u * L
            rad[sl] = rf * (r0 + (r1 - r0) * u)
            opa[sl] = st / nr * beam_prof(u)
            k += 1
    d.attributes['position'].data.foreach_set('vector', pos.ravel())
    d.attributes['radius'].data.foreach_set('value', rad)
    d.attributes['opacity'].data.foreach_set('value', opa)
    d.tag_positions_changed()
    o.L['hale'][0].opacity = 0.85 + 0.15 * sin(2 * pi * tr / 11.0)
    # toz
    D = LIGHT['dust']
    w, ph = D['W'], D['PH']
    x = D['P'][:, 0] + D['A'][:, 0] * np.sin(w[:, 0] * tr + ph[:, 0])
    y = D['P'][:, 1] + D['A'][:, 1] * np.sin(w[:, 1] * tr + ph[:, 1]) - 0.004 * tr
    tw = 0.55 + 0.45 * np.sin(w[:, 2] * 1.7 * tr + ph[:, 2])
    op = D['OP'] * tw * beam_field(x, y, bs)
    dt = LIGHT['toz'].L['toz'][1]
    p3 = np.zeros((NDUST, 3), dtype=np.float32)
    p3[:, 0], p3[:, 1] = x, y
    dt.attributes['position'].data.foreach_set('vector', p3.ravel())
    dt.attributes['radius'].data.foreach_set('value', D['R'].astype(np.float32))
    dt.attributes['opacity'].data.foreach_set('value', np.clip(op, 0, 1).astype(np.float32))
    dt.tag_positions_changed()
    # temas gölgeleri karakterleri izler
    g = LIGHT['temas']
    nb = S['nad_body'].L['bacak'][0]
    g.put('nad', X(nb.translation[0], 0.0), hide=nb.hide or S['nad_body'].ob.hide_render)
    cb = S['can_body'].L['bacak'][0]
    g.put('can', X(cb.translation[0], 0.0), hide=cb.hide or S['can_body'].ob.hide_render)
    g2 = LIGHT['temas2']
    pg = S['piril'].L['govde'][0]
    g2.put('piril', X(pg.translation[0], pg.translation[1], 0.0, pg.scale[0]))
    ca = S['can_arms']
    for sd in ('a', 'b'):       # ön kol masaya değiyorsa altında hafif gölge
        Lf = ca.L['on_' + sd][0]
        a = Lf.rotation[2]
        wx, wy = Lf.translation[0] + 0.5 * sin(a), Lf.translation[1] - 0.5 * cos(a)
        near = clamp(1 - abs(wy - (-1.5)) / 0.25, 0, 1) * (0 if ca.ob.hide_render else 1)
        g2.put('kol_' + sd, X(wx, wy - 0.12), hide=near < 0.02)
        g2.L['kol_' + sd][0].opacity = near
    # alan derinliği: yalnız yakın planlar; bulanıklık ~3 px (ekran). GP FX piksel parametresi ortho kamerada
    # 1000 birim = 1 dünya birimi (ölçüldü), yani ekran pikseli -> px * s / h * 1000
    dof = LIGHT['dof']
    on = cam.startswith('CU')
    dof.show_render = on
    bpx = 3.0 if on else 0.0
    dof.size = (bpx * s / OPT['h'] * 1000.0, bpx * s / OPT['h'] * 1000.0)
    # vinyet (ekrana kilitli; yakın planda daha güçlü)
    vo = LIGHT['vin']
    asp = OPT['w'] / OPT['h']
    vo.put('vin', X(cx, cy, 0.0, 1.0), sx=s * asp * 1.002, sy=s * 1.002)
    vo.L['vin'][0].opacity = {'WIDE': 0.6, 'WIDE_END': 0.6, 'TWO_NP': 0.8, 'INSERT': 0.8}.get(cam, 1.0)
    xo = OPT['isikx']          # hata ayıklama/hız: devre dışı bırakılacak öğeler (cel,glow,dof,vin,huzme,toz,temas)
    if xo:
        if 'glow' in xo:
            S['piril'].hide('halka_hale')
            S['piril'].hide('yuz_hale')
        if 'dof' in xo:
            dof.show_render = False
        for k, nm in (('vin', 'vin'), ('huzme', 'huzme'), ('toz', 'toz'), ('temas', 'temas'), ('temas', 'temas2')):
            if k in xo:
                LIGHT[nm].ob.hide_render = True
    for ob in LIGHT_OBJS:
        ob.th.thickness_factor = 1.0
        ob.nz.factor = 0.0
        ob.nz.factor_thickness = 0.0


def build():
    global COL
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ISIK[0] = bool(int(OPT['isik']))
    sc = bpy.context.scene
    COL = sc.collection
    sc.render.engine = OPT['engine']
    sc.render.resolution_x = int(OPT['w'])
    sc.render.resolution_y = int(OPT['h'])
    sc.render.resolution_percentage = 100
    sc.render.fps = FPS
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.image_settings.quality = int(OPT['q'])
    sc.render.film_transparent = False
    if sc.render.engine == 'BLENDER_WORKBENCH':
        sc.display.render_aa = OPT['aa']
        sh = sc.display.shading
        sh.light = 'FLAT'
        sh.show_cavity = False
        sh.show_object_outline = False
        sh.show_shadows = False
    else:
        sc.eevee.taa_render_samples = 8
    w = bpy.data.worlds.new('W')
    sc.world = w
    w.color = (0.9, 0.85, 0.75)
    cam = bpy.data.cameras.new('cam')
    cam.type = 'ORTHO'
    cam.ortho_scale = 12.8
    cam.clip_start = 0.1
    cam.clip_end = 5000
    co = bpy.data.objects.new('cam', cam)
    COL.objects.link(co)
    co.location = (0, 0, 2000)
    sc.camera = co
    S['cam'] = co
    build_bg()
    build_table()
    build_can()
    build_nadide()
    build_piril()
    build_insert()
    build_fx()
    if ISIK[0]:
        build_light()
    sc.frame_set(1)
    return sc


# ============================================================================ ağız / yüz çizimleri (dinamik)
def mouth_sk(o, open_, smile, wdt, lip=None, tongue_out=0.0, seed=0, thin=False):
    sk = Sk(1000 + seed, step=0.012, amp=0.003)
    hw = wdt / 2
    xs = np.linspace(-hw, hw, 21)
    u = xs / hw
    up = smile * 0.22 * wdt * (u ** 2) - smile * 0.05 * wdt
    if open_ < 0.06:
        P = np.stack([xs, up - (0.012 if not thin else 0) * (1 - u ** 2)], 1)
        sk.line(P, W * (0.85 if not thin else 0.7), taper=(0.12, 0.12))
        if smile > 0.3 and not thin:
            for sx in (-1, 1):
                sk.line([(sx * (hw + 0.005), up[-1] + 0.02), (sx * (hw + 0.035), up[-1] - 0.02)], W * 0.5, taper=(0.1, 0.5))
    else:
        depth = (0.05 + 0.5 * open_) * wdt
        top = np.stack([xs, up + 0.01 * open_], 1)
        bot = np.stack([xs[::-1], (up - depth * (1 - u ** 2) ** 0.8)[::-1]], 1)
        P = np.vstack([top, bot])
        sk.fill(P, '#6a1f1c', wk=0)
        if open_ > 0.28:
            tP = np.vstack([np.stack([xs * 0.8, up * 0.95 + 0.005], 1),
                            np.stack([xs[::-1] * 0.8, (up - min(0.045, depth * 0.3) * (1 - u ** 2) ** 0.5)[::-1] * 0.95], 1)])
            sk.fill(tP, '#ffffff', wk=0)
        if open_ > 0.2:
            sk.fill(ell(0, float(np.min(bot[:, 1])) + depth * 0.25, hw * 0.5, depth * 0.28), '#e0707a', wk=0)
        sk.line(P, W * 0.85, closed=True, wk=0)
    return sk


def piril_face_sk(expr, gx, gy, blink, mouth, wink=0.0, hop=0.0, eyes_on=1.0, smile_k=1.0):
    sk = Sk(2000, step=0.012, amp=0.0)
    ex, ey = 0.19, 1.2 + hop
    ox, oy = 0.055 * gx, 0.045 * gy
    w = 0.02
    if eyes_on > 0.01:
        for sx in (-1, 1):
            cx, cy = sx * ex + ox, ey + oy
            closed = blink if not (wink > 0 and sx < 0) else max(blink, wink)
            if closed > 0.7:
                sk.glow(xf(bez((-0.07, 0.0), (0.0, -0.035), (0.07, 0.0), n=14), cx, cy - 0.01), w)
                continue
            k = 1 - closed
            if expr == 'neutral':
                sk.glow(xf(rrect(-0.04, -0.075 * k, 0.04, 0.075 * k, 0.035 * k + 0.004), cx, cy), w * 0.9, closed=True)
                sk.fill(xf(rrect(-0.04, -0.075 * k, 0.04, 0.075 * k, 0.035 * k + 0.004), cx, cy), CYAN, wk=0)
            elif expr in ('happy', 'smug'):
                arc = ell(0, -0.02, 0.075, 0.075 * max(k, 0.25), 0.1, pi - 0.1, n=18)
                sk.glow(xf(arc, cx, cy), w * 1.1)
                if expr == 'smug':
                    sk.glow(xf([(-0.08, 0.1 - sx * 0.015), (0.08, 0.1 + sx * 0.015)], cx, cy), w * 0.8)
            elif expr == 'innocent':
                sk.glow(ell(cx, cy, 0.08, 0.085 * k, n=28), w * 0.9, closed=True)
                sk.fill(ell(cx + 0.01, cy + 0.02 * k, 0.045, 0.05 * k, n=20), CYAN, wk=0)
                sk.fill(ell(cx - 0.015, cy + 0.04 * k, 0.015, 0.015, n=10), '#121722', wk=0)
            elif expr == 'proud':
                half = np.vstack([[(-0.08, 0.0), (0.08, 0.0)], ell(0, 0.0, 0.08, 0.075 * k, 0, -pi, n=18)[::-1][::-1]])
                half = np.vstack([ell(0, 0.0, 0.08, 0.07 * k, -pi, 0, n=18)])
                sk.fill(xf(half, cx, cy), CYAN, wk=0)
                sk.glow(xf([(-0.095, 0.012), (0.095, 0.012)], cx, cy), w * 1.1)
    # ağız
    mx0, my0, hw = 0.0, 0.94, 0.13 * (1.15 if expr in ('proud', 'smug') else 1.0)
    xs = np.linspace(-hw, hw, 17)
    u = xs / hw
    sm = {'neutral': 0.0, 'happy': 0.8, 'smug': 0.75, 'innocent': 0.45, 'proud': 1.0}[expr] * smile_k
    tilt = 0.025 * u if expr == 'smug' else 0.0
    up = my0 + sm * 0.05 * (u ** 2) - sm * 0.02 + tilt
    if mouth < 0.06:
        sk.glow(np.stack([xs, up], 1), w)
    else:
        depth = 0.02 + 0.11 * mouth
        top = np.stack([xs, up], 1)
        bot = np.stack([xs[::-1], (up - depth * (1 - u ** 2) ** 0.7)[::-1]], 1)
        P = np.vstack([top, bot])
        sk.fill(P, CYAN, fa=0.45, wk=0)
        sk.glow(P, w, closed=True)
    return sk


def icon_sk(kind, k):
    sk = Sk(3000, step=0.012, amp=0.0)
    if kind == 'circle':
        r = 0.16 * (0.6 + 0.4 * k)
        sk.glow(ell(0, 1.21, r, r, n=48), 0.022, closed=True, gk=k)
    elif kind == 'line':
        L = 0.2 * k
        sk.glow([(-L, 1.2), (L, 1.2)], 0.024, gk=k)
    return sk


# ============================================================================ rig uygulama
def ik2(S, Tg, L1, L2, out):
    sx, sy = S
    dx, dy = Tg[0] - sx, Tg[1] - sy
    d = sqrt(dx * dx + dy * dy)
    d = clamp(d, abs(L1 - L2) + 1e-3, L1 + L2 - 1e-3)
    base = atan2(dy, dx)
    a = math.acos(clamp((L1 * L1 + d * d - L2 * L2) / (2 * L1 * d), -1, 1))
    best = None
    for sg in (1, -1):
        ph = base + sg * a
        E = (sx + L1 * cos(ph), sy + L1 * sin(ph))
        score = out * (E[0] - sx) - 0.6 * (E[1] - sy)
        if best is None or score > best[0]:
            best = (score, ph, E)
    _, ph1, E = best
    ph2 = atan2(Tg[1] - E[1], Tg[0] - E[0])
    W_ = (E[0] + L2 * cos(ph2), E[1] + L2 * sin(ph2))
    return ph1 + pi / 2, E, ph2 + pi / 2, W_


def put_arm(o, side, S_, tgt, L1, L2, out, hand, hand_a=None, s=1.0):
    a1, E, a2, Wr = ik2(S_, tgt, L1 * s, L2 * s, out)
    o.put('ust_' + side, X(S_[0], S_[1], a1, s))
    o.put('on_' + side, X(E[0], E[1], a2, s))
    ha = a2 if hand_a is None else hand_a
    hx = X(Wr[0], Wr[1], ha, s)
    for kind in ('fist', 'open', 'point'):
        o.put('el_%s_%s' % (side, kind), hx, hide=(kind != ('fist' if hand == 'pen' else hand)))
    return hx


def dirang(dx, dy):
    """-y yönünde çizilmiş parçanın (dx,dy) yönüne bakması için açı."""
    return atan2(dy, dx) + pi / 2


def rig_head(o, head, P, eye_dx, eye_y, brow_y, mouth_y, nose_y, mouth_w, mseed, char):
    tr = P['turn']
    feat = head.ch(tr * 0.1, 0)
    o.put('bas', head)
    o.put('yanak', head.ch(tr * 0.07, 0))
    o.put('burun', head.ch(tr * 0.13, 0))
    o.put('sac_on', head.ch(tr * 0.04, 0))
    o.put('sac_arka', head)
    gx, gy = P['gaze']
    for side, sx in (('a', -1), ('b', 1)):
        ex = sx * eye_dx * (1 - 0.12 * tr * sx)
        eye = feat.ch(ex, eye_y)
        o.put('goz_' + side, eye)
        g = 0.068 if char == 'can' else 0.045
        o.put('iris_' + side, eye.ch(gx * g, gy * g * 0.9))
        lid = max(P['blink'], P['lid_' + side])
        o.put('kapak_' + side, eye.ch(0, 0.2 if char == 'can' else 0.13), sy=max(lid, 0.001), hide=lid < 0.02)
        br = P['brow_' + side]
        o.put('kas_' + side, feat.ch(ex * 1.02, brow_y + 0.08 * br[0], sx * -br[1]))
    o.put('agiz', feat.ch(tr * 0.04, mouth_y))
    o.write('agiz', mouth_sk(o, P['mouth'], P['smile'], mouth_w, seed=mseed, thin=P.get('thin', False)))


def can_pose(t, i, u):
    P = dict(vis=True, x=CX, y=-1.75, lean=0.0, shrug=0.0, ha=0.0, hdy=0.0, turn=0.0, gaze=(0.0, -0.7), blink=0.0,
             lid_a=0.0, lid_b=0.0, brow_a=(0.0, 0.0), brow_b=(0.0, 0.0), mouth=0.0, smile=0.4, tongue=0.0,
             armA=(CX - 0.42, -1.48), handA='fist', handA_a=None, armB=(CX + 0.3, -1.42), handB='pen', handB_a=None,
             pen='hand', pen_xy=(CX + 0.75, -1.72, 1.2), sheet=1)
    P['blink'] = blink_val(11, t)
    br = 0.012 * sin(2 * pi * t / 3.1)
    P['breath'] = br
    if i == 0:          # WIDE: Nadide'yi gösterir, sonra kâğıda bakar
        tc = WT(0, 'çiziyorum')
        pt = ramp(t, T(0, 0.04), T(0, 0.16)) * (1 - ramp(t, tc + 0.15, tc + 0.6))
        P['armA'] = lerp(P['armA'], (CX - 1.38, 0.3 + 0.03 * sin(t * 5)), pt)
        P['handA'] = 'point' if pt > 0.35 else 'fist'
        P['handA_a'] = dirang(-1, 0.22) if pt > 0.35 else None
        P['gaze'] = track(t, [(0, (-1.0, 0.25)), (tc - 0.1, (0.2, -0.9), 0.25)])
        P['turn'] = track(t, [(0, -0.45), (tc - 0.1, 0.0, 0.4)])
        P['brow_a'] = P['brow_b'] = (0.6, 0.0)
        P['smile'] = 0.75
        P['ha'] = 0.05 * pt
        P['sheet'] = 0
    elif i == 3:        # CU_CAN: dil dişte, hızlı daire, "Çabuk söyle"de başını kaldırır
        tq = WT(3, 'Çabuk')
        up = ramp(t, tq - 0.25, tq + 0.05)
        om = 2 * pi * 2.3 * t
        circ = 1 - ramp(t, tq - 0.2, tq + 0.1)
        P['armB'] = (CX + 0.32 + 0.11 * cos(om) * circ, -1.4 + 0.05 * sin(om) * circ + 0.12 * up)
        P['gaze'] = lerp((0.1, -1.0), (0.75, 0.55), up)
        P['brow_a'] = lerp((-0.5, -0.35), (0.7, 0.25), up)
        P['brow_b'] = lerp((-0.5, -0.35), (0.7, 0.25), up)
        P['hdy'] = -0.05 + 0.1 * up
        P['ha'] = 0.07 * (1 - up) - 0.07 * up
        P['turn'] = 0.25 * up
        P['tongue'] = 1 - up
        P['smile'] = 0.1
        P['sheet'] = 1
    elif i == 7:        # CU_CAN: avuçlar yukarı, omuz silker, "Pırıl"da sağı gösterir
        tp = WT(7, 'Pırıl')
        tb = WT(7, 'Ben')
        tu = WT(7, 'uyguladım')
        pointw = ramp(t, tp - 0.15, tp + 0.1) * (1 - ramp(t, tb - 0.1, tb + 0.2))
        palms = ramp(t, T(7, 0.0), T(7, 0.08))
        shr = 0.35 * ramp(t, T(7, 0.0), T(7, 0.1)) + 0.65 * ramp(t, tu - 0.1, tu + 0.25)
        shr += 0.12 * max(0, sin(2 * pi * (t - T(7, 0)) / 0.9)) * (1 - pointw)
        P['shrug'] = clamp(shr, 0, 1.1)
        P['armA'] = lerp((CX - 0.42, -1.48), (CX - 0.98, -0.62 + 0.15 * P['shrug']), palms)
        P['handA'] = 'open'
        P['handA_a'] = dirang(-1, 0.55)
        ob = (CX + 0.98, -0.62 + 0.15 * P['shrug'])
        P['armB'] = lerp(lerp((CX + 0.42, -1.48), ob, palms), (CX + 1.45, 0.15), pointw)
        P['handB'] = 'point' if pointw > 0.4 else 'open'
        P['handB_a'] = dirang(1, 0.2) if pointw > 0.4 else dirang(1, 0.55)
        P['turn'] = 0.75 * pointw
        P['gaze'] = lerp((0.0, 0.0), (1.0, 0.15), pointw)
        P['brow_a'] = P['brow_b'] = (0.55, 0.45)
        P['smile'] = 0.15
        P['ha'] = -0.06 * pointw + 0.03 * sin(t * 4)
        P['pen'] = 'table'
        P['pen_xy'] = (CX + 0.62, -1.75, 1.25)
        P['sheet'] = -1
    elif i == 9:        # WIDE_END: çökük omuz, kalemi usulca bırakır, ağzı açık
        x = -1.65
        P['x'] = x
        P['shrug'] = -0.45
        P['lean'] = 0.0
        P['hdy'] = -0.07
        P['ha'] = -0.05
        P['turn'] = 0.35
        P['gaze'] = (0.85, 0.1)
        P['brow_a'] = P['brow_b'] = (0.4, 0.5)
        P['mouth'] = 0.42 + 0.03 * sin(t * 3)
        P['smile'] = -0.3
        dn = ramp(t, T(9, 0.08), T(9, 0.45))
        P['armB'] = lerp((x + 0.55, -0.75), (x + 0.45, -1.47), dn)
        rel = ramp(t, T(9, 0.45), T(9, 0.55))
        P['handB'] = 'pen' if rel < 0.5 else 'open'
        P['handB_a'] = None if rel < 0.5 else dirang(0.3, -1)
        P['armA'] = (x - 0.35, -1.5)
        P['pen'] = 'hand' if rel < 0.5 else 'table'
        P['pen_xy'] = (x + 0.42, -1.72, 1.35)
        P['sheet'] = -1
    else:
        P['sheet'] = 1 if i < 5 else -1
        if i >= 5:
            P['pen'] = 'table'
            P['handB'] = 'open'
            P['armB'] = (CX + 0.42, -1.48)
            P['vis'] = (i != 6)
        P['gaze'] = (0.1, -0.85)
    return P


def rig_can(P, talk, env, t):
    body, arms = S['can_body'], S['can_arms']
    vis = P['vis']
    body.ob.hide_render = arms.ob.hide_render = not vis
    tp = S['tbl_paper']
    st = P['sheet']
    for k in (0, 1, 3):
        tp.put('kagit%d' % k, X(P['x'] + 0.22, -1.56), hide=not (st >= 0 and k == (0 if st == 0 else 3 if st == 1 else 1)))
    if not vis:
        tp.hide('kalem', True)
        return
    m = P['mouth']
    if talk > 0 or env > 0:
        m = max(m, talk)
    P['mouth'] = m
    hip = X(P['x'], P['y'], P['lean'])
    body.put('bacak', X(P['x'], P['y'] - 0.6))
    body.put('govde', hip, sy=1 + P['breath'])
    body.put('kapuson', hip.ch(0, 0.0 + 0.05 * P['shrug']))
    neck = hip.ch(0, 1.5 - 0.1 * P['shrug'])
    body.put('boyun', neck)
    head = neck.ch(0, 0.19 + P['hdy'], P['ha'] + 0.035 * env * wob(t, 3, 5.0) + 0.02 * talk)
    rig_head(body, head, P, 0.28, 0.98, 1.3, 0.47, 0.0, 0.4, 1, 'can')
    tq = P['tongue'] * (1 - clamp(m * 4, 0, 1))
    mouthX = head.ch(P['turn'] * 0.14, 0.47)
    body.put('dil', mouthX.ch(0.17, -0.035, -0.4), hide=tq < 0.3)
    yS = 1.4 + 0.18 * P['shrug']
    sA = hip.pt(-0.56, yS)
    sB = hip.pt(0.56, yS)
    put_arm(arms, 'a', sA, P['armA'], 0.62, 0.55, -1, P['handA'], P['handA_a'])
    hb = put_arm(arms, 'b', sB, P['armB'], 0.62, 0.55, 1, P['handB'], P['handB_a'])
    if P['pen'] == 'hand':
        arms.put('kalem', hb.ch(0.0, -0.3, -0.45))
        tp.hide('kalem', True)
    else:
        arms.hide('kalem', True)
        px, py, pa = P['pen_xy']
        tp.put('kalem', X(px, py, pa, 0.75))


def nad_pose(t, i, u):
    NX = 0.55 if i in (6, 9) else -3.7 if i in (7, 8) else -2.45
    P = dict(x=NX, y=-2.0, lean=0.0, ha=0.0, turn=0.0, gaze=(0.8, -0.1), blink=blink_val(23, t), lid_a=0.15, lid_b=0.15,
             brow_a=(0.1, 0.0), brow_b=(0.1, 0.0), mouth=0.0, smile=0.5, thin=False, glint=0.0,
             armA=(NX - 0.05, -1.45), handA='fist', handA_a=dirang(0.3, -1), armB=(NX + 0.12, -1.5), handB='open',
             handB_a=dirang(-0.6, -1), paper=None)
    P['breath'] = 0.01 * sin(2 * pi * t / 3.6 + 1)
    if i == 1:          # CU_NADIDE
        tg = WT(1, 'Gözlüğü')
        tu = WT(1, 'unutma')
        P['ha'] = -0.09 * ramp(t, T(1, 0.0), T(1, 0.2))
        P['brow_b'] = (0.75, -0.15)
        P['brow_a'] = (0.05, 0.05)
        P['gaze'] = track(t, [(0, (0.9, -0.05)), (T(1, 0.42), (0.0, 0.0), 0.3)])
        P['turn'] = track(t, [(0, 0.25), (T(1, 0.42), 0.0, 0.4)])
        P['smile'] = 0.65
        P['touch'] = ramp(t, tg - 0.35, tg) * (1 - ramp(t, tu + 0.25, tu + 0.7))
        P['glint'] = win(t, tg + 0.05, tg + 0.55, 0.12)
    elif i == 6 or i == 7 or i == 8:  # TWO_NP: kâğıdı iki eliyle tutar
        td = WT(6, 'Dolmaya')
        mv = ramp(t, td - 0.2, td + 0.25) if i == 6 else 1.0
        P['paper'] = (lerp(NX + 0.98, NX + 1.42, mv), lerp(0.82, 0.62, mv), lerp(0.06, -0.14, mv), 1.0, 1.0)
        P['two'] = True
        P['ha'] = lerp(-0.12, -0.05, mv)
        P['brow_a'] = (0.8, -0.1)
        P['brow_b'] = (0.05, 0.1)
        P['gaze'] = track(t, [(0, (0.6, -0.6)), (T(6, 0.45), (1.0, -0.5), 0.25)])
        P['turn'] = 0.3
        P['smile'] = 0.0
        P['thin'] = True
        P['lid_a'] = P['lid_b'] = 0.3
    elif i == 9:        # WIDE_END: kâğıt yüzünün yanında, %70'ten sonra Can'a çevirir
        tt = ramp(t, T(9, 0.68), T(9, 0.84))
        P['paper'] = (lerp(NX - 1.12, NX - 1.4, tt), lerp(1.35, 1.15, tt), lerp(0.04, 0.2, tt), lerp(1.0, 0.45, tt), 1.0)
        P['brow_b'] = (0.8, -0.1)
        P['brow_a'] = (0.0, 0.05)
        P['gaze'] = lerp((0.0, 0.0), (-1.0, -0.4), tt)
        P['turn'] = -0.35 * tt
        P['ha'] = 0.04 * tt
        P['smile'] = -0.05
        P['thin'] = True
        P['lid_a'] = P['lid_b'] = 0.3
        P['armB'] = (NX + 0.88, -0.6)
        P['handB'] = 'fist'
        P['handB_a'] = dirang(-0.8, -0.2)
    return P


def rig_nad(P, talk, env, t):
    body, arms, pp = S['nad_body'], S['nad_arms'], S['nad_paper']
    m = max(P['mouth'], talk * (0.65 if P['thin'] else 1.0))
    P['mouth'] = m
    hip = X(P['x'], P['y'], P['lean'])
    body.put('bacak', hip)
    body.put('govde', hip, sy=1 + P['breath'])
    neck = hip.ch(0, 2.2)
    body.put('boyun', hip)
    head = neck.ch(0, 0.24, P['ha'] + 0.03 * env * wob(t, 7, 4.0) + 0.015 * talk)
    rig_head(body, head, P, 0.27, 0.95, 1.24, 0.43, 0.0, 0.34, 2, 'nad')
    feat = head.ch(P['turn'] * 0.1, 0)
    body.put('gozluk', feat)
    gl = P['glint']
    body.put('parilti', feat.ch(0.45, 1.12, t * 2.0, 0.3 + 0.9 * gl), hide=gl < 0.03)
    sA = hip.pt(-0.56, 2.15)
    sB = hip.pt(0.56, 2.15)
    if P['paper']:
        px, py, pa, psx, psy = P['paper']
        PX = X(px, py, pa)
        pp.ob.hide_render = False
        pp.put('kagit', PX, sx=psx, sy=psy)
        if P.get('two'):      # TWO_NP: iki el kenarlarda
            ta = PX.pt(-0.47 * psx, -0.52)
            tb = PX.pt(0.47 * psx, -0.5)
            put_arm(arms, 'a', sA, (ta[0] - 0.05, ta[1] - 0.12), 0.74, 0.62, -1, 'fist', pa + pi * 0.85)
            put_arm(arms, 'b', sB, (tb[0] + 0.06, tb[1] - 0.12), 0.74, 0.62, 1, 'fist', pa - pi * 0.85)
            return
        ta = PX.pt(0.35 * psx, -0.62)
        put_arm(arms, 'a', sA, (ta[0] + 0.03, ta[1] - 0.12), 0.74, 0.62, -1, 'fist', pa + 0.2)
        put_arm(arms, 'b', sB, P['armB'], 0.74, 0.62, 1, P['handB'], P['handB_a'])
        return
    pp.ob.hide_render = True
    tch = P.get('touch', 0.0)
    put_arm(arms, 'a', sA, P['armA'], 0.74, 0.62, -1, P['handA'], P['handA_a'])
    if tch > 0:
        gt = feat.pt(0.36, 0.62)
        tgt = lerp(P['armB'], (gt[0] + 0.12, gt[1] - 0.2), tch)
        put_arm(arms, 'b', sB, tgt, 0.74, 0.62, 1, 'point' if tch > 0.4 else 'open',
                lerp(P['handB_a'], dirang(-0.55, 1.0), tch))
    else:
        put_arm(arms, 'b', sB, P['armB'], 0.74, 0.62, 1, P['handB'], P['handB_a'])


def piril_pose(t, i, u):
    P = dict(expr='neutral', gaze=(0.0, 0.0), blink=blink_val(37, t), mouth=0.0, wink=0.0, hop=0.0, icon=None, icon_k=0.0,
             ring=0.0, scale=1.0, eyes_on=1.0, smile_k=1.0)
    if i == 2:
        tb = WT(2, 'büyük')
        td = WT(2, 'daire')
        P['expr'] = 'happy'
        P['gaze'] = track(t, [(0, (-0.8, 0.6)), (td, (0.0, 0.0), 0.25)])
        k = win(t, tb - 0.05, tb + 0.75, 0.12)
        P['icon'], P['icon_k'] = 'circle', k
        P['eyes_on'] = 1 - k
    elif i == 4:
        P['expr'] = 'smug'
        tc = WT(4, 'Çizgi')
        hops = (WT(4, 'Üstüne'), WT(4, 'İki'), tc)
        P['hop'] = sum(0.05 * max(0, sin(pi * (t - h) / 0.28)) if 0 <= t - h <= 0.28 else 0 for h in hops)
        P['gaze'] = track(t, [(0, (-0.8, 0.5)), (tc - 0.1, (0.0, 0.0), 0.25)])
        k = win(t, tc - 0.05, tc + 0.8, 0.12)
        P['icon'], P['icon_k'] = 'line', k
        P['eyes_on'] = 1 - k
    elif i in (5, 6, 7):
        P['expr'] = 'innocent'
        P['gaze'] = (-0.3, 0.8)
        P['smile_k'] = 0.8
    elif i == 8:
        P['expr'] = 'proud'
        td = WT(8, 'Dolma')
        tg = WT(8, 'Gibi')
        tb = WT(8, 'Babaanne')
        P['wink'] = win(t, tg - 0.05, tg + 0.4, 0.08)
        P['ring'] = ramp(t, td - 0.2, td + 0.5)
        P['scale'] = 1 + 0.05 * ramp(t, tb, tb + 0.6)
        P['smile_k'] = 1.2
    elif i == 9:
        P['expr'] = 'proud'
        P['ring'] = 1.0
        P['gaze'] = (0.0, 0.0)
    return P


def rig_piril(P, talk, t):
    o = S['piril']
    sc = P['scale'] * (1 + 0.006 * sin(2 * pi * t / 2.7))
    base = X(PIR_X, PIR_Y, 0.0, P['scale'])
    for nm in ('govde', 'yuz', 'ikon', 'halka') + (('halka_hale',) if 'halka_hale' in o.L else ()):
        o.put(nm, base, sy=sc / P['scale'] * (1 + 0.012 * talk))
    fsk = piril_face_sk(P['expr'], P['gaze'][0], P['gaze'][1], P['blink'], max(P['mouth'], talk), P['wink'],
                        P['hop'], P['eyes_on'], P['smile_k'])
    o.write('yuz', fsk)
    isk = None
    if P['icon'] and P['icon_k'] > 0.01:
        isk = icon_sk(P['icon'], P['icon_k'])
        o.write('ikon', isk)
        o.hide('ikon', False)
    else:
        o.hide('ikon', True)
    if 'yuz_hale' in o.L:      # isik=1: ekran parlaması — parlak camgöbeği çizgilerin geniş, ADD karışımlı kopyaları
        hs = Sk(84)
        for sk_ in (fsk, isk):
            for (Pp, R, O, key, cl) in (sk_.S if sk_ else ()):
                if key[0] == CYAN and O.max() > 0.5:
                    hs.S.append((Pp, R * 4.5, O * 0.16, key, cl))
                    hs.S.append((Pp, R * 2.4, O * 0.2, key, cl))
        o.write('yuz_hale', hs)
        o.put('yuz_hale', base, sy=sc / P['scale'] * (1 + 0.012 * talk))
    col = rgba(mixhex(CYAN, ORANGE_RING, P['ring']))
    S['ring_now'] = P['ring']
    for m in S.get('ringmats', []):
        m.grease_pencil.color = col


def rig_insert(t, i):
    p, h = S['ins_paper'], S['ins_hand']
    vis = (i == 5)
    p.ob.hide_render = h.ob.hide_render = S['ins_bg'].ob.hide_render = not vis
    if not vis:
        return
    tp = WT(5, 'portren')
    turn = ramp(t, T(5, 0.36), T(5, 0.72))
    scl = 1.0 + 0.05 * ramp(t, tp - 0.05, tp + 0.3)
    PX = X(X_INS - 0.08 * (1 - turn), 0.05 - 0.22 * (1 - turn), lerp(-0.14, 0.0, turn), 0.9 * scl)
    p.put('kagit', PX)
    sc0 = 2.5 / 2.5 * 1.15
    end = PX.pt(0.3 * sc0, -0.47 * sc0 - 0.0354 * 0.02)          # ağız çizgisinin sağ ucu
    drop = (X_INS + 0.38, -1.36)
    PEN_END = -1.78
    lift = ramp(t, T(5, 0.05), T(5, 0.22))
    grab = ramp(t, T(5, 0.25), T(5, 0.36))
    grip = PX.pt(1.08, -0.55)
    jit = (0.014 * sin(t * 47), 0.011 * sin(t * 61 + 1)) if grab > 0.95 else (0.0, 0.0)
    if lift < 0.97:            # kalemi tutan el: çizgiyi bitirir, kalemi sağ alt köşeye götürür
        ha = lerp(dirang(-0.45, 0.9), dirang(-0.75, 0.65), lift)
        tip = lerp(end, drop, lift)
        pen_rel = 0.3
        Xh = X(0, 0, ha)
        v = Xh.pt(0.0, -0.62)
        Wr = (tip[0] - v[0], tip[1] - v[1] + 0.08 * sin(pi * lift))
        hx = X(Wr[0], Wr[1], ha)
        tipw = hx.pt(0.0, -0.62)
        h.put('kalem', X(tipw[0], tipw[1], lerp(ha + pen_rel - 2 * pi, PEN_END, lift)))
        kind = 'fist'
    else:                      # bırakılan kalem masada; el kâğıdın sağ kenarını tutup kameraya çevirir
        Xh = X(0, 0, dirang(-0.75, 0.65))
        tip_rel = Xh.ch(0.0, -0.62, -0.5)
        h.put('kalem', X(drop[0], drop[1], PEN_END))
        ha = lerp(dirang(-0.75, 0.65), dirang(-0.9, 0.35) + PX.a, grab) + 0.035 * sin(t * 53) * grab
        away = lerp((X_INS + 1.9, -2.2), grip, grab)
        Xh = X(0, 0, ha)
        v = Xh.pt(0.0, -0.32)
        Wr = (away[0] - v[0] + jit[0], away[1] - v[1] + jit[1])
        hx = X(Wr[0], Wr[1], ha)
        kind = 'open' if grab < 0.6 else 'fist'
    h.put('kol', X(hx.x, hx.y, hx.a + pi))
    for k in ('fist', 'open'):
        h.put('el_' + k, hx, hide=(k != kind))


# ---------------------------------------------------------------------------- kamera
CAMS = {
    'WIDE': (0.02, -0.2, 12.8), 'WIDE_END': (0.1, -0.2, 12.8),
    'CU_NADIDE': (-2.35, 1.25, 4.5), 'CU_PIRIL': (PIR_X, -0.42, 3.5), 'CU_CAN': (CX + 0.05, 0.38, 4.9),
    'INSERT': (X_INS, 0.2, 5.3), 'TWO_NP': (1.45, 0.5, 7.2),
}


def camera(i, u, t):
    name = SHOTS[i][2]
    cx, cy, s = CAMS[name]
    if name.startswith('CU'):
        s *= 1 - 0.025 * u
        cy += 0.03 * u
    if name == 'CU_PIRIL' and i == 8:
        s = 3.1 * (1 - 0.02 * u)
        cy = -0.5
    co = S['cam']
    co.location = (cx, cy, 2000)
    co.data.ortho_scale = s
    return cx, cy, s


def apply(tr):
    t, i = warp(tr)
    s0, s1 = SHOTS[i][0], SHOTS[i][1]
    u = (t - s0) / max(s1 - s0, 1e-6)
    t_real = t
    if i == len(SHOTS) - 1:
        t = min(t, T(i, 0.86))          # son çekim: herkes donar
    # konuşma
    talk = {'can': 0.0, 'nadide': 0.0, 'piril': 0.0}
    env = {'can': 0.0, 'nadide': 0.0, 'piril': 0.0}
    for k, (a0, a1, cam, spk, text, a, b) in enumerate(SHOTS):
        if spk:
            env[spk] = max(env[spk], win(t, a, b, 0.12))
            if a <= t <= b and RETIME is None:
                talk[spk] = speech_open(text, a, b, t)
    if RETIME is not None:
        sh = RETIME['shots'][i]
        spk = SHOTS[i][3]
        m = RETIME['mouth'].get(str(i)) or []
        if spk and m and sh['na'] <= tr <= sh['nb'] + 0.1:
            k = int(round((tr - sh['na']) * FPS))
            talk[spk] = float(m[min(max(k, 0), len(m) - 1)])
    rig_can(can_pose(t, i, u), talk['can'], env['can'], t)
    rig_nad(nad_pose(t, i, u), talk['nadide'], env['nadide'], t)
    rig_piril(piril_pose(t, i, u), talk['piril'], t)
    rig_insert(t, i)
    cx, cy, s = camera(i, u, t)
    # kâğıt dokusu ekrana kilitli, kararma
    fx = S['kagit_fx']
    fx.put('doku', X(cx, cy, 0.0, s * 1.2))
    fade = ramp(t_real, T(i, 0.88), T(i, 0.975)) if i == len(SHOTS) - 1 else 0.0
    kr = S['karar']
    kr.ob.hide_render = fade <= 0.001
    kr.put('siyah', X(cx, cy, 0.0, s * 1.2))
    kr.L['siyah'][0].opacity = fade
    # çizgi kalınlığı (yakın planda kısmen telafi) + boil (3 karede bir)
    kk = (s / 12.8) ** 0.55
    S['kk'] = kk
    fi = int(round(tr * FPS))
    for o in OBJS:
        o.th.thickness_factor = kk
        o.nz.factor = float(OPT['nzf']) * o.boil * float(OPT['boil'])
        o.nz.factor_thickness = float(OPT['nzt']) * o.boil * float(OPT['boil'])
        o.nz.noise_scale = float(OPT['nzs'])
        o.nz.seed = o.seed0 + fi // 3
    if ISIK[0]:
        apply_light(tr, t, i, cx, cy, s)
    return t, i


# ============================================================================ çalıştırma
def render_to(sc, tr, path_):
    apply(tr)
    sc.render.filepath = path_
    bpy.ops.render.render(write_still=True)


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    pos = [a for a in argv if '=' not in a]
    for kv in [a for a in argv if '=' in a]:
        k, v = kv.split('=', 1)
        if k in OPT:
            OPT[k] = type(OPT[k])(v) if not isinstance(OPT[k], str) else v
        else:
            print('bilinmeyen seçenek:', k)
    load_timeline(OPT['timeline'])
    global RETIME, NFRAMES
    if OPT['retime'] and not os.path.exists(OPT['retime']):
        print('UYARI: retime yok:', OPT['retime'], '-> timeline süreleri', flush=True)
        OPT['retime'] = ''
    if OPT['retime']:
        rt = json.load(open(OPT['retime'], encoding='utf-8'))
        if len(rt.get('shots', [])) != len(SHOTS):
            print('UYARI: retime çekim sayısı (%d) timeline (%d) ile uyuşmuyor -> yok sayıldı' % (len(rt.get('shots', [])), len(SHOTS)))
        else:
            if os.path.getmtime(OPT['retime']) + 60 < os.path.getmtime(OPT['timeline']):
                print('UYARI: retime.json timeline.json\'dan eski (önceki bölümden kalmış olabilir)')
            RETIME = rt
            NFRAMES = int(rt['nframes'])
    mode = pos[0]
    sc = build()
    t0 = time.time()
    if mode == 'still':
        out = pos[2]
        os.makedirs(out, exist_ok=True)
        sc.render.image_settings.file_format = 'PNG'
        for ts in pos[1].split(','):
            render_to(sc, float(ts), os.path.join(out, 'still_%s.png' % ts))
            print('STILL', ts, round(time.time() - t0, 2), flush=True)
    elif mode == 'shots':
        out = pos[1]
        os.makedirs(out, exist_ok=True)
        fr = float(OPT['frac'])
        for k, s in enumerate(SHOTS):
            if RETIME is not None:
                sh = RETIME['shots'][k]
                tr = sh['n0'] + fr * (sh['n1'] - sh['n0'])
            else:
                tr = s[0] + fr * (s[1] - s[0])
            sc.render.image_settings.file_format = 'PNG'
            render_to(sc, tr, os.path.join(out, 'shot_%02d.png' % (k + 1)))
            print('SHOT', k + 1, s[2], round(tr, 2), round(time.time() - t0, 2), flush=True)
    elif mode == 'frames':
        f0, f1 = int(pos[1]), int(pos[2])
        out = pos[3]
        os.makedirs(out, exist_ok=True)
        if f1 > NFRAMES - 1:
            print('son kare %d -> %d (toplam %d kare)' % (f1, NFRAMES - 1, NFRAMES), flush=True)
            f1 = NFRAMES - 1
        n = 0
        for f in range(f0, f1 + 1):
            p = os.path.join(out, 'f_%05d.jpg' % f)
            if os.path.exists(p) and os.path.getsize(p) > 1000:
                continue
            tmp = os.path.join(out, 'tmp_%05d.jpg' % f)
            render_to(sc, f / FPS, tmp)
            os.replace(tmp, p)
            n += 1
            if f % 15 == 0:
                print('F', f, round(time.time() - t0, 1), flush=True)
        print('KARE', n, 'kare başı %.2f sn' % ((time.time() - t0) / max(n, 1)), flush=True)
    print('DONE', round(time.time() - t0, 1), flush=True)


main()
