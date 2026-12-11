# Gerçekçi 3D referansı — Blender bpy 5.0, Cycles CPU + OIDN

Örnek motor: `ornek/3d_gercekci/sahne3d_gercekci.py` (skill köküne göre; tek dosya, 3119 satır). "Pırıl — Loş Dediysek" bölümünü çizer; yanındaki `timeline.json`, `retime.json`, `yonetmen_notlari.md` aynı bölümün girdileridir. Yeni projede dosya kopyalanır, altyapı korunur, içerik bölümleri yeniden yazılır.
Komutlar motoru, `ffmpeg`'i ve skill'in `araclar/` betiklerini (`render_devam.sh`, `kontak.sh`, `titreme_olc.py`, `dogrula.sh`) kullanır; hepsi bu motorla denendi (düşük ayarlı kısa render'lar + örnek bölümün 720x1280 kareleri).
Satır numaraları o dosyaya göredir. "Ölçüm" denen sayılar çalıştırılarak alındı (makine o sırada başka bir render'la paylaşılıyordu); "doğrulanmadı" yazanlar teyit edilmedi; gerisi koddan okundu. Motor bpy 5.0.1'de çalıştırıldı.

## 1. Motor ne yapar
- `timeline.json` (+ isteğe bağlı `retime.json`) okur, sahneyi her çalıştırmada koddan kurar (≈1,5 sn; 154 nesne, 88 malzeme, 21 ışık) ve istenen kareleri JPEG yazar. Kendi sahnesi için `.blend`, görüntü dokusu, indirme gerekmez; `girdi/` altına model konursa içe aktarır (§4).
- Standart: Cycles CPU, 8 örnek + adaptif örnekleme, OIDN, sabit tohum, AgX; kompozitte bloom + vinyet + film tanesi.
- Görünüm: stilize-gerçekçi prosedürel karakterler (SSS cilt, kumaş), PBR mekân, fiziksel ışıklar (tavan alan ışığı, abajur, pencere, emissive yüzeyler, hacimsel huzme), yakın planda alan derinliği.
- Animasyon zamanın fonksiyonudur: aynı t → aynı kare. Kare, kendinden önce hangi karenin çizildiğine bağlı değildir (`render_frame` `apply(t)`'yi iki kez çağırır; ölçüm §6): kareler herhangi bir sırayla, parça parça ve kaldığı yerden üretilir.
- Hız (GPU yok, 4 çekirdek, 720x1280, 8 örnek; ölçüm): hacimsiz geniş çekim ort. 12,3 sn/kare (107 kare, 11,8–14,3); hacimli çekimlerde çekim ortalaması 18,5–22,7 sn; ilk 571 karenin ortalaması 19,1 sn.
- `retime.json` (`araclar/dub.py` çıktısı): `shots[i] = {n0, na, nb, n1}` (çekim başı, konuşma başı/sonu, çekim sonu; sn), `mouth["i"]` = konuşma başından itibaren kare başına ağız açıklığı (0–1), `nframes`.

## 2. Komutlar ve seçenekler
Proje kökünden çalıştır. `<bpy-env>` = Python 3.11 + `bpy` 5.0.x + `numpy` kurulu sanal ortam (ör. proje kökünün yanında `bpy-env/`; SKILL.md'deki `$BPY` = `<bpy-env>/bin/python`). Betik adı aşağıda `sahne/sahne3d.py` (kopyaladığın ad).

```bash
P="<bpy-env>/bin/python sahne/sahne3d.py --"
$P still 2.0,8.5 kareler/test        # t_002.00.jpg, t_008.50.jpg  (t = gerçek video saniyesi; retime varsa dublajlı zaman)
$P shots kareler/kontak              # çekim başına 1 kare: s01_<KAMERA>.jpg ...  (frac=0.55 → çekimin %55'i)
$P frames 0 449 kareler/full_<ad>    # f_00000.jpg ...  (0-indeksli, uçlar dahil, t = kare/30)
$P prof 2.0 kareler/test             # aynı kare 3 kez (prof.jpg); kare başı süre için 2.–3. tura bak
```
- Seçenekler `anahtar=değer`, sırası serbest. Bilinmeyen anahtar yalnızca `bilinmeyen seçenek:` yazdırır ve sürer (yazım hatasını günlükte ara). Tam sayı tipli seçeneğe ondalık verme (`samples=8.0` hata verir). Yollar çalışma dizinine göredir.
- Kare başına günlük satırı: `R <etiket> t=<video sn> (t0=<çizelge sn>) apply ..s render ..s | <ışık durumları> ev .. vol ..`; sonda `DONE <sn>`.
- `frames`: var olan kare (>1000 bayt) atlanır; kare önce `tmp_%05d.jpg` yazılır, sonra adlandırılır; `b` toplamı aşarsa kırpılır (toplam = retime `nframes`; retime yoksa timeline bitişi × 30). Çıktı hep JPEG'dir: başka `fmt` verilirse `UYARI: frames kipinde fmt=PNG yok sayıldı -> JPEG` basıp sürer (araçlar `f_%05d.jpg` bekler).
- `retime` dosyası yoksa ya da çekim sayısı timeline ile uyuşmuyorsa `UYARI:` basıp timeline sürelerine ve hece tahminli ağıza döner. Tam render'dan önce günlükte `UYARI` ara.

| Seçenek | Varsayılan | Etki | Etkilediği |
|---|---|---|---|
| `retime` | (yok) | çekim süreleri sese esner, ağız `mouth` dizisinden | — |
| `timeline` | betiğin yanındaki `timeline.json` | çekim listesi | — |
| `w` `h` | 720 1280 | çözünürlük | kalite + süre |
| `samples` | 8 | Cycles örnek üst sınırı; adaptif alt sınır `max(4, samples//4)` | kalite + süre |
| `adapt` | 0.03 | adaptif gürültü eşiği (küçük = temiz, yavaş) | kalite + süre |
| `bounces` | 3 | diffuse=b, glossy=max(1,b−1), transmission=b+2, toplam=b+2 | kalite + süre |
| `clampi` | 6.0 | dolaylı ışık clamp'i (parlak nokta bastırır) | kalite |
| `denoise` | 1 | OIDN aç/kapa | kalite |
| `dnq` `dnp` | BALANCED FAST | OIDN kalitesi (HIGH·BALANCED·FAST), ön filtre (NONE·FAST·ACCURATE) | kalite + süre |
| `sub` | 2 | subdivision render seviyesi üst sınırı | kalite + süre |
| `sssm` | BURLEY | cilt SSS yöntemi (BURLEY·RANDOM_WALK·RANDOM_WALK_SKIN) | kalite + süre |
| `vol` | 1 | hacimsel huzme (yalnız ışık durumu yoğunluk verdiğinde çizilir) | kalite + süre |
| `volstep` | 1.0 | hacim adım oranı (büyük = hızlı, kaba) | kalite + süre |
| `dof` | 1 | alan derinliği | kalite |
| `bloom` `vig` | 1 1 | kompozit bloom, vinyet | kalite |
| `grain` | 0.006 | film tanesi genliği; 0 = kapalı | kalite |
| `exp` | 0.0 | tüm karelere pozlama (EV) kaydırması | kalite |
| `persist` | 1 | Cycles persistent data | süre |
| `engine` | CYCLES | `BLENDER_EEVEE` yalnız karşılaştırma içindir (`ee_samples=16`); `BLENDER_WORKBENCH` için §9 | — |
| `q` `fmt` | 92 JPEG | JPEG kalitesi; `fmt=PNG` (küçük harf de olur) yalnız still/shots/prof için; JPEG/PNG dışı değer `UYARI: fmt=TIFF desteklenmiyor -> JPEG` basıp JPEG yazar; `frames` hep JPEG | — |
| `ext` | (boş) | still/shots/prof dosya adına ek (`ext=_a` → `t_002.00_a.jpg`) | — |
| `frac` | 0.55 | `shots`: çekim içi konum (0–1) | — |
| `dbg` | (boş) | karakter adı (örnekte `can`, `nadide`): önden yüz portresi, düz ışık, DOF kapalı | — |

Varsayılan dışında yalnız `retime`, `w`, `h`, `samples`, `adapt`, `dnq`, `dnp`, `bounces`, `volstep`, `fmt`, `ext`, `frac`, `engine=BLENDER_WORKBENCH` denendi (`dnq=HIGH`, `dnp=ACCURATE`, `bounces=2`, `volstep=2`: §5 kalite ölçümü, uyarı çıkmadı); öbür değerler koddan ve bpy enum listesinden okundu.
Çözünürlük 720x1280 değilse üç yere yazılır: motor komutlarının sonuna `w=<G> h=<Y>`, `dub.py` son argümanı, `dogrula.sh` 3. argümanı.

## 3. Mimari haritası
| Satır | Bölüm | İçerik | Karar |
|---|---|---|---|
| 1–23 | Başlık | `HERE`, `ROOT`, `FPS=30`, `OPT` | koru |
| 25–122 | Zaman | `load_timeline`, `shot_index`, `warp` (video zamanı → özgün çizelge), `sstep`/`isstep`/`win`/`track`/`wob` | koru |
| 124–185 | Konuşma | hece tahminli ağız `speech_open`; çekim içi an `T(i,f)`, konuşma içi `SP(i,f)`, kelime anı `WT(i,'kelime',f)` | koru |
| 188–333 | Renk, düğüm | `hexrgb` (sRGB→doğrusal), `mixc`, `kelvin`; `NB` düğüm kurucu | koru |
| 336–737 | Malzemeler | `mat_simple`, `mat_skin` (SSS), `mat_eye`, `mat_hair`, kumaş (`mat_knit/cotton/denim/dots/velvet/curtain`), `mat_wood`, `mat_wall`, `mat_metal_brushed`, `mat_lens` (cam), `mat_emit`/`mat_shade` (emissive), `mat_volume` ve sahneye özel birkaç desen | koru; yenisini aynı kalıpla ekle |
| 739–1045 | Mesh | `_finish`, `add_sub`, `empty`, `rbox`, `blob`, `ico`, `lathe`, `torus`, `catmull`, `Tube`/`tube_static`, `merge`, `frame_quat` | koru |
| 1048–1069 | Yerleşim | oda ölçüleri, karakter/nesne konum ve yönleri; `LIGHTS`, `S` kayıtları | yeniden yaz |
| 1072–1147 | `girdi_kutu`, `import_girdi` | `girdi/` modellerini içe aktarır, sınır kutusunu ölçer (§4) | koru; yerleştirmeyi `build()`'e yaz |
| 1150–1441 | Mekân + ışık donanımı | `build_room`, `build_ceiling_lamp`, `build_furniture` (koltuk, masa, abajur + ışıkları), `build_window_light` (+ dünya dolgusu), `build_volume` | yeniden yaz (desen aynı) |
| 1444–1870 | `Person` | kök > omurga > göğüs > baş; baş (`head_fn`), göz küresi + üst/alt kapak + kirpik, kaş, şekil anahtarlı ağız (`open/smile/round/frown`); `aim`, `pose`; IK kol tüpü (`ik`, `set_arm`), 3 el (`relax/open/grip`) | koru |
| 1873–2112 | Karakter görünümleri | `CAN_P`/`NAD_P` ölçü-renk sözlükleri; `build_can`, `build_nadide` (saç, giysi, bacak, aksesuar, el nesneleri) | yeniden yaz |
| 2115–2310 | İnsan olmayan karakter | `build_piril`: lathe gövde, emissive ekran yüzü (şekiller `hide_render` ile değişir), kendi ışıkları | yeniden yaz ya da sil |
| 2313–2435 | Işık durumu | `light_state(t)` → 0–1 durumlar + `ev` + `vol`; `apply_lights` → watt, renk, emissive, hacim, pozlama | yeniden yaz (iki aşamalı desen aynı) |
| 2438–2745 | Animasyon | `blink_val`; `apply(tr)`: bakış, ifade, IK kollar, nesneler; `apply_piril` | yeniden yaz |
| 2748–2826 | Kamera | `camera_pose` (çekim adı → konum, hedef, lens, f, netlik, el kamerası `wob`); `apply_camera` (DOF) | tabloyu yeniden yaz; mekanizmayı koru |
| 2829–2975 | Render | `setup_render` (Cycles/OIDN/renk), `setup_comp` (bloom, vinyet, tane) | koru |
| 2978–3019 | `build()` | fabrika ayarı, Cycles eklentisi, dünya, `import_girdi`, kurucu çağrıları, kamera | çağrı listesini güncelle |
| 3022–3119 | Kipler | `render_frame` (`apply` iki kez + render), `main` (seçenekler, `fmt` denetimi, kipler) | koru |

Kurallar (altyapının varsaydıkları):
- Birim metre, +Z yukarı; kamera −Y'den +Y'ye bakar. Karakter yereli: +Y ön, +X sağ; `sx=+1` sağ kol/göz, `−1` sol.
- Kayıtlar: `LIGHTS[ad]` ışık nesneleri, `NODES[ad]` animasyonlu düğümler (`mat_emit` adıyla), `S[ad]` karakter/kamera/nesne, `REG` birleştirilecek sabit mesh'ler.
- Sabit parçalar `mark = len(REG)` … `merge('ad', REG[mark:])` ile tek mesh'e pişirilir. Her karede değişenler (şekil anahtarlı ağız, `Tube` kol, `hide_render` ile değişen parçalar, içinde ışık olan emissive mesh'ler) `REG.remove(ob)` ile dışarıda tutulur.
- Pozlar özgün çizelge zamanında (`t`) yazılır; `warp` ses süresine esnetir. Jesti kelimeye bağla: `WT(i, 'kelime')`. Kelime replikte yoksa hata vermez, konuşma başına düşer.
- `pose()` parametreleri: `lean twist side hyaw hpitch hroll gx gz mouth smile rnd frown blink blinkL blinkR squint wide browL browR browin breath chest_lean`.

## 4. Yeni projeye uyarlama
1. Kopyala: `cp <skill kökü>/ornek/3d_gercekci/sahne3d_gercekci.py sahne/sahne3d.py`. Betik proje kökünün doğrudan alt klasöründe durmalı (`ROOT` = betiğin üst klasörü). Önce örneği yerinde çalıştırıp ortamı doğrula (§9).
2. Adlar: timeline'daki konuşan adları kodda sabittir. `apply()` içindeki `talk`/`env` sözlüklerini, `blink_val` tohum sözlüğünü ve `dbg` dalını kendi adlarınla değiştir (eksik ad → `KeyError`).
3. Çekim indeksleri: `light_state`, `apply`, `apply_piril` içindeki `T(n,..)`, `WT(n,..)`, `(i == n)` örneğin 10 çekimine göredir; daha az çekimde `IndexError` verir. Bu üç işlevi önce boşalt, sonra kendi çekimlerinle doldur.
4. Karakter: `CAN_P`'yi kopyala (ölçek, kalça/göğüs/boyun yükseklikleri, baş yarıçapı `R`, çene, burun, göz, kaş, ağız, cilt/iris/dudak rengi, omuz, kol boyları `L1`/`L2`). `build_<ad>()` yaz: `Person(ad, konum, yön, P)` + saç + gövde + bacak (sabit poz geometrisi) + `build_arms(kolMalzemesi)` + aksesuar. İnsan olmayan karakter için `build_piril` kalıbı.
5. Mekân: yerleşim sabitleri + `build_room`/`build_furniture`. Oda kapalı kutu olsun; kameranın arkasındaki duvar `visible_camera=False` (sekme ışığı oradan gelir).
6. Işık: her kaynak = fiziksel ışık + görünüyorsa emissive mesh (`visible_shadow=False`). `light_state(t)` yalnız 0–1 durum, `ev`, `vol` döndürsün; watt ve renk `apply_lights`'ta. Yönetmen notlarındaki çekim başına ışık özetini durumlara çevir.
7. Kamera: `camera_pose` içinde timeline'daki her kamera adına bir dal. Örnek değerler: geniş 40–42 mm f/8, ikili 50 mm f/4–5,6, yakın 85 mm f/2,4–2,8; çekim içi hafif yaklaşma `u` ile. Ad eşleşmezse hata vermeden genel geniş plana düşer.
8. Pozlar (`apply`): karakter başına bakış hedefi `track(...)` → `aim()` → `pose(...)` → `view_layer.update()` → `set_arm(sx, hedef, pole, fwd, dors, kind)` → ele bağlı nesneler. Jest pencereleri `win(t, a, b, yumuşama)`.
9. Kontak: düşük ayarla `shots` (§9) → tabakaya bak → düzelt; en çok 3 tur. Bak: karanlık çekimde yüz okunuyor mu (`ev`), el nesneye değiyor mu, kol gövdeye giriyor mu, netlik doğru yerde mi, ışık hikâyeyi anlatıyor mu.
10. Son denetim: tam ayarla 2–3 `still`; sabit bir çekimden 30 karelik `frames` (ayrı klasöre) → titreme ölçümü (§6) ve kare başı süre. Tam render'ı yönetici başlatır (§8).

`girdi/` modelleri (`import_girdi`; `build()` içinde mekândan önce çağrılır):
- Aranan yer: `ROOT/girdi/{karakterler,objeler,arkaplan}/` içindeki `.glb .gltf .fbx .obj .blend` dosyaları. Uzantıda büyük/küçük harf ayrılmaz (`KONI.OBJ`, `Kure.Blend` olur); dosyalar ada göre sıralı işlenir; alt klasörlere inilmez; başka uzantı (ör. `.stl`) yok sayılır. Kaynak dosyalar yerinde, yalnız okunarak içe aktarılır; kopya çıkarmak gerekmez (denemeden sonra md5 aynı). Model yoksa tek satır `girdi/: model yok -> tüm modeller prosedürel` basar ve tümüyle prosedürel sahne kurulur.
- Dosya başına tek günlük satırı: `girdi içe aktarıldı: objeler/kure.blend | 4 nesne (CAMERA 1, EMPTY 1, LIGHT 1, MESH 1) | sınır kutusu 0.220 x 0.220 x 0.220 m, merkez (0.75, 0.55, 0.11)`. Kutu dünya ekseninde, metre; yalnız render'a giren geometriyi sayar. Bozuk dosya `UYARI: girdi içe aktarılamadı: <anahtar> <hata>`, boş dosya `UYARI: girdi içe aktarıldı: … 0 nesne` basar; render sürer.
- Model sahneye OLDUĞU GİBİ girer: dosyadaki konum, ölçek, ışık ve kamera dahil (çekim kamerası motorunki kalır; gelen ışık sahnede kalır: ışık sayısı 21 → 22). Prosedürel karşılığı kendiliğinden kalkmaz.
- `.blend`: bütün nesneler ve koleksiyonlar eklenir, koleksiyon ağacı olduğu gibi sahneye bağlanır. Render'a kapalı (kamera simgesi, `hide_render`) koleksiyondaki ve alt koleksiyonlarındaki nesneler kareye girmez, sınır kutusuna sayılmaz; nesnenin kendi `hide_render`'ı da korunur (denendi: kapalı koleksiyondaki 2 m'lik küp, alt koleksiyonundaki küp, kapalı koleksiyonun örneği (instance) ve gizli nesne kareye girmedi; kutu 1,350 x 0,300 x 0,300 m çıktı). Sınır: yalnız görünüm katmanından çıkarılmış (onay kutusu kapalı, `exclude`) koleksiyon gizli sayılmaz, kareye girer (denendi): kaydetmeden önce sil ya da kamera simgesini kapat.
- Dosyadaki anahtar kare/iskelet animasyonu kod yazmadan oynar: Blender karesi = video karesi (iskeletli glb'de denendi). `retime` esnetmesi ve bu motorun poz sistemi (`pose`, IK, ağız) içe aktarılan modele uygulanmaz; hareketi sese eşlemek ya da aksiyon değiştirmek için kodu sen yazarsın (denenmedi).
- Nesneler `S['girdi']['<alt klasör>/<dosya adı>']` listesindedir; `girdi_kutu(liste)` → `(alt, üst)` köşe vektörleri. Yerleştirme kalıbı (dört biçimde, iskeletli glb'de ve koleksiyonlu `.blend`'de denendi; `boy=0.50` verilen 0,30 m'lik koni 0,333 x 0,333 x 0,500 m oldu, taban merkezi hedefe oturdu):
```python
def yerlestir(anahtar, konum, boy=None, yaw=0.0):       # taban merkezi -> konum (m); boy verilirse yükseklik ona ölçeklenir
    obs = [o for o in S['girdi'][anahtar] if o.type not in ('LIGHT', 'CAMERA')]
    for o in S['girdi'][anahtar]:
        if o.type in ('LIGHT', 'CAMERA'):
            bpy.data.objects.remove(o, do_unlink=True)   # dosyayla gelen ışık/kamera sahneyi bozmasın
    S['girdi'][anahtar] = obs
    lo, hi = girdi_kutu(obs)                             # render'a giren geometri yoksa None döner
    kok = empty('girdi_' + anahtar, loc=konum, rot=(0, 0, yaw))
    kok.scale = [boy / (hi.z - lo.z) if boy else 1.0] * 3
    taban = Matrix.Translation((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))
    for o in obs:
        if o.parent is None:
            o.parent, o.matrix_parent_inverse = kok, taban
    return kok
# build() içinde import_girdi() satırından hemen sonra:  yerlestir('objeler/kup.glb', (TABLE_C.x - 0.30, TABLE_C.y - 0.10, TABLE_TOP), boy=0.12)
```
- Modelin yerine geçtiği prosedürel nesneyi kuran satırları (ya da `build_*` çağrısını) çıkar. Dönen `kok` boş nesnesini `apply()` içinde hareket ettirmek denenmedi.

## 5. Render kalitesi ve süre
- Neden Cycles: aynı sahnede başsız Eevee (GPU yok → llvmpipe yazılım çizimi) 16 örnekle 91 sn/kare ve sekme ışığı yok; Cycles 8 örnek + OIDN 21 sn/kare (proje ölçümü). GPU'suz makinede Cycles hem hızlı hem fiziksel olarak doğru.

| Ayar (`setup_render`) | Değer |
|---|---|
| Örnekleme | 8 örnek, adaptif eşik 0,03, alt sınır 4 |
| Gürültü giderme | OIDN; girdi RGB + albedo + normal; ön filtre FAST; kalite BALANCED |
| Sekme | toplam 5, diffuse 3, glossy 2, transmission 5, hacim 0, saydam 12 |
| Clamp | dolaylı 6,0; doğrudan kapalı; `blur_glossy=1.0`; kostikler kapalı |
| Işık örnekleme | light tree açık, eşik 0,01 |
| Hacim | adım oranı 1,0, en çok 256 adım; hacim kutusu yoğunluk < 0,002 iken `hide_render` |
| Persistent data | açık (kareler arası sahne verisi saklanır) |
| Tohum | `seed=0`, `use_animated_seed=False` |
| Renk | AgX + "AgX - Medium High Contrast"; pozlama her karede `light_state`'in `ev` değeri |
| Diğer | hareket bulanıklığı kapalı, piksel filtresi 1,5, tüm çekirdekler |

- Hacim en pahalı öğedir: yoğunluğu yalnız huzme gereken çekimlerde sıfırdan büyük yap (örnekte disko ve fener).
- Kalite seçenekleri (kullanıcıya 3D'de tahmini süreyle sorulur; SKILL.md 1. bölüm):

| Seçenek | Ek motor ayarı | Örnek karelerde ort. sn/kare (Standart'a oran) | Tam render ortalaması kestirimi | 30 sn (≈ 900 kare) |
|---|---|---|---|---|
| Hızlı | `samples=4` | 14,4 (0,52) | ≈ 10–15 | ≈ 2,5–4 saat |
| Standart | — | 27,7 (1,00) | 18,8 (ölçüm, 977 kare) – 27,7 | ≈ 5–7 saat |
| Yüksek | `samples=16 dnq=HIGH dnp=ACCURATE` | 51,6 (1,86) | ≈ 35–52 | ≈ 9–13 saat |
| (Standart, 1080x1920) | `w=1080 h=1920` | 58,7 (2,12) | ≈ 40–59 | ≈ 10–15 saat |
| (denenip seçilmeyen) | `samples=4 bounces=2 volstep=2` | 13,5 (0,49) | — | Hızlı'dan yalnız %6 kısa |

  Ölçüm: örnek motor, 720x1280, bütün ışık durumlarından 10 `still` karesi (ilk kare sahne ısınması yüzünden ortalamaya katılmadı), aynı makinede art arda. Kestirim aralığının alt ucu, Standart'ın uzun tam render ortalamasının (18,8 sn/kare) orana göre ölçeklenmesidir; üst ucu bu ölçümün yapıldığı, daha yavaş makinedeki değerdir. Görünüm (karelere bakıldı): Hızlı telefonda Standart'tan zor ayrılır, karanlık düz yüzeylerde hafif leke; Yüksek'te ten ve geçişler daha temiz, hoparlör ızgarası gibi ince doku korunur (fark %100 büyütmede belirgin); 1080x1920 daha keskin ama tane daha görünür. Titreme (Hızlı, çekim 1, kare 0–29): ort %0,06, periyodik tepe yok (aynı karelerde Standart %0,05).
- Süre bütçesi (Standart, GPU'suz 4 çekirdek, 720x1280): ≈ 19–28 sn/kare; hacimli çekim daha uzun sürer. Seçilen seçeneğin sn/kare üst sınırını (tablo) aşarsan sırayla: hacmi kıs (`vol=0` ya da `volstep` büyüt) → `bounces=2` → `sub=1`. Yine aşıyorsa seçilen kaliteye (`samples`, `dnq`, `dnp`) ve çözünürlüğe dokunma; ölçülen süreyle yöneticiye bildir (kullanıcıya alt seçenek ya da 2D sorulur). Finalde çözünürlüğü düşürme.

## 6. Titremesizlik
- Cycles tohumu sabittir (`seed=0`, animasyonlu tohum kapalı): gürültü deseni kareden kareye yeniden zar atılmaz.
- Film tanesi bilerek kareden kareye değişir; genliği `grain · 2^(−pozlama)` ile dengelenir (tane pozlamadan önce eklendiği için karanlık, yüksek EV'li çekimde büyümesin).
- Işık ve renk `t`'nin sürekli fonksiyonu: `sstep` rampaları (aç/kapa bile ≥0,1 sn), sinüs vuruşu, dönen ışıkta açı = açısal hızın integrali (`isstep`). Sıçrama yalnız kesme anında olabilir.
- Rastgelelik sabit tohumlu (`random.Random(n)`, `random.seed(3)`): sahne içeriği her süreçte aynı kurulur (sıradan bağımsız sahne dökümü süreçler arasında birebir aynı). Kareler yine de bayt bayt aynı çıkmaz: birleştirilen 5 mesh'in köşe SIRASI süreçten sürece değişir; aynı karenin iki süreçteki farkı ort. |fark| 0,001–0,09 (0–255), PSNR 55–80 dB (düşük çözünürlükte ölçüm). Parça parça render dikiş bırakmıyor (ölçüm, 720x1280): süreç değişen dört kare çiftinde hareketsiz bölgenin ort. |fark|'ı komşu çiftlerle aynı (ör. 0,872 ↔ 0,859–0,871).
- Kare, kendinden önce çizilen kareye bağlı değildir (ölçüm, 180x320, 2 örnek): `still 7.0` ile `still 6.8,7.0` çıktısındaki t=7,0 kareleri ort. |fark| 0,009, en çok 2; `frames` ile gelinen aynı kare `still` karesiyle piksel piksel aynı. Sahne dökümünde (155 kayıt: nesne dünya matrisleri, ışık, düğüm değerleri; 7 kare) ilk çağrı, sıralı çağrı ve 300 kare ileriden dönüş arasında render'a giren hiçbir kayıt farklı değil. Bunu `render_frame` içindeki ikinci `apply(tr)` sağlar (kare başına ≈0,02 sn); tek çağrıyla aynı ölçüm 2,25 ve 50, dökümde 1–10 kayıt (el, kalem, ışık kaynakları; birkaç mm) farklıydı.
- Regresyon denetimi (motoru değiştirdin, görünüm aynı mı?): md5 karşılaştırma. Aynı kareyi iki sürümle üretip piksel farkına bak (ort. |fark| ≲ 0,15 = süreçler arası gürültü) ya da sıradan bağımsız sahne dökümünü karşılaştır (nesne adı, türü, dünya matrisi, köşe sayısı, sınırlar). 2 örnekli karede piksel farkı aşırı duyarlıdır: hacimli çekimde ışık kaynağının 1 mm kayması ort. 0,3–2,2 fark verir; kuşkuda döküme bak.
- Ölçüm aracı: ardışık karelerde gri |fark| > 25 (0–255) olan piksel yüzdesi + 3 karelik faz çözümlemesi; %20'yi aşan geçişi kesme sayıp istatistikten çıkarır (çekim içinde anlık ışık değişimi de öyle sayılır: örnekte tavan lambasının sönmesi %57); 1280 yükseklikte alt 150 px'i (alt kenar payı) ölçmez.
```bash
<tts-env>/bin/python araclar/titreme_olc.py kareler/test30 0 29                      # çıkış kodu 0 = "periyodik tepe yok", 1 = var
<tts-env>/bin/python araclar/titreme_olc.py kareler/test30 0 29 bolge=0,0,720,220    # yalnız hareketsiz bir bölge (x0,y0,x1,y1)
```
Örnek bölümün 720x1280, 8 örnekli, taneli (`grain=0.006`) karelerinde ölçüm; hepsinde çıkış kodu 0:

| Kareler | Çekim | ort. % | ortanca | en çok |
|---|---|---|---|---|
| 10–95 | geniş plan, sabit ışık, konuşan karakter | 0,09 | 0,06 | 0,43 |
| 108–133 | yakın plan, sabit loş ışık (disko öncesi) | 0,20 | — | 0,96 |
| 10–95, `bolge=0,0,720,220` | aynı çekimin hareketsiz üst bölgesi | 0,00 | — | — |
| 163–223 | yakın plan, disko ışığı açılırken | 1,27 | 0,81 | 5,71 |
| 224–327 | ikili plan, disko (dönen renkli ışık + hacim) | 4,48 | 4,65 | 12,62 |
| 328–423 · 424–518 · 519–556 | yakın planlar: disko · disko sönerken · karanlık | 1,80 · 2,64 · 3,92 | 0,84 · 1,23 · 2,86 | 10,96 · 10,64 · 12,44 |

Kabul: `periyodik tepe yok` (çıkış kodu 0). Sabit kameralı, sabit ışıklı çekimde ortalama < %1 (hareketsiz bölgede `bolge=` ile ≈ 0). Karakteri ya da ışığı hareketli çekimde %1–5 ortalama ve faz ortancaları arasında 0,5 puanı aşan fark olağandır; orada yalnız çıkış koduna bak. Faz ortancası farkı (≤ 0,5 puan) yalnız en az 60 geçişlik durağan aralıkta ölçüttür.
- Dayanak (ölçüm): sabit çekimde eşik taneyle birlikte tutuyor (30 karelik pencerelerde %0,05–0,15; `esik=8` ile bile %0,97). 30 karelik 26 pencerenin hiçbiri uyarı vermedi; hareketli 22 pencerenin 8'inde faz ortancaları farkı 0,5 puanı aştı ve hiçbiri titreme değildi. Araç böyle kısa aralıkta SONUÇ satırına `(kısa örnek: çekimin tamamını ya da bolge= ile durağan alanı ölç)` ekler; çıkış kodu yine 0'dır.

## 7. bpy 5.0 tuzakları
- Başsız çalışma: Blender arayüzü yok, `bpy` Python modülü. Betik argümanları `--` sonrasından okunur; `main()` dosya sonunda çağrılır.
- Temiz başlangıç `bpy.ops.wm.read_factory_settings(use_empty=True)`: sahnede dünya ve kamera yoktur, elle kurulur. Ardından `addon_utils.enable('cycles', default_set=True)` çağrılır.
- Zararsız çıktılar: `WARNING CUEW initialization failed` (CUDA yok; CPU'da sürer), `DeprecationWarning: 'World.use_nodes'`.
- EGL: Cycles CPU çalışmasında EGL uyarısı çıkmadı. Eevee/Workbench EGL ister (`libegl1 libegl-mesa0 libgbm1`); bu paketler olmadan Cycles'ın çalışıp çalışmadığı doğrulanmadı. Cihaz `scene.cycles.device = 'CPU'` olarak sabittir; GPU yolu kodda yok (doğrulanmadı). Eevee'nin motor adı `BLENDER_EEVEE`.
- Kompozitör: `scene.node_tree` ve `CompositorNodeComposite` yok. Yol: `ng = bpy.data.node_groups.new(ad, 'CompositorNodeTree')`; `scene.compositing_node_group = ng`; `ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')` + `NodeGroupOutput` düğümü. Glare ayarları giriş soketidir (`g.inputs['Type'].default_value = 'Bloom'`, `Quality`, `Threshold`, `Strength`, `Size`). Matematik/karışım için `ShaderNodeMath`, `ShaderNodeVectorMath`, `ShaderNodeMix`, `ShaderNodeMapRange`, `ShaderNodeTexWhiteNoise`; piksel koordinatı `CompositorNodeImageCoordinates`.
- Malzeme: yeni malzemede `node_tree` hazır gelir; `NB` düğümleri silip baştan kurar. Principled soket adları: `Subsurface Weight/Radius/Scale`, `Specular IOR Level`, `Coat Weight`, `Sheen Weight`, `Emission Color/Strength`, `Transmission Weight` (eski `Subsurface`, `Clearcoat`, `Specular`, `Emission` yok). `ShaderNodeMix` RGBA: girişler `[0]` oran, `[6]` A, `[7]` B; çıkış `[2]`.
- Şekil anahtarları: önce `shape_key_add(name='Basis')`; her anahtar aynı köşe sayısı ve sırasıyla `kb.data[i].co` ile doldurulur; 0–1 dışı değer için `slider_min/max` genişletilir (örnek −0,5…1,5). Şekil anahtarlı mesh `merge()`'e sokulmaz.
- Dünya matrisi okumadan önce `bpy.context.view_layer.update()` (`apply()` içinde iki yerde: karakterler yerleştirilince ve gövde pozundan sonra, IK'dan önce). Güncellemeden önce okunan matris bir önceki çağrının değeridir (§10).
- İçinde ışık olan mesh'lerde (ampul, abajur, halka) `visible_shadow = False`; yoksa ışığı keser. Gözlük camı `mat_lens`: saydam + parlak karışımı.
- Her karede değişen mesh (`Tube`): sabit topoloji, `vertices.foreach_set('co', …)` + `mesh.update()`. Persistent data açıkken kareler arasında `hide_render` değiştirmek ve mesh güncellemek çalışıyor (örnek her karede yapar).

## 8. Tam render
Tam render'ı yönetici başlatır (arka planda, `render_devam.sh`); kurgu-kalite eksik kareyi tamamlar, kurgular, doğrular.
```bash
bash araclar/render_devam.sh <bpy-env>/bin/python sahne/sahne3d.py sahne/retime.json kareler/full_<ad> 1 retime=sahne/retime.json [kalite ayarı: §5]
```
- 3. argüman son kare indeksi ya da `retime.json` yolu (`nframes − 1` oradan okunur). 5. argüman parça sayısı; Cycles'ta 1: tek süreç 4 çekirdeği doldurur (ölçüm: ≈%395 CPU, ≈1,1 GB bellek), bölmek hızlandırmaz. Çözünürlük 720x1280 değilse sona `w=<G> h=<Y>` ekle (§2).
- Bu motorla denendi (180x320, 2 örnek): yarım kalan `tmp_*` silinir, yalnız eksik kareler üretilir (var olanların md5'i değişmez), günlük `kareler/full_<ad>.log` dosyasına EKLENİR, sonda `KARE n/N (<klasör>)` basılır. Çıkış kodu: 0 tamam · 1 eksik kare · 2 hatalı argüman · 3 aynı klasöre render sürüyor (sarmalayıcı ya da artakalan motor) · 130 dışarıdan kesildi. Kod 1'de günlüğün sonuna bak, aynı komutu yeniden ver.
- Kesilme (INT, TERM, HUP; HUP ve TERM ile denendi): motor da durur, kilit (`kareler/full_<ad>.pid`: sarmalayıcı + motor pid'leri) ve `tmp_*` silinir, `KARE n/N (<klasör>) — KESİLDİ; aynı komut kaldığı yerden sürdürür` basılır; aynı komut kalan kareleri tamamlar. Sarmalayıcı `kill -9` ile ölürse ya da motor elle başlatılmışsa motor çalışmayı sürdürür: aynı komut onu `pgrep` ile bulur, 3 verir ve durdurma komutunu yazar (elle başlatılmış motorla denendi).
- Elle eşdeğeri: `O=kareler/full_<ad>; mkdir -p $O; rm -f $O/tmp_*; <bpy-env>/bin/python sahne/sahne3d.py -- frames 0 99999 $O retime=sahne/retime.json >> $O.log 2>&1` (kırpma günlükte `son kare 99999 -> 976` diye görünür). Kareler kurgu adımına hazırdır: `-framerate 30 -i kareler/full_<ad>/f_%05d.jpg`.
- Süre: kare sayısı × seçeneğin sn/kare değeri (§5). Örnekte Standart ile 977 kare 5,1 saat sürdü (ölçüm, ort. 18,8 sn/kare, kare başı 11,8–66,6 sn). Arka plan komutunun süre sınırı varsa (ör. 2 saat) aynı komutu yeniden ver; yeniden başlatma yalnız sahne kurulumunu (≈2 sn) tekrarlar. İlerleme: `grep -c '^R ' kareler/full_<ad>.log`. Render sürerken aynı makinede ağır iş çalıştırma.
- AYRI çıktı klasörü: her bölüm ve her sürüm için yeni `kareler/full_<ad>`. Var olan `f_*.jpg` içeriğine bakılmadan atlanır; eski bölümün, betiğin eski sürümünün ya da değişmiş `girdi/` içeriğinin kareleri yenileriyle karışır (denemede `girdi/` değişince geçiş karesinde %5 sıçrama). Render ortasında betiği ya da `girdi/`'yi değiştirdiysen etkilenen `f_*.jpg` dosyalarını sil, aynı komutu ver.
- Sonda kararma ↔ `araclar/dogrula.sh`: örnek, son çekimin son %18'inde pozlamayı kısar (`light_state` içindeki `ev -= 9.0 * …`; 977 karede ≈ kare 960–976). Düşük çözünürlüklü son 60 kareden kurulan videoda ölçüm: yalnız son 6 kare siyah sayıldı (1,80–1,97 sn), donuk kare yok, `ÖZET: GEÇTİ | uyarılar: sonda kararma`. Siyah, videonun son 1,5 saniyesinden önce başlarsa KALDI olur: kararmayı o aralıkta tut. Karanlık çekimler siyah/donuk sayılmıyor: 720x1280 karelerin ilk 599'unda (tam karanlık çekim dahil) `dogrula.sh`'ın süzgeci siyah ya da donuk kare bulmadı; 6 kesmenin 5'ini buldu (iki yanı da disko ışıklı kesme sahne algılamaya takılmadı; `dogrula.sh` bunu uyarı olarak yazar).

## 9. Hızlı taslak
```bash
<bpy-env>/bin/python sahne/sahne3d.py -- shots kareler/kontak retime=sahne/retime.json w=360 h=640 samples=4
bash araclar/kontak.sh kareler/kontak kareler/kontak/kontak.jpg        # 10 çekim → 5x2 etiketli tek tabaka (klasörü her turdan önce boşalt)
```
- `kontak.sh` klasördeki `.jpg/.png` dosyalarını ada göre dizer, dosya adını etiket yazar, kendi çıktısını girdi saymaz; klasör sembolik bağ olabilir; video da alır (`bash araclar/kontak.sh cikti/<ad>.mp4 kareler/kontak_final.jpg`; adım yazılmazsa ≈ 20 kare seçer, etiket = kare numarası). Yüz denetimi için `still <t> <dir> dbg=<karakter>`.
- Süre (ölçüm): 180x320, 2 örnek `shots` 10 kare ≈15–19 sn, tabaka ≈1 sn; 360x640, 4 örnek ≈8–9 sn/kare (makine çok yüklüyken). 4 örnekte OIDN çıktısı yumuşak ve lekelidir: taslak yalnız kadraj, poz, ışık yönü içindir. Görünüm kararını tam ayarlı `still` ile ver.
- Ortam doğrulama (örnek, kopyalamadan): `<bpy-env>/bin/python <skill kökü>/ornek/3d_gercekci/sahne3d_gercekci.py -- still 2.0 kareler/test retime=<skill kökü>/ornek/3d_gercekci/retime.json w=270 h=480 samples=4` → `kareler/test/t_002.00.jpg`, sonda `DONE`; toplam ≈5–8 sn (ölçüm).
- Taslak = düşük çözünürlüklü, az örnekli Cycles (`w=360 h=640 samples=4`). Workbench kullanma: `engine=BLENDER_WORKBENCH` çalışır ama sahne ışıklarını çizmez (ışık hikâyesi görünmez; tek kareye bakıldı: düz gölgeli) ve 180x320'de 2,7 sn/kare ile 2 örnekli Cycles'tan (0,7–1,5 sn/kare) yavaştır (ölçüm).

## 10. Bilinen sınırlar
- Görünüm "vinyl oyuncak / stop-motion kukla" düzeyindedir, fotogerçekçi insan değildir: pürüzsüz cilt, basit burun/kulak, tek parça saç.
- Eller basit: 3 sabit el biçimi (`relax/open/grip`) `hide_render` ile değiştirilir; parmak animasyonu yok. Vizem yok: konuşma yalnız `open` anahtarının genliğidir (retime `mouth` dizisi ya da hece tahmini). `round` anahtarı var ama konuşmaya bağlı değil.
- `Person` oturan karakter içindir: bacaklar sabit mesh; yürüme, ayağa kalkma yok (örnekte "kalkıp uzanma" gövde eğimi + kol IK ile verilir).
- İskelet (armature), deri ağırlığı, kumaş/saç simülasyonu, çarpışma denetimi yok; kol tüpü gövdeye ya da nesneye girebilir, gözle denetle.
- Çözüldü: `apply()` tek başına bir çağrı gecikmelidir (baş konumunu `pose()`'dan, gövde matrisini güncellemeden önce okur); `render_frame` onu iki kez çağırdığı için kare önceki kareden bağımsızdır (ölçüm §6). `apply()`'ı `render_frame` dışında çağıran kod yazarsan sen de iki kez çağır.
- Aynı kare iki süreçte bayt bayt aynı çıkmaz (§6); karşılaştırmayı piksel farkıyla ya da sahne dökümüyle yap, md5 ile değil.
- İçe aktarılan `girdi/` modelleri kendiliğinden yerleşmez (§4 kalıbı) ve bu motorun pozlarıyla canlanmaz; `.blend`'de görünüm katmanından çıkarılmış koleksiyon kareye girer (§4). İskeletli FBX ve daha yeni Blender sürümüyle kaydedilmiş `.blend` denenmedi.
- Hareket bulanıklığı kapalı. Görüntü dokusu yok; tüm yüzeyler prosedürel. GPU ve Eevee yolu bakımsız (doğrulanmadı); `frames` yalnız JPEG yazar.
- Örnek, kendi senaryosuna sabitlenmiştir (10 çekim, 3 konuşan adı, kelime anları): içerik bölümleri yeniden yazılmadan başka bir timeline ile çalışmaz.
