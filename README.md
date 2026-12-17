[English](README.en.md)

# Claude Kullanımı Windows Aracı

![Python](https://img.shields.io/badge/Python-3-3776AB?style=for-the-badge&logo=python&logoColor=white) ![Dil](https://img.shields.io/github/languages/top/BayBaris/claude-usage-widget?style=for-the-badge) ![Windows](https://img.shields.io/badge/Windows-10%2F11-0078D4?style=for-the-badge) ![Yıldız](https://img.shields.io/github/stars/BayBaris/claude-usage-widget?style=for-the-badge) ![Lisans](https://img.shields.io/github/license/BayBaris/claude-usage-widget?style=for-the-badge) ![Son commit](https://img.shields.io/github/last-commit/BayBaris/claude-usage-widget?style=for-the-badge)

[![Sürüm](https://img.shields.io/github/v/release/BayBaris/claude-usage-widget?style=for-the-badge&label=%C4%B0ndir)](https://github.com/BayBaris/claude-usage-widget/releases/latest)

Claude Code limitlerini ve oturumlarını gösteren, her zaman üstte duran küçük bir Windows penceresi. "Sınırım ne kadar kaldı?" diye ayarlar sayfasını açmaktan yorulanlar için.

## 🍞 Hakkında

Uzun bir iş verip başka pencereye geçersin. Yirmi dakika sonra dönersin, Claude on dokuz dakikadır sana bir soru soruyordur. Bu pencere o bekleyişi kısaltmak için var.

- 5 saatlik ve haftalık sınır, sıfırlanma saatleri ve 5 saatlik sınır için "bu gidişle ne zaman dolar" tahmini
- Son oturumlar: çalışıyor (yeşil), bitti (mavi), soru ya da izin bekliyor (turuncu), tekrar dene (kırmızı)
- Bekleyen bir şey olunca çubuğun altından bir kulakçık çıkar; satırına tıklarsan Claude uygulamasında o oturum açılır
- Oturumun token, önbellek isabeti, aktif süre ve satır sayıları; toplamlar günlük, haftalık, aylık ve tüm zamanlar
- Türkçe ve İngilizce arayüz

## Görseller

| Minimal | Üzerine gelince | Kompakt |
| --- | --- | --- |
| ![Minimal görünüm](Media/mini.png) | ![Açık uyarı kulakçığı](Media/mini-open.png) | ![Kompakt görünüm](Media/compact.png) |

| Tam: oturum | Tam: haftalık toplam | Tam: aylık toplam |
| --- | --- | --- |
| ![Oturum görünümü](Media/full-session.png) | ![Haftalık toplam](Media/full-week.png) | ![Aylık toplam](Media/full-month.png) |

## Peki bunun farkı ne?

Üç şey bu pencereyi benim için ayırıyor.

- **Kimlik bilgine dokunmaz.** Claude'un giriş anahtarını okumaz, ağa çıkmaz. Bütün veri bilgisayarındaki dosyalardan gelir.
- **Limit ve oturumlar tek yerde.** Sınırın ne kadar kaldığını, hangi oturumun çalıştığını ve hangisinin seni beklediğini aynı pencereden görürsün.
- **Bekleyene tek tıkla gidersin.** Soru ya da izin bekleyen oturum kulakçıkta görünür; tıklayınca Claude uygulamasında o oturum açılır.

Bir bedeli var: anahtarı okumadığı için limit verisi ancak Claude Code çalışıp gönderdiğinde tazelenir. Sen uyurken o da uyur.

## Kurulum

Gerekenler: Windows, [Python 3](https://www.python.org/downloads/) ve güncel Claude Code (2.1.348 ile denendi).

### 1. Pencere

1. [Releases](https://github.com/BayBaris/claude-usage-widget/releases) sayfasından `Source code (zip)` dosyasını indir ve kalıcı bir klasöre çıkar.
2. `kur.bat` dosyasına çift tıkla.

Betik PySide6'yı kurar, masaüstüne kısayol ekler ve pencereyi açar. Claude Code ayarlarında `statusLine` yoksa bir tane ekler (eski dosya `settings.json.yedek` olarak saklanır), varsa dokunmaz. Klasörü sonradan taşırsan betiği yeniden çalıştır.

### 2. Mod (usage-bridge)

Masaüstü uygulamasında limitlerin canlı gelmesi ve izin bekleyen oturumun görünmesi için gerekir. Terminalde:

```powershell
claude plugin marketplace add BayBaris/claude-usage-widget
```

```powershell
claude plugin install usage-bridge@claude-usage-widget
```

Sonra Claude uygulamasını kapatıp aç.

### Bilgisayarla birlikte açılsın

`Win+R` ile `shell:startup` yaz ve masaüstündeki "Claude Kullanim" kısayolunu açılan klasöre kopyala.

### Kaldırma

Modu `claude plugin uninstall usage-bridge@claude-usage-widget` ile kaldır, kısayolları sil, `~/.claude/settings.json` içinden `statusLine` satırını çıkar.

## Kullanım

| Ne | Nasıl |
| --- | --- |
| Göster / gizle | Ctrl+Alt+K ya da tepsi simgesi |
| Taşı | Boş bir yerinden sürükle |
| Dili değiştir | Sol üstteki gösterge simgesi |
| Bekleyen işleri gör | Minimal görünümde kulakçığın üzerine gel |
| Son yazdığın oturuma dön | Kalp simgesi |

## Bilinen sınırlar

- 10 dakikadan uzun süren tek bir komutta oturum erken "bitti" görünebilir. Sabırsız bir pencere.
- İzin verilen komut uzun sürerse nokta, komut bitene kadar turuncu kalır.
- "Tekrar dene" satırı, oturum yeniden yazılana ya da arşivlenene kadar listede durur.
- Oturuma gitme, uygulamanın belgelenmemiş bir bağlantı adresini kullanır; bir güncellemeyle bozulabilir.
- Yalnızca Windows'ta denendi.

## 🍞 Teknik Bilgiler

- Python ve PySide6 ile tek dosyalık pencere
- Veri `~/.claude` altındaki oturum dosyalarından okunur
- `usage-bridge`, limitleri ve izin bekleyen oturumu dosyaya yazan küçük bir Claude Code modu (TypeScript)
- Açılma animasyonları ekran yenileme hızında çizilir; canlı arayüz her karede yeniden yerleşmediği için yazılar titremez
- Mod testi: `claude plugin test usage-bridge`

## Lisans

[MIT](LICENSE). Bu proje Anthropic ile bağlantılı değildir.

## 💃 Benimle İletişim

[![GitHub](https://img.shields.io/badge/GitHub-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/BayBaris) [![LinkedIn](https://img.shields.io/badge/LinkedIn-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/baybarisk) [![Instagram](https://img.shields.io/badge/Instagram-E4405F?style=for-the-badge&logo=instagram&logoColor=white)](https://www.instagram.com/baybarisk/)

Barış Karakaya · Bilgisayar Mühendisi · Game Designer · Gamification
