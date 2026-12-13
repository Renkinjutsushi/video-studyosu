#!/usr/bin/env bash
# ortam_denetle.sh [tts-env yolu=../tts-env] [bpy-env yolu=../bpy-env]
# Video stüdyosu ortamı hazır mı? Her satır: TAMAM | EKSİK (+ "kur:" komutu) | UYARI | BİLGİ.
# Hiçbir şey kurmaz, indirmez, değiştirmez: yalnız okur; iki adet 64x64 deneme karesini geçici klasöre çizer ve siler.
# Proje kökünden çalıştır. Çıkış kodu: 0 = EKSİK yok · 1 = en az bir EKSİK. Ayrıntı: referans/kurulum.md
set -u
TTS="${1:-../tts-env}"; TTS="${TTS%/}"
BPY="${2:-../bpy-env}"; BPY="${BPY%/}"
NT=0; NE=0; NU=0
S=$'\x1f'
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT

tamam()  { printf 'TAMAM  %s\n' "$*"; NT=$((NT + 1)); }
eksik()  { printf 'EKSİK  %s\n' "$1"; shift; for k in "$@"; do printf '       %s\n' "$k"; done; NE=$((NE + 1)); }
uyari()  { printf 'UYARI  %s\n' "$1"; shift; for k in "$@"; do printf '       %s\n' "$k"; done; NU=$((NU + 1)); }
bilgi()  { printf 'BİLGİ  %s\n' "$*"; }
baslik() { printf '\n== %s ==\n' "$*"; }
var()    { command -v "$1" >/dev/null 2>&1; }
sinirli() { if var timeout; then timeout 180 "$@"; else "$@"; fi; }

[ "$(id -u)" = 0 ] && SUDO="" || SUDO="sudo "
if var apt-get; then APT="${SUDO}apt-get update && ${SUDO}apt-get install -y"
else APT="<paket yöneticin> install   # Debian/Ubuntu paket adları:"; fi
var uv && UV=1 || UV=0
venvk() { if [ "$UV" = 1 ]; then echo "uv venv -p $1 $2"; else echo "python$1 -m venv $2"; fi; }
pipk()  { if [ "$UV" = 1 ]; then echo "uv pip install -p $1"; else echo "$1/bin/python -m pip install"; fi; }
TTS_PAKET='"voxcpm==2.0.3" "coqui-tts[codec]==0.28.0" "torch==2.15.0" "torchaudio==2.11.1" "six==1.17.0" "transformers==4.57.6" "faster-whisper==1.2.1"'
BPY_PAKET='"bpy==5.0.1" "numpy==1.26.4"'
EKS_TTS=0; EKS_BPY=0; EKS_VOX=0; EKS_WS=0; EKS_WM=0

# ---------------------------------------------------------------- araçlar
baslik "Araçlar"
if [ "$UV" = 1 ]; then tamam "uv $(uv --version 2>/dev/null | awk '{print $2}')"
elif var python3.12 && var python3.11; then bilgi "uv yok; ortamlar python3.12/python3.11 -m venv + pip ile kurulabilir"
else eksik "uv yok ve python3.12/python3.11 ikisi birden bulunamadı (ortamlar kurulamaz)" "kur: $APT pipx && pipx install uv   (uv ~/.local/bin altına kurulur; PATH'te değilse: export PATH=\"\$HOME/.local/bin:\$PATH\")" "not: uv kurulunca bu betiği yeniden çalıştır; sistemde python3.11 yoksa uv onu kendisi indirmeye çalışır (github.com; doğrulanmadı)"; fi

