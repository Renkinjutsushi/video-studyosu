# Grease Pencil 2D motoru — referans

Kaynak: `ornek/2d_grease_pencil/sahne_gp.py` (skill köküne göre; tek dosya, 2181 satır). Satır numaraları bu kopyaya göredir (test: `grep` ile yeniden denetlendi); kayarsa `grep -n '^def \|^class ' sahne/sahne_gp.py`.
**Motoru baştan sona okuma.** Uyarlarken 3. bölümdeki haritadan yalnız "Projeye göre yeniden yaz" sütunu dolu aralıkları oku: önce ≈ 636–1172 (palet, set, karakterler), 1493–1631 (`build()` çağrı listesi, ağız ve ekran yüzü), 1693–2104 (pozlar, rig, kamera, `apply()`); ışığa geçince 403–426 ve 1220–1491. Altyapı için 4. bölümdeki imzalar yeter.
Kalite standardı: **Workbench + `isik=1` + `boil=0`**. Üçü de varsayılandır; kontakta ve tam render'da değiştirme (`isik=0` yalnız uyarlama sırasındaki ara karelerde).
Etiketler: (test) = bu belge yazılırken bpy 5.0.1'de küçük kareyle denendi · (pilot) = skill'le yapılan uçtan uca deneme üretiminde ölçüldü · (yorum) = koddaki ölçüm notu, yeniden ölçülmedi · doğrulanmadı = denenmedi.

## 1. Motor ne yapar
- Blender'ı arayüzsüz açar (`import bpy`), boş sahneye her şeyi **Grease Pencil v3 fırça darbesi** olarak prosedürel çizer: kalınlığı değişen mürekkep kontur + düz dolgu + MULTIPLY kâğıt dokusu. Mesh, kemik, keyframe yok.
- Kesme-kâğıt rig: karakter = birkaç GP nesnesi (derinlik grubu: gövde, kollar); her uzuv ayrı GP **katmanı**, pivot katman orijininde. Her karede katmanın `translation/rotation/scale` değeri yazılır; hiyerarşi (`X`) ve iki kemikli IK (`ik2`) Python'da hesaplanır.
- `apply(tr)` gerçek video zamanının saf fonksiyonudur: `warp()` → timeline zamanı `t` + çekim indeksi `i` → poz → rig → kamera → ışık. Kareler birbirinden bağımsızdır; istenen sırayla ve paralel alınır.
- Girdi: `timeline.json` (`shots`: `[baş, bitiş, kamera, konuşan, metin, konuşma_başı, konuşma_sonu]`) ve isteğe bağlı `retime.json` (`shots[i].n0/na/nb/n1`, `mouth["i"]` = kare başına ağız açıklığı, `nframes`). Çıktı: PNG test kareleri ya da `f_%05d.jpg` dizisi.
- Dünya: ortografik kamera +z'den bakar, +y yukarı. `WIDE` kadrajı 7,2 × 12,8 birim (720x1280'de 1 birim = 100 px).

## 2. Komutlar ve seçenekler
```bash
# proje kökünden; <bpy-env> = bpy 5.0 kurulu Python 3.11 ortamı (proje kökünün yanında bpy-env/)
<bpy-env>/bin/python sahne/sahne_gp.py -- still 2.0,14.0 kareler/test retime=sahne/retime.json   # still_<t>.png
<bpy-env>/bin/python sahne/sahne_gp.py -- shots kareler/kontak retime=sahne/retime.json          # shot_NN.png, çekim başına 1 (kendi klasörüne)
<bpy-env>/bin/python sahne/sahne_gp.py -- frames 0 493 kareler/full retime=sahne/retime.json     # f_%05d.jpg, a..b dahil
```
- `--` zorunlu. `=` içermeyen argümanlar konumsal (kip ve parametreleri), `ad=değer` olanlar seçenek. Bilinmeyen ad yalnızca `bilinmeyen seçenek:` yazdırır, durmaz.
- `still` zamanları **gerçek video saniyesidir** (retime sonrası). Dosya adı yazdığın metinle oluşur: `still_2.0.png`.
- `retime` çekim sayısı timeline ile uyuşmazsa uyarı verilip yok sayılır; timeline'dan eskiyse yalnızca uyarı verilir.
- Hızlı önizleme: `w=360 h=640` (kalınlıklar dünya biriminde olduğu için oranlı küçülür). Teslim çözünürlüğü 720x1280 değilse üç yere yazılır: motor komutlarının sonuna `w=<G> h=<Y>`, `dub.py` son argümanı, `dogrula.sh` 3. argümanı.
- Örnek klasör kendi başına çalışır (test): `<bpy-env>/bin/python <skill kökü>/ornek/2d_grease_pencil/sahne_gp.py -- still 2.0,14.0 <dir> retime=<skill kökü>/ornek/2d_grease_pencil/retime.json w=360 h=640`.

