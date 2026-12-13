# asr_kontrol.py <ses_klasörü | tek.wav> [timeline.json] [model=medium] [dil=tr] [satir=1,3] [--kelime]
#
# Replik seslerini Whisper (faster-whisper) ile yazıya döker; timeline verilirse beklenen metinle karşılaştırır.
#   <ses_klasörü>   içindeki line_N.wav dosyaları (N'ye göre sıralı). Tek bir .wav da verilebilir
#                   (ör. ses/ham/denemeler/line_7_2.wav; beklenen metin için N dosya adından ya da satir=N'den alınır).
#   timeline.json   {"lang": "tr", "shots": [[baş, bitiş, kamera, konuşan, metin, k_başı, k_sonu], ...]}
#                   N. replik = metni dolu N. çekim (1'den başlar). Altyazı metniyle karşılaştırılır (okunus.json ile değil).
#   model=          Whisper modeli (varsayılan medium; small hızlıdır ama özel adları yanlış duyar).
#   dil=            Whisper dili (varsayılan: timeline "lang", yoksa tr).
#   satir=1,3       yalnız bu replikler.
#   --kelime        kelime zaman damgaları + 50 ms enerji profili + uzun iç boşluklar. Fazla kelime ya da kuyruk sesi
#                   bulursa hazır ffmpeg kesim komutunu da basar ("öneri (...)" / "UYARI kuyruk sesi"); bulmazsa komut çıkmaz.
#
# Çıktı: replik başına süre, "kelime" benzerliği (kelime dizisi; voxcpm_secmeli.py ve xtts_secmeli.py'nin seçim ölçütü) ve "harf"
# benzerliği (boşluklar atılmış). Rakam↔yazı farkı tolere edilir (Türkçe: "2" ≈ "iki", "12" ≈ "on iki").
# kelime 1.00 = UYUMLU · harf 1.00 = yalnız kelime bölme farkı ("Diskomodu" / "Disko modu") · gerisi FARK (eksik/fazla listelenir).
# FARK çıkan repliği kulakla ya da daha büyük modelle doğrula: Whisper özel adları yanlış duyabilir.
# Çıkış kodu: 0 = çalıştı (FARK olsa da 0; son satırdaki ÖZET'i oku) · 1 = kullanım/okuma hatası (ileti stderr'de).
#
# Örnek:  <tts-env>/bin/python -I araclar/asr_kontrol.py ses/ham sahne/timeline.json model=medium
#         <tts-env>/bin/python -I araclar/asr_kontrol.py ses/ham/line_8.wav sahne/timeline.json --kelime
# Gerekenler: faster-whisper, numpy, ffmpeg. Model ilk kullanımda Hugging Face'ten iner (small ≈ 0,5 GB, medium ≈ 1,5 GB).
# Ses dosyası yolu faster-whisper'a verilmez: ffmpeg ile 16 kHz mono f32le çözülür, numpy dizisi verilir (PyAV sürüm hatalarını önler).
import sys, os, re, json, difflib, subprocess
import numpy as np

SR = 16000
_BIR = ["sıfır", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
_ON = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]


