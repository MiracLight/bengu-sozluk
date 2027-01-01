# Veri, model ve yazı tipi lisansları

Uygulamanın kaynak kodu MIT lisanslıdır ([LICENSE](LICENSE)). Kurulum paketinde ve `veri/` klasöründe bulunan
içerik ise aşağıdaki kaynaklardan derlenmiştir ve **kendi lisanslarıyla** dağıtılır. Kanar ve Devellioğlu tanımları
için aşağıdaki ilgili bölüme bakınız.

## Sözlük ve metin verisi — CC BY-SA 4.0

Üretilen veritabanı (`veri/bengu.db`), aşağıdaki Wikimedia projelerinden türetilmiştir ve bu nedenle
[Creative Commons Atıf-AynıLisanslaPaylaş 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.tr) lisansıyla
dağıtılır. Veritabanını ya da türevlerini paylaşan kişi kaynağı belirtmeli ve aynı lisansı kullanmalıdır.

| Kaynak | Adres | Not |
|---|---|---|
| Türkçe Vikisözlük katkıcıları | https://tr.wiktionary.org | [kaikki.org](https://kaikki.org/trwiktionary/) wiktextract çıkarımı |
| İngilizce Vikisözlük katkıcıları (Osmanlı Türkçesi, Eski Türkçe) | https://en.wiktionary.org | kaikki.org wiktextract çıkarımı |
| İngilizce Vikisözlük, çeviri bölümleri | https://en.wiktionary.org | İngilizce maddelerin Türkçe, Osmanlıca, Eski Uygurca, Karahanlıca, Eski Anadolu Türkçesi ve Çağatayca karşılıkları (`araclar/ingilizce_ceviri.py`) |
| Türkçe Vikipedi katkıcıları | https://tr.wikipedia.org | Wikimedia dökümü; yalnız maddenin ilk cümlesi ve yazar sayfalarındaki eser adları (`araclar/vikipedi.py`) |
| Türkçe Vikikaynak katkıcıları | https://tr.wikisource.org | Wikimedia dökümü; metinlerin kendisi kamu malıdır |
| Türkçe Vikisöz katkıcıları | https://tr.wikiquote.org | Wikimedia dökümü, "Türkçe atasözleri" listeleri |

Uygulama, her madde sayfasında ilgili kaydın kaynağını ve lisansını gösterir; tanık satırlarında Vikikaynak
sayfasının bağlantısı bulunur.

**Tanık taraması (Bengü tanık taraması):** Tanık derleminde geçip sözlükte bulunmayan, elle onaylanmış kelimeler
(`veri/derleme/tanik_maddeleri.json`, `araclar/eksik_tara.py`) madde başı ve Vikikaynak tanık satırıyla eklenir;
kısa açıklamaları Bengü'nündür (aşağıya bakınız).

**Vikipedi'den alınanlar** (`veri/derleme/vikipedi.jsonl.gz`): Kavram, eser, kişi, kurum, yapı, yer ve canlı adları; tanım, Vikipedi
maddesinin ilk cümlesidir ve madde sayfasına bağlantı verilir. Spor, güncel ünlüler, şirketler, yabancı diziler ve albümler,
yıl ve liste maddeleri alınmaz. Tanımda geçen başka adlar (göstergebilim, semiyoloji; bilimsel adlar, kısaltmalar) ayrı madde olur. Yazar sayfalarındaki listelerden yalnız eserin adı, yılı ve türü alınır.

**Tanık derlemi seçimi:** Yalnız ölümünün üzerinden 70 yıl geçmiş yazarların eserleri ve anonim klasikler
(Orhun Yazıtları, Dede Korkut Kitabı) alınmıştır (`araclar/vikikaynak.py → YAZARLAR`, `EK_YAZARLAR`). Yazarı belli
olmayan halk ve divan ürünleri (türkü, mani, ninni, ağıt, tekerleme, bilmece, destan, masal, efsane, Nasreddin Hoca
fıkraları, şairi belirtilmemiş gazel/kaside/tarih manzumeleri) Vikikaynak kategorisine göre alınır
(`ANONIM_KATEGORI`); söz yazarı ya da çevirmeni belirtilmiş sayfalar alınmaz. Siyasi konuşmalar, resmî belgeler ve
çeviri metinler alınmamıştır.

## Bengü derlemesi — CC BY-SA 4.0

