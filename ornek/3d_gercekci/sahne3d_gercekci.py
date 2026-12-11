# ÖRNEK MOTOR (video-studyosu skill'i) — stilize-gerçekçi 3D: Blender bpy 5.0, Cycles CPU + OIDN. Örnek içerik: "Pırıl" dizisi, "Loş Dediysek".
# Tümü prosedürel (geometri + PBR düğüm malzemeleri); hiçbir şey indirilmez. Kendi projen için kopyala, karakter/mekân/ışık/kamera/poz
# bölümlerini yeniden yaz (kılavuz: skill kökü/referans/blender_3d.md). <betiğin üst klasörü>/girdi/ altında model varsa içe aktarılır.
#   <bpy-env>/bin/python <bu betik> -- still <t1,t2,..> <dir>   [seçenekler]   (t_SSS.SS.jpg; t = gerçek video saniyesi)
#   <bpy-env>/bin/python <bu betik> -- frames <a> <b> <dir>     (f_%05d.jpg, 0-indeksli, t=kare/30; var olanı atlar)
#   <bpy-env>/bin/python <bu betik> -- shots <dir> [frac=0.55]   (her çekimden 1 kare: sNN_KAMERA.jpg)
#   <bpy-env>/bin/python <bu betik> -- prof <t> <dir>           (aynı kare 3 kez: apply / render süresi)
# Seçenekler (anahtar=değer; varsayılanlar aşağıda OPT'ta): retime=<retime.json> timeline=<betiğin yanındaki timeline.json> w=720 h=1280
#   samples=8 adapt=0.03 bounces=3 sub=2 denoise=1 vol=1 dof=1 bloom=1 vig=1 grain=0.006 exp=0 q=92 ext=_x engine=CYCLES|BLENDER_EEVEE ...
# Yapı: timeline + retime warp, hece tahminli ağız, track()/win() jest zamanları,
#   iki kemikli analitik IK kol (burada kol = her karede yeniden örülen pürüzsüz tüp), kök > omurga > baş hiyerarşisi.
# Animasyon t'nin fonksiyonudur (apply(t); render_frame iki kez çağırır: aynı t → aynı kare); rastgelelik ve Cycles tohumu sabit (titreme yok).
import bpy, bmesh, math, sys, os, random, json, time, glob
from math import radians as rad, sin, cos, pi
from mathutils import Vector, Matrix, Euler, Quaternion
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FPS = 30
OPT = dict(engine='CYCLES', w=720, h=1280, samples=8, retime='', timeline=os.path.join(HERE, 'timeline.json'),
           q=92, frac=0.55, vol=1, dof=1, bloom=1, vig=1, grain=0.006, denoise=1, adapt=0.03, bounces=3, sub=2,
           ext='', fmt='JPEG', ee_samples=16, sssm='BURLEY', dbg='', dnq='BALANCED', dnp='FAST', persist=1, exp=0.0, clampi=6.0, volstep=1.0)

# ============================================================================ timeline / zaman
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
    """Gerçek video zamanı -> özgün çizelge (konuşma bölümü ses süresine esner)."""
    if RETIME is None:
        return tr, shot_index(tr)
    shots = RETIME['shots']
    for i, sh in enumerate(shots):
        if tr < sh['n1'] or i == len(shots) - 1:
            s0, s1, cam, spk, text, a, b = SHOTS[i]
            n0, na, nb, n1 = sh['n0'], sh['na'], sh['nb'], sh['n1']
            if not spk:
                ta = s0 + (tr - n0) * (s1 - s0) / max(n1 - n0, 1e-6)
            elif tr < na:
                ta = s0 + (tr - n0) * (a - s0) / max(na - n0, 1e-6)
            elif tr < nb:
                ta = a + (tr - na) * (b - a) / max(nb - na, 1e-6)
            else:
                ta = b + (tr - nb) * (s1 - b) / max(n1 - nb, 1e-6)
            return min(max(ta, s0), s1 - 1e-4), i


def clamp(x, a, b):
    return a if x < a else b if x > b else x