def sayi_tr(n):
    """0..999999 → Türkçe okunuş ("12" → "on iki", "150" → "yüz elli")."""
    if n == 0:
        return _BIR[0]
    out = []
    if n >= 1000:
        b = n // 1000
        out += ([] if b == 1 else [sayi_tr(b)]) + ["bin"]
        n %= 1000
    if n >= 100:
        y = n // 100
        out += ([] if y == 1 else [_BIR[y]]) + ["yüz"]
        n %= 100
    if n >= 10:
        out.append(_ON[n // 10])
        n %= 10
    if n:
        out.append(_BIR[n])
    return " ".join(out)


def norm(s, dil="tr"):
    """Karşılaştırma için kelime listesi: küçük harf, noktalama yok, (tr) rakamlar yazıya çevrilmiş."""
    if dil == "tr":
        s = s.replace("I", "ı").replace("İ", "i")
    s = s.lower().replace("â", "a").replace("î", "i").replace("û", "u")
    s = re.sub(r"['’`]", "", s)                     # "5'te" → "5te" → "beşte"
    if dil == "tr":
        s = re.sub(r"\d+", lambda m: " " + sayi_tr(int(m.group())) if len(m.group()) <= 6 else m.group(), s)
    s = re.sub(r"[\u0300-\u036f]", "", s)          # birleşen işaretler ("İ".lower() artığı)
    return re.sub(r"[^\w ]", " ", s.replace("_", " ")).split()


def benzerlik(beklenen, duyulan, dil="tr"):
    """(kelime oranı, harf oranı, eksik kelimeler, fazla kelimeler)"""
    a, b = norm(beklenen, dil), norm(duyulan, dil)
    sm = difflib.SequenceMatcher(None, a, b)
    eksik, fazla = [], []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op in ("delete", "replace"):
            eksik += a[i1:i2]
        if op in ("insert", "replace"):
            fazla += b[j1:j2]
    harf = difflib.SequenceMatcher(None, "".join(a), "".join(b)).ratio()
    return sm.ratio(), harf, eksik, fazla


def coz(path):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                       capture_output=True)
    if r.returncode != 0 or not r.stdout:
        sys.exit("ffmpeg çözemedi: %s\n%s" % (path, r.stderr.decode("utf-8", "replace")[-300:]))
    return np.frombuffer(r.stdout, np.float32)


def enerji(a, win=0.05):
    w = int(SR * win)
    return [max(-99, int(round(20 * np.log10(np.sqrt(np.mean(a[i:i + w] ** 2)) + 1e-9)))) for i in range(0, len(a), w)]


def en_sessiz(db, t0, t1, win=0.05):
    """[t0, t1] aralığında enerjisi en düşük 50 ms penceresinin orta zamanı (kesim noktası adayı)."""
    i0 = max(0, int(t0 / win))
    i1 = min(len(db) - 1, max(i0, int(t1 / win)))
    k = min(range(i0, i1 + 1), key=lambda i: db[i])
    return (k + 0.5) * win


def kelime_raporu(path, a, words, beklenen, dil):
    db = enerji(a)
    sure = len(a) / SR
    # duyulan kelimeleri beklenen metinle hizala: '+' = fazla, '~' = farklı duyulan
    isaret = [""] * len(words)
    if beklenen is not None:
        b_tok, sahip = [], []
        for wi, w in enumerate(words):
            for tk in norm(w.word, dil):
                b_tok.append(tk)
                sahip.append(wi)
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, norm(beklenen, dil), b_tok).get_opcodes():
            if op in ("insert", "replace"):
                for j in range(j1, j2):
                    isaret[sahip[j]] = "+" if op == "insert" else "~"
    print("   kelimeler (baş-bitiş sn; + fazla, ~ farklı duyulan):")
    print("     " + " | ".join("%.2f-%.2f %s%s" % (w.start, w.end, isaret[i], w.word.strip()) for i, w in enumerate(words)))
    if words:
        print("   son kelime bitişi %.2f sn · dosya %.2f sn" % (words[-1].end, sure))
        # dökümde görünmeyen kuyruk sesi: son kelimeden >= 0,15 sn sonra, en az 100 ms süren, -35 dB üstü enerji
        k0 = int((words[-1].end + 0.15) / 0.05) + 1
        sesli = [k for k in range(k0, len(db) - 1) if db[k] > -35 and db[k + 1] > -35]
        if sesli and isaret[-1] != "+":
            t = en_sessiz(db, words[-1].end - 0.05, sesli[0] * 0.05)
            print('   UYARI kuyruk sesi: %.2f-%.2f sn arasında dökümde olmayan ses var. Dinle; gerekiyorsa:' % (sesli[0] * 0.05, (sesli[-1] + 2) * 0.05))
            print('     ffmpeg -v error -y -i %s -af "atrim=0:%.2f,afade=t=out:st=%.2f:d=0.04" <çıktı.wav>' % (path, t, max(t - 0.04, 0)))
    print("   enerji (dB, 50 ms pencere; her satır 1 sn):")
    for s in range(0, len(db), 20):
        print("     %2d sn | %s" % (s // 20, " ".join("%3d" % v for v in db[s:s + 20])))
    # uzun iç boşluklar (-40 dB altı, >= 0,30 sn; bosluk_kisalt.py ile kısaltılır)
    sessiz = [v < -40 for v in db]
    bos, i = [], 0
    while i < len(db):
        if sessiz[i]:
            j = i
            while j < len(db) and sessiz[j]:
                j += 1
            if i > 0 and j < len(db) and (j - i) * 0.05 >= 0.30:
                bos.append("%.2f-%.2f (%.2f sn)" % (i * 0.05, j * 0.05, (j - i) * 0.05))
            i = j
        else:
            i += 1
    print("   iç boşluklar (< -40 dB, ≥ 0,30 sn): " + (", ".join(bos) if bos else "yok"))
    # kesim önerisi: '+' işaretli ardışık kelime grupları
    if "+" in isaret:
        i = 0
        while i < len(words):
            if isaret[i] != "+":
                i += 1
                continue
            j = i
            while j + 1 < len(words) and isaret[j + 1] == "+":
                j += 1
            ad = " ".join(w.word.strip() for w in words[i:j + 1])
            if j == len(words) - 1 and i > 0:       # kuyruk
                t = en_sessiz(db, words[i - 1].end - 0.05, words[i].start + 0.10)
                print('   öneri (kuyruk "%s"): ffmpeg -v error -y -i %s -af "atrim=0:%.2f,afade=t=out:st=%.2f:d=0.04" <çıktı.wav>'
                      % (ad, path, t, max(t - 0.04, 0)))
            elif i == 0:                             # baştaki fazlalık
                t = en_sessiz(db, words[j].end - 0.05, words[j + 1].start + 0.10) if j + 1 < len(words) else 0.0
                print('   öneri (baştaki "%s"): ffmpeg -v error -y -i %s -af "atrim=%.2f,asetpts=PTS-STARTPTS,afade=t=in:d=0.03" <çıktı.wav>'
                      % (ad, path, t))
            else:                                    # ortadaki fazlalık
                t1 = en_sessiz(db, words[i - 1].end - 0.05, words[i].start + 0.10)
                t2 = en_sessiz(db, words[j].end - 0.05, words[j + 1].start + 0.10)
                print('   öneri (ortadaki "%s"): ffmpeg -v error -y -i %s -filter_complex '
                      '"[0]atrim=0:%.2f,afade=t=out:st=%.2f:d=0.03[a];[0]atrim=%.2f,asetpts=PTS-STARTPTS,afade=t=in:d=0.03[b];[a][b]concat=n=2:v=0:a=1" <çıktı.wav>'
                      % (ad, path, t1, max(t1 - 0.03, 0), t2))
            i = j + 1
        print("   (öneriler kelime damgası + enerji çukurundan türetilir. Küçük model fazladan kelime UYDURABİLİR: kesmeden önce\n"
              "    model=medium ile aynı fazlalığı doğrula; kesimden sonra bu aracı yeniden çalıştır)")


def main():
    argv = sys.argv[1:]
    kelime = "--kelime" in argv
    opt = dict(model="medium", dil=None, satir=None)
    pos = []
    for a in argv:
        if a == "--kelime":
            continue
        k, eq, v = a.partition("=")
        if eq and k in opt:
            opt[k] = v
        elif eq:
            sys.exit("bilinmeyen seçenek: %s (model= dil= satir= --kelime)" % a)
        else:
            pos.append(a)
    if not pos:
        sys.exit("kullanım: asr_kontrol.py <ses_klasörü | tek.wav> [timeline.json] [model=medium] [dil=tr] [satir=1,3] [--kelime]")
    kaynak = pos[0]
    metinler, tl_dil = {}, None
    if len(pos) > 1:
        tl = json.load(open(pos[1], encoding="utf-8"))
        tl_dil = tl.get("lang")
        n = 0
        for shot in tl["shots"]:
            if shot[4]:
                n += 1
                metinler[n] = shot[4]
    dil = opt["dil"] or tl_dil or "tr"
    secili = set(int(x) for x in opt["satir"].split(",")) if opt["satir"] else None

    isler = []          # (N ya da None, yol)
    if os.path.isfile(kaynak):
        m = re.match(r"line_(\d+)", os.path.basename(kaynak))
        n = (sorted(secili)[0] if secili and len(secili) == 1 else (int(m.group(1)) if m else None))
        isler.append((n, kaynak))
    elif os.path.isdir(kaynak):
        for f in os.listdir(kaynak):
            m = re.match(r"line_(\d+)\.wav$", f)
            if m and (secili is None or int(m.group(1)) in secili):
                isler.append((int(m.group(1)), os.path.join(kaynak, f)))
        isler.sort()
        if not isler:
            sys.exit("%s içinde line_N.wav yok" % kaynak)
    else:
        sys.exit("bulunamadı: %s" % kaynak)

    from faster_whisper import WhisperModel
    asr = WhisperModel(opt["model"], device="cpu", compute_type="int8")
    uyumlu, farkli, eksik_ses = 0, [], []
    for n, path in isler:
        a = coz(path)
        segs, _ = asr.transcribe(a, language=dil, beam_size=5, word_timestamps=kelime)
        segs = list(segs)
        duyulan = " ".join(s.text.strip() for s in segs)
        words = [w for s in segs for w in (s.words or [])] if kelime else []
        beklenen = metinler.get(n) if n is not None else None
        ad = os.path.basename(path)
        if beklenen is None:
            print("%s  %.2f sn" % (ad, len(a) / SR))
            print("   duyulan : %s" % duyulan, flush=True)
        else:
            kr, hr, eks, faz = benzerlik(beklenen, duyulan, dil)
            if kr >= 0.9995:
                durum = "UYUMLU"
                uyumlu += 1
            elif hr >= 0.9995:
                durum = "UYUMLU (yalnız kelime bölme farkı)"
                uyumlu += 1
            else:
                durum = "FARK"
                farkli.append("%d (%.2f)" % (n, kr))
            print("%s  %.2f sn  kelime %.2f  harf %.2f  %s" % (ad, len(a) / SR, kr, hr, durum))
            if not durum.startswith("UYUMLU") or kr < 0.9995:
                print("   beklenen: %s" % beklenen)
            print("   duyulan : %s" % duyulan)
            if durum == "FARK":
                print("   eksik: %s | fazla: %s" % (" ".join(eks) or "-", " ".join(faz) or "-"))
            sys.stdout.flush()
        if kelime:
            kelime_raporu(path, a, words, beklenen, dil)
            sys.stdout.flush()
    if metinler and os.path.isdir(kaynak):
        var = set(n for n, _ in isler)
        eksik_ses = [str(n) for n in sorted(metinler) if n not in var and (secili is None or n in secili)]
    if metinler:
        print("ÖZET: %d/%d uyumlu%s%s | model=%s dil=%s" % (
            uyumlu, uyumlu + len(farkli),
            (" | fark: " + ", ".join(farkli)) if farkli else "",
            (" | SES DOSYASI YOK: line_" + ", line_".join(eksik_ses)) if eksik_ses else "",
            opt["model"], dil))


if __name__ == "__main__":
    main()
