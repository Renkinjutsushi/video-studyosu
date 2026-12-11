#!/usr/bin/env bash
# kontak.sh <kare_klasörü | video.mp4> <çıktı.jpg> [sütun=5] [adım] [genişlik=288]
#
# Kontak tabakası (tek görselde küçük kareler) üretir; kareleri tek tek açmak yerine buna bak.
#   klasör  içindeki .jpg/.png dosyaları ada göre sıralı alınır (shot_01.png, s01_WIDE.jpg, still_2.0.png, f_00000.jpg ...).
#           Klasör ya da kareler sembolik bağ olabilir. Çıktı dosyası ve adı "kontak" ya da "tmp_" ile başlayan dosyalar girdi sayılmaz.
#           Farklı boyut/biçim karışık olabilir.
#   video   her <adım> karede bir kare alınır.
#   sütun   satır başına kare (varsayılan 5).
#   adım    her kaç dosyada/karede bir. Yazılmazsa ≈ sütun×4 (20) kare kalacak biçimde seçilir (klasörde ≤ sütun×6 dosya varsa hepsi alınır);
#           çoğu zaman yazmaya gerek yoktur.
#   genişlik  küçük karenin piksel genişliği (varsayılan 288; yükseklik ilk karenin oranından).
# Her kareye etiket yazılır (klasör: dosya adı; video: kare numarası, t = kare/fps). ETIKET=0 ile kapatılır;
# ffmpeg'de drawtext/yazı tipi yoksa etiketsiz üretilir. En çok 80 kare (aşarsa adım büyütülür).
# Çıkış kodu: 0 = tabaka yazıldı · 2 = kullanım hatası · diğer (çoğunlukla 1) = girdi yok, içinde kare yok ya da ffmpeg hatası.
# Örnek:  bash araclar/kontak.sh kareler/kontak kareler/kontak/kontak.jpg
#         bash araclar/kontak.sh cikti/<ad>.mp4 kareler/kontak_final.jpg
# Gerekenler: ffmpeg, ffprobe. "ad=değer" biçimi de kabul edilir (ör. sütun yerine 4 ya da sutun=4).
set -euo pipefail
[ $# -ge 2 ] || { sed -n '2,18p' "$0"; exit 2; }
IN=$1; OUT=$2
COLS=${3:-5}; COLS=${COLS#*=}
STEP=${4:-}; STEP=${STEP#*=}
TW=${5:-288}; TW=${TW#*=}
MAXN=80
mkdir -p "$(dirname "$OUT")"

if [ -d "$IN" ]; then
  OUTABS="$(cd "$(dirname "$OUT")" && pwd -P)/$(basename "$OUT")"
  FILES=()
  while IFS= read -r f; do
    b=$(basename "$f")
    case "$b" in kontak*|tmp_*) continue ;; esac
    [ "$(cd "$(dirname "$f")" && pwd -P)/$b" = "$OUTABS" ] && continue
    FILES+=("$f")
  done < <(find -L "$IN" -maxdepth 1 -type f \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' \) | LC_ALL=C sort)
  N=${#FILES[@]}
  [ "$N" -gt 0 ] || { echo "kontak: $IN içinde .jpg/.png yok" >&2; exit 1; }
  if [ -z "$STEP" ]; then
    if [ "$N" -le $((COLS * 6)) ]; then STEP=1; else STEP=$(( (N + COLS * 4 - 1) / (COLS * 4) )); fi
  fi
  while [ $(( (N + STEP - 1) / STEP )) -gt $MAXN ]; do STEP=$((STEP + 1)); done
  SEL=(); i=0
  while [ $i -lt "$N" ]; do SEL+=("${FILES[$i]}"); i=$((i + STEP)); done
  CNT=${#SEL[@]}
  ROWS=$(( (CNT + COLS - 1) / COLS ))
  # küçük kare yüksekliği: ilk karenin oranı (çift sayıya yuvarlanır)
  WH=$(ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0:s=x "${SEL[0]}")
  W0=${WH%x*}; H0=${WH#*x}
  TH=$(( (TW * H0 / W0 + 1) / 2 * 2 ))
  FS=$(( TW / 14 )); [ "$FS" -lt 12 ] && FS=12
  yap() {   # $1 = 1 etiketli / 0 etiketsiz
    local args=() fc="" k=0 lab
    for f in "${SEL[@]}"; do
      args+=(-i "$f")
      lab=$(basename "$f"); lab=${lab%.*}; lab=$(printf '%s' "$lab" | tr -c 'A-Za-z0-9._-' '_')
      fc+="[$k:v]scale=$TW:$TH:force_original_aspect_ratio=decrease,pad=$TW:$TH:(ow-iw)/2:(oh-ih)/2:color=gray,setsar=1"
      [ "$1" = 1 ] && fc+=",drawtext=text='$lab':x=6:y=6:fontsize=$FS:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=4"
      fc+="[t$k];"
      k=$((k + 1))
    done
    k=0; for f in "${SEL[@]}"; do fc+="[t$k]"; k=$((k + 1)); done
    fc+="concat=n=$CNT:v=1:a=0,tile=${COLS}x${ROWS}:padding=4:color=white[o]"
    ffmpeg -v error -y "${args[@]}" -filter_complex "$fc" -map "[o]" -frames:v 1 -update 1 -q:v 3 "$OUT"
  }
  if [ "${ETIKET:-1}" = 1 ] && yap 1 2>/dev/null; then :; else yap 0; fi
  echo "kontak: $OUT · $CNT kare (${COLS}x${ROWS}, $N dosyadan adım $STEP) · kare ${TW}x${TH}"
elif [ -f "$IN" ]; then
  N=$(ffprobe -v error -select_streams v:0 -count_packets -show_entries stream=nb_read_packets -of csv=p=0 "$IN" | tr -dc '0-9')
  [ -n "$N" ] && [ "$N" -gt 0 ] || { echo "kontak: $IN içinde video karesi yok" >&2; exit 1; }
  [ -n "$STEP" ] || STEP=$(( (N + COLS * 4 - 1) / (COLS * 4) ))
  [ "$STEP" -ge 1 ] || STEP=1
  while [ $(( (N + STEP - 1) / STEP )) -gt $MAXN ]; do STEP=$((STEP + 1)); done
  CNT=$(( (N + STEP - 1) / STEP ))
  ROWS=$(( (CNT + COLS - 1) / COLS ))
  FS=$(( TW / 14 )); [ "$FS" -lt 12 ] && FS=12
  yap() {
    local vf="select='not(mod(n\,$STEP))',scale=$TW:-2,setsar=1"
    [ "$1" = 1 ] && vf+=",drawtext=text='%{eif\:n*$STEP\:d}':x=6:y=6:fontsize=$FS:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=4"
    vf+=",tile=${COLS}x${ROWS}:padding=4:color=white"
    ffmpeg -v error -y -i "$IN" -an -vf "$vf" -frames:v 1 -update 1 -q:v 3 "$OUT"
  }
  if [ "${ETIKET:-1}" = 1 ] && yap 1 2>/dev/null; then :; else yap 0; fi
  echo "kontak: $OUT · $CNT kare (${COLS}x${ROWS}, $N kareden her $STEP karede bir; etiket = kare no)"
else
  echo "kontak: bulunamadı: $IN" >&2; exit 1
fi
