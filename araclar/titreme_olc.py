# titreme_olc.py <kare_klasörü> <a> <b> [esik=25] [alt_kirp=150] [periyot=3] [kesme=20] [bolge=x0,y0,x1,y1]
#
# Kareler arası titreme ölçümü: f_%05d.jpg dizisinde a..b (dahil) arası ardışık kare çiftlerinde
# gri ton |fark| > esik (0-255) olan piksel yüzdesi.
#   esik      piksel farkı eşiği (varsayılan 25). 4. konumsal argüman olarak da yazılabilir.
#   alt_kirp  alttan atılan satır sayısı (alt kenar payı). Varsayılan: 1280 yükseklikte 150 px, başka yükseklikte orantılı.
#             5. konumsal argüman olarak da yazılabilir; 0 = kırpma yok.
#   periyot   faz çözümlemesi periyodu (varsayılan 3: "3 karede bir yenilenen" çizgi titremesi/boil; 2 ya da 4 de denenebilir).
#   kesme     bu yüzdeden büyük geçişler kesme/kararma sayılır, istatistiğe katılmaz (varsayılan 20).
#   bolge     yalnız bu dikdörtgeni ölç (piksel; alt_kirp yok sayılır). Hareketsiz bir bölgede değer ≈ 0 olmalı.
#
# Çıktı: ortalama / ortanca / en çok, kare indeksi % periyot fazına göre ortalama ve ortanca, geçiş değerleri.
# UYARI "periyodik tepe": bir fazın ortalaması diğer fazların her birinin ≥ 2,5 katı VE faz ortancaları arasındaki
# fark ≥ 0,5 puan ise (tek seferlik hızlı jest uyarı vermesin diye iki koşul birlikte aranır).
# Periyodik tepe = kare başına yeniden üretilen rastgelelik (çizgi "boil"i, değişen tohum, kaynayan gürültü).
#
# Kabul: `periyodik tepe yok` (çıkış kodu 0). Sabit kameralı, sabit ışıklı çekimde ortalama < %1 (hareketsiz bölgede `bolge=` ile ≈ 0).
# Karakteri ya da ışığı hareketli çekimde %1–5 ortalama ve faz ortancaları arasında 0,5 puanı aşan fark olağandır; orada yalnız
# çıkış koduna bak. Faz ortancası farkı (≤ 0,5 puan) yalnız en az 60 geçişlik durağan aralıkta ölçüttür.
# Periyodik tepe yokken ortanca farkı > 0,5 puan ve istatistiğe giren geçiş < 60 ise SONUÇ satırına
# "(kısa örnek: çekimin tamamını ya da bolge= ile durağan alanı ölç)" eklenir (çıkış kodu yine 0).
#
# Çıkış kodu: 0 = periyodik tepe yok, 1 = periyodik tepe var, 2 = kullanım/okuma hatası (numpy yoksa da 2).
# Gerekenler: numpy, ffmpeg/ffprobe (Pillow gerekmez; bpy ortamının Python'u ile de çalışır).
# Örnek:  <tts-env>/bin/python araclar/titreme_olc.py kareler/full 230 260
import sys, os, subprocess
try:
    import numpy as np
except ImportError:
    print("numpy yok: numpy kurulu bir Python ile çalıştır (ör. <tts-env>/bin/python araclar/titreme_olc.py ...)")
    sys.exit(2)


