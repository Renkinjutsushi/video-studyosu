#!/usr/bin/env bash
# dogrula.sh <video.mp4> <retime.json> [beklenen_çözünürlük, ör. 720x1280]
#
# Bitmiş videoyu ölçerek doğrular; son satır tek satırlık özet:  "ÖZET: GEÇTİ"  ya da  "ÖZET: KALDI — nedenler".
# Çıkış kodu: 0 = GEÇTİ, 1 = KALDI, 2 = kullanım/okuma hatası.
#   PY   Python yolu (ortam değişkeni; varsayılan python3). numpy kurulu olmalı (ses–ağız korelasyonu için).
#        Örn. PY=<tts-env>/bin/python ya da PY=<bpy-env>/bin/python.
# Denetimler (KALDI nedeni olanlar *):
#   1 * kap: H.264 + yuv420p; kare sayısı = retime nframes; fps = retime fps; süre = retime total (±1,5 kare);
#       çözünürlük (3. argüman verildiyse eşit olmalı). Uyarı: ses AAC değil, +faststart yok, ses/görüntü süresi farkı > 0,15 sn.
#   2   kesmeler: ffmpeg sahne algılama (scene > 0.25) ↔ retime shots[i].n0 (i ≥ 1), tolerans ≤ 2 kare.
#       * "kaymış" kesme (3–10 kare uzakta bulunan) ya da kesmelerin yarısından fazlası bulunamazsa KALDI
#         (render eski retime ile alınmış olabilir).
#       Uyarı: tek tek bulunamayan kesme (iki çekimin kadrajı benzer olabilir) ve retime'da olmayan ani değişim
#       (ışık patlaması, hızlı hareket). İkisine de kontak tabakasında bak.
#   3 * siyah kare (blackdetect, ≥ 0,1 sn): video ortasında KALDI; son 1,5 sn içindeyse uyarı (bilinçli kararma).
#       Bilinçli karanlık sahne varsa bu nedeni yok say.
#   4 * donuk görüntü (freezedetect, ≥ 1 sn hiç değişmeyen kare).
#   5 * ses düzeyi (volumedetect): tepe ≤ −1 dB; ortalama, hedefin ± 3 dB'si içinde. Hedef = −20 dB (dub.py'nin replik
#       düzeyi) + 10·log10(konuşma oranı): sessiz çekimler dosya ortalamasını düşürür. (Replik yoksa yalnız bildirilir.)
#   6 * ses–ağız zarf korelasyonu: aynı klasördeki ses_agiz_korelasyon.py (r ≥ 0,75 ve en iyi gecikme 0/±1 kare).
# Ölçmedikleri: çizilen ağzın kendisi, altyazı harfleri, kadraj, titreme → kontak.sh ve titreme_olc.py ile bak.
# Örnek:  PY=<tts-env>/bin/python bash araclar/dogrula.sh cikti/<ad>.mp4 sahne/retime.json 720x1280
# Gerekenler: ffmpeg, ffprobe, python (numpy).
set -uo pipefail
[ $# -ge 2 ] || { sed -n '2,23p' "$0"; exit 2; }
V=$1; RT=$2; RES=${3:-}
PY=${PY:-python3}
HERE=$(cd "$(dirname "$0")" && pwd)
[ -f "$V" ] || { echo "dogrula: video yok: $V"; echo "ÖZET: KALDI — video dosyası yok"; exit 2; }
[ -f "$RT" ] || { echo "dogrula: retime yok: $RT"; echo "ÖZET: KALDI — retime.json yok"; exit 2; }
"$PY" -c "import numpy" 2>/dev/null || { echo "dogrula: $PY içinde numpy yok (PY=<numpy kurulu python> ver)"; echo "ÖZET: KALDI — numpy'li Python bulunamadı"; exit 2; }
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT

ffprobe -v error -count_packets -show_streams -show_format -of json "$V" > "$TMP/probe.json" 2>"$TMP/probe.err" \
  || { echo "dogrula: ffprobe okuyamadı: $(tail -1 "$TMP/probe.err")"; echo "ÖZET: KALDI — video okunamadı"; exit 2; }
AF=()
if [ -n "$(ffprobe -v error -select_streams a -show_entries stream=index -of csv=p=0 "$V" | head -1)" ]; then AF=(-af volumedetect); fi
ffmpeg -hide_banner -nostats -i "$V" \
  -vf "blackdetect=d=0.1:pix_th=0.10,freezedetect=n=0.001:d=1,select='gt(scene,0.25)',showinfo" \
  ${AF[@]+"${AF[@]}"} -f null - > /dev/null 2> "$TMP/an.log"

"$PY" - "$V" "$RT" "$TMP" "$RES" <<'PYEOF'
import sys, json, re, os, math
v, rtp, tmp, res = sys.argv[1:5]
P = json.load(open(os.path.join(tmp, "probe.json"), encoding="utf-8"))
rt = json.load(open(rtp, encoding="utf-8"))
log = open(os.path.join(tmp, "an.log"), encoding="utf-8", errors="replace").read()
fps_rt, N, total = float(rt.get("fps", 30)), int(rt["nframes"]), float(rt["total"])
neden, uyari = [], []
vs = next((s for s in P["streams"] if s.get("codec_type") == "video"), None)
au = next((s for s in P["streams"] if s.get("codec_type") == "audio"), None)
if vs is None:
    print("video izi yok")
    open(os.path.join(tmp, "neden"), "w", encoding="utf-8").write("video izi yok\n")
    sys.exit(0)

# 1) kap
num, den = vs.get("r_frame_rate", "0/1").split("/")
fps = float(num) / float(den or 1)
nf = int(vs.get("nb_frames") or vs.get("nb_read_packets") or 0)
vdur = float(vs.get("duration") or P["format"].get("duration") or 0)
size = int(P["format"].get("size", 0))
print("1) kap: %s %s %sx%s · %g fps · %d kare · %.2f sn · %.1f MB · ses: %s" % (
    vs.get("codec_name"), vs.get("pix_fmt"), vs.get("width"), vs.get("height"), fps, nf, vdur, size / 1048576,
    ("%s %s Hz %s kanal" % (au.get("codec_name"), au.get("sample_rate"), au.get("channels"))) if au else "YOK"))
print("   retime: %d kare · %.2f sn · %g fps · %d çekim" % (N, total, fps_rt, len(rt["shots"])))
if vs.get("codec_name") != "h264" or vs.get("pix_fmt") != "yuv420p":
    neden.append("görüntü biçimi %s/%s (beklenen h264/yuv420p)" % (vs.get("codec_name"), vs.get("pix_fmt")))
if nf != N:
    neden.append("kare sayısı %d ≠ retime %d" % (nf, N))
if abs(fps - fps_rt) > 0.01:
    neden.append("fps %g ≠ retime %g" % (fps, fps_rt))
if abs(vdur - total) > 1.5 / fps_rt:
    neden.append("süre %.2f sn ≠ retime %.2f sn" % (vdur, total))
if res and "%sx%s" % (vs.get("width"), vs.get("height")) != res:
    neden.append("çözünürlük %sx%s ≠ beklenen %s" % (vs.get("width"), vs.get("height"), res))
if au is None:
    uyari.append("ses izi yok")
else:
    if au.get("codec_name") != "aac":
        uyari.append("ses kodeği %s (beklenen aac)" % au.get("codec_name"))
    adur = float(au.get("duration") or 0)
    if adur and abs(adur - vdur) > 0.15:
        uyari.append("ses süresi %.2f sn, görüntü %.2f sn" % (adur, vdur))
try:                                        # +faststart: moov atomu mdat'tan önce mi
    with open(v, "rb") as f:
        sira, pos = [], 0
        while len(sira) < 8:
            h = f.read(8)
            if len(h) < 8:
                break
            n, ad = int.from_bytes(h[:4], "big"), h[4:8].decode("latin1")
            if n == 1:
                n = int.from_bytes(f.read(8), "big")
            sira.append(ad)
            if n < 8:
                break
            pos += n
            f.seek(pos)
    if "moov" in sira and "mdat" in sira and sira.index("moov") > sira.index("mdat"):
        uyari.append("+faststart yok (moov sonda)")
except OSError:
    pass

# 2) kesmeler
bulunan = [float(x) for x in re.findall(r"Parsed_showinfo.*?pts_time:\s*([\d.]+)", log)]
beklenen = [(i + 1, float(s["n0"])) for i, s in enumerate(rt["shots"][1:])]     # (yeni çekimin sırası-1, zaman)
tol, genis = 2.0 / fps_rt + 1e-6, 10.0 / fps_rt + 1e-6
kalan = list(bulunan)
eslesen, kaymis, eksik, enbuyuk = 0, [], [], 0.0
for sira_, e in beklenen:
    yakin = min(kalan, key=lambda d: abs(d - e)) if kalan else None
    if yakin is not None and abs(yakin - e) <= tol:
        eslesen += 1
        enbuyuk = max(enbuyuk, abs(yakin - e))
        kalan.remove(yakin)
    elif yakin is not None and abs(yakin - e) <= genis:
        kaymis.append("çekim %d→%d beklenen %.2f sn, bulunan %.2f sn (%+d kare)" % (sira_, sira_ + 1, e, yakin, round((yakin - e) * fps_rt)))
        kalan.remove(yakin)
    else:
        eksik.append("çekim %d→%d (%.2f sn)" % (sira_, sira_ + 1, e))
print("2) kesmeler: beklenen %d · eşleşen %d (en büyük sapma %.1f kare) · kaymış %d · bulunamayan %d · fazladan %d" % (
    len(beklenen), eslesen, enbuyuk * fps_rt, len(kaymis), len(eksik), len(kalan)))
for k in kaymis:
    print("   KAYMIŞ: " + k)
for k in eksik:
    print("   bulunamadı: " + k)
if kalan:
    print("   retime'da olmayan ani değişim: " + ", ".join("%.2f sn (kare %d)" % (d, round(d * fps_rt)) for d in kalan))
if kaymis:
    neden.append("kaymış kesme: " + "; ".join(kaymis))
if beklenen and len(eksik) * 2 > len(beklenen):
    neden.append("%d kesmenin %d'i bulunamadı (retime bu videoya ait olmayabilir)" % (len(beklenen), len(eksik)))
elif eksik:
    uyari.append("bulunamayan kesme: " + ", ".join(eksik))
if kalan:
    uyari.append("retime'da olmayan ani değişim: " + ", ".join("%.2f sn" % d for d in kalan))

# 3) siyah
siyah = [(float(a), float(b)) for a, b in re.findall(r"black_start:([\d.]+)\s+black_end:([\d.]+)", log)]
orta = [s for s in siyah if s[0] < vdur - 1.5]
print("3) siyah kare: " + (", ".join("%.2f-%.2f sn" % s for s in siyah) if siyah else "yok"))
if orta:
    neden.append("siyah kare: " + ", ".join("%.2f-%.2f sn" % s for s in orta))
if len(siyah) > len(orta):
    uyari.append("sonda kararma (%.2f sn'den itibaren siyah)" % min(s[0] for s in siyah if s not in orta))

# 4) donuk
bas = [float(x) for x in re.findall(r"freeze_start:\s*([\d.]+)", log)]
son = [float(x) for x in re.findall(r"freeze_end:\s*([\d.]+)", log)]
donuk = [(b, son[i] if i < len(son) else vdur) for i, b in enumerate(bas)]
print("4) donuk görüntü (≥ 1 sn): " + (", ".join("%.2f-%.2f sn" % d for d in donuk) if donuk else "yok"))
if donuk:
    neden.append("donuk görüntü: " + ", ".join("%.2f-%.2f sn" % d for d in donuk))

# 5) ses düzeyi
m = re.search(r"mean_volume:\s*(-?[\d.]+|-inf) dB", log)
t = re.search(r"max_volume:\s*(-?[\d.]+|-inf) dB", log)
replik = bool(rt.get("mouth"))
# dub.py her repliği ≈ −20 dBFS RMS'e düzeyler; dosya ortalaması konuşma oranı kadar düşer
oran = sum(len(v) for v in rt.get("mouth", {}).values()) / float(max(1, int(rt.get("nframes", 0)) or 1))
oran = min(1.0, max(0.02, oran))
hedef = -20.0 + 10.0 * math.log10(oran)
if m and t:
    ort = float(m.group(1)) if m.group(1) != "-inf" else -99.0
    tepe = float(t.group(1)) if t.group(1) != "-inf" else -99.0
    if replik:
        print("5) ses düzeyi: ortalama %.1f dB · tepe %.1f dB (hedef: ortalama %.1f ± 3 = replik düzeyi −20 dB, konuşma oranı %%%d; tepe ≤ −1)" % (ort, tepe, hedef, round(oran * 100)))
    else:
        print("5) ses düzeyi: ortalama %.1f dB · tepe %.1f dB · replik yok: yalnız bilgi" % (ort, tepe))
    if replik and not (hedef - 3.0 <= ort <= hedef + 3.0):
        neden.append("ses ortalaması %.1f dB (hedef %.1f ± 3)" % (ort, hedef))
    if replik and tepe > -1.0:
        neden.append("ses tepesi %.1f dB (> −1)" % tepe)
else:
    print("5) ses düzeyi: ölçülemedi (ses izi yok)")
    if replik:
        neden.append("ses izi yok ama retime'da replik var")
open(os.path.join(tmp, "neden"), "w", encoding="utf-8").write("\n".join(neden) + ("\n" if neden else ""))
open(os.path.join(tmp, "uyari"), "w", encoding="utf-8").write("\n".join(uyari) + ("\n" if uyari else ""))
PYEOF
[ $? -eq 0 ] && [ -f "$TMP/neden" ] || { echo "dogrula: ölçüm çözümlenemedi"; tail -3 "$TMP/an.log"; echo "ÖZET: KALDI — ölçüm çözümlenemedi"; exit 2; }

echo "6) ses–ağız korelasyonu:"
"$PY" "$HERE/ses_agiz_korelasyon.py" "$V" "$RT" > "$TMP/corr.txt" 2>&1; RC=$?
sed 's/^/   /' "$TMP/corr.txt"
if [ $RC -ne 0 ]; then
  S=$(grep '^SONUÇ:' "$TMP/corr.txt" | tail -1 | sed 's/^SONUÇ: KALDI — //')
  echo "ses–ağız: ${S:-ölçülemedi}" | sed 's/ | uyarı: .*//; s/ | not: .*//' >> "$TMP/neden"
else
  S=$(grep '^SONUÇ:' "$TMP/corr.txt" | tail -1 | grep -o 'uyarı: .*' || true)
  [ -n "$S" ] && echo "ses–ağız ${S}" >> "$TMP/uyari"
fi

birlestir() { awk 'NF { printf "%s%s", (n++ ? "; " : ""), $0 }' "$1" 2>/dev/null; }
N=$(birlestir "$TMP/neden"); U=$(birlestir "$TMP/uyari")
if [ -n "$N" ]; then
  echo "ÖZET: KALDI — $N${U:+ | uyarılar: $U}"
  exit 1
fi
echo "ÖZET: GEÇTİ${U:+ | uyarılar: $U}"