def sstep(x):
    x = clamp(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def isstep(x):
    """sstep'in integrali (sürekli hızlanan dönüş açısı için)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return x - 0.5
    return x ** 3 - 0.5 * x ** 4


def win(t, a, b, e=0.2):
    return sstep((t - a) / e) * (1 - sstep((t - b) / e))


def lerp(a, b, w):
    return a + (b - a) * w


def track(t, keys, ease=0.35):
    """keys: (t_k, değer[, geçiş]); t_k'dan itibaren yumuşakça hedefe."""
    v = keys[0][1]
    for k in keys[1:]:
        tk, vk = k[0], k[1]
        e = k[2] if len(k) > 2 else ease
        w = sstep((t - tk) / e)
        if w <= 0:
            break
        v = v.lerp(vk, w) if isinstance(v, Vector) else v + (vk - v) * w
    return v


def wob(t, seed, f=1.0):
    """Sürekli, düzgün 'el kamerası' gürültüsü (sinüs toplamı), ~[-1,1]."""
    r = random.Random(seed)
    s = 0.0
    for k in range(3):
        fr = f * r.uniform(0.6, 1.6) * (1.7 ** k)
        s += sin(2 * pi * fr * t + r.uniform(0, 6.28)) / (1.6 ** k)
    return s / 1.8


def V(*a):
    return Vector(a)


def Rz(a):
    return Matrix.Rotation(a, 3, 'Z')


# ---- konuşma (hece tahmini; retime yoksa)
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
                return amp * (0.25 + 0.75 * sin(pi * u))
            return 0.05
        acc += wgt
    return 0.0


def T(i, f):
    s = SHOTS[i]
    return s[0] + f * (s[1] - s[0])


def SP(i, f):
    s = SHOTS[i]
    return s[5] + f * (s[6] - s[5])


def WT(i, word, f=0.0):
    """Çekim i repliğinde kelimenin başladığı an (hece ağırlıklarından)."""
    s = SHOTS[i]
    text = s[4] or ''
    low = _low(text)
    ci = low.find(_low(word))
    if ci < 0:
        return s[5]
    ce = ci + len(word)
    slots = speech_slots(text)
    tot = sum(x[3] for x in slots) or 1.0
    before = sum(x[3] for x in slots if x[0] < ci)
    inside = sum(x[3] for x in slots if ci <= x[0] < ce)
    return s[5] + (before + f * inside) / tot * (s[6] - s[5])


# ============================================================================ renk / malzeme
def lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hexrgb(h):
    h = h.lstrip('#')
    return tuple(lin(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4))


def mixc(a, b, w):
    w = clamp(w, 0.0, 1.0)
    return tuple(a[i] + (b[i] - a[i]) * w for i in range(3))


def kelvin(k):
    """Kelvin -> doğrusal RGB (yaklaşık, Tanner Helland), en parlak kanal 1."""
    t = k / 100.0
    if t <= 66:
        r = 255
        g = 99.4708025861 * math.log(t) - 161.1195681661
        b = 0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307
    else:
        r = 329.698727446 * (t - 60) ** -0.1332047592
        g = 288.1221695283 * (t - 60) ** -0.0755148492
        b = 255
    c = [lin(clamp(x, 0, 255) / 255) for x in (r, g, b)]
    m = max(c)
    return tuple(x / m for x in c)


MATS = {}
NODES = {}          # animasyonlu düğüm girişleri


class NB:
    """Küçük düğüm kurucu."""

    def __init__(s, m):
        s.m = m
        s.nt = m.node_tree
        s.nt.nodes.clear()
        s.out = s.nt.nodes.new('ShaderNodeOutputMaterial')

    def n(s, typ, **kw):
        node = s.nt.nodes.new(typ)
        for k, v in kw.items():
            if k.startswith('_'):
                setattr(node, k[1:], v)
            else:
                s.set(node.inputs[k.replace('__', ' ')], v)
        return node

    def set(s, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            s.nt.links.new(v, sock)
        elif isinstance(v, bpy.types.Node):
            s.nt.links.new(v.outputs[0], sock)
        else:
            if sock.type == 'RGBA' and isinstance(v, (tuple, list)) and len(v) == 3:
                v = (*v, 1.0)
            sock.default_value = v

    def link(s, a, b):
        s.nt.links.new(a, b)

    def math(s, op, a, b=0.0, clamp_=False):
        n = s.nt.nodes.new('ShaderNodeMath')
        n.operation = op
        n.use_clamp = clamp_
        s.set(n.inputs[0], a)
        s.set(n.inputs[1], b)
        return n.outputs[0]

    def vmath(s, op, a, b=None):
        n = s.nt.nodes.new('ShaderNodeVectorMath')
        n.operation = op
        s.set(n.inputs[0], a)
        if b is not None:
            s.set(n.inputs[1], b)
        return n.outputs['Value'] if op in ('LENGTH', 'DOT_PRODUCT', 'DISTANCE') else n.outputs['Vector']

    def mixc(s, fac, a, b, blend='MIX'):
        n = s.nt.nodes.new('ShaderNodeMix')
        n.data_type = 'RGBA'
        n.blend_type = blend
        s.set(n.inputs[0], fac)
        s.set(n.inputs[6], a)
        s.set(n.inputs[7], b)
        return n.outputs[2]

    def ramp(s, fac, stops, interp='LINEAR'):
        r = s.nt.nodes.new('ShaderNodeValToRGB')
        cr = r.color_ramp
        cr.interpolation = interp
        while len(cr.elements) < len(stops):
            cr.elements.new(0.5)
        for el, (p, c) in zip(cr.elements, stops):
            el.position = p
            el.color = (*c, 1.0) if len(c) == 3 else c
        s.set(r.inputs[0], fac)
        return r.outputs[0]

    def coord(s, kind='Object', scale=1.0):
        tc = s.nt.nodes.new('ShaderNodeTexCoord')
        out = tc.outputs[kind]
        if scale != 1.0:
            mp = s.n('ShaderNodeMapping')
            s.link(out, mp.inputs['Vector'])
            mp.inputs['Scale'].default_value = (scale,) * 3 if isinstance(scale, (int, float)) else scale
            out = mp.outputs[0]
        return out

    def noise(s, vec, scale, detail=2.0, rough=0.5, dist=0.0):
        n = s.n('ShaderNodeTexNoise', Scale=scale, Detail=detail, Roughness=rough, Distortion=dist)
        s.link(vec, n.inputs['Vector'])
        return n

    def bump(s, h, strength=0.2, dist=0.002, normal=None):
        b = s.n('ShaderNodeBump', Strength=strength, Distance=dist)
        s.set(b.inputs['Height'], h)
        if normal is not None:
            s.set(b.inputs['Normal'], normal)
        return b.outputs['Normal']

    def principled(s, base, rough=0.5, **kw):
        p = s.n('ShaderNodeBsdfPrincipled')
        s.set(p.inputs['Base Color'], base)
        s.set(p.inputs['Roughness'], rough)
        names = {'metal': 'Metallic', 'sss': 'Subsurface Weight', 'sss_r': 'Subsurface Radius', 'sss_s': 'Subsurface Scale',
                 'spec': 'Specular IOR Level', 'aniso': 'Anisotropic', 'aniso_rot': 'Anisotropic Rotation', 'coat': 'Coat Weight',
                 'coat_r': 'Coat Roughness', 'sheen': 'Sheen Weight', 'sheen_r': 'Sheen Roughness', 'sheen_t': 'Sheen Tint',
                 'normal': 'Normal', 'coat_n': 'Coat Normal', 'emit': 'Emission Color', 'emit_s': 'Emission Strength',
                 'alpha': 'Alpha', 'trans': 'Transmission Weight', 'ior': 'IOR', 'tangent': 'Tangent'}
        for k, v in kw.items():
            s.set(p.inputs[names[k]], v)
        if 'sss' in kw:
            p.subsurface_method = OPT['sssm']
        return p

    def done(s, shader, volume=None):
        if shader is not None:
            s.link(shader if isinstance(shader, bpy.types.NodeSocket) else shader.outputs[0], s.out.inputs['Surface'])
        if volume is not None:
            s.link(volume if isinstance(volume, bpy.types.NodeSocket) else volume.outputs[0], s.out.inputs['Volume'])
        return s.m


def newmat(name):
    m = bpy.data.materials.new(name)
    MATS[name] = m
    return m


def mat_simple(name, hexc, rough=0.5, **kw):
    if name in MATS:
        return MATS[name]
    nb = NB(newmat(name))
    col = hexrgb(hexc) if isinstance(hexc, str) else hexc
    nb.m.diffuse_color = (*col, 1)
    return nb.done(nb.principled(col, rough, **kw))


def mat_skin(name, hexc, face=False, R=0.1):
    nb = NB(newmat(name))
    col = hexrgb(hexc)
    co = nb.coord('Object')
    pores = nb.noise(co, 900.0, 2.0, 0.6)
    blot = nb.noise(co, 40.0, 3.0, 0.5)
    base = nb.mixc(0.12, col, mixc(col, hexrgb('#c8786a'), 0.6), 'MIX')
    base = nb.mixc(nb.math('MULTIPLY', blot.outputs['Fac'], 0.25), base, mixc(col, hexrgb('#b86a5c'), 0.35))
    if face:      # yanak allığı + burun ucu (nesne uzayı: baş merkezi)
        acc = None
        for p, k in (((0.55 * R, 0.62 * R, -0.28 * R), 1.0), ((-0.55 * R, 0.62 * R, -0.28 * R), 1.0), ((0, 1.02 * R, -0.12 * R), 0.6)):
            d = nb.vmath('DISTANCE', co, p)
            w = nb.math('MULTIPLY', nb.math('SUBTRACT', 1.0, nb.math('DIVIDE', d, 0.32 * R), True), k)
            acc = w if acc is None else nb.math('MAXIMUM', acc, w)
        base = nb.mixc(nb.math('MULTIPLY', acc, 0.55), base, hexrgb('#d9645a'))
    p = nb.principled(base, 0.48, sss=0.22, sss_r=(1.0, 0.32, 0.18), sss_s=0.006, spec=0.45,
                      normal=nb.bump(pores.outputs['Fac'], 0.06, 0.0004), coat=0.06, coat_r=0.35)
    nb.m.diffuse_color = (*col, 1)
    return nb.done(p)


def mat_eye(name, iris_hex, re):
    """Göz küresi: nesne uzayında (+Y ön) iris/göz bebeği/limbal halka + kornea parlaklığı (coat)."""
    nb = NB(newmat(name))
    co = nb.coord('Object')
    sep = nb.n('ShaderNodeSeparateXYZ')
    nb.link(co, sep.inputs[0])
    rr = nb.math('SQRT', nb.math('ADD', nb.math('MULTIPLY', sep.outputs['X'], sep.outputs['X']),
                                 nb.math('MULTIPLY', sep.outputs['Z'], sep.outputs['Z'])))
    d = nb.math('DIVIDE', rr, re)
    front = nb.math('GREATER_THAN', sep.outputs['Y'], 0.0)
    d = nb.math('ADD', d, nb.math('MULTIPLY', nb.math('SUBTRACT', 1.0, front), 2.0))
    iris = hexrgb(iris_hex)
    streak = nb.noise(nb.coord('Object', (60.0 / re * 0.02, 4.0, 60.0 / re * 0.02)), 1.0, 3.0, 0.6)
    ir = nb.mixc(nb.math('MULTIPLY', streak.outputs['Fac'], 0.8), mixc(iris, (0, 0, 0), 0.45), mixc(iris, (1, 1, 1), 0.25))
    col = nb.ramp(d, [(0.0, (0.004, 0.004, 0.005)), (0.19, (0.004, 0.004, 0.005)), (0.215, (1, 1, 1)),
                      (0.40, (1, 1, 1)), (0.44, (0.05, 0.04, 0.04)), (0.47, (0.82, 0.80, 0.78)), (0.9, (0.78, 0.72, 0.70))])
    irism = nb.math('MULTIPLY', nb.math('GREATER_THAN', d, 0.2), nb.math('LESS_THAN', d, 0.43))
    col = nb.mixc(irism, col, ir, 'MULTIPLY')
    p = nb.principled(col, 0.25, coat=1.0, coat_r=0.03, spec=0.5, sss=0.05, sss_r=(1, 0.4, 0.3), sss_s=0.002)
    return nb.done(p)


def mat_hair(name, hexc, hexc2, scale=300.0, curly=False):
    nb = NB(newmat(name))
    co = nb.coord('Object')
    w = nb.n('ShaderNodeTexWave', Scale=scale, Distortion=6.0 if curly else 2.5, Detail=3.0, _wave_type='BANDS',
             _bands_direction='Z' if not curly else 'DIAGONAL')
    nb.link(co, w.inputs['Vector'])
    n = nb.noise(co, 60.0, 3.0, 0.6)
    col = nb.mixc(w.outputs['Fac'], hexrgb(hexc2), hexrgb(hexc))
    col = nb.mixc(nb.math('MULTIPLY', n.outputs['Fac'], 0.5), col, hexrgb(hexc2))
    h = nb.math('ADD', w.outputs['Fac'], nb.math('MULTIPLY', n.outputs['Fac'], 0.5))
    p = nb.principled(col, 0.38, aniso=0.8, coat=0.25, coat_r=0.25, sheen=0.25, sheen_r=0.4,
                      normal=nb.bump(h, 0.22, 0.0006), spec=0.55)
    nb.m.diffuse_color = (*hexrgb(hexc), 1)
    return nb.done(p)


def mat_knit(name, hexc, coord='Object', s=1.0):
    """Örgü hırka: V-ilmek sütunları (sin dalga) + tüy (sheen)."""
    nb = NB(newmat(name))
    co = nb.coord(coord)
    sep = nb.n('ShaderNodeSeparateXYZ')
    nb.link(co, sep.inputs[0])
    if coord == 'UV':
        X, Z = sep.outputs['X'], sep.outputs['Y']
    else:
        X, Z = sep.outputs['X'], sep.outputs['Z']
    col_ = nb.math('ABSOLUTE', nb.math('SINE', nb.math('MULTIPLY', X, 700.0 * s)))
    chev = nb.math('SINE', nb.math('ADD', nb.math('MULTIPLY', Z, 900.0 * s), nb.math('MULTIPLY', col_, 3.0)))
    h = nb.math('MULTIPLY', nb.math('ADD', chev, 1.0), nb.math('POWER', col_, 0.5))
    fz = nb.noise(co, 300.0, 2.0, 0.6)
    base = hexrgb(hexc)
    colr = nb.mixc(nb.math('MULTIPLY', h, 0.25), mixc(base, (0, 0, 0), 0.35), base)
    colr = nb.mixc(nb.math('MULTIPLY', fz.outputs['Fac'], 0.3), colr, mixc(base, (1, 1, 1), 0.15))
    p = nb.principled(colr, 0.85, sheen=0.8, sheen_r=0.45, sheen_t=mixc(base, (1, 1, 1), 0.5),
                      normal=nb.bump(h, 0.55, 0.0015))
    nb.m.diffuse_color = (*base, 1)
    return nb.done(p)


def mat_cotton(name, hexc, coord='Object', rib=False):
    nb = NB(newmat(name))
    co = nb.coord(coord)
    n = nb.noise(co, 700.0, 2.0, 0.6)
    n2 = nb.noise(co, 25.0, 3.0, 0.5)
    base = hexrgb(hexc)
    h = n.outputs['Fac']
    if rib:
        w = nb.n('ShaderNodeTexWave', Scale=55.0, _wave_type='BANDS', _bands_direction='X')
        nb.link(co, w.inputs['Vector'])
        h = nb.math('ADD', h, w.outputs['Fac'])
    colr = nb.mixc(nb.math('MULTIPLY', n2.outputs['Fac'], 0.35), base, mixc(base, (0, 0, 0), 0.3))
    p = nb.principled(colr, 0.9, sheen=0.5, sheen_r=0.5, sheen_t=mixc(base, (1, 1, 1), 0.4), normal=nb.bump(h, 0.25, 0.001))
    nb.m.diffuse_color = (*base, 1)
    return nb.done(p)


def mat_denim(name, coord='Object'):
    nb = NB(newmat(name))
    co = nb.coord(coord)
    w = nb.n('ShaderNodeTexWave', Scale=260.0, _wave_type='BANDS', _bands_direction='DIAGONAL', Distortion=0.5)
    nb.link(co, w.inputs['Vector'])
    n = nb.noise(co, 18.0, 4.0, 0.6)
    base = hexrgb('#2c4a78')
    colr = nb.mixc(w.outputs['Fac'], mixc(base, (0, 0, 0), 0.25), mixc(base, (1, 1, 1), 0.12))
    colr = nb.mixc(nb.math('MULTIPLY', n.outputs['Fac'], 0.6), colr, hexrgb('#4d6c9c'))
    p = nb.principled(colr, 0.8, sheen=0.3, normal=nb.bump(w.outputs['Fac'], 0.25, 0.001))
    nb.m.diffuse_color = (*base, 1)
    return nb.done(p)


def mat_dots(name, coord='Object', spacing=0.034):
    """Mavi puantiyeli elbise (Voronoi beyaz noktalar)."""
    nb = NB(newmat(name))
    co = nb.coord(coord)
    vo = nb.n('ShaderNodeTexVoronoi', Scale=1.0 / spacing, Randomness=0.35)
    nb.link(co, vo.inputs['Vector'])
    dot = nb.math('LESS_THAN', vo.outputs['Distance'], 0.22)
    n = nb.noise(co, 700.0, 2.0, 0.6)
    base = hexrgb('#2f5f9a')
    colr = nb.mixc(dot, base, hexrgb('#f2efe6'))
    p = nb.principled(colr, 0.75, sheen=0.35, normal=nb.bump(n.outputs['Fac'], 0.15, 0.001))
    nb.m.diffuse_color = (*base, 1)
    return nb.done(p)


def mat_velvet(name, hexc):
    nb = NB(newmat(name))
    co = nb.coord('Object')
    n = nb.noise(co, 9.0, 2.0, 0.6, 1.5)
    n2 = nb.noise(co, 500.0, 2.0, 0.5)
    base = hexrgb(hexc)
    colr = nb.mixc(nb.math('MULTIPLY', n.outputs['Fac'], 0.6), mixc(base, (0, 0, 0), 0.25), base)
    p = nb.principled(colr, 0.75, sheen=1.0, sheen_r=0.35, sheen_t=mixc(base, (1, 0.8, 0.85), 0.6),
                      normal=nb.bump(n2.outputs['Fac'], 0.08, 0.001))
    nb.m.diffuse_color = (*base, 1)
    return nb.done(p)


def mat_wood(name, hexc1, hexc2, scale=1.0, planks=False, rough=0.35, coat=0.25):
    nb = NB(newmat(name))
    co = nb.coord('Object')
    c1, c2 = hexrgb(hexc1), hexrgb(hexc2)
    plank_col = None
    mortar = None
    if planks:
        br = nb.n('ShaderNodeTexBrick', Scale=1.0, Mortar__Size=0.0018, Brick__Width=1.2, Row__Height=0.14, _offset=0.37,
                  Color1=(0.8, 0.8, 0.8), Color2=(0.3, 0.3, 0.3), Mortar=(0, 0, 0), Bias=0.0)
        nb.link(co, br.inputs['Vector'])
        plank_col = br.outputs['Color']
        mortar = br.outputs['Fac']
    mp = nb.n('ShaderNodeMapping')
    nb.link(co, mp.inputs['Vector'])
    mp.inputs['Scale'].default_value = (1.2 * scale, 22.0 * scale, 22.0 * scale)
    if plank_col is not None:      # her tahta farklı damar konumu
        off = nb.vmath('MULTIPLY', plank_col, (7.0, 3.0, 5.0))
        mp2 = nb.vmath('ADD', mp.outputs[0], off)
    else:
        mp2 = mp.outputs[0]
    w = nb.n('ShaderNodeTexWave', Scale=2.0, Distortion=7.0, Detail=2.0, Detail__Scale=1.5, _wave_type='RINGS')
    nb.link(mp2, w.inputs['Vector'])
    n = nb.noise(mp2, 3.0, 3.0, 0.6)
    g = nb.math('ADD', nb.math('MULTIPLY', w.outputs['Fac'], 0.7), nb.math('MULTIPLY', n.outputs['Fac'], 0.3))
    colr = nb.ramp(g, [(0.25, c1), (0.75, c2)])
    if plank_col is not None:
        sep = nb.n('ShaderNodeSeparateColor')
        nb.link(plank_col, sep.inputs[0])
        colr = nb.mixc(nb.math('MULTIPLY', sep.outputs[0], 0.35), colr, mixc(c1, (0, 0, 0), 0.3))
        colr = nb.mixc(nb.math('SUBTRACT', 1.0, mortar), colr, (0.01, 0.006, 0.004))
    h = g
    if mortar is not None:
        h = nb.math('SUBTRACT', nb.math('MULTIPLY', g, 0.3), nb.math('MULTIPLY', nb.math('SUBTRACT', 1.0, mortar), 1.0))
    rr = nb.math('ADD', rough, nb.math('MULTIPLY', n.outputs['Fac'], 0.2))
    p = nb.principled(colr, rr, coat=coat, coat_r=0.12, normal=nb.bump(h, 0.25, 0.002))
    nb.m.diffuse_color = (*c1, 1)
    return nb.done(p)


def mat_wall(name, hexc):
    nb = NB(newmat(name))
    co = nb.coord('Object')
    n = nb.noise(co, 60.0, 2.0, 0.65)
    n2 = nb.noise(co, 3.0, 1.0, 0.5)
    base = hexrgb(hexc)
    # ince dikey duvar kâğıdı çizgisi (çok düşük kontrast)
    w = nb.n('ShaderNodeTexWave', Scale=14.0, _wave_type='BANDS', _bands_direction='X', Distortion=0.0)
    nb.link(co, w.inputs['Vector'])
    stripe = nb.math('GREATER_THAN', w.outputs['Fac'], 0.82)
    colr = nb.mixc(nb.math('MULTIPLY', stripe, 0.10), base, mixc(base, hexrgb('#b98a5a'), 0.5))
    colr = nb.mixc(nb.math('MULTIPLY', n2.outputs['Fac'], 0.25), colr, mixc(base, (0, 0, 0), 0.15))
    p = nb.principled(colr, 0.88, normal=nb.bump(n.outputs['Fac'], 0.12, 0.002), spec=0.3)
    nb.m.diffuse_color = (*base, 1)
    return nb.done(p)


def mat_rug(name):
    nb = NB(newmat(name))
    co = nb.coord('Generated')
    sep = nb.n('ShaderNodeSeparateXYZ')
    nb.link(co, sep.inputs[0])
    ax = nb.math('ABSOLUTE', nb.math('SUBTRACT', sep.outputs['X'], 0.5))
    ay = nb.math('ABSOLUTE', nb.math('SUBTRACT', sep.outputs['Y'], 0.5))
    box = nb.math('MAXIMUM', ax, nb.math('MULTIPLY', ay, 1.0))
    border = nb.ramp(box, [(0.0, hexrgb('#7a2430')), (0.30, hexrgb('#7a2430')), (0.31, hexrgb('#e3d3b0')),
                           (0.36, hexrgb('#e3d3b0')), (0.365, hexrgb('#1f2e4a')), (0.44, hexrgb('#1f2e4a')),
                           (0.445, hexrgb('#e3d3b0')), (0.47, hexrgb('#e3d3b0')), (0.475, hexrgb('#6a1e28'))], 'CONSTANT')
    oc = nb.coord('Object')
    vo = nb.n('ShaderNodeTexVoronoi', Scale=7.0, Randomness=0.0, _distance='CHEBYCHEV')
    nb.link(oc, vo.inputs['Vector'])
    med = nb.ramp(vo.outputs['Distance'], [(0.0, hexrgb('#e3c27a')), (0.12, hexrgb('#e3c27a')), (0.13, hexrgb('#1f2e4a')),
                                            (0.22, hexrgb('#1f2e4a')), (0.23, hexrgb('#7a2430'))], 'CONSTANT')
    inner = nb.math('LESS_THAN', box, 0.30)
    colr = nb.mixc(inner, border, med)
    fz = nb.noise(oc, 400.0, 2.0, 0.7)
    blot = nb.noise(oc, 4.0, 1.0, 0.5)
    colr = nb.mixc(nb.math('MULTIPLY', blot.outputs['Fac'], 0.3), colr, (0.05, 0.03, 0.03))
    p = nb.principled(colr, 0.95, sheen=0.8, sheen_r=0.5, normal=nb.bump(fz.outputs['Fac'], 0.4, 0.002))
    nb.m.diffuse_color = (*hexrgb('#7a2430'), 1)
    return nb.done(p)


def mat_curtain(name, hexc):
    nb = NB(newmat(name))
    co = nb.coord('Object')
    n = nb.noise(co, 500.0, 2.0, 0.6)
    w = nb.n('ShaderNodeTexWave', Scale=90.0, _wave_type='BANDS', _bands_direction='Z')
    nb.link(co, w.inputs['Vector'])
    base = hexrgb(hexc)
    colr = nb.mixc(nb.math('MULTIPLY', w.outputs['Fac'], 0.15), base, mixc(base, (0, 0, 0), 0.4))
    p = nb.principled(colr, 0.85, sheen=0.6, sheen_r=0.4, normal=nb.bump(nb.math('ADD', n.outputs['Fac'], w.outputs['Fac']), 0.2, 0.001))
    tl = nb.n('ShaderNodeBsdfTranslucent', Color=mixc(base, (1, 0.9, 0.8), 0.2))
    ms = nb.n('ShaderNodeMixShader', Fac=0.3)
    nb.link(p.outputs[0], ms.inputs[1])
    nb.link(tl.outputs[0], ms.inputs[2])
    nb.m.diffuse_color = (*base, 1)
    return nb.done(ms)


def mat_emit(name, rgb, strength=1.0):
    nb = NB(newmat(name))
    e = nb.n('ShaderNodeEmission', Color=rgb, Strength=strength)
    NODES[name] = e
    nb.m.diffuse_color = (*rgb, 1)
    return nb.done(e)


def mat_shade(name, hexc):
    """Abajur kumaşı: dağınık + yarı saydam (translucent) + animasyonlu iç ışıma."""
    nb = NB(newmat(name))
    co = nb.coord('Object')
    w1 = nb.n('ShaderNodeTexWave', Scale=150.0, _wave_type='BANDS', _bands_direction='Z')
    nb.link(co, w1.inputs['Vector'])
    base = hexrgb(hexc)
    p = nb.principled(base, 0.9, sheen=0.4, normal=nb.bump(w1.outputs['Fac'], 0.15, 0.0005))
    tl = nb.n('ShaderNodeBsdfTranslucent', Color=base)
    ms = nb.n('ShaderNodeMixShader', Fac=0.5)
    nb.link(p.outputs[0], ms.inputs[1])
    nb.link(tl.outputs[0], ms.inputs[2])
    sep = nb.n('ShaderNodeSeparateXYZ')
    nb.link(co, sep.inputs[0])
    gl = nb.math('ADD', 0.6, nb.math('MULTIPLY', nb.math('ABSOLUTE', sep.outputs['Z']), 4.0))
    e = nb.n('ShaderNodeEmission', Color=kelvin(2300), Strength=0.0)
    em = nb.math('MULTIPLY', gl, 1.0)
    NODES[name] = e
    NODES[name + '_k'] = em.node
    nb.link(em, e.inputs['Strength'])
    add = nb.n('ShaderNodeAddShader')
    nb.link(ms.outputs[0], add.inputs[0])
    nb.link(e.outputs[0], add.inputs[1])
    nb.m.diffuse_color = (*base, 1)
    return nb.done(add)


def mat_lens(name):
    """İnce gözlük camı: Fresnel ağırlıklı yansıma + saydam (gölgeyi kesmez)."""
    nb = NB(newmat(name))
    fr = nb.n('ShaderNodeLayerWeight', Blend=0.25)
    tr = nb.n('ShaderNodeBsdfTransparent', Color=(0.97, 0.98, 0.97))
    gl = nb.n('ShaderNodeBsdfGlossy', Roughness=0.03, Color=(1, 1, 1))
    f = nb.math('ADD', 0.10, nb.math('MULTIPLY', fr.outputs['Fresnel'], 0.7), True)
    ms = nb.n('ShaderNodeMixShader')
    nb.link(f, ms.inputs[0])
    nb.link(tr.outputs[0], ms.inputs[1])
    nb.link(gl.outputs[0], ms.inputs[2])
    nb.m.diffuse_color = (0.8, 0.9, 0.9, 0.2)
    try:
        nb.m.surface_render_method = 'BLENDED'
    except Exception:
        pass
    return nb.done(ms)


def mat_metal_brushed(name, hexc, rough=0.32):
    nb = NB(newmat(name))
    co = nb.coord('Object')
    n = nb.noise(nb.coord('Object', (2000.0, 2000.0, 8.0)), 1.0, 2.0, 0.5)
    base = hexrgb(hexc)
    p = nb.principled(base, nb.math('ADD', rough, nb.math('MULTIPLY', n.outputs['Fac'], 0.12)), metal=1.0, aniso=0.75,
                      normal=nb.bump(n.outputs['Fac'], 0.05, 0.0005))
    nb.m.diffuse_color = (*base, 1)
    return nb.done(p)


def mat_grille(name, hexc):
    """Hoparlör kumaşı: dokuma (iki dik dalga) + delik koyuluğu."""
    nb = NB(newmat(name))
    co = nb.coord('Object')
    a = nb.n('ShaderNodeTexWave', Scale=180.0, _wave_type='BANDS', _bands_direction='Z')
    b = nb.n('ShaderNodeTexWave', Scale=180.0, _wave_type='BANDS', _bands_direction='X')
    nb.link(co, a.inputs['Vector'])
    nb.link(co, b.inputs['Vector'])
    h = nb.math('MULTIPLY', a.outputs['Fac'], b.outputs['Fac'])
    base = hexrgb(hexc)
    colr = nb.mixc(h, mixc(base, (0, 0, 0), 0.6), base)
    p = nb.principled(colr, 0.8, sheen=0.5, normal=nb.bump(h, 0.6, 0.0006))
    nb.m.diffuse_color = (*base, 1)
    return nb.done(p)


def mat_screen(name):
    nb = NB(newmat(name))
    n = nb.noise(nb.coord('Object'), 3000.0, 1.0, 0.5)
    p = nb.principled((0.004, 0.005, 0.008), 0.18, coat=1.0, coat_r=0.02, spec=0.6,
                      normal=nb.bump(n.outputs['Fac'], 0.02, 0.0002))
    nb.m.diffuse_color = (0.01, 0.01, 0.015, 1)
    return nb.done(p)


def mat_sky(name):
    nb = NB(newmat(name))
    co = nb.coord('Object')
    sep = nb.n('ShaderNodeSeparateXYZ')
    nb.link(co, sep.inputs[0])
    z = nb.math('DIVIDE', nb.math('SUBTRACT', sep.outputs['Z'], 0.4), 2.6)
    col = nb.ramp(z, [(0.0, hexrgb('#f0a070')), (0.12, hexrgb('#c87a8a')), (0.32, hexrgb('#4a5a9a')),
                      (0.6, hexrgb('#1c2a5e')), (1.0, hexrgb('#0a1030'))])
    e = nb.n('ShaderNodeEmission', Strength=1.0)
    nb.link(col, e.inputs['Color'])
    NODES[name] = e
    return nb.done(e)


def mat_volume(name):
    nb = NB(newmat(name))
    vs = nb.n('ShaderNodeVolumeScatter', Color=(1, 1, 1), Density=0.0, Anisotropy=0.45)
    NODES[name] = vs
    return nb.done(None, vs)


def mat_paper(name):
    nb = NB(newmat(name))
    co = nb.coord('Object')
    w = nb.n('ShaderNodeTexWave', Scale=40.0, _wave_type='BANDS', _bands_direction='Y')
    nb.link(co, w.inputs['Vector'])
    line = nb.math('GREATER_THAN', w.outputs['Fac'], 0.93)
    colr = nb.mixc(nb.math('MULTIPLY', line, 0.6), (0.86, 0.85, 0.80), (0.35, 0.5, 0.8))
    p = nb.principled(colr, 0.75, sss=0.05, sss_s=0.002)
    return nb.done(p)


def mat_leaf(name, hexc):
    nb = NB(newmat(name))
    co = nb.coord('Object')
    n = nb.noise(co, 30.0, 3.0, 0.5)
    base = hexrgb(hexc)
    colr = nb.mixc(n.outputs['Fac'], mixc(base, (0, 0, 0), 0.3), mixc(base, (0.8, 0.9, 0.3), 0.25))
    p = nb.principled(colr, 0.45, coat=0.3, coat_r=0.2)
    tl = nb.n('ShaderNodeBsdfTranslucent', Color=mixc(base, (0.7, 0.9, 0.2), 0.4))
    ms = nb.n('ShaderNodeMixShader', Fac=0.25)
    nb.link(p.outputs[0], ms.inputs[1])
    nb.link(tl.outputs[0], ms.inputs[2])
    return nb.done(ms)


def mat_canvas(name):
    """Çerçevedeki soyut tablo (boya lekeleri)."""
    nb = NB(newmat(name))
    co = nb.coord('Object')
    n = nb.noise(co, 4.0, 4.0, 0.55, 2.0)
    col = nb.ramp(n.outputs['Fac'], [(0.3, hexrgb('#1f3a5a')), (0.45, hexrgb('#3f7f8a')), (0.55, hexrgb('#e0b060')),
                                     (0.65, hexrgb('#c05a3a')), (0.75, hexrgb('#f2e2c0'))])
    n2 = nb.noise(co, 80.0, 3.0, 0.6)
    p = nb.principled(col, 0.6, normal=nb.bump(n2.outputs['Fac'], 0.3, 0.001))
    return nb.done(p)


# ============================================================================ geometri yardımcıları
COL = None
REG = []


def _finish(name, bm, mats=None, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), smooth=True, sub=0):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.update()
    ob = bpy.data.objects.new(name, me)
    COL.objects.link(ob)
    if mats is not None:
        for m in (mats if isinstance(mats, (list, tuple)) else [mats]):
            me.materials.append(m)
    if parent is not None:
        ob.parent = parent
    ob.location = loc
    ob.rotation_euler = rot
    ob.scale = scale
    if sub:
        add_sub(ob, sub)
    REG.append(ob)
    return ob


def add_sub(ob, lv):
    m = ob.modifiers.new('sub', 'SUBSURF')
    m.levels = 1
    m.render_levels = min(int(lv), int(OPT['sub']))
    m.quality = 2
    return m


def empty(name, parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    ob = bpy.data.objects.new(name, None)
    COL.objects.link(ob)
    if parent is not None:
        ob.parent = parent
    ob.location = loc
    ob.rotation_euler = rot
    return ob


def rbox(name, size, r=0.01, seg=3, base=False, fn=None, **kw):
    """Kenarları yuvarlatılmış kutu (bmesh bevel)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]; v.co.y *= size[1]; v.co.z *= size[2]
        if base:
            v.co.z += size[2] / 2
    if r > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges) + list(bm.verts), offset=r, segments=seg, affect='EDGES', profile=0.5)
    if fn:
        for v in bm.verts:
            fn(v)
    kw.setdefault('smooth', r > 0)
    return _finish(name, bm, **kw)


def blob(name, r, sc=(1, 1, 1), fn=None, seg=24, rings=16, cut=None, **kw):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    for v in bm.verts:
        v.co.x *= sc[0]; v.co.y *= sc[1]; v.co.z *= sc[2]
        if fn:
            fn(v)
    if cut:
        dead = [v for v in bm.verts if cut(v.co)]
        bmesh.ops.delete(bm, geom=dead, context='VERTS')
    return _finish(name, bm, **kw)


def ico(name, r, sub=2, fn=None, **kw):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    if fn:
        for v in bm.verts:
            fn(v)
    return _finish(name, bm, **kw)


def lathe(name, prof, seg=32, cap0=False, cap1=False, mat_fn=None, **kw):
    """Dönel yüzey: prof=[(r,z),...]; mat_fn(z_ort)->malzeme indeksi."""
    bm = bmesh.new()
    rings = []
    for r, z in prof:
        ring = [bm.verts.new((r * cos(2 * pi * k / seg), r * sin(2 * pi * k / seg), z)) for k in range(seg)]
        rings.append(ring)
    for i in range(len(rings) - 1):
        for k in range(seg):
            k2 = (k + 1) % seg
            f = bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
            if mat_fn:
                f.material_index = mat_fn(0.5 * (prof[i][1] + prof[i + 1][1]), k)
    for cap, ring in ((cap0, rings[0]), (cap1, rings[-1])):
        if cap:
            bm.faces.new(ring if cap is cap1 else list(reversed(ring)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return _finish(name, bm, **kw)


def torus(name, R, r, seg=32, rseg=10, **kw):
    bm = bmesh.new()
    vs = []
    for i in range(seg):
        a = 2 * pi * i / seg
        vs.append([bm.verts.new(((R + r * cos(b)) * cos(a), (R + r * cos(b)) * sin(a), r * sin(b)))
                   for b in [2 * pi * j / rseg for j in range(rseg)]])
    for i in range(seg):
        for j in range(rseg):
            bm.faces.new((vs[i][j], vs[(i + 1) % seg][j], vs[(i + 1) % seg][(j + 1) % rseg], vs[i][(j + 1) % rseg]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return _finish(name, bm, **kw)


def catmull(pts, n):
    """Catmull-Rom eğrisi boyunca yay uzunluğuyla eşit aralıklı n nokta."""
    P = [Vector(p) for p in pts]
    dense = []
    for i in range(len(P) - 1):
        p0 = P[max(i - 1, 0)]; p1 = P[i]; p2 = P[i + 1]; p3 = P[min(i + 2, len(P) - 1)]
        for k in range(12):
            u = k / 12.0
            u2 = u * u; u3 = u2 * u
            dense.append(0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u2 + (-p0 + 3 * p1 - 3 * p2 + p3) * u3))
    dense.append(P[-1])
    L = [0.0]
    for i in range(1, len(dense)):
        L.append(L[-1] + (dense[i] - dense[i - 1]).length)
    tot = L[-1] or 1.0
    out = []
    j = 0
    for k in range(n):
        d = tot * k / (n - 1)
        while j < len(L) - 2 and L[j + 1] < d:
            j += 1
        seg = (L[j + 1] - L[j]) or 1.0
        out.append(dense[j].lerp(dense[j + 1], clamp((d - L[j]) / seg, 0, 1)))
    return out, tot


class Tube:
    """Sabit topolojili pürüzsüz tüp (kol, bacak, ip, kablo). update() ile her karede yeniden örülür.
    UV: u = çevre (metre), v = uzunluk (metre) -> kumaş dokusu yüzeye yapışık kalır."""

    def __init__(s, name, n=16, seg=12, mats=None, parent=None, sub=1, caps=True, flat=1.0):
        s.n, s.seg, s.flat = n, seg, flat
        bm = bmesh.new()
        rings = [[bm.verts.new((0, 0, 0)) for k in range(seg)] for i in range(n)]
        uvl = bm.loops.layers.uv.new('UVMap')
        for i in range(n - 1):
            for k in range(seg):
                k2 = (k + 1) % seg
                f = bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
                for lp, (a, b) in zip(f.loops, ((k, i), (k + 1, i), (k + 1, i + 1), (k, i + 1))):
                    lp[uvl].uv = (a / seg * 0.25, b / (n - 1) * 0.5)
        s.caps = caps
        if caps:
            c0 = bm.verts.new((0, 0, 0)); c1 = bm.verts.new((0, 0, 0))
            for k in range(seg):
                k2 = (k + 1) % seg
                bm.faces.new((rings[0][k2], rings[0][k], c0))
                bm.faces.new((rings[-1][k], rings[-1][k2], c1))
        s.ob = _finish(name, bm, mats=mats, parent=parent, sub=sub)
        REG.remove(s.ob)
        s.me = s.ob.data
        s.uv = s.me.uv_layers[0]

    def update(s, pts, radii, up=None, twist=0.0):
        P, L = catmull(pts, s.n)
        n, seg = s.n, s.seg
        co = []
        if up is None:
            up = V(0, 0, 1)
        t0 = (P[1] - P[0]).normalized()
        nrm = up - t0 * up.dot(t0)
        if nrm.length < 1e-4:
            nrm = V(1, 0, 0) - t0 * t0.x
        nrm.normalize()
        rings = []
        for i in range(n):
            tg = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized()
            nrm = (nrm - tg * nrm.dot(tg))
            if nrm.length < 1e-6:
                nrm = tg.orthogonal()
            nrm.normalize()
            bn = tg.cross(nrm)
            u = i / (n - 1)
            r = radii(u) if callable(radii) else radii
            ring = []
            for k in range(seg):
                a = 2 * pi * k / seg + twist
                ring.append(P[i] + (nrm * cos(a) * s.flat + bn * sin(a)) * r)
            rings.append(ring)
            co.extend(ring)
        if s.caps:
            r0 = radii(0.0) if callable(radii) else radii
            r1 = radii(1.0) if callable(radii) else radii
            co.append(P[0] - (P[1] - P[0]).normalized() * r0 * 0.7)
            co.append(P[-1] + (P[-1] - P[-2]).normalized() * r1 * 0.7)
        flat = [c for v in co for c in v]
        s.me.vertices.foreach_set('co', flat)
        # UV'yi gerçek uzunluğa ölçekle (kumaş dokusu ölçüsü sabit)
        circ = 2 * pi * (radii(0.5) if callable(radii) else radii)
        uvs = []
        for poly in s.me.polygons:
            for li in poly.loop_indices:
                pass
        s.me.update()
        return P

    def set_uv_scale(s, circ, length):
        d = [0.0] * (len(s.me.loops) * 2)
        s.uv.data.foreach_get('uv', d)
        for i in range(0, len(d), 2):
            d[i] *= circ / 0.25
            d[i + 1] *= length / 0.5
        s.uv.data.foreach_set('uv', d)


def tube_static(name, pts, radii, seg=12, n=None, mats=None, parent=None, sub=1, caps=True, up=None, flat=1.0):
    n = n or max(6, len(pts) * 4)
    tb = Tube(name, n=n, seg=seg, mats=mats, parent=parent, sub=sub, caps=caps, flat=flat)
    P = tb.update(pts, radii, up=up)
    L = sum((P[i + 1] - P[i]).length for i in range(len(P) - 1))
    r = radii(0.5) if callable(radii) else radii
    tb.set_uv_scale(2 * pi * r, L)
    REG.append(tb.ob)
    return tb.ob


def merge(name, objs, parent=None, local=False):
    """Sabit mesh'leri tek nesneye pişir (değiştiricileri uygulayarak). local=True: nesneler ebeveyn-yerel
    koordinatta (ebeveynsiz) kuruldu."""
    objs = [o for o in objs if o.type == 'MESH']
    if not objs:
        return None
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    base_inv = parent.matrix_world.inverted() if (parent is not None and not local) else Matrix.Identity(4)
    bm = bmesh.new()
    mats = []
    for ob in objs:
        ev = ob.evaluated_get(dg)
        me2 = bpy.data.meshes.new_from_object(ev)
        me2.transform(base_inv @ ob.matrix_world)
        idx = []
        for m in ob.data.materials:
            if m not in mats:
                mats.append(m)
            idx.append(mats.index(m))
        if not idx:
            if None not in mats:
                mats.append(None)
            idx = [mats.index(None)]
        n0 = len(bm.faces)
        bm.from_mesh(me2)
        bm.faces.ensure_lookup_table()
        for i in range(n0, len(bm.faces)):
            f = bm.faces[i]
            f.material_index = idx[min(f.material_index, len(idx) - 1)]
        bpy.data.meshes.remove(me2)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    out = bpy.data.objects.new(name, me)
    COL.objects.link(out)
    if parent is not None:
        out.parent = parent
    for ob in objs:
        d = ob.data
        if ob in REG:
            REG.remove(ob)
        bpy.data.objects.remove(ob, do_unlink=True)
        if d.users == 0:
            bpy.data.meshes.remove(d)
    return out


def linked(src, name, parent=None):
    o = bpy.data.objects.new(name, src.data)
    COL.objects.link(o)
    if parent is not None:
        o.parent = parent
    return o


def look_quat(d, up=V(0, 0, 1)):
    return Vector(d).to_track_quat('-Z', 'Y')


def frame_quat(fwd, dors):
    """Yerel +Y = fwd, +Z = dors (ortogonalleştirilmiş) döndürmesi."""
    f = Vector(fwd).normalized()
    x = f.cross(Vector(dors))
    if x.length < 1e-5:
        x = f.orthogonal()
    x.normalize()
    z = x.cross(f).normalized()
    m = Matrix((x, f, z)).transposed()
    return m.to_quaternion()


# ============================================================================ sahne yerleşimi (metre; kamera -y'den +y'ye bakar)
FLOOR_Z = 0.0
BACK_Y = 3.0
LEFT_X, RIGHT_X = -2.3, 2.3
CEIL_Z = 2.6
WIN_C = V(-1.2, BACK_Y, 1.5)          # pencere merkezi (arka duvar, sol)
WIN_W, WIN_H = 1.15, 1.30
TABLE_C = V(0.05, 1.45, 0.0)
TABLE_TOP = 0.42
PIR_POS = V(0.60, 1.30, TABLE_TOP)
PIR_YAW = rad(-12)                     # ekran -y'ye bakar, hafif sola (Nadide'ye) dönük
LAMP_POS = V(-0.45, 1.70, TABLE_TOP)
CHAIR_C = V(-1.12, 1.62, 0.0)
CHAIR_YAW = math.atan2(-0.82, -0.57)    # yüz yönü (0.82,-0.57): sağ-öne
CAN_POS = V(0.02, 2.08, 0.0)
CAN_YAW = math.atan2(0.10, -1.0)        # kameraya dönük
LIGHTS = {}
S = {}


def yaw_facing(yaw):
    return V(-sin(yaw), cos(yaw), 0)


def girdi_kutu(obs):
    """Nesne listesinin render'a giren geometrisinin dünya sınır kutusu: (alt, üst) Vector çifti; geometri yoksa None.
    Render'da gizli olanlar sayılmaz: nesnenin kendisi hide_render ise ya da bulunduğu hiçbir koleksiyona sahne kökünden
    render'a açık bir zincirle ulaşılmıyorsa (koleksiyon ya da üst koleksiyonu hide_render); ör. glTF içe aktarıcının
    iskeletli modelde 'glTF_not_exported' koleksiyonuna koyduğu kemik biçimi yardımcısı, .blend'deki kapalı koleksiyon."""
    bpy.context.view_layer.update()
    acik = set()

    def gez(kol):
        acik.add(kol)
        for alt in kol.children:
            if not alt.hide_render:
                gez(alt)
    gez(bpy.context.scene.collection)
    pts = [o.matrix_world @ Vector(c) for o in obs
           if o.type in ('MESH', 'CURVE', 'SURFACE', 'FONT', 'META', 'CURVES', 'POINTCLOUD', 'VOLUME')
           and not o.hide_render and any(kol in acik for kol in o.users_collection) for c in o.bound_box]
    if not pts:
        return None
    return Vector([min(p[k] for p in pts) for k in range(3)]), Vector([max(p[k] for p in pts) for k in range(3)])


def import_girdi():
    # girdi/{karakterler,objeler,arkaplan}/ içindeki .glb .gltf .fbx .obj .blend dosyaları (uzantıda büyük/küçük harf fark etmez)
    # sahneye OLDUĞU GİBİ eklenir: ölçek/eksen/yerleşim düzeltmesi yok; dosyadaki ışık ve kamera da gelir. Kaynak dosya değişmez.
    # Dosya başına tek log satırı; eklenen nesneler S['girdi']['<alt klasör>/<dosya adı>'] listesinde durur (yerleştirme: girdi_kutu).
    exts = ('.glb', '.gltf', '.fbx', '.obj', '.blend')
    found = []
    for sub in ('karakterler', 'objeler', 'arkaplan'):
        d = os.path.join(ROOT, 'girdi', sub)
        if os.path.isdir(d):
            found += [(sub + '/' + n, os.path.join(d, n)) for n in sorted(os.listdir(d))
                      if n.lower().endswith(exts) and os.path.isfile(os.path.join(d, n))]
    for key, f in found:
        ext = os.path.splitext(f)[1].lower()
        once = set(o.name for o in bpy.data.objects)
        try:
            if ext in ('.glb', '.gltf'):
                bpy.ops.import_scene.gltf(filepath=f)
            elif ext == '.fbx':
                bpy.ops.import_scene.fbx(filepath=f)
            elif ext == '.obj':
                bpy.ops.wm.obj_import(filepath=f)
            else:      # .blend: bütün nesneler ve koleksiyonlar kopyalanır (append); koleksiyon ağacı olduğu gibi sahneye bağlanır,
                #          böylece render'a kapalı (hide_render) koleksiyondaki nesneler kareye girmez
                with bpy.data.libraries.load(f, link=False) as (src, dst):
                    dst.objects = list(src.objects)
                    dst.collections = list(src.collections)
                kols = [k for k in dst.collections if k is not None]
                altlar = set(c for k in kols for c in k.children)
                for k in kols:
                    if k not in altlar:
                        COL.children.link(k)
                for ob in dst.objects:
                    if ob is not None and not ob.users_collection:      # dosyada hiçbir koleksiyonda olmayanlar (sahne kökündekiler)
                        COL.objects.link(ob)
        except Exception as e:
            print('UYARI: girdi içe aktarılamadı:', key, e, flush=True)
            continue
        new = [o for o in bpy.data.objects if o.name not in once]
        S.setdefault('girdi', {})[key] = new
        tur = {}
        for o in new:
            tur[o.type] = tur.get(o.type, 0) + 1
        kb = girdi_kutu(new)
        if kb:
            lo, hi = kb
            kutu = 'sınır kutusu %.3f x %.3f x %.3f m, merkez (%.2f, %.2f, %.2f)' % (
                hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2], (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2)
        else:
            kutu = "sınır kutusu yok (render'a giren geometri yok)"
        print('%sgirdi içe aktarıldı: %s | %d nesne (%s) | %s' % (
            '' if new else 'UYARI: ', key, len(new), ', '.join('%s %d' % kv for kv in sorted(tur.items())) or '-', kutu), flush=True)
    if not found:
        print('girdi/: model yok -> tüm modeller prosedürel', flush=True)
    return [f for _, f in found]


# ============================================================================ oda
def build_room():
    mark = len(REG)
    wallM = mat_wall('wall', '#d9c3a2')
    floorM = mat_wood('parquet', '#3a2214', '#6e4528', planks=True, rough=0.32, coat=0.35)
    ceilM = mat_simple('ceil', '#e8e0d2', 0.9)
    trimM = mat_simple('trim', '#efe8dc', 0.45, coat=0.2)
    # zemin + tavan
    rbox('floor', (LEFT_X * -2 + 0.4, 6.6, 0.04), r=0, mats=floorM, loc=(0, 0.3, -0.02))
    rbox('ceil', (4.8, 6.6, 0.04), r=0, mats=ceilM, loc=(0, 0.3, CEIL_Z + 0.02))
    # arka duvar (pencere boşluklu)
    x0, x1 = WIN_C.x - WIN_W / 2, WIN_C.x + WIN_W / 2
    z0, z1 = WIN_C.z - WIN_H / 2, WIN_C.z + WIN_H / 2
    W = RIGHT_X - LEFT_X
    rbox('bw_l', (x0 - LEFT_X, 0.12, CEIL_Z), r=0, mats=wallM, loc=((LEFT_X + x0) / 2, BACK_Y + 0.06, CEIL_Z / 2))
    rbox('bw_r', (RIGHT_X - x1, 0.12, CEIL_Z), r=0, mats=wallM, loc=((x1 + RIGHT_X) / 2, BACK_Y + 0.06, CEIL_Z / 2))
    rbox('bw_b', (WIN_W, 0.12, z0), r=0, mats=wallM, loc=(WIN_C.x, BACK_Y + 0.06, z0 / 2))
    rbox('bw_t', (WIN_W, 0.12, CEIL_Z - z1), r=0, mats=wallM, loc=(WIN_C.x, BACK_Y + 0.06, (z1 + CEIL_Z) / 2))
    rbox('lw', (0.12, 6.6, CEIL_Z), r=0, mats=wallM, loc=(LEFT_X - 0.06, 0.3, CEIL_Z / 2))
    rbox('rw', (0.12, 6.6, CEIL_Z), r=0, mats=wallM, loc=(RIGHT_X + 0.06, 0.3, CEIL_Z / 2))
    # süpürgelik + tavan pervazı
    for (a, b, y, x) in ((LEFT_X, RIGHT_X, BACK_Y - 0.01, None),):
        rbox('skirt_b', (b - a, 0.02, 0.10), r=0.004, mats=trimM, loc=((a + b) / 2, y, 0.05))
        rbox('crown_b', (b - a, 0.05, 0.06), r=0.01, mats=trimM, loc=((a + b) / 2, BACK_Y - 0.02, CEIL_Z - 0.03))
    for sx in (LEFT_X + 0.01, RIGHT_X - 0.01):
        rbox('skirt_s', (0.02, 6.6, 0.10), r=0.004, mats=trimM, loc=(sx, 0.3, 0.05))
        rbox('crown_s', (0.05, 6.6, 0.06), r=0.01, mats=trimM, loc=(sx, 0.3, CEIL_Z - 0.03))
    # pencere: kasa, kayıtlar, denizlik
    frM = mat_simple('wframe', '#ece6da', 0.4, coat=0.3)
    t = 0.05
    for (sx, sz, px, pz) in ((WIN_W + 0.1, t, WIN_C.x, z0 - t / 2 + 0.01), (WIN_W + 0.1, t, WIN_C.x, z1 + t / 2 - 0.01),
                             (t, WIN_H, x0 - t / 2 + 0.01, WIN_C.z), (t, WIN_H, x1 + t / 2 - 0.01, WIN_C.z),
                             (0.035, WIN_H, WIN_C.x, WIN_C.z), (WIN_W, 0.03, WIN_C.x, WIN_C.z + 0.18)):
        rbox('wf', (sx, 0.10, sz), r=0.006, mats=frM, loc=(px, BACK_Y + 0.05, pz))
    rbox('sill', (WIN_W + 0.24, 0.20, 0.035), r=0.008, mats=frM, loc=(WIN_C.x, BACK_Y - 0.04, z0 - 0.02))
    # perde çubuğu
    brass = mat_simple('brass', '#b08a4a', 0.3, metal=1.0)
    tube_static('rod', [V(WIN_C.x - 0.95, BACK_Y - 0.12, z1 + 0.22), V(WIN_C.x + 0.95, BACK_Y - 0.12, z1 + 0.22)], 0.012,
                seg=10, mats=brass, sub=0)
    for sx in (-1, 1):
        blob('rodend', 0.022, mats=brass, loc=(WIN_C.x + sx * 0.97, BACK_Y - 0.12, z1 + 0.22), seg=12, rings=8)
    # perdeler (dalgalı kumaş, yarı açık)
    curM = mat_curtain('curtain', '#8a6a2e')
    for sx in (-1, 1):
        bm = bmesh.new()
        nx, nz = 28, 18
        wdt, hgt = 0.48, z1 + 0.20 - 0.12
        cx = WIN_C.x + sx * (WIN_W / 2 + 0.08)
        grid = []
        for j in range(nz):
            row = []
            zz = 0.12 + hgt * j / (nz - 1)
            for i in range(nx):
                u = i / (nx - 1)
                xx = cx + (u - 0.5) * wdt * (1.0 + 0.25 * (1 - j / (nz - 1)) * (u - 0.5) * sx)
                yy = BACK_Y - 0.16 + 0.035 * sin(u * 2 * pi * 4.5 + sx) * (0.7 + 0.3 * j / nz)
                row.append(bm.verts.new((xx, yy, zz)))
            grid.append(row)
        for j in range(nz - 1):
            for i in range(nx - 1):
                bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.006)
        _finish('curtain', bm, mats=curM)
    # kitaplık (sağ arka)
    shelfW = mat_wood('shelfwood', '#4a2e1a', '#7a5032', rough=0.4, coat=0.2)
    bx, by = 1.55, BACK_Y - 0.17
    rbox('sh_l', (0.03, 0.32, 1.9), r=0.004, mats=shelfW, loc=(bx - 0.5, by, 0.95))
    rbox('sh_r', (0.03, 0.32, 1.9), r=0.004, mats=shelfW, loc=(bx + 0.5, by, 0.95))
    rbox('sh_back', (1.0, 0.015, 1.9), r=0, mats=shelfW, loc=(bx, by + 0.155, 0.95))
    rnd = random.Random(7)
    bookM = [mat_simple('book%d' % k, c, 0.55, coat=0.15) for k, c in
             enumerate(('#7a2a2a', '#2a4a6a', '#c8a050', '#3a5a3a', '#e8e0d0', '#5a3a6a', '#1e1e24'))]
    for lv in range(5):
        z = 0.06 + lv * 0.42
        rbox('sh_b', (0.97, 0.30, 0.025), r=0.003, mats=shelfW, loc=(bx, by, z))
        if lv == 4:
            continue
        x = bx - 0.46
        while x < bx + 0.44:
            if rnd.random() < 0.12:
                x += rnd.uniform(0.05, 0.12)
                continue
            w = rnd.uniform(0.022, 0.05); h = rnd.uniform(0.20, 0.32); d = rnd.uniform(0.18, 0.24)
            lean = 0.0 if rnd.random() < 0.85 else rnd.uniform(-0.2, 0.2)
            rbox('book', (w, d, h), r=0.003, seg=1, base=True, mats=bookM[rnd.randrange(len(bookM))],
                 loc=(x + w / 2, by - 0.02, z + 0.0125), rot=(0, lean, 0))
            x += w + 0.002
    # vazo + bitki (sol ön köşe, pencere yanı)
    potM = mat_simple('ceramic', '#c46a3a', 0.25, coat=0.6, coat_r=0.05)
    px, py = -1.95, 2.55
    lathe('pot', [(0.0, 0.0), (0.13, 0.0), (0.16, 0.08), (0.17, 0.32), (0.18, 0.36), (0.165, 0.36), (0.15, 0.30)],
          seg=28, mats=potM, loc=(px, py, 0), sub=1)
    leafM = mat_leaf('leaf', '#3d6b2f')
    rnd = random.Random(11)
    for k in range(26):
        a = rnd.uniform(0, 2 * pi); el = rnd.uniform(0.25, 1.2); L = rnd.uniform(0.35, 0.65)
        base = V(px, py, 0.33)
        d = V(cos(a) * cos(el), sin(a) * cos(el), sin(el))
        stem = [base, base + d * L * 0.5 + V(0, 0, 0.12), base + d * L + V(0, 0, 0.05 - 0.2 * (1 - el))]
        tube_static('stem', stem, 0.004, seg=5, n=6, mats=leafM, sub=0)
        tip = stem[-1]
        # yaprak: kalp biçimli yassı blob
        lf = blob('leaf', 0.09, sc=(0.75, 1.2, 0.08), seg=12, rings=8, mats=leafM,
                  fn=lambda v: setattr(v.co, 'z', v.co.z + 0.25 * v.co.y * v.co.y * 4))
        lf.location = tip
        lf.rotation_euler = (rad(rnd.uniform(-40, 10)), rad(rnd.uniform(-30, 30)), a - pi / 2)
    # duvar çerçevesi (arka duvar, Can'ın arkası)
    frameM = mat_simple('frame', '#2a1c12', 0.35, coat=0.4)
    rbox('frame', (0.62, 0.03, 0.46), r=0.008, mats=frameM, loc=(0.1, BACK_Y - 0.02, 1.62))
    rbox('canvas', (0.54, 0.01, 0.38), r=0.0, mats=mat_canvas('canvas'), loc=(0.1, BACK_Y - 0.035, 1.62))
    # sağ duvar küçük çerçeveler
    for k, (yy, zz) in enumerate(((1.9, 1.55), (1.3, 1.75))):
        rbox('frame2', (0.03, 0.34, 0.26), r=0.006, mats=frameM, loc=(RIGHT_X - 0.02, yy, zz))
        rbox('photo2', (0.01, 0.28, 0.20), r=0.0, mats=mat_simple('photo%d' % k, ('#8aa0a8', '#c0a080')[k], 0.3, coat=0.8),
             loc=(RIGHT_X - 0.035, yy, zz))
    # halı
    rug = rbox('rug', (2.6, 1.8, 0.012), r=0.004, seg=1, mats=mat_rug('rug'), loc=(TABLE_C.x - 0.15, 1.62, 0.006))
    room = merge('room', REG[mark:])
    # dışarı: alacakaranlık gökyüzü + şehir silueti (pencere arkası)
    sky = rbox('sky', (6.0, 0.02, 4.0), r=0, mats=mat_sky('sky'), loc=(WIN_C.x, BACK_Y + 2.5, 1.8))
    sky.visible_shadow = False
    mark = len(REG)
    bldM = mat_simple('bld', '#0b0d16', 0.8)
    winE = mat_emit('bldwin', kelvin(2600), 2.5)
    rnd = random.Random(21)
    x = WIN_C.x - 2.6
    while x < WIN_C.x + 2.6:
        w = rnd.uniform(0.35, 0.8); h = rnd.uniform(0.6, 1.9); d = BACK_Y + rnd.uniform(1.2, 2.2)
        rbox('bld', (w, 0.3, h), r=0, base=True, mats=bldM, loc=(x + w / 2, d, -0.2))
        for k in range(int(w / 0.12)):
            for j in range(int(h / 0.16)):
                if rnd.random() < 0.18:
                    rbox('bw', (0.05, 0.01, 0.07), r=0, mats=winE, loc=(x + 0.06 + k * 0.12, d - 0.16, -0.05 + j * 0.16))
        x += w + rnd.uniform(0.0, 0.15)
    city = merge('city', REG[mark:])
    city.visible_shadow = False
    # ön duvar (kameranın arkası; yalnız sekme ışığı / yansıma için)
    fw = rbox('frontwall', (4.8, 0.1, CEIL_Z), r=0, mats=wallM, loc=(0, -2.9, CEIL_Z / 2))
    REG.remove(fw)
    fw.visible_camera = False
    S['room'] = room


def build_ceiling_lamp():
    mark = len(REG)
    metal = mat_simple('lampmetal', '#2a2a2c', 0.35, metal=1.0)
    cx, cy = 0.0, 1.45
    lathe('canopy', [(0, CEIL_Z), (0.07, CEIL_Z), (0.07, CEIL_Z - 0.03), (0.0, CEIL_Z - 0.035)], seg=24, mats=metal)
    tube_static('cord', [V(cx, cy, CEIL_Z - 0.03), V(cx, cy, 2.12)], 0.004, seg=6, mats=metal, sub=0)
    shadeM = mat_simple('pendant', '#d9d2c3', 0.35, coat=0.4)
    lathe('pend', [(0.02, 2.14), (0.05, 2.13), (0.12, 2.08), (0.2, 1.98), (0.235, 1.90), (0.232, 1.895), (0.195, 1.975),
                   (0.115, 2.07), (0.045, 2.12)], seg=40, mats=shadeM, loc=(cx, cy, 0), sub=1)
    for o in REG[mark:]:
        o.location.x += cx; o.location.y += cy
    merge('pendant', REG[mark:])
    bulb = blob('bulb', 0.045, mats=mat_emit('bulbE', kelvin(4000), 0.0), loc=(cx, cy, 1.99), seg=16, rings=10)
    REG.remove(bulb)
    bulb.visible_shadow = False
    ld = bpy.data.lights.new('L_ceil', 'AREA')
    ld.shape = 'DISK'
    ld.size = 0.42
    ld.color = kelvin(4000)
    ld.energy = 0.0
    ob = bpy.data.objects.new('L_ceil', ld)
    COL.objects.link(ob)
    ob.location = (cx, cy, 1.93)
    LIGHTS['ceil'] = ob
    # tavana yukarı yansıyan zayıf dolgu
    ld2 = bpy.data.lights.new('L_ceil_up', 'POINT')
    ld2.shadow_soft_size = 0.1
    ld2.color = kelvin(4000)
    ob2 = bpy.data.objects.new('L_ceil_up', ld2)
    COL.objects.link(ob2)
    ob2.location = (cx, cy, 2.18)
    LIGHTS['ceil_up'] = ob2


def build_furniture():
    # ---- koltuk (bordo kadife)
    mark = len(REG)
    vel = mat_velvet('velvet', '#6a1424')
    legW = mat_wood('legwood', '#2a160c', '#4a2a16', rough=0.3, coat=0.5)

    def cushion(v):      # yastıklara hafif kabarıklık
        v.co.z += 0.012 * (1 - min(1, (v.co.x / 0.4) ** 2)) * (1 - min(1, (v.co.y / 0.35) ** 2)) * (v.co.z > 0)
    rbox('ch_base', (0.86, 0.80, 0.26), r=0.05, mats=vel, loc=(0, 0, 0.27), sub=1)
    rbox('ch_seat', (0.62, 0.66, 0.13), r=0.05, mats=vel, loc=(0, 0.03, 0.44), fn=cushion, sub=1)
    rbox('ch_back', (0.86, 0.20, 0.62), r=0.08, mats=vel, loc=(0, -0.33, 0.68), rot=(rad(-8), 0, 0), sub=1)
    rbox('ch_backc', (0.60, 0.13, 0.42), r=0.06, mats=vel, loc=(0, -0.21, 0.66), rot=(rad(-10), 0, 0), sub=1)
    for sx in (-1, 1):
        rbox('ch_arm', (0.14, 0.80, 0.30), r=0.06, mats=vel, loc=(sx * 0.37, 0.0, 0.50), sub=1)
        blob('ch_armroll', 0.085, sc=(1.0, 0.5, 1.0), mats=vel, loc=(sx * 0.37, 0.39, 0.56), rot=(rad(90), 0, 0), seg=16, rings=10)
        for sy in (-1, 1):
            lathe('ch_leg', [(0.0, 0.0), (0.022, 0.0), (0.03, 0.12), (0.032, 0.14), (0.0, 0.14)], seg=12, mats=legW,
                  loc=(sx * 0.36, sy * 0.33, 0.0))
    ch = merge('armchair', REG[mark:])
    ch.location = CHAIR_C
    ch.rotation_euler = (0, 0, CHAIR_YAW)
    # ---- orta masa
    mark = len(REG)
    tw = mat_wood('tablewood', '#3a2010', '#7a4a26', scale=1.0, rough=0.28, coat=0.55)
    rbox('t_top', (1.15, 0.62, 0.045), r=0.012, mats=tw, loc=(0, 0, TABLE_TOP - 0.0225))
    rbox('t_apron', (1.05, 0.52, 0.07), r=0.006, mats=tw, loc=(0, 0, TABLE_TOP - 0.08))
    rbox('t_shelf', (1.0, 0.48, 0.025), r=0.006, mats=tw, loc=(0, 0, 0.10))
    for sx in (-1, 1):
        for sy in (-1, 1):
            lathe('t_leg', [(0.0, 0.0), (0.018, 0.0), (0.026, 0.05), (0.03, 0.30), (0.03, TABLE_TOP - 0.04), (0.0, TABLE_TOP - 0.04)],
                  seg=12, mats=tw, loc=(sx * 0.50, sy * 0.25, 0))
    # masa üstü: fincan + tabak (küçük detay)
    cupM = mat_simple('cup', '#f2ede4', 0.12, coat=0.8, coat_r=0.03, sss=0.1, sss_s=0.003)
    lathe('cup', [(0.0, 0.0), (0.028, 0.0), (0.035, 0.01), (0.04, 0.075), (0.036, 0.075), (0.032, 0.012), (0.0, 0.012)],
          seg=24, mats=cupM, loc=(0.16, -0.17, TABLE_TOP), sub=1)
    lathe('saucer', [(0.0, 0.0), (0.05, 0.0), (0.07, 0.008), (0.068, 0.01), (0.0, 0.004)], seg=24, mats=cupM,
          loc=(0.16, -0.17, TABLE_TOP), sub=1)
    lathe('tea', [(0.0, 0.065), (0.035, 0.065)], seg=24, mats=mat_simple('tea', '#5a1e08', 0.05, coat=1.0), loc=(0.16, -0.17, TABLE_TOP))
    tb = merge('table', REG[mark:])
    tb.location = TABLE_C
    # ---- abajur (masanın sol köşesi): seramik gövde, pirinç gövde, kumaş şapka
    lamp = empty('lamp', loc=LAMP_POS)
    mark = len(REG)
    cer = mat_simple('lampceramic', '#2f6f6a', 0.18, coat=0.8, coat_r=0.04)
    lathe('lb', [(0.0, 0.0), (0.07, 0.0), (0.075, 0.01), (0.09, 0.06), (0.095, 0.11), (0.075, 0.17), (0.035, 0.21),
                 (0.022, 0.24), (0.0, 0.24)], seg=28, mats=cer, parent=lamp, sub=1)
    tube_static('lstem', [V(0, 0, 0.23), V(0, 0, 0.42)], 0.008, seg=8, mats=brass_mat(), parent=lamp, sub=0)
    blob('lsock', 0.02, sc=(1, 1, 1.4), mats=brass_mat(), parent=lamp, loc=(0, 0, 0.42), seg=12, rings=8)
    # anahtar zinciri
    tube_static('lchain', [V(0.03, 0, 0.43), V(0.035, 0.0, 0.33)], 0.0016, seg=5, mats=brass_mat(), parent=lamp, sub=0)
    blob('lknob', 0.008, mats=brass_mat(), parent=lamp, loc=(0.035, 0, 0.325), seg=8, rings=6)
    merge('lampbody', REG[mark:], parent=lamp)
    shadeM = mat_shade('shade', '#efe2c4')
    sh = lathe('lshade', [(0.17, 0.30), (0.172, 0.302), (0.11, 0.545), (0.108, 0.547), (0.104, 0.544), (0.164, 0.304)],
               seg=40, mats=shadeM, parent=lamp, sub=1)
    REG.remove(sh)
    sh.visible_shadow = False
    lbulb = blob('lbulb', 0.03, sc=(1, 1, 1.25), mats=mat_emit('lbulbE', kelvin(2200), 0.0), parent=lamp,
                 loc=(0, 0, 0.47), seg=14, rings=10)
    REG.remove(lbulb)
    lbulb.visible_shadow = False
    S['lamp'] = lamp
    for nm, typ, z, rot in (('lamp_pt', 'POINT', 0.47, None), ('lamp_dn', 'SPOT', 0.45, (0, 0, 0)), ('lamp_up', 'SPOT', 0.50, (pi, 0, 0))):
        ld = bpy.data.lights.new('L_' + nm, typ)
        ld.color = kelvin(2200)
        ld.energy = 0.0
        ld.shadow_soft_size = 0.06
        if typ == 'SPOT':
            ld.spot_size = rad(115)
            ld.spot_blend = 0.6
        ob = bpy.data.objects.new('L_' + nm, ld)
        COL.objects.link(ob)
        ob.parent = lamp
        ob.location = (0, 0, z)
        if rot is not None:
            ob.rotation_euler = rot
        LIGHTS[nm] = ob


_BRASS = []


def brass_mat():
    if 'brass' in MATS:
        return MATS['brass']
    return mat_simple('brass', '#b08a4a', 0.3, metal=1.0)


def build_window_light():
    ld = bpy.data.lights.new('L_win', 'AREA')
    ld.shape = 'RECTANGLE'
    ld.size = WIN_W
    ld.size_y = WIN_H
    ld.color = (0.32, 0.45, 1.0)
    ld.energy = 30.0
    ob = bpy.data.objects.new('L_win', ld)
    COL.objects.link(ob)
    ob.location = WIN_C + V(0, -0.02, 0)
    ob.rotation_euler = (rad(-90), 0, 0)     # -Z yerel -> -Y (odaya)
    LIGHTS['win'] = ob
    # oda geneline çok zayıf soğuk dolgu (dünya)
    w = bpy.context.scene.world
    nt = w.node_tree
    bg = [n for n in nt.nodes if n.type == 'BACKGROUND'][0]
    bg.inputs['Color'].default_value = (0.05, 0.07, 0.15, 1)
    bg.inputs['Strength'].default_value = 0.4
    NODES['world'] = bg


def build_volume():
    vol = rbox('volume', (RIGHT_X - LEFT_X - 0.05, 5.5, CEIL_Z - 0.02), r=0, mats=mat_volume('vol'),
               loc=(0, 0.25, CEIL_Z / 2), smooth=False)
    REG.remove(vol)
    vol.hide_render = True
    S['vol'] = vol


# ============================================================================ insan karakter (oturan)
class Person:
    def __init__(s, name, pos, yaw, P):
        s.name = name
        s.P = P
        s.pos0 = Vector(pos)
        s.yaw0 = yaw
        sc = P['scale']
        s.sc = sc
        s.root = empty(name + '_root', loc=pos, rot=(0, 0, yaw))
        s.root.scale = (sc,) * 3
        s.spine = empty(name + '_spine', parent=s.root, loc=(0, 0, P['hip_z']))
        s.spine.rotation_mode = 'YXZ'
        s.chest = empty(name + '_chest', parent=s.spine, loc=(0, 0, P['chest_z']))
        s.chest.rotation_mode = 'YXZ'
        s.hp = empty(name + '_hp', parent=s.chest, loc=(0, 0.01, P['neck_z']))
        s.hp.rotation_mode = 'YXZ'
        R = P['R']
        s.R = R
        s.HC = V(0, 0.0, P['neck_len'] + R * 0.92)          # baş merkezi (hp yerel)
        s.skin = mat_skin(name + '_skin', P['skin'])
        s.face = mat_skin(name + '_face', P['skin'], face=True, R=R)
        s.build_head()
        s.build_face()

    # ---------------------------------------------------------------- baş
    def head_fn(s, v):
        R = s.R
        P = s.P
        x, y, z = v.co.x / R, v.co.y / R, v.co.z / R
        # yumurta: çene daralır, arka kafa dolgun
        if z < 0:
            f = 1 - P['jaw'] * (-z) ** 1.6
            x *= f
            y = y * (1 - 0.12 * (-z) ** 2) + 0.06 * (-z) ** 2
        if y < 0 and z > -0.2:
            y *= 1.06
        z *= P['hz']
        x *= P['hx']

        def g(cx, cy, cz, s_, a):
            d2 = (x - cx) ** 2 + (y - cy) ** 2 + (z - cz) ** 2
            return a * math.exp(-d2 / (2 * s_ * s_))
        n = Vector((x, y, z)).normalized()
        dsp = 0.0
        dsp += g(0, 1.0, -0.12, 0.13, P['nose'])                # burun
        dsp += g(0, 0.98, -0.30, 0.10, P['nose'] * 0.35)        # burun ucu altı
        for sx in (-1, 1):
            dsp += g(sx * 0.55, 0.72, -0.30, 0.25, 0.06)          # yanaklar
            dsp -= g(sx * 0.36, 0.90, 0.10, 0.14, 0.06)           # göz çukuru
            dsp += g(sx * 0.36, 0.90, 0.32, 0.14, 0.035)          # kaş kemeri
        dsp += g(0, 0.88, -0.78, 0.18, 0.05)                    # çene ucu
        dsp -= g(0, 0.97, -0.50, 0.14, 0.02)                    # ağız çevresi hafif çukur
        p = Vector((x, y, z)) + n * dsp
        v.co = p * R

    def build_head(s):
        P = s.P
        R = s.R
        hd = blob(s.name + '_head', R, seg=40, rings=28, fn=s.head_fn, mats=s.face, parent=s.hp, loc=s.HC, sub=2)
        REG.remove(hd)
        s.head = hd
        bm = bmesh.new()
        bm.from_mesh(hd.data)
        s.bvh = BVHTree.FromBMesh(bm)
        bm.free()
        # kulaklar
        for sx in (-1, 1):
            def ear(v, sx=sx):
                if v.co.x * sx < 0:
                    v.co.x *= 0.4
                d = math.hypot(v.co.y, v.co.z)
                if v.co.x * sx > 0 and d < 0.6 * 0.028:
                    v.co.x -= sx * 0.006
            e = blob(s.name + '_ear', 0.028, sc=(0.35, 0.75, 1.15), fn=ear, mats=s.skin, parent=s.hp,
                     loc=s.HC + V(sx * R * 0.93 * P['hx'], -0.05 * R, -0.08 * R), rot=(0, 0, sx * rad(-12)), seg=16, rings=12, sub=1)
            REG.remove(e)
        # boyun
        nk = tube_static(s.name + '_neck', [V(0, 0, -0.04), V(0, 0.005, P['neck_len'] + R * 0.5)], P['neck_r'], seg=14,
                         mats=s.skin, parent=s.hp, sub=1)
        REG.remove(nk)

    def surf(s, x, z, off=0.0):
        """Baş yüzeyinin önden (x,z) noktası (hp yerel; HC'ye göre)."""
        hit = s.bvh.ray_cast(Vector((x, 1.0, z)), Vector((0, -1, 0)))
        if hit[0] is None:
            return V(x, s.R * 0.9, z)
        p, nrm = hit[0], hit[1]
        return p + nrm * off

    def build_face(s):
        P = s.P
        R = s.R
        HC = s.HC
        # ---- gözler
        re = P['eye_r']
        s.eyes = []
        eyeM = mat_eye(s.name + '_eye', P['iris'], re)
        lidM = s.face
        lashM = mat_simple(s.name + '_lash', '#120c0a', 0.6)
        for sx in (-1, 1):
            ex, ez = sx * P['eye_x'] * R, P['eye_z'] * R
            sp = s.surf(ex, ez)
            c = HC + V(ex, sp.y - re * 0.62, ez)
            piv = empty(s.name + '_eyeP', parent=s.hp, loc=c)
            piv.rotation_mode = 'XYZ'
            ball = blob(s.name + '_ball', re, mats=eyeM, parent=piv, seg=24, rings=16)
            REG.remove(ball)
            ball.rotation_mode = 'XYZ'
            lids = []
            for up in (True, False):
                lp = empty(s.name + '_lidP', parent=piv)
                lp.rotation_mode = 'XYZ'
                lid = s.make_lid(s.name + '_lid', re, up, [lidM, lashM], lp)
                lids.append(lp)
            s.eyes.append((piv, ball, lids[0], lids[1], sx))
        # ---- kaşlar
        s.brows = []
        browM = MATS.get(s.name + '_hairM') or mat_simple(s.name + '_browM', P['brow'], 0.7, sheen=0.3)
        for sx in (-1, 1):
            bx, bz = sx * P['eye_x'] * R, (P['eye_z'] + 0.30) * R
            piv = empty(s.name + '_browP', parent=s.hp, loc=HC + s.surf(bx, bz, 0.002))
            piv.rotation_mode = 'XYZ'
            pts = []
            for k in range(5):
                u = (k / 4 - 0.5)
                px = bx + u * 0.42 * R * sx * (-1)
                pz = bz + (0.05 - 0.22 * u * u) * R * 0.5 + (u * sx * -1) * 0.02 * R
                q = s.surf(px, pz, 0.0035)
                pts.append(q - (HC + s.surf(bx, bz, 0.002)) + HC)
            w = P['brow_w']
            ob = tube_static(s.name + '_brow', pts, lambda u, w=w: w * (0.55 + 0.6 * sin(pi * min(1, u * 1.2))), seg=8,
                             mats=browM, parent=piv, sub=1, flat=0.45)
            REG.remove(ob)
            s.brows.append((piv, sx, Vector(piv.location)))
        # ---- ağız (şekil anahtarlı tek mesh: dudak halkası + iç + diş)
        s.build_mouth()

    def make_lid(s, name, re, upper, mats, parent):
        """Göz kapağı kabuğu (çift cidarlı küre kapağı) + kirpik şeridi. Yerel: +Y ön, +Z üst."""
        bm = bmesh.new()
        seg, rings = 24, 9
        r_out, r_in = re * 1.065, re * 1.02
        th_edge = rad(102) if upper else rad(118)
        outer, inner = [], []
        for j in range(rings + 1):
            th = th_edge * j / rings if upper else pi - (pi - th_edge) * j / rings
            ro, ri = [], []
            for k in range(seg):
                a = 2 * pi * k / seg
                d = V(sin(th) * cos(a), sin(th) * sin(a), cos(th))
                d = V(d.x, d.y, d.z)
                ro.append(bm.verts.new(d * r_out))
                ri.append(bm.verts.new(d * r_in))
            outer.append(ro); inner.append(ri)
        for j in range(rings):
            for k in range(seg):
                k2 = (k + 1) % seg
                if j == 0:
                    pass
                bm.faces.new((outer[j][k], outer[j][k2], outer[j + 1][k2], outer[j + 1][k]))
                bm.faces.new((inner[j][k2], inner[j][k], inner[j + 1][k], inner[j + 1][k2]))
        for k in range(seg):     # kenar (kirpik malzemesi)
            k2 = (k + 1) % seg
            f = bm.faces.new((outer[-1][k], outer[-1][k2], inner[-1][k2], inner[-1][k]))
            f.material_index = 1 if upper else 0
        # kutup deliklerini kapat
        bm.faces.new(outer[0][::-1] if upper else outer[0])
        bm.faces.new(inner[0] if upper else inner[0][::-1])
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        # kapak kabuğunu ön yöne çevir: yerel z ekseni yukarı kalır (kapak üstten iner)
        ob = _finish(name, bm, mats=mats, parent=parent, sub=1)
        REG.remove(ob)
        if upper:     # kirpik: üst kenar boyunca ince şerit (ön yarı)
            pts = []
            for k in range(9):
                a = pi * (0.15 + 0.7 * k / 8)
                pts.append(V(sin(th_edge) * cos(a) * r_out * 1.01, sin(th_edge) * sin(a) * r_out * 1.01 + 0.001, cos(th_edge) * r_out + 0.0012))
            la = tube_static(name + '_lash', pts, lambda u: re * 0.07 * (0.4 + 0.6 * sin(pi * u)), seg=6, mats=mats[1], parent=parent,
                             sub=1, flat=0.5)
            REG.remove(la)
        return ob

    def mouth_pts(s, o, sm, rd, fr):
        """Ağız halkası (yüz düzleminde 2B: x,z) — o: açıklık, sm: gülümseme, rd: yuvarlak, fr: somurtma."""
        P = s.P
        R = s.R
        W = P['mouth_w'] * R * (1 + 0.12 * sm - 0.3 * rd)
        N = 20
        outer = []
        for k in range(N):
            a = 2 * pi * k / N
            x = cos(a) * W
            up = sin(a) >= 0
            h = R * (0.010 + 0.035 * o + 0.03 * rd) if up else R * (0.010 + 0.20 * o + 0.06 * rd)
            z = sin(a) * h
            # gülümseme / somurtma köşeleri (yay)
            corner = abs(cos(a)) ** 2
            z += (sm * 0.075 - fr * 0.06) * R * corner - sm * 0.02 * R
            z += sm * 0.025 * R * (1 - corner) * (not up) * -1
            outer.append((x, z))
        return outer

    def build_mouth(s):
        P = s.P
        R = s.R
        HC = s.HC
        mz = P['mouth_z'] * R
        s.mouth_c = V(0, 0, mz)
        lipM = mat_simple(s.name + '_lip', P['lip'], 0.35, sss=0.25, sss_r=(1, 0.3, 0.2), sss_s=0.004, coat=0.2, coat_r=0.2)
        inM = mat_simple(s.name + '_mouthin', '#3a0c10', 0.6)
        teethM = mat_simple('teeth', '#f0ebe0', 0.25, coat=0.5, sss=0.1, sss_s=0.002)

        def geo(o, sm, rd, fr):
            ring = s.mouth_pts(o, sm, rd, fr)
            pts = []
            lipr = P['lip_r'] * R
            # dudak tüpü: halkanın her noktasında 6 köşeli kesit (dışa doğru)
            N = len(ring)
            for k, (x, z) in enumerate(ring):
                q = s.surf(x, mz + z, 0.0)
                c = V(x, q.y, mz + z)
                cx, cz = x, z
                d = Vector((cx, 0, cz * 1.6))
                d = d.normalized() if d.length > 1e-6 else V(0, 0, 1)
                for j in range(6):
                    b = 2 * pi * j / 6
                    pts.append(c + d * (cos(b) * lipr) + V(0, 1, 0) * (sin(b) * lipr * 0.9 + lipr * 0.2))
            # iç (karanlık) yüzey: halka -> merkez (geride)
            for k, (x, z) in enumerate(ring):
                q = s.surf(x * 0.97, mz + z * 0.9, 0.0)
                pts.append(V(x * 0.97, q.y - 0.004, mz + z * 0.9))
            q0 = s.surf(0, mz, 0)
            pts.append(V(0, q0.y - 0.016 - 0.01 * o, mz - 0.004 * o))
            # dişler: üst dudak altı yay (geride)
            for k in range(9):
                u = k / 8 - 0.5
                x = u * P['mouth_w'] * R * 1.4
                ztop = mz + 0.0008
                q = s.surf(x, ztop, 0)
                for dz in (0.0, -0.0035 - 0.004 * o):
                    pts.append(V(x, q.y - 0.0035 - 0.004 * abs(u) * 2, ztop + dz))
            return pts
        base = geo(0, 0, 0, 0)
        bm = bmesh.new()
        vs = [bm.verts.new(p) for p in base]
        N = 20
        for k in range(N):
            k2 = (k + 1) % N
            for j in range(6):
                j2 = (j + 1) % 6
                bm.faces.new((vs[k * 6 + j], vs[k2 * 6 + j], vs[k2 * 6 + j2], vs[k * 6 + j2]))
        off = N * 6
        cen = vs[off + N]
        for k in range(N):
            k2 = (k + 1) % N
            f = bm.faces.new((vs[off + k2], vs[off + k], cen))
            f.material_index = 1
        toff = off + N + 1
        for k in range(8):
            f = bm.faces.new((vs[toff + k * 2], vs[toff + k * 2 + 2], vs[toff + k * 2 + 3], vs[toff + k * 2 + 1]))
            f.material_index = 2
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        ob = _finish(s.name + '_mouth', bm, mats=[lipM, inM, teethM], parent=s.hp, loc=HC, sub=1)
        REG.remove(ob)
        ob.shape_key_add(name='Basis')
        for nm, prm in (('open', (1, 0, 0, 0)), ('smile', (0, 1, 0, 0)), ('round', (0, 0, 1, 0)), ('frown', (0, 0, 0, 1))):
            kb = ob.shape_key_add(name=nm)
            for i, p in enumerate(geo(*prm)):
                kb.data[i].co = p
            kb.slider_min = -0.5
            kb.slider_max = 1.5
        s.mouth = ob
        s.keys = ob.data.shape_keys.key_blocks

    # ---------------------------------------------------------------- yardımcılar
    def head_world(s):
        return s.hp.matrix_world @ s.HC

    def place(s, loc=None, yaw=None):
        s.root.location = s.pos0 if loc is None else loc
        s.root.rotation_euler = (0, 0, s.yaw0 if yaw is None else yaw)

    def aim(s, target, lean=0.0, spine_k=0.25):
        """Hedefe bakış için omurga bükümü + baş yaw/pitch + göz (yerel)."""
        Mw = s.root.matrix_world
        hw = Mw @ (V(0, 0, s.P['hip_z'] + s.P['chest_z'] + s.P['neck_z']) + s.HC)
        d = Mw.to_3x3().inverted() @ (Vector(target) - hw)
        ang = math.atan2(-d.x, d.y)
        pit = math.atan2(d.z, math.hypot(d.x, d.y))
        tw = clamp(ang * spine_k, -0.5, 0.5)
        hy = clamp((ang - tw) * 0.8, -1.2, 1.2)
        gx = clamp((ang - tw - hy), -0.45, 0.45)
        hpit = clamp(pit * 0.6, -0.6, 0.5)
        gz = clamp(pit - hpit, -0.35, 0.35)
        return tw, hy, hpit, gx, gz

    def pose(s, t, lean=0.0, twist=0.0, side=0.0, hyaw=0.0, hpitch=0.0, hroll=0.0, gx=0.0, gz=0.0,
             mouth=0.0, smile=0.0, rnd=0.0, frown=0.0, blink=0.0, blinkL=0.0, blinkR=0.0, squint=0.0, wide=0.0,
             browL=0.0, browR=0.0, browin=0.0, breath=1.0, chest_lean=0.0):
        br = sin(2 * pi * 0.23 * t)
        s.spine.rotation_euler = (lean * 0.6 + 0.012 * br * breath, side, twist * 0.5)
        s.chest.rotation_euler = (lean * 0.4 + chest_lean, side * 0.4, twist * 0.5)
        s.chest.scale = (1.0 + 0.008 * br * breath, 1.0 + 0.012 * br * breath, 1.0)
        s.hp.rotation_euler = (-hpitch * 1.0 - 0.01 * br * breath, hroll, hyaw)
        # gözler: küre döner (bakış), kapaklar döner
        for piv, ball, lu, ll, sx in s.eyes:
            ball.rotation_euler = (gz * 1.0, 0, gx * 1.0)
            b = max(blink, blinkL if sx < 0 else blinkR)
            # üst kapak: açık -> -30°, geniş -> -45°, kısık -> -14°, kapalı -> +4°
            op = rad(40) + rad(10) * wide - rad(24) * squint
            ang = op + (-rad(15) - op) * b
            lu.rotation_euler = (ang + gz * 0.5 * (1 - b), 0, gx * 0.3)
            ll.rotation_euler = (rad(14) * squint + rad(4) * smile + gz * 0.25, 0, 0)
        for piv, sx, l0 in s.brows:
            v = browL if sx < 0 else browR
            piv.location = l0 + V(0, 0, (0.022 * v + 0.006 * wide - 0.006 * squint) * s.R / 0.1)
            piv.rotation_euler = (0, sx * (0.35 * browin - 0.1 * v), 0)
        k = s.keys
        k['open'].value = clamp(mouth, 0, 1.2)
        k['smile'].value = clamp(smile, -0.3, 1.2)
        k['round'].value = clamp(rnd, 0, 1)
        k['frown'].value = clamp(frown, 0, 1)

    # ---------------------------------------------------------------- kollar
    def shoulder_w(s, sx):
        return s.chest.matrix_world @ V(sx * s.P['sh_x'], 0.0, s.P['sh_z'])

    def ik(s, sx, target, pole):
        P = s.P
        L1, L2 = P['L1'] * s.sc, P['L2'] * s.sc
        S_ = s.shoulder_w(sx)
        T_ = Vector(target)
        d = T_ - S_
        dist = d.length
        maxr = (L1 + L2) * 0.985
        if dist > maxr:
            T_ = S_ + d * (maxr / dist)
            d = T_ - S_
            dist = maxr
        dist = max(dist, 0.06)
        dn = d.normalized()
        a = (L1 * L1 - L2 * L2 + dist * dist) / (2 * dist)
        h = math.sqrt(max(L1 * L1 - a * a, 0.0))
        pl = Vector(pole)
        pp = pl - dn * pl.dot(dn)
        if pp.length < 1e-5:
            pp = dn.orthogonal()
        pp.normalize()
        E = S_ + dn * a + pp * h
        return S_, E, T_

    def build_arms(s, sleeveM, cuffM=None):
        s.arms = {}
        s.hands = {}
        for sx in (-1, 1):
            tb = Tube(s.name + '_arm%d' % sx, n=18, seg=14, mats=sleeveM, sub=1)
            tb.set_uv_scale(2 * pi * s.P['arm_r'] * s.sc, (s.P['L1'] + s.P['L2']) * s.sc)
            s.arms[sx] = tb
            s.hands[sx] = {k: s.make_hand(sx, k) for k in ('relax', 'open', 'grip')}

    def make_hand(s, sx, kind):
        """El: avuç + 4 parmak + başparmak (yerel: +Y parmak yönü, +Z el sırtı). Bilek = orijin."""
        hs = s.P['hand'] * s.sc
        mark = len(REG)
        blob('palm', 0.045 * hs, sc=(0.95, 1.0, 0.42), mats=s.skin, loc=(0, 0.05 * hs, 0), seg=16, rings=10)
        curl = {'relax': 0.55, 'open': 0.08, 'grip': 1.15}[kind]
        spread = {'relax': 0.06, 'open': 0.16, 'grip': 0.02}[kind]
        for k in range(4):
            fx = (-0.027 + 0.018 * k) * hs * (-sx)       # işaret parmağı başparmak tarafında
            L = (0.044, 0.05, 0.047, 0.038)[k] * hs
            r = (0.0085, 0.0088, 0.0083, 0.0072)[k] * hs
            p = V(fx, 0.088 * hs, 0.002 * hs)
            d = V((k - 1.5) * spread * (-sx) * 0.4, 1, 0).normalized()
            pts = [p - d * 0.006 * hs]
            ang = 0.0
            for j in range(3):
                ang += curl * (0.55 + 0.25 * j)
                dd = (Matrix.Rotation(-ang, 3, 'X') @ d)
                p = p + dd * (L / 3)
                pts.append(p.copy())
            tube_static('finger', pts, lambda u, r=r: r * (1 - 0.18 * u), seg=8, n=8, mats=s.skin, sub=1)
        # başparmak
        tb = V(-sx * 0.036 * hs, 0.035 * hs, -0.006 * hs)
        tcurl = {'relax': 0.4, 'open': 0.1, 'grip': 0.9}[kind]
        d = V(-sx * 0.75, 0.66, -0.25).normalized()
        pts = [tb]
        p = tb.copy()
        for j in range(3):
            dd = Matrix.Rotation(sx * tcurl * 0.6 * (j + 1), 3, 'Z') @ d
            dd = dd + V(0, 0, -0.25 * tcurl * j)
            p = p + dd.normalized() * 0.018 * hs
            pts.append(p.copy())
        tube_static('thumb', pts, lambda u: 0.010 * hs * (1 - 0.2 * u), seg=8, n=8, mats=s.skin, sub=1)
        h = merge(s.name + '_hand_%s_%d' % (kind, sx), REG[mark:])
        h.rotation_mode = 'QUATERNION'
        h.hide_render = kind != 'relax'
        add_sub(h, 1)
        return h

    def set_arm(s, sx, target, pole, fwd=None, dors=None, kind='relax', wrist=None):
        S_, E, W = s.ik(sx, target, pole)
        P = s.P
        sc = s.sc
        inner = s.chest.matrix_world @ V(sx * P['sh_x'] * 0.55, 0.0, P['sh_z'] - 0.02)
        fdir = (W - E).normalized()
        Wb = W - fdir * 0.012 * sc
        r0, r1, r2 = P['arm_r'] * sc, P['arm_r'] * 0.85 * sc, P['arm_r'] * 0.78 * sc

        def rad_(u):
            if u < 0.12:
                return r0 * (0.9 + 0.8 * u)
            if u < 0.55:
                return r0 + (r1 - r0) * (u - 0.12) / 0.43
            return r1 + (r2 - r1) * (u - 0.55) / 0.45 + (0.18 * r2 if u > 0.9 else 0.0) * (u - 0.9) / 0.1
        s.arms[sx].update([inner, S_, (S_ + E) / 2, E, (E + Wb) / 2, Wb], rad_, up=V(0, 0, 1))
        # el yönü
        f = Vector(fwd) if fwd is not None else fdir
        f = f.normalized()
        d = Vector(dors) if dors is not None else (V(0, 0, 1) - f * f.z)
        q = frame_quat(f, d)
        for k, h in s.hands[sx].items():
            h.hide_render = k != kind
            h.location = W - fdir * 0.006 * sc
            h.rotation_quaternion = q
        return W, q, E


# ============================================================================ Can ve Nadide
CAN_P = dict(scale=1.0, hip_z=0.11, chest_z=0.20, neck_z=0.24, neck_len=0.035, neck_r=0.036, R=0.102,
             jaw=0.30, hz=1.10, hx=0.93, nose=0.16, eye_r=0.0195, eye_x=0.37, eye_z=0.08, iris='#5a3a1e', brow='#2a1810',
             brow_w=0.0062, mouth_w=0.24, mouth_z=-0.50, lip_r=0.0026 / 0.102, lip='#b8705e', skin='#e8a27a',
             sh_x=0.175, sh_z=0.205, L1=0.25, L2=0.23, arm_r=0.045, hand=1.0)
NAD_P = dict(scale=0.96, hip_z=0.47, chest_z=0.20, neck_z=0.23, neck_len=0.03, neck_r=0.035, R=0.100,
             jaw=0.26, hz=1.06, hx=0.97, nose=0.20, eye_r=0.0175, eye_x=0.37, eye_z=0.07, iris='#4a3a2a', brow='#b8b4b0',
             brow_w=0.0052, mouth_w=0.23, mouth_z=-0.50, lip_r=0.0024 / 0.1, lip='#b0646a', skin='#f0c0a0',
             sh_x=0.17, sh_z=0.20, L1=0.25, L2=0.23, arm_r=0.047, hand=0.95)


def build_can():
    P = CAN_P
    can = Person('can', CAN_POS, CAN_YAW, P)
    R = P['R']
    HC = can.HC
    hairM = mat_hair('can_hairM', '#24160e', '#4a2c1a', scale=220.0, curly=True)
    MATS['can_hairM'] = hairM
    # kafa derisi + kıvırcık topaklar (tek mesh)
    mark = len(REG)
    blob('can_scalp', R * 1.04, sc=(0.97, 1.03, 1.06), seg=32, rings=20, mats=hairM, loc=HC + V(0, -0.006, 0.012),
         cut=lambda c: (c.y > 0.025 and c.z < 0.045) or c.z < -0.045 or (c.y > -0.03 and c.z < -0.01))
    rnd = random.Random(5)
    for k in range(120):
        a = rnd.uniform(0, 2 * pi); el = rnd.uniform(0.05, 1.45)
        p = V(cos(a) * cos(el) * 0.97, sin(a) * cos(el) * 1.04 - 0.02, sin(el) * 1.06) * (R * 1.02)
        if p.y > 0.02 * R / 0.1 and p.z < 0.45 * R:
            continue
        if p.z < -0.25 * R:
            continue
        rr = rnd.uniform(0.018, 0.028)
        ico('curl', rr, sub=2, mats=hairM, loc=HC + p + V(0, -0.004, 0.012),
            fn=lambda v: v.co.__imul__(1 + 0.12 * sin(v.co.x * 400) * sin(v.co.z * 380)))
    for k in range(7):     # alın perçemleri
        x = (-0.6 + k * 0.2) * R
        ico('curlf', 0.021, sub=2, mats=hairM, loc=HC + V(x, 0.80 * R - abs(x) * 0.5, 0.62 * R + 0.06 * R * (k % 2)))
    hair = merge('can_hair', REG[mark:], parent=can.hp, local=True)
    add_sub(hair, 1)
    # gövde: kapüşonlu sweatshirt
    hood = mat_cotton('can_hoodie', '#e0600c')
    hoodUV = mat_cotton('can_hoodieUV', '#e0600c', coord='UV')
    rib = mat_cotton('can_rib', '#cc560a', rib=True)
    mark = len(REG)

    def torso(v):
        z = v.co.z
        f = 1.0 + 0.10 * clamp(z / 0.2, -1, 1)     # omuz geniş, bel dar
        v.co.x *= f
        if z > 0.16:
            v.co.x *= 1 - (z - 0.16) * 1.8
    blob('can_torso', 0.2, sc=(0.88, 0.62, 1.15), fn=torso, mats=hood, parent=can.chest, loc=(0, 0, 0.02), seg=28, rings=18, sub=2)
    blob('can_belly', 0.2, sc=(0.85, 0.62, 0.6), mats=hood, parent=can.spine, loc=(0, 0, 0.06), seg=24, rings=14, sub=2)
    blob('can_pocket', 0.08, sc=(1.6, 0.25, 0.7), mats=hood, parent=can.spine, loc=(0, 0.118, 0.08), seg=16, rings=10, sub=1)
    blob('can_hem', 0.2, sc=(0.88, 0.64, 0.14), mats=rib, parent=can.spine, loc=(0, 0, -0.02), seg=24, rings=10, sub=1)
    # kapüşon (ense arkası yığılmış) + yaka
    blob('can_hood', 0.12, sc=(1.25, 0.75, 0.62), mats=hood, parent=can.chest, loc=(0, -0.10, 0.215), seg=20, rings=12, sub=2)
    tor = torus('can_collar', 0.072, 0.024, seg=28, rseg=10, mats=hood, parent=can.chest, loc=(0, 0.0, 0.225), sub=1)
    tor.rotation_euler = (rad(-14), 0, 0)
    tor.scale = (1.12, 1.0, 1.0)
    white = mat_simple('string', '#f2efe8', 0.6, sheen=0.3)
    for sx in (-1, 1):
        tube_static('can_str', [V(sx * 0.03, 0.085, 0.215), V(sx * 0.034, 0.125, 0.15), V(sx * 0.04, 0.13, 0.06)], 0.0035,
                    seg=6, mats=white, parent=can.chest, sub=0)
        blob('can_strtip', 0.0055, sc=(1, 1, 2.2), mats=white, parent=can.chest, loc=(sx * 0.04, 0.13, 0.05), seg=8, rings=6)
    merge('can_body', [o for o in REG[mark:] if o.parent == can.chest], parent=can.chest)
    merge('can_lower', [o for o in REG[mark:] if o.parent == can.spine], parent=can.spine)
    # bacaklar: bağdaş (kot), beyaz ayakkabı — kök uzayında sabit
    mark = len(REG)
    den = mat_denim('can_denim', coord='UV')
    shoe = mat_simple('shoeW', '#ecebe6', 0.5, sheen=0.2)
    sole = mat_simple('sole', '#d8d4cc', 0.6)
    for sx in (-1, 1):
        hip = V(sx * 0.09, 0.0, 0.10)
        knee = V(sx * 0.33, 0.20, 0.10)
        ank = V(-sx * 0.08, 0.32, 0.07)
        tube_static('can_leg', [hip, (hip + knee) / 2 + V(0, 0, 0.02), knee, (knee + ank) / 2 + V(0, 0.03, 0.01), ank],
                    lambda u: 0.068 - 0.022 * u, seg=14, n=20, mats=den, sub=1)
        sh = blob('can_shoe', 0.05, sc=(0.85, 1.7, 0.75), mats=shoe, loc=ank + V(-sx * 0.04, 0.03, -0.025), seg=18, rings=12, sub=1)
        sh.rotation_euler = (0, rad(-sx * 50), rad(sx * 70))
    blob('can_hips', 0.17, sc=(1.0, 0.85, 0.55), mats=den, loc=(0, 0.0, 0.09), seg=20, rings=12, sub=1)
    m = merge('can_legs', REG[mark:], parent=None)
    m.parent = can.root
    can.build_arms(hoodUV)
    # kol ağızları (rib manşet) el nesnelerine bağlı
    for sx in (-1, 1):
        for k, h in can.hands[sx].items():
            c = torus('cuff', 0.036, 0.011, seg=20, rseg=8, mats=rib, parent=h, loc=(0, -0.004, 0), sub=1)
            c.rotation_euler = (rad(90), 0, 0)
            REG.remove(c)
    # kalem (sağ el) + defter
    penM = mat_simple('pen', '#1f4fa0', 0.25, coat=0.6)
    pen = empty('pen')
    pen.rotation_mode = 'QUATERNION'
    tube_static('penb', [V(0, -0.06, 0), V(0, 0.08, 0)], 0.0045, seg=10, mats=penM, parent=pen, sub=1)
    blob('pentip', 0.0045, sc=(1, 2.2, 1), mats=mat_simple('pentipM', '#c8c8c8', 0.3, metal=1.0), parent=pen, loc=(0, 0.085, 0), seg=10, rings=6)
    merge('penmesh', [o for o in REG if o.parent == pen], parent=pen)
    S['pen'] = pen
    nb = empty('notebook')
    nb.rotation_mode = 'QUATERNION'
    coverM = mat_simple('nbcover', '#2a6a5a', 0.5, sheen=0.2)
    paper = mat_paper('nbpaper')
    rbox('nb_c', (0.21, 0.29, 0.006), r=0.003, mats=coverM, parent=nb, loc=(0, 0, 0.003))
    rbox('nb_p', (0.20, 0.28, 0.008), r=0.002, seg=1, mats=paper, parent=nb, loc=(0, 0, 0.009))
    tube_static('nb_spiral', [V(-0.10, -0.14, 0.009), V(-0.10, 0.14, 0.009)], 0.004, seg=6, mats=mat_simple('wire', '#9a9a9a', 0.3, metal=1.0),
                parent=nb, sub=0)
    # yazı karalaması (mürekkep çizgisi)
    ink = mat_simple('ink', '#1a2a6a', 0.5)
    pts = [V(-0.06 + 0.012 * k, 0.05 + 0.004 * sin(k * 1.7), 0.0135) for k in range(10)]
    tube_static('nb_ink', pts, 0.0009, seg=4, mats=ink, parent=nb, sub=0)
    pts = [V(-0.06 + 0.012 * k, 0.02 + 0.004 * sin(k * 2.3), 0.0135) for k in range(8)]
    tube_static('nb_ink2', pts, 0.0009, seg=4, mats=ink, parent=nb, sub=0)
    merge('nbmesh', [o for o in REG if o.parent == nb], parent=nb)
    S['notebook'] = nb
    return can


def build_nadide():
    P = NAD_P
    nad = Person('nadide', CHAIR_C + yaw_facing(CHAIR_YAW) * 0.06, CHAIR_YAW, P)
    R = P['R']
    HC = nad.HC
    hairM = mat_hair('nadide_hairM', '#8a8784', '#cdc9c4', scale=420.0)
    MATS['nadide_hairM'] = hairM
    mark = len(REG)

    def sweep(v):
        v.co.y -= 0.004 * max(0, v.co.z) / R
    blob('nad_scalp', R * 1.045, sc=(0.99, 1.04, 1.06), seg=32, rings=20, mats=hairM, loc=HC + V(0, -0.008, 0.012), fn=sweep,
         cut=lambda c: (c.y > 0.0 and c.z < 0.035) or c.z < -0.06 or (c.y > -0.04 and c.z < -0.01))
    # geriye taranmış tutamlar (alından topuza)
    for k in range(13):
        xk = (-0.84 + 0.14 * k)
        pts = []
        for j in range(7):
            u = j / 6
            phi = 0.42 + 1.75 * u
            d = V(xk * (1 - 0.75 * u) * 1.05, cos(phi), sin(phi) * 1.04 - 0.08 * abs(xk) * (1 - u))
            pts.append(HC + V(0, -0.008, 0.012) + d.normalized() * (R * (1.075 + 0.015 * sin(u * pi))))
        tube_static('nad_lock', pts, lambda u: R * (0.10 + 0.04 * sin(pi * u)) * (0.7 + 0.3 * (1 - abs(xk))), seg=8, n=14, mats=hairM, sub=1)
    # yanlarda dalgalı kabarıklık
    for sx in (-1, 1):
        blob('nad_side', R * 0.42, sc=(0.6, 1.2, 0.9), mats=hairM, loc=HC + V(sx * 0.86 * R, -0.12 * R, 0.25 * R), seg=16, rings=10)
    # topuz + sarım
    blob('nad_bun', 0.055, sc=(1.0, 0.95, 0.85), mats=hairM, loc=HC + V(0, -0.55 * R, 1.02 * R), seg=24, rings=14)
    tr = torus('nad_bunwrap', 0.048, 0.012, seg=24, rseg=8, mats=hairM, loc=HC + V(0, -0.50 * R, 0.92 * R))
    tr.rotation_euler = (rad(-30), 0, 0)
    pin = mat_simple('hairpin', '#2a2a2a', 0.3, metal=1.0)
    tube_static('pin', [HC + V(-0.05, -0.62 * R, 1.06 * R), HC + V(0.05, -0.58 * R, 1.12 * R)], 0.0018, seg=6, mats=pin, sub=0)
    hair = merge('nad_hair', REG[mark:], parent=nad.hp, local=True)
    add_sub(hair, 1)
    # gözlük: yuvarlak tel çerçeve + camlar
    mark = len(REG)
    gold = mat_simple('glassframe', '#8a6a3a', 0.25, metal=1.0)
    lens = mat_lens('lens')
    for sx in (-1, 1):
        ex = sx * P['eye_x'] * R
        sp = nad.surf(ex, P['eye_z'] * R)
        c = HC + V(ex, sp.y + 0.011, P['eye_z'] * R - 0.002)
        tr = torus('gl_rim', 0.026, 0.0022, seg=32, rseg=6, mats=gold, loc=c)
        tr.rotation_euler = (rad(90), 0, 0)
        blob('gl_lens', 0.0255, sc=(1, 0.06, 1), mats=lens, loc=c, seg=24, rings=10)
        tube_static('gl_temple', [c + V(sx * 0.026, 0, 0.004), c + V(sx * 0.03, -0.03, 0.006),
                                  HC + V(sx * 0.98 * R * P['hx'], -0.1 * R, 0.0)], 0.0018, seg=6, mats=gold, sub=0)
    cL = HC + V(-P['eye_x'] * R, nad.surf(0, P['eye_z'] * R).y + 0.012, P['eye_z'] * R)
    tube_static('gl_bridge', [cL + V(0.026, 0, 0.004), HC + V(0, nad.surf(0, P['eye_z'] * R).y + 0.006, P['eye_z'] * R + 0.008),
                              cL + V(2 * P['eye_x'] * R - 0.026, 0, 0.004)], 0.0018, seg=6, mats=gold, sub=0)
    gl = merge('nad_glasses', REG[mark:], parent=nad.hp, local=True)
    # gövde: elbise + mor hırka (önü açık)
    dress = mat_dots('dress')
    dressUV = mat_dots('dressUV', coord='UV', spacing=0.034)
    card = mat_knit('cardigan', '#5e3a78')
    cardUV = mat_knit('cardiganUV', '#5e3a78', coord='UV')
    mark = len(REG)

    def torso(v):
        z = v.co.z
        if z > 0.15:
            v.co.x *= 1 - (z - 0.15) * 1.6
        if v.co.y > 0 and z < 0.05:
            v.co.y *= 1.12         # göbek/göğüs dolgun
    blob('nad_torso', 0.2, sc=(0.88, 0.64, 1.1), fn=torso, mats=dress, parent=nad.chest, loc=(0, 0, 0.0), seg=28, rings=18, sub=2)

    def cardfn(v):
        torso(v)
    blob('nad_card', 0.212, sc=(0.88, 0.66, 1.1), fn=cardfn, mats=card, parent=nad.chest, loc=(0, -0.004, 0.0), seg=28, rings=18, sub=2,
         cut=lambda c: c.y > 0.07 and abs(c.x) < 0.055 + 0.25 * max(0, 0.1 - c.z) * 0.0 and c.z < 0.22)
    # hırka kenar bandı + düğmeler
    for sx in (-1, 1):
        tube_static('nad_band', [V(sx * 0.055, 0.125, -0.20), V(sx * 0.058, 0.14, 0.0), V(sx * 0.05, 0.12, 0.14), V(sx * 0.07, 0.07, 0.24)],
                    0.012, seg=8, mats=card, parent=nad.chest, sub=1, flat=0.6)
    for k in range(3):
        blob('nad_btn', 0.008, sc=(1, 0.4, 1), mats=mat_simple('button', '#d8c8a8', 0.3, coat=0.8), parent=nad.chest,
             loc=(-0.066, 0.147, -0.12 + k * 0.08), seg=10, rings=6)
    # beyaz yaka
    tor = torus('nad_collar', 0.060, 0.007, seg=28, rseg=8, mats=mat_cotton('collar', '#ece6da'), parent=nad.chest, loc=(0, 0.01, 0.215), sub=1)
    tor.rotation_euler = (rad(-18), 0, 0)
    merge('nad_body', [o for o in REG[mark:] if o.parent == nad.chest], parent=nad.chest)
    # kalça + oturur bacaklar (elbise kucakta, çorap, ayakkabı)
    mark = len(REG)
    blob('nad_hips', 0.2, sc=(1.0, 0.85, 0.5), mats=dress, loc=(0, 0.0, 0.47), seg=24, rings=14, sub=2)
    stock = mat_simple('stocking', '#5e4a44', 0.55, sheen=0.6, sheen_r=0.3)
    shoe = mat_simple('shoeB', '#3a2418', 0.35, coat=0.5)
    for sx in (-1, 1):
        hip = V(sx * 0.09, 0.0, 0.47)
        knee = V(sx * 0.10, 0.40, 0.48)
        ank = V(sx * 0.11, 0.48, 0.08)
        tube_static('nad_thigh', [hip, (hip + knee) / 2, knee + V(0, 0.02, 0)], lambda u: 0.085 - 0.01 * u, seg=14, n=10, mats=dressUV, sub=1)
        tube_static('nad_shin', [knee + V(0, -0.01, -0.02), (knee + ank) / 2, ank], lambda u: 0.048 - 0.014 * u, seg=12, n=10, mats=stock, sub=1)
        blob('nad_shoe', 0.045, sc=(0.9, 1.7, 0.7), mats=shoe, loc=ank + V(0, 0.04, -0.045), seg=16, rings=10, sub=1)
    # elbise eteği diz önünde (kucak örtüsü) + dizden aşağı sarkan etek
    blob('nad_lap', 0.2, sc=(1.05, 1.1, 0.25), mats=dress, loc=(0, 0.22, 0.52), seg=24, rings=12, sub=1)

    def drape(v):
        u = clamp((0.12 - v.co.z) / 0.30, 0, 1)          # alta doğru genişler, dalgalanır
        v.co.x *= 1 + 0.25 * u
        v.co.y += 0.02 * sin(v.co.x * 40) * u
    rbox('nad_skirt', (0.36, 0.07, 0.34), r=0.03, mats=dress, loc=(0, 0.475, 0.375), fn=drape, sub=1)
    legs = merge('nad_legs', REG[mark:])
    legs.parent = nad.root
    nad.build_arms(cardUV)
    # örgü: iki şiş + örülen parça + yumak (kucakta)
    needleM = mat_simple('needle', '#c0c4c8', 0.2, metal=1.0)
    yarn = mat_knit('yarn', '#2e8a8a', s=1.2)
    nd = {}
    for sx in (-1, 1):
        e = empty('needle%d' % sx)
        e.rotation_mode = 'QUATERNION'
        tube_static('nd', [V(0, -0.02, 0), V(0, 0.22, 0)], 0.0024, seg=6, mats=needleM, parent=e, sub=0)
        blob('ndtip', 0.0055, mats=needleM, parent=e, loc=(0, -0.022, 0), seg=8, rings=6)
        nd[sx] = merge('needlemesh%d' % sx, [o for o in REG if o.parent == e], parent=e)
        nd[sx] = e
    piece = rbox('knitpiece', (0.16, 0.012, 0.11), r=0.005, mats=yarn, parent=nd[1], loc=(0, 0.06, -0.06), sub=1,
                 fn=lambda v: setattr(v.co, 'y', v.co.y + 0.012 * sin(v.co.x * 30)))
    REG.remove(piece)
    S['needles'] = nd
    ball = ico('yarnball', 0.045, sub=3, mats=yarn, loc=(0, 0, 0))
    REG.remove(ball)
    ball.parent = nad.root
    ball.location = (0.24, 0.30, 0.58)
    return nad


# ============================================================================ Pırıl
PR = 0.085         # gövde yarıçapı
PH_ = 0.235        # gövde yüksekliği


def cyl_wrap(u, z, dr=0.0):
    """Ekran yüzeyi: silindirde ön (-y) noktası; u = yay uzunluğu (sağ +)."""
    r = PR + dr
    a = u / r
    return V(r * sin(a), -r * cos(a), z)


def build_piril():
    P = {}
    root = empty('piril', loc=PIR_POS, rot=(0, 0, PIR_YAW))
    P['root'] = root
    body = empty('p_body', parent=root)
    P['body'] = body
    metal = mat_metal_brushed('p_metal', '#7f8ea8', 0.3)
    grille = mat_grille('p_grille', '#55657e')
    dark = mat_simple('p_dark', '#14161c', 0.4, coat=0.3)
    # gövde profili (yuvarlatılmış silindir): metal alt/üst bantlar, ortada kumaş
    prof = [(0.0, 0.0), (0.070, 0.0), (0.080, 0.004), (0.084, 0.012), (0.085, 0.024), (0.085, 0.032), (0.0852, 0.04),
            (0.0852, 0.19), (0.085, 0.198), (0.085, 0.206), (0.084, 0.222), (0.080, 0.231), (0.070, PH_), (0.0, PH_)]

    def mfn(z, k):
        return 1 if 0.036 < z < 0.196 else 0
    lathe('p_shell', prof, seg=48, mats=[metal, grille], mat_fn=mfn, parent=body, sub=2)
    # ekran: kavisli yuvarlak köşeli panel (silindire sarılı)
    Wd, Hd, rc = 0.105, 0.11, 0.022
    zc = 0.117

    def outline(n=48):
        pts = []
        for k in range(n):
            a = 2 * pi * k / n
            cx, cz = cos(a), sin(a)
            # yuvarlatılmış dikdörtgen (süperelips)
            ex = 4.0
            r = (abs(cx) ** ex + abs(cz) ** ex) ** (-1 / ex)
            pts.append((cx * r * Wd / 2, cz * r * Hd / 2))
        return pts
    OL = outline()
    bm = bmesh.new()
    rings = []
    K = 6
    for j in range(1, K + 1):
        f = j / K
        rings.append([bm.verts.new(cyl_wrap(x * f, zc + z * f, 0.0028)) for x, z in OL])
    c = bm.verts.new(cyl_wrap(0, zc, 0.0028))
    n = len(OL)
    for k in range(n):
        bm.faces.new((c, rings[0][k], rings[0][(k + 1) % n]))
    for j in range(K - 1):
        for k in range(n):
            k2 = (k + 1) % n
            bm.faces.new((rings[j][k], rings[j + 1][k], rings[j + 1][k2], rings[j][k2]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    scr = _finish('p_screen', bm, mats=mat_screen('p_screen'), parent=body, sub=1)
    REG.remove(scr)
    # çerçeve (bezel) tüpü
    pts = [cyl_wrap(x * 1.03, zc + z * 1.03, 0.0025) for x, z in OL] + [cyl_wrap(OL[0][0] * 1.03, zc + OL[0][1] * 1.03, 0.0025)]
    bz = tube_static('p_bezel', pts, 0.0035, seg=8, n=64, mats=dark, parent=body, sub=1, caps=False)
    REG.remove(bz)
    # üst halka (emissive) + difüzör + fener merceği
    ringM = mat_emit('p_ringE', hexrgb('#5ff2ff'), 6.0)
    ring = torus('p_ring', 0.066, 0.0075, seg=48, rseg=10, mats=ringM, parent=body, loc=(0, 0, PH_ - 0.002), sub=1)
    REG.remove(ring)
    ring.visible_shadow = False
    lathe('p_topcap', [(0.0, PH_ + 0.001), (0.055, PH_ + 0.001), (0.056, PH_ + 0.006), (0.0, PH_ + 0.009)], seg=40, mats=dark, parent=body)
    lensE = mat_emit('p_lensE', (1, 1, 1), 0.0)
    ln = lathe('p_lens', [(0.0, PH_ + 0.0115), (0.018, PH_ + 0.0095), (0.02, PH_ + 0.008)], seg=24, mats=lensE, parent=body)
    REG.remove(ln)
    ln.visible_shadow = False
    rimc = torus('p_lensrim', 0.021, 0.003, seg=24, rseg=6, mats=metal, parent=body, loc=(0, 0, PH_ + 0.009))
    # ayaklar
    rbm = mat_simple('rubber', '#101010', 0.8)
    for k in range(3):
        a = 2 * pi * k / 3 + 0.5
        blob('p_foot', 0.012, sc=(1, 1, 0.4), mats=rbm, parent=body, loc=(0.06 * cos(a), 0.06 * sin(a), 0.001), seg=10, rings=6)
    merge('p_bodymesh', [o for o in REG if o.parent == body and o.type == 'MESH'], parent=body)
    # ---- ekran yüzü (emissive şekiller, silindire sarılı)
    faceM = mat_emit('p_faceE', hexrgb('#8ff6ff'), 4.0)
    P['faceM'] = faceM
    face = empty('p_face', parent=body)
    P['face'] = face
    D = 0.0042

    def flat_shape(name, pts2, cx, cz):
        """2B kapalı çokgen (yerel x,z; merkez cx,cz) -> silindir yüzeyine sarılı yelpaze."""
        bm = bmesh.new()
        cen = bm.verts.new(cyl_wrap(cx, cz, D))
        ring_ = [bm.verts.new(cyl_wrap(cx + x, cz + z, D)) for x, z in pts2]
        n = len(ring_)
        for k in range(n):
            bm.faces.new((cen, ring_[k], ring_[(k + 1) % n]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        ob = _finish(name, bm, mats=faceM, parent=face, smooth=False)
        REG.remove(ob)
        ob.visible_shadow = False
        return ob

    def stroke(name, pts2, w):
        """2B açık çizgi (yuvarlak uçlu şerit) -> sarılı."""
        bm = bmesh.new()
        n = len(pts2)
        L, Rr = [], []
        for i, (x, z) in enumerate(pts2):
            a = pts2[max(i - 1, 0)]; b = pts2[min(i + 1, n - 1)]
            dx, dz = b[0] - a[0], b[1] - a[1]
            ln_ = math.hypot(dx, dz) or 1.0
            nx, nz = -dz / ln_ * w / 2, dx / ln_ * w / 2
            L.append(bm.verts.new(cyl_wrap(x + nx, z + nz, D)))
            Rr.append(bm.verts.new(cyl_wrap(x - nx, z - nz, D)))
        for i in range(n - 1):
            bm.faces.new((L[i], Rr[i], Rr[i + 1], L[i + 1]))
        for (x, z), sgn in ((pts2[0], -1), (pts2[-1], 1)):      # yuvarlak uçlar
            c_ = bm.verts.new(cyl_wrap(x, z, D))
            cap = [bm.verts.new(cyl_wrap(x + w / 2 * cos(a), z + w / 2 * sin(a), D)) for a in [2 * pi * k / 12 for k in range(12)]]
            for k in range(12):
                bm.faces.new((c_, cap[k], cap[(k + 1) % 12]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        ob = _finish(name, bm, mats=faceM, parent=face, smooth=False)
        REG.remove(ob)
        ob.visible_shadow = False
        return ob
    ex, ez = 0.024, zc + 0.014
    P['eyes'] = {}
    for sx in (-1, 1):
        e = {}
        piv = empty('p_eyeP%d' % sx, parent=face, loc=(0, 0, 0))
        # hap göz (dikey yuvarlak dikdörtgen)
        pill = [(0.0075 * cos(a), 0.0125 * sin(a) * (1 + 0.25 * abs(sin(a)) ** 6)) for a in [2 * pi * k / 28 for k in range(28)]]
        e['pill'] = flat_shape('p_pill', pill, sx * ex, ez)
        star = []
        for k in range(10):
            a = pi / 2 + 2 * pi * k / 10
            r = 0.014 if k % 2 == 0 else 0.0062
            star.append((r * cos(a), r * sin(a)))
        e['star'] = flat_shape('p_star', star, sx * ex, ez)
        e['happy'] = stroke('p_happy', [(sx * ex + 0.011 * cos(a), ez - 0.004 + 0.009 * sin(a)) for a in [pi * k / 10 for k in range(11)]], 0.0042)
        e['line'] = stroke('p_eline', [(sx * ex - 0.009, ez - 0.001), (sx * ex + 0.009, ez - 0.001)], 0.0042)
        e['brow'] = stroke('p_brow', [(sx * ex - 0.010, ez + 0.022), (sx * ex + 0.010, ez + 0.022)], 0.003)
        P['eyes'][sx] = e
    mz = zc - 0.03
    P['m_smile'] = stroke('p_msmile', [(0.018 * cos(a), mz + 0.004 + 0.011 * sin(a)) for a in [pi + 0.3 + k * (pi - 0.6) / 14 for k in range(15)]], 0.0042)
    P['m_small'] = stroke('p_msmall', [(0.009 * cos(a) + 0.003, mz + 0.002 + 0.005 * sin(a)) for a in [pi + 0.4 + k * (pi - 0.8) / 10 for k in range(11)]], 0.0036)
    grin = [(0.020 * cos(a), mz + 0.006 + 0.016 * sin(a)) for a in [pi + k * pi / 20 for k in range(21)]]
    P['m_grin'] = flat_shape('p_mgrin', [(x, z - mz) for x, z in grin] + [(0.012, 0.006), (-0.012, 0.006)], 0, mz)
    P['m_flat'] = stroke('p_mflat', [(-0.012, mz), (0.012, mz)], 0.0038)
    P['m_open'] = flat_shape('p_mopen', [(0.012 * cos(a), 0.008 * sin(a)) for a in [2 * pi * k / 24 for k in range(24)]], 0, mz)
    P['m_open'].location = (0, 0, 0)
    P['mz'] = mz
    # halka ışığı + fener spotu + disko spotları
    ld = bpy.data.lights.new('L_ring', 'POINT')
    ld.shadow_soft_size = 0.06
    ld.energy = 0.0
    ob = bpy.data.objects.new('L_ring', ld)
    COL.objects.link(ob)
    ob.parent = body
    ob.location = (0, -0.02, PH_ + 0.02)
    LIGHTS['ring'] = ob
    ld = bpy.data.lights.new('L_screen', 'AREA')
    ld.shape = 'RECTANGLE'
    ld.size = 0.09
    ld.size_y = 0.09
    ld.energy = 0.0
    ob = bpy.data.objects.new('L_screen', ld)
    COL.objects.link(ob)
    ob.parent = body
    ob.location = (0, -PR - 0.012, zc)
    ob.rotation_euler = (rad(-90), 0, 0)      # -Z yerel -> -Y (ekrandan dışarı)
    LIGHTS['screen'] = ob
    ld = bpy.data.lights.new('L_fener', 'SPOT')
    ld.spot_size = rad(17)
    ld.spot_blend = 0.18
    ld.shadow_soft_size = 0.012
    ld.color = kelvin(6500)
    ld.energy = 0.0
    ob = bpy.data.objects.new('L_fener', ld)
    COL.objects.link(ob)
    ob.rotation_mode = 'QUATERNION'
    LIGHTS['fener'] = ob
    disco = []
    for k in range(12):
        ld = bpy.data.lights.new('L_disco%d' % k, 'SPOT')
        ld.spot_size = rad(9 + 3 * (k % 3)) if k < 9 else rad(15)
        ld.spot_blend = 0.25
        ld.shadow_soft_size = 0.004
        ld.energy = 0.0
        ob = bpy.data.objects.new('L_disco%d' % k, ld)
        COL.objects.link(ob)
        ob.rotation_mode = 'QUATERNION'
        disco.append(ob)
    LIGHTS['disco'] = disco
    S['P'] = P


# ============================================================================ ışık durumu (t'nin sürekli fonksiyonu)
C_CYAN = hexrgb('#4ff0ff')
C_MAG = hexrgb('#ff2fb4')
C_YEL = hexrgb('#ffd21e')
C_AMBER = hexrgb('#ff9a3a')
PAL = [C_MAG, C_CYAN, C_YEL]


def pal(x):
    x = x % 1.0 * 3
    i = int(x)
    f = sstep(x - i)
    return mixc(PAL[i % 3], PAL[(i + 1) % 3], f)


def light_state(t):
    st = {}
    ceil_off = WT(0, 'lütfen', 1.0) + 0.12
    st['ceil'] = 1.0 - sstep((t - ceil_off) / 0.2)
    # disko: "Hemen" ile kıpırdanır, "Disko" ile tam; çekim 5'te "Karanlık"a kadar söner
    d_on = sstep((t - WT(1, 'disko')) / 0.25)
    pre = 0.25 * win(t, WT(1, 'hemen'), WT(1, 'disko'), 0.15)
    d_off = sstep((t - WT(4, 'daha')) / max(WT(4, 'karanlık') - WT(4, 'daha'), 0.3))
    st['disco'] = max(d_on, pre) * (1 - d_off)
    # fener
    f_on = sstep((t - WT(6, 'fener')) / 0.12)
    click = WT(7, 'yakarım', 0.55)
    st['click'] = click
    f_off = sstep((t - click - 0.25) / 0.25)
    st['fener'] = f_on * (1 - f_off)
    # abajur (tık: 0.1 sn ısınma)
    st['lamp'] = sstep((t - click) / 0.1)
    # halka: camgöbeği -> disko renkleri -> zayıf camgöbeği -> beyaz (fener) -> sönük kehribar
    dark_ring = 1 - sstep((t - WT(4, 'karanlık')) / 0.35)
    ring_col = C_CYAN
    ring_k = 1.0 + 0.8 * (1 - st['ceil']) * (t < T(1, 0))
    if st['disco'] > 0:
        ring_col = mixc(C_CYAN, pal(0.9 * t), st['disco'])
    ring_k = ring_k * (0.25 + 0.75 * dark_ring) if t >= T(4, 0) else ring_k
    ring_col = mixc(ring_col, (1, 1, 1), st['fener'] * 0.7)
    amber = sstep((t - click - 0.2) / 0.5)
    ring_col = mixc(ring_col, C_AMBER, amber)
    ring_k = lerp(ring_k, 0.35, amber)
    # final: halka bir kez sönük-parlak
    ring_k += 0.9 * win(t, T(9, 0.50), T(9, 0.60), 0.08) * amber
    if T(1, 0) <= t < T(4, 0):
        ring_k = 1.2 + 0.5 * st['disco'] * (0.5 + 0.5 * sin(2 * pi * 2.0 * t))
    st['ring_col'] = ring_col
    st['ring_k'] = ring_k
    # pozlama (EV): karanlıkta yüzler okunur kalsın; sonda kararma
    dark = (1 - st['ceil']) * (1 - st['disco']) * (1 - st['fener']) * (1 - st['lamp'])
    ev = 0.0 + 0.9 * (1 - st['ceil']) * (1 - st['lamp']) + 1.1 * dark - 0.9 * st['fener'] + 0.6 * st['lamp']
    ev -= 9.0 * sstep((t - T(9, 0.82)) / (T(9, 1.0) - T(9, 0.82))) ** 1.5
    st['ev'] = ev
    st['vol'] = 0.035 * st['disco'] + 0.045 * st['fener']
    # disko açısı (sürekli: hızlanan dönüş = ω integrali)
    w0, w1 = 0.35, 1.1
    ts = WT(1, 'disko')
    st['disco_a'] = 2 * pi * (w0 * t + (w1 - w0) * 0.6 * isstep((t - ts) / 0.6))
    return st


def apply_lights(t, i, st, pir_root):
    ce = LIGHTS['ceil'].data
    ce.energy = 380.0 * st['ceil']
    LIGHTS['ceil_up'].data.energy = 40.0 * st['ceil']
    NODES['bulbE'].inputs['Strength'].default_value = 12.0 * st['ceil']
    LIGHTS['win'].data.energy = 34.0
    NODES['sky'].inputs['Strength'].default_value = 1.0
    lv = st['lamp']
    LIGHTS['lamp_pt'].data.energy = 22.0 * lv
    LIGHTS['lamp_dn'].data.energy = 28.0 * lv
    LIGHTS['lamp_up'].data.energy = 14.0 * lv
    NODES['lbulbE'].inputs['Strength'].default_value = 25.0 * lv
    NODES['shade_k'].inputs[1].default_value = 1.6 * lv
    # halka
    rc, rk = st['ring_col'], st['ring_k']
    NODES['p_ringE'].inputs['Color'].default_value = (*rc, 1)
    NODES['p_ringE'].inputs['Strength'].default_value = 8.0 * rk
    rl = LIGHTS['ring'].data
    rl.color = rc
    rl.energy = 2.2 * rk
    # fener
    fv = st['fener']
    fl = LIGHTS['fener']
    fl.data.energy = 260.0 * fv
    NODES['p_lensE'].inputs['Strength'].default_value = 60.0 * fv
    top = pir_root.matrix_world @ V(0, 0, PH_ + 0.024)
    fl.location = top
    tgt = S.get('fener_tgt', top + V(0, -1, 0.2))
    fl.rotation_quaternion = (tgt - top).to_track_quat('-Z', 'Y')
    # disko spotları: halkadan dönen renkli koniler (renk ve açı t'nin sürekli fonksiyonu)
    dv = st['disco']
    a0 = st['disco_a']
    for k, ob in enumerate(LIGHTS['disco']):
        ld = ob.data
        if k < 9:      # Pırıl halkasından
            az = a0 * (1 if k % 2 == 0 else -0.8) + 2 * pi * k / 9
            el = rad(12 + 26 * ((k * 0.37) % 1.0)) + 0.18 * sin(1.3 * a0 + k)
            ob.location = top + V(0, 0, 0.01)
        else:          # tavandan (sarkıt lambanın altından): yüzlerin çevresinde dolaşan lekeler
            ob.location = V(0.0, 1.45, 1.86)
            hc = S['heads'][k - 9]
            ph = 0.55 * a0 + 2.1 * (k - 9)
            tg = hc + V(0.32 * cos(ph), 0.32 * sin(ph), 0.10 * sin(1.7 * ph))
            d = (tg - ob.location).normalized()
            ob.rotation_quaternion = d.to_track_quat('-Z', 'Y')
            beat = 0.6 + 0.4 * sin(2 * pi * 2.0 * t + k * 1.3)
            ld.color = pal(k / 3.0 + 0.45 * t)
            ld.energy = 70.0 * dv * beat
            continue
        d = V(cos(az) * cos(el), sin(az) * cos(el), sin(el))
        ob.rotation_quaternion = d.to_track_quat('-Z', 'Y')
        beat = 0.6 + 0.4 * sin(2 * pi * 2.0 * t + k * 1.3)
        ld.color = pal(k / 3.0 + 0.45 * t)
        ld.energy = (55.0 if k < 9 else 90.0) * dv * beat
    # hacim yoğunluğu
    vol = S['vol']
    dens = st['vol'] if int(OPT['vol']) else 0.0
    vol.hide_render = dens < 0.002
    NODES['vol'].inputs['Density'].default_value = dens
    # pozlama
    bpy.context.scene.view_settings.exposure = st['ev'] + float(OPT['exp'])


# ============================================================================ animasyon
def blink_val(name, t):
    rnd = random.Random({'can': 11, 'nadide': 23, 'piril': 37}[name])
    tb = rnd.uniform(0.6, 2.0)
    v = 0.0
    while tb < TOTAL + 1:
        u = (t - tb) / 0.16
        if 0 <= u <= 1:
            v = max(v, 1 - abs(2 * u - 1))
        tb += rnd.uniform(2.0, 4.2)
    return min(1.0, v * 1.7)


def apply(tr):
    t, widx = warp(tr)
    i = shot_index(t)
    can, nad = S['can'], S['nadide']
    st = light_state(t)
    S['st'] = st
    S['t'] = t
    # ---- kim konuşuyor
    talk = {'can': 0.0, 'nadide': 0.0, 'piril': 0.0}
    env = {'can': 0.0, 'nadide': 0.0, 'piril': 0.0}
    for s0, s1, camn, spk, text, a, b in SHOTS:
        if spk and a <= t <= b:
            talk[spk] = speech_open(text, a, b, t)
        if spk:
            env[spk] = max(env[spk], win(t, a, b, 0.12))
    if RETIME is not None:
        talk = {k: 0.0 for k in talk}
        sh = RETIME['shots'][widx]
        spk = SHOTS[widx][3]
        m = RETIME.get('mouth', {}).get(str(widx)) or []
        if spk and m and sh['na'] <= tr <= sh['nb'] + 0.1:
            k = int(round((tr - sh['na']) * FPS))
            talk[spk] = m[min(max(k, 0), len(m) - 1)]
    S['talk'] = talk
    S['heads'] = [S['nadide'].pos0 + V(0, 0, 1.02), S['can'].pos0 + V(0, 0, 0.66), PIR_POS + V(-0.6, 0.4, 0.3)]
    PIRF = PIR_POS + V(0, 0, 0.12)                       # Pırıl yüz merkezi
    LAMPH = LAMP_POS + V(0, 0, 0.45)
    can.place()
    nad.place()
    bpy.context.view_layer.update()
    CANH = can.head_world()
    NADH = nad.head_world()
    camloc = S['cam'].location.copy()

    # ================= NADİDE
    # bakış: Pırıl (çoğunlukla) / kamera (çekim 4 sonu) / abajur (çekim 8 sonu) / örgü (çekim 10)
    KNIT = nad.root.matrix_world @ V(0.0, 0.34, 0.62)
    look = track(t, [(0, PIRF + V(0, 0, 0.1)), (T(0, 0.15), PIRF, 0.4),
                     (T(3, 0), PIRF, 0.1), (WT(3, 'huzur', -0.2), camloc_of(3), 0.5),
                     (T(4, 0), PIRF, 0.1), (T(7, 0), PIRF, 0.1), (WT(7, 'abajuru', 0.2), LAMPH, 0.35),
                     (st['click'] + 0.5, PIRF, 0.5), (T(9, 0.0), KNIT, 0.2), (T(9, 0.55), PIRF + V(0, 0, 0.1), 0.4),
                     (T(9, 0.75), KNIT, 0.4)])
    reach = win(t, WT(7, 'abajuru', 0.3), st['click'] + 0.55, 0.35)
    lean = -0.30 * reach
    tw, hy, hp, gx, gz = nad.aim(look, lean)
    e = env['nadide']
    hy += 0.02 * sin(2 * pi * 0.9 * t) * e
    hp += 0.03 * sin(2 * pi * 1.9 * t) * e
    # ifade
    glare = max(st['ceil'] * (t < T(1, 0)), 0.9 * st['fener'] * (i == 7))
    huz = WT(3, 'huzur', -0.1)
    calm_close = win(t, huz, T(3, 0.97), 0.45) if i == 3 else 0.0
    breath = 1.0 + 2.5 * win(t, huz, T(3, 1.0), 0.5) * (i == 3)
    smile = 0.25 + 0.55 * sstep((t - T(9, 0.15)) / 0.5) * (i == 9) + 0.3 * (i == 8)
    nmouth = talk['nadide']
    browR = 0.9 * (i == 3) * sstep((t - T(3, 0.05)) / 0.3) + 0.2 * glare
    browL = -0.25 * glare + 0.1 * (i == 3)
    sq = 0.75 * glare
    nad.pose(t, lean=lean, twist=tw, hyaw=hy, hpitch=hp, gx=gx * (1 - calm_close), gz=gz, mouth=nmouth, smile=smile * (1 - 0.6 * glare),
             frown=0.25 * glare, blink=max(blink_val('nadide', t) * (1 - calm_close), calm_close * 0.92), squint=sq,
             browL=browL, browR=browR, browin=0.5 * glare, breath=breath)

    # ================= CAN
    NB_TABLE = V(TABLE_C.x - 0.05, TABLE_C.y + 0.17, TABLE_TOP + 0.002)
    lookc = track(t, [(0, NB_TABLE + V(0, 0, 0.0)), (T(0, 0.55), PIRF, 0.4), (T(0, 0.9), NB_TABLE, 0.4),
                      (T(2, 0), PIRF, 0.15), (WT(2, 'ödev', -0.1), NB_TABLE + V(0.05, -0.05, 0.25), 0.25), (SP(2, 0.95), PIRF, 0.3),
                      (T(4, 0), PIRF, 0.1),
                      (T(5, 0), NB_TABLE + V(0, -0.1, 0.35), 0.1), (WT(5, 'göremiyorum'), PIRF + V(0.25, 0, 0.1), 0.25),
                      (T(6, 0), PIRF, 0.1), (T(8, 0), LAMPH, 0.1), (T(9, 0), NB_TABLE, 0.1)])
    clean = -0.12 * (i in (0, 9)) - 0.1 * (i == 5)
    tw, hy, hp, gx, gz = can.aim(lookc, clean, spine_k=0.2)
    e = env['can']
    hy += 0.035 * sin(2 * pi * 1.3 * t) * e
    hp += 0.04 * sin(2 * pi * 2.6 * t) * e
    shake = 0.16 * sin(2 * pi * 2.6 * t) * win(t, WT(5, 'göremiyorum'), SP(5, 1.0), 0.15) * (i == 5)
    angry = win(t, T(2, 0), T(3, 0.4), 0.15)
    blind = win(t, T(5, 0), T(6, 0.1), 0.2) * (i >= 5)
    relief = sstep((t - T(9, 0.1)) / 0.5) * (i == 9)
    cbrow = -0.8 * angry + 0.6 * blind * 0.5
    can.pose(t, lean=clean, twist=tw, hyaw=hy + shake, hpitch=hp, gx=gx, gz=gz, mouth=talk['can'],
             smile=0.15 + 0.6 * relief - 0.4 * angry, frown=0.5 * angry, blink=blink_val('can', t),
             squint=0.6 * blind + 0.3 * angry * 0, wide=0.4 * blind * win(t, WT(5, 'hiçbir'), WT(5, 'göremiyorum'), 0.2),
             browL=cbrow + 0.3 * (i == 1), browR=cbrow, browin=0.9 * angry + 0.6 * blind)
    bpy.context.view_layer.update()

    # ================= kollar (güncel matrislerle IK)
    # --- Nadide: sağ el örgü, sol el siper / abajura uzanma
    Mn = nad.root.matrix_world
    fN = Mn.to_3x3() @ V(0, 1, 0)
    rN = Mn.to_3x3() @ V(1, 0, 0)
    knitR = Mn @ V(0.07 + 0.012 * sin(2 * pi * 1.6 * t), 0.36, 0.64 + 0.01 * sin(2 * pi * 3.2 * t))
    knitL = Mn @ V(-0.08 + 0.01 * sin(2 * pi * 1.6 * t + 1.5), 0.35, 0.65)
    restL = Mn @ V(-0.16, 0.30, 0.60)
    NH = nad.head_world()
    shield = NH + fN * 0.07 + V(0, 0, 0.075) + rN * (-0.01)
    wshield = max(st['ceil'] * win(t, T(0, 0) - 1, T(0, 0.70), 0.35), win(t, T(7, 0), WT(7, 'abajuru', 0.1), 0.25) * (i == 7))
    lampsw = LAMP_POS + V(0.035, 0, 0.33)
    wknitL = (i == 9) * sstep((t - T(9, 0.1)) / 0.4)
    L = restL.lerp(knitL, wknitL).lerp(shield, wshield).lerp(lampsw + V(-0.02, 0, 0.02), reach)
    fwdL = (rN * 1.0 + V(0, 0, 0.1)).lerp(V(0, 0, 0) + (lampsw - nad.shoulder_w(-1)).normalized(), reach)
    fwdL = (fN + V(0, 0, -0.4)).lerp(rN * 1.0 + V(0, 0, 0.15), wshield).lerp((lampsw - nad.shoulder_w(-1)).normalized(), reach)
    dorL = V(0, 0, 1).lerp(fN * -0.3 + V(0, 0, 1), wshield)
    kindL = 'open' if wshield > 0.5 else ('grip' if reach > 0.6 or wknitL > 0.5 else 'relax')
    WL, qL, _ = nad.set_arm(-1, L, pole=(-rN * 0.8 + V(0, 0, -0.6)), fwd=fwdL, dors=dorL, kind=kindL)
    R_ = knitR
    WR, qR, _ = nad.set_arm(1, R_, pole=(rN * 0.9 + V(0, 0, -0.5)), fwd=(-rN * 0.6 + fN * 0.8 + V(0, 0, 0.2)), dors=(rN * 0.6 + V(0, 0, 0.8)), kind='grip')
    nd = S['needles']
    nd[1].location = WR + (qR @ V(0, 0.06, 0.0))
    nd[1].rotation_quaternion = qR @ Quaternion((0, 0, 1), rad(70)) @ Quaternion((1, 0, 0), rad(10))
    if wknitL > 0.5:
        nd[-1].location = WL + (qL @ V(0, 0.06, 0))
        nd[-1].rotation_quaternion = qL @ Quaternion((0, 0, 1), rad(-70))
    else:
        nd[-1].location = Mn @ V(0.02, 0.32, 0.585)
        nd[-1].rotation_quaternion = (Mn.to_quaternion() @ Quaternion((0, 0, 1), rad(80)) @ Quaternion((0, 1, 0), rad(90)))
    # --- Can: sağ el kalem/yazı (çekim 3 ve 6'da defteri kaldırır), sol el defter kenarı / "dur" / el yoklama / alın silme
    Mc = can.root.matrix_world
    fC = Mc.to_3x3() @ V(0, 1, 0)
    rC = Mc.to_3x3() @ V(1, 0, 0)
    write = NB_TABLE + V(0.03 + 0.03 * sin(2 * pi * 0.7 * t), -0.02 + 0.01 * sin(2 * pi * 1.7 * t), 0.04 + 0.008 * abs(sin(2 * pi * 2.8 * t)))
    restR = Mc @ V(0.16, 0.30, 0.42)
    holdL = NB_TABLE + V(-0.11, 0.0, 0.03)
    nb_up = win(t, T(2, 0.0), T(2, 0.97), 0.25) * (i == 2)
    nb_face = win(t, T(5, 0.0), T(5, 1.0), 0.3) * (i == 5)
    NBUP = CANH + fC * 0.26 + rC * 0.21 + V(0, 0, -0.06)
    NBFACE = CANH + fC * 0.24 + rC * 0.13 + V(0, 0, -0.19)
    held = clamp(nb_up + nb_face, 0, 1)
    NBu = NBUP.lerp(NBFACE, nb_face / max(nb_up + nb_face, 1e-6)) if (nb_up + nb_face) > 0 else NBUP
    nbpos = NB_TABLE.lerp(NBu, held)
    q_table = Quaternion((0, 0, 1), CAN_YAW + rad(4))
    q_up = Quaternion((0, 0, 1), CAN_YAW - rad(18) * nb_up) @ Quaternion((1, 0, 0), rad(-75))
    nbk = S['notebook']
    nbk.location = nbpos
    nbk.rotation_quaternion = q_table.slerp(q_up, held)
    writing = 1.0
    gripNB = nbpos + (nbk.rotation_quaternion @ V(0.0, -0.12, 0.01))
    chew = win(t, -1.0, T(0, 0.55), 0.3) * (i == 0)
    MOUTHP = CANH + fC * 0.12 + V(0, 0, -0.11) + rC * 0.05
    Rh = restR.lerp(write, writing).lerp(MOUTHP, chew).lerp(gripNB, held)
    fwdR = (fC * 0.9 + rC * -0.4 + V(0, 0, -0.3)).lerp(-rC * 0.8 + V(0, 0, 0.5), chew).lerp(V(0, 0, 1), held)
    dorR = V(0, 0, 1).lerp(-fC, held)
    kindR = 'grip'
    WR, qR, _ = can.set_arm(1, Rh, pole=(rC * 0.9 + V(0, 0, -0.6)), fwd=fwdR, dors=dorR, kind=kindR)
    pen = S['pen']
    if held < 0.5:
        pen.location = WR + qR @ V(0.004, 0.07, -0.012)
        pen.rotation_quaternion = qR @ Quaternion((1, 0, 0), rad(-55)) @ Quaternion((0, 0, 1), rad(25))
    else:      # kalem defterle birlikte
        pen.location = nbpos + nbk.rotation_quaternion @ V(0.03, 0.0, 0.016)
        pen.rotation_quaternion = nbk.rotation_quaternion @ Quaternion((0, 0, 1), rad(35))
    # sol el
    shL = can.shoulder_w(-1)
    stop = (win(t, T(2, 0.0), WT(2, 'ben', 0.2), 0.15) + win(t, SP(2, 0.85), T(2, 1.0) + 0.3, 0.15)) * (i == 2)
    STOP = shL + (PIRF + V(0, 0, 0.15) - shL).normalized() * 0.44
    grope = win(t, T(5, 0.05), T(5, 0.95), 0.3) * (i == 5)
    GROPE = shL + fC * 0.36 - rC * (0.14 + 0.08 * sin(2 * pi * 0.9 * t)) + V(0, 0, 0.06 + 0.05 * sin(2 * pi * 1.3 * t))
    wipe = win(t, T(9, 0.35), T(9, 0.62), 0.12) * (i == 9)
    BROW = CANH + fC * 0.10 + V(0, 0, 0.06) + rC * (-0.07 + 0.13 * sstep((t - T(9, 0.40)) / 0.18))
    Lc = holdL.lerp(STOP, stop).lerp(GROPE, grope).lerp(BROW, wipe)
    toP = (PIRF - shL).normalized()
    fwdL = (fC * 0.9 + rC * 0.3 + V(0, 0, -0.2)).lerp(V(0, 0, 1) + toP * 0.15, stop).lerp(fC * 0.6 - rC * 0.4 + V(0, 0, 0.3), grope)
    fwdL = fwdL.lerp(rC, wipe)
    dorL = V(0, 0, 1).lerp(-toP, stop).lerp(V(0, 0, 1), grope).lerp(fC, wipe)
    kindL = 'open' if (stop > 0.5 or grope > 0.5 or wipe > 0.5) else 'relax'
    can.set_arm(-1, Lc, pole=(-rC * 0.9 + V(0, 0, -0.6)), fwd=fwdL, dors=dorL, kind=kindL)

    # ================= Pırıl
    apply_piril(t, i, st, talk['piril'], env['piril'])
    # fener hedefi: çekim 7'de kameraya, 8'de Nadide'nin yüzüne
    if i == 6:
        S['fener_tgt'] = camera_pose(t, 6)[0] + V(0, 0, 0.02)
    else:
        S['fener_tgt'] = NADH + V(0.0, 0.0, -0.07)
    apply_lights(t, i, st, S['P']['body'])
    apply_camera(t, i)
    if OPT['dbg'] in ('can', 'nadide'):         # yüz incelemesi: önden portre
        pp = S[OPT['dbg']]
        hw = pp.head_world()
        fw = pp.hp.matrix_world.to_3x3() @ V(0, 1, 0)
        cam = S['cam']
        cam.location = hw + fw.normalized() * 0.55 + V(0, 0, 0.02)
        cam.rotation_quaternion = (hw - cam.location).to_track_quat('-Z', 'Y')
        cam.data.lens = 85
        cam.data.dof.use_dof = False
        LIGHTS['ceil'].data.energy = 380.0
        bpy.context.scene.view_settings.exposure = 0.0


def camloc_of(i):
    return camera_pose(T(i, 0.5), i)[0]


def apply_piril(t, i, st, talk, env):
    P = S['P']
    body = P['body']
    # konuşurken hafif sıçrama/nefes
    bob = 0.0025 * clamp(talk, 0, 1) * (i in (1, 4, 6, 8))
    body.location = (0, 0, bob)
    body.scale = (1, 1, 1 + 0.01 * clamp(talk, 0, 1))
    body.rotation_euler = (0, 0, 0.04 * sin(2 * pi * 0.35 * t) * (i == 9) - rad(8) * win(t, WT(8, 'söyleseydiniz', -0.2), T(8, 1.0), 0.3) * (i == 8))
    # ifade durumu
    eyes = 'pill'
    mouth = 'smile'
    eye_sy = 1.0
    gaze = (0.0, 0.0)
    brow = 0.0
    if i == 0:
        eyes, mouth = 'pill', 'smile'
        gaze = (-0.6, 0.0)            # Nadide'ye
    elif i == 1:
        mouth = 'grin'
        eyes = 'star' if t >= WT(1, 'disko', -0.1) else 'pill'
        eye_sy = 1.0 + 0.25 * sstep((t - WT(1, 'disko')) / 0.15)
    elif i in (2, 3):
        eyes, mouth = 'star', 'grin'
        eye_sy = 1.0 + 0.1 * sin(2 * pi * 2 * t)
    elif i == 4:
        eyes, mouth = 'pill', 'flat'
        eye_sy = 0.55                 # "anladım" kısık bakış
        brow = 1.0
    elif i == 5:
        eyes, mouth = 'pill', 'flat'
        eye_sy = 0.6
        gaze = (-0.4, 0.0)
    elif i == 6:
        eyes, mouth = 'pill', 'smile'
        wk = win(t, T(6, 0.82), T(6, 0.95), 0.05)
        eye_sy = 1.0
        P['wink'] = wk
    elif i == 7:
        eyes, mouth = 'pill', 'smile'
        gaze = (-0.8, 0.0)
    elif i == 8:
        so = WT(8, 'söyleseydiniz', -0.1)
        eyes = 'pill'
        mouth = 'small' if t >= so else 'flat'
        gaze = (-0.9 * sstep((t - so) / 0.3), -0.2 * sstep((t - so) / 0.3))
        eye_sy = 0.85
    else:
        eyes, mouth = 'happy', 'small'
    wink = P.get('wink', 0.0) if i == 6 else 0.0
    bl = blink_val('piril', t)
    for sx, e in P['eyes'].items():
        for k in ('pill', 'star', 'happy', 'line'):
            e[k].hide_render = True
        sy = eye_sy * (1 - bl)
        if sx > 0:
            sy *= (1 - wink)
        if eyes == 'pill' and sy < 0.2:
            e['line'].hide_render = False
        else:
            e[eyes].hide_render = False
        ob = e[eyes]
        ob.scale = (1, 1, 1)
        # göz ölçeği: dikey; göz merkezine göre (wrap ~ küçük açı: yerel z ölçeği yaklaşık)
        zc_ = 0.117 + 0.014
        ob.scale = (1.0, 1.0, max(sy, 0.05))
        ob.location = (gaze[0] * 0.006 * 0 + 0, 0, zc_ * (1 - max(sy, 0.05)) + gaze[1] * 0.004)
        ob.rotation_euler = (0, 0, gaze[0] * 0.075)     # bakış: yüz şekli silindir üstünde yana kayar
        if eyes == 'star':
            ob.rotation_euler = (0, 0, gaze[0] * 0.075)
        e['brow'].hide_render = brow < 0.5
        e['brow'].location = (0, 0, -0.004 * brow)
    # ağız: konuşmada açık elips (aralıksız ölçek), değilse ifade
    mz = P['mz']
    for k in ('m_smile', 'm_small', 'm_grin', 'm_flat', 'm_open'):
        P[k].hide_render = True
    o = clamp(talk * 1.3, 0, 1) if (i in (1, 4, 6, 8)) else 0.0
    if o > 0.06:
        mo = P['m_open']
        mo.hide_render = False
        sx_ = 0.85 + 0.35 * o + (0.25 if mouth == 'grin' else 0.0)
        mo.scale = (1.0, 1.0, 0.25 + 1.1 * o)
        mo.location = (0, 0, mz * (1 - (0.25 + 1.1 * o)))
        mo.rotation_euler = (0, 0, 0)
        mo.scale.x = 1.0
        if mouth == 'grin':
            P['m_grin'].hide_render = False
            P['m_grin'].scale = (1, 1, 0.6 + 0.6 * o)
            P['m_grin'].location = (0, 0, (mz + 0.006) * (1 - (0.6 + 0.6 * o)))
            mo.hide_render = True
    else:
        ob = P['m_' + mouth]
        ob.hide_render = False
        ob.scale = (1, 1, 1)
        ob.location = (0, 0, 0)
    face = P['face']
    face.rotation_euler = (0, 0, gaze[0] * 0.10)
    # ekran yüzü rengi: normalde camgöbeği-beyaz; disko renklenir; sonda kehribar
    fc = mixc(hexrgb('#9ff8ff'), mixc((1, 1, 1), st['ring_col'], 0.5), st['disco'])
    fc = mixc(fc, hexrgb('#ffc070'), sstep((t - st['click'] - 0.2) / 0.5))
    NODES['p_faceE'].inputs['Color'].default_value = (*fc, 1)
    NODES['p_faceE'].inputs['Strength'].default_value = 5.0 if i in (1, 2, 3, 4, 6, 8, 0) else 3.5
    LIGHTS['screen'].data.energy = 0.25 * (1.0 if st['lamp'] < 0.5 else 0.5)
    LIGHTS['screen'].data.color = fc


# ============================================================================ kamera
def camera_pose(t, i):
    s0, s1, name = SHOTS[i][0], SHOTS[i][1], SHOTS[i][2]
    u = clamp((t - s0) / max(s1 - s0, 1e-6), 0, 1)
    PF = Rz(PIR_YAW) @ V(0, -1, 0)
    PC = PIR_POS + V(0, 0, 0.125)
    can, nad = S['can'], S['nadide']
    CH = can.pos0 + V(0, 0, 0.66)
    NHd = nad.pos0 + V(0, 0, 1.02)
    fstop, focus = 0.0, None
    if name == 'WIDE':
        loc = V(0.20 - 0.05 * u, -1.55 + 0.06 * u, 1.28)
        tgt = V(-0.32, 1.65, 0.66)
        lens = 40.0
        fstop = 8.0
        focus = (V(-0.3, 1.5, 0.7) - loc).length
    elif name == 'WIDE_END':
        loc = V(0.15 + 0.03 * u, -1.45 + 0.04 * u, 1.22)
        tgt = V(-0.32, 1.65, 0.64)
        lens = 42.0
        fstop = 8.0
        focus = (V(-0.3, 1.5, 0.7) - loc).length
    elif name == 'CU_PIRIL':
        dist = 0.78 - 0.04 * u
        side = Rz(PIR_YAW) @ V(1, 0, 0)
        loc = PC + PF * dist + side * 0.05 + V(0, 0, 0.05)
        tgt = PC + V(0, 0, 0.005)
        lens = 85.0
        fstop, focus = 2.4, dist - PR
    elif name == 'ECU_PIRIL':
        dist = 0.52 - 0.12 * sstep(u)
        loc = PC + PF * dist + V(0, 0, 0.02)
        tgt = PC + V(0, 0, 0.012)
        lens = 85.0
        fstop, focus = 2.8, dist - PR
    elif name == 'TWO_CP':
        loc = V(0.30 + 0.03 * u, 0.40, 0.84)
        tgt = V(0.42, 1.75, 0.60)
        lens = 50.0
        fstop, focus = 4.0, (PC - loc).length
    elif name == 'TWO_NP':
        loc = V(1.05 - 0.02 * u, 0.75 - 0.02 * u, 0.92)
        tgt = V(-0.59, 1.90, 0.84)
        lens = 50.0
        fstop, focus = 5.6, (NHd - loc).length
    elif name == 'CU_NADIDE':
        fN = yaw_facing(CHAIR_YAW)
        loc = NHd + (Rz(rad(-22)) @ fN) * 0.95 + V(0, 0, -0.02)
        tgt = NHd + V(0, 0, -0.06)
        lens = 85.0
        fstop, focus = 2.4, 0.93
    elif name == 'CU_CAN':
        fC = yaw_facing(CAN_YAW)
        loc = CH + (Rz(rad(14)) @ fC) * 1.0 + V(0, 0, 0.05)
        tgt = CH + V(0, 0, -0.04)
        lens = 85.0
        fstop, focus = 2.4, 0.98
    else:
        loc = V(0, -2.2, 1.35); tgt = V(-0.2, 1.7, 0.7); lens = 40.0
    # el kamerası: yavaş, sürekli (çekim içinde)
    k = 0.004 if lens < 60 else 0.0025
    loc = loc + V(wob(t, 100 + i, 0.25), wob(t, 200 + i, 0.2) * 0.5, wob(t, 300 + i, 0.22)) * k
    tgt = tgt + V(wob(t, 400 + i, 0.18), 0, wob(t, 500 + i, 0.2)) * k * 0.6
    return loc, tgt, lens, fstop, focus


def apply_camera(t, i):
    cam = S['cam']
    loc, tgt, lens, fstop, focus = camera_pose(t, i)
    cam.location = loc
    cam.rotation_quaternion = (tgt - loc).to_track_quat('-Z', 'Y')
    cam.data.lens = lens
    dof = cam.data.dof
    dof.use_dof = fstop > 0 and bool(int(OPT['dof']))
    if dof.use_dof:
        dof.focus_distance = focus
        dof.aperture_fstop = fstop
        dof.aperture_blades = 7
        dof.aperture_rotation = rad(10)


# ============================================================================ render ayarları + kompozit
def setup_render(sc):
    r = sc.render
    r.engine = OPT['engine']
    r.resolution_x = int(OPT['w'])
    r.resolution_y = int(OPT['h'])
    r.resolution_percentage = 100
    r.fps = FPS
    r.image_settings.file_format = OPT['fmt']
    if OPT['fmt'] == 'JPEG':
        r.image_settings.quality = int(OPT['q'])
    r.use_persistent_data = bool(int(OPT['persist']))
    r.film_transparent = False
    vs = sc.view_settings
    vs.view_transform = 'AgX'
    try:
        vs.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    if OPT['engine'] == 'CYCLES':
        c = sc.cycles
        c.device = 'CPU'
        c.samples = int(OPT['samples'])
        c.use_adaptive_sampling = True
        c.adaptive_threshold = float(OPT['adapt'])
        c.adaptive_min_samples = max(4, int(OPT['samples']) // 4)
        c.use_denoising = bool(int(OPT['denoise']))
        c.denoiser = 'OPENIMAGEDENOISE'
        c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
        c.denoising_prefilter = OPT['dnp']
        try:
            c.denoising_quality = OPT['dnq']
        except Exception:
            pass
        b = int(OPT['bounces'])
        c.max_bounces = b + 2
        c.diffuse_bounces = b
        c.glossy_bounces = max(1, b - 1)
        c.transmission_bounces = b + 2
        c.volume_bounces = 0
        c.transparent_max_bounces = 12
        c.sample_clamp_direct = 0.0
        c.sample_clamp_indirect = float(OPT['clampi'])
        c.blur_glossy = 1.0
        c.caustics_reflective = False
        c.caustics_refractive = False
        c.seed = 0
        c.use_animated_seed = False        # sabit gürültü deseni: kareler arası titreme yok
        c.use_light_tree = True
        c.light_sampling_threshold = 0.01
        c.volume_step_rate = float(OPT['volstep'])
        c.volume_max_steps = 256
        c.filter_width = 1.5
        r.threads_mode = 'AUTO'
        sc.render.use_motion_blur = False
    else:
        ee = sc.eevee
        ee.taa_render_samples = int(OPT['ee_samples'])
        for k, v in (('use_raytracing', True), ('use_shadows', True), ('shadow_ray_count', 2), ('shadow_step_count', 6),
                     ('volumetric_tile_size', '8'), ('volumetric_samples', 64), ('use_volumetric_shadows', True),
                     ('use_gtao', True), ('fast_gi_method', 'GLOBAL_ILLUMINATION')):
            try:
                setattr(ee, k, v)
            except Exception as ex:
                print('eevee', k, ex)
    if int(OPT['bloom']) or int(OPT['vig']) or float(OPT['grain']) > 0:
        setup_comp(sc)


def setup_comp(sc):
    ng = bpy.data.node_groups.new('COMP', 'CompositorNodeTree')
    sc.compositing_node_group = ng
    ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    N = ng.nodes
    L = ng.links
    rl = N.new('CompositorNodeRLayers')
    out = N.new('NodeGroupOutput')
    img = rl.outputs['Image']
    if int(OPT['bloom']):
        g = N.new('CompositorNodeGlare')
        g.inputs['Type'].default_value = 'Bloom'
        g.inputs['Quality'].default_value = 'Medium'
        g.inputs['Threshold'].default_value = 1.0
        g.inputs['Smoothness'].default_value = 0.4
        g.inputs['Strength'].default_value = 0.35
        g.inputs['Size'].default_value = 0.55
        L.new(img, g.inputs['Image'])
        img = g.outputs[0]
        # fener/abajur için hafif yıldız parıltısı yok — yalnız bloom (temiz film görünümü)
    if int(OPT['vig']):
        ic = N.new('CompositorNodeImageCoordinates')
        L.new(rl.outputs['Image'], ic.inputs['Image'])
        ln = N.new('ShaderNodeVectorMath')
        ln.operation = 'MULTIPLY'
        L.new(ic.outputs['Normalized'], ln.inputs[0])
        ln.inputs[1].default_value = (1.0, 0.75, 0.0)
        cen = N.new('ShaderNodeVectorMath')
        cen.operation = 'SUBTRACT'
        cen.inputs[1].default_value = (0.5, 0.375, 0.0)
        L.new(ln.outputs['Vector'], cen.inputs[0])
        le = N.new('ShaderNodeVectorMath')
        le.operation = 'LENGTH'
        L.new(cen.outputs['Vector'], le.inputs[0])
        mr = N.new('ShaderNodeMapRange')
        mr.inputs['From Min'].default_value = 0.30
        mr.inputs['From Max'].default_value = 0.72
        mr.inputs['To Min'].default_value = 1.0
        mr.inputs['To Max'].default_value = 0.62
        mr.interpolation_type = 'SMOOTHSTEP'
        L.new(le.outputs['Value'], mr.inputs['Value'])
        mx = N.new('ShaderNodeMix')
        mx.data_type = 'RGBA'
        mx.blend_type = 'MULTIPLY'
        mx.inputs[0].default_value = 1.0
        L.new(img, mx.inputs[6])
        cm = N.new('ShaderNodeCombineXYZ')
        for k in range(3):
            L.new(mr.outputs[0], cm.inputs[k])
        L.new(cm.outputs[0], mx.inputs[7])
        img = mx.outputs[2]
    if float(OPT['grain']) > 0:
        ic2 = N.new('CompositorNodeImageCoordinates')
        L.new(rl.outputs['Image'], ic2.inputs['Image'])
        wn = N.new('ShaderNodeTexWhiteNoise')
        wn.noise_dimensions = '4D'
        L.new(ic2.outputs['Pixel'], wn.inputs['Vector'])
        S['grainW'] = wn.inputs['W']
        sub = N.new('ShaderNodeMath')
        sub.operation = 'SUBTRACT'
        L.new(wn.outputs['Value'], sub.inputs[0])
        sub.inputs[1].default_value = 0.5
        mul = N.new('ShaderNodeMath')
        mul.operation = 'MULTIPLY'
        L.new(sub.outputs[0], mul.inputs[0])
        mul.inputs[1].default_value = float(OPT['grain'])
        S['grainK'] = mul.inputs[1]
        mx = N.new('ShaderNodeMix')
        mx.data_type = 'RGBA'
        mx.blend_type = 'ADD'
        mx.inputs[0].default_value = 1.0
        cm = N.new('ShaderNodeCombineXYZ')
        for k in range(3):
            L.new(mul.outputs[0], cm.inputs[k])
        L.new(img, mx.inputs[6])
        L.new(cm.outputs[0], mx.inputs[7])
        img = mx.outputs[2]
    L.new(img, out.inputs[0])


# ============================================================================ kurulum
def build():
    global COL
    bpy.ops.wm.read_factory_settings(use_empty=True)
    try:
        import addon_utils
        addon_utils.enable('cycles', default_set=True)
    except Exception as e:
        print('cycles eklentisi:', e)
    sc = bpy.context.scene
    COL = sc.collection
    random.seed(3)
    w = bpy.data.worlds.new('W')
    sc.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    import_girdi()
    build_room()
    build_ceiling_lamp()
    build_furniture()
    build_window_light()
    build_volume()
    build_piril()
    S['can'] = build_can()
    S['nadide'] = build_nadide()
    cd = bpy.data.cameras.new('CAM')
    cd.clip_start = 0.02
    cd.clip_end = 50
    cd.sensor_fit = 'HORIZONTAL'
    cd.sensor_width = 36.0
    cam = bpy.data.objects.new('CAM', cd)
    COL.objects.link(cam)
    cam.rotation_mode = 'QUATERNION'
    cam.location = (0, -2.2, 1.35)
    sc.camera = cam
    S['cam'] = cam
    setup_render(sc)
    nobj = len(bpy.data.objects)
    print('nesne:', nobj, 'mesh:', len(bpy.data.meshes), 'malzeme:', len(bpy.data.materials), 'ışık:', len(bpy.data.lights), flush=True)
    return sc


def render_frame(sc, tr, path_, tag=''):
    a = time.time()
    apply(tr)
    apply(tr)      # apply() baş ve gövde dünya konumlarını bir önceki çağrıdan okur; ikinci çağrı kareyi önceki kareden bağımsız kılar
    if 'grainW' in S:      # tane: kareye göre değişir; genliği pozlamaya göre dengelenir (karanlıkta büyümez)
        S['grainW'].default_value = (tr * 37.0) % 100.0
        S['grainK'].default_value = float(OPT['grain']) * 2.0 ** (-sc.view_settings.exposure)
    sc.frame_current = int(round(tr * FPS))
    b = time.time()
    sc.render.filepath = path_
    bpy.ops.render.render(write_still=True)
    c = time.time()
    st = S.get('st', {})
    print('R %s t=%.2f (t0=%.2f) apply %.2fs render %.2fs | ceil %.2f disco %.2f fener %.2f lamp %.2f ev %.2f vol %.3f' % (
        tag, tr, S.get('t', 0), b - a, c - b, st.get('ceil', 0), st.get('disco', 0), st.get('fener', 0), st.get('lamp', 0),
        st.get('ev', 0), st.get('vol', 0)), flush=True)


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    pos = [a for a in argv if '=' not in a]
    for kv in [a for a in argv if '=' in a]:
        k, v = kv.split('=', 1)
        if k in OPT:
            OPT[k] = type(OPT[k])(v) if not isinstance(OPT[k], str) else v
        else:
            print('bilinmeyen seçenek:', k)
    OPT['fmt'] = str(OPT['fmt']).upper()
    if OPT['fmt'] not in ('JPEG', 'PNG'):
        print('UYARI: fmt=%s desteklenmiyor -> JPEG' % OPT['fmt'], flush=True)
        OPT['fmt'] = 'JPEG'
    load_timeline(OPT['timeline'])
    global RETIME, NFRAMES
    if OPT['retime']:
        if not os.path.exists(OPT['retime']):
            print('UYARI: retime yok:', OPT['retime'], '-> timeline süreleri', flush=True)
        else:
            rt = json.load(open(OPT['retime'], encoding='utf-8'))
            if len(rt.get('shots', [])) != len(SHOTS):
                print('UYARI: retime çekim sayısı (%d) timeline (%d) ile uyuşmuyor -> yok sayıldı'
                      % (len(rt.get('shots', [])), len(SHOTS)), flush=True)
            else:
                if os.path.getmtime(OPT['retime']) + 60 < os.path.getmtime(OPT['timeline']):
                    print('UYARI: retime.json timeline.json\'dan eski (önceki bölümden kalmış olabilir)', flush=True)
                RETIME = rt
                NFRAMES = int(rt.get('nframes', round(rt['shots'][-1]['n1'] * FPS)))
    mode = pos[0] if pos else 'shots'
    if mode == 'frames' and OPT['fmt'] != 'JPEG':      # frames adı hep f_%05d.jpg; render_devam/kurgu/titreme_olc JPEG bekler
        print('UYARI: frames kipinde fmt=%s yok sayıldı -> JPEG (q=%d); başka biçim yalnız still/shots/prof için'
              % (OPT['fmt'], int(OPT['q'])), flush=True)
        OPT['fmt'] = 'JPEG'
    sc = build()
    t0 = time.time()
    ext = 'png' if OPT['fmt'] == 'PNG' else 'jpg'
    if mode == 'still':
        outdir = pos[2]
        os.makedirs(outdir, exist_ok=True)
        for ts in pos[1].split(','):
            t = float(ts)
            render_frame(sc, t, os.path.join(outdir, 't_%06.2f%s.%s' % (t, OPT['ext'], ext)))
    elif mode == 'prof':
        outdir = pos[2]
        os.makedirs(outdir, exist_ok=True)
        for k in range(3):
            render_frame(sc, float(pos[1]), os.path.join(outdir, 'prof%s.%s' % (OPT['ext'], ext)), tag=str(k))
    elif mode == 'shots':
        outdir = pos[1]
        os.makedirs(outdir, exist_ok=True)
        fr = float(OPT['frac'])
        for k, s in enumerate(SHOTS):
            if RETIME is not None:
                sh = RETIME['shots'][k]
                tr = sh['n0'] + fr * (sh['n1'] - sh['n0'])
            else:
                tr = s[0] + fr * (s[1] - s[0])
            render_frame(sc, tr, os.path.join(outdir, 's%02d_%s%s.%s' % (k + 1, s[2], OPT['ext'], ext)), tag='s%d' % (k + 1))
    elif mode == 'frames':
        f0, f1 = int(pos[1]), int(pos[2])
        outdir = pos[3]
        os.makedirs(outdir, exist_ok=True)
        if f1 > NFRAMES - 1:
            print('son kare %d -> %d (toplam %d kare)' % (f1, NFRAMES - 1, NFRAMES), flush=True)
            f1 = NFRAMES - 1
        n = 0
        tr0 = time.time()
        for f in range(f0, f1 + 1):
            p = os.path.join(outdir, 'f_%05d.jpg' % f)
            if os.path.exists(p) and os.path.getsize(p) > 1000:
                continue
            tmp = os.path.join(outdir, 'tmp_%05d.jpg' % f)
            render_frame(sc, f / FPS, tmp, tag='f%d' % f)
            os.replace(tmp, p)
            n += 1
        print('KARE', n, 'kare başı %.2f sn' % ((time.time() - tr0) / max(n, 1)), flush=True)
    print('DONE', round(time.time() - t0, 1), flush=True)


main()
