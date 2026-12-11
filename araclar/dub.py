# dub.py <timeline.json> <ses_klasörü> <çıktı_klasörü> [ortam_db=-38] [GxY=720x1280]
#
# Dublaj: çekimleri gerçek replik seslerine göre yeniden zamanlar ve ses dalgasından kare başına ağız açıklığı çıkarır.
#   timeline.json   {"shots": [[baş, bitiş, kamera, konuşan, metin, konuşma_başı, konuşma_sonu], ...]}; konuşmasız çekimde metin null
#   <ses_klasörü>/line_N.wav = metni dolu N. çekimin sesi (1'den başlar). Her replik burada kırpılır (baş/son sessizlik)
#                   ve düzeylenir: ≈ −20 dBFS RMS, tepe ≤ −1,5 dB. Kaynak dosyalar değişmez.
# <çıktı_klasörü> içine yazar:
#   retime.json  {"fps": 30, "nframes": kare sayısı, "total": saniye,
#                 "shots": [{"n0": çekim başı, "na": konuşma başı, "nb": konuşma sonu, "n1": çekim sonu}, ...]  (saniye; timeline ile aynı sıra),
#                 "mouth": {"<çekim indeksi, 0'dan>": [kare başına ağız açıklığı 0..1, ilk öğe = na anındaki kare], ...}}  (yalnız konuşmalı çekimler)
#                Çekim süresi = timeline'daki giriş payı (konuşma_başı − baş) + gerçek ses süresi + çıkış payı (bitiş − konuşma_sonu).
#   subs.ass     altyazı (metin timeline'dan; sarı, siyah konturlu, alt ortada, "Inter" yazı tipi; ölçüler GxY'ye oranlı)
#   mix.wav      replikler doğru zamanda, 44,1 kHz mono 16 bit; tepe ≤ −1 dB (+ ortam sesi)
# [ortam_db]  çok hafif ortam uğultusu düzeyi (dBFS RMS; kahverengi gürültü + 58/116 Hz uğultu). −90 ya da altı = yok. Önerilen −45.
# [GxY]       videonun GERÇEK çözünürlüğü (render'daki w x h; altyazının PlayRes'i). Yazı boyu, kontur ve boşluklar yüksekliğe
#             oranlanır: dikeyde 1280'e göre yazı 52 / kontur 4 / alt boşluk 150 / yan boşluk 50; yatayda 720'ye göre yazı 44 / alt boşluk 34.
#             Örn. 360x640 → yazı 26, kontur 2, alt 75; 1080x1920 → yazı 78, kontur 6, alt 225.
# Not: kare hızı 30 fps sabittir (timeline'daki "fps" alanı okunmaz).
# Çıkış kodu: 0 = üç dosya yazıldı · 1 = eksik line_N.wav (HATA satırı) ya da okuma/ffmpeg hatası · 2 = kullanım hatası.
# Örnek:  <tts-env>/bin/python araclar/dub.py sahne/timeline.json ses sahne -45 720x1280
# Gerekenler: numpy, ffmpeg
import json, sys, os, re, subprocess, wave
import numpy as np

FPS, SR = 30, 44100
RES = sys.argv[5] if len(sys.argv) > 5 else '720x1280'   # videonun çözünürlüğü
try:
    amb_db = float(sys.argv[4]) if len(sys.argv) > 4 else -38.0
    tamam = len(sys.argv) >= 4 and re.match(r'[1-9]\d*x[1-9]\d*$', RES)
except ValueError:
    tamam = False
if not tamam:
    print('kullanım: dub.py <timeline.json> <ses_klasörü> <çıktı_klasörü> [ortam_db=-38] [GxY=720x1280]', file=sys.stderr)
    sys.exit(2)
timeline, adir, out = sys.argv[1], sys.argv[2], sys.argv[3]
RX, RY = map(int, RES.split('x'))
FS, MV = (52, 150) if RY > RX else (44, 34)
K = RY / (1280.0 if RY > RX else 720.0)      # ölçüler 720x1280 (dikey) / 1280x720 (yatay) içindir; başka çözünürlükte oranlanır
FS, MV, MLR, OUTL = int(round(FS * K)), int(round(MV * K)), int(round(50 * K)), round(4 * K, 2)
os.makedirs(out, exist_ok=True)

def load(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)

def trim(x, thr_db=-40.0, pad=0.03):
    w = int(SR * 0.01)
    e = np.convolve(np.abs(x), np.ones(w) / w, mode='same')
    idx = np.where(e > e.max() * 10 ** (thr_db / 20))[0]
    if len(idx) == 0:
        return x
    a = max(idx[0] - int(pad * SR), 0); b = min(idx[-1] + int(pad * SR), len(x))
    y = x[a:b].copy()
    f = int(0.008 * SR)
    y[:f] *= np.linspace(0, 1, f); y[-f:] *= np.linspace(1, 0, f)
    return y

