# Kurulum, ortam denetimi ve lisanslar

Ölçüm ortamı: Ubuntu 24.04 (glibc 2.39), x86_64, 4 çekirdek, 16 GB RAM, GPU yok. Sürümler, boyutlar ve lisanslar bu makinede kurulu paketlerden ve model önbelleğinden okundu. "Doğrulanmadı" yazan maddeler denenmedi. Yollar proje köküne göredir; `~` = ev klasörü.

## 1. Gereksinimler
| Gerek | Koşul / ölçülen |
|---|---|
| İşletim sistemi | Linux x86_64, glibc ≥ 2.28 (`bpy` ve `torch` tekerlekleri `manylinux_2_28_x86_64`). macOS, Windows, ARM: doğrulanmadı |
| Python | 3.12 (ses ortamı; voxcpm 2.0.3 ≥ 3.10, coqui-tts 0.28.0 3.10–3.14 kabul eder) **ve** 3.11 (Blender ortamı; `bpy` 5.0.1 yalnız 3.11 ile kurulur) |
| Ortam aracı | `uv` (0.11.32) ya da `python3.X -m venv` + pip (ikincisi doğrulanmadı) |
| ffmpeg + ffprobe | 6.1.1 ile ölçüldü; `libx264`, `aac` ve `ass` filtresi (libass) şart |
| Yazı tipi | fontconfig + altyazı stilinin istediği `Inter`. Yoksa libass başka yazı tipine düşer (görünüm değişir; doğrulanmadı) |
| numpy'li Python | `dub.py`, `bosluk_kisalt.py`, `ses_agiz_korelasyon.py`, `titreme_olc.py` numpy ister: hep ses ortamının Python'u ile çalıştır (`../tts-env/bin/python araclar/<araç>.py …`; denendi). `-I` yalnız `voxcpm_secmeli.py`, `xtts_secmeli.py` ve `asr_kontrol.py` komutlarında yazılır |
| RAM | 16 GB'ta ölçüldü. VoxCPM2 süreci tepe ≈ 9–12 GB (iki ölçüm: 8,8 ve 11,6 GB; CPU), Cycles render süreci ≈1,1 GB. XTTS belleği ölçülmedi. 16 GB altında VoxCPM2 ve 8 GB altında hiçbir adım doğrulanmadı; ses üretimi sürerken tam render çalıştırmak denenmedi |
| GPU | Şart değil: VoxCPM2 ve XTTS CPU'da çalıştı (`torch.cuda.is_available()` = False), Cycles CPU + OIDN, Workbench yazılım GL (llvmpipe) |

Disk (`du` ölçümü):

| Kalem | Boyut |
|---|---|
| `tts-env` | 6,9 GB (≈4 GB'ı PyPI `torch` tekerleğinin getirdiği CUDA kitaplıkları: `nvidia` 3,0 + `triton` 1,0; CPU'da kullanılmaz) |
| `bpy-env` | 0,9 GB |
| VoxCPM2 modeli | 5,0 GB |
| XTTS-v2 modeli (yalnız XTTS-v2 seçilirse) | 1,9 GB |
| Whisper small / medium | 0,5 GB / 1,5 GB |
| Bölüm başına | kareler 0,1–0,3 GB (988 JPEG ≈ 93 MB), mp4 ≈ 5 MB |

Toplam ≈ 15 GB (XTTS-v2 ile ≈ 17 GB); **en az 20 GB boş yer** iste. `uv` önbelleği (`~/.cache/uv`, ≈7 GB) ortamlarla aynı dosya sistemindeyse sabit bağlıdır, ek yer tutmaz (ölçüm: önbellek + iki ortam birlikte ≈7,3 GB). İndirme boyutları ölçülmedi.

