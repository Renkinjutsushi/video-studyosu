# Ses hattı — XTTS-v2 üretimi, Whisper denetimi, onarım, dublaj

Kapsam: replik sesleri → denetim → onarım → `dub.py` (yeniden zamanlama, ağız verisi, altyazı, miksaj). Komutlar proje kökünden çalışır.
`<tts-env>` = coqui-tts + faster-whisper kurulu Python 3.12 ortamı (proje kökünün yanında `tts-env/`; kurulum: `referans/kurulum.md`).
Etiketler: (test) = bu belge yazılırken çalıştırıldı · (pilot) = skill'le yapılan uçtan uca deneme üretiminde gerçek modelle çalıştı (makine başka bir render'la doluyken) · (kayıt) = örnek dizinin log ve raporlarından · doğrulanmadı = denenmedi.
Ölçüm ortamı: coqui-tts 0.28.0, faster-whisper 1.2.1, ffmpeg 6.1.1, 4 çekirdek CPU, GPU yok. "Pırıl", "Can", "Nadide" geçen her şey örnek dizidendir; kendi projende kullanma.

## 1. Önce karar: ses nereden gelecek (lisans kapısı)
| Durum | Yapılacak |
|---|---|
| `girdi/ses/line_1.wav`, `line_2.wav`… var | TTS ÇALIŞTIRMA (N = replik numarası). Kopyalarını `ses/` altına al, 3. bölümün 2. adımındaki denetimi yap (`asr_kontrol.py`; FARK'ta kaydı değil altyazıyı düzelt ya da sor), sonra 7. bölümden (dub.py) devam et. mp3/m4a ise: `ffmpeg -v error -i girdi/ses/line_1.m4a -ac 1 -ar 44100 -c:a pcm_s16le ses/line_1.wav` (test) |
| Ticari değil **ve** kullanıcı CPML'i kabul etti | XTTS-v2. `COQUI_TOS_AGREED=1` yalnız bu onaydan sonra yazılır |
| Ticari değil, onay yok | Üretme; kullanıcıya sor. Kabul etmiyorsa XTTS-v2 yok: kendi kaydı, konuşmasız sürüm ya da ticari yoldaki motor |
| Ticari iş | XTTS-v2 KULLANMA. Kullanıcının kendi kayıtları ya da Chatterbox Multilingual — PyPI paketi `chatterbox-tts`; MIT lisansı ve Türkçe desteği bildirilen; bu skill'de kurulmadı ve denenmedi (kurmadan önce model kartından doğrula). Ayrı bir ortama kur, `ses/line_N.wav` üret, 3. bölümün 2. adımından (denetim) devam et |
| Hiçbiri olmuyor / indirme engelli | Engellenen adresi bildir ve dur |

- **Ticari** = doğrudan ya da dolaylı gelir: reklam, satış, müşteri ya da şirket işi, sponsorlu içerik, para kazanan kanal. Kullanıcıya bu tanımla sor.
- CPML (Coqui Public Model License) = **yalnızca ticari olmayan kullanım**; metni indirilen model klasöründeki `LICENSE.txt`. Lisans, çıktıyı alan herkese koşulların ya da bağlantısının iletilmesini ister (test: önbellekteki metin). XTTS sesi içeren videonun raporuna ve teslim mesajına şu satırı aynen yaz; kullanıcıya videoyu paylaşırken açıklamaya eklemesini söyle:
  `Ses: Coqui XTTS-v2 · Coqui Public Model License 1.0.0 (yalnızca ticari olmayan kullanım) · https://tts-hub.github.io/cpml/LICENSE.txt`
- Ses klonlama yalnız ses sahibinin açık izniyle. Kayıt `girdi/ses/referans_<karakter>.wav` olarak gelir; önce kullanıcıya sor: "Bu kayıttaki ses kimin; sahibi klonlanmasına açıkça izin verdi mi?" Açık evet varsa `sesler.json`'da o karakterin değerine bu yolu yaz ve `xtts_secmeli.py` komutunun başına `KLON_IZNI=1` ekle; değişken yoksa araç model yüklemeden açıklayıcı iletiyle çıkar. Çalışınca basılan `KLON  <karakter> <- <yol>  (izin kullanıcı tarafından doğrulandı)` satırını rapora yaz. Açık evet yoksa hazır ses kullan. Gerçek/ünlü kişi taklidi yok. (test: klon yolu, modelin kendi ürettiği 3,5 sn'lik bir kayıt referans verilerek gerçek modelde çalıştırıldı, döküm UYUMLU; gerçek insan kaydıyla denenmedi.)
- `girdi/` içindeki hiçbir dosya değiştirilmez; hep kopya üzerinde çalış.

