# bosluk_kisalt.py <giriş.wav> <çıkış.wav> [en_uzun_boşluk=0.35] [eşik_db=-40]
# Replik içindeki uzun sessizlikleri kısaltır: eşiğin altındaki İÇ boşluklar en çok <en_uzun_boşluk> saniyeye iner
# (boşluğun iki ucundan yarımşar pay kalır; baştaki ve sondaki sessizliğe dokunmaz — onu dub.py kırpar).
# Kesimler sessizlik içinde yapıldığı için ayrıca sönme uygulanmaz. Yalnız 16 bit PCM WAV okur (VoxCPM2 ve XTTS çıktısı öyledir).
# Giriş ve çıkış aynı dosya olamaz (ham kayıt korunur). Gerekenler: numpy.
# Çıkış kodu: 0 = yazıldı (son satır "<giriş>: eski → yeni sn") · 1 = kullanım/okuma hatası.
# Örnek:  <tts-env>/bin/python araclar/bosluk_kisalt.py ses/ham/line_2.wav ses/line_2.wav 0.35 -40
import sys, os, wave, numpy as np
try:
    src, dst = sys.argv[1], sys.argv[2]
    mx = float(sys.argv[3]) if len(sys.argv) > 3 else 0.35
    thr = float(sys.argv[4]) if len(sys.argv) > 4 else -40.0
except (IndexError, ValueError):
    sys.exit("kullanım: bosluk_kisalt.py <giriş.wav> <çıkış.wav> [en_uzun_boşluk=0.35] [eşik_db=-40]")
if os.path.abspath(src) == os.path.abspath(dst):
    sys.exit("giriş ve çıkış aynı dosya olamaz: %s" % src)
w = wave.open(src); sr = w.getframerate(); ch = w.getnchannels(); sw = w.getsampwidth()
if sw != 2:
    sys.exit("yalnız 16 bit PCM WAV okunur (%s: %d bit)" % (src, sw * 8))
x = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, ch).astype(np.float32); w.close()
hop = int(sr * 0.01); n = len(x) // hop
db = np.array([20 * np.log10(np.sqrt(np.mean((x[i*hop:(i+1)*hop] / 32768) ** 2)) + 1e-9) for i in range(n)])
loud = db > thr
keep = np.ones(len(x), bool); i = 0
while i < n:
    if not loud[i]:
        j = i
        while j < n and not loud[j]: j += 1
        if i > 0 and j < n and (j - i) * hop > mx * sr:  # iç boşluk
            a = i * hop + int(mx * sr / 2); b = j * hop - int(mx * sr / 2)
            keep[a:b] = False
        i = j
    else: i += 1
y = x[keep]
# kesim noktalarında tıklamayı önle: kesimler sessizlikte olduğu için yeterli
out = wave.open(dst, 'wb'); out.setnchannels(ch); out.setsampwidth(sw); out.setframerate(sr)
out.writeframes(np.clip(y, -32768, 32767).astype(np.int16).tobytes()); out.close()
print('%s: %.2f → %.2f sn' % (src, len(x) / sr, len(y) / sr))