def norm(x, rms_db=-20.0, peak_db=-1.5):
    x = x * (10 ** (rms_db / 20) / (np.sqrt(np.mean(x ** 2)) + 1e-9))
    pk, lim = np.abs(x).max(), 10 ** (peak_db / 20)
    return x * (lim / pk) if pk > lim else x

def mouth_env(x):
    n = int(np.ceil(len(x) / SR * FPS)) + 1
    hop = SR / FPS; half = int(hop * 0.75)
    r = np.zeros(n)
    for k in range(n):
        c = int(k * hop); seg = x[max(c - half, 0):c + half]
        r[k] = np.sqrt(np.mean(seg ** 2)) if len(seg) else 0.0
    loud = r[r > r.max() * 0.1]
    ref = np.percentile(loud, 85) if len(loud) else 1.0
    v = np.clip((r / ref) ** 0.75, 0, 1)
    v[r < 0.08 * ref] = 0.0
    outv, prev = [], 0.0
    for k in range(n):
        prev = max(v[k], prev * 0.5)        # hızlı açılır, kare başına yarıya iner
        outv.append(round(float(prev), 3))
    return outv

tl = json.load(open(timeline, encoding='utf-8'))
shots, mouth, lines, cur, li = [], {}, [], 0, 0
for i, (s0, s1, cam, spk, text, a, b) in enumerate(tl['shots']):
    n0 = cur / FPS
    if text:
        li += 1
        wav = os.path.join(adir, 'line_%d.wav' % li)
        if not os.path.exists(wav):
            sys.exit('HATA: %s yok (%d. replik: "%s"). Her metinli çekim için line_N.wav gerekir.' % (wav, li, text))
        x = norm(trim(load(wav)))
        d = len(x) / SR
        na = n0 + (a - s0); nb = na + d
        cur = int(np.ceil((nb + (s1 - b)) * FPS))
        mouth[str(i)] = mouth_env(x)
        lines.append((na, x, spk, text, d))
    else:
        na = nb = n0
        cur = cur + int(round((s1 - s0) * FPS))
    shots.append(dict(n0=round(n0, 4), na=round(na, 4), nb=round(nb, 4), n1=round(cur / FPS, 4)))
total = cur / FPS
json.dump(dict(fps=FPS, nframes=cur, total=total, shots=shots, mouth=mouth), open(os.path.join(out, 'retime.json'), 'w'))

# ses miksajı (+ çok hafif ortam uğultusu)
mix = np.zeros(int(total * SR) + 1)
for na, x, spk, text, d in lines:
    o = int(na * SR); mix[o:o + len(x)] += x[:len(mix) - o]
if amb_db > -90:
    rng = np.random.default_rng(3)
    wn = rng.standard_normal(len(mix))
    brown = np.cumsum(wn); brown -= np.convolve(brown, np.ones(2205) / 2205, mode='same')   # kaymayı al (≈20 Hz yüksek geçiren)
    k = 64; brown = np.convolve(brown, np.ones(k) / k, mode='same')                           # yumuşat (alçak geçiren)
    tt = np.arange(len(mix)) / SR
    bed = brown / (np.sqrt(np.mean(brown ** 2)) + 1e-9) + 0.5 * np.sin(2 * np.pi * 58 * tt) + 0.25 * np.sin(2 * np.pi * 116 * tt + 1)
    bed *= 10 ** (amb_db / 20) / (np.sqrt(np.mean(bed ** 2)) + 1e-9)
    f = int(0.4 * SR); bed[:f] *= np.linspace(0, 1, f); bed[-f:] *= np.linspace(1, 0, f)
    mix += bed
pk = np.abs(mix).max()
if pk > 0.89:
    mix *= 0.89 / pk
with wave.open(os.path.join(out, 'mix.wav'), 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mix * 32767).astype('<i2').tobytes())

def ts(t):
    return "%d:%02d:%05.2f" % (int(t // 3600), int(t % 3600 // 60), t % 60)
head = ("""[Script Info]
ScriptType: v4.00+
PlayResX: %d
PlayResY: %d
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Inter,%d,&H0000F2FF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,%g,0,2,%d,%d,%d,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""") % (RX, RY, FS, OUTL, MLR, MLR, MV)
ev = []
for (na, x, spk, text, d), sh in zip(lines, [s for s, t in zip(shots, tl['shots']) if t[4]]):
    safe = text.replace('{', '(').replace('}', ')').replace('\n', '\\N')   # ASS: { } biçim bloğu açar; satır sonu = \N
    ev.append("Dialogue: 0,%s,%s,Sub,,0,0,0,,%s" % (ts(max(sh['n0'], na - 0.08)), ts(min(sh['n1'], na + d + 0.2)), safe))
open(os.path.join(out, 'subs.ass'), 'w', encoding='utf-8').write(head + "\n".join(ev) + "\n")
print("frames:", cur, "| total: %.2f s" % total)
for (na, x, spk, text, d), sh in zip(lines, [s for s, t in zip(shots, tl['shots']) if t[4]]):
    print("  %-6s %5.2f-%5.2f  (%.2f s)  %s" % (spk, na, na + d, d, text))
