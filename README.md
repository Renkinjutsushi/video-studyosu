# Video Stüdyosu — Claude Code skill'i

Claude Code'a kısa animasyon video ürettirir: senaryo → seslendirme (VoxCPM2) → görüntü (Blender: 2D için Grease Pencil, 3D için Cycles) → altyazılı MP4. Her şey kendi makinende ve ücretsiz araçlarla çalışır; API anahtarı ya da bulut servisi gerekmez. Araçlar açık kaynaktır (ses modeli VoxCPM2: Apache-2.0); istisnalar: `torch` ile gelen, ekran kartsız makinede kullanılmayan `nvidia-*` kitaplıkları (ücretsiz, özel lisanslı) ve yalnız sen istersen kullanılan öteki ses modeli XTTS-v2 (ücretsiz, ama yalnızca ticari olmayan kullanım için lisanslı).

## Kurulum
Bütün projelerinde kullanmak için:

```bash
git clone https://github.com/Renkinjutsushi/video-studyosu.git ~/.claude/skills/video-studyosu
```

Yalnız bir projede kullanmak için:

```bash
git clone https://github.com/Renkinjutsushi/video-studyosu.git <proje>/.claude/skills/video-studyosu
```

Ekiple paylaşacaksan (proje bir git deposuysa) `git clone` yerine alt modül olarak ekle; düz klonu projeye eklersen depoya dosyalar değil boş bir bağlantı girer:

```bash
cd <proje>
git submodule add https://github.com/Renkinjutsushi/video-studyosu.git .claude/skills/video-studyosu
git commit -m "video-studyosu skill'i"
```

Ekip arkadaşları projeyi `git clone --recurse-submodules <proje-deposu>` ile alır; zaten klonladılarsa `git submodule update --init` çalıştırır.

Git yoksa: sayfanın üstündeki **Code → Download ZIP** ile indir, aç, klasörün adını `video-studyosu` yap ve yukarıdaki yerlerden birine koy.

Güncellemek için: `git -C ~/.claude/skills/video-studyosu pull` · alt modülde proje kökünden `git submodule update --remote .claude/skills/video-studyosu` ve ardından commit · ZIP ile kurduysan klasörü silip yeniden indir.

Video için ayrı bir klasör kullan ve Claude Code'u orada başlat (açıksa yeniden başlat). Skill'i yalnız o projeye kurduysan `.claude/skills/video-studyosu/` bu klasörün içinde olmalı. Ortamlar o klasörün YANINA (`../tts-env`, `../bpy-env`), modeller `~/.cache/huggingface` altına kurulur; üst klasör yazılabilir olmalı.

## Kullanım
- `/video-studyosu` yaz; Claude brif sorularını tek mesajda sorar.
- Ya da brifi doğrudan ver:
  `/video-studyosu Konu: kedisiyle tartışan bir aşçı. 2D, 25 sn, Türkçe, sesleri sen üret.`
- "Bana kısa bir animasyon video yap" demen de yeter; skill kendiliğinden devreye girer.
- Karakter sesleri metin tarifinden tasarlanır ("yaşlı, sıcak sesli bir kadın" gibi); Claude sesleri sana dinletir, beğenmediğini değiştirtebilirsin.
- Dizi yapıyorsan aynı projede "yeni bölüm yap" de; karakterler, sesler ve motor korunur.
- İş yarım kalırsa aynı klasörde `/video-studyosu` yaz; kaldığı yerden sürer.

Kendi dosyaların varsa proje içinde `girdi/` klasörüne koy (ilk çalıştırmada oluşur): karakter/mekân/obje modelleri ya da görselleri, kendi ses kayıtların (`girdi/ses/line_1.wav` …). Dosyaların değiştirilmez.

## Telefondan kullanım (Claude uygulaması, bulut oturumu)
Bilgisayarın yoksa Claude uygulamasındaki **Code** bölümü yeter: oturum bulutta bir Linux makinesinde çalışır, skill de orada çalışır.

