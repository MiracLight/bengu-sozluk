<p align="center"><img src="paket/bengu-512.png" width="128" alt="Bengü"></p>

<h1 align="center">Bengü — Türkçenin Ebedî Sözlüğü</h1>

<p align="center">
Türkiye Türkçesi, Osmanlı Türkçesi ve Eski Türkçe için bilgisayarınızda, <b>internet olmadan</b> çalışan sözlük ve edebiyat aracı.<br>
Öğrenciler, öğretmenler, edebiyatçılar ve akademisyenler için.
</p>

<p align="center">
<a href="https://github.com/MiracLight/bengu-sozluk/releases/latest"><b>⬇ Windows için indir</b></a> ·
<a href="#özellikler">Özellikler</a> · <a href="#kaynaklar-ve-lisanslar">Kaynaklar</a> · <a href="#geliştirme">Geliştirme</a>
</p>

<table>
<tr>
<td><img src="docs/ekran/ana.jpg" alt="Ana sayfa: günün kelimesi, deyimi ve beyti"></td>
<td><img src="docs/ekran/madde.jpg" alt="Madde sayfası: Arap harfli yazılış, tanımlar ve tanık beyit"></td>
</tr>
<tr>
<td><img src="docs/ekran/rehber.jpg" alt="Rehber: beyit dizesinin kelime kelime çözümlemesi"></td>
<td><img src="docs/ekran/alistirma.jpg" alt="Alıştırma: Arap harfli kelimeyi okuma sorusu"></td>
</tr>
</table>

---

## Kurulum

