# xtts_secmeli.py <timeline.json> <çıktı_klasörü> [hız=1.12] [deneme=3] [satırlar=1,2,...] [asr=small] [dil=<timeline lang>]
# xtts_secmeli.py --sesler                      → XTTS-v2'nin hazır ses adlarını listeler (modeli yükler)
#
# Her repliği Coqui XTTS-v2 ile birkaç kez üretir, Whisper ile yazıya döker ve altyazı metnine en yakın
# (eşitlikte en kısa) denemeyi <çıktı_klasörü>/line_N.wav olarak seçer. Denemeler <çıktı_klasörü>/denemeler/line_N_k.wav.
#   N. replik = timeline "shots" içinde metni dolu N. çekim (1'den başlar). satırlar verilirse yalnız onlar üretilir.
#   hız     XTTS konuşma hızı (1.0 = doğal; 1.12 kısa videoda iyi sonuç verir).
#   deneme  replik başına en çok deneme (varsayılan 3; sorunlu replikte 6). 2. denemeden sonra tam eşleşme çıkarsa durur.
#   asr     seçimde kullanılan Whisper modeli (small hızlı; özel adları yanlış duyabilir → sonra asr_kontrol.py model=medium).
#   hız, deneme ve satırlar bu sırayla konumsal yazılır (1.12 6 2,7) ya da adıyla (deneme=6 satırlar=2,7; sıra fark etmez).
#   İkisi karışırsa adıyla yazılan sıradan düşer ("hız=1.12 6" → deneme 6).
# Benzerlik kelime dizisi üzerindendir; Türkçede rakam↔yazı farkı sayılmaz ("2" ≈ "iki").
#
# timeline.json ile AYNI KLASÖRDE:
#   sesler.json   {"karakter": "Hazır Ses Adı"}  (zorunlu; her konuşan için bir giriş; adlar: --sesler)
#                 Değer .wav ile biterse o kayıt ses referansı olur = SES KLONLAMA (yol: proje köküne ya da timeline klasörüne göre).
#                 Klonlama yalnız KLON_IZNI=1 ortam değişkeniyle çalışır; yoksa betik model yüklenmeden açıklayıcı iletiyle çıkar.
#                 KLON_IZNI=1 yazmadan önce kullanıcıya sor: "Bu kayıttaki ses kimin; sahibi klonlanmasına açıkça izin verdi mi?"
#                 Açık evet yoksa hazır ses adı yaz. Çalışınca her referans için şu satır basılır:
#                 KLON  <karakter> <- <yol>  (izin kullanıcı tarafından doğrulandı)
#   okunus.json   {"N": "TTS'e verilecek okunuş"}  (isteğe bağlı; altyazı ve karşılaştırma her zaman timeline metnidir)
#
# LİSANS: XTTS-v2 = Coqui Public Model License (CPML), YALNIZCA TİCARİ OLMAYAN kullanım. Kullanıcı kabul ettiyse
# COQUI_TOS_AGREED=1 ile çalıştır; ticari işte bu betiği kullanma.
# Çıkış kodu: 0 = istenen replikler üretildi (benzerlik düşük olsa da 0; SEÇİLDİ satırlarındaki puana bak) ·
#             1 = hata, ileti stderr'de (COQUI_TOS_AGREED ya da KLON_IZNI eksik, sesler.json eksik/yanlış, kullanım hatası).
# Örnek:  COQUI_TOS_AGREED=1 <tts-env>/bin/python -I araclar/xtts_secmeli.py sahne/timeline.json ses/ham 1.12 3
#         COQUI_TOS_AGREED=1 <tts-env>/bin/python -I araclar/xtts_secmeli.py sahne/timeline.json ses/ham 1.12 6 2,7
# Gerekenler: coqui-tts, torch, faster-whisper, numpy, ffmpeg/ffprobe. Model ilk çalıştırmada iner (≈ 1,9 GB).
import os, sys, json, re, difflib, subprocess
import numpy as np

MODEL = "tts_models/multilingual/multi-dataset/xtts_v2"
if os.environ.get("COQUI_TOS_AGREED") != "1":
    sys.exit("COQUI_TOS_AGREED=1 gerekli (XTTS-v2 lisansı CPML: yalnızca ticari olmayan kullanım; kullanıcı kabul ettiyse ayarla)")

LISTE = len(sys.argv) > 1 and sys.argv[1] == "--sesler"
if LISTE:
    from TTS.api import TTS
    print("\n".join(list(TTS(MODEL).speakers or [])))
    sys.exit(0)

KULLANIM = ("kullanım: xtts_secmeli.py <timeline.json> <çıktı_klasörü> [hız=1.12] [deneme=3] [satırlar=1,2,...] "
            "[asr=small] [dil=<timeline lang>] | --sesler")
ADLAR = {"hız": 2, "hiz": 2, "deneme": 3, "satırlar": 4, "satirlar": 4, "asr": "asr", "dil": "dil"}
kv, pos = {}, []
for a in sys.argv[1:]:
    k, esit, v = a.partition("=")
    if esit and k in ADLAR:
        kv[ADLAR[k]] = v                    # adıyla verilen (deneme=6): sıradan bağımsız
    elif esit and len(pos) >= 2:
        sys.exit("bilinmeyen seçenek: %s\n%s" % (a, KULLANIM))
    else:
        pos.append(a)
if len(pos) < 2:
    sys.exit(KULLANIM)