| Seçenek | Varsayılan | Anlam |
|---|---|---|
| `w`, `h` | 720, 1280 | çözünürlük (tam sayı yaz) |
| `retime` | boş | `retime.json` yolu; yoksa timeline süreleri ve heceden ağız tahmini (yalnız taslak) |
| `timeline` | betiğin klasöründeki `timeline.json` | başka zaman çizelgesi |
| `isik` | 1 | ışık katmanı (bölüm 6); 0 = ışıksız |
| `isikx` | boş | tek tek ışık öğesi kapat, virgüllü: `cel,huzme,toz,temas,vin,dof,glow` |
| `fxs` | 2 | Shader FX örnek sayısı (alan derinliği bulanıklığı) |
| `boil` | 0.0 | çizgi titremesi çarpanı; **0 bırak** (bölüm 8) |
| `nzf`, `nzs`, `nzt` | 0.14, 0.1, 0.15 | Noise değiştiricisi: konum etkisi, ölçek, kalınlık etkisi (yalnız `boil>0` iken) |
| `paper`, `paperk` | 1, 0.28 | kâğıt dokusu aç/kapa; MULTIPLY katman opaklığı |
| `aa` | 8 | Workbench kenar yumuşatma (`OFF FXAA 5 8 11 16 32`) |
| `q` | 90 | `frames` JPEG kalitesi |
| `frac` | 0.55 | `shots`: karenin çekim içindeki konumu (0–1) |
| `engine` | `BLENDER_WORKBENCH` | başka motor için kod yolu var (`BLENDER_EEVEE`); doğrulanmadı |

## 3. Mimari haritası
| Satır ≈ | Aynen koru (altyapı) | Projeye göre yeniden yaz |
|---|---|---|
| 20–23 | `OPT` | — |
| 25–65 | `load_timeline`, `shot_index`, `warp` (retime esnetme) | — |
| 67–125 | `speech_slots`, `speech_open` (heceden ağız), `T(i, f)`, `WT(i, kelime, f)` | `VOW` (dile göre ünlü ağırlıkları) |
| 127–177 | `clamp ss ramp win lerp track wob blink_val` | — |
| 179–193 | `X` (2D dönüşüm: `pt`, `ch`) | — |
| 195–235 | `rgba` (sRGB → lineer), `mixhex`, `gmat` (malzeme önbelleği) | `INK INK2 CYAN` |
| 237–336 | `STEP W WB`, `ell bez cat rrect cap xf mx resample inpoly` | — |
| 338–401 | `Sk` (fırça darbesi üretici: `shape fill line glow dot`) | — |
| 403–449 | `poly_area pip seg_dist` | `LDIR`, `SHADE_KEY/RIM_KEY`, `CELO`, `CEL_K` |
| 451–634 | `GPO` (nesne/katman sarmalayıcı: `layer write put hide make_cel cel_update`) | — |
| 636–728 | `hand_shape`, `face_poly` (insan eli/yüzü; yeniden kullanılır) | palet, `pencil_shape`, `portrait`, `paper_sheet` |
| 730–1172 | — | set sabitleri (`CX TABLE_Y PIR_X X_INS`), `build_bg`, `build_table`, `build_can`, `build_nadide`, `build_piril`, `build_insert` |
| 1174–1218 | `build_fx` (kâğıt dokusu `kagit_fx`, kararma `karar`) | — |
| 1220–1290 | `beam_state beam_prof beam_field soft_ell soft_poly stroke_buf` | `WARM WIN_C BEAMS NDUST` |
| 1292–1491 | `build_light`, `apply_light` iskeleti (bölüm 6) | zemin lekesi `F()`, temas gölgesi konumları ve izlediği katmanlar, vinyet opaklık sözlüğü |
| 1493–1542 | `build()` (sahne, Workbench ayarı, ortho kamera) | `build_*` çağrı listesi, dünya rengi |
| 1544–1631 | `mouth_sk` (insan ağzı) | `piril_face_sk`, `icon_sk` (ekran yüzü, ikon) |
| 1633–1691 | `ik2`, `put_arm`, `dirang`, `rig_head` | `rig_head` içindeki `char == 'can'` ölçüleri |
| 1693–2031 | — | `*_pose(t, i, u)` (çekim başına poz/jest), `rig_*` (uygulama), `rig_insert` |
| 2033–2054 | `camera()` iskeleti | `CAMS` tablosu, çekime özel kamera istisnaları |
| 2056–2104 | `apply()` akışı: warp → ağız → rig → kamera → doku/kararma → kalınlık → ışık | `talk/env` anahtarları, `rig_*` çağrıları |
| 2106–2181 | `render_to`, `main` (kipler, var olanı atlama, tmp) | — |

