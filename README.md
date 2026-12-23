# KPSS & İş İlanları Takip (Sıfır AI Limitli Mobil PWA)

Karabük, İstanbul ve Türkiye geneli güncel KPSS tercihleri ile iş ilanlarını **hiç yapay zeka limiti harcamadan** ve **0 TL maliyetle** otomatik tarayıp telefona uygulama gibi yükleyebileceğiniz mobil web uygulaması (PWA).

## Ne Zaman Çalışır?
- **Pazartesi, Çarşamba ve Cuma saat 09:00 (`Europe/Istanbul`)** — GitHub Actions (`UTC 06:00`) üzerinde otomatik çalışır, bilgisayarınız kapalı olsa bile güncellenir.
- İsterseniz GitHub'da **Actions → KPSS & İş İlanları Tara → Run workflow** butonundan istediğiniz an manuel çalıştırabilirsiniz.

## Kimlere Göre Filtrelenir?
- **Ben (21 yaş):** KPSS P94 ~84 küsür, Düz Lise (`2001`), B sınıfı ehliyet, Bilgisayar Mühendisliği öğrencisi (öğrencilik şartı olan ilanlarda otomatik uyarı gösterir).
- **Abim (26 yaş):** KPSS P94 ~60 küsür, İmam Hatip Lisesi, Silahlı ÖGG kartı, SRC, Psikoteknik, aktif taksicilik (Diyanet ilanlarında DHBT notu düşer).
- **Kardeşim (17 yaş):** Meslek Lisesi Elektrik-Elektronik son sınıf (henüz mezun değil). Sadece staj/çıraklık/öğrenci ilanlarını doğrudan gösterir; mezuniyet sonrası takip edilecek elektrik/KPSS ilanları ayrı kutucukta gizlenir.
- **Şehir Filtresi:** Sadece **Karabük**, **İstanbul** ve **Türkiye Geneli**. Diğer illerin yerel ilanları otomatik elenir.

## 5 Dakikada Ücretsiz Kurulum (GitHub Pages + Telefon)

1. GitHub'da **Public** (ücretsiz GitHub Pages için önerilir) yeni bir repo açın — örneğin `kpss-ilan-takip`.
2. Bu klasördeki tüm dosyaları GitHub'a gönderin:
   ```bash
   git init
   git add .
   git commit -m "ilk kurulum"
   git branch -M main
   git remote add origin https://github.com/KULLANICI_ADINIZ/kpss-ilan-takip.git
   git push -u origin main
   ```
3. GitHub repo sayfasında:
   - **Settings → Pages → Build and deployment → Source:** `Deploy from a branch`, **Branch:** `main` / `/ (root)` seçip **Save** deyin.
   - **Settings → Actions → General → Workflow permissions:** `Read and write permissions` seçili olduğundan emin olun (tarayıcının `data/jobs.json` dosyasını güncelleyebilmesi için).
4. Birkaç dakika içinde uygulamanız şu adreste açılır:
   `https://KULLANICI_ADINIZ.github.io/kpss-ilan-takip/`
5. **Telefona Uygulama Gibi Yükleme:**
   - **Android (Chrome):** Linki açın → üstte çıkan **"Ekle"** bandına (veya sağ üst menü → **Ana ekrana ekle**) dokunun.
   - **iPhone (Safari):** Linki açın → **Paylaş** → **Ana Ekrana Ekle**.
   - Aynı linki abiniz ve kardeşinizle de paylaşabilirsiniz; herkesin `Başvuruldu` / `Kayıtlı` işaretlemeleri sadece kendi telefonunda saklanır.

## Bilgisayarda Yerel Test
```bash
python scripts/test_scrape.py   # Birim testleri (çevrimdışı)
python scripts/scrape.py        # Canlı tarama (internet gerekir)
python -m http.server 8000      # http://localhost:8000 adresinde önizleme
```

## Dosya Yapısı
- `index.html`, `styles.css`, `app.js` — Mobil öncelikli PWA arayüzü
- `sw.js`, `manifest.webmanifest`, `icons/` — Ana ekrana yükleme ve çevrimdışı önbellek
- `scripts/scrape.py` — Sadece Python standart kütüphanesiyle RSS/HTML tarayıcı ve filtreleme motoru
- `data/jobs.json` — Uygulamanın okuduğu güncel ilan listesi (GitHub Actions otomatik günceller)
- `data/manual_jobs.json` — İsterseniz elle sabit ilan eklemek için opsiyonel dosya
- `.github/workflows/scrape.yml` — Pzt/Çar/Cum 09:00 otomatik çalıştırma iş akışı

## Notlar
- `İŞKUR e-Şube`, `Kariyer.net`, `Eleman.net` gibi giriş/dinamik liste gerektiren siteler dışarıdan doğrudan kazınamadığı için uygulama içindeki **Siteler** sekmesinde tek tıkla filtrelenmiş resmi bağlantıları yer alır.
- Yeni bir ilan kaynağı eklemek için `scripts/scrape.py` içindeki `RSS_SOURCES` listesine URL eklemeniz yeterlidir.
