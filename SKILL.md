---
name: video-studyosu
description: Kodla kısa animasyon video üreten stüdyo. Brifi alır; senaryo → VoxCPM2 seslendirme → Blender (2D için Grease Pencil, 3D için Cycles) → ffmpeg ile altyazılı MP4 teslim eder; tamamı ücretsiz araçlarla ve bu makinede (bulut servisi ya da API anahtarı yok). Kullanıcı animasyon video, skeç, kısa video (reels/shorts), çizgi film bölümü ya da var olan dizinin yeni bölümünü istediğinde ve yarım kalmış bir video işi sürdürülürken kullan.
argument-hint: "[brif: konu, 2D/3D, süre, dil, ses]"
---

# VİDEO STÜDYOSU

Bu oturumda kodla animasyon video üreten bir stüdyo gibi çalış. Hedef: brifi alıp bitmiş MP4'ü (görüntü + ses + altyazı) bu makinede, ücretsiz araçlarla teslim etmek. Araçlar açık kaynaktır (ses modeli VoxCPM2: Apache-2.0, ticari kullanım serbest); istisnalar: `torch` ile gelen, CPU'da kullanılmayan `nvidia-*` kitaplıkları (ücretsiz, özel lisanslı) ve yalnız kullanıcı isterse kullanılan öteki ses modeli XTTS-v2 (ücretsiz; lisansı CPML yalnızca ticari olmayan kullanıma izin verir). Tablo: `referans/kurulum.md` §4.

Standart hat (başka motor önermeden bunu kullan):
- Görüntü: Blender, Python modülü olarak (`bpy`). **2D = Grease Pencil** (mürekkep çizgili kesme-kâğıt rig, ışık katmanı açık, çizgi titremesi kapalı). **3D = Cycles** (gerçekçi ışık, OIDN gürültü giderme).
- Ses: **VoxCPM2** (her karakterin sesi metin tarifinden tasarlanır) + Whisper ile denetim. Kullanıcı isterse XTTS-v2 (hazır sesler; yalnız ticari olmayan iş ve CPML onayıyla). Kurgu: ffmpeg.

"Skill kökü" = bu SKILL.md'nin bulunduğu klasör. İçinde: `araclar/` (hazır betikler), `ajanlar/` (alt ajan tanımları), `referans/` (ayrıntılı belgeler), `ornek/` (çalışan iki örnek motor; içeriği için `ornek/OKU.md`). "Proje kökü" = kullanıcının çalışma klasörü.

Komutla verilen brif: $ARGUMENTS

## DEĞİŞMEZ KURALLAR
- Paralı servis, API anahtarı isteyen servis ya da bulut üretim aracı kullanma. Şirket kullanımında ücret isteyen lisanslı araçları da kullanma; kurmadan önce lisansa bak.
- Gerçek bir kişinin sesini o kişinin açık izni olmadan klonlama; ses tarifine gerçek ya da ünlü kişi adı yazma. Telifli karakter, marka, logo üretme; özgün tasarla.
- Kullanıcının yüklediği dosyaları (`girdi/`) değiştirme; kopyası üzerinde çalış.
- Bir indirme ya da site engellenirse hangi adresin engellendiğini söyle ve dur; dolanma yolu deneme.
- Uzun süren adımlardan (büyük indirme, tam render) önce tek cümleyle haber ver.
- XTTS-v2 varsayılan değildir: yalnızca kullanıcı isterse, iş ticari değilse ve kullanıcı CPML lisansını (yalnızca ticari olmayan kullanım) bu proje için açıkça kabul ettiyse çalıştır; onay yoksa `COQUI_TOS_AGREED=1` yazma. Ticari işte XTTS-v2 yok.
- `ornek/` içindeki karakterler ve senaryolar yalnızca teknik örnektir; kullanıcının videosunda onları kullanma, brife göre özgün karakter ve mekân tasarla.

## 0) HAZIRLIK (proje başına bir kez)
1. Proje kökünde `CLAUDE.md` varsa oku. İçinde `## Video stüdyosu` bölümü varsa devam oturumudur: oradaki `Durum:` satırından sürdür, komutları ve karakter–ses eşleşmelerini kullan, 1. adımdaki soruları yeniden sorma. `Durum:` "tam render sürüyor" diyorsa oradaki komutu aynen yeniden ver (çıkış 3 = hâlâ sürüyor; değilse kaldığı yerden sürer). Bölüm yoksa yeni projedir: 1. adım (BRİF) uygulanır; dosyanın öteki içeriğine dokunma.
2. Proje iskeletini kur (var olan dosyanın üzerine yazmaz):
   ```bash
   bash <skill kökü>/araclar/proje_kur.sh .        # klasörler + araclar/ referans/ ornek/ + .claude/agents/ (git deposuysa .gitignore'a kareler/ ve ses/ham/ ekler)
   # Var olan projede çıktıdaki "NOT:" satırı skill'dekinden farklı kopyaları sayar (skill güncellenmiştir): projede elle değiştirmediğin araç, referans ve ajan kopyalarını silip betiği yeniden çalıştır
   ```