## 4. Yeni projeye uyarlama
1. Kopyala: `cp <skill kökü>/ornek/2d_grease_pencil/sahne_gp.py sahne/sahne_gp.py`. `sahne/timeline.json` aynı klasörde durur (ya da `timeline=`).
2. Timeline'a ve diziye sıkı bağlı yerler:
   - kamera adları → `CAMS`; konuşan adları → `apply()` içindeki `talk` ve `env` sözlük anahtarları (eksikse `KeyError`);
   - `*_pose` içindeki `i == n` dalları (0 tabanlı: yönetmen notundaki "çekim 9" = `i == 8`) ve `WT(i, 'kelime')` kelimeleri (replikte yoksa `UYARI: kelime yok` yazar, konuşma başına düşer);
   - `apply_light` karakter nesnelerine adıyla erişir (`S['nad_body']`, `S['can_body']`, `S['can_arms']`, `S['piril']`; ad değişince `KeyError`). Karakterler oturana kadar `isik=0` ile çalış, ışığı en sona bırak;
   - son çekim konuşmasız tepki planı olmalı, en az 2,5 sn: `apply()` hareketi çekimin %86'sında dondurur, %88–97,5'inde karartır. (pilot) 1,5 sn'lik son çekimde kararma 4 kareye sıkıştı, sert kesme gibi göründü.
3. Yazma sırası (her adımdan sonra `still` ile bak): palet ve set sabitleri → mekân (`build_bg`, sahne nesneleri) → karakter `build_*` → `rig_*` nötr poz → `CAMS` → `*_pose` jestleri → ışık (bölüm 6) → `shots` ile kontak tabakası → tam render. Yönetmen notlarıyla eşleme (biçim: `ornek/2d_grease_pencil/yonetmen_notlari.md`): "Karakterler" → `build_*`, "Mekân ve nesneler" → `build_bg`/set, "Çekim çekim" maddesi n → `i == n-1` dalı, "ekran özeti" → ekran yüzü ifadeleri.
4. Yeni karakter:
   - Derinlik grubu başına bir `GPO(ad, z)` (örnekte gövde `-0.2`, masa `0.0`, kollar `0.5`; büyük z önde). Her nesneye ayrı z ver.
   - Parça başına katman, alttan üste oluşturma sırasıyla: `sk = Sk(tohum); sk.shape(noktalar, dolgu)` / `sk.fill` / `sk.line` / `sk.dot`; sonra `o.layer('ad', sk)`. Her `Sk` ayrı sabit tohum alır.
   - Parçayı **pivotu (0,0)** olacak biçimde çiz: kol omuzdan −y'ye (`cap(0, 0.05, 0, -0.62, r0, r1)`), el bilek orijinde ve parmaklar −y'de, göz merkezi orijinde.
   - Şekil yardımcıları: `ell bez cat rrect cap xf`; yüz derisi `face_poly`; el `hand_shape(sk, 'open'|'fist'|'point', th, ten)`.
   - `rig_head` şu katman adlarını bekler: `bas yanak burun sac_on sac_arka goz_a/b iris_a/b kapak_a/b kas_a/b agiz`. `agiz` boş açılır (`o.layer('agiz')`), her kare `mouth_sk` ile yazılır. `put_arm` şunları bekler: `ust_<a|b>`, `on_<a|b>`, `el_<a|b>_<fist|open|point>`.
   - Poz sözlüğü `P` (`rig_head` için): `turn gaze blink lid_a lid_b brow_a brow_b mouth smile` (+ `thin`). Kol: `put_arm(o, 'a', omuz_xy, bilek_hedefi_xy, L1, L2, dirsek_yönü(±1), el_türü, el_açısı)`; hedef dünya koordinatıdır. Yön dili hep kadraja göredir (kadrajın solu/sağı; "karakterin sağ eli" deme): `'a'` = kadraj solu (x−), `'b'` = kadraj sağı (x+) — örnek rig'lerde `'a'` omzu `hip.pt(-0.56, …)`, `'b'` omzu `hip.pt(0.56, …)`; göz, kaş ve kapakta `_a/_b` de aynı taraftadır (koddan doğrulandı).
   - Cel gölge için nesneyi `CELO`'ya ekle: `'nesne_adi': (çapa katman | None = en üst, (gölgelenecek katmanlar), gölge kalınlığı, kenar ışığı kalınlığı)`. `cel` katmanı çapa katmanın hemen üstüne açılır; gölgelenecek katmanlar ondan önce oluşturulmuş olmalı. Silüet, katman **`o.layer(ad, sk)` ile oluşturulurken** alınır (kapalı, alfa ≥ 0,99, alan > 0,02 dolgular); sonradan `write()` ile yazılan katman gölgelenmez.
   - `build()` içine `build_<karakter>()`, `apply()` içine `rig_<karakter>(<karakter>_pose(t, i, u), talk[..], env[..], t)` ekle.
