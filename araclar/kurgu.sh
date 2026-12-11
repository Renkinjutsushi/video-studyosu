#!/usr/bin/env bash
# kurgu.sh <kare_klasörü> <mix.wav> <subs.ass | -> <çıktı.mp4> [crf=20]
#
# Kare dizisini (f_00000.jpg, f_00001.jpg ...) ses ve altyazıyla tek MP4'te birleştirir:
# H.264 (yuv420p, high) + AAC 160k 44,1 kHz, +faststart, altyazı görüntüye GÖMÜLÜ. Altyazısız için subs yerine "-" yaz.
#   crf   kalite (varsayılan 20; küçük = daha iyi/büyük dosya. Çok ayrıntılı/taneli görüntüde 23-27 dosyayı küçültür).
#   FPS   ortam değişkeni, varsayılan 30 (retime.json içindeki fps ile aynı olmalı).
# Kurgudan önce denetler: dizi 0'dan başlıyor ve kesintisiz mi (ffmpeg ilk eksik karede sessizce durur), yarım kalmış
# tmp_* dosyası var mı, kare süresi ses süresiyle uyuşuyor mu (> 0,10 sn fark = UYARI: render eksik ya da retime eski).
# Kare sayısını retime.json ile KARŞILAŞTIRMAZ; onu dogrula.sh yapar.
# Altyazı verildiyse <çıktı>.ass olarak çıktının yanına da kopyalanır (teslim dosyası).
# Çıkış kodu: 0 = video yazıldı (UYARI satırı olsa da) · 2 = kullanım hatası · diğer (çoğunlukla 1) = girdi yok, kare dizisi kesintili ya da ffmpeg hatası.
# Örnek:  bash araclar/kurgu.sh kareler/full sahne/mix.wav sahne/subs.ass cikti/<ad>.mp4
# Gerekenler: ffmpeg (libx264, libass), ffprobe. Altyazıdaki yazı tipi kurulu değilse libass yedek yazı tipi kullanır.
set -euo pipefail
[ $# -ge 4 ] || { sed -n '2,14p' "$0"; exit 2; }
DIR=${1%/}; MIX=$2; SUBS=$3; OUT=$4
CRF=${5:-20}; CRF=${CRF#*=}
FPS=${FPS:-30}
[ -d "$DIR" ] || { echo "kurgu: kare klasörü yok: $DIR" >&2; exit 1; }
[ -f "$MIX" ] || { echo "kurgu: ses dosyası yok: $MIX" >&2; exit 1; }
[ "$SUBS" = "-" ] || [ -f "$SUBS" ] || { echo "kurgu: altyazı dosyası yok: $SUBS (altyazısız için -)" >&2; exit 1; }

N=$(find "$DIR" -maxdepth 1 -name 'f_[0-9][0-9][0-9][0-9][0-9].jpg' | wc -l | tr -d ' ')
[ "$N" -gt 0 ] || { echo "kurgu: $DIR içinde f_%05d.jpg yok" >&2; exit 1; }
SON=$(find "$DIR" -maxdepth 1 -name 'f_[0-9][0-9][0-9][0-9][0-9].jpg' | LC_ALL=C sort | tail -1)
SON=$(basename "$SON" .jpg); SON=$((10#${SON#f_}))
if [ "$N" -ne $((SON + 1)) ]; then
  i=0; while [ -f "$(printf '%s/f_%05d.jpg' "$DIR" "$i")" ]; do i=$((i + 1)); done
  echo "kurgu: kare dizisi kesintili: $N dosya var, son kare $SON, ilk eksik f_$(printf '%05d' "$i").jpg. Önce render'ı tamamla (render_devam.sh)." >&2
  exit 1
fi
if [ -n "$(find "$DIR" -maxdepth 1 -name 'tmp_*' | head -1)" ]; then
  echo "kurgu: UYARI $DIR içinde tmp_* var: render sürüyor ya da yarıda kesilmiş olabilir."
fi
ASURE=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$MIX")
if ! awk -v n="$N" -v f="$FPS" -v a="$ASURE" 'BEGIN { d = n / f - a; if (d < 0) d = -d; exit !(d <= 0.10) }'; then
  echo "kurgu: UYARI kare süresi ($N kare / $FPS fps) ile ses süresi ($ASURE sn) uyuşmuyor: render eksik ya da retime/mix eski olabilir."
fi

mkdir -p "$(dirname "$OUT")"
VF="format=yuv420p"
TMP=""
if [ "$SUBS" != "-" ]; then
  TMP=$(mktemp -d)                       # filtre yolundaki özel karakter sorunlarını önlemek için güvenli ada kopya
  trap 'rm -rf "$TMP"' EXIT
  cp "$SUBS" "$TMP/subs.ass"
  VF="ass='$TMP/subs.ass',format=yuv420p"
  YT=$(awk -F'[:,]' '/^Style:/ { gsub(/^ +/, "", $3); print $3; exit }' "$SUBS")
  if [ -n "$YT" ] && command -v fc-list >/dev/null 2>&1 && ! fc-list : family | grep -qiF "$YT"; then
    echo "kurgu: not: altyazı yazı tipi \"$YT\" kurulu değil; libass yedek yazı tipini kullanacak (harfleri kontakta denetle)."
  fi
fi
ffmpeg -v error -y -framerate "$FPS" -i "$DIR/f_%05d.jpg" -i "$MIX" \
  -vf "$VF" -c:v libx264 -preset medium -crf "$CRF" -profile:v high \
  -c:a aac -b:a 160k -ar 44100 -movflags +faststart "$OUT"
if [ "$SUBS" != "-" ]; then cp "$SUBS" "${OUT%.*}.ass"; fi
echo "kurgu: $OUT · $(ffprobe -v error -select_streams v:0 -show_entries stream=width,height,nb_frames -of csv=p=0:s=x "$OUT") (GxYxkare) · $(ffprobe -v error -show_entries format=duration,size -of csv=p=0 "$OUT" | awk -F, '{ printf "%.2f sn, %.1f MB", $1, $2 / 1048576 }') · crf $CRF"