if var ffmpeg && var ffprobe; then
  tamam "ffmpeg $(ffmpeg -hide_banner -version 2>/dev/null | awk 'NR==1{print $3}') + ffprobe"
  ENC="$(ffmpeg -hide_banner -encoders 2>/dev/null)"; FIL="$(ffmpeg -hide_banner -filters 2>/dev/null)"
  CFG="$(ffmpeg -hide_banner -version 2>/dev/null | grep -m1 '^configuration')"
  if grep -qw libx264 <<<"$ENC"; then tamam "ffmpeg: libx264 kodlayıcı"; else eksik "ffmpeg: libx264 kodlayıcı yok (H.264 çıktı üretilemez)" "kur: $APT ffmpeg   (libx264 içeren derleme)"; fi
  if grep -qE '^ [A-Z.]{6} aac ' <<<"$ENC"; then tamam "ffmpeg: aac kodlayıcı"; else eksik "ffmpeg: aac kodlayıcı yok" "kur: $APT ffmpeg"; fi
  if grep -qE '^ [A-Z.]{3} ass ' <<<"$FIL"; then tamam "ffmpeg: ass filtresi (libass, altyazı gömme)"; else eksik "ffmpeg: ass filtresi yok (libass'sız derleme; altyazı gömülemez)" "kur: $APT ffmpeg   (libass içeren derleme)"; fi
  case "$CFG" in
    *--enable-nonfree*) uyari "ffmpeg derlemesi: nonfree (yeniden dağıtılamaz; çıktı videoyu etkilemez)";;
    *--enable-gpl*)     bilgi "ffmpeg derlemesi: GPL (--enable-gpl)";;
    *)                  bilgi "ffmpeg derlemesi: LGPL (--enable-gpl yok)";;
  esac
else
  eksik "ffmpeg / ffprobe yok" "kur: $APT ffmpeg"
fi

if var fc-match; then
  FAM="$(fc-match -f '%{family}' Inter 2>/dev/null)"
  if [ -z "$FAM" ]; then eksik "altyazı yazı tipi: fontconfig hiçbir yazı tipi bulamadı" "kur: $APT fonts-inter"
  elif grep -qi 'inter' <<<"$FAM"; then tamam "altyazı yazı tipi: Inter"
  else uyari "altyazı yazı tipi: Inter yok, libass \"$FAM\" ile yazar (ç ğ ı ö ş ü harflerini bitmiş videoda denetle)" "kur (isteğe bağlı): $APT fonts-inter"; fi
else
  uyari "fc-match yok: altyazı yazı tipi denetlenemedi" "kur: $APT fontconfig fonts-inter"
fi
var pgrep || uyari "pgrep yok: render_devam.sh artakalan motor sürecini yalnız kilit dosyasından tanır" "kur: $APT procps"

if var python3 && python3 -c "import numpy" >/dev/null 2>&1; then
  tamam "python3 + numpy $(python3 -c 'import numpy; print(numpy.__version__)' 2>/dev/null) (araclar/dub.py, bosluk_kisalt.py)"
else
  uyari "sistem python3'ünde numpy yok: dub.py ve bosluk_kisalt.py'yi ses ortamının python'u ile çalıştır" "örnek: $TTS/bin/python araclar/dub.py sahne/timeline.json ses sahne -45 720x1280"
fi

# ---------------------------------------------------------------- ses ortamı
baslik "Ses ortamı ($TTS)"
HUB=""
cat > "$TMP/tts_denet.py" <<'EOF'
import sys, importlib, importlib.metadata as md
S = "\x1f"
def yaz(*p): print(S.join(str(x).replace("\n", " ")[:200] for x in p), flush=True)
v = sys.version_info
yaz("OK" if v[:2] == (3, 12) else "WARN", "python %d.%d.%d" % v[:3], "" if v[:2] == (3, 12) else "(kurulum 3.12 ile doğrulandı)", "")
def surum(d):
    try: return md.version(d)
    except Exception: return "?"
