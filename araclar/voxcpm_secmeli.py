# voxcpm_secmeli.py <timeline.json> <çıktı_klasörü> [deneme=3] [satırlar=1,2,...] [kip=referans] [asr=small] [dil=<timeline lang>] [tohum=0] [adım=10] [cfg=2.0]
# voxcpm_secmeli.py --tasarla <timeline.json> [karakterler=a,b] [deneme=3] [asr=small] [dil=...] [tohum=0] [adım=10] [cfg=2.0]
#
# Her repliği VoxCPM2 (OpenBMB, Apache-2.0) ile birkaç kez üretir, Whisper ile yazıya döker ve altyazı metnine en yakın
# (eşitlikte en kısa) denemeyi <çıktı_klasörü>/line_N.wav olarak seçer. Denemeler <çıktı_klasörü>/denemeler/line_N_k.wav.
#   N. replik = timeline "shots" içinde metni dolu N. çekim (1'den başlar). satırlar verilirse yalnız onlar üretilir.
#   deneme  replik başına en çok deneme (varsayılan 3; sorunlu replikte 6). En az 2 deneme üretilir; tam eşleşme varsa durur.
#   asr     seçimde kullanılan Whisper modeli (small hızlı; özel adları yanlış duyabilir → sonra asr_kontrol.py model=medium).
#           small 1.00 verip medium FARK diyorsa seçimi de medium yapsın: asr=medium (ölçüm: bellek tepe 11,1 GB).
#   kip     referans (varsayılan) = karakter sesi yalnız tını referansıdır; replik kendi tonlamasıyla okunur.
#           devam = model karakter sesi kaydını ve örnek cümlesini "önceki konuşma" sayıp repliği onun devamı gibi üretir:
#           zor replikte daha isabetli (ölçüm: 4 zor replik × 4 deneme, harf benzerliği 0,96'ya karşı 0,91), ≈ %35 daha yavaş;
#           tonlama örnek cümleye yaklaşır. Yalnız tasarlanmış karakter sesiyle çalışır (referans kayıtlı klonda yok).
#   tohum   rastgelelik tohumu; aynı tohum, aynı metin, aynı kip ve aynı karakter sesi AYNI denemeleri verir: komutu aynen
#           yinelemek yeni ses üretmez. Onarım turunda yeni denemeler için tohum=1 (sonra 2, 3…) yaz ya da okunuşu/kipi değiştir.
#   adım    yayılım adımı (inference_timesteps; 10 denendi) · cfg yönlendirme katsayısı (cfg_value; 2.0 denendi).
#   deneme ve satırlar bu sırayla konumsal yazılır (6 2,7) ya da adıyla (deneme=6 satırlar=2,7; sıra fark etmez).
# Benzerlik kelime dizisi üzerindendir; Türkçede rakam↔yazı farkı sayılmaz ("2" ≈ "iki").
#
# KARAKTER SESİ — timeline.json ile AYNI KLASÖRDEKİ sesler.json:
#   {"karakter": {"tarif": "An elderly grandmother, warm, calm and gentle voice, unhurried pace"}}
#   tarif  sesin metinle tarifi (İngilizce yazıldı ve denendi: yaş, cinsiyet, tını, tempo; parantez içermez). Gerçek ya da ünlü bir kişiyi tarif etme.
#   ornek  (isteğe bağlı) ses tasarlanırken okutulacak 12–20 kelimelik düz cümle, diyalog dilinde. Yazılmazsa hazır cümle
#          (tr, en) ya da karakterin kendi replikleri kullanılır.
#   İlk çalıştırmada her karakter için tariften bir KARAKTER SESİ üretilir: <timeline klasörü>/sesler/<karakter>.wav
#   (+ .json: tarif, örnek cümle, tohum, döküm puanı). Replikler bu kaydı ses referansı alır; kayıt durdukça ses aynı kalır.
#   Dizi boyunca SİLME; bölüm arşivine de kopyala. Kayıt varsa yeniden tasarlanmaz (tarif değişmişse UYARI basılır).
#   Sesi değiştirmek için: --tasarla <timeline.json> karakterler=<ad> [tohum=<başka sayı>]  (eskisi <ad>.onceki.wav + .onceki.json olur),
#   sonra o karakterin repliklerini yeniden üret. --tasarla karaktersiz yazılırsa yalnız kaydı olmayanlar tasarlanır.
#   Değer .wav ile biterse o kayıt ses referansı olur = SES KLONLAMA (yol: proje köküne ya da timeline klasörüne göre).
#   Klonlama yalnız KLON_IZNI=1 ortam değişkeniyle çalışır; yoksa betik model yüklenmeden açıklayıcı iletiyle çıkar.
#   KLON_IZNI=1 yazmadan önce kullanıcıya sor: "Bu kayıttaki ses kimin; sahibi klonlanmasına açıkça izin verdi mi?"
#   Açık evet yoksa {"tarif": ...} yaz. Çalışınca: KLON  <karakter> <- <yol>  (izin kullanıcı tarafından doğrulandı)
# okunus.json  {"N": "modele verilecek okunuş"}  (isteğe bağlı; altyazı ve karşılaştırma her zaman timeline metnidir).
#   Okunuş "(...)" ile başlarsa parantez içi OKUNMAZ, üslup yönergesi sayılır: "(shouting, panicked)Dur! Yapma!".
#   Altyazı metni parantezle başlıyorsa okunuşa parantezsiz hâlini yaz.
#
# LİSANS: VoxCPM2 kodu ve modeli Apache-2.0 (ticari kullanım serbest). Model kartı yapay zekâ ürünü sesin öyle
# etiketlenmesini ister; kişi taklidi, dolandırıcılık ve yanıltıcı içerik yasaktır.
# Çıkış kodu: 0 = istenenler üretildi (benzerlik düşük olsa da 0; SEÇİLDİ / TASARLANDI satırlarındaki puana bak) ·
#             1 = hata, ileti stderr'de (KLON_IZNI eksik, sesler.json eksik/yanlış, kullanım hatası).
# Örnek:  <tts-env>/bin/python -I araclar/voxcpm_secmeli.py sahne/timeline.json ses/ham 3
#         <tts-env>/bin/python -I araclar/voxcpm_secmeli.py sahne/timeline.json ses/ham 6 2,7 kip=devam
#         <tts-env>/bin/python -I araclar/voxcpm_secmeli.py --tasarla sahne/timeline.json karakterler=can tohum=7
# Gerekenler: voxcpm, torch, soundfile, faster-whisper, numpy, ffmpeg/ffprobe. Model ilk çalıştırmada iner (≈ 5 GB);
# bellek tepe ≈ 9–12 GB (CPU'da ölçüldü). GPU şart değil: 4 çekirdek CPU'da 1 sn ses ≈ 5–6,5 sn üretim.
import os, sys, json, re, difflib, subprocess, time, zlib
import numpy as np