5. Yeni kamera adı: `CAMS['AD'] = (merkez_x, merkez_y, ortho_scale)`; `ortho_scale` dikey kadrajda görünen yüksekliktir (dünya birimi). Adı `CU` ile başlayan kameralar kendiliğinden %2,5 yavaş yaklaşma, arka plan bulanıklığı ve tam vinyet alır; diğer adlar için vinyet opaklığını `apply_light` içindeki sözlüğe ekle. Ayrı set (örnekteki `INSERT`) uzak bir x'e kurulur (`X_INS = 40`) ve `ob.hide_render` ile açılıp kapanır.
6. Jest zamanları **timeline zamanında** yazılır; gerçek süreye `warp()` taşır. `T(i, 0.3)` = çekim i'nin %30'u. `WT(i, 'kelime')` = kelimenin replikte başladığı an (hece ağırlığından tahmin; ses hizalaması değil). Geçişler `ramp(t, a, b)`, `win(t, a, b, e)`, `track(t, [(t0, v0), (t1, v1, süre)])`, `lerp` ile yazılır. Örnek: `pt = ramp(t, T(0, .04), T(0, .16)) * (1 - ramp(t, tc + .15, tc + .6))`.
7. Ağız: retime varken `apply()` çekimin `RETIME['mouth'][str(i)]` listesinden `k = round((tr - na) * 30)` değerini alır (`na ≤ tr ≤ nb + 0,1`) ve `talk[konuşan]` olarak `rig_*`'e verir; rig `P['mouth'] = max(P['mouth'], talk)` yapıp `mouth_sk`'ya geçirir. Yeni karakterde gereken: `talk` anahtarı ve rig'deki bu `max`. `env[konuşan]` konuşma boyunca yumuşak zarftır (baş sallama). Ekran yüzlü karakterde ağız değeri yüz çizim fonksiyonuna gider (`piril_face_sk(..., mouth, ...)`).

### girdi/ görselleri (.png .jpg .webp .svg)
`girdi/` altındaki görsel KULLANILIR; yeniden çizilip yerine konmaz. Örnek motorda hazır kodu yoktur: aşağıdaki iki işlevi motora ekle, bir `still` ile doğrula. Kullanamadığın dosyayı sessizce atlama; hangisini neden kullanamadığını kullanıcıya bildir, eksik olanı çiz. (test) İkisi de örnek motorun bir kopyasında, Workbench'te 180x320 `still` ile ölçüldü: görsel beklenen kutuda (± 2 px), `isik=0 paper=0` iken düz renkli bölgeler kaynakla aynı (± 2/255), PNG'nin saydam bölgesinden arkası görünüyor, .jpg ve .webp de yükleniyor, `girdi/` dosyalarının md5'i değişmedi.
```python
def gorsel_katmani(o, ad, yol):      # raster → o (GPO) içinde pivotu ortada 1x1 birimlik katman; yükseklik/genişlik oranını döndürür
    img = bpy.data.images.load(yol, check_existing=True)          # kaynak dosya yalnız okunur
    m = bpy.data.materials.new('doku_' + ad)
    bpy.data.materials.create_gpencil_data(m)
    g = m.grease_pencil
    g.show_stroke, g.show_fill, g.fill_style, g.fill_image, g.mix_factor = False, True, 'TEXTURE', img, 0.0
    g.texture_offset = (-0.5, -0.5)                               # doku orijini darbenin İLK noktasıdır: sol alt köşeden başla
    o.gp.materials.append(m)
    d = o.layer(ad).frames[0].drawing                             # boş katman (use_lights=False, kare 0) + o.L kaydı
    d.add_strokes([4])
    for k, xy in enumerate([(-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5)]):
        d.strokes[0].points[k].position, d.strokes[0].points[k].radius = (*xy, 0), 0.001
    d.strokes[0].cyclic, d.strokes[0].material_index = True, len(o.gp.materials) - 1
    return img.size[1] / img.size[0]
def svg_nesnesi(yol, genislik, x, y, z):                          # SVG → ayrı GP nesnesi; build() içinde çağır
    bpy.ops.wm.grease_pencil_import_svg(filepath=os.path.abspath(yol))
    ob = bpy.context.view_layer.objects.active                    # adı = dosya adı
    k = genislik / ob.dimensions[0]                               # genişlik = çizimin kapladığı kutu (dünya birimi)
    ob.rotation_euler, ob.scale, ob.location = (-pi / 2, 0, 0), (k, k, k), (x, y, z * 10.0)   # XZ düzleminde gelir → kameraya çevir
    for L in ob.data.layers:
        L.use_lights = False
    return ob
```
- Raster: `build()` içinde `g = GPO('gorsel', z, boil=0.0); S['gorsel'] = g; S['oran'] = gorsel_katmani(g, 'kedi', yol)`, `apply()` içinde her kare `S['gorsel'].put('kedi', X(x, y, açı), sx=G, sy=G * S['oran'])` (G = genişlik, dünya birimi). Katman dönüşü ve opaklığı çalışır (test). Parçalı karakterde her parça ayrı dosya = ayrı katman; pivot görselin ortasıdır. `isik=1`'de kâğıt dokusu ve vinyet görselin de üstüne biner (köşeye yakın ölçüm: %7–15 koyulaşma).
- SVG: `S['kukla'] = svg_nesnesi(yol, G, x, y, z)`; oynatma nesneden: `ob.location`, `ob.scale`, `ob.rotation_euler = (-pi / 2, 0, açı)`. `<g id="kol">` grubu `kol` adlı katman olur, kimliksiz şekiller `Layer_001`'e düşer; katman dönüşü `L.rotation = (0, açı, 0)`: pivot ve nesne orijini SVG tuvalinin ortası, açı kadrajda saat yönünde artar. Çizim sahnenin o anki karesine konur (motor kare 1'de çalışır; daha küçük karede görünmez). Doğru gelenler: düz dolgu, kontur ve kalınlığı, eğriler, `style="fill:…"`, `fill-opacity`, grup `transform`'u. Gelmeyenler: degrade tek renge döner, `<style>` sınıfıyla verilen renk siyah gelir, `<text>` hiç gelmez → böyle dosyayı kullanıcıya bildir (hepsi test).
- Tek dosyalık karakter görselinde ağız ve göz ayrı katman değildir (denenmedi; bir `still` ile sına): görselin üstüne ayrı bir ağız katmanı aç ve `mouth_sk` ile çiz ya da konuşmayı `talk` değeriyle görseli hafifçe ölçekleyip sallayarak ver. Hangisini seçtiğini ve sınırı kullanıcıya bildir; görseli yeniden çizme.

