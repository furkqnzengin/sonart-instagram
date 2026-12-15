# Sonart Akademi – Instagram otomatik paylaşım

@sonartakademi hesabında 16 Aralık 2026 – 12 Mart 2027 arası her gün 1 post (10:00) ve 1 story (12:00) paylaşılır.

- `plan.json`: tarih tarih post ve story planı, post açıklamaları
- `publish.py`: paylaşım betiği (`python3 publish.py status|post|story [--dry]`)
- `*.jpg`: görseller (Instagram bunları bu herkese açık adresten çeker)

Anket/soru story'leri (13 adet) planda yok; çıkartma eklenmesi gerektiği için elle paylaşılır.
Erişim anahtarı bu depoda değildir; GitHub → Settings → Secrets → Actions altında `IG_TOKEN` olarak saklıdır. Paylaşımları `.github/workflows/paylas.yml` yapar; Actions sekmesinden elle de çalıştırılabilir.