1. Videoların için yeni bir GitHub deposu aç (GitHub uygulamasından olur); "README ekle" seçeneğini işaretle ki `main` dalı oluşsun.
2. GitHub hesabını Claude'a bağla (claude.ai/connect-github) ve Claude GitHub App'i bu depoya kur (App zaten kuruluysa ve yalnız seçili depolara izin veriyorsa yeni depoyu listeye ekle).
3. Code bölümünde bu depoyla bir oturum başlat ve şunu yaz:
   > github.com/Renkinjutsushi/video-studyosu deposunu bu projeye `.claude/skills/video-studyosu` klasörü olarak kopyala (alt modül değil, `.git` klasörü olmadan), commit edip gönder ve `main`'e bir PR aç.
4. PR'ı birleştir (GitHub uygulaması → Pull requests → Merge). Skill `main`'de olmalı; yeni oturumlar oradan başlar.
5. Yeni bir oturum başlat (skill oturum başında yüklenir), `/video-studyosu` yaz ve brifini ver.
6. Model indirmesi (Hugging Face) ağ ayarına takılırsa Claude ortamın ağ ayarı için bir onay kartı gösterir; onayla. Elle yapmak istersen: oturum başlığındaki ortam menüsü → Edit → Network access → Allowed domains; gereken adresler `referans/kurulum.md` 5. bölümde.
7. Bitince "videoyu bana gönder ve depoya ekle" de; dosya telefonunda açılır.

Bilmen gerekenler:
- Her yeni oturum temiz bir makinede başlar; ortamlar (≈ 8 GB) ve modeller (≈ 7 GB) yeniden kurulur. Claude kurulumu ortamın kurulum betiğine (setup script) kaydetmeyi önerebilir; onaylarsan sonraki oturumlar hazır başlar (bu yol denenmedi).
- Oturum makinesindeki kareler oturumla birlikte silinir; bitmiş videoyu depoya ekletmeyi unutma.
- Bulut oturumunda arka plan komutlarının süre sınırı vardır (bu skill geliştirilirken 2 saatti); tam render kaldığı yerden sürer, Claude aynı komutu yeniden verir. 2D (≈ 1 saat) rahat biter; 3D saatler sürer, kalite seçeneğini buna göre seç.
- Hesabının kullanım sınırı uzun bir işi yarıda kesebilir; sınır açılınca aynı oturumda "devam et" yaz.