## 5. bpy 5.0 Grease Pencil v3 tuzakları
- **Veri API'si**: `bpy.data.grease_pencils.new` → `layers.new` → `frames.new(0).drawing` → `add_strokes([n1, n2, ..])`. Veri öznitelikle yazılır: `position` (hazır gelir), `radius`, `opacity` (POINT/FLOAT), `cyclic` (CURVE/BOOLEAN), `material_index` (CURVE/INT); yoksa `attributes.new` ile oluştur. `foreach_set` sonrası `drawing.tag_positions_changed()` çağır. Malzeme: `bpy.data.materials.create_gpencil_data(m)`.
- **`use_lights`**: `layers.new()` katmanı `True` ile açar (test). Kod her katmanda `False` yapar; `GPO.layer` dışında elle açtığın katmanlarda da yap. Workbench FLAT'ta fark görülmedi (test); başka motordaki etkisi doğrulanmadı.
- **Derinlik**: nesneler kameraya uzaklıkla sıralanır, yakın olan üstte (test). `GPO` z'yi 10 ile çarpar. İki nesneye aynı z verme: testte sonra oluşturulan altta kaldı, sıra güvenilir değil. Nesne içinde `stroke_depth_order = '2D'` ile sonra oluşturulan katman üstte (test), katman içinde darbe sırası geçerli.
- **Kalınlık telafisi**: yarıçap dünya birimindedir. `apply()` her nesnenin Thickness değiştiricisine `kk = (ortho_scale / 12.8) ** 0.55` yazar (yakın planda çizgi ekranda aşırı kalınlaşmasın diye kısmi telafi). Dünya ölçüsünde yarıçap yazan kod `kk`'ya bölmelidir (`cel_update` böyle yapar); ışık nesnelerinde çarpan 1'e geri alınır.
- **Blend kipleri** (katman): `REGULAR HARDLIGHT ADD SUBTRACT MULTIPLY DIVIDE`. Örnekte kullanılan ve Workbench'te çalışan: `ADD` (huzme, parlama, toz), `MULTIPLY` (kâğıt, vinyet). MULTIPLY beklenenden koyu çıkar; katman opaklığıyla yumuşatılır (`paperk=0.28`) (yorum).
- **Shader FX** nesneye uygulanır, katmana değil. Workbench'te `FX_BLUR` çalışır (test karesinde görüldü). `FX_GLOW` çalışır ama `samples=2`'de hayalet kopya verir, 8'de ≈0,4 sn/kare tutar; yerine ADD karışımlı geniş saydam darbeler kullanılır (yorum). Yazılım GL'de FX başına ≈0,4 sn/kare (yorum). `FX_COLORIZE FX_FLIP FX_PIXEL FX_RIM FX_SHADOW FX_SWIRL FX_WAVE`: doğrulanmadı.
- **FX piksel ölçeği** (ortho kamera): 1000 FX birimi = 1 dünya birimi. Ekranda `px` piksel için değer `px * ortho_scale / h * 1000` (yorum: ölçüldü).
- **Maske**: Python veri API'sinde ekleme yok (`mask_layers.add` yok). `bpy.ops.grease_pencil.layer_mask_add(name=..)` ardından `layer.use_masks = True` gerekir; Workbench'te keser, maske katmanı gizlenirse maskeleme de kalkar (test). Maliyet ≈0,1 sn/katman (yorum); örnek motor maske kullanmaz, gölgeyi geometriyle çizer.
- **Holdout**: `use_fill_holdout` aynı nesnenin alt katmanlarını dünya rengine kadar deler; başka nesneyi kesmez (test). Örnekte kullanılmıyor.
- **Doku dolgusu**: `fill_style='TEXTURE'`, `fill_image`, `mix_factor=0` (varsayılan 0,5 dolgu rengiyle karıştırır: test). Doku dünya biriminde döşenir, görselin en-boy oranından bağımsız: `texture_scale=(a, b)` → a × b birimde bir tam görsel; orijin darbenin İLK noktası, `texture_offset=(-a/2, -b/2)` ile ilk nokta görselin sol alt köşesi olur (test: 2 × 3 birimlik dikdörtgende `(2, 3)` ve `(-1, -1.5)` görseli tam oturttu). Kodda üretilen görüntüye `pack()` çağrılır. Kullanıcı görseli: 4. bölüm "girdi/ görselleri".
- **Ekrana kilitli katmanlar** (kâğıt, kararma, vinyet) her kare kamera merkezi ve `ortho_scale` ile `put()` edilir; kamerayı değiştiren kod bunlardan önce çalışmalıdır.
- **Renk**: `view_transform='Standard'`; hex renkler `rgba()` ile lineere çevrilir. Arka plan dünya rengidir (`film_transparent=False`).
- **Animasyon**: tüm katmanlarda tek kare (0) vardır. Keyframe yok; her kare veri yeniden yazılıp `render(write_still=True)` çağrılır.
- Çıktıdaki `EGL Error (0x3009): EGL_BAD_MATCH` satırları zararsızdır, kare kaydedilir (test).