def dene(ad, mod, dist, kur, kosul=None, xtts=False):   # xtts=True: yalnız isteğe bağlı XTTS-v2 için gerekli → eksikse UYARI
    try:
        importlib.import_module(mod)
    except Exception as e:
        if xtts and mod != "transformers": return yaz("WARN", ad, "yok (%s) — XTTS-v2 için gerekir; yalnız VoxCPM2 kullanılacaksa yok say. kur: %s" % (type(e).__name__, kur), "")
        return yaz("NO", ad, "%s: %s" % (type(e).__name__, e), kur)
    s = surum(dist); hata = kosul(s) if kosul else None
    if hata and xtts: return yaz("WARN", ad + " " + s, "— " + hata, "")
    yaz("NO" if hata else "OK", ad + " " + s, hata or "", kur)
def tr_kosul(s):
    try: p = tuple(int(x) for x in s.split(".")[:2])
    except Exception: return None
    if p >= (5, 0): return "5.x ile XTTS-v2 \"'NoneType' object has no attribute 'get_seq_length'\" hatası verir (VoxCPM2 5.x ile çalışır); XTTS-v2 kullanılacaksa \"transformers>=4.57,<5\" kur"
    if p < (4, 57): return "coqui-tts 0.28 transformers>=4.57 ister"
dene("torch", "torch", "torch", '"torch==2.15.0" "torchaudio==2.11.1"')
dene("torchaudio", "torchaudio", "torchaudio", '"torchaudio==2.11.1"')
dene("six", "six", "six", '"six==1.17.0"', xtts=True)
dene("transformers", "transformers", "transformers", '"transformers>=4.57,<5"', tr_kosul, xtts=True)
dene("voxcpm (VoxCPM2 motoru)", "voxcpm", "voxcpm", '"voxcpm==2.0.3"')
dene("soundfile", "soundfile", "soundfile", "soundfile")
dene("coqui-tts (import TTS.api; XTTS-v2 motoru)", "TTS.api", "coqui-tts", '"coqui-tts[codec]==0.28.0"', xtts=True)
dene("faster-whisper", "faster_whisper", "faster-whisper", '"faster-whisper==1.2.1"')
dene("numpy", "numpy", "numpy", "numpy")
try:
    import torch
    yaz("INFO", "torch: %d iş parçacığı, CUDA %s" % (torch.get_num_threads(), "var" if torch.cuda.is_available() else "yok (CPU ile çalışır)"), "", "")
except Exception: pass
try:
    from huggingface_hub import constants
    yaz("HUB", constants.HF_HUB_CACHE, "", "")
except Exception: pass
EOF
if [ ! -x "$TTS/bin/python" ]; then
  EKS_TTS=1
  eksik "ses ortamı yok: $TTS/bin/python" "kur: $(venvk 3.12 "$TTS")" "kur: $(pipk "$TTS") $TTS_PAKET"
else
  OUT="$(sinirli "$TTS/bin/python" -I "$TMP/tts_denet.py" 2>/dev/null)"
  if [ -z "$OUT" ]; then eksik "ses ortamının python'u çalışmadı: $TTS/bin/python" "kur: $(venvk 3.12 "$TTS")" "kur: $(pipk "$TTS") $TTS_PAKET"; fi
  while IFS="$S" read -r d ad ayr kur; do
    case "$d" in
      OK)   tamam "$ad";;
      WARN) uyari "$ad $ayr";;
      NO)   eksik "$ad — $ayr" "kur: $(pipk "$TTS") $kur";;
      INFO) bilgi "$ad";;
      HUB)  HUB="$ad";;
    esac
  done <<<"$OUT"
fi
bilgi "ses motorları: VoxCPM2 (varsayılan; Apache-2.0, ticari kullanım serbest) · XTTS-v2 (yalnız kullanıcı isterse; CPML = yalnız ticari olmayan kullanım, COQUI_TOS_AGREED=1 yalnız kullanıcı açıkça kabul ettikten sonra)"