## 2. Kurulum
Ortamlar proje kökünün YANINA kurulur (`../tts-env`, `../bpy-env`) ya da kullanıcının verdiği yola; depo içine kurma. Önce 3. bölümdeki denetimi çalıştır, yalnız EKSİK çıkanı kur. Kurulum ve indirme uzun sürer: başlamadan önce tek cümleyle haber ver, çıktıyı log dosyasına yönlendir.

```bash
# Ses ortamı (Python 3.12) — hepsi PyPI'dan
uv venv -p 3.12 ../tts-env
uv pip install -p ../tts-env "voxcpm==2.0.3" "coqui-tts[codec]==0.28.0" "torch==2.15.0" "torchaudio==2.11.1" "six==1.17.0" "transformers==4.57.6" "faster-whisper==1.2.1"

# Blender ortamı (Python 3.11) — PyPI'dan
uv venv -p 3.11 ../bpy-env
uv pip install -p ../bpy-env "bpy==5.0.1" "numpy==1.26.4"

# Sistem paketleri (Debian/Ubuntu; root değilsen sudo)
apt-get update && apt-get install -y libegl1 libegl-mesa0 libgbm1     # Workbench/Eevee başsız çizim için şart
apt-get install -y ffmpeg fonts-inter                                    # yoksa
```
- Tek ortam iki ses motorunu da taşır: `voxcpm` (VoxCPM2, varsayılan) ve `coqui-tts` (XTTS-v2, isteğe bağlı). Bu sürüm kümesiyle ikisi de aynı ortamda çalıştı (test). `voxcpm` kullanılmayan bağımlılıklar da getirir (gradio, modelscope, funasr, datasets).
- Eski kurulumu (yalnız coqui-tts) yükseltmek için: `uv pip install -p ../tts-env "voxcpm==2.0.3"` (test).
- `torch` ve `torchaudio` ayrıca yazılır: coqui-tts onları yalnız `cpu`/`cuda` eklerinde ister. `six` de ayrıca yazılır. `[codec]` eki `torchcodec`'i kurar.
- `transformers` 5'in altında kalmalı (XTTS için); sürüm sabitlemeden kuracaksan `"transformers>=4.57,<5"` yaz. VoxCPM2 4.57.6 ile de 5.27.1 ile de çalıştı; 4.57.6'da basılan `The tokenizer class you load from this checkpoint is not the same type…` uyarısı zararsızdır (test: iki sürüm aynı belirteçleri üretti).
- Kurulu öteki sürümler (bu komutla sıfırdan kurulumda): torchcodec 1.0.0, ctranslate2 4.9.3, av 19.1.0, huggingface-hub 0.36.2, soundfile 0.14.0, numpy 2.5.5 (ses) / 1.26.4 (Blender; `bpy` `numpy<2` ister). Yükseltilen eski kurulumda torchcodec 0.17.0, ctranslate2 4.9.1, av 19.0.2 kalır; iki küme de çalıştı (test).
- `uv` kurmak için (Debian/Ubuntu): `apt-get install -y pipx && pipx install uv` (test: Ubuntu 24.04, root; uv `~/.local/bin` altına kurulur). `pip install uv` sistem Python'unda PEP 668 yüzünden reddedilir.
- `uv` yoksa: `python3.12 -m venv ../tts-env && ../tts-env/bin/python -m pip install …` (doğrulanmadı). Sistemde 3.11 ya da 3.12 yoksa `uv` yönetilen Python indirmeye çalışır (github.com; doğrulanmadı, burada sistem Python'ları kullanıldı).
- apt paketleri kapsayıcı yeniden kurulunca kaybolur: her oturumun başında denetle.
- Ortam yolları varsayılandan farklıysa proje `CLAUDE.md`'sine yaz.

### İlk çalıştırmada inen modeller
| Model | Kaynak (Hugging Face) | Boyut | İndiren adım |
|---|---|---|---|
| VoxCPM2 | `openbmb/VoxCPM2` (`model.safetensors` 4,58 GB + `audiovae.pth` 0,38 GB) | 4,96 GB | ilk `araclar/voxcpm_secmeli.py` |
| XTTS-v2 (v2.0.3; yalnız XTTS-v2 seçilirse) | `tts-hub/XTTS-v2` (coqui-tts `TTS/.models.json` → `repo_id`) | 1,87 GB | ilk `araclar/xtts_secmeli.py` |
| Whisper small | `Systran/faster-whisper-small` | 0,48 GB | `araclar/voxcpm_secmeli.py`, `araclar/xtts_secmeli.py` (deneme seçimi) |
| Whisper medium | `Systran/faster-whisper-medium` | 1,53 GB | `araclar/asr_kontrol.py` (varsayılan `model=medium`) |

- Hepsi `~/.cache/huggingface/hub/models--<kurum>--<ad>/` altına iner (`HF_HOME` ya da `HF_HUB_CACHE` yeri değiştirir). `~/.local/share/tts/tts_models--multilingual--multi-dataset--xtts_v2/` klasörü boş kalır; model orada değildir.
- İndirme kendiliğinden olur; elle dosya çekme. Başlamadan önce tek cümleyle haber ver (VoxCPM2 + iki Whisper ≈ 7,0 GB; XTTS-v2 seçilirse + 1,9 GB).
- VoxCPM2 gürültü gidericisiz yüklenir (`load_denoiser=False`); araç ModelScope'tan bir şey indirmez (test).
- Hugging Face girişsiz büyük indirmede `Your IP address has downloaded a large amount without being logged in…` uyarısı basabilir (test: uyarıya karşın indirme tamamlandı). İndirme yavaşlatılır ya da engellenirse kullanıcıya bildir ve dur; jeton isteme, dolanma.
- `COQUI_TOS_AGREED=1` **yalnız kullanıcı CPML'i (ticari olmayan kullanım) açıkça kabul ettikten sonra** verilir. Değişken yoksa coqui-tts etkileşimli onay sorar; `xtts_secmeli.py` "COQUI_TOS_AGREED=1 gerekli" deyip çıkar.

## 3. Ortam hazır mı
```bash
bash araclar/ortam_denetle.sh [tts-env yolu=../tts-env] [bpy-env yolu=../bpy-env]
```
- Hiçbir şey kurmaz, indirmez, değiştirmez; ≈6 sn sürer. Çıkış kodu: 0 = EKSİK yok, 1 = en az bir EKSİK.
- Her satır `TAMAM`, `EKSİK` (altında `kur:` komutu ya da `not:`), `UYARI` ya da `BİLGİ` ile başlar. Yalnız EKSİK satırlarının komutlarını çalıştır, sonra yeniden denetle.
- Yeni oturumda ve yeni kapsayıcıda ilk iş olarak çalıştır.

| Bölüm | Denetlenen |
|---|---|
| Araçlar | `uv`; `ffmpeg` + `ffprobe`; `libx264`, `aac`, `ass` filtresi; ffmpeg derleme lisansı; altyazı yazı tipi; sistem `python3` + numpy |
| Ses ortamı | Python sürümü; gerçek `import` ile torch, torchaudio, six, transformers (4.57 ≤ sürüm < 5), `voxcpm`, soundfile, `TTS.api`, faster_whisper, numpy |
| Blender ortamı | `libegl1 libegl-mesa0 libgbm1`; Python 3.11; `bpy`'nin sistem kitaplıkları (`ldd`); `bpy` sürümü; numpy; Cycles eklentisi + OIDN; Workbench ve Cycles ile birer 64x64 deneme karesi (geçici klasöre çizilir, silinir) |
| Modeller | VoxCPM2, Whisper small, Whisper medium önbellekte ve tam mı (yoksa EKSİK); XTTS-v2 yoksa yalnız BİLGİ (isteğe bağlı motor) |
| Donanım | sistem ve glibc, çekirdek sayısı, RAM (14 GiB altında VoxCPM2 uyarısı), boş disk (eksiklerin gerektirdiği kadar var mı), GPU |

## 4. Lisanslar
| Araç / model | Lisans (kaynak) | Ticari kullanım | Not |
|---|---|---|---|
| Blender `bpy` 5.0.1 | GPL-3.0 (paket METADATA) | Evet | Blender'a göre üretilen görüntü GPL kapsamında değildir (yerel dosyadan doğrulanmadı) |
| Cycles | Apache-2.0 (`bpy` içindeki `cycles/license/readme.txt`) | Evet | |
| OIDN 2.3.3 | Apache-2.0 (üst kaynak; pakette lisans dosyası yok, doğrulanmadı) | Evet | `bpy` ile gelir |
| voxcpm 2.0.3 (kod) | Apache-2.0 (METADATA) | Evet | Bağımlılıkları: soundfile BSD-3, modelscope / gradio / datasets / wetext Apache-2.0, funasr MIT (METADATA) |
| **VoxCPM2 (model; varsayılan ses motoru)** | **Apache-2.0** (model kartı: "free for commercial use") | **Evet** | Model kartı yapay zekâ ürünü içeriğin açıkça etiketlenmesini ister; kişi taklidi, dolandırıcılık ve yanıltıcı içerik yasak |
| coqui-tts 0.28.0 (kod) | MPL-2.0 (METADATA) | Evet | Model lisansı ayrıdır |
| **XTTS-v2 (model; isteğe bağlı ses motoru)** | **CPML 1.0.0** (önbellekteki `LICENSE.txt`) | **Hayır** | Model ve ÇIKTILARI yalnız ticari olmayan amaçla; doğrudan ya da dolaylı ödeme alınamaz |
| faster-whisper 1.2.1, ctranslate2 4.9.1 (kod) | MIT (METADATA) | Evet | |
| Whisper small / medium (Systran dönüşümü) | MIT (model kartına göre; önbellekte lisans dosyası yok, doğrulanmadı) | Evet | Yalnız denetimde kullanılır; çıktıya girmez |
| torch 2.15.0, torchaudio 2.11.1 | BSD-3-Clause ağırlıklı, izin verici bileşik lisans (METADATA) | Evet | |
| `nvidia-*` CUDA kitaplıkları (15 paket; `torch` PyPI tekerleğiyle gelir) | NVIDIA özel lisansı (METADATA: 14'ünde `LicenseRef-NVIDIA-Proprietary`, birinde `NVIDIA Proprietary Software`) | Koşulları doğrulanmadı | Ücretsiz ama açık kaynak DEĞİL; CPU'da kullanılmaz, çıktıya girmez; lisans metni: `<tts-env>/lib/python3.12/site-packages/nvidia_*.dist-info/licenses/License.txt` (15 paketin 14'ünde var) |
| transformers 4.57.6 | Apache-2.0 (METADATA) | Evet | |
| ffmpeg 6.1.1 (Ubuntu paketi) | GPL v2+ (`--enable-gpl`; `ffmpeg -L`) | Evet (araç olarak) | Derlemeye göre LGPL ya da GPL; `--enable-nonfree` derleme yeniden dağıtılamaz |
| Inter yazı tipi (`fonts-inter`) | SIL OFL 1.1 ve Apache-2.0 (paketin `copyright` dosyası) | Evet | Altyazıyla videoya gömülür; OFL yazı tipiyle üretilen belgeyi kısıtlamaz |
| espeak-ng (yalnız kullanıcı taslak ses isterse) | GPL-3.0 (bildirilen; kurulu değil, doğrulanmadı) | Doğrulanırsa evet (araç olarak) | Standart akışta yok |
| Sahne betikleri (`import bpy`) | Betik başkasına DAĞITILIRSA GPL uyumlu lisans ister (bildirilen: Blender'ın lisans açıklaması; yerelde doğrulanamadı) | — | Üretilen video bundan etkilenmez; bu skill'in örnek motorları ve araçları GPL-3.0-or-later ile gelir (`LICENSE`): onlardan türetilen motor ya da araç paylaşılırsa GPL-3.0 (ya da sonrası) ile paylaşılır; "GPL uyumlu lisans" seçeneği yalnız sıfırdan yazılmış bpy betikleri içindir |

- "Ücretsiz" ile "açık kaynak" aynı şey değil: XTTS-v2 modeli ve `nvidia-*` paketleri ücretsizdir ama açık kaynak değildir. Tabloda olmayan bir araç kuracaksan önce lisansına bak.
- **Ticari** = doğrudan ya da dolaylı gelir: reklam, satış, müşteri ya da şirket işi, sponsorlu içerik, para kazanan kanal. Bunlar XTTS sesiyle yapılamaz.
- **Çıktı videonun ses notu (VoxCPM2):** rapora ve teslim mesajına şu satırı aynen yaz; kullanıcıya videoyu paylaşırken açıklamaya eklemesini öner (model kartı yapay zekâ ürünü sesin etiketlenmesini ister):
  `Ses: VoxCPM2 (OpenBMB) · Apache-2.0 · yapay zekâ ile üretilmiş ses`
- **Çıktı videonun lisans notu (XTTS-v2):** CPML, çıktıyı alan herkese koşulların ya da bağlantısının iletilmesini ister. XTTS-v2 sesi içeren videonun raporuna ve teslim mesajına şu satırı aynen yaz; kullanıcıya videoyu paylaşırken açıklamaya eklemesini söyle:
  `Ses: Coqui XTTS-v2 · Coqui Public Model License 1.0.0 (yalnızca ticari olmayan kullanım) · https://tts-hub.github.io/cpml/LICENSE.txt`
- Ticari iş: VoxCPM2 (Apache-2.0) ya da kullanıcının kendi kayıtları. XTTS-v2 kullanma.
- Gerçek bir kişinin sesi, o kişinin açık izni olmadan klonlanmaz (lisanstan bağımsız kural). VoxCPM2'de karakter sesi metin tarifinden üretilir (gerçek kişi kaydı gerekmez; tarifte gerçek ya da ünlü kişi adı yazılmaz). İki araç da referans kaydıyla yalnız `KLON_IZNI=1` verilince çalışır; sorulacak soru `referans/ses.md` 1. bölümde.

## 5. Ağ
| Ne için | Adresler |
|---|---|
| Python paketleri | `pypi.org`, `files.pythonhosted.org` |
| Modeller (Hugging Face) | `huggingface.co`, `cdn-lfs.huggingface.co`, `cdn-lfs-us-1.huggingface.co`, `cas-bridge.xethub.hf.co`, `cas-server.xethub.hf.co`, `transfer.xethub.hf.co`, `us.aws.cdn.hf.co`, `cdn.hf.co` |
| apt (Ubuntu) | `archive.ubuntu.com`, `security.ubuntu.com` |
| Gerekmez | `download.pytorch.org` (erişilemedi; `torch` PyPI'dan sorunsuz kuruldu) |

- Kısıtlı ağlı bulut oturumunda Hugging Face adresleri ortamın izin listesine eklenmelidir; yukarıdaki sekiz adres kurulumda kullanılan adreslerdir (tek tek hangisinin kullanıldığı doğrulanmadı).
- **Engel kuralı:** bir indirme ya da adres engellenirse hangi adresin engellendiğini kullanıcıya bildir ve dur. Ayna, vekil, başka kaynak, doğrulamayı kapatma gibi dolanma yolları deneme.
- Modeller önbellekteyken üretim yeniden indirme yapmaz (önbellek dosyaları ilk indirmeden beri değişmedi). Tamamen çevrimdışı çalışma denenmedi.

## 6. Sorun → çözüm
| Belirti | Neden | Çözüm |
|---|---|---|
| Kurulum `download.pytorch.org`'a gidiyor | Komuta `--index-url` ya da `--extra-index-url` eklenmiş | Standart komut yalnız PyPI kullanır (2. bölüm); o seçeneği ekleme. Adres engellendiyse kullanıcıya bildir ve dur; onaylarsa standart komutla sürdür |
| coqui-tts kurulu ama `No module named 'six'` ya da `torch` yok | Zorunlu bağımlılık olarak gelmiyorlar | `uv pip install -p ../tts-env six torch torchaudio` |
| XTTS üretirken `'NoneType' object has no attribute 'get_seq_length'` | `transformers` 5.x | `uv pip install -p ../tts-env "transformers>=4.57,<5"` |
| faster-whisper'a dosya yolu verince `metadata_errors` içeren `TypeError` | `av` ile dosya çözme uyumsuzluğu | Sesi ffmpeg ile `-ac 1 -ar 16000 -f f32le` çöz, `numpy.float32` dizisini `transcribe()`'a ver (araçlar böyle yapar) |
| Workbench/Eevee render başsız makinede açılmıyor | EGL kitaplıkları yok | `apt-get install -y libegl1 libegl-mesa0 libgbm1`; kapsayıcı yenilenince yeniden |
| `E: Unable to locate package libegl1` | Paket dizini boş | Önce `apt-get update` |
| Her karede `EGL Error (0x3009): EGL_BAD_MATCH` | Yazılım GL uyarısı | Zararsız; kare kaydedilir |
| Cycles'ta `WARNING CUEW initialization failed` | CUDA yok | Zararsız; CPU'da sürer |
| Eevee çok yavaş, sekme ışığı yok | GPU'suz makinede llvmpipe ile çizer (proje ölçümü: 91 sn/kare; Cycles 21 sn/kare) | 3D'de Cycles CPU + OIDN kullan; Workbench yalnız 2D |
| `import bpy` → `lib….so: cannot open shared object file` | X11/GL sistem kitaplıkları eksik (`ldd`: libX11, libXrender, libXfixes, libXi, libxkbcommon, libSM, libICE, libGL, libXext) | `apt-get install -y libx11-6 libxrender1 libxfixes3 libxi6 libxkbcommon0 libsm6 libice6 libgl1 libxext6` (burada kuruluydu; eksik durumda doğrulanmadı) |
| `bpy` kurulmuyor: uygun tekerlek yok | Ortam Python 3.11 değil | `uv venv -p 3.11 ../bpy-env` |
| Hugging Face indirmesi 403 ya da bağlantı hatası | Adres izin listesinde yok | Adresi kullanıcıya bildir ve dur (5. bölüm) |
| `voxcpm_secmeli.py`: `… VoxCPM2 için geçerli değil (XTTS-v2 hazır ses adı olabilir)` | `sesler.json` XTTS biçiminde (karakter → hazır ses adı) | VoxCPM2 biçimi: `{"karakter": {"tarif": "…"}}` (`referans/ses.md` §2) |
| VoxCPM2 yüklenirken süreç öldürülüyor (`Killed`) ya da makine donuyor | Bellek yetmiyor (tepe ≈ 9–12 GB) | Öteki ağır işleri durdur; yetmiyorsa XTTS-v2 (kullanıcı isterse, CPML) ya da kullanıcının kendi kaydı |
| XTTS modeli `~/.local/share/tts/…` altında yok | Model Hugging Face önbelleğinde durur | `~/.cache/huggingface/hub/models--tts-hub--XTTS-v2` altına bak ya da denetim betiğini çalıştır |
| XTTS çalışmıyor: lisans sorusu ya da "COQUI_TOS_AGREED=1 gerekli" | CPML onayı verilmemiş | Kullanıcıya sor; kabul ederse komutun başına `COQUI_TOS_AGREED=1` |
| Arka plan render'ı 30 dk ya da 2 saat sonra kesildi | Arka plan işi süre sınırı | Aynı `frames` komutunu yeniden çalıştır: var olan kareler atlanır. Önce çıktı klasöründeki `tmp_*` dosyalarını sil |
| `uv pip check` uyumsuzluk bildiriyor (`kernels` ↔ huggingface-hub; `bpy` "different platform") | Yükseltilen eski ses ortamında ve Blender ortamında beklenen uyarılar (sıfırdan kurulan ses ortamında uyumsuzluk çıkmadı; test) | Yok say; VoxCPM2, XTTS, Whisper ve `bpy` bu hâlde çalışıyor |
| Disk doldu | `tts-env` 6,9 GB + modeller 7,0 GB (XTTS-v2 ile 8,9 GB) | Eski `kareler/` klasörlerini sil; `HF_HOME` ile önbelleği geniş diske al (doğrulanmadı) |

## 7. Süre beklentisi (GPU yok, 4 çekirdek, 720x1280, 30 fps)
| Adım | Hız | 30 sn'lik bölüm (≈900–1000 kare, 9–10 replik) |
|---|---|---|
| Ortam denetimi | ≈6 sn | — |
| VoxCPM2 seslendirme | 1 sn ses ≈ 5–6,5 sn üretim (4 çekirdek); model yükleme ≈ 25–40 sn (ilk yüklemede 193 sn ölçüldü) | (test) 3 karakter sesi + 9 replik, 3 denemeyle: üretim 590 sn, toplam ≈ 11 dk + onarım turları |
| XTTS seslendirme (isteğe bağlı motor) | deneme başına ≈8–13 sn (3–6 sn'lik replik; üretim + Whisper small dinleme; deneme dosyalarının zaman damgalarından) | 3 denemeyle ≈4–7 dk + model yükleme ve onarım turları (6 deneme). Deneme üretiminde 3 replik / 7 deneme, yükleme dahil 185 sn (makine başka render'la doluyken) |
| Whisper medium denetimi | 3 replik 32–35 sn, yükleme dahil (deneme üretimi, makine doluyken) | 9–10 replik ölçülmedi |
| 2D Grease Pencil, ışıksız (`isik=0`) | tek süreç ≈1,1–1,4 sn/kare; iki paralel süreçte süreç başına ≈2,4 | ≈20–23 dk |
| 2D Grease Pencil, ışıklı (`isik=1`, standart) | tek süreç ≈2,2–2,5 sn/kare; iki paralel süreçte süreç başına 4,2–4,5 | ≈36–40 dk |
| 3D Cycles, Hızlı (`samples=4`) | ≈10–15 sn/kare, tek süreç dört çekirdeği doldurur | ≈2,5–4 saat |
| 3D Cycles, Standart (8 örnek + OIDN) | ≈19–28 sn/kare | ≈5–8 saat |
| 3D Cycles, Yüksek (`samples=16 dnq=HIGH dnp=ACCURATE`) | ≈35–52 sn/kare | ≈9–14,5 saat |
| Kurgu (ffmpeg) | ölçülmedi | — |

- 2D ve 3D hızları proje ölçümüdür (`referans/grease_pencil.md`, `referans/blender_3d.md`). Ölçüm: 171 kare / 40 dk ≈ 14 sn/kare ortalama, hacimli çekimlerde ≈22 sn/kare.
- Toplam: 2D bölüm ≈ 1 saat, 3D bölüm kaliteye göre ≈ 3–14 saat (ses + test kareleri + tam render; 3D seçenekleri `referans/blender_3d.md` §5). Tam render'dan önce kullanıcıya süreyi söyle.
- Daha az çekirdekte süre uzar (ölçülmedi). 3D render sürerken aynı makinede başka ağır iş çalıştırma.
- İlk kurulumun süresi ağ hızına bağlıdır (ölçülmedi); kurulu boyut ≈ 8 GB paket + ≈ 7 GB model.