## 6. Işık katmanı (`isik=1`)
FX yalnızca alan derinliğinde kullanılır; gerisi geometridir. `isik=0` iken hiçbiri kurulmaz.

| Öğe | Yöntem | Nesne / katman (z) | `isikx` | Ayar yeri |
|---|---|---|---|---|
| Cel gölge + kenar ışığı | geometri: silüet kenarı boyunca içe kaydırılmış, değişken yarıçaplı darbe; her kare dünya uzayında yeniden yazılır | `CELO` nesnelerinde `cel` katmanı | `cel` | `LDIR`, `CELO`, `CEL_K`, `SHADE_KEY/OP`, `RIM_KEY/OP` |
| Pencere halesi, zemin lekesi, INSERT lekesi | geometri: üst üste saydam dolgular (`soft_ell`, `soft_poly`), ADD | `isik_huzme` (−4,5): `hale`, `leke`, `ins_isik` | `huzme` | `WIN_C`; `build_light` içinde `F()` ve cam dikdörtgenleri |
| Huzmeler | geometri: huzme başına 4 eş eksenli darbe × 24 nokta, ADD; açı ve güç `beam_state(tr)` ile yavaş salınır | `isik_huzme`: `huzme` | `huzme` | `BEAMS`, `BEAM_RINGS`, `NB` |
| Toz | geometri: 70 tek noktalı darbe, ADD; Lissajous salınım, opaklık huzme alanından | `isik_toz` (−4,4) | `toz` | `NDUST`, `build_light` 2. blok |
| Temas gölgeleri | geometri: `soft_ell`; karakter ve kol katmanlarını izler | `isik_temas` (−4,6), `isik_temas2` (0,3) | `temas` | `build_light` 3. blok, `apply_light` izleme kodu |
| Ekran/halka parlaması | geometri: parlak çizgilerin geniş saydam kopyaları, ADD katman | karakter nesnesinde `halka_hale`, `yuz_hale` | `glow` | `build_piril`, `rig_piril` |
| Alan derinliği | **`FX_BLUR`**; yalnız `CU*` çekimlerde, ≈3 ekran pikseli | `bg` nesnesi | `dof` | `apply_light` (`bpx`), `fxs` |
| Vinyet + sıcak ton | geometri: ekrana kilitli MULTIPLY doku karesi | `isik_vinyet` (10,5) | `vin` | `build_light` 6. blok (`edge`, `warm`), opaklık sözlüğü |

