# TCS34725 Renk Sensörü Kalibrasyon Projesi

## GÖREV

Bu projede TCS34725 RGBC renk sensörü ile 10 adet renkli pad okunuyor.
Sensöre bir pad gösterildiğinde, sınıflandırıcı doğru pad numarasını söylemeli.

Şu an beyazlar ve turuncular birbirine karışıyor:
- PAD2, PAD8, PAD9, PAD10: BEYAZ (birbirine karışıyor)
- PAD5, PAD6: TURUNCU (birbirine karışıyor)

## OTONOM DÖNGÜ PROTOKOLÜ

Bu proje CLOSED LOOP mühendisliği ile çalışır. Sen bir döngüdesin.
Döngüden çıkmanın TEK yolu: doğrulama başarısı.

### Döngü Adımları

1. **DISCOVERY** — Mevcut durumu keşfet
   - `python3 calibration_reader.py --read 50` çalıştır
   - Sensörün ne gördüğünü oku
   - Mevcut .ino kodundaki PAD_RATIO_Q15 tablosunu oku
   - Hangi pad'lerin birbirine karıştığını tespit et

2. **PLANNING** — Ne yapılacağını planla
   - Okunan RGBC verileriyle mevcut Q15 merkezlerini karşılaştır
   - Sapma miktarını hesapla
   - Hangi değerlerin değişmesi gerektiğine karar ver
   - Gerekirse algoritmayı değiştirmeyi planla (sadece Q15 tablosu yetmeyebilir)

3. **EXECUTION** — İşi yap
   - pisutest-renk-sensoru-kalibre-kod.ino dosyasını düzenle
   - Q15 değerlerini, eşikleri, algoritmayı değiştir
   - `arduino-cli compile --fqbn arduino:avr:uno .` ile derle
   - `arduino-cli upload --fqbn arduino:avr:uno --port /dev/ttyUSB0 .` ile yükle

4. **VERIFICATION** — Sonucu doğrula
   - `python3 calibration_reader.py --verify PAD_X` çalıştır
   - Exit code 0 = BAŞARI → bu pad için döngüden çık
   - Exit code 1 = BAŞARISIZ → devam et

5. **ITERATION** — Başarısızsa döngüye geri dön
   - NEDEN başarısız olduğunu analiz et
   - Önceki denemeden ne öğrendiğini not et
   - Farklı bir yaklaşım dene
   - Adım 1'e dön

### KRİTİK KURALLAR

- İterasyon limiti YOK. Çözene kadar devam et. Asla durma.
- "Manuel müdahale gerekli" diye çıkış YAPMA. Çözümü SEN bul.
- Tek başarı koşulu: `calibration_reader.py --verify PAD_X` exit code 0
- Aynı yaklaşımı tekrar deneme. Her iterasyonda farklı şey dene.
- Kodu değiştirmekten korkma: Q15 tablosu, algoritma, kazanç, entegrasyon süresi, ne gerekiyorsa.
- Her compile+upload sonrası 2 saniye bekle (Arduino reset).

## SENSÖR BİLGİLERİ

- Çip: TCS34725 (I2C, adres 0x29)
- Entegrasyon: 50ms, Kazanç: 16X
- LED: Pin 2 (aktif HIGH)
- Arduino: Uno clone (CH340), /dev/ttyUSB0, 115200 baud
- FQBN: arduino:avr:uno

## DOSYALAR

- `pisutest-renk-sensoru-kalibre-kod.ino` — Ana Arduino kodu (BUNU DEĞİŞTİR)
- `calibration_reader.py` — Sensör okuma ve doğrulama aracı
- `deep-research-report.md` — Algoritma araştırma raporu (referans)

## ARAÇLAR

```bash
# Veri topla (50 okuma)
python3 calibration_reader.py --read 50

# Doğrula (20 okuma, hepsi PAD_X mi?)
python3 calibration_reader.py --verify PAD_X

# Derle
arduino-cli compile --fqbn arduino:avr:uno .

# Yükle
arduino-cli upload --fqbn arduino:avr:uno --port /dev/ttyUSB0 .
```