1. [Son sürüm sayfasından](https://github.com/MiracLight/bengu-sozluk/releases/latest) `Bengu-Kurulum-x.y.z.exe` dosyasını indirin.
2. Çift tıklayın, **İleri → Kur** deyin. Yönetici izni ve başka hiçbir program gerekmez (Windows 10 / 11).
3. Masaüstündeki **Bengü** simgesiyle açın.

> Kurulum dosyası kod imzası taşımadığı için Windows SmartScreen ilk açılışta uyarı gösterebilir:
> **Ek bilgi → Yine de çalıştır** deyin.
>
> Virüsten koruma programınız dosyayı engellerse programı kapatmayın. Dosyanın SHA-256 özetini sürüm sayfasındakiyle
> karşılaştırın; aynıysa yanlış algılama olarak üreticiye bildirin (Kaspersky: [opentip.kaspersky.com](https://opentip.kaspersky.com)).

### Android

Bengü'nün Android uygulaması aynı sözlüğü telefonda, internet olmadan açar (Android 7 ve sonrası, 64 bit ARM; yaklaşık 850 MB boş yer).
Telefona özgü olarak alt menü, sesle arama, başka uygulamada seçilen kelimeyi **Bengü'de ara**, paylaşma, sistemin gece görünümü,
yazdırma ve **günün kelimesi** ana ekran aracı vardır. Derleme, imza ve deneme: [android/BENIOKU.md](android/BENIOKU.md).

## Özellikler

- **540.000'i aşkın madde, 490.000'i aşkın ayrı başlık**, hepsi açıklamalı: kelimeler, 10.000'i aşkın deyim ve atasözü, 62.000'i aşkın eser, kişi, kurum, yapı ve yer adları, Türk lehçelerinden 23.000'i aşkın kelime, Devellioğlu'nun lügatindeki 31.000'i aşkın Osmanlıca kelime ve tamlama başlığı; Arap harfli (Osmanlıca) yazılışlar, Göktürk harfli Eski Türkçe kayıtlar
- **Her tanımın kaynağı ayrı gösterilir** — hangi bilginin hangi sözlükten geldiği, lisansıyla birlikte
- **Osmanlıca ⇄ Türkçe karşılık bulucu** — "savaş" → harp حرب, cenk جنك, cidal جدال …; Latin ya da Arap harfiyle
- **Edebî metinlerde tanık** — Orhun Yazıtları'ndan Tanzimat sonrasına 5.400'ü aşkın metin, 150.000'i aşkın satır; dönem ve yazara göre süzme
- **Beyit sayfası** — 45.000'e yakın beyit ve kıtada yazarken arama:
  - Eksik, yanlış ya da sırası karışık hatırlanan dizeyi bulur; eski yazılışı kendisi eşler (*dedikleri* → *didükleri*)
  - *Anlamca yakın*: "sevgilinin saçı" yazınca zülf, gîsû, yâr, cânân geçen beyitler
  - Dize sonuna (kafiye, redif), şaire, döneme, geleneğe ve vezne göre süzme
  - Her beyitte kelime kelime açıklama, şiir geleneğindeki benzetmeler (gül ile bülbül, Cem'in kadehi), şiirdeki yeri ve benzer söyleyişler
- **Rehber** — sorunuzu kendi cümlenizle sorun:
  - *"kibir anlamına gelen kelimeler"*, *"sabırla ilgili atasözleri"*
  - *"Divan şiirinde ayrılık temalı beyitler"* → hicrân, firâk, firkat geçen beyitler
  - *"çözümle: Bir safâ bahşedelim gel şu dil-i nâşâde"* → kelime kelime çözümleme
  - *"gül ile kafiyeli kelimeler"*, *"kitabın kökeni nedir"*, *"aşk ile sevda arasındaki fark"*, *"Fuzûlî kimdir"*
  - Sohbet havasında ya da yarım hatırlanan sorular: *"damlaya damlaya bir şey oluyordu ya, neydi"*, *"Kürk Mantolu bir kitap vardı kimindi"*, *"aklımda bir beyit var ama eksik: …"*
  - Kapsam seçimi: Hepsi · Kelime · Osmanlıca karşılık · Deyim / atasözü · Beyit veya cümle ara · Sanat / terim · Yazar / eser
- **360'ı aşkın yazarın** kısa biyografisi, önemli eserleri ve derlemdeki metinleri; **200'ü aşkın edebî sanat, nazım biçimi ve terim**
- **Anlamı henüz olmayan maddeler için** bugünkü yazılışla eşleştirme (garb → garp, kalb → kalp, ahd → ahit) ve kelimenin parçalarından, sözlükteki akrabalarından kanıta dayalı çıkarım
- **Anında internet araması** — internet varken anlamı olmayan ya da sözlükte bulunmayan kelime Vikisözlük, Vikipedi, Vikiveri, Vikisöz, Vikikaynak, Redhouse 1890 ve gerekirse genel web'de **aynı anda** aranır; her kaynağın yanıtı geldiği anda ekrana düşer, yapay zekâ özeti kaynak numaralarıyla yazıldıkça görünür. Anlamı bilinen kelimelerde ve arama sonuçlarında ansiklopedi ve söz kaynaklarından kısa bilgi gelir. Ayarlar'dan kapatılabilir
- **Hızlı ve hoşgörülü arama** — yazdıkça açılan öneriler (Arap harfli yazılış ve anlamla), yazım yanlışında doğrusunu önerme
  ("muhabet" → muhabbet), çekimli biçimden köke gitme
- **Atölye** — şiirin veznini, takti'ini, kafiye ve redifini, nazım biçimini kurallarla bulma; Latin harfli cümleyi Osmanlı
  yazısına, Arap harfli metni okunuşuna çevirme; ebced hesabı ve tarih düşürme; Miladî, Hicrî ve Rumî takvim çevirici
- **Kelimenin yolculuğu ve haritası** — kelimenin yüzyıllara göre kullanım sıklığı, en eski tanığı, onu en çok anan şairler ve
  aynı beyitte en çok birlikte geçtiği kelimeler; yazar sayfalarında şairin **söz varlığı** (köken dağılımı, ona özgü kelimeler,
  ölçüleri, dili en yakın şairler)
- **Paylaşım kartı** — beyit ve kelimeleri tezhip çerçeveli bir görsel (PNG) olarak indirme ya da kopyalama
- **Osmanlıca alıştırma** — yazıyı okuma, doğru yazılışı seçme ve anlam soruları; başlangıç (189 tanıdık kelime),
  ileri (Kanar lügatinden) ve Defterim düzeyleri; yanlış bilinenleri deftere ekleme; elifba tablosu
- **Kaynak gösterme** — madde, metin ve örnek beyit için İSNAD, APA, MLA, Chicago, BibTeX ve RIS künyesi; her sözlük kaynağı kendi
  künyesiyle, doğrulanması gereken bilgi (baskı yılı, sayfa) uyarısıyla verilir
- **Derlem taraması** — bir kelimenin edebî metinlerdeki bütün geçişleri iki yandaki bağlamıyla; yüzyıl, yazar ve geleneğe göre süzme,
  on bin kelimedeki sıklık, birlikte geçtiği kelimeler, CSV indirme
- **Ders araçları** — yapıştırılan metnin sözlükçesi; kelimelerden eşleştirme, test, boşluk doldurma, Osmanlıca okuma ve cümle kurma
  bölümlü çalışma kâğıdı ve yanıt anahtarı; yazdırma ve Word (.docx) olarak indirme
- **Okul kipi** — [aşağıda](#okullarda-kullanım)
- **Defterim** — kelimelere not, aralıklı tekrarla gelen çalışma kartları, yazdırma, kopyalama, tablo (CSV) indirme,
  yedek alma ve geri yükleme
- **Günün seçkileri**, madde sayfasını yazdırma ya da PDF yapma, Osmanlıca klavye
- **Kolay kullanım** — gece görünümü, geri / ileri düğmeleri, son bakılanlar, klavye kısayolları (<kbd>/</kbd> arama,
  <kbd>1</kbd>–<kbd>4</kbd> alıştırma yanıtı), uygulama içi Yardım sayfası

### Okullarda kullanım

Ayarlar'daki **okul kipi** açılınca Bengü internete hiç çıkmaz, yapay zekâ kapanır, kaba ve müstehcen sözlük maddeleri gizlenir.
**Ortak bilgisayar** seçeneğinde Defterim ve geçmiş diske yazılmaz, Bengü kapanınca silinir. Bilgi işlem sorumlusu ikisini de
kurulumda seçebilir; o zaman öğrenci Ayarlar'dan değiştiremez. Bütün kullanıcılar için sessiz kurulum:

```
Bengu-Kurulum-x.y.z.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /ALLUSERS /TASKS="masaustu,okul,ortak"
```

Edebî metinler süzülmez: dizeler kaynağındaki gibi gösterilir. Süzgeç kelime listesine dayanır, bütün uygunsuz sözleri yakaladığı
garanti edilemez; gözden kaçanı lütfen bildirin.

### Yapay zekâ hakkında

Rehber'deki anlam modeli ([multilingual-e5-base](https://huggingface.co/intfloat/multilingual-e5-base)) tamamen
bilgisayarınızda çalışır ve internete veri göndermez. **Bu model tanım ya da metin üretmez**: anlamca yakın
kayıtları bulmaya yardım eder; gösterilen her bilgi kaynağı belli bir sözlük kaydı ya da beyittir.

**Yapay zekâ tahmini** anlamı sözlükte olmayan maddeler içindir; Rehber ayrıca araştırma kaynaklarını özetlemek ve
anlayamadığı bir soruyu yorumlamak için de yapay zekâya başvurabilir. Varsayılan olarak
anahtar gerektirmeyen ücretsiz, açık servisler (Kilo Code, LLM7.io, OVHcloud AI Endpoints) sırayla denenir; kullanıcı
Ayarlar'dan kendi API anahtarını (Claude ya da OpenAI uyumlu bir servis) girebilir ya da yapay zekâyı tamamen kapatabilir.
Yanıt “yapay zekâ ile oluşturuldu, gerçeği yansıtmayabilir” uyarısıyla gösterilir ve sözlüğe kaydedilmez.

### Gizlilik

Tam metin: [GIZLILIK.md](GIZLILIK.md).

Sözlük, çeviri, tanıklar, alıştırma ve Defterim bilgisayarınızda çalışır; hesap istenmez, kullanım verisi toplanmaz.
İnternet varken ve ilgili ayar açıkken dışarıya şunlar gidebilir: yeni sürüm denetimi; Rehber'in çevrimiçi araştırmasında
aranan ya da açılan kelime veya dize (Vikimedya siteleri; sözlükte anlamı yoksa genel web araması da: varsayılanı anahtarsız
Tavily, yedeği Firecrawl); yapay zekâya kelime, sözlükteki ipuçları, bulunan kaynak parçaları ve anlaşılamayan sorunun
metni. Ücretsiz servisler gönderilenleri kayda alabilir. Kendiliğinden arama, bütün çevrimiçi kaynaklar ve yapay zekâ Ayarlar'dan
ayrı ayrı kapatılabilir.

## Kaynaklar ve lisanslar

| Bileşen | Kaynak | Lisans |
|---|---|---|
| Uygulama kodu | bu depo | [MIT](LICENSE) |
| Türkçe ve Osmanlıca maddeler | [Türkçe Vikisözlük](https://tr.wiktionary.org) ([kaikki.org](https://kaikki.org) çıkarımı) | CC BY-SA 4.0 |
| Osmanlıca yazılış, köken, Eski Türkçe | [İngilizce Vikisözlük](https://en.wiktionary.org) (kaikki.org çıkarımı) | CC BY-SA 4.0 |
| Kavram, eser, kişi, kurum, yapı ve yer maddeleri | [Türkçe Vikipedi](https://tr.wikipedia.org) (ilk cümle ve eser adları) | CC BY-SA 4.0 |
| Tanık metin derlemi | [Türkçe Vikikaynak](https://tr.wikisource.org) | Kamu malı / CC BY-SA 4.0 |
| Ek atasözü ve deyimler | [Türkçe Vikisöz](https://tr.wikiquote.org) | CC BY-SA 4.0 |
| Örnek maddeler, yazar biyografileri, edebî sanatlar | Bengü derlemesi (`veri/derleme/`) | CC BY-SA 4.0 |
| Osmanlıca kelimelerin İngilizce açıklamaları (seçme) | Redhouse, *A Turkish and English Lexicon* (1890), [Internet Archive](https://archive.org/details/redhouse-a-turkish-and-english-lexicon-1890) | Kamu malı |
| Osmanlıca kelime listesi | Ferit Devellioğlu, *Osmanlıca-Türkçe Ansiklopedik Lûgat* | Yalnız başlık |
| Osmanlıca maddelerin tanımları | Mehmet Kanar, *Osmanlı Türkçesi Sözlüğü*; Ferit Devellioğlu, *Osmanlıca-Türkçe Ansiklopedik Lûgat* | Telif hakkı eser sahiplerine aittir ([ayrıntı](VERI_LISANSI.md)) |
| Anlam modeli | intfloat/multilingual-e5-base | MIT |
| Yazı tipleri | EB Garamond, Amiri, Cinzel Decorative, Noto Sans Old Turkic | SIL OFL 1.1 |

Ayrıntılar: [VERI_LISANSI.md](VERI_LISANSI.md). Tanık derlemine yalnız ölümünün üzerinden 70 yıl geçmiş yazarların
eserleri alınmıştır.

**Bilinen sınırlar:** Madde sayısının yaklaşık 80.000'i Vikisözlük'teki çekimli biçimlerdir (“… fiilinin … çekimi”).
Yapay zekâ yardımıyla yazılan ve “Bengü açıklaması” etiketi taşıyan yaklaşık 16.500 kısa açıklama uzman denetiminden
geçmemiştir; bunların yaklaşık 4.200'ü bir kez daha yapay zekâyla okunup bulunan yanlışlar düzeltilmiştir, bu bir uzman denetimi
değildir. Madde sayfası her tanımı kimin yazdığını ve aynı anlamın başka hangi sözlükte de bulunduğunu söyler; ikincisi metin
karşılaştırmasıyla bulunur. Devellioğlu ve Kanar tanımları taranmış metinden aktarılmıştır, tek tük okuma yanlışı kalmış olabilir;
alıntı yapmadan önce basılı nüshaya bakın. Vikisözlük kayıtlarındaki dönem bilgisi kelimenin kökenine göre otomatik atanır; bazı köken ve
Arap harfli yazılış eşleştirmeleri hatalı olabilir. Kāmûs-ı Türkî ve Redhouse sözlüklerinin mevcut makine okumaları
akademik kullanıma yetecek doğrulukta olmadığından henüz eklenmemiştir.

## Geliştirme

```powershell
pip install -r gereksinimler.txt pyinstaller
python araclar/indir.py          # ham kaynaklar ve model (~250 MB)
python araclar/aktar.py          # veri/bengu.db (~3 dk)
python araclar/dogruluk.py       # veri denetimi (aktar.py sonunda da çalışır)
python araclar/vektor.py         # veri/vektor.npz (~3 dk)
python testler/rehber_testi.py   # doğruluk testi
python testler/beyit_testi.py    # beyit araması (veritabanı gerektirmez)
python testler/calisma_testi.py  # alıştırma, Defterim ve sunucu güvenliği (veritabanı gerektirmez)
python testler/atolye_testi.py   # Atölye, keşif, arama önerisi ve sunucu altyapısı (veritabanı gerektirmez)
python testler/okul_testi.py     # kaynak gösterme, derlem taraması, ders araçları, okul kipi (veritabanı gerektirmez)
python sunucu.py 5174            # http://127.0.0.1:5174
```

Kurulum paketi: `powershell -ExecutionPolicy Bypass -File paket\derle.ps1` (Inno Setup 6 gerekir).
Yeni sürüm: `surum.py` içindeki numarayı artırıp `vX.Y.Z` etiketi gönderilir; [GitHub Actions](.github/workflows/surum.yml)
paketi derleyip **Releases** sayfasına ekler. Kurulu uygulamalar internet varken yeni sürümü fark edip kullanıcıya bildirir.

Her çekme isteğinde veritabanı gerektirmeyen testler [GitHub Actions](.github/workflows/testler.yml) üzerinde çalışır.

Mimari ve ayrıntılar: [BENIOKU.md](BENIOKU.md).

## Katkı

Sözlük maddeleri, yazar biyografileri ve eski biçimler listesi (`cekirdek/cozumleme.py → ESKI_BICIM`) uzman gözüyle
gözden geçirilmeyi bekliyor. Hata bildirimi ve öneriler için [Issues](https://github.com/MiracLight/bengu-sozluk/issues).
