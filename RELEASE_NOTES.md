Kompakt görünüm artık işini görüyor: ilgi bekleyen oturumlar orada listeleniyor ve tıklayınca Claude uygulamasında açılıyor. Minimal çubuk da yeniden tasarlandı.

## Yenilikler

- **Kompaktta oturum listesi:** limitlerin altında "İlgi bekleyenler" çıkıyor. Soru, izin ya da tekrar deneme bekleyen oturumlar listelenir, satıra tıklayınca oturum Claude uygulamasında açılır. Bekleyen yoksa liste görünmez.
- **Minimal ↔ kompakt animasyonu:** çubuk yerinde kalıp kart gibi uzuyor, geri dönerken kısalıyor. Ekranın altındaysa kart yukarı doğru açılıyor.
- **Yeni minimal çubuk:** "5s %37" ve "7g %5" haplarının arkası kullanılan oran kadar doluyor. %70'ten sonra turuncu, %90'dan sonra kırmızı. Hapın üzerine gelince kullanılan miktar ve sıfırlanma zamanı görünür.

## Güncelleme

`Source code (zip)` dosyasını indirip eskisinin üzerine çıkar, programı tepsiden kapatıp yeniden aç. Mod bu sürümde değişmedi, onu güncellemene gerek yok.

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