Yeni sahnede ışık kaynağını taşımak:
1. `LDIR` (≈409): ışığa doğru birim vektör (örnek: sağ üst). Gölge/kenar ışığı yönü ve huzme açısı (`beam_state`) buradan çıkar.
2. `WIN_C` (≈1226): pencere camı merkezi. `BEAMS` (≈1230): her huzme `(camdaki x, y, başta yarıçap, uçta yarıçap, uzunluk, alfa, faz, açı sapması)`.
3. `build_light` içindeki `F(x, y)` (cam → zemin eğik izdüşümü) ve dört cam dikdörtgeni. Pencereyi `build_bg`'de taşırsan bunları birlikte taşı.
4. Temas gölgeleri: `soft_ell(...)` konumları ve `apply_light`'ta izlenen katmanlar kendi karakterlerine çevrilir.
5. Pencere yoksa: `isikx=huzme,toz` ile kapat ya da `BEAMS`'i lambaya göre yeniden yaz; cel, temas, vinyet pencereden bağımsızdır.

## 7. Hız ve tam render
Ölçümler 720x1280, 4 çekirdek, yazılım GL (llvmpipe), 988 kare içindir.

| Yapılandırma | sn/kare/süreç | Toplam |
|---|---|---|
| `isik=0`, iki süreç paralel | 2,42 | ≈20 dk |
| `isik=1`, iki süreç paralel | 4,2–4,5 | ≈36–40 dk |
| tek süreç (12 karelik iki örnek) | 1,1–1,4 (`isik=0`) · 2,2–2,5 (`isik=1`) | ≈36–41 dk (`isik=1`) |
| ikiden fazla süreç | ölçülmedi | doğrulanmadı |
| `isik=1`, 360x640 `still` (makine başka işle doluyken) | ≈1,7 | — |