MODEL = "openbmb/VoxCPM2"
KULLANIM = ("kullanım: voxcpm_secmeli.py <timeline.json> <çıktı_klasörü> [deneme=3] [satırlar=1,2,...] [kip=referans|devam] [asr=small] "
            "[dil=<timeline lang>] [tohum=0] [adım=10] [cfg=2.0]\n"
            "         voxcpm_secmeli.py --tasarla <timeline.json> [karakterler=a,b] [deneme=3] [tohum=0] ...")
ADLAR = {"deneme": "deneme", "satırlar": "satirlar", "satirlar": "satirlar", "asr": "asr", "dil": "dil", "tohum": "tohum",
         "adım": "adim", "adim": "adim", "cfg": "cfg", "karakterler": "karakterler", "kip": "kip"}
TASARLA = len(sys.argv) > 1 and sys.argv[1] == "--tasarla"
kv, pos = {}, []
for a in sys.argv[2 if TASARLA else 1:]:
    k, esit, v = a.partition("=")
    if esit and k in ADLAR:
        kv[ADLAR[k]] = v                    # adıyla verilen (deneme=6): sıradan bağımsız
    elif esit and os.sep not in a and not os.path.exists(a):
        sys.exit("bilinmeyen seçenek: %s\n%s" % (a, KULLANIM))
    else:
        pos.append(a)
