# Bengü Android

Bilgisayar sürümüyle aynı Python çekirdeği (`sunucu.py`, `cekirdek/`) ve aynı arayüz (`ui/`) telefonda çalışır.
[Chaquopy](https://chaquo.com/chaquopy/) Python'u uygulamanın içine koyar, sunucu yalnız 127.0.0.1'i dinler, Kotlin kabuk sayfayı WebView'de açar.

| Dosya | İşi |
|---|---|
| `app/src/main/java/…/AnaEtkinlik.kt` | Ekran, geri tuşu, "Bengü'de ara", paylaşılan metin, kısayollar, sesle arama |
| `…/Motor.kt`, `…/Paket.kt` | İlk açılışta sözlüğü kurar, Python'u ve anlam modelini başlatır |
| `…/Kopru.kt` | Sayfanın telefondan istedikleri: paylaşma, dosya kaydetme, pano, yazdırma, seslendirme |
| `…/GununKelimesi.kt` | Ana ekran aracı |
| `app/src/main/python/bengu_android.py` | Python tarafının başlatıcısı ve öz testi |
| `app/src/main/python/bengu_bolucu.py` | Anlam modelinin metin bölücüsü (saf Python; `tokenizers` ile aynı sonucu verir) |
| `../ui/android.css`, `../ui/android.js` | Telefon düzeni; yalnız uygulamada yüklenir |
| `araclar/hazirla.py` | Pakete girecek dosyaları hazırlar |
| `araclar/imzala.sh` | İmzasız APK ve AAB'yi imzalar |
| `magaza/` | Mağaza sayfasının metinleri ve görselleri |

## Kararlar

- **Anlam modeli** telefonda multilingual-e5-small'dur (118 MB). `testler/anlam_testi.py --kor` ile isabet@5 %69, bilgisayardaki e5-base ile %66.
- Model ve anlam dizini paketin içinden okunur, kopyalanmaz. Yalnız veritabanı ilk açılışta açılır (~400 MB).
- Sunucuya her açılışta değişen bir anahtar çerezi olmadan ulaşılamaz; telefondaki öteki uygulamalar sözlüğü ve Defterim'i okuyamaz.
- Defterim bulut yedeğine girer, `ayarlar.json` (API anahtarı) girmez.
- Yayımlanan pakette yalnız arm64-v8a vardır. Sanal telefon için `-Pabi=x86_64` ile derlenir.
- ONNX Runtime 1.28'dir. Sonraki Android sürümleri Microsoft'a kullanım verisi gönderen bir parça içerir; Bengü veri göndermez, yükseltmeyin.

## Derleme

```
python araclar/indir.py && python araclar/aktar.py && python araclar/vektor.py e5-small
python android/araclar/hazirla.py          # Python 3.13
python android/testler/paket_testi.py
cd android && ./gradlew assembleDebug       # JDK 17, Android SDK 36
python android/testler/sanal_telefon.py android/app/build/outputs/apk/debug/app-debug.apk
```

[GitHub Actions](../.github/workflows/android.yml) bunların hepsini yapar, sanal telefonda dener ve **imzasız** APK ile AAB'yi bırakır.
İmza anahtarı depoda ve Actions'ta bulunmaz: paketler indirilip `araclar/imzala.sh` ile imzalanır. Anahtar kaybolursa kurulu
uygulamalar güncellenemez, yedeği saklanmalıdır.

Aynı sürüm mağazaya yeniden yüklenecekse `-PkodEki=1` (2, 3 …) ile sürüm kodu artırılır.
