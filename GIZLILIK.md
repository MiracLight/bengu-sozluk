# Bengü gizlilik metni

Son güncelleme: 29 Aralık 2026. Bu metin Bengü'nün Windows ve Android uygulamalarını kapsar.

## Kısaca

Bengü hesap istemez, reklam göstermez, kullanım verisi toplamaz. Sözlük, çeviri, beyit araması, alıştırma ve Defterim
internet olmadan cihazınızda çalışır. Geliştiricinin sizden veri alan bir sunucusu yoktur.

## Cihazınızda kalanlar

Defterinize eklediğiniz kelimeler, notlarınız, çalışma kaydınız, arama geçmişiniz, ayarlarınız ve girdiyseniz kendi API anahtarınız
yalnız cihazınızda tutulur. Android'de sistemin yedeklemesi açıksa Defterim, Google hesabınızdaki uygulama yedeğine girer;
ayarlar ve API anahtarı bulut yedeğine konmaz. Android'de uygulamayı kaldırdığınızda cihazdaki veriler silinir.

## İnternet açıkken dışarıya gidebilenler

Aşağıdakiler yalnız ilgili ayar açıkken ve internet varken olur. Hepsi Ayarlar'dan kapatılabilir; "Okul kipi" hepsini birden kapatır.

| Ne gider | Kime | Ne zaman |
|---|---|---|
| Aradığınız ya da açtığınız kelime, çözümlediğiniz dize | Vikipedi, Vikisözlük, Vikikaynak, Vikisöz, Vikiveri | Kendiliğinden araştırma açıksa ya da "Araştır" dediğinizde |
| Sözlükte anlamı bulunmayan kelime ya da dize | Tavily, Firecrawl (genel web araması) | Aynı koşulda |
| Kelime, sözlükteki ipuçları, bulunan kaynak parçaları; Rehber sorunuzu anlayamadıysa sorunun metni | Kilo Code, LLM7.io, OVHcloud AI Endpoints ya da sizin seçtiğiniz yapay zekâ servisi | Yapay zekâ açıksa |
| Yeni sürüm denetimi (yalnız sürüm numarası sorulur) | GitHub | Yalnız Windows uygulamasında |

Bu servisler her internet bağlantısında olduğu gibi IP adresinizi görür ve gönderilenleri kendi kurallarına göre kayda alabilir.
Soru alanlarına kişisel bilgi yazmayın.

## Android izinleri

- **İnternet** ve **ağ durumu:** yukarıdaki araştırmalar için.
- Mikrofon izni istenmez. Sesle aramada telefonunuzdaki ses tanıma uygulaması açılır, Bengü'ye yalnız yazıya çevrilmiş metni verir.
  Sesin nasıl işlendiği o uygulamanın gizlilik kurallarına bağlıdır.
- Konum, rehber, kamera ve dosyalarınıza erişim istenmez. Kaydettiğiniz belgeler İndirilenler/Bengü klasörüne yazılır.

## Yapay zekâ metinleri

Yapay zekânın yazdığı metinler uyarıyla gösterilir. Android'de uyarının yanındaki "Bildir" düğmesi metni ekrandan kaldırır ve
isterseniz geliştiriciye bildirim göndermenizi sağlar. Bildirim herkese açık GitHub sayfasında yayımlanır.

## Çocuklar

Bengü okullarda da kullanılır. Öğrencilerle kullanırken Ayarlar'dan "Okul kipi"ni açmanızı öneririz: internet ve yapay zekâ bütünüyle
kapanır, kaba ve müstehcen maddeler gizlenir.

## İletişim

Sorularınız için: https://github.com/MiracLight/bengu-sozluk/issues
