[English](README.en.md)

# Claude Kullanımı Windows Aracı

![Python](https://img.shields.io/badge/Python-3-3776AB?style=for-the-badge&logo=python&logoColor=white) ![Dil](https://img.shields.io/github/languages/top/BayBaris/claude-usage-widget?style=for-the-badge) ![Windows](https://img.shields.io/badge/Windows-10%2F11-0078D4?style=for-the-badge) ![Yıldız](https://img.shields.io/github/stars/BayBaris/claude-usage-widget?style=for-the-badge) ![Lisans](https://img.shields.io/github/license/BayBaris/claude-usage-widget?style=for-the-badge) ![Son commit](https://img.shields.io/github/last-commit/BayBaris/claude-usage-widget?style=for-the-badge)

Claude Code plan limitlerini ve oturumlarını, Claude arayüzünü açmadan gösteren, her zaman üstte duran küçük bir Windows penceresi.

| Minimal | Üzerine gelince | Kompakt |
| --- | --- | --- |
| ![Minimal görünüm](Media/mini.png) | ![Açık uyarı kulakçığı](Media/mini-open.png) |

![Kompakt görünüm](Media/compact.png)

| Tam: oturum | Tam: haftalık toplam | Tam: aylık toplam |
| --- | --- | --- |
| ![1](Media/full-session.png) | ![2](Media/full-week.png) | ![3](Media/full-month.png) |

## 🍞 Hakkında

- 5 saatlik ve haftalık limit yüzdesi, sıfırlanma saatleri ve gidişata göre dolma tahmini
- Üç görünüm: minimal, kompakt, tam
- Minimal görünümde uyarı kulakçığı: soru, izin, tekrar dene ya da dolan sınır olduğunda çıkar, üzerine gelince açılır; oturum satırına tıklayınca Claude uygulamasında o oturuma gider
- Oturum listesi: çalışıyor (yeşil), bitti (mavi), soru ya da izin bekliyor (turuncu), tekrar dene (kırmızı)
- Token, önbellek isabeti, aktif süre ve satır sayıları; günlük, haftalık, aylık ve tüm zamanlar
- Alt kenara yakınken yukarı açılır
- Ctrl+Alt+K ya da tepsi simgesiyle göster / gizle

Her şey yereldir: kimlik bilgisi okunmaz, ağ isteği yapılmaz. Arayüz Türkçe ve İngilizce; sol üstteki simgeye tıklayınca dil değişir.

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

## Bilinen sınırlar

- 10 dakikadan uzun süren tek bir komutta oturum erken "bitti" görünebilir.
- İzin verilen komut uzun sürerse nokta, komut bitene kadar turuncu kalır.
- "Tekrar dene" satırı, oturum yeniden yazılana ya da arşivlenene kadar listede durur.
- Yalnızca Windows'ta denendi.

## 🍞 Teknik Bilgiler

| Parça | Görevi |
| --- | --- |
| `claude_kullanim.py` | Python + PySide6 pencere; `~/.claude` altındaki oturum dosyalarını okur |
| `usage-bridge/` | Claude Code modu (TypeScript); limitleri ve izin bekleyen oturumu dosyaya yazar |
| `.claude-plugin/marketplace.json` | Modun GitHub'dan kurulmasını sağlar |

Mod testi: `claude plugin test usage-bridge`

## Lisans

[MIT](LICENSE). Bu proje Anthropic ile bağlantılı değildir.

## 💃 Benimle İletişim

[![GitHub](https://img.shields.io/badge/GitHub-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/BayBaris) [![LinkedIn](https://img.shields.io/badge/LinkedIn-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/baybarisk) [![Instagram](https://img.shields.io/badge/Instagram-E4405F?style=for-the-badge&logo=instagram&logoColor=white)](https://www.instagram.com/baybarisk/)

Barış Karakaya · Bilgisayar Mühendisi · Game Designer · Gamification
