#!/usr/bin/env bash
# proje_kur.sh [proje_kökü=.]
#
# Proje iskeletini kurar: klasörler + skill'deki araçlar (araclar/), referanslar (referans/), örnekler (ornek/ altındaki her şey)
# ve alt ajan tanımları (.claude/agents/). Proje kökü yoksa oluşturur.
# Kullanım: bash <skill kökü>/araclar/proje_kur.sh [proje_kökü=.]
# Var olan hiçbir dosyanın üzerine yazmaz; girdi/ içindeki dosyalara dokunmaz. Hiçbir şey kurmaz/indirmez. Yeniden çalıştırmak güvenlidir.
# Projedeki bir kopya skill'dekinden farklıysa (skill güncellenmiş ya da dosya projede değiştirilmiş) dosyaya dokunmaz,
# "NOT:" satırıyla adlarını yazar; skill'deki sürümü almak için o dosyayı silip betiği yeniden çalıştır.
# Proje git deposuysa .gitignore'a kareler/ ve ses/ham/ satırlarını ekler (yoksa).
# Çıkış kodu: 0 = iskelet hazır (NOT satırı olsa da) · 2 = proje kökü olarak skill klasörü verildi · başka = klasör/dosya oluşturulamadı.
set -euo pipefail
SKILL="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "${1:-.}"
P="$(cd "${1:-.}" && pwd)"
if [ "$P" = "$SKILL" ] && [ -f "$SKILL/SKILL.md" ]; then
  echo "proje_kur: proje kökü skill klasörünün kendisi olamaz ($P). Proje klasörünü ver ya da oradan çalıştır." >&2; exit 2
fi
mkdir -p "$P"/girdi/{karakterler,arkaplan,objeler,ses} "$P"/{sahne,araclar,referans,ornek,ses/ham,kareler,cikti,bolumler} "$P/.claude/agents"
not() { [ -e "$1" ] || printf '%s\n' "$2" > "$1"; }
not "$P/girdi/karakterler/OKU.txt" "Karakter dosyalarını buraya koy. 3D: .glb .gltf .fbx .obj .blend | 2D: .png .svg .jpg .webp. Dosyalar değiştirilmez; kopyası kullanılır."
not "$P/girdi/arkaplan/OKU.txt" "Mekân / arka plan dosyalarını buraya koy (3D model ya da 2D görsel)."
not "$P/girdi/objeler/OKU.txt" "Obje dosyalarını buraya koy (3D model ya da 2D görsel)."
not "$P/girdi/ses/OKU.txt" "Kendi replik kayıtların: line_1.wav, line_2.wav ... (varsa TTS çalışmaz). Ses referansı: referans_<karakter>.wav (yalnızca ses sahibi izin verdiyse)."

FARKLI=()
kopya() {   # $1 = skill'deki klasör, $2 = projedeki klasör: olmayan dosyayı kopyalar; var olana dokunmaz, içeriği farklıysa FARKLI'ya yazar
  local f g
  while IFS= read -r f; do
    g="$2/${f#"$1"/}"
    if [ ! -e "$g" ]; then mkdir -p "$(dirname "$g")"; cp -p "$f" "$g"
    elif ! cmp -s "$f" "$g"; then FARKLI+=("${g#"$P"/}"); fi
  done < <(find "$1" -type f ! -path '*/__pycache__/*' | LC_ALL=C sort)
}
if [ -d "$SKILL/ajanlar" ]; then
  kopya "$SKILL/araclar" "$P/araclar"
  kopya "$SKILL/referans" "$P/referans"
  kopya "$SKILL/ornek" "$P/ornek"
  kopya "$SKILL/ajanlar" "$P/.claude/agents"
else
  echo "NOT: bu betik skill kökünden çalışmıyor (yanında ajanlar/ yok; projedeki kopya olabilir): yalnız klasörler kuruldu."
  echo "     Araçları, örnekleri ve alt ajan tanımlarını kopyalamak ya da karşılaştırmak için skill kökündeki araclar/proje_kur.sh betiğini çalıştır."
fi
if [ ${#FARKLI[@]} -gt 0 ]; then
  n=${#FARKLI[@]}; [ "$n" -le 8 ] && ek="" || ek=" …"
  echo "NOT: projedeki $n dosya skill'dekinden farklı, üzerine yazılmadı: ${FARKLI[*]:0:8}$ek"
  echo "     Bilinçli değişiklik değilse dosyayı sil ve bu betiği yeniden çalıştır (skill'deki sürüm kopyalanır)."
fi
if [ -e "$P/.git" ]; then
  for s in kareler/ ses/ham/; do
    if ! grep -qsxF "$s" "$P/.gitignore"; then
      if [ -s "$P/.gitignore" ] && [ -n "$(tail -c1 "$P/.gitignore")" ]; then echo >> "$P/.gitignore"; fi
      printf '%s\n' "$s" >> "$P/.gitignore"
    fi
  done
fi
echo "Proje iskeleti hazır: $P"
if [ "$P" = "$(pwd)" ]; then echo "Sıradaki adım: bash araclar/ortam_denetle.sh ../tts-env ../bpy-env"
else echo "Sıradaki adım: cd \"$P\" && bash araclar/ortam_denetle.sh ../tts-env ../bpy-env"; fi