```bash
# tam render: iki paralel parça, kaldığı yerden sürer, yarım kalan tmp_* dosyalarını siler, sonda KARE n/N basar
bash araclar/render_devam.sh <bpy-env>/bin/python sahne/sahne_gp.py sahne/retime.json kareler/full_<ad> 2 retime=sahne/retime.json
# çıkış kodu: 0 tamam · 1 eksik kare (aynı komutu yeniden çalıştır) · 3 aynı klasöre render sürüyor · 130 dışarıdan kesildi
```
- Toplam kare: retime varsa `nframes`, yoksa `round(son çekim bitişi × 30)`. Son indeks toplamı aşarsa kırpılır.
- Log: 15 karede bir `F <kare> <sn>`, sonda `KARE <n> kare başı <sn>` ve `DONE`.
- **Var olan kare atlanır** (`f_NNNNN.jpg` var ve > 1000 bayt): aynı komut yarıda kalan işi sürdürür. Sahne, ses ya da seçenek değiştiyse eski kareleri sil ya da yeni klasöre yaz; yoksa eski kareler videoda kalır. Her bölüm ve sürüm için ayrı klasör kullan (`kareler/full_<ad>`).
- Kare önce `tmp_NNNNN.jpg` olarak yazılır, sonra adlandırılır. Kesilen süreç en çok bir `tmp_*` bırakır; sil. ffmpeg'in `f_%05d.jpg` kalıbı bunları zaten almaz.
- Aynı kare yeniden alınınca pikseller aynıdır ama dosya baytları değişir (Blender JPEG'e tarih damgası yazar); karşılaştırmayı md5 ile değil pikselle yap: `ffmpeg -i a.jpg -i b.jpg -lavfi psnr -f null -` (aynıysa `PSNR … inf`) (test: iki ayrı çalıştırmada md5 farklı, PSNR inf).
- Kurgu: `bash araclar/kurgu.sh kareler/full_<ad> sahne/mix.wav sahne/subs.ass cikti/<ad>.mp4`; doğrulama: `araclar/dogrula.sh` (SKILL.md 8. bölüm).

## 8. Titremesizlik
Kurallar (koddaki uygulamasıyla):
- `apply(tr)` saf fonksiyondur; kareler arası durum taşınmaz.
- Rastgelelik yalnızca kurulumda ve sabit tohumla: `Sk(tohum)`, toz için `default_rng(4711)`, `blink_val` içinde `random.Random(tohum)`. Zamanla değişen "gürültü" sinüs toplamıdır (`wob`, toz salınımı, huzme salınımı): `t`'nin sürekli fonksiyonu.
- Her kare yeniden çizilen katmanlar (ağız, ekran yüzü, ikon, parlama) her seferinde **aynı tohumlu** `Sk` ile ve `wk=0` ya da `amp≈0` ile kurulur (`mouth_sk`: `Sk(1000 + seed, amp=0.003)`; `piril_face_sk`: `amp=0.0`).
- Her kare konumu yazılan tamponlarda nokta sayısı sabittir (`stroke_buf`: huzme 6×4×24, toz 70; cel = silüet nokta sayısı). Aç/kapa yerine yumuşak sönme: `cel_update` örtülen kenarı smoothstep ile söndürür.
- Geçişler `ramp/win/track` ile; eşikli gizleme yalnız görünmez büyüklükte (`hide=lid < 0.02`).
- `boil=0`. `boil=1` iken Noise tohumu `kare // 3` ile değişir: ekranın ≈%6,5'i saniyede 10 kez oynar. Kullanma.

Ölçüm: ardışık karelerde gri ton |fark| > 25 olan piksel yüzdesi; kare indeksi % 3 fazına göre ortalama ve ortanca. Boil 3 karede bir tepe yapar.
```bash
<tts-env>/bin/python araclar/titreme_olc.py kareler/full_<ad> 230 260        # a..b arası ardışık kareler; alt 150 px (alt kenar payı) atılır
# çıktı: ortalama/ortanca/en çok, faz ortalamaları ve ortancaları, son satır "SONUÇ: periyodik tepe yok|UYARI periyodik tepe …"; çıkış kodu 1 = periyodik tepe
```
Araç numpy + ffmpeg ister (Pillow gerekmez); %20 üstü geçişleri kesme sayıp istatistik dışı bırakır. Sona `bolge=x0,y0,x1,y1` (piksel) yazılırsa yalnız o dikdörtgen ölçülür (test: hareketsiz köşede %0,01). Aşağıdaki tablo aynı ölçünün 988 karelik iki tam render ve bir `boil=1` denemesi üzerindeki faz ORTANCALARIDIR.

| Örnek bölümde ölçülen | Faz ortancaları (%) | tepe/orta | tepe−orta |
|---|---|---|---|
| `boil=1`, 30 kare (hareketli yakın plan) | 1,98 · 2,05 · 6,54 | 3,18 | 4,48 puan |
| `boil=0 isik=0`, 988 kare | 0,66 · 0,67 · 0,74 | 1,11 | 0,07 puan |
| `boil=0 isik=1`, 988 kare | 0,62 · 0,64 · 0,71 | 1,11 | 0,07 puan |

Aynı iyi render'larda çekim başına: tepe−orta en çok 0,36 puan; çekim ortancası %0,07–2,0 (geniş planlarda %0,12–0,27); kesme dışı en büyük tek fark %8,8 (hızlı kol jesti); kesmeler %57–77.

Kabul: `periyodik tepe yok` (çıkış kodu 0). Sabit kameralı, sabit ışıklı çekimde ortalama < %1 (hareketsiz bölgede `bolge=` ile ≈ 0). Karakteri ya da ışığı hareketli çekimde %1–5 ortalama ve faz ortancaları arasında 0,5 puanı aşan fark olağandır; orada yalnız çıkış koduna bak. Faz ortancası farkı (≤ 0,5 puan) yalnız en az 60 geçişlik durağan aralıkta ölçüttür.
- Kısa örnek yanıltır: periyodik tepe yokken ortanca farkı > 0,5 puan ve geçiş < 60 ise araç SONUÇ satırına `(kısa örnek: çekimin tamamını ya da bolge= ile durağan alanı ölç)` ekler; çıkış kodu yine 0'dır. (pilot) Konuşan ve işaret eden karakterli 30 karede fark 0,66 puan çıktı; aynı karelerde `bolge=0,0,120,200` ile 0,05, çekimin tamamında (69 geçiş) 0,13 puan.
- Oran (tepe/orta) tek başına ölçüt değildir: ortanca %1'in altındayken yanıltır (yalnız ağzın oynadığı yakın planda oran 3,6, fark 0,36 puan çıktı). Tüm video üzerinde ölçülürse iyi render'da ≈ 1,1, titreyen render'da ≈ 3,2 idi.
- Işık katmanı titreme eklememeli: `isik=1` ve `isik=0` ortancaları ±0,1 puan içinde (ölçülen %0,66 ve %0,70).
- Hızlı kontrol: tam render'dan önce en az hareketli geniş plandan ve bir hareketli çekimden 30'ar ardışık kareyi AYRI bir klasöre al (`frames a a+29 kareler/test30`) ve ölç; her çekimde konuşma ya da jest varsa "sabit" diye en az hareketli geniş planı say.