if len(pos) < (1 if TASARLA else 2):
    sys.exit(KULLANIM)
tlp = pos[0]
out = None if TASARLA else pos[1]
bos = [k for k in (["deneme"] if TASARLA else ["deneme", "satirlar"]) if k not in kv]   # adıyla verilmeyenler konumsaldan dolar
ek = pos[1 if TASARLA else 2:]
try:
    if len(ek) > len(bos):
        raise ValueError
    kv.update(zip(bos, ek))
    tries = int(kv.get("deneme", 3))
    only = set(map(int, kv["satirlar"].split(","))) if kv.get("satirlar") else None
    tohum = int(kv.get("tohum", 0))
    adim = int(kv.get("adim", 10))
    cfg = float(kv.get("cfg", 2.0))
    kip = kv.get("kip", "referans")
    if tries < 1 or adim < 1 or tohum < 0 or kip not in ("referans", "devam"):
        raise ValueError
except ValueError:
    sys.exit("deneme ≥ 1 ve adım ≥ 1 tam sayı, tohum ≥ 0 tam sayı, cfg ondalık sayı, satırlar 1,2,..., kip referans ya da devam olmalı\n" + KULLANIM)
if TASARLA and ("satirlar" in kv or "kip" in kv):
    sys.exit("--tasarla ile satırlar ve kip yazılmaz\n" + KULLANIM)
if not TASARLA and "karakterler" in kv:
    sys.exit("karakterler yalnız --tasarla ile yazılır\n" + KULLANIM)
base = os.path.dirname(os.path.abspath(tlp))
tl = json.load(open(tlp, encoding="utf-8"))
lang = kv.get("dil") or tl.get("lang") or "tr"

BICIM = '{"tarif": "A young woman, clear, cheerful voice"}'
vp = os.path.join(base, "sesler.json")
replikler = [(s[3], s[4]) for s in tl["shots"] if s[4]]            # N. replik = replikler[N-1]
konusanlar = sorted(set(k for k, _ in replikler), key=str)
if only:
    olmayan = sorted(n for n in only if not 1 <= n <= len(replikler))
    if olmayan:
        sys.exit("satırlar: timeline'da olmayan replik numarası: %s (replik sayısı %d)" % (", ".join(map(str, olmayan)), len(replikler)))
if not os.path.exists(vp):
    sys.exit("sesler.json yok: %s\nBiçim: {%s}" % (vp, ", ".join('"%s": %s' % (k, BICIM) for k in konusanlar)))
voices = json.load(open(vp, encoding="utf-8"))
eksik = [str(k) for k in konusanlar if k not in voices]
if eksik:
    sys.exit("sesler.json içinde ses atanmamış karakter(ler): %s\nBiçim: \"<karakter>\": %s" % (", ".join(eksik), BICIM))
okp = os.path.join(base, "okunus.json")
okunus = json.load(open(okp, encoding="utf-8")) if os.path.exists(okp) else {}
istenen = [k.strip() for k in kv.get("karakterler", "").split(",") if k.strip()]
yok = [k for k in istenen if k not in voices]
if yok:
    sys.exit("karakterler: sesler.json'da olmayan karakter: %s" % ", ".join(yok))

HAZIR_ORNEK = {
    "tr": "Merhaba, bugün hava çok güzel. Birazdan dışarı çıkıp kısa bir yürüyüş yapacağım, sonra da eve dönüp çay içeceğim.",
    "en": "Hello, the weather is lovely today. I am going out for a short walk in a moment, and then I will come back home for tea.",
}
SES_KLASORU = os.path.join(base, "sesler")