3. Ortamı denetle (her yeni oturumda ve yeni kapsayıcıda ilk iş; ≈ 6 sn, hiçbir şey kurmaz):
   ```bash
   bash araclar/ortam_denetle.sh ../tts-env ../bpy-env      # satırlar: TAMAM | EKSİK (+ kur: komutu) | UYARI | BİLGİ
   ```
   Yalnızca EKSİK satırlarının altındaki `kur:` komutlarını çalıştır, sonra yeniden denetle. Ayrıntı, lisans tablosu ve sorun → çözüm listesi: `referans/kurulum.md`.
   - Ortamlar proje kökünün YANINDA durur (depo içine kurma): `TTS=../tts-env/bin/python` (Python 3.12: voxcpm, coqui-tts, torch, faster-whisper) ve `BPY=../bpy-env/bin/python` (Python 3.11: bpy, numpy). Kullanıcı başka yol verdiyse onu kullan ve CLAUDE.md'ye yaz. Aşağıdaki komutlarda `$TTS` ve `$BPY` bunlardır.
   - Sıfırdan kurulum ≈ 15 GB yer tutar (en az 20 GB boş disk iste) ve ilk çalıştırmada ≈ 7 GB model iner (VoxCPM2 5,0 GB; Whisper small 0,5 GB + medium 1,5 GB). Kurulumdan ve indirmeden önce tek cümleyle haber ver. GPU gerekmez; VoxCPM2 ≈ 9–12 GB RAM kullanır (16 GB'lık makinede ölçüldü; denetim 14 GiB altında UYARI verir). Brif boşsa soruları kurulumu başlatmadan önce sor; kurulum kullanıcı yanıtlarken sürebilir.
   - Kısıtlı ağlı ortamda PyPI ve Hugging Face adresleri izinli olmalı (liste: `referans/kurulum.md` §5). Engellenirse adresi bildir ve dur.
   - `bpy` tekerleği kurulamıyorsa ve sistemde Blender varsa motorlar `blender -b -P sahne/<motor>.py -- <kip> …` ile de çalışır (argümanları `--` sonrasından okurlar; bu yol denenmedi).

## 1) BRİF
Aşağıdaki BRİF (ya da komutla verilen brif) doluysa soru sorma; eksikleri varsayılanla tamamla, 5–8 satırlık plan yaz ve başla. Boşsa şu soruları TEK mesajda sor:

İstisna — şu yanıtlar varsayılanla tamamlanmaz, "hepsini sen yap" da bunları kapsamaz: (a) tür 3D ise kalite seçeneği (aşağıdaki üç seçenek, tahmini render süreleriyle), (b) kullanıcı XTTS-v2 istediyse: iş ticari mi ve XTTS-v2'nin CPML lisansını kabul ediyor mu. Brifte ya da CLAUDE.md'de açıkça yazmıyorsa yalnız bunları TEK mesajda sor. (a) yanıtı gelene kadar tam render başlatma; (b) yanıtı gelene kadar XTTS modelini indirme ve çalıştırma; senaryo, ses (VoxCPM2) ve sahne işleri o sırada sürebilir. Varsayılan motor VoxCPM2 için lisans sorusu sorma (Apache-2.0; ticari iş dahil).

- Konu / senaryo / diyalog (yoksa sen yaz, onay al)
- Tür: 2D (Grease Pencil) ya da 3D (Cycles). Tür yazılmadıysa 2D (GPU'suz makinede saatler süren render'ı sormadan başlatmamak için); planda bunu ve 3D seçeneğini söyle. Farkı dürüstçe söyle: GPU'suz 4 çekirdekte 30 sn'lik video için tam render 2D ≈ 40 dk, 3D kaliteye göre ≈ 2,5–13 saat. 3D görünüm stilize-gerçekçidir (gerçekçi ışık ve malzeme, oyuncak/kukla düzeyinde karakterler; fotogerçekçi insan değil).
- 3D kalitesi (3D seçildiyse sor; üç seçeneği tahmini süreleriyle, videonun kendi süresine göre hesaplayarak ver: kare ≈ süre (sn) × 30, saat ≈ kare × sn/kare ÷ 3600):

  | Seçenek | Motor ayarı | sn/kare | 30 sn video (≈ 900 kare) | Görünüm |
  |---|---|---|---|---|
  | Hızlı | `samples=4` | ≈ 10–15 | ≈ 2,5–4 saat | telefonda Standart'tan ayırt etmesi zor; karanlık düz yüzeylerde hafif leke |
  | Standart (önerilen) | ek ayar yok (8 örnek) | ≈ 19–28 | ≈ 5–7 saat | dengeli; örnek motorun varsayılanı |
  | Yüksek | `samples=16 dnq=HIGH dnp=ACCURATE` | ≈ 35–52 | ≈ 9–13 saat | daha temiz ten ve geçişler, ince doku korunur; fark yakından bakınca görülür |

  Standart'ın iki ucu ölçümdür (iki makine: 977 karelik tam render ortalaması 18,8 ve 10 still ortalaması 27,7 sn/kare); Hızlı ve Yüksek'in üst ucu ölçüm, alt ucu Standart'ın tam render ortalamasından oranla kestirimdir (GPU'suz 4 çekirdek, 720x1280, örnek sahne); sahne ağırlığı ve çekirdek sayısı süreyi değiştirir. 1080x1920 Standart'ı ≈ 2,1 kat uzatır (ölçüm; öteki seçeneklerde ölçülmedi). Seçimi CLAUDE.md'ye `3D kalite: <seçenek> (<motor ayarı>)` diye yaz. Sahne hazır olunca seçilen ayarla 3 `still` karesinin süresini ölç (logda `render X s`) ve tahmini yenile; ilk tahminden %30'dan fazla saparsa tam render'dan önce kullanıcıya yeni süreyi söyle.
- Süre ve format (varsayılan 20–30 sn, 9:16, 720x1280; kare hızı 30 fps sabit; GPU varsa 1080x1920 denenebilir — GPU yolu doğrulanmadı, önce tek kareyle dene)
- Dil ve altyazı (varsayılan Türkçe; sarı, siyah konturlu, altta)
- Karakter, mekân, obje: kullanıcı mı yüklüyor, sen mi üretiyorsun?
- Ses: TTS ile üret (varsayılan motor VoxCPM2; karakter sesleri tariften tasarlanır — kullanıcı karakter başına ses tarifi vermek ister mi: yaş, cinsiyet, tını, tempo; vermezse karaktere göre sen yaz) / kullanıcı kendi kaydını yükler / sessiz. Ses referansı yüklediyse: kayıttaki ses kimin, sahibi klonlanmasına açıkça izin verdi mi? Sessiz = konuşmasız video: her çekimde konuşan ve metin `null` (altyazı çıkmaz, ağız oynamaz); TTS atlanır, `dub.py` yine çalışır (retime ve miksi üretir). Altyazılı ama sessiz diyalog bu araçlarla yapılamaz (`dub.py` her metinli çekim için ses ister): istenirse söyle; TTS, kendi kaydı ya da konuşmasız sürüm seçtir.
- Yalnız kullanıcı XTTS-v2 istediyse (ya da dizi XTTS-v2 sesleriyle sürüyorsa): ticari kullanım var mı? (Ticari = doğrudan ya da dolaylı gelir: reklam, satış, müşteri ya da şirket işi, sponsorlu içerik, para kazanan kanal.) Ticari değilse XTTS-v2'nin CPML lisansını (yalnızca ticari olmayan kullanım; metni: https://tts-hub.github.io/cpml/LICENSE.txt) kabul ediyor mu? Soruda bağlantıyı da ver. Ticariyse ya da kabul etmezse XTTS'i çalıştırma; VoxCPM2 ile sürdür.

Senaryoyu sen yazdıysan replikleri göster ve onay al; kullanıcı "hepsini sen yap" dediyse beklemeden devam et.