# ---------------------------------------------------------------- Blender ortamı
baslik "Blender ortamı ($BPY)"
EGL_KUR="kur: $APT libegl1 libegl-mesa0 libgbm1"
if var dpkg-query; then
  for p in libegl1 libegl-mesa0 libgbm1; do
    if [ "$(dpkg-query -W -f='${db:Status-Abbrev}' "$p" 2>/dev/null | cut -c1-2)" = "ii" ]; then tamam "apt: $p $(dpkg-query -W -f='${Version}' "$p" 2>/dev/null)"
    else eksik "apt: $p kurulu değil (Workbench/Eevee başsız çizim için şart)" "$EGL_KUR"; fi
  done
else
  for l in libEGL.so.1 libEGL_mesa.so.0 libgbm.so.1; do
    if ldconfig -p 2>/dev/null | grep -q "$l"; then tamam "kitaplık: $l"
    else eksik "kitaplık: $l bulunamadı (Workbench/Eevee başsız çizim için şart)" "$EGL_KUR"; fi
  done
fi
cat > "$TMP/bpy_denet.py" <<'EOF'
import sys, os, time
a = sys.argv[sys.argv.index("--") + 1:]
S = "\x1f"
def yaz(*p): print(S.join(str(x).replace("\n", " ")[:200] for x in p), flush=True)
import bpy, addon_utils
if a[0] == "surum":
    v = tuple(bpy.app.version)
    yaz("OK" if v[:2] == (5, 0) else "WARN", "bpy " + bpy.app.version_string, "" if v[:2] == (5, 0) else "(örnek motorlar 5.0.1 ile doğrulandı)", "")
    try:
        import numpy
        yaz("OK", "numpy " + numpy.__version__, "", "")
    except Exception as e:
        yaz("NO", "numpy", "%s: %s" % (type(e).__name__, e), '"numpy==1.26.4"')
    try:
        addon_utils.enable("cycles", default_set=True)
        import _cycles
        oidn = bool(getattr(_cycles, "with_openimagedenoise", False))
        yaz("OK" if oidn else "NO", "Cycles eklentisi + OIDN gürültü giderici", "" if oidn else "bu bpy derlemesinde OIDN yok", '"bpy==5.0.1"')
    except Exception as e:
        yaz("NO", "Cycles eklentisi", "%s: %s" % (type(e).__name__, e), '"bpy==5.0.1"')
else:
    motor, klasor = a[1], a[2]
    t = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if motor == "CYCLES":
        addon_utils.enable("cycles", default_set=True)
    sc = bpy.context.scene
    sc.render.engine = motor
    sc.render.resolution_x = sc.render.resolution_y = 64
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "JPEG"
    kam = bpy.data.objects.new("k", bpy.data.cameras.new("k")); sc.collection.objects.link(kam); sc.camera = kam
    if motor == "CYCLES":
        sc.cycles.device = "CPU"; sc.cycles.samples = 1
        sc.cycles.use_denoising = True; sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.render.filepath = os.path.join(klasor, "k.jpg")
    bpy.ops.render.render(write_still=True)
    n = os.path.getsize(sc.render.filepath) if os.path.exists(sc.render.filepath) else 0
    yaz("KARE", n, "%.1f" % (time.time() - t), "")
EOF
kare_dene() {  # $1 motor  $2 etiket
  mkdir -p "$TMP/$1"
  local out son
  out="$(sinirli "$BPY/bin/python" -I "$TMP/bpy_denet.py" -- kare "$1" "$TMP/$1" 2>&1)"
  son="$(grep -a "^KARE$S" <<<"$out" | tail -1)"
  if [ -n "$son" ] && [ "$(cut -d"$S" -f2 <<<"$son")" -gt 0 ] 2>/dev/null; then
    tamam "$2: 64x64 deneme karesi çizildi ($(cut -d"$S" -f3 <<<"$son") sn)"
    return 0
  fi
  KARE_HATA="$(grep -av '^$' <<<"$out" | tail -1 | cut -c1-200)"
  return 1
}
if [ ! -x "$BPY/bin/python" ]; then
  EKS_BPY=1
  eksik "Blender ortamı yok: $BPY/bin/python" "kur: $(venvk 3.11 "$BPY")" "kur: $(pipk "$BPY") $BPY_PAKET"
