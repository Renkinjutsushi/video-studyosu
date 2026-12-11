# ses_agiz_korelasyon.py <video.mp4 | mix.wav> <retime.json> [r_min=0.75] [tarama=6]
#
# Dudak senkronu denetimi: ses izinin kare başına RMS zarfı ile retime.json'daki ağız açıklığı dizisi
# (mouth["çekim indeksi"], dub.py üretir) arasındaki Pearson korelasyonu.
#   - tüm ağız karelerinde r (gecikme 0)
#   - ±tarama kare gecikme taraması (en iyi r ve gecikmesi)
#   - çekim (replik) başına r ve en iyi gecikme
# KABUL: gecikme 0'daki r ≥ r_min (0,75) VE en iyi gecikme 0 ya da ±1 kare.
# Gecikme işareti: negatif = ağız verisi sesten GEÇ, pozitif = ERKEN (1 kare = 1/fps sn).
#
# Ne ölçer / ne ölçmez: sesin (videoya gömülü iz ya da mix.wav) retime.json ile aynı zamanlamada olduğunu doğrular
# (eski retime ile render, dub.py'den sonra değişen replik, kurguda kayan ses). Karedeki çizilmiş ağzı ÖLÇMEZ;
# sahne motoru mouth dizisini yanlış kareye uygularsa bunu ancak gözle (kontak / kare kare izleme) görürsün.
# Tek bir çekimde r düşükse (< 0,5) o replik büyük olasılıkla dub.py'den sonra değişmiştir: dub.py'yi yeniden çalıştır.
#
# Çıkış kodu: 0 = GEÇTİ (ya da replik yok) · 1 = KALDI (ses izi okunamadıysa da) · 2 = kullanım hatası, retime.json okunamadı
# ya da numpy yok. 0 ve 1'de son satır "SONUÇ: ..." ile başlar.
# Gerekenler: numpy, ffmpeg.   Örnek:  <tts-env>/bin/python araclar/ses_agiz_korelasyon.py cikti/<ad>.mp4 sahne/retime.json
import sys, json, subprocess
try:
    import numpy as np
except ImportError:
    print("numpy yok: numpy kurulu bir Python ile çalıştır (ör. <tts-env>/bin/python araclar/ses_agiz_korelasyon.py ...)")
    sys.exit(2)

SR = 48000


def corr(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 4 or a.std() == 0 or b.std() == 0:
        return float("nan")
    return float(np.corrcoef(a, b)[0, 1])


def main():
    kullanim = "kullanım: ses_agiz_korelasyon.py <video.mp4 | mix.wav> <retime.json> [r_min=0.75] [tarama=6]"
    pos = [a for a in sys.argv[1:] if "=" not in a]
    opt = dict(r_min=0.75, tarama=6)
    for a in sys.argv[1:]:
        if "=" in a:
            k, v = a.split("=", 1)
            if k not in opt:
                print("bilinmeyen seçenek: %s (r_min= tarama=)" % a)
                return 2
            try:
                opt[k] = float(v)
            except ValueError:
                print("sayı bekleniyordu: %s\n%s" % (a, kullanim))
                return 2
    if len(pos) != 2:
        print(kullanim)
        return 2
    src, rtp = pos
    r_min, L = opt["r_min"], int(opt["tarama"])
    try:
        d = json.load(open(rtp, encoding="utf-8"))
        fps, N = float(d.get("fps", 30)), int(d["nframes"])
        d["shots"]
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        print("retime.json okunamadı: %s (%s: %s)" % (rtp, type(e).__name__, e))
        return 2
    if not d.get("mouth"):
        print("SONUÇ: ATLANDI — retime.json içinde ağız verisi yok (replik yok)")
        return 0
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                       capture_output=True)
    if p.returncode != 0 or len(p.stdout) < 2:
        print("SONUÇ: KALDI — ses izi okunamadı: %s %s" % (src, p.stderr.decode("utf-8", "replace")[-200:].strip()))
        return 1
    x = np.frombuffer(p.stdout, dtype=np.int16).astype(np.float64) / 32768.0
    hop = SR / fps
    env = np.zeros(N)
    for k in range(N):
        seg = x[int(round(k * hop)):int(round((k + 1) * hop))]
        env[k] = np.sqrt(np.mean(seg ** 2)) if len(seg) else 0.0
    mouth = np.full(N, np.nan)
    aralik = {}
    for i, s in enumerate(d["shots"]):
        m = d["mouth"].get(str(i))
        if not m:
            continue
        st = int(round(s["na"] * fps))
        en = min(st + len(m), N)
        mouth[st:en] = m[:en - st]
        aralik[i] = (st, en)
    ok = ~np.isnan(mouth)
    idx = np.where(ok)[0]

    def r_at(lag, ks):
        kk = ks + lag
        g = (kk >= 0) & (kk < N)
        return corr(env[kk[g]], mouth[ks[g]])

    r0 = r_at(0, idx)
    tar = [(r_at(lag, idx), lag) for lag in range(-L, L + 1)]
    tar = [t for t in tar if not np.isnan(t[0])]
    best_r, best_lag = max(tar) if tar else (float("nan"), 0)
    print("ses: %.2f sn · video (retime): %d kare, %.2f sn, %g fps · ağız verili kare: %d" % (len(x) / SR, N, N / fps, fps, len(idx)))
    print("r (gecikme 0) = %.3f · en iyi r = %.3f, gecikme %+d kare" % (r0, best_r, best_lag))
    print("gecikme taraması: " + "  ".join("%+d:%.2f" % (lag, r) for r, lag in tar))
    dusuk = []
    for i, (st, en) in sorted(aralik.items()):
        ks = np.arange(st, en)
        ri = r_at(0, ks)
        tl = [(r_at(lag, ks), lag) for lag in range(-3, 4)]
        tl = [t for t in tl if not np.isnan(t[0])]
        bi = max(tl) if tl else (float("nan"), 0)
        isaret = ""
        if np.isnan(ri) or ri < 0.5:
            isaret = "  << DÜŞÜK"
            dusuk.append(i + 1)
        print("  çekim %2d  kare %4d-%4d  r=%.3f  (en iyi %.3f, %+d kare)%s" % (i + 1, st, en - 1, ri, bi[0], bi[1], isaret))
    neden = []
    if np.isnan(r0) or r0 < r_min:
        neden.append("r=%.3f < %.2f" % (r0, r_min))
    if abs(best_lag) > 1:
        neden.append("en iyi gecikme %+d kare (ağız verisi sesten %s)" % (best_lag, "geç" if best_lag < 0 else "erken"))
    not_ = ""
    if abs(best_lag) == 1 and best_r - r0 > 0.05:
        not_ = " | not: %+d karede r=%.3f (ağız verisi sesten 1 kare %s)" % (best_lag, best_r, "geç" if best_lag < 0 else "erken")
    if dusuk:
        not_ += " | uyarı: r<0,5 olan çekim(ler): %s (replik dub.py'den sonra değişmiş olabilir)" % ", ".join(map(str, dusuk))
    if neden:
        print("SONUÇ: KALDI — " + "; ".join(neden) + not_)
        return 1
    print("SONUÇ: GEÇTİ — r=%.3f (gecikme 0), en iyi gecikme %+d kare%s" % (r0, best_lag, not_))
    return 0


if __name__ == "__main__":
    sys.exit(main())