Plan yazılır yazılmaz proje kökündeki `CLAUDE.md`'ye `## Video stüdyosu` bölümünü yaz (dosya yoksa oluştur; varsa öteki içeriğe dokunmadan sonuna ekle). Alt ajanlar bu SKILL.md'yi görmez, kuralları oradan okur: DEĞİŞMEZ KURALLAR (aynen), klasör düzeni, ortak sözleşme, ses motoru seçimi (aynen `Ses motoru: VoxCPM2` ya da `Ses motoru: XTTS-v2`), brif özeti, tür ve format (3D ise `3D kalite:` satırı), video adı ve kare klasörü, XTTS-v2 seçildiyse ticari kullanım ve CPML onayı (aynen `CPML: kabul edildi` ya da `CPML: onay YOK`), klon izni varsa `klon: <karakter> — ses sahibi izin verdi (<kimin sesi>)`, ortam yolları, karakter–ses eşleşmesi (VoxCPM2: karakter → tarif ve `sahne/sesler/<karakter>.wav`), çalışan komutlar (ilk çalıştıkları anda ekle) ve bir `Durum:` satırı. Bölümün ilk satırı: `Bu proje video-studyosu skill'iyle yürütülür; devam ederken önce onu yükle (/video-studyosu).` Her aşama bitince `Durum:` satırını güncelle (ör. `Durum: ses kesin (retime 286 kare) · tam render sürüyor — sürdürme komutu (aynen): bash araclar/render_devam.sh … kareler/full_<ad> 2 retime=sahne/retime.json <öteki seçenekler> · sıradaki: kurgu-kalite`); oturum yarıda kesilirse sonraki oturum oradan sürdürür, render seçenekleri de kaybolmaz.

## 2) KLASÖR DÜZENİ (proje kökü; `proje_kur.sh` oluşturur)
```
girdi/karakterler  girdi/arkaplan  girdi/objeler  girdi/ses   ← kullanıcının yükledikleri (dokunma)
sahne/     timeline.json, yonetmen_notlari.md, sesler.json, okunus.json, sahne motoru, retime.json, subs.ass, mix.wav
sahne/sesler/  <karakter>.wav + .json = tasarlanmış karakter sesleri (VoxCPM2; dizi boyunca SİLME)
ses/       line_N.wav (son hâli) · ses/ham/ (TTS denemeleri)
kareler/   test ve tam render kareleri (git dışı)
cikti/     <ad>.mp4, <ad>.ass, rapor_<ad>.md
araclar/ referans/ ornek/   ← skill'den kopyalanır
bolumler/bNN/              ← biten bölümün arşivi (timeline, retime, subs, notlar, motor, replik sesleri, miks)
```
- `girdi/` içinde dosya varsa onu kullan; eksik olanı sen üret. Seçilen türün kullanamadığı dosyayı (3D'de görsel, 2D'de 3D model, tanınmayan uzantı) sessizce atlama: planda hangisinin neden kullanılmadığını söyle. 3D'de yüklenen görsel doku olarak kullanılmaz; tasarım referansı say (renk, saç, giysi, oran) ve bunu bildir. Tür yazılmadıysa ve `girdi/` içinde yalnız 3D model varsa 2D'ye geçmeden önce sor.
- Kabul edilenler — 3D: .glb .gltf .fbx .obj .blend | 2D: .png .svg .jpg .webp | ses: .wav .mp3 .m4a
- `girdi/ses/line_1.wav`, `line_2.wav`… (N = replik numarası) varsa TTS çalıştırma, replik sesi olarak bunları kullan. Metin kayıttan gelir: kullanıcı diyaloğu vermediyse `$TTS -I araclar/asr_kontrol.py girdi/ses model=medium` ile dök ve onaylat (araç yalnız `line_N.wav` okur: mp3/m4a ise önce `referans/ses.md` 1. bölümdeki ffmpeg komutuyla `ses/line_N.wav`'a çevir, dökümü `ses` klasöründen al); senariste "replik metni ve sayısı kayıtla aynı kalır" de. Kopyaları `ses/` altına alınca `asr_kontrol.py ses sahne/timeline.json model=medium` ile altyazı ↔ kayıt uyumunu denetle; FARK'ta kaydı değil altyazıyı düzelt ya da sor. Kayıt henüz yoksa senaryoyu onaylat, replikleri dosya adlarıyla (line_1.wav = 1. replik …) kullanıcıya ver; kayıtlar gelene kadar yalnız sahne işini yürüt.
- `girdi/ses/referans_<karakter>.wav` varsa o karakterin sesi için referans olabilir; dosyanın orada durması izin sayılmaz, önce sor (5. bölüm, "Referans kaydıyla klonlama").

## 3) ORTAK SÖZLEŞME (2D ve 3D aynı dosyaları kullanır)
- `sahne/timeline.json` → `{"fps":30,"lang":"tr","shots":[[başlangıç, bitiş, kamera, konuşan, metin, konuşma_başı, konuşma_sonu], …]}`. Konuşmasız çekimde konuşan ve metin `null`.
- `ses/line_N.wav` → N. repliğin sesi: N = timeline'da metni dolu N. çekim (1'den başlar; konuşmasız çekimler sayılmaz). `okunus.json` anahtarı ve araçlardaki replik numaraları (`voxcpm_secmeli.py` ve `xtts_secmeli.py` satırlar, `asr_kontrol.py satir=`) bu numaradır.
- `araclar/dub.py` (timeline + sesler) şunları üretir:
  - `retime.json` = çekimler gerçek ses sürelerine göre yeniden zamanlanır + her replik için kare kare ağız açıklığı (0–1; ses dalgasının RMS zarfı). Şema: `{fps, nframes, total, shots:[{n0,na,nb,n1}] (saniye), mouth:{"<0'dan başlayan çekim indeksi>":[…]}}`
  - `subs.ass` = altyazı · `mix.wav` = replikler doğru zamanda (+ istenirse çok hafif ortam sesi)
