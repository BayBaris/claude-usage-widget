İç içe oturumlar artık gözden kaçmıyor: alt ajan izin isteyince pencerede ayrı satır olarak görünür.

## Yenilikler

- **Alt ajan satırı:** ana oturum ve alt ajan aynı anda izin isteyince ikisi de görünür. Alt ajan `Oturum adı › ajan türü` olarak listelenir.
- **Mod düzeltmesi:** izin işaretleri artık ana oturum ve alt ajan için ayrı tutuluyor, biri ötekini ezmiyor.
- **Oturum tekrarı:** uygulamanın yeni dosyada sürdürdüğü oturum listede iki kez görünmüyor.

## Güncelleme

1. `Source code (zip)` dosyasını indirip eskisinin üzerine çıkar, programı tepsiden kapatıp yeniden aç.
2. **Modu da güncelle**, çünkü düzeltmenin yarısı onda:

```powershell
claude plugin marketplace update claude-usage-widget
```

```powershell
claude plugin update usage-bridge@claude-usage-widget
```

3. Claude uygulamasını kapatıp aç.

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