def main():
    pos = [a for a in sys.argv[1:] if "=" not in a]
    opt = dict(esik="25", alt_kirp=None, periyot="3", kesme="20", bolge=None)
    for a in sys.argv[1:]:
        if "=" in a:
            k, v = a.split("=", 1)
            if k not in opt:
                print("bilinmeyen seçenek: %s (esik= alt_kirp= periyot= kesme= bolge=)" % a)
                return 2
            opt[k] = v
    kullanim = "kullanım: titreme_olc.py <kare_klasörü> <a> <b> [esik=25] [alt_kirp=150] [periyot=3] [kesme=20] [bolge=x0,y0,x1,y1]"
    if len(pos) < 3:
        print(kullanim)
        return 2
    if len(pos) > 3:
        opt["esik"] = pos[3]
    if len(pos) > 4:
        opt["alt_kirp"] = pos[4]
    try:
        d, a, b = pos[0], int(pos[1]), int(pos[2])
        esik, P, kesme = float(opt["esik"]), int(opt["periyot"]), float(opt["kesme"])
        kirp_opt = int(opt["alt_kirp"]) if opt["alt_kirp"] is not None else None
        bolge = [int(x) for x in opt["bolge"].split(",")] if opt["bolge"] else None
        if P < 2 or (bolge is not None and len(bolge) != 4):
            raise ValueError
    except ValueError:
        print("sayı bekleniyordu (a, b, esik, alt_kirp, kesme, bolge=x0,y0,x1,y1; periyot ≥ 2)\n" + kullanim)
        return 2
    if b <= a:
        print("b > a olmalı")
        return 2
    eksik = [f for f in range(a, b + 1) if not os.path.exists(os.path.join(d, "f_%05d.jpg" % f))]
    if eksik:
        print("eksik kare: %s%s (%s/f_%%05d.jpg)" % (", ".join(map(str, eksik[:8])), " ..." if len(eksik) > 8 else "", d))
        return 2
    pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                         "-of", "csv=p=0", os.path.join(d, "f_%05d.jpg" % a)], capture_output=True, text=True)
    try:
        w, h = [int(v) for v in pr.stdout.strip().split(",")[:2]]
    except ValueError:
        print("ffprobe kare boyutunu okuyamadı: " + pr.stderr.strip()[-200:])
        return 2
    if bolge:
        x0, y0, x1, y1 = bolge
        bolge_ad = "bölge %d,%d-%d,%d" % (x0, y0, x1, y1)
    else:
        kirp = kirp_opt if kirp_opt is not None else int(round(150 * h / 1280))
        x0, y0, x1, y1 = 0, 0, w, h - kirp
        bolge_ad = "alt kırpma %d px" % kirp
    if not (0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h):
        print("geçersiz bölge/kırpma (%dx%d kare)" % (w, h))
        return 2
    n = b - a + 1
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-start_number", str(a), "-i", os.path.join(d, "f_%05d.jpg"),
                          "-frames:v", str(n), "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
    prev, v, ort_fark = None, [], []
    for k in range(n):
        buf = p.stdout.read(w * h)
        if len(buf) < w * h:
            print("kare okunamadı: f_%05d.jpg (boyutu farklı ya da bozuk olabilir)" % (a + k))
            p.kill()
            return 2
        g = np.frombuffer(buf, np.uint8).reshape(h, w)[y0:y1, x0:x1].astype(np.int16)
        if prev is not None:
            df = np.abs(g - prev)
            v.append(100.0 * float(np.mean(df > esik)))
            ort_fark.append(float(df.mean()))
        prev = g
    p.stdout.close()
    p.wait()
    v = np.array(v)
    kare = np.arange(a + 1, b + 1)                # geçişin SONRAKİ karesinin indeksi
    iyi = v <= kesme
    print("%s · kareler %d-%d (%d geçiş) · %dx%d · eşik %g · %s" % (d, a, b, len(v), w, h, esik, bolge_ad))
    if (~iyi).any():
        print("  kesme/kararma sayılan geçişler (> %%%g, istatistik dışı): %s" % (
            kesme, ", ".join("%d→%d %%%.1f" % (f - 1, f, x) for f, x in zip(kare[~iyi], v[~iyi]))))
    if iyi.sum() < 2 * P:
        print("  istatistik için yeterli geçiş yok (en az %d gerekir)" % (2 * P))
        return 2
    vi, ki = v[iyi], kare[iyi]
    kmax = int(np.argmax(vi))
    print("  |fark|>%g piksel: ort %%%.2f · ortanca %%%.2f · en az %%%.2f · en çok %%%.2f (kare %d→%d) · ort |fark| %.2f" % (
        esik, vi.mean(), float(np.median(vi)), vi.min(), vi.max(), ki[kmax] - 1, ki[kmax], float(np.mean(np.array(ort_fark)[iyi]))))
    fo = [float(vi[ki % P == j].mean()) if (ki % P == j).any() else float("nan") for j in range(P)]
    fm = [float(np.median(vi[ki % P == j])) if (ki % P == j).any() else float("nan") for j in range(P)]
    print("  faz (kare %% %d) ortalama: %s | ortanca: %s" % (P, " ".join("%.2f" % x for x in fo), " ".join("%.2f" % x for x in fm)))
    print("  geçişler: " + " ".join("%.1f" % x for x in v))
    if any(np.isnan(fo)):
        print("SONUÇ: faz çözümlemesi yapılamadı (aralık kısa)")
        return 2
    so, sm = sorted(fo), sorted(fm)
    oran = so[-1] / so[-2] if so[-2] > 0 else float("inf") if so[-1] > 0 else 1.0
    fark = sm[-1] - sm[-2]
    j = int(np.argmax(fo))
    if oran >= 2.5 and fark >= 0.5:
        print("SONUÇ: UYARI periyodik tepe — faz %d (kare %% %d) diğer fazların %.1f katı (ortalama %%%.2f; ortanca farkı %.2f puan). "
              "%d karede bir yinelenen titreme: kare başına değişen rastgelelik/tohum ya da çizgi 'boil'i var." % (j, P, oran, fo[j], fark, P))
        return 1
    ipucu = " (kısa örnek: çekimin tamamını ya da bolge= ile durağan alanı ölç)" if fark > 0.5 and len(vi) < 60 else ""
    print("SONUÇ: periyodik tepe yok (faz ortalaması tepe/ikinci %.2f; ortanca farkı %.2f puan) · ort %%%.2f%s%s" % (
        oran, fark, vi.mean(), "" if vi.mean() < 1.0 else " (sabit çekim için yüksek; hareketli çekimde olağan)", ipucu))
    return 0


if __name__ == "__main__":
    sys.exit(main())