`veri/derleme/` altındaki örnek maddeler, yazar biyografileri ve `cekirdek/` içindeki kelime listeleri
(`cozumleme.py` eski biçimler, `eski_yazim.py`, `sik_kelime.py`, `mazmun.py`) Bengü katkıcılarınca, bir bölümü yapay
zekâ yardımıyla hazırlanmıştır; uzman denetiminden geçmemiştir.

`veri/derleme/bengu_aciklamalar.json`, hiçbir açık kaynakta tanımı bulunmayan başlıkların (Vikisöz atasözleri, Devellioğlu
başlıkları, tanık taraması kelimeleri) kısa açıklamalarını içerir. Bu açıklamalar yapay zekâ yardımıyla yazılmıştır, uygulamada
**“Bengü açıklaması”** etiketiyle gösterilir ve uzman denetiminden geçmemiştir. Okunuşu ya da anlamı kesinleşmeyen başlıklara anlam
yazılmamış, başlık çıkarılmıştır (açıklaması `null` olan satırlar). Dosya silinirse aktarım bu adımı atlar.

`veri/derleme/turkce_aciklamalar.json`, kaynağında yalnız İngilizce açıklaması olan ya da yalnız başka bir kelimeye gönderen
(“… kelimesinin eş anlamlısı”, “bkz. …”) yaklaşık 12.200 başlığın Türkçe açıklamasını içerir. Aynı etiketi taşır, uzman
denetiminden geçmemiştir. Açıklamalar İngilizce Vikisözlük'teki karşılıklara, eski yazılışlarda ve eş biçimlerde Türkçe Vikisözlük'teki
tanıma dayanır (CC BY-SA 4.0); kaynağın İngilizce karşılığı maddede ayrıca gösterilir.
`veri/derleme/lehce_aciklamalar.json` (142 Çağatayca madde) aynı koşullardadır.

`veri/derleme/deyim_terim.json`, açık kaynaklarda maddesi bulunmayan yaklaşık 3.000 deyim, atasözü, kalıp söz ve terimin kısa
açıklamasını içerir. Açıklamalar yapay zekâ yardımıyla yazılmıştır; hiçbir sözlükten alınmamıştır, aynı etiketi taşır, uzman
denetiminden geçmemiştir. Başlığın sözlükte Türkçe açıklaması varsa satır atlanır.

`veri/derleme/ozgun_tanimlar.json`, Kanar ve Devellioğlu tanımlarının yerini alacak özgün tanımların havuzudur (`araclar/ozgun_havuz.py`,
[yazım kuralları](docs/OZGUN_TANIM_KURALLARI.md)). Tanımlar yapay zekâ yardımıyla, 228. parti dışında bu iki eserin metni gösterilmeden yazılmıştır; dayanakları
telifi dolmuş sözlükler (Redhouse 1880 ve 1890, Steingass 1892), Youssouf'un 1890 baskılı *Dictionnaire portatif turc-français*'si, Vikisözlük,
Wiktionary ve edebî metinlerdeki kullanımdır ve her maddede yazılıdır. Yazıldıktan sonra yapay zekâyla basılı sözlüklere karşı yalnız doğruluk bakımından
denetlenmiş, o metinden bir şey aktarılmamıştır. 2–110. partilerde (21.740 başlık) sözcükleri basılı sözlükle örtüşen yaklaşık 10.250 tanım
betikle, kalanı tek tek okunarak denetlenmiş; yanlış ya da kuşkulu bulunanlar yayımlanmamıştır. 111–216. partiler aynı yolla denetlenmiştir. 122. partiden sonraki yaklaşık
14.400 tanımda yazan, kaynağın adını vermemiştir (dayanak: `belirsiz`); bunların yaklaşık 11.600'ü yalnız betikle karşılaştırılmış, tek tek
okunmamıştır. Bir iki sözcüklük karşılıklar basılı sözlüklerdekiyle aynı olabilir; en az üç sözcüğü aynı ya da çok yakın olan 1.064 tanım
yeniden yazdırılmıştır. 217–227. partiler bu tanımlarla yanlış bulunan 863 tanımın yeni yazımıdır; 1.927 tanımın 678'i havuza alınmıştır.
228. partiyi (yaklaşık 400 yeni madde ve 170 kadar maddeye eklenen anlamlar) basılı sözlükle karşılaştırmayı da yapan yapay zekâ yazmıştır:
bu tanımlarda yazan, iki eserin metnini görmüştür; cümleler Redhouse 1880, Steingass ve Wiktionary'den kurulmuştur. “Bengü açıklaması” etiketini taşır, uzman denetiminden geçmemiştir.