else
  PV="$("$BPY/bin/python" -I -c 'import sys; print("%d.%d.%d" % sys.version_info[:3])' 2>/dev/null)"
  case "$PV" in
    3.11.*) tamam "python $PV";;
    *) eksik "python ${PV:-?} — bpy 5.0.1 yalnız Python 3.11 ile kurulur" "kur: $(venvk 3.11 "$BPY")   (ortamı 3.11 ile yeniden oluştur)";;
  esac
  BDIR="$("$BPY/bin/python" -I -c 'import importlib.util, os; s = importlib.util.find_spec("bpy"); print(os.path.dirname(s.origin) if s and s.origin else "")' 2>/dev/null)"
  if [ -z "$BDIR" ]; then
    eksik "bpy kurulu değil" "kur: $(pipk "$BPY") $BPY_PAKET"
  else
    YOK="$(ldd "$BDIR"/__init__*.so 2>/dev/null | awk '/not found/{print $1}' | sort -u | tr '\n' ' ')"
    if [ -n "$YOK" ]; then
      eksik "bpy'nin istediği sistem kitaplıkları yok: $YOK" "kur: $APT libx11-6 libxrender1 libxfixes3 libxi6 libxkbcommon0 libsm6 libice6 libgl1 libxext6"
    fi
    OUT="$(sinirli "$BPY/bin/python" -I "$TMP/bpy_denet.py" -- surum 2>"$TMP/bpy_err.txt")"
    if ! grep -aq "$S" <<<"$OUT"; then
      eksik "import bpy başarısız — $(grep -av '^$' "$TMP/bpy_err.txt" | tail -1 | cut -c1-200)" "kur: $(pipk "$BPY") $BPY_PAKET"
    else
      while IFS="$S" read -r d ad ayr kur; do
        case "$d" in
          OK)   tamam "$ad";;
          WARN) uyari "$ad $ayr";;
          NO)   eksik "$ad — $ayr" "kur: $(pipk "$BPY") $kur";;
        esac
      done <<<"$(grep -a "$S" <<<"$OUT")"
      KARE_HATA=""
      kare_dene BLENDER_WORKBENCH "Workbench (2D Grease Pencil hattı)" || eksik "Workbench deneme karesi çizilemedi — ${KARE_HATA:-çıktı yok}" "$EGL_KUR" "not: paketler kuruluysa libgl1-mesa-dri (yazılım GL sürücüsü) eksik olabilir"
      kare_dene CYCLES "Cycles CPU + OIDN (3D hattı)" || eksik "Cycles deneme karesi çizilemedi — ${KARE_HATA:-çıktı yok}" "kur: $(pipk "$BPY") $BPY_PAKET"
    fi
  fi
fi

# ---------------------------------------------------------------- modeller
[ -n "$HUB" ] || HUB="${HF_HUB_CACHE:-${HUGGINGFACE_HUB_CACHE:-${HF_HOME:-${XDG_CACHE_HOME:-$HOME/.cache}/huggingface}/hub}}"
baslik "Modeller (Hugging Face önbelleği: $HUB)"
boyut() { stat -Lc %s "$1" 2>/dev/null || echo 0; }
gb() { awk -v b="$1" 'BEGIN{printf "%.2f GB", b / 1e9}'; }
VD="$(ls -d "$HUB"/models--openbmb--VoxCPM2/snapshots/*/ 2>/dev/null | head -1)"
VB=0; [ -n "$VD" ] && VB="$(boyut "${VD}model.safetensors")"
if [ "$VB" -gt 4000000000 ] && [ "$(boyut "${VD}audiovae.pth")" -gt 300000000 ] && [ -s "${VD}config.json" ]; then
  tamam "VoxCPM2 (openbmb/VoxCPM2): model.safetensors $(gb "$VB") + audiovae, config"