def dosya_adi(k):
    return re.sub(r"[^\w-]", "_", str(k))


def kisa(p):
    """İletilerde yol: çalışma klasörüne göre."""
    try:
        return os.path.relpath(p)
    except ValueError:
        return p


def ornek_cumle(k, v):
    """Ses tasarlanırken okutulacak cümle: sesler.json "ornek" → hazır cümle (tr, en) → karakterin kendi replikleri."""
    o = str(v.get("ornek") or "").strip()
    if o:
        return o
    if lang in HAZIR_ORNEK:
        return HAZIR_ORNEK[lang]
    kelimeler = " ".join(s[4] for s in tl["shots"] if s[4] and s[3] == k).split()
    return " ".join(kelimeler[:24])


def ses_plani(k, v, klon_denet=True):
    """sesler.json değeri → ("tasarim", ref_yolu, tarif, örnek) ya da ("klon", yol, None, None)."""
    if isinstance(v, dict):
        tarif = str(v.get("tarif") or "").strip()
        if not tarif:
            sys.exit('sesler.json: "%s" için "tarif" boş. Biçim: %s' % (k, BICIM))
        if "(" in tarif or ")" in tarif:
            sys.exit('sesler.json: "%s" tarifinde parantez olamaz (tarif modele parantez içinde verilir): %s' % (k, tarif))
        return ("tasarim", os.path.join(SES_KLASORU, dosya_adi(k) + ".wav"), tarif, ornek_cumle(k, v))
    v = str(v).strip()
    if v.lower().endswith(".wav"):
        if not klon_denet:
            return ("klon", v, None, None)
        if os.environ.get("KLON_IZNI") != "1":
            sys.exit('sesler.json: "%s" için referans kaydı verilmiş (%s) = SES KLONLAMA. Çalıştırılmadı.\n'
                     'Klonlama yalnız ses sahibinin açık izniyle yapılır. Kullanıcıya sor: '
                     '"Bu kayıttaki ses kimin; sahibi klonlanmasına açıkça izin verdi mi?"\n'
                     'Açık evet aldıysan komutun başına KLON_IZNI=1 ekle; almadıysan sesler.json\'a %s yaz.' % (k, v, BICIM))
        for p in (v, os.path.join(base, v)):
            if os.path.isfile(p):
                print("KLON  %s <- %s  (izin kullanıcı tarafından doğrulandı)" % (k, p), flush=True)
                return ("klon", p, None, None)
        sys.exit("sesler.json: referans kaydı bulunamadı: %s" % v)
    sys.exit('sesler.json: "%s": "%s" VoxCPM2 için geçerli değil (XTTS-v2 hazır ses adı olabilir).\n'
             'VoxCPM2 biçimi: "%s": %s   (ya da izinli referans kaydı: "…/ses.wav" + KLON_IZNI=1)' % (k, v, k, BICIM))


hedef = istenen if TASARLA and istenen else konusanlar
if not TASARLA and only:                 # yalnız üretilecek replikleri konuşanlar (ötekilerin sesi gerekmez)
    hedef = [k for k in konusanlar if any(replikler[n - 1][0] == k for n in only)]
plan = dict((k, ses_plani(k, voices[k], klon_denet=not TASARLA)) for k in hedef)   # --tasarla klonlamaz: izin sorulmaz
if TASARLA:
    klonlar = [k for k in istenen if plan[k][0] == "klon"]
    if klonlar:
        sys.exit("--tasarla: referans kayıtlı karakter tasarlanmaz: %s" % ", ".join(klonlar))