`veri/derleme/acik_tanimli.json`, Kanar ve Devellioğlu'ndaki anlamları açık kaynaklarda (çoğu Türkçe Vikisözlük) ya da havuzda zaten bulunan
11.060 başlığın listesidir; bu başlıkların lügat maddeleri pakete alınmaz. Dosyada tanım yoktur. Karşılaştırma yapay zekâ ve betikle yapılmıştır,
uzman denetiminden geçmemiştir.

`veri/derleme/okunus_ekle.json`, Türkçe Vikisözlük'te Latin harfli okunuşu yazılmamış yaklaşık 400 Osmanlıca yazılışın okunuşunu verir.
Okunuşlar yapay zekâ yardımıyla yazılmıştır, uzman denetiminden geçmemiştir; tanımlar kaynağındır (CC BY-SA 4.0), yalnız açıkça yanlış
olan birkaçı düzeltilmiştir.

## Anlam modeli — MIT

[intfloat/multilingual-e5-base](https://huggingface.co/intfloat/multilingual-e5-base) (Wang ve ark., Microsoft),
int8 ONNX dönüşümü: [Xenova/multilingual-e5-base](https://huggingface.co/Xenova/multilingual-e5-base).

## Redhouse 1890, Devellioğlu ve Kanar lügatleri

- **Redhouse, A Turkish and English Lexicon (1890)** kamu malıdır. Seçilmiş maddeler taranmış sayfalardan iki bağımsız okumayla
  aktarıldı; yalnız iki okumanın uyuştuğu maddeler alındı (`veri/derleme/redhouse1890.json`). Uygulama ayrıca sözlüğün
  Internet Archive'daki tarama metninden sayfa dizinini (`veri/redhouse/`) içerir.
- **Ferit Devellioğlu, Osmanlıca-Türkçe Ansiklopedik Lûgat** ve **Mehmet Kanar, Osmanlı Türkçesi Sözlüğü** telif koruması
  altındadır; telif hakları eser sahiplerine aittir.
  - Madde başı listesi (`veri/derleme/devellioglu_basliklar.json`): Devellioğlu'ndan yalnız başlık ve köken / sözcük türü etiketi.
  - **Tanımlar (sürüm 1.1.0'dan itibaren):** proje sahibinin kararıyla bu iki eserin metninden aktarılan tanımlar da
    eklenmiştir (`veri/derleme/kanar.json`, `veri/derleme/lugat_devellioglu.json`; ayrıştırıcı: `araclar/lugat_derle.py`).
    1.1.0 – 1.3.0 sürümlerinde yalnız başka hiçbir kaynakta Türkçe anlamı bulunmayan başlıklar alınıyordu; sonraki
    sürümden itibaren Türkçe anlamı olan başlıklara da, eldeki tanımlarda bulunmayan bir şey söylediğinde ikinci kaynak
    olarak eklenir. Bu tanımlar CC BY-SA lisansı kapsamında **değildir**; uygulamada her madde eserin adıyla ve “Telif hakkı eser sahibine aittir” notuyla gösterilir.
    Veritabanını yeniden dağıtacak kişi bu iki kaynağı (`aktar_lugat`) çıkararak tamamen açık lisanslı bir sürüm üretebilir:
    iki JSON dosyası silinirse aktarım onları atlar.
  - **Özgün tanımlara geçiş:** özgün tanımı tamamlanmış başlıkların Kanar ve Devellioğlu maddeleri veritabanına alınmaz. İki
    JSON dosyası değiştirilmez; hak sahipleri izin verirse `araclar/aktar.py` içindeki `TELIF_IZNI = True` ile bu anlamlar aynı
    maddeye ek anlam olarak geri gelir.
  - Tanımlar taranmış ya da PDF'ten çıkarılmış metinden otomatik ayrıştırıldı; tarama (OCR) hataları
    sonradan düzeltildi ve “olmıyan”, “me'mur” gibi eski yazımlar bugünkü yazıma çevrildi; tek tük yazım hatası kalmış olabilir.

## Yazı tipleri — SIL Open Font License 1.1

EB Garamond, Amiri, Cinzel Decorative, Noto Sans Old Turkic — [Google Fonts](https://fonts.google.com) üzerinden;
lisans: https://openfontlicense.org
