# ÖRNEK İÇERİK — kendi videonda kullanma

Bu klasördeki dizi ("Pırıl", "Can", "Nadide"; bölümler "Dolma Gibi Babaanne" ve "Loş Dediysek"), senaryolar, yönetmen notları, `sesler.json` ve `okunus.json` yalnızca motorların nasıl çalıştığını gösteren özgün bir teknik örnektir.

- Kullanıcının videosuna karakter, replik, mekân ya da şaka olarak taşınmaz.
- "Yeni bölüm" isteği bu diziyi değil, kullanıcının `bolumler/` altındaki kendi dizisini kasteder.
- Motorlardan yalnız altyapı alınır (zamanlama, çizim/malzeme kurucular, rig, kamera, ışık, render kipleri); karakter kuran, poz veren ve ışık durumlarını yazan işlevler brife göre yeniden yazılır.

| Klasör | Motor | Görünüm |
|---|---|---|
| `2d_grease_pencil/` | `sahne_gp.py` — Blender Grease Pencil, Workbench | mürekkep çizgili kesme-kâğıt rig, ışık katmanı açık |
| `3d_gercekci/` | `sahne3d_gercekci.py` — Blender Cycles + OIDN | gerçekçi ışık ve malzeme, oyuncak/kukla düzeyinde karakterler |

Her klasörde motorun yanında örnek `timeline.json`, `retime.json`, `sesler.json`, `okunus.json` ve `yonetmen_notlari.md` durur; motor bunlarla olduğu gibi çalışır (deneme: `<bpy python> ornek/2d_grease_pencil/sahne_gp.py -- shots <klasör> w=360 h=640`).