else
  EKS_VOX=1
  eksik "VoxCPM2 önbellekte yok ya da yarım (openbmb/VoxCPM2)" "not: ilk seslendirme komutu (araclar/voxcpm_secmeli.py) kendiliğinden indirir (huggingface.co, ≈5,0 GB); indirmeden önce kullanıcıya haber ver"
fi
XD="$(ls -d "$HUB"/models--tts-hub--XTTS-v2/snapshots/*/ 2>/dev/null | head -1)"
XB=0; [ -n "$XD" ] && XB="$(boyut "${XD}model.pth")"
if [ "$XB" -gt 1000000000 ] && [ -s "${XD}config.json" ] && [ -s "${XD}vocab.json" ] && [ -s "${XD}speakers_xtts.pth" ]; then
  tamam "XTTS-v2 (tts-hub/XTTS-v2): model.pth $(gb "$XB") + config, vocab, hazır sesler"
else
  bilgi "XTTS-v2 önbellekte yok (isteğe bağlı motor: yalnız kullanıcı XTTS-v2 isterse ve CPML'i kabul ederse araclar/xtts_secmeli.py indirir, ≈1,9 GB)"
fi
whisper() {  # $1 ad  $2 asgari bayt  $3 boyut metni  $4 kullanan
  local f b; f="$(ls "$HUB"/models--Systran--faster-whisper-"$1"/snapshots/*/model.bin 2>/dev/null | head -1)"
  b=0; [ -n "$f" ] && b="$(boyut "$f")"
  if [ "$b" -gt "$2" ]; then tamam "Whisper $1 (Systran/faster-whisper-$1): model.bin $(gb "$b")"; return 0; fi
  eksik "Whisper $1 önbellekte yok (Systran/faster-whisper-$1)" "not: $4 ilk çalıştırmada kendiliğinden indirir (huggingface.co, $3); önce kullanıcıya haber ver"
  return 1
}
whisper small 400000000 "≈0,5 GB" "araclar/voxcpm_secmeli.py" || EKS_WS=1
whisper medium 1000000000 "≈1,5 GB" "araclar/asr_kontrol.py (model=medium)" || EKS_WM=1

# ---------------------------------------------------------------- donanım
baslik "Donanım"
SIS="$(uname -sm)"
GLIBC="$(getconf GNU_LIBC_VERSION 2>/dev/null | awk '{print $2}')"
if [ "$SIS" = "Linux x86_64" ]; then
  if [ -n "$GLIBC" ] && awk -v g="$GLIBC" 'BEGIN{split(g, a, "."); exit !(a[1] > 2 || (a[1] == 2 && a[2] >= 28))}'; then tamam "sistem: $SIS, glibc $GLIBC"
  else uyari "sistem: $SIS, glibc ${GLIBC:-?} — bpy ve torch tekerlekleri glibc ≥ 2.28 ister"; fi
else
  uyari "sistem: $SIS — kurulum yalnız Linux x86_64 üzerinde doğrulandı"
fi
NC="$(nproc 2>/dev/null || getconf _NPROCESSORS_ONLN 2>/dev/null || echo '?')"
if [ "$NC" != "?" ] && [ "$NC" -lt 4 ]; then uyari "CPU çekirdeği: $NC — süre tahminleri 4 çekirdeğe göre; render daha uzun sürer"
else bilgi "CPU çekirdeği: $NC (süre tahminleri 4 çekirdeğe göre)"; fi
if [ -r /proc/meminfo ]; then
  MT="$(awk '/^MemTotal/{printf "%.1f", $2 / 1048576}' /proc/meminfo)"; MA="$(awk '/^MemAvailable/{printf "%.1f", $2 / 1048576}' /proc/meminfo)"
  if awk -v m="$MT" 'BEGIN{exit !(m < 7.5)}'; then uyari "RAM: toplam $MT GiB, kullanılabilir $MA GiB — 8 GB altı denenmedi (ölçümler 16 GB'lık makinede); VoxCPM2 bu bellekle çalışmayabilir"
  elif awk -v m="$MT" 'BEGIN{exit !(m < 14)}'; then uyari "RAM: toplam $MT GiB, kullanılabilir $MA GiB — VoxCPM2 belleği tepe ≈ 9–12 GB ölçüldü (16 GB'lık makinede); yetmezse kullanıcının kendi kaydı ya da (yalnız ticari olmayan iş + CPML onayıyla) XTTS-v2"
  elif awk -v m="$MA" 'BEGIN{exit !(m < 12)}'; then uyari "RAM: toplam $MT GiB, kullanılabilir $MA GiB — VoxCPM2 belleği tepe ≈ 9–12 GB ölçüldü; ses üretiminden önce belleği boşalt (başka üretim ya da render çalışmasın)"
  else bilgi "RAM: toplam $MT GiB, kullanılabilir $MA GiB"; fi