elif kip == "devam":
    klonlar = [k for k in hedef if plan[k][0] == "klon"]
    if klonlar:
        sys.exit("kip=devam yalnız tasarlanmış karakter sesiyle çalışır; referans kayıtlı karakter(ler): %s\n"
                 "Bu karakterlerin repliklerini kip yazmadan üret (satırlar=... ile ayır)." % ", ".join(klonlar))
    for k in hedef:                      # var olan kaydın örnek cümlesi gerekir (kaydı olmayan birazdan tasarlanır)
        ref = plan[k][1]
        if os.path.exists(ref):
            try:
                json.load(open(ref[:-4] + ".json", encoding="utf-8"))["ornek"]
            except Exception:
                sys.exit("kip=devam: %s yanında örnek cümleyi taşıyan .json yok; karakter sesini --tasarla ile yeniden üret "
                         "ya da kip yazmadan üret" % kisa(ref))

import torch
import soundfile as sf
from voxcpm import VoxCPM
from faster_whisper import WhisperModel

t_yuk = time.time()
model = VoxCPM.from_pretrained(MODEL, load_denoiser=False, optimize=False)
SR = model.tts_model.sample_rate
asr = WhisperModel(kv.get("asr", "small"), device="cpu", compute_type="int8")
print("MODEL  %s  %d Hz  yükleme %.0f sn" % (MODEL, SR, time.time() - t_yuk), flush=True)

_BIR = ["sıfır", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
_ON = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]


def sayi_tr(n):
    """0..999999 → Türkçe okunuş ("12" → "on iki")."""
    if n == 0:
        return _BIR[0]
    o = []
    if n >= 1000:
        b = n // 1000
        o += ([] if b == 1 else [sayi_tr(b)]) + ["bin"]
        n %= 1000
    if n >= 100:
        y = n // 100
        o += ([] if y == 1 else [_BIR[y]]) + ["yüz"]
        n %= 100
    if n >= 10:
        o.append(_ON[n // 10])
        n %= 10
    if n:
        o.append(_BIR[n])
    return " ".join(o)


def norm(s):
    """Karşılaştırma için kelime listesi (asr_kontrol.py ile aynı kural)."""
    if lang == "tr":
        s = s.replace("I", "ı").replace("İ", "i")
    s = s.lower().replace("â", "a").replace("î", "i").replace("û", "u")
    s = re.sub(r"['’`]", "", s)
    if lang == "tr":
        s = re.sub(r"\d+", lambda m: " " + sayi_tr(int(m.group())) if len(m.group()) <= 6 else m.group(), s)
    s = re.sub(r"[̀-ͯ]", "", s)
    return re.sub(r"[^\w ]", " ", s.replace("_", " ")).split()


def hear(path):
    a = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                                     capture_output=True).stdout, np.float32)
    segs, _ = asr.transcribe(a, language=lang, beam_size=3)
    return " ".join(s.text.strip() for s in segs)


uretim_sn = ses_sn = 0.0


def uret(path, tohum_no, **kw):
    """Tek deneme üretir, 16 bit mono WAV yazar; (süre sn) döner."""
    global uretim_sn, ses_sn
    torch.manual_seed(tohum_no)
    t0 = time.time()
    wav = model.generate(cfg_value=cfg, inference_timesteps=adim, **kw)
    sf.write(path, wav, SR, subtype="PCM_16")
    d = len(wav) / float(SR)
    uretim_sn += time.time() - t0
    ses_sn += d
    return d


def sec(etiket, yollar, metin, beklenen, taban, kisa_once, **kw):
    """En çok `tries` deneme üretir; (puan, süre, yol, duyulan, deneme no) döner. beklenen = karşılaştırma metni."""
    best = None
    for k in range(tries):
        p = yollar(k)
        d = uret(p, taban + k, text=metin, **kw)
        heard = hear(p)
        score = difflib.SequenceMatcher(None, norm(beklenen), norm(heard)).ratio()
        print("  %s.%d  %.2f  %.2fs  %s" % (etiket, k, score, d, heard), flush=True)
        anahtar = (score, -d) if kisa_once else (score,)
        if best is None or anahtar > best[0]:
            best = (anahtar, score, d, p, heard, k)
        if best[1] == 1.0 and k >= 1:
            break
    return best[1:]