## Gerekenler
- Linux x86_64, Python 3.11 ve 3.12, `uv`, `ffmpeg`, 16 GB RAM (ses modeli ≈ 9–12 GB kullanır). Ekran kartı gerekmez. macOS ve Windows'ta denenmedi.
- `uv` yoksa (Debian/Ubuntu): `sudo apt-get install -y pipx && pipx install uv` (uv `~/.local/bin` altına kurulur; PATH'te değilse `pipx ensurepath`). Sistemde Python 3.11 yoksa (stok Ubuntu 24.04'te yok) uv onu kendisi indirmeye çalışır (github.com; doğrulanmadı).
- Sunucu ya da kapsayıcıda `libegl1 libegl-mesa0 libgbm1` paketleri (apt; root ya da sudo ister); masaüstü Linux'ta çoğunlukla kuruludur.
- En az 20 GB boş disk. İlk çalıştırmada Claude ortamları kurar (≈ 8 GB paket) ve modelleri indirir (≈ 7 GB); başlamadan önce haber verir.
- İnternet: PyPI ve Hugging Face. Kısıtlı ağda gereken adresler `referans/kurulum.md` içinde.
- Süre (4 çekirdek, ekran kartsız, 30 saniyelik video; ilk kurulum ve model indirme hariç): 2D ≈ 1 saat; 3D kaliteye göre ≈ 3–14 saat (3D'de Claude üç kalite seçeneğini tahmini süreleriyle sorar: Hızlı, Standart, Yüksek).

## Lisans
- Bu depodaki betikler ve belgeler GNU General Public License v3.0 ya da sonrası (GPL-3.0-or-later) ile dağıtılır; garanti verilmez. Tam metin: `LICENSE`. Claude'un senin için uyarladığı motorlar ve araçlar bu depodaki koddan türer: başkasıyla paylaşırsan GPL-3.0 ya da sonraki bir sürümüyle, kaynak koduyla birlikte paylaş (MIT gibi yalnızca "GPL uyumlu" bir lisans yetmez). Bu lisans ürettiğin videoları kapsamaz.
- Varsayılan seslendirme modeli VoxCPM2 (OpenBMB), Apache-2.0 ile gelir: ticari kullanım dahil serbesttir. Model kartı yapay zekâ ile üretilmiş sesin öyle etiketlenmesini ister; videoyu paylaşırken açıklamaya şu satırı ekle: `Ses: VoxCPM2 (OpenBMB) · Apache-2.0 · yapay zekâ ile üretilmiş ses`
- Öteki ses modeli XTTS-v2 yalnız sen istersen kullanılır ("sesleri XTTS-v2 ile üret"). Coqui Public Model License (CPML) ile gelir: **yalnızca ticari olmayan kullanım**. Claude senden bu lisansı kabul ettiğini duymadan XTTS-v2 ile ses üretmez; XTTS sesi içeren video ticari amaçla kullanılamaz (ticari = doğrudan ya da dolaylı gelir: reklam, satış, müşteri ya da şirket işi, sponsorlu içerik, para kazanan kanal) ve paylaşılırken açıklamaya şu satır eklenir: `Ses: Coqui XTTS-v2 · Coqui Public Model License 1.0.0 (yalnızca ticari olmayan kullanım) · https://tts-hub.github.io/cpml/LICENSE.txt`
- Karakter sesleri metin tarifinden üretilir; gerçek bir kişinin kaydı gerekmez. Gerçek bir kişinin sesi, o kişinin açık izni olmadan klonlanmaz; ses referansı yüklersen Claude kimin sesi olduğunu ve iznini sorar. Telifli karakter, marka, logo üretilmez.
- Araçların lisans tablosu: `referans/kurulum.md`.

## Klasörde ne var
| Yol | İçerik |
|---|---|
| `SKILL.md` | Claude'un izlediği tek birleşik talimat (stüdyo promptu) |
| `ajanlar/` | beş alt ajan: senarist, seslendirme, sahne-2d, sahne-3d, kurgu-kalite |
| `araclar/` | ses üretimi ve denetimi, dublaj, render, kurgu, doğrulama betikleri |
| `referans/` | Grease Pencil, Blender 3D, ses ve kurulum belgeleri |
| `ornek/` | çalışan iki örnek motor (2D ve 3D) ve örnek bir dizi; Claude motorları senin karakterlerine göre yeniden yazar, örnek diziyi kullanmaz |
| `LICENSE` | GPL-3.0 tam metni |

Skill kullanmadan denemek istersen: bu klasörü projene koy ve `SKILL.md` metnini Claude Code'a ilk mesaj olarak yapıştır.

## In English
A Claude Code skill that runs a small animation studio on your own machine: script → voice (VoxCPM2) → picture (Blender: Grease Pencil for 2D, Cycles for 3D) → subtitled MP4, using free tools only, with no API keys or cloud services. Instructions are written in Turkish; the dialogue language comes from your brief (tested with Turkish).

```bash
git clone https://github.com/Renkinjutsushi/video-studyosu.git ~/.claude/skills/video-studyosu
```

Then start Claude Code in a separate folder for your video and type `/video-studyosu`. Requires Linux x86_64, Python 3.11 and 3.12, `uv`, `ffmpeg`, 16 GB of RAM and about 20 GB of disk; no GPU needed. A 30-second video renders in about 1 hour in 2D; in 3D Claude offers three quality levels with estimated times (about 2.5–4, 5–7 or 9–13 hours of rendering on a 4-core CPU). The scripts are GPL-3.0-or-later. The default voice model, VoxCPM2, is Apache-2.0 (commercial use allowed); character voices are designed from a text description, so no recording of a real person is needed. The optional XTTS-v2 model is licensed for **non-commercial use only** (Coqui Public Model License) and is used only if you ask for it and accept that license.