fi
mevcut() { local p="$1"; while [ ! -e "$p" ] && [ "$p" != "/" ] && [ "$p" != "." ]; do p="$(dirname "$p")"; done; echo "$p"; }
GEREK="$(awk -v a="$EKS_TTS" -v b="$EKS_BPY" -v c="$EKS_VOX" -v d="$EKS_WS" -v e="$EKS_WM" 'BEGIN{printf "%.1f", a * 6.9 + b * 0.9 + c * 5.0 + d * 0.5 + e * 1.5 + 2}')"
ENAZ=""
for yer in "." "$(dirname "$TTS")" "$HUB"; do
  y="$(mevcut "$yer")"
  SATIR="$(df -Pk "$y" 2>/dev/null | awk 'NR==2{printf "%s %.1f", $6, $4 / 1048576}')"
  [ -n "$SATIR" ] || continue
  BAG="${SATIR% *}"; BOS="${SATIR##* }"
  case " ${GORULEN:-} " in *" $BAG "*) continue;; esac
  GORULEN="${GORULEN:-} $BAG"
  bilgi "boş disk: $BOS GB ($BAG)"
  if [ -z "$ENAZ" ] || awk -v a="$BOS" -v b="$ENAZ" 'BEGIN{exit !(a < b)}'; then ENAZ="$BOS"; fi
done
if [ -n "$ENAZ" ]; then
  if awk -v a="$ENAZ" -v b="$GEREK" 'BEGIN{exit !(a >= b)}'; then tamam "disk: eksikler + çalışma payı için ≈$GEREK GB gerekir, en az $ENAZ GB boş"
  else eksik "disk: eksikler + çalışma payı için ≈$GEREK GB gerekir, yalnız $ENAZ GB boş" "not: yer aç ya da ortam/önbellek yolunu (HF_HOME) geniş bir diske taşı"; fi
fi
if var nvidia-smi && nvidia-smi -L >/dev/null 2>&1; then
  bilgi "GPU: $(nvidia-smi -L 2>/dev/null | head -1 | cut -c1-80) — hat CPU ayarlarıyla doğrulandı; GPU yolu doğrulanmadı"
elif ls /dev/dri/renderD* >/dev/null 2>&1; then
  bilgi "GPU: /dev/dri aygıtı var — hat CPU ayarlarıyla doğrulandı; GPU yolu doğrulanmadı"
else
  bilgi "GPU: yok — şart değil (ses motorları CPU, Cycles CPU + OIDN, Workbench yazılım GL)"
fi

# ---------------------------------------------------------------- özet
printf '\nÖZET: %d TAMAM · %d EKSİK · %d UYARI\n' "$NT" "$NE" "$NU"
if [ "$NE" -gt 0 ]; then
  echo "Yalnız EKSİK satırlarındaki \"kur:\" komutlarını çalıştır (uzun indirmeden önce kullanıcıya haber ver), sonra bu betiği yeniden çalıştır."
  echo "Bir adres engellenirse adresi kullanıcıya bildir ve dur. Ayrıntı: referans/kurulum.md"
  exit 1
fi
echo "Ortam hazır."