def tasarla(k):
    """Tariften karakter sesi üretir: sesler/<karakter>.wav + .json. Varsa eskisi <karakter>.onceki.wav + .onceki.json olur."""
    _, ref, tarif, ornek = plan[k]
    os.makedirs(os.path.join(SES_KLASORU, "denemeler"), exist_ok=True)
    taban = tohum * 100003 + zlib.crc32(str(k).encode("utf-8")) % 50000 * 2 + 1
    puan, d, p, heard, kno = sec("ses:%s" % k, lambda i: os.path.join(SES_KLASORU, "denemeler", "%s_%d.wav" % (dosya_adi(k), i)),
                                 "(%s)%s" % (tarif, ornek), ornek, taban, False)
    if os.path.exists(ref):
        os.replace(ref, ref[:-4] + ".onceki.wav")
        if os.path.exists(ref[:-4] + ".json"):
            os.replace(ref[:-4] + ".json", ref[:-4] + ".onceki.json")
    subprocess.run(["cp", p, ref])
    json.dump({"tarif": tarif, "ornek": ornek, "tohum": tohum, "deneme": kno, "puan": round(puan, 3), "model": MODEL},
              open(ref[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("TASARLANDI %s  %.2f  %.2fs  %s  ← (%s)" % (k, puan, d, kisa(ref), tarif), flush=True)
    if d < 3.0:
        print("UYARI %s: karakter sesi kaydı kısa (%.1f sn); \"ornek\" cümlesini uzat ve --tasarla ile yenile" % (k, d), flush=True)


for k in hedef:
    tur, ref, tarif, _ = plan[k]
    if tur != "tasarim":
        if TASARLA:
            print("ATLANDI %s: referans kayıtlı karakter tasarlanmaz" % k, flush=True)
        continue
    if (TASARLA and (k in istenen or not os.path.exists(ref))) or (not TASARLA and not os.path.exists(ref)):
        tasarla(k)
    else:
        try:
            eski = json.load(open(ref[:-4] + ".json", encoding="utf-8")).get("tarif")
        except Exception:
            eski = None
        if eski is not None and eski != tarif:
            print("UYARI %s: sesler.json'daki tarif değişmiş ama kayıtlı karakter sesi kullanılıyor (%s). "
                  "Yeni tarifle üretmek için: --tasarla <timeline.json> karakterler=%s" % (k, kisa(ref), k), flush=True)
        print("SES   %s <- %s" % (k, kisa(ref)), flush=True)

if not TASARLA:
    os.makedirs(os.path.join(out, "denemeler"), exist_ok=True)
    n = 0
    for shot in tl["shots"]:
        spk, text = shot[3], shot[4]
        if not text:
            continue
        n += 1
        if only and n not in only:
            continue
        say = okunus.get(str(n), text).replace('"', "")
        ref = plan[spk][1]
        kw = dict(reference_wav_path=ref)
        if kip == "devam":
            kw.update(prompt_wav_path=ref, prompt_text=json.load(open(ref[:-4] + ".json", encoding="utf-8"))["ornek"])
        puan, d, p, heard, _ = sec(str(n), lambda i, n=n: os.path.join(out, "denemeler", "line_%d_%d.wav" % (n, i)),
                                   say, text, tohum * 100003 + 1000 * n, True, **kw)
        subprocess.run(["cp", p, os.path.join(out, "line_%d.wav" % n)])
        print("SEÇİLDİ %d  %.2f  %.2fs  %s" % (n, puan, d, heard), flush=True)
if ses_sn:
    print("SÜRE  üretilen ses %.1f sn · üretim %.0f sn · 1 sn ses ≈ %.1f sn" % (ses_sn, uretim_sn, uretim_sn / ses_sn), flush=True)