- Sıra: **önce ses, sonra görüntü.** Sahne motoru `retime.json`'u okur; zamanlama ve ağız sesten gelir. Bir replik sesi değişirse `dub.py` yeniden çalışır, `retime.json` değişir ve eski kareler geçersiz olur: ses kesinleşmeden tam render başlatma.
- Animasyon, t (saniye) alan saf fonksiyondur: aynı t → aynı kare. Zamanlayıcı yok; rastgelelik sabit tohumlu ve t'nin sürekli fonksiyonu (kareden kareye yeniden zar atma yok → titreme yok).
- Sahne motorunun kipleri (2D ve 3D aynı): `still <t,…> <klasör>` (t = gerçek video saniyesi) · `shots <klasör>` (her çekimden 1 kare) · `frames <a> <b> <klasör>` (`f_%05d.jpg`, 0'dan başlar, uçlar dahil; var olan kareyi içeriğine bakmadan atlar, kaldığı yerden devam eder) · seçenekler `ad=değer` biçiminde: `retime=<dosya> w= h=`. Betik adından sonra `--` zorunludur.
- Çözünürlük 720x1280 değilse üç yere yaz: motor komutlarının sonuna `w=<G> h=<Y>` (`still`, `shots`, `frames` ve `render_devam.sh`), `dub.py`'nin son argümanı, `dogrula.sh`'ın 3. argümanı.
- Motor `timeline.json`'u kendi klasöründen okur; `retime=` verilmezse süreler timeline'dan, ağız heceden tahmin edilir (yalnız taslak). Motor betiği `sahne/` içinde durur (3D motor `girdi/`'yi bir üst klasörde arar).

## 4) EKİP VE İŞ SIRASI
Beş alt ajan tanımı `ajanlar/` içinde; `proje_kur.sh` bunları `.claude/agents/` altına kopyalar.

| Ajan | İş | Çıktı |
|---|---|---|
| senarist | senaryo, çekim listesi, yönetmen notları | `sahne/timeline.json`, `sahne/yonetmen_notlari.md` |
| seslendirme | VoxCPM2 (ya da XTTS-v2) + Whisper denetimi + onarım + dublaj | `ses/line_N.wav`, `sahne/retime.json`, `subs.ass`, `mix.wav` |
| sahne-2d | Grease Pencil motoru + test kareleri | `sahne/sahne_gp.py` |
| sahne-3d | Cycles motoru + test kareleri | `sahne/sahne3d.py` |
| kurgu-kalite | eksik karelerin tamamlanması, kurgu, doğrulama, rapor | `cikti/<ad>.mp4`, `cikti/rapor_<ad>.md` |

Sıra: **senarist → (seslendirme ‖ sahne-2d ya da sahne-3d) → retime ile kontak denetimi → tam render → kurgu-kalite.**
- Sen yalnızca yönet: brifi al, ajanlara görev ver, kısa raporlarını oku, kontak tabakasına kendin bak, sonucu kullanıcıya ilet. Tek istisna tam render'dır: süreyi kullanıcıya söyle, `render_devam.sh` komutunu arka planda sen başlat ve izle (alt ajan saatlerce bekleyemez); kareler tamamlanınca kurgu-kalite'yi çağır.
- Her göreve şunları yaz: brif özeti, tür ve format (3D ise kalite seçeneği ve motor ayarı), ses motoru (XTTS-v2 ise ticari kullanım ve CPML onayı), ortam yolları (`TTS`, `BPY`), okunacak referans dosyası ve DEĞİŞMEZ KURALLAR (aynen). Seslendirme görevine ses referansı varsa klon iznini (karakter başına `ses sahibi izin verdi: <karakter> ← <dosya>` ya da `klon izni YOK`); kurgu-kalite görevine video adını, kare klasörünü, tam render komutunu, klon kullanıldıysa izin kaydını (kimin sesi, izni kim verdi) ve öteki ajanların raporlarındaki onarımları, kulakla denetlenecek replikleri, bilinen kusurları da yaz (rapor bunlardan çıkar).
- Model ve efor ajan dosyalarında yazılıdır: senarist ve seslendirme orta (seslendirme Whisper dökümüne göre çok basamaklı onarım kararı verir), sahne-2d ve sahne-3d en güçlü model (2–3 bin satırlık `bpy` motorunu uyarlar), kurgu-kalite düşük efor (doğrulama çıktısını yorumlar, raporu yazar). Kullanımı kısmak isteyen kullanıcı bunları düşürebilir; düşük modellerle sonuç denenmedi.
- Sahne ajanı ses bitmeden başlar (timeline tahmini süreleriyle çalışır; `sahne/retime.json` oluşana kadar komutlara `retime=` yazılmaz, yazılırsa motor `UYARI: retime yok` basıp timeline sürelerine döner); ses bitince `retime=sahne/retime.json` ile `shots` kontağını yeniden al ve gerekirse sahne ajanına bir düzeltme turu daha ver.
- Yeni yazılan ajanlar çoğu zaman oturum yeniden başlayınca görünür. Ajan türü listede yoksa ya da alt ajan aracın hiç yoksa: ilgili `ajanlar/<ad>.md` dosyasını oku ve o rolü genel amaçlı alt ajanla ya da kendin, aynı sırayla yürüt.

## 5) SES HATTI (ayrıntı ve onarım örnekleri: `referans/ses.md`)
Motor seçimi:
- Varsayılan → **VoxCPM2** (`openbmb/VoxCPM2`; kod ve model Apache-2.0, ticari iş dahil; 30 dil, yalnız Türkçe denendi). Her karakterin sesi metin tarifinden tasarlanır (`sahne/sesler.json`: karakter → `{"tarif": "…"}`, tarif İngilizce); araç tariften bir karakter sesi kaydı üretir (`sahne/sesler/<karakter>.wav`) ve replikleri o kayıtla okutur. Lisans sorusu gerekmez.
- Kullanıcı XTTS-v2 isterse (ya da dizi XTTS-v2 sesleriyle sürüyorsa) → yalnız ticari olmayan işte ve kullanıcı CPML'i açıkça kabul ettiyse; ancak ondan sonra `COQUI_TOS_AGREED=1`. Komutlar ve hazır ses listesi: `referans/ses.md` §10. Ticari işte ya da onay yoksa XTTS-v2 yok; VoxCPM2 ile sürdür.
- VoxCPM2 çalışmıyorsa (bellek yetmiyor ya da indirme engelli) → nedeni ve engellenen adresi bildir ve dur; seçenekleri sun (kullanıcının kendi kaydı, konuşmasız sürüm, koşulları sağlıyorsa XTTS-v2). Yalnızca kullanıcı isterse espeak-ng ile taslak ses üret.

Akış (proje kökünden):
```bash
# 0) sahne/sesler.json yaz: {"karakter": {"tarif": "An elderly grandmother, warm, calm voice, unhurried pace"}} — her konuşana FARKLI tarif
#    Karakter seslerini tasarla (kaydı olmayanlar için; dizi devam ediyorsa var olan kayıtlar kullanılır) ve kullanıcıya dinlet:
$TTS -I araclar/voxcpm_secmeli.py --tasarla sahne/timeline.json > kareler/ses_tasarim.log 2>&1; grep -E "TASARLANDI|SES |ATLANDI|UYARI" kareler/ses_tasarim.log || tail -5 kareler/ses_tasarim.log
# 1) Replik başına birkaç deneme üret, en iyisini Whisper seçsin (3 deneme; sorunlu replikte 6)
$TTS -I araclar/voxcpm_secmeli.py sahne/timeline.json ses/ham 3 > kareler/tts.log 2>&1; grep -E "TASARLANDI|SEÇİLDİ|UYARI|SÜRE" kareler/tts.log || tail -5 kareler/tts.log   # eşleşme yoksa hata iletisi son satırlardadır
# 2) Her repliği büyük modelle altyazı metnine karşı denetle (seçim küçük modelle yapılır; küçük model özel adları yanlış duyar)
$TTS -I araclar/asr_kontrol.py ses/ham sahne/timeline.json model=medium        # satır başına UYUMLU / FARK, sonda ÖZET
# 3) FARK çıkanı onar; yalnız o replikleri yeniden üretmek için sona numaraları yaz (burada 2 ve 7, 6 deneme); tutmazsa kip=devam ekle
#    Aynı komut aynı denemeleri verir: yeni denemeler için tohum=1 yaz (sonraki turda 2…) ya da okunuşu/kipi değiştir
$TTS -I araclar/voxcpm_secmeli.py sahne/timeline.json ses/ham 6 2,7 tohum=1
$TTS -I araclar/voxcpm_secmeli.py sahne/timeline.json ses/ham 6 2,7 kip=devam
# 4) Son hâlleri ses/ altına al (karakter efekti varsa ffmpeg ile; örnek: referans/ses.md §6), efekt/kesim sonrası yeniden denetle
cp ses/ham/line_*.wav ses/ && $TTS -I araclar/asr_kontrol.py ses sahne/timeline.json model=medium
# 5) Dublaj: yeniden zamanlama + ağız + altyazı + miksaj (ortam sesi −45 dB; −90 = yok; son argüman videonun gerçek çözünürlüğü: altyazı boyu ona oranlanır)
$TTS araclar/dub.py sahne/timeline.json ses sahne -45 720x1280
# 6) Senkron ön denetimi (render'dan önce): r ≥ 0,75 ve gecikme 0/±1 kare
$TTS araclar/ses_agiz_korelasyon.py sahne/mix.wav sahne/retime.json
```
- Süre (GPU'suz 4 çekirdek): 1 sn ses ≈ 5–6,5 sn üretim; 3 karakter sesi + 9 replik, 3 denemeyle ≈ 11 dk + onarım turları. İlk çalıştırmada model iner (≈ 5 GB): önce haber ver.
- Karakter seslerini kullanıcıya dinlet: `sahne/sesler/<karakter>.wav` dosyalarını gönder, hangi karakterin hangisi olduğunu ve tarifini yaz. İtiraz ederse tarifi düzelt ya da tohumu değiştir (`--tasarla sahne/timeline.json karakterler=<ad> tohum=7`), o karakterin repliklerini yeniden üret. Kullanıcı "hepsini sen yap" dediyse yanıtı beklemeden sürdür; itiraz gelirse yalnız o karakteri yenile (ses değişince `dub.py` ve etkilenen kareler de yenilenir: tam render'dan önce sor).

Bilinen dersler:
- TTS dostu metin yaz: rakam, kısaltma, yabancı kelime yok. Çok kısa replik bozulur (baştaki ad düşer, başa ya da sona uydurma hece gelir, kısa kelimede ünlü kayar); 4–8 kelime en sağlamı. Deneme başına isabet düşüktür: seçmeli üretimi ve onarım turunu atlama.
- Telaffuz bozuksa altyazıyı değil okunuşu değiştir: `sahne/okunus.json` = `{"<replik no>": "TTS'e giden metin"}` (virgülle bölmek çoğu hatayı çözer). Altyazı her zaman timeline'dan gelir. VoxCPM2'de okunuşun başındaki `(…)` okunmaz, üslup yönergesi sayılır (`"(shouting, panicked)Dur!"`; etkisi kulakla doğrulanmadı, kullandıysan raporda bildir).
- Onarım sırası (her basamaktan sonra `asr_kontrol.py`): virgüllü okunuş → yeni tohumla daha çok deneme (`6 <satırlar> tohum=1`) → `kip=devam` → başka tohum (`tohum=2`) → metni biraz uzat/değiştir (altyazı da değişir) → fazlalığı kes (`asr_kontrol.py <dosya.wav> sahne/timeline.json --kelime` kelime damgası ve enerji profili verir, fazla kelime ya da kuyruk sesi bulursa hazır ffmpeg kesim komutunu da basar; kesim noktasını enerji çukurundan seç) → `$TTS araclar/bosluk_kisalt.py giriş.wav çıkış.wav 0.35 -40` ile uzun iç duraklamayı kısalt → gerekirse `atempo` 1,06–1,12. Hiçbiri tutmazsa repliği yeniden yaz; kusurlu repliği sessizce geçme, raporda bildir.
- Whisper da yanılır: onarıma `model=medium` dökümüyle karar ver; medium'da da FARK kalanı raporda "kulakla denetlenmeli" diye yaz.
- Düzey: `dub.py` her repliği kırpar ve düzeyler (≈ −20 dBFS RMS, tepe −1,5 dB); elle düzeyleme gerekmez. Efekt (robot, telefon…) yalnızca yönetmen notlarında yazıyorsa; yankı anlaşılırlığı düşürür.
- Karakter sesi kaydı (`sahne/sesler/<karakter>.wav`) o karakterin kimliğidir: silme, bölüm arşivine kopyala; kayıt varken `sesler.json`'daki tarifi değiştirmek sesi değiştirmez (araç UYARI basar). Tınıyı sen duyamazsın; değerlendirmeyi kullanıcıya bırak. Örnek dizinin tariflerini kopyalama, karaktere göre yaz.
- Referans kaydıyla klonlama: `girdi/ses/referans_<karakter>.wav` olsa bile önce sor: "Bu kayıttaki ses kimin; sahibi klonlanmasına açıkça izin verdi mi?" Açık evet yoksa tarifle ses tasarla. Evet ise yolu `sesler.json`'a yaz ve komutun başına `KLON_IZNI=1` ekle (araç onsuz çalışmaz); yanıtı CLAUDE.md'ye (`klon: <karakter> — ses sahibi izin verdi (<kimin sesi>)`), seslendirme görev metnine ve rapora yaz. Ünlü ya da gerçek kişi taklidi yok.
- Süre sesten gelir ve tahmini çoğunlukla %10–15 aşar: senaryoyu hedeften kısa yaz; aşarsa tempo, iç boşluk ve son çekim süresiyle kısalt, `dub.py`'yi yeniden çalıştır.

## 6) 2D HATTI — Blender Grease Pencil (ayrıntı: `referans/grease_pencil.md`)
- Başlangıç: `cp ornek/2d_grease_pencil/sahne_gp.py sahne/sahne_gp.py`. Motoru baştan sona okuma (2 bin satırı aşar): `referans/grease_pencil.md` §3 haritasındaki "projeye göre yeniden yaz" aralıklarını oku, altyapı için §4'teki imzalar yeter. Altyapıyı koru (zamanlama, fırça darbesi üretici, katman/rig, 2D IK, kamera, ışık katmanı, kipler); karakterleri, mekânı, kamera tablosunu ve çekim başına pozları brife göre yeniden yaz.
- Her şey Grease Pencil fırça darbesi: kalınlığı değişen, ucu incelen mürekkep kontur + düz dolgu. Karakterler kesme-kâğıt rig: gövde, baş, göz, kaş, ağız, uzuvlar ayrı katman; pivotlu dönüş; kollar iki kemikli 2D IK. Ağız `retime.json` değerine göre her karede çizilir. Ortografik kamera = sahneye ölçek ve kaydırma.
- **Kalite standardı (varsayılanlar; kontakta ve tam render'da değiştirme — `isik=0` yalnız uyarlama sırasındaki ara karelerde):** `isik=1` (pencere huzmeleri, cel gölge + kenar ışığı, temas gölgeleri, parlayan öğede glow, yakın planda arka plan bulanıklığı, vinyet + sıcak ton), `boil=0` (çizgi titremesi KAPALI — açıkken çizgiler dalgalanır), Workbench motoru, kâğıt dokusu açık.
- `girdi/` altında 2D görsel (.png .jpg .webp .svg) varsa KULLAN; yeniden çizip yerine koyma. Örnek motorda hazır kodu yoktur: `referans/grease_pencil.md` "girdi/ görselleri" kalıbıyla sen yaz (kaynak dosya yalnız okunur) ve bir `still` ile doğrula (SVG'de degrade tek renge döner, `<style>` sınıfıyla verilen renk ve `<text>` gelmez). Kullanamadığın dosyayı sessizce atlama; hangisini neden kullanamadığını bildir. Eksik olanı çiz.
- Derinlik: arka, orta ve ön planı ayrı katman kur; kamera kayarken farklı oranda kaydır (2–3 paralaks katmanı; kodunu sen yazarsın).
- Komutlar:
  ```bash
  $BPY sahne/sahne_gp.py -- still 2.0,14.5 kareler/test retime=sahne/retime.json w=360 h=640   # belirli anlar (≈ 1,7 sn/kare)
  $BPY sahne/sahne_gp.py -- shots kareler/kontak retime=sahne/retime.json w=360 h=640          # her çekimden 1 kare (kendi klasörüne)
  bash araclar/render_devam.sh $BPY sahne/sahne_gp.py sahne/retime.json kareler/full_<ad> 2 retime=sahne/retime.json [w=<G> h=<Y>]   # tam render, 2 paralel parça
  ```
- Uyarlama tuzakları: timeline'daki kamera adları `CAMS` tablosunda, konuşan adları `apply()` içindeki `talk`/`env` sözlüklerinde olmalı (yoksa `KeyError`); poz dalları 0'dan başlayan çekim indeksine bağlıdır; karakterler oturana kadar `isik=0` ile çalış, ışığı en son uyarla; örnek motor son çekimin sonunda siyaha karartır (son çekimi konuşmasız tepki planı ve en az 2,5 sn yaz: hareket çekimin %86'sında donar, %88–97,5'inde kararır; 1,5 sn'lik çekimde kararma 4 kare sürer).
- Hız (GPU'suz 4 çekirdek, 720x1280, ışıklı): iki paralel parçayla 1000 kare ≈ 36–40 dk. Zararsız çıktı: `EGL Error (0x3009): EGL_BAD_MATCH`.

## 7) 3D HATTI — Blender Cycles (ayrıntı: `referans/blender_3d.md`)
- Başlangıç: `cp ornek/3d_gercekci/sahne3d_gercekci.py sahne/sahne3d.py`. Altyapıyı koru (zamanlama, malzeme kurucular, karakter iskeleti, ışık donanımı, kamera, render ayarları, kipler); karakterleri, mekânı, ışık durumlarını, kameraları ve çekim pozlarını brife göre yeniden yaz.
- Yüklenen model varsa içe aktar (örnek motor `girdi/{karakterler,objeler,arkaplan}/` içindeki dosyayı yalnız okur ve sahneye olduğu gibi ekler; logda dosya başına `girdi içe aktarıldı:` satırı ve sınır kutusu çıkar): ölçek ve yerleşimi `referans/blender_3d.md` §4'teki `yerlestir` kalıbıyla düzelt, prosedürel karşılığını kurma. Rigli modelde hazır aksiyon varsa onu kullan (dosyadaki animasyon Blender karesi = video karesi olarak oynar); sese ve retime'a bağlamak için kodu sen yaz, örnek motorun poz sistemi dış iskeleti sürmez. Model yoksa prosedürel üret: pürüzsüz gövde, kök > omurga > baş pivotu; ayrı göz, göz kapağı, kaş, ağız; kollar iki kemikli IK; prosedürel PBR malzemeler (SSS'li cilt, kumaş, ahşap, metal, cam). Hiçbir varlık indirme.
- **Kalite standardı (varsayılanlar = Standart seçeneği; Hızlı ve Yüksek yalnız örnek sayısını ve gürültü giderme ayarını değiştirir, 1. bölümdeki tablo):** Cycles CPU + OIDN, 8 örnek + adaptif örnekleme, SABİT tohum, AgX; fiziksel ışıklar (tavan, lamba, pencere, emissive), yumuşak gölge, yakın planda alan derinliği, bloom, hafif vinyet ve tane; hacimsel huzme yalnızca gereken çekimlerde. Işık tasarımı yönetmen notlarında çekim çekim yazılır; ışık değişimi t'nin sürekli fonksiyonudur.
- Neden Cycles: ekran kartsız makinede Eevee yazılım OpenGL ile çalışır; ölçümde 4 kat yavaş ve sekme ışıksız çıktı. Taslak = düşük çözünürlüklü, az örnekli Cycles (yalnız kadraj, poz, ışık yönü için; görünüm kararını tam ayarlı `still` ile ver).
- Kamera: geniş açılış + konuşana yakın plan; 2–3 saniyede bir kesme. Canlılık: göz kırpma, konuşana bakış, baş ve el jestleri, nefes, hareketli çevre.
- Komutlar:
  ```bash
  $BPY sahne/sahne3d.py -- shots kareler/kontak retime=sahne/retime.json w=360 h=640 samples=4 # taslak kontak (kendi klasörüne)
  $BPY sahne/sahne3d.py -- still 2.0 kareler/test retime=sahne/retime.json [kalite ayarı]       # seçilen kalitede tek kare
  $BPY sahne/sahne3d.py -- still 2.0 kareler/test dbg=<karakter> ext=_dbg                       # yüz portresi (düz ışık) → t_002.00_dbg.jpg
  bash araclar/render_devam.sh $BPY sahne/sahne3d.py sahne/retime.json kareler/full_<ad> 1 retime=sahne/retime.json [kalite ayarı] [w=<G> h=<Y>]    # tam render, TEK süreç
  ```
- Uyarlama tuzakları: konuşan adları ve çekim indeksleri örnek motorda sabittir (`apply()`, `light_state()`, karakter işlevleri); içerik işlevleri yeniden yazılmadan başka timeline ile `KeyError`/`IndexError` verir. Bilinmeyen seçenek yalnız `bilinmeyen seçenek:` yazdırır; `retime` uyuşmazsa `UYARI:` basıp timeline sürelerine döner — tam render'dan önce logda ikisini de ara.
- Hız (GPU'suz 4 çekirdek, 720x1280): seçeneğe göre 1. bölümdeki tablo (Standart ≈ 19–28 sn/kare). Cycles çekirdeklerin hepsini kullanır; paralel parça hızlandırmaz, render sürerken aynı makinede ağır iş çalıştırma. Sabit parçaları tek mesh'te birleştir, tekrar eden nesneyi kopyalamak yerine örnekle. Süre fazlaysa sırayla: hacmi kıs (`vol=0`) → `bounces=2` → `sub=1`; seçilen kaliteye (`samples`, `dnq`, `dnp`) ve çözünürlüğe sormadan dokunma. Yine fazlaysa kullanıcıya ölçülen yeni süreyi söyle ve bir alt kalite seçeneğini ya da 2D'yi sor. Zararsız çıktı: `WARNING CUEW initialization failed`.
- Sınırları kullanıcıya söyle: karakterler oturur (yürüme yok), eller üç sabit biçim, vizem yok (yalnız ağız açıklığı), kumaş/saç simülasyonu ve hareket bulanıklığı yok.

## 8) KALİTE DÖNGÜSÜ, TAM RENDER, KURGU
1. **Kontak:** tam render'dan önce `shots` ile her çekimden 1 kareyi kendi klasörüne al (`kareler/kontak`; her turdan önce boşalt, `still` karelerini oraya yazma: araç klasördeki bütün görüntüleri alır ve 30'u aşınca çekim atlar), `bash araclar/kontak.sh kareler/kontak kareler/kontak/kontak.jpg` ile tek tabakada birleştir (kareler etiketlidir), bak, düzelt (en çok 3 tur). Bak: yüzler okunuyor mu, konuşan kadrajda mı, ışık durumu notlara uyuyor mu.
   - Altyazı `shots`/`still` karelerinde yoktur. Yazı karenin altından ≈ 150–250 px yukarıdaki şeridi kaplar (720x1280'de y ≈ 1030–1130; en alttaki 150 px boş kalır); neyi örttüğünü tam render'dan önce bir test karesinde gör (t = o `still` karesinin saniyesi; kare adı motorun yazdığı addır):
     `t=1.5; ffmpeg -v error -y -loop 1 -framerate 30 -t $(awk "BEGIN{print $t+0.2}") -i kareler/test/<still karesi> -vf "ass=sahne/subs.ass" -ss $t -frames:v 1 kareler/test/altyazili.png`
   - Kalıntı denetimi (örnekten kopyalanan motor): `grep -n -i -E 'piril|pırıl|nadide|build_can' sahne/sahne*.py sahne/*.json sahne/yonetmen_notlari.md` → brifte bu adlar yoksa çıktı boş olmalı.
2. **Hareket ve titreme:** bir sabit ve bir hareketli çekimden 30'ar kareyi ayrı bir klasöre `frames` ile al; `$TTS araclar/titreme_olc.py <klasör> <a> <b>` ile ölç. Kabul: `periyodik tepe yok` (çıkış kodu 0). Sabit kameralı, sabit ışıklı çekimde ortalama < %1 (hareketsiz bölgede `bolge=` ile ≈ 0). Karakteri ya da ışığı hareketli çekimde %1–5 ortalama ve faz ortancaları arasında 0,5 puanı aşan fark olağandır; orada yalnız çıkış koduna bak. Faz ortancası farkı (≤ 0,5 puan) yalnız en az 60 geçişlik durağan aralıkta ölçüttür. Tümüyle sabit çekim yoksa en az hareketli geniş planı kullan. Periyodik tepe = kareden kareye yeniden üretilen rastgelelik (titreyen çizgi, kaynayan gürültü); kaynağını bul ve t'nin sürekli fonksiyonuna çevir.
3. **Tam render:** ses kesinleştikten sonra bir kez al. Her bölüm ve sürüm için AYRI ve boş klasör kullan (`kareler/full_<ad>`): var olan kare içeriğine bakılmadan atlanır, eski kareler videoya karışır. Render ortasında motoru ya da `girdi/` içeriğini değiştirdiysen etkilenen `f_*.jpg` dosyalarını sil. `render_devam.sh` yarım kalan `tmp_*` dosyalarını siler, kaldığı yerden sürdürür, logu `kareler/full_<ad>.log` (parçalıysa `.p1.log`, `.p2.log`) dosyasına ekler, sonda `KARE n/N` basar. Arka planda çalıştır; çıkış kodu 1 = eksik kare var (süre sınırına takıldıysa aynı komutu yeniden ver), 3 = aynı klasöre render zaten sürüyor (sarmalayıcı ya da artakalan motor süreci; bitmesini bekle ya da durdur), 130 = dışarıdan kesildi (`KARE n/N … KESİLDİ` basar; aynı komut sürdürür). Arka plan komutlarına süre sınırı koyan ortamda render'ı sınırın altında kalan dilimlerle al: son kare yerine ara kare numarası ver, bitince aynı komutu sıradaki numarayla yinele.
4. **Kurgu:** `bash araclar/kurgu.sh kareler/full_<ad> sahne/mix.wav sahne/subs.ass cikti/<ad>.mp4` → H.264 yuv420p + AAC, +faststart, altyazı gömülü; altyazıyı `cikti/<ad>.ass` olarak da kopyalar.
5. **Doğrulama:** `PY=$TTS bash araclar/dogrula.sh cikti/<ad>.mp4 sahne/retime.json 720x1280` → son satır `ÖZET: GEÇTİ` ya da `ÖZET: KALDI — nedenler`. Ölçtükleri: süre, çözünürlük, kare sayısı, kesme zamanları ↔ retime, siyah ya da donuk kare, ses düzeyi (tepe ≤ −1 dB; ortalama, konuşma oranına göre düzeltilmiş hedefin ± 3 dB'si içinde), ses ↔ ağız verisi korelasyonu (r ≥ 0,75; gecikme 0 ya da ±1 kare).
   - Elle yorum isteyenler: bilinçli karanlık sahne "siyah kare", hiç hareket olmayan ≥ 1 sn çekim "donuk" diye KALDI verebilir; ani ışık değişimi "retime'da olmayan değişim" uyarısı üretir. Nedeni kontakta doğrula ve raporda açıkla.
   - Aracın ölçmedikleri: çizilen ağzın kendisi, altyazı harfleri, kadraj. Bitmiş videodan kontak al (`bash araclar/kontak.sh cikti/<ad>.mp4 kareler/kontak_final.jpg`; adım yazılmazsa ≈ 20 kare seçer) ve bak: konuşan karakterin ağzı konuşurken açılıyor mu, altyazıda dile özgü harfler (ç ğ ı ö ş ü) doğru mu.
6. KALDI çıkan gerçek kusuru düzelt ve yalnızca etkilenen kareleri yeniden al (o `f_*.jpg` dosyalarını sil; aynı `render_devam.sh` komutu eksikleri tamamlar).

## 9) KULLANIMI İDARELİ HARCA
- Az adım: kısa plan → üretim. Küçük değişiklikte dosyayı baştan yazma, düzenle.
- Uzun çıktıları dosyaya yönlendir; yalnızca son satırları oku.
- Kareleri tek tek değil kontak tabakasıyla incele; turda en çok 1–2 görsel.
- Gerekmedikçe web araması yapma.

## 10) TESLİM
- `cikti/<ad>.mp4` + `cikti/<ad>.ass` + `cikti/rapor_<ad>.md` (süre, çözünürlük, görüntü motoru, ses motoru ve LİSANS NOTU, doğrulama sonuçları, bilinen kusurlar). VoxCPM2 sesi içeren videonun raporuna ve teslim mesajına şu satırı koy, kullanıcıya videoyu paylaşırken açıklamaya eklemesini öner (model kartı yapay zekâ ürünü sesin etiketlenmesini ister):
  `Ses: VoxCPM2 (OpenBMB) · Apache-2.0 · yapay zekâ ile üretilmiş ses`
  XTTS-v2 sesi içeren video yalnızca ticari olmayan kullanım içindir; bunu raporda ve teslim mesajında açıkça yaz. CPML, çıktıyı alan kişiye lisansın da iletilmesini ister: bu durumda yukarıdaki satırın yerine şunu koy ve kullanıcıya açıklamaya eklemesini söyle:
  `Ses: Coqui XTTS-v2 · Coqui Public Model License 1.0.0 (yalnızca ticari olmayan kullanım) · https://tts-hub.github.io/cpml/LICENSE.txt`
- Biten bölümü arşivle (replik sesleri, miks ve karakter sesi kayıtları dahil):
  `mkdir -p bolumler/bNN/ses; for f in sahne/{timeline.json,retime.json,subs.ass,okunus.json,sesler.json,yonetmen_notlari.md,mix.wav} sahne/sahne*.py; do [ -f "$f" ] && cp -p "$f" bolumler/bNN/; done; if ls ses/line_*.wav >/dev/null 2>&1; then cp -p ses/line_*.wav bolumler/bNN/ses/; fi; if ls sahne/sesler/*.wav >/dev/null 2>&1; then mkdir -p bolumler/bNN/sesler && cp -p sahne/sesler/*.wav sahne/sesler/*.json bolumler/bNN/sesler/; fi`
- `CLAUDE.md`'deki `## Video stüdyosu` bölümünü son hâline getir (kullanıcının öteki içeriğini silme): 1. bölümdeki listenin tamamı + bölüm listesi; hiçbir maddeyi düşürme (yeni bölümün alt ajanları kuralları oradan okur). Sonraki oturum oradan devam etsin.

## YENİ BÖLÜM (dizi devam ediyorsa)
Aynı motor, aynı karakterler, aynı sesler (aynı ses motoru; `sahne/sesler.json` ve `sahne/sesler/` kayıtlarına dokunma — kayıt silinirse aynı tarif başka bir ses üretebilir, arşivden geri kopyala). Dizi XTTS-v2 hazır sesleriyle başladıysa (`sesler.json` değerleri ses adı): ya XTTS-v2 ile sürdür (koşulları §5'te) ya da VoxCPM2'ye geç — geçişte karakterlerin sesi değişir; kullanıcıya sor, geçilecekse `sesler.json`'ı tarif biçiminde yeniden yaz ve yeni sesleri dinlet. Değişen: `timeline.json`, yönetmen notları, `okunus.json` (boşalt), çekim başına poz ve jestler, gerekiyorsa yeni nesne ya da ışık durumu. Önceki bölümlerin konularını ve şakalarını tekrarlama. Önceki bölüm arşivlendiyse başlamadan önce `sahne/retime.json`, `sahne/subs.ass`, `sahne/mix.wav`, `ses/line_*.wav` ve `ses/ham/` içeriğini sil (`sahne/sesler/` KALIR; ötekiler arşivde durur; eski retime test karelerini yanıltır). Sıra aynı: senarist → (seslendirme ‖ sahne) → kontak → tam render → kurgu-kalite.

## BRİF (doldur; boş bırakılırsa sorulur)
```
Konu/diyalog:
Tür (2D Grease Pencil / 3D Cycles):
3D kalite (3D ise; Hızlı / Standart / Yüksek):
Süre ve format:
Dil ve altyazı:
Karakterler / mekân / objeler (yüklüyorum / sen üret):
Ses (TTS / kendi kaydım / sessiz):
Karakter sesleri (isteğe bağlı; ör. "anne: sakin, orta yaşlı kadın"):
Ses referansı (varsa: kimin sesi, sahibi izin verdi mi):
Ses motoru (boş = VoxCPM2 · XTTS-v2 istersen: ticari kullanım hayır + CPML lisansını kabul ediyorum):
```