tlp, out = pos[0], pos[1]
bos = [i for i in (2, 3, 4) if i not in kv]         # 2 = hız, 3 = deneme, 4 = satırlar; adıyla verilmeyenler konumsaldan sırayla dolar
try:
    if len(pos) - 2 > len(bos):
        raise ValueError
    kv.update(zip(bos, pos[2:]))
    speed = float(kv.get(2, 1.12))
    tries = int(kv.get(3, 3))
    only = set(map(int, kv[4].split(","))) if kv.get(4) else None
    if tries < 1:
        raise ValueError
except ValueError:
    sys.exit("hız ondalık sayı, deneme ≥ 1 tam sayı, satırlar 1,2,... olmalı\n" + KULLANIM)
base = os.path.dirname(os.path.abspath(tlp))
tl = json.load(open(tlp, encoding="utf-8"))
lang = kv.get("dil") or tl.get("lang") or "tr"

IPUCU = ("Hazır ses adları: COQUI_TOS_AGREED=1 <python> -I %s --sesler   (ör. \"Ana Florence\", \"Damien Black\")"
         % os.path.join(os.path.dirname(sys.argv[0]) or ".", os.path.basename(sys.argv[0])))
vp = os.path.join(base, "sesler.json")
konusanlar = sorted(set(s[3] for s in tl["shots"] if s[4]), key=str)
if not os.path.exists(vp):
    sys.exit("sesler.json yok: %s\nBiçim: {%s}\n%s" % (vp, ", ".join('"%s": "Hazır Ses Adı"' % k for k in konusanlar), IPUCU))
voices = json.load(open(vp, encoding="utf-8"))
eksik = [str(k) for k in konusanlar if k not in voices]
if eksik:
    sys.exit("sesler.json içinde ses atanmamış karakter(ler): %s\n%s" % (", ".join(eksik), IPUCU))
okp = os.path.join(base, "okunus.json")
okunus = json.load(open(okp, encoding="utf-8")) if os.path.exists(okp) else {}


def ses_arg(k, v):
    """sesler.json değeri → tts_to_file argümanı: hazır ses adı ya da (KLON_IZNI=1 ile) referans kaydı."""
    if isinstance(v, dict):
        sys.exit('sesler.json: "%s" VoxCPM2 biçiminde yazılmış ({"tarif": ...}). XTTS-v2 hazır ses adı ister '
                 '(ör. "%s": "Ana Florence"); VoxCPM2 ile üretmek için araclar/voxcpm_secmeli.py kullan.\n%s' % (k, k, IPUCU))
    v = str(v).strip()
    if v.lower().endswith(".wav"):
        if os.environ.get("KLON_IZNI") != "1":
            sys.exit('sesler.json: "%s" için referans kaydı verilmiş (%s) = SES KLONLAMA. Çalıştırılmadı.\n'
                     'Klonlama yalnız ses sahibinin açık izniyle yapılır. Kullanıcıya sor: '
                     '"Bu kayıttaki ses kimin; sahibi klonlanmasına açıkça izin verdi mi?"\n'
                     'Açık evet aldıysan komutun başına KLON_IZNI=1 ekle; almadıysan sesler.json\'a hazır ses adı yaz.\n%s'
                     % (k, v, IPUCU))
        for p in (v, os.path.join(base, v)):
            if os.path.isfile(p):
                print("KLON  %s <- %s  (izin kullanıcı tarafından doğrulandı)" % (k, p), flush=True)
                return dict(speaker_wav=p)
        sys.exit("sesler.json: referans kaydı bulunamadı: %s" % v)
    return dict(speaker=v)


sesler = dict((k, ses_arg(k, voices[k])) for k in konusanlar)

from TTS.api import TTS
from faster_whisper import WhisperModel

os.makedirs(os.path.join(out, "denemeler"), exist_ok=True)
tts = TTS(MODEL)
try:
    hazir = list(tts.speakers or [])
except Exception:
    hazir = []
bilinmeyen = [v["speaker"] for v in sesler.values() if "speaker" in v and hazir and v["speaker"] not in hazir]
if bilinmeyen:
    sys.exit("sesler.json: bilinmeyen hazır ses adı: %s\nHazır sesler: %s" % (", ".join(bilinmeyen), ", ".join(hazir)))
asr = WhisperModel(kv.get("asr", "small"), device="cpu", compute_type="int8")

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
    segs, _ = asr.transcribe(a, language=lang.split("-")[0], beam_size=3)   # Whisper "zh" ister, XTTS "zh-cn"
    return " ".join(s.text.strip() for s in segs)


def dur(path):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                                capture_output=True, text=True).stdout)


n = 0
for shot in tl["shots"]:
    spk, text = shot[3], shot[4]
    if not text:
        continue
    n += 1
    if only and n not in only:
        continue
    say = okunus.get(str(n), text).replace('"', "")
    best = None
    for k in range(tries):
        p = os.path.join(out, "denemeler", "line_%d_%d.wav" % (n, k))
        tts.tts_to_file(text=say, language=lang, file_path=p, speed=speed, **sesler[spk])
        heard = hear(p)
        score = difflib.SequenceMatcher(None, norm(text), norm(heard)).ratio()
        d = dur(p)
        print("  %d.%d  %.2f  %.2fs  %s" % (n, k, score, d, heard), flush=True)
        if best is None or (score, -d) > (best[0], -best[1]):
            best = (score, d, p, heard)
        if score == 1.0 and k >= 1:
            break
    subprocess.run(["cp", best[2], os.path.join(out, "line_%d.wav" % n)])
    print("SEÇİLDİ %d  %.2f  %.2fs  %s" % (n, best[0], best[1], best[3]), flush=True)