## 2. Girdi dosyaları (`sahne/`, hepsi timeline ile aynı klasörde)
- `timeline.json` → N. replik = metni dolu N. çekim (1'den başlar) → `line_N.wav`. `"lang"` alanı TTS ve Whisper dilini belirler (yoksa `tr`). XTTS-v2 dilleri (test, model `config.json`): en es fr de it pt pl tr ru nl cs ar zh-cn hu ko ja hi.
- `sesler.json` → `{"karakter": "Hazır Ses Adı"}`; her konuşana FARKLI ses. Örnek dizi: `{"can": "Andrew Chipper", "nadide": "Gitta Nikolina", "piril": "Daisy Studious"}`. Değer `.wav` ile biterse referans kaydı = ses klonlama sayılır; yalnız `KLON_IZNI=1` ile çalışır (1. bölüm).
- `okunus.json` (isteğe bağlı) → `{"<replik no>": "TTS'e giden metin"}`. Altyazı ve karşılaştırma HER ZAMAN timeline metnidir; okunuş yalnız telaffuzu düzeltir. Yeni bölümde boşalt.
- Hazır ses adları (58 adet; test — indirilen modelin `speakers_xtts.pth` dosyasından):
  Claribel Dervla, Daisy Studious, Gracie Wise, Tammie Ema, Alison Dietlinde, Ana Florence, Annmarie Nele, Asya Anara, Brenda Stern, Gitta Nikolina, Henriette Usha, Sofia Hellen, Tammy Grit, Tanja Adelina, Vjollca Johnnie, Andrew Chipper, Badr Odhiambo, Dionisio Schuyler, Royston Min, Viktor Eka, Abrahan Mack, Adde Michal, Baldur Sanjin, Craig Gutsy, Damien Black, Gilberto Mathias, Ilkin Urbano, Kazuhiko Atallah, Ludvig Milivoj, Suad Qasim, Torcull Diarmuid, Viktor Menelaos, Zacharie Aimilios, Nova Hogarth, Maja Ruoho, Uta Obando, Lidiya Szekeres, Chandra MacFarland, Szofi Granger, Camilla Holmström, Lilya Stainthorpe, Zofija Kendrick, Narelle Moon, Barbora MacLean, Alexandra Hisakawa, Alma María, Rosemary Okafor, Ige Behringer, Filip Traverse, Damjan Chapman, Wulf Carlevaro, Aaron Dreschner, Kumar Dahl, Eugenio Mataracı, Ferran Simen, Xavier Hayasaka, Luis Moray, Marcos Rudaski.
  Adlarda yaş/cinsiyet etiketi yoktur ve tınıyı ancak dinleyen biri değerlendirebilir: eşleşmeyi kullanıcıya bildir, itiraz ederse o karakterin sesini değiştirip yeniden üret. (kayıt) Yaşlı karakter için seçilen ses raporda "yaşlı değil, olgun kadın sesi" diye geçti; hazır seslerde yaşlı/çocuk tınısı bekleme.
  ```bash
  COQUI_TOS_AGREED=1 <tts-env>/bin/python -I araclar/xtts_secmeli.py --sesler     # modeli yükler (test: gerçek modelle 58 ad, ≈ 22 sn)
  # modeli yüklemeden (test; model en az bir kez inmiş olmalı):
  <tts-env>/bin/python -c "import torch,glob,os; print('\n'.join(torch.load(glob.glob(os.path.expanduser('~/.cache/huggingface/hub/models--*XTTS-v2/snapshots/*/speakers_xtts.pth'))[0], weights_only=True)))"
  ```
- Denenmiş sesler. Temel frekans KABA bir ölçümdür (test: üretilmiş repliklerde 40 ms'lik pencerelerin otokorelasyon tepesi, ortanca ve çeyrekler; replikteki duyguya göre oynar, kulakla doğrulanmadı). Kalın–tiz ayrımı için ipucudur, tını için değil:

  | Ses | Temel frekans (kaba) | Nerede kullanıldı |
  |---|---|---|
  | Damien Black | ≈ 77 Hz (74–104; 1 replik) | pilot: usta (kalın erkek) |
  | Gitta Nikolina | ≈ 200 Hz (181–211; 3 replik) | örnek dizi: babaanne (olgun kadın) |
  | Andrew Chipper | ≈ 250 Hz (219–271; 4 replik) | örnek dizi: torun · pilot: çırak (tiz, genç erkek) |
  | Daisy Studious | ≈ 262 Hz (239–286; 4 replik, efektsiz) | örnek dizi: robot efektiyle |

  Hazır sesler modelle gelir; örnek dizide kullanılmış bir sesi başka projede kullanmak serbesttir (kullanılmayacak olan örnek dizinin karakterleri ve replikleridir).

## 3. Akış
```bash
TTS=<tts-env>/bin/python
# 1) Üret + seç: replik başına 3 deneme (sorunlu replikte 6), hız 1.12. Çıktı: ses/ham/line_N.wav + ses/ham/denemeler/line_N_k.wav
COQUI_TOS_AGREED=1 $TTS -I araclar/xtts_secmeli.py sahne/timeline.json ses/ham 1.12 3 > kareler/tts.log 2>&1
grep SEÇİLDİ kareler/tts.log                          # replik başına: skor, süre, Whisper'ın duyduğu
# 2) Büyük modelle denetle (seçim small ile yapılır; small özel adları yanlış duyar)
$TTS -I araclar/asr_kontrol.py ses/ham sahne/timeline.json model=medium
# 3) FARK çıkanları onar (5. bölüm); yalnız o replikleri 6 denemeyle yeniden üretmek için sona numaraları yaz:
COQUI_TOS_AGREED=1 $TTS -I araclar/xtts_secmeli.py sahne/timeline.json ses/ham 1.12 6 2,7
# 4) Son hâlleri ses/ altına al (efektli karakterler 6. bölümdeki gibi), efekt/kesim sonrası yeniden denetle
cp ses/ham/line_*.wav ses/
$TTS -I araclar/asr_kontrol.py ses sahne/timeline.json model=medium
# 5) Dublaj (7. bölüm); son argüman = videonun gerçek çözünürlüğü
$TTS araclar/dub.py sahne/timeline.json ses sahne -45 720x1280
```
- `-I` (yalıtılmış kip) yalnız `xtts_secmeli.py` ve `asr_kontrol.py` komutlarında yazılır. numpy isteyen öteki araçlar (`dub.py`, `bosluk_kisalt.py`, `ses_agiz_korelasyon.py`, `titreme_olc.py`) hep `$TTS araclar/<araç>.py` ile çalışır; sistem `python3`'ünde numpy olmayabilir. Uzun çıktıyı dosyaya yaz, yalnız `SEÇİLDİ`/`ÖZET` satırlarını oku.
- XTTS çıktısı 24 kHz mono 16 bit WAV'dır (test). İlk çalıştırma modeli indirir: XTTS-v2 ≈ 1,9 GB, Whisper small ≈ 0,5 GB, medium ≈ 1,5 GB (test, önbellek boyutu) — önce haber ver.
- Hız (kayıt, 4 çekirdek CPU): deneme başına ≈ 8–13 sn (üretim + small döküm; model yükleme hariç). (pilot; yükleme dahil) 3 replik, toplam 7 deneme: 185 sn · tek repliği `okunus.json` ile yeniden üretmek (2 deneme): 107 sn · `asr_kontrol.py model=medium` 3 replik: 32–35 sn · `--kelime` tek replik: 12–15 sn. `model=small` 2 replik ≈ 10 sn (test).
- Seçim ölçütü (`xtts_secmeli.py`): kelime dizisi benzerliği (difflib), eşitlikte en kısa deneme; 2. denemeden sonra tam eşleşme çıkarsa durur. Rakam↔yazı farkı sayılmaz (`5` ≈ `beş`; Türkçe). (pilot) `sesler.json` denetimi, satır seçimi ve `okunus.json` gerçek XTTS ile çalıştı; rakam eşlemesi yalnız sahte TTS/Whisper modülleriyle sınandı.
- `asr_kontrol.py` çıktısı (klasör yerine tek `.wav` ve `satir=2,7` de alır): `kelime` (seçimle aynı ölçüt) ve `harf` (boşluksuz) benzerliği. `UYUMLU (yalnız kelime bölme farkı)` = Whisper iki kelimeyi bitişik yazmış ("Disko modu" → "Diskomodu"); sorun değil. `FARK` → eksik/fazla kelimeler listelenir.
- Whisper yanılır: (kayıt) small, "Pırıl" özel adını "Fırıl", "Hırıl", "Prul", "April"; "hoparlör"ü "hoparlar", "dolma"yı "doğma" diye yazdı; iki başka bölümün raporunda medium denetimiyle 9 replik de uyumlu çıktı. Bir bölümün raporunda "Pırıl → Fırıl" yine kaldı (model yazılmamış). (test) small, bir replikte sona "ne oldu?" ekledi; enerji profilinde ayrı bir kuyruk görünmüyor — uydurma olabilir (medium/kulakla doğrulanmadı). Kural: onarıma medium dökümüyle karar ver; medium'da da FARK kalanı raporda "kulakla denetlenmeli" diye bildir.

## 4. XTTS-v2'nin tipik hataları (kayıt: örnek dizinin logları)
| Hata | Gerçek örnek (beklenen → duyulan) | İlk çare |
|---|---|---|
| Kısa cümlede uydurma kuyruk hecesi ("ya", "da", "değil", "gül") | "Pırıl. Abajuru ben yakarım." → "…yakarım gül" · "Çok acıktım. Dolma lütfen." → "Çok acıktım ya…" | daha çok deneme → kuyruk kesimi |
| Araya fazla kelime | "Anlaşıldı. Daha az ışık." → "Anlaşıldı da, daha az ışık" · "Tamam. Sonra ne?" → "Tamam ya sonra ne" | virgüllü okunuş |
| Zor/kısa kelime bozulur | "Çözüm var. Fener modu." → "peynir modu var ya", "Penel modu" (5 denemenin 5'i hatalı) | metni uzat/değiştir |
| Kelimeler yapışır ya da yanlış vurgu | "bu loş değil" → "buloş değil" | okunuşta virgül: "bu, loş değil" |
| Uzun iç duraklama | nokta/soru işaretinden sonra uzun sessizlik (test: "Pırıl." sonrası 1,70 sn ölçüldü) | `bosluk_kisalt.py` |
| Yabancı dile kayma | "Tamam." → "Tamam, in the air." | daha çok deneme / okunuş |

Senaryo yazarken önle: rakam, kısaltma, yabancı kelime yazma; tek kelimelik cümle parçalarından kaçın ("Hemen." "Karanlık."); özel adı cümle başına yalnız koyma.

## 5. Onarım basamakları (sırayla; her basamaktan sonra `asr_kontrol.py`)
1. **Virgüllü okunuş** — `sahne/okunus.json`'a yaz, o repliği yeniden üret. (kayıt + test) "Pırıl, bu loş değil. Ben huzur istedim." 5 denemede en iyi 0,77 ("buloş/bulaş değil"); okunuş `"Pırıl, bu, loş değil. Ben huzur istedim."` eklendikten sonraki son hâlin small dökümü 1,00. Biten bölümlerde kullanılan başka okunuşlar (kayıt): `"Tamam. Sonra ne? Çabuk, söyle!"`, `"Üstüne, küçük daire. İki, nokta. Çizgi."`, `"Önce dolma, sonra alarm."`.
2. **Daha çok deneme** — aynı komut, 6 deneme, yalnız o replik: `… ses/ham 1.12 6 7`. `ses/ham/denemeler/` içindeki elenmiş denemelere de bak: skoru düşük ama yalnız kuyruğu fazla olan deneme kesilerek kurtarılabilir.
3. **Metni biraz uzat ya da değiştir** — timeline'daki repliği (altyazı da değişir; senaryo sahibinin onayı gerekebilir). (kayıt) "Çözüm var. Fener modu." 5 denemenin 5'inde bozuldu; replik "Çözüm var. Fener modu açılıyor." yapıldı, okunuş "Fener modu, açılıyor." (test: small hâlâ "dener modu" yazıyor; medium/kulak doğrulaması yapılmadı — zor kelime her zaman kurtulmaz, gerekirse kelimeyi değiştir).
4. **Fazlalığı kes** — kelime zaman damgası + enerji profili:
   ```bash
   $TTS -I araclar/asr_kontrol.py ses/ham/denemeler/line_8_1.wav sahne/timeline.json --kelime
   ```
   Çıktıdan (test, model=small): `kelimeler: … | 3.00-3.48 yakarım` · `UYARI kuyruk sesi: 3.75-3.95 sn arasında dökümde olmayan ses var` · enerji satırı `3 sn | … -43 -58 -68 -72 -69 -25 -25 -27 -30 -66` (50 ms'lik pencereler: 3,55–3,75 arası çukur, sonra kuyruk). Kesim noktası çukurun ortası; araç hazır komutu da basar:
   ```bash
   # kuyruk: 3,68 sn'de bitir, 40 ms sönme (test: 4,49 → 3,68 sn)
   ffmpeg -v error -y -i ses/ham/denemeler/line_8_1.wav -af "atrim=0:3.68,afade=t=out:st=3.64:d=0.04" ses/ham/line_8.wav
   # ortadan parça at: 2,73–3,12 arasını çıkar, iki ucu 30 ms yumuşat (test)
   ffmpeg -v error -y -i giris.wav -filter_complex "[0]atrim=0:2.73,afade=t=out:st=2.70:d=0.03[a];[0]atrim=3.12,asetpts=PTS-STARTPTS,afade=t=in:d=0.03[b];[a][b]concat=n=2:v=0:a=1" cikis.wav
   # baştaki fazlalık: 0,43 sn'den başlat (test)
   ffmpeg -v error -y -i giris.wav -af "atrim=0.43,asetpts=PTS-STARTPTS,afade=t=in:d=0.03" cikis.wav
   ```
   Whisper kelime damgaları ±0,1 sn kayabilir: kesim noktasını damgadan değil ENERJİ ÇUKURUNDAN seç (−40 dB altı pencere), kesimden sonra aracı yeniden çalıştır. Fazlalığı yalnız small gösteriyorsa kesme; önce `model=medium` ile aynı fazlalığı gör. Hece ortasından kesme; çukur yoksa o denemeyi bırak. Raporda "N. replikte kesim var" diye bildir (birleşim yerinde ton sıçraması duyulabilir).
5. **Uzun iç duraklamayı kısalt** — `$TTS araclar/bosluk_kisalt.py giris.wav cikis.wav 0.35 -40` → −40 dBFS altındaki iç boşlukları en çok 0,35 sn'ye indirir (test: 3,68 → 2,29 sn). 16 bit PCM WAV ister (XTTS ve yukarıdaki ffmpeg çıktıları öyledir; float WAV `wave.Error` verir). Giriş ve çıkış aynı dosya olmasın.
6. **Hızlandır** — replik hâlâ uzunsa: `ffmpeg -v error -y -i giris.wav -af "atempo=1.06" cikis.wav` (test: 2,29 → 2,17 sn). (kayıt) Biten bir bölümde iki karaktere ×1,12, birine ×1,06 uygulandı; daha yükseği denenmedi. Üretim hızı (`xtts_secmeli.py`'nin 3. argümanı) örnek dizide hep 1,12 idi; başka değer doğrulanmadı.

Hiçbiri tutmazsa: repliği böl ya da yeniden yaz (senarist), ya da kusuru raporda açıkça bildir. Kusurlu repliği sessizce geçme.

## 6. Karakter efekti (örnek: robot sesi)
```bash
# yankılı (kayıt: örnek dizideki robot karakter)                        # yankısız: aecho'yu çıkar
ffmpeg -v error -y -i ses/ham/line_2.wav -af "highpass=f=140,flanger=delay=1:depth=0.8:regen=10:speed=0.5,aecho=0.8:0.5:5:0.15,treble=g=2" ses/line_2.wav
ffmpeg -v error -y -i ses/ham/line_9.wav -af "highpass=f=140,flanger=delay=1:depth=0.8:regen=10:speed=0.5,treble=g=2" ses/line_9.wav
```
- İki komut da (test). Efekt yalnız yönetmen notlarında yazıyorsa uygulanır; efektsiz karakterler `ses/ham` → `ses/` düz kopyadır.
- Yankı (`aecho`) anlaşılırlığı düşürür: zor kelimeli ya da kesilip birleştirilmiş replikte yankısız sürümü kullan (kayıt: bir replikte böyle yapıldı). Efektten sonra `asr_kontrol.py ses …` ile yeniden denetle; düzeyi `dub.py` yeniden ayarlar.

## 7. Dublaj — `araclar/dub.py`
```bash
$TTS araclar/dub.py <timeline.json> <ses_klasörü> <çıktı_klasörü> [ortam_db=-38] [GxY=720x1280]
$TTS araclar/dub.py sahne/timeline.json ses sahne -45 720x1280     # (test) 9 replik, 1,5 sn
```
- Her metinli çekim için `line_N.wav` olmalı; eksikse `HATA` satırıyla durur (çıkış kodu 1; kullanım hatası 2).
- Her repliği kendisi kırpar (tepe zarfının −40 dB altı baş/son sessizlik, 30 ms pay) ve düzeyler: **≈ −20 dBFS RMS, tepe ≤ −1,5 dB**; miks tepe ≤ −1 dB. `ses/line_N.wav` dosyalarını elle düzeylemen gerekmez; kaynak dosyalar değişmez. (test) miks ölçümü: ortalama −21,5 dB, tepe −1,8 dB; bitmiş videoda tepe ≤ −1 dB ve ortalama, hedefin ± 3 dB'si içinde (`dogrula.sh`; hedef = −20 dB + 10·log10(konuşma oranı): sessiz çekimler dosya ortalamasını düşürür, miksi yükseltme).
- `ortam_db`: çok hafif ortam uğultusu (kahverengi gürültü + 58/116 Hz). Yazılmazsa −38; önerilen **−45**; **−90 = ortam sesi yok**. Çözünürlüğü yazmak için ortam_db'yi de yazmak gerekir (konumsal).
- `GxY` = videonun GERÇEK çözünürlüğü (render'daki `w` x `h`), tuval seçimi değil. Yazı boyu, kontur ve boşluklar yüksekliğe oranlanır: dikeyde 1280'e göre yazı 52 / kontur 4 / alt boşluk 150 px, yatayda 720'ye göre 44 / 4 / 34 px. (test) `360x640` → 26 / 2 / 75 · `1080x1920` → 78 / 6 / 225 · `1920x1080` → 66 / 6 / 51; `720x1280`'de `subs.ass` ölçeklemeden önceki sürümle bayt bayt aynı. Sarı, siyah konturlu, alt ortada, yazı tipi "Inter" (kurulu değilse libass yedeğe düşer).
- Çözünürlük 720x1280 değilse üç yere yazılır: motor komutlarının sonuna `w=<G> h=<Y>`, `dub.py` son argümanı, `dogrula.sh` 3. argümanı.
- Kare hızı 30 fps sabittir (timeline'daki `fps` okunmaz).
- Yazdıkları: `retime.json`, `subs.ass`, `mix.wav` (44,1 kHz mono). Ekrana toplam kare/süre ve replik başına başlangıç–bitiş basar.

`retime.json` şeması (sahne motoru ve doğrulama araçları bunu okur):
```json
{"fps": 30, "nframes": 977, "total": 32.5667,
 "shots": [{"n0": 0.0, "na": 0.2, "nb": 3.1415, "n1": 3.5667}, ...],
 "mouth": {"0": [0.0, 0.31, 0.82, ...], "1": [...]}}
```
- `shots[i]` timeline ile aynı sırada, saniye: `n0` çekim başı (= kesme anı, tam kareye oturur), `na` konuşma başı, `nb` konuşma sonu, `n1` çekim sonu. Konuşmasız çekimde `na = nb = n0`, süre timeline'daki kadar.
- Çekim süresi = giriş payı (`konuşma_başı − baş`) + gerçek ses süresi + çıkış payı (`bitiş − konuşma_sonu`). Payları timeline belirler.
- `mouth["i"]` = i. çekimin (0'dan başlayan ÇEKİM indeksi, replik numarası değil) kare başına ağız açıklığı 0–1; ilk öğe `na` anındaki karedir (`kare = round(na × fps) + k`). Ses dalgasının RMS zarfıdır: hızlı açılır, kare başına yarıya iner.
- Bir replik sesi değişince `dub.py`'yi YENİDEN çalıştır; `retime.json` değişir ve eski retime ile alınmış kareler geçersiz olur (`dogrula.sh` kare sayısı, kesme ve korelasyondan yakalar). Bu yüzden ses kesinleşmeden tam render başlatma.
- Hızlı senkron denetimi (render'dan önce de çalışır): `$TTS araclar/ses_agiz_korelasyon.py sahne/mix.wav sahne/retime.json` → (test) `GEÇTİ — r=0.910 (gecikme 0)`.

## 8. Süre hedefi
- Süre sesten gelir. "Saniyede ~5 hece" tahmini tutmaz: (test) örnek bölümde timeline tahmini 28,2 sn, `dub.py` sonrası 32,57 sn (+%15); (kayıt) bir önceki bölüm ~30 sn hedefi 3 sn aştı. Senaryoyu hedefin %10–15 altında yaz.
- Aşarsa sırayla: en uzun repliklerde iç boşluk kısaltma (5. bölüm, 5. basamak) → `atempo` 1,06–1,12 (6. basamak) → timeline'da giriş/çıkış paylarını ve konuşmasız son çekimi kısalt → bir repliği kısalt/çıkar (senaristle). Her değişiklikten sonra `dub.py`; ekrana basılan toplamı oku.
- Örnek bölümlerde paylar: giriş 0,2 sn, çıkış 0,2–0,8 sn. Daha kısa paylar denenmedi (doğrulanmadı).

## 9. Bitince bildir
Replik başına süre ve toplam süre/kare (dub.py çıktısı) · motor + LİSANS (XTTS-v2 ise 1. bölümdeki `Ses: Coqui XTTS-v2 · …` satırı, aynen) · karakter–ses eşleşmesi (klon varsa `KLON` satırı) · medium dökümleri ve FARK kalanlar · yapılan kesim/boşluk/tempo/efekt işlemleri (replik numarasıyla) · kulakla denetlenmesi gereken replikler · `sahne/retime.json` yolu.
