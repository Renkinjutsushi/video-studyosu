#!/usr/bin/env bash
# render_devam.sh <python> <sahne_betiği> <son_kare | retime.json> <çıktı_klasörü> [parça=1] [ek seçenekler…]
#
# Kaldığı yerden devam eden tam render sarmalayıcı. Sahne motorunu şu biçimde çağırır:
#     <python> <sahne_betiği> -- frames <a> <b> <çıktı_klasörü> <ek seçenekler…>
# Motor f_%05d.jpg yazar, var olan kareyi atlar ve kareyi önce tmp_* adına yazıp sonra yeniden adlandırır (örnek motorlar böyle).
#   son_kare   son kare indeksi (0'dan başlar; = nframes − 1). Sayı yerine retime.json yolu verilirse nframes − 1 oradan okunur.
#   parça      kare aralığı bu kadar eşit parçaya bölünür ve parçalar PARALEL çalışır.
#              2D Grease Pencil (Workbench): 2 · 3D Cycles: 1 (Cycles zaten bütün çekirdekleri kullanır; bölmek hızlandırmaz).
#   ek seçenekler  motora aynen geçer (ör. retime=sahne/retime.json w=720 h=1280).
# Yaptıkları: yarım kalmış tmp_* dosyalarını siler → parçaları başlatır → bekler → f_*.jpg sayar; son satır "KARE n/N (<klasör>)".
#   Log: <çıktı_klasörü>.log (tek parça) ya da <çıktı_klasörü>.p1.log, .p2.log … (LOG=<önek> ile değiştirilir); loglara EKLENİR.
#   Kilit: <çıktı_klasörü>.pid (sarmalayıcının ve motorların pid'leri). İçlerinden biri yaşıyorsa ya da aynı klasöre yazan artakalan
#     bir motor süreci varsa (pgrep ile aranır; klasörün göreli/mutlak yazılması fark etmez) başlamaz: çıkış kodu 3, ileti pid'leri verir.
#   Kesilme: INT/TERM/HUP gelirse motorları durdurur, kilidi siler ve şunu basar:
#     "KARE n/N (<klasör>) — KESİLDİ; aynı komut kaldığı yerden sürdürür"   (çıkış kodu 130; `timeout` ile kesildiyse timeout 124 döndürür)
#     kill -9 yakalanamaz: motorlar çalışmayı sürdürür. Aynı komut onlar bitene (ya da iletideki kill komutuyla durdurulana) dek 3 verir.
# Çıkış kodu: 0 = bütün kareler var · 1 = eksik kare var (aynı komutu yeniden çalıştır; kaldığı yerden sürer) · 2 = hatalı argüman ·
#             3 = aynı klasöre render sürüyor (sarmalayıcı ya da artakalan motor) · 130 = dışarıdan kesildi.
# Uzun iş: arka planda çalıştır ve logu izle. Süre sınırına takılırsa aynı komutu yeniden ver.
# Yalnız bazı kareleri yeniden almak için o f_*.jpg dosyalarını sil, aynı komutu çalıştır.
# Örnek:  bash araclar/render_devam.sh <bpy-env>/bin/python sahne/sahne_gp.py sahne/retime.json kareler/full 2 retime=sahne/retime.json
#         bash araclar/render_devam.sh <bpy-env>/bin/python sahne/sahne3d.py 976 kareler/full 1 retime=sahne/retime.json
set -uo pipefail
[ $# -ge 4 ] || { sed -n '2,23p' "$0"; exit 2; }
PY=$1; SCRIPT=$2; SON=$3; OUT=${4%/}
PARCA=${5:-1}; PARCA=${PARCA#*=}
if [ $# -ge 5 ]; then shift 5; else shift 4; fi
EK=("$@")
[ -f "$SCRIPT" ] || { echo "render_devam: sahne betiği yok: $SCRIPT" >&2; exit 2; }
if ! [[ "$SON" =~ ^[0-9]+$ ]]; then
  [ -f "$SON" ] || { echo "render_devam: son_kare sayı ya da retime.json yolu olmalı: $SON" >&2; exit 2; }
  SON=$("$PY" -c 'import json,sys; print(int(json.load(open(sys.argv[1], encoding="utf-8"))["nframes"]) - 1)' "$SON") \
    || { echo "render_devam: retime.json okunamadı" >&2; exit 2; }
fi
[[ "$PARCA" =~ ^[1-9][0-9]*$ ]] || { echo "render_devam: parça pozitif tam sayı olmalı: $PARCA" >&2; exit 2; }
TOPLAM=$((SON + 1))
[ "$PARCA" -le "$TOPLAM" ] || PARCA=$TOPLAM
LOG=${LOG:-$OUT}
mkdir -p "$OUT" || { echo "render_devam: çıktı klasörü açılamadı: $OUT" >&2; exit 2; }
OUTABS=$(cd "$OUT" && pwd -P)
PIDF="$OUTABS.pid"

say() { find "$OUT" -maxdepth 1 -name 'f_[0-9][0-9][0-9][0-9][0-9].jpg' -size +1000c | wc -l | tr -d ' '; }

hedef() {   # $1 = pid → o sürecin kare klasörü (çözülmüş mutlak yol); sarmalayıcı ya da "-- frames <a> <b> <klasör>" motoru değilse boş
  local a k=0 d="" cwd=""
  if [ -r "/proc/$1/cmdline" ]; then
    while IFS= read -r -d '' a; do
      case $k in
        0) case "$a" in --) k=1 ;; *render_devam.sh) k=11 ;; esac ;;
        1) if [ "$a" = frames ]; then k=2; else k=0; fi ;;
        2|3|11|12|13) k=$((k + 1)) ;;
        4|14) d=$a; break ;;
      esac
    done < "/proc/$1/cmdline"
    cwd=$(readlink "/proc/$1/cwd" 2>/dev/null) || cwd=""
  else          # /proc yok: ps çıktısındaki yazım, bu kabuğun çalışma klasörüne göre çözülür (boşluklu yol çözülemez)
    d=$(ps -o args= -p "$1" 2>/dev/null | sed -n -e 's/.* -- frames [0-9][0-9]* [0-9][0-9]* \([^ ]*\).*/\1/p' \
          -e 's/.*render_devam\.sh [^ ]* [^ ]* [^ ]* \([^ ]*\).*/\1/p' | head -1)
  fi
  [ -n "$d" ] || return 0
  case "$d" in /*) ;; *) [ -z "$cwd" ] || d="$cwd/$d" ;; esac
  (cd "$d" 2>/dev/null && pwd -P)
}
surec() {   # $1 = pid → 0: bu klasöre yazan, yaşayan bir render süreci (zombi ya da pid'i devralmış ilgisiz süreç değil)
  case "$1" in ''|*[!0-9]*) return 1 ;; esac
  kill -0 "$1" 2>/dev/null && [ "$(hedef "$1")" = "$OUTABS" ]
}
artakalan() {   # kilitte kaydı olmasa da bu klasöre yazan motor süreçleri (sarmalayıcısı kill -9 ile ölmüş ya da elle başlatılmış)
  local p
  for p in $(pgrep -f -- '-- frames [0-9]+ [0-9]+ ' 2>/dev/null); do surec "$p" && printf ' %s' "$p"; done
}

CANLI=""
if [ -f "$PIDF" ]; then
  for p in $(cat "$PIDF" 2>/dev/null); do surec "$p" && CANLI+=" $p"; done
  [ -n "$CANLI" ] || rm -f "$PIDF"          # bayat kilit (sarmalayıcı kill -9 ile ölmüş, motorları da bitmiş)
fi
NEDEN="kilit dosyasında kayıtlı"
[ -n "$CANLI" ] || { CANLI=$(artakalan); NEDEN="artakalan motor: sarmalayıcısı ölmüş ya da elle başlatılmış"; }
if [ -n "$CANLI" ]; then
  echo "render_devam: $OUT klasörüne render sürüyor (pid$CANLI; $NEDEN). Bitmesini bekle ya da durdur: kill$CANLI" >&2
  exit 3
fi
( set -C; echo $$ > "$PIDF" ) 2>/dev/null \
  || { echo "render_devam: $OUT için kilit alınamadı ($PIDF): başka bir kopya aynı anda başlamış olabilir." >&2; exit 3; }
PIDS=()
bitir() {   # motorları durdur, ölmelerini bekle, yarım dosyaları ve kilidi sil
  if [ ${#PIDS[@]} -gt 0 ]; then kill "${PIDS[@]}" 2>/dev/null; wait "${PIDS[@]}" 2>/dev/null; fi
  rm -f "$OUT"/tmp_* "$PIDF"
}
kes() { trap '' INT TERM HUP; bitir; echo "KARE $(say)/$TOPLAM ($OUT) — KESİLDİ; aynı komut kaldığı yerden sürdürür"; exit 130; }
trap kes INT TERM HUP
trap 'rm -f "$PIDF"' EXIT

rm -f "$OUT"/tmp_*
ONCE=$(say)
T0=$(date +%s)
echo "render_devam: kare 0-$SON ($TOPLAM kare) → $OUT · var olan $ONCE · $PARCA parça · $(date '+%H:%M:%S')"

KODLAR=0
if [ "$ONCE" -lt "$TOPLAM" ]; then
  k=0
  while [ $k -lt "$PARCA" ]; do
    A=$(( TOPLAM * k / PARCA ))
    B=$(( TOPLAM * (k + 1) / PARCA - 1 ))
    if [ "$PARCA" -eq 1 ]; then L="$LOG.log"; else L="$LOG.p$((k + 1)).log"; fi
    echo "=== $(date '+%F %T') frames $A $B $OUT ${EK[*]-}" >> "$L"
    "$PY" "$SCRIPT" -- frames "$A" "$B" "$OUT" ${EK[@]+"${EK[@]}"} >> "$L" 2>&1 &
    PIDS+=($!)
    echo "  parça $((k + 1)): kare $A-$B · pid $! · log $L"
    k=$((k + 1))
  done
  printf '%s\n' "$$" "${PIDS[@]}" > "$PIDF"
  for p in "${PIDS[@]}"; do
    wait "$p" || { KODLAR=1; echo "  UYARI: pid $p hata koduyla bitti (loga bak)"; }
  done
fi
rm -f "$OUT"/tmp_*

SONRA=$(say)
SURE=$(( $(date +%s) - T0 ))
YENI=$((SONRA - ONCE))
if [ "$YENI" -gt 0 ]; then
  echo "render_devam: $YENI yeni kare · $SURE sn · kare başı $(awk -v s="$SURE" -v n="$YENI" 'BEGIN { printf "%.1f", s / n }') sn (duvar saati, $PARCA parça birlikte)"
fi
echo "KARE $SONRA/$TOPLAM ($OUT)"
if [ "$SONRA" -lt "$TOPLAM" ]; then
  EKSIK=""; n=0; i=0
  while [ $i -le "$SON" ] && [ $n -lt 10 ]; do
    f=$(printf '%s/f_%05d.jpg' "$OUT" "$i")
    if [ ! -f "$f" ] || [ "$(wc -c < "$f")" -le 1000 ]; then EKSIK+=" $i"; n=$((n + 1)); fi
    i=$((i + 1))
  done
  echo "render_devam: EKSİK $((TOPLAM - SONRA)) kare (ilkleri:$EKSIK). Aynı komutu yeniden çalıştır; hata sürerse logun sonuna bak."
  exit 1
fi
[ "$KODLAR" -eq 0 ] || echo "render_devam: not: bir parça hata kodu verdi ama bütün kareler var."
exit 0
