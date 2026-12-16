Minimal görünümdeki soru balonu yerini uyarı kulakçığına bıraktı.

## Yenilikler

- **Uyarı kulakçığı:** soru, izin, tekrar dene ya da dolan sınır olduğunda çubuğun altından çıkar.
- **Üzerine gelince açılır:** önce yana, sonra aşağı esner; ekranın alt yarısında yukarı doğru.
- **Oturuma git:** oturum satırına tıklayınca Claude uygulamasında o oturum açılır.
- **Dolan sınır:** 5 saatlik ya da haftalık sınır dolduğunda sıfırlanma saatiyle görünür.

## Güncelleme

Aşağıdaki `Source code (zip)` dosyasını indirip eskisinin üzerine çıkar, programı tepsiden kapatıp yeniden aç. Mod değişmedi.

## İlk kurulum (Windows)

1. `Source code (zip)` dosyasını kalıcı bir klasöre çıkar.
2. `kur.bat` dosyasına çift tıkla (Python 3 kurulu olmalı).
3. Modu kur:

```powershell
claude plugin marketplace add BayBaris/claude-usage-widget
```

```powershell
claude plugin install usage-bridge@claude-usage-widget
```

4. Claude uygulamasını kapatıp aç.

Ayrıntı ve kaldırma adımları README'de.
