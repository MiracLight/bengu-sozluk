# Bengü — Türkçenin Ebedî Sözlüğü

Yerel bilgisayarda çalışan Türkçe – Eski Türkçe – Osmanlı Türkçesi sözlüğü.

## Klasörler

| Klasör | İçerik |
|---|---|
| `ui/` | Arayüz (HTML/CSS/JS, "eski kâğıt ve tezhip" teması) |
| `cekirdek/` | Arama motoru ve metin normalleştirme (Python, yalnız standart kitaplık) |
| `sunucu.py` | Yerel sunucu: arayüzü ve `/api/*` uçlarını yalnızca 127.0.0.1'e sunar |
| `araclar/aktar.py` | Ham kaynakları `veri/bengu.db` veritabanına aktarır |
| `testler/` | Testler; `rehber_testi.py` ve `anlam_testi.py` dışındakiler veritabanı gerektirmez |
| `veri/derleme/` | Elle hazırlanan maddeler ve yazarlar (JSON) — **düzenlenebilir asıl kaynak** |
| `veri/ham/` | İndirilen kaynak dosyaları (kaikki.org çıkarımları) |

## Çalıştırma (geliştirme)

```
python araclar/aktar.py     # veritabanını yeniden kurar (~3 dk)
python sunucu.py 5174       # http://127.0.0.1:5174
```

## Kurulum paketi (Windows)

```
powershell -ExecutionPolicy Bypass -File paket\derle.ps1            # veri + vektör + test + exe + kurulum
powershell -ExecutionPolicy Bypass -File paket\derle.ps1 -VeriAtla  # yalnız paketle
```

Çıktı: `dagitim\Bengu-Kurulum-<sürüm>.exe` (1.0.0: 168 MB; kurulu hâli 403 MB).

| Parça | Dosya | Görevi |
|---|---|---|
| Başlatıcı | `bengu_baslat.py` → `Bengu.exe` | Yerel sunucuyu boş bir bağlantı noktasında açar, Bengü'yü Edge uygulama kipinde ayrı pencerede gösterir (Edge yoksa varsayılan tarayıcı); pencere kapandığını bildirince ya da 15 dk sinyal gelmezse kapanır; `--kapat` açık olanı kapatır; ikinci açılışta yeni sunucu başlatmaz |
| Paketleyici | `paket/bengu.spec` | PyInstaller, klasör kipi (hızlı açılış); veritabanı, vektör dizini, model, arayüz ve gömülü yazı tipleri dahil |
| Köken denetimi | `araclar/paket_denetimi.py` | Paketteki her programın PyPI, Python ya da Microsoft'tan değişmeden geldiğini, Python kodunun kaynağıyla aynı olduğunu kanıtlar; açıklanamayan dosya varsa derleme durur. Paket sürümleri `paket/kilit.txt`'de özetleriyle sabittir |
| Kurulum | `paket/bengu.iss` | Inno Setup; yönetici izni gerektirmez, `%LOCALAPPDATA%\Programs\Bengu`'ya kurar; Başlat menüsü + isteğe bağlı masaüstü kısayolu; sabit AppId sayesinde yeni sürümler üzerine kurulur |
| Öz test | `Bengu.exe --oztest` | Veritabanı, arama, Arap harfli arama, çeviri, tanık, çözümleme, Rehber ve modeli sınar; Başlat menüsünde "Bengü öz testi" kısayolu |

Kullanıcı verisi (Defterim, notlar, çalışma kartları, alıştırma sayıları, Rehber geçmişi, `gunluk.txt`) `%LOCALAPPDATA%\Bengu` altında durur;
kaldırma işlemi bunlara dokunmaz. `kullanici.json` önce yeni dosyaya yazılıp yerine taşınır; en çok saatte bir önceki sağlam hâli
`kullanici.yedek` olarak saklanır. Dosya bozulursa yedek kullanılır, bozuk dosya `kullanici.bozuk` adıyla kalır. Veritabanı salt okunur ve değişmez (`immutable`) açılır; kurulum klasörüne hiç yazılmaz.

**GitHub notu:** `veri/bengu.db` (~400 MB) GitHub'ın 100 MB dosya sınırını aşar; `.gitignore` onu ve diğer üretilen
dosyaları dışarıda bırakır. Depoya kaynak kod ve derleme betikleri girer; kurulum dosyası "Releases" sayfasına eklenir.

## Çalışma araçları (`cekirdek/calisma.py`, `ui/ek.js`)

`ui/ek.js` Alıştırma, Defterim, Edebî Sanatlar ve Yardım sayfalarını, geri / ileri ve gece görünümü düğmelerini,
klavye kısayollarını içerir; `ui/uygulama.js`'e küçük bağlantı noktalarıyla eklenir.

- `/api/alistirma` — soru üretir. Yazılış, okunuş ve anlam aynı kayıttan gelir: başlangıç düzeyi
  `veri/derleme/alistirma.json` (elle seçilmiş), ileri düzey Kanar maddeleri, “defter” düzeyi kullanıcının kelimeleri.
  Türkçe Vikisözlük'ten eşlenen Arap harfli yazılışlar eş sesli kelimelerde karışabildiği için ileri düzeyde kullanılmaz.
- `/api/ozet` — Defterim listesi için yazılış ve ilk anlam.
- Defterim, notlar ve kartlar tarayıcıda tutulur, ayrıca `/api/kullanici` ile `%LOCALAPPDATA%\Bengu\kullanici.json`
  dosyasına yazılır (bağlantı noktası değişse de kaybolmaz).

## Atölye ve keşif

| Modül | Görevi |
|---|---|
| `cekirdek/siir.py` | Vezin (aruz kalıbı, hece ve durak), takti‘, kafiye / redif, nazım biçimi; yalnız kurallarla |
| `cekirdek/osmanlica.py` | Latin → Osmanlı yazısı ve Osmanlı → Latin okuma; önce sözlük, sonra kök + ek, en son kural (“tahmin” diye işaretlenir) |
| `cekirdek/ebced.py` | Ebced hesabı, tarih düşürme, Miladî / Hicrî / Rumî takvim |
| `cekirdek/bellek.py` | Tanık derleminin bellek dizini (açılışta arka planda ~1 sn): satır, şair, yüzyıl, beyit eşi, kelime sıklığı |
| `cekirdek/kesif.py` | Kelimenin yolculuğu, kelime haritası, şairin söz varlığı; hepsi derlemden sayılır |
| `cekirdek/oneri.py` | Yazdıkça öneri ve yazım düzeltme |
| `cekirdek/havuz.py` | Veritabanı bağlantı havuzu ve yanıt önbelleği |

Arayüzde her bölüm kendi dosyasındadır (`ui/kutu.js` arama kutusu, `atolye.js`, `kesif.js`) ve
`BenguEk.ekle({ baslat, sayfalar, madde, yazar, metin, anaSayfa })` ile eklenir; `uygulama.js`'e dokunmak gerekmez.

**Sunucu altyapısı.** Yanıtı yalnız veritabanına bağlı uçlar `sunucu.py` içindeki `ONBELLEKLI` kümesindedir: yanıt bellekte
tutulur (32 MB, en eski atılır), aynı anda gelen eş istekler bir kez hesaplanır, tarayıcıya `ETag` ile 304 döner. Rastgele,
ayara, internete ya da anlam modeline bağlı uçlar bu kümeye **eklenmez**. 1 saniyeyi aşan istekler `gunluk.txt` dosyasına yazılır.
Önek aramalarında `LIKE 'x%'` yerine `norm >= x AND norm < x + SON` kullanın; `LIKE` dizini kullanamaz.

**Ansiklopedik kayıtlar.** `bilgi` tablosunda `ansiklopedi_ilk_id` varsa o kimlikten sonraki kayıtlar (kişi, eser, yapı, yer;
`kayit.sinif`) aramada sözlük maddelerinden sonra gelir ve öneri listesinde ayrı bir başlıkta gösterilir.

Sunucu arayüze `Content-Security-Policy` başlığı gönderir (satır içi betik çalışmaz: `onclick=` gibi öznitelik yerine
`addEventListener` kullanın) ve başka sitelerden gelen `/api/` isteklerini reddeder.

## Akademik kullanım ve okul

| Modül | Görevi |
|---|---|
| `cekirdek/kaynakca.py` | Madde, metin, derlem taraması ve Bengü için künye (İSNAD, APA, MLA, Chicago, BibTeX, RIS); arayüzü `ui/kaynakca.js` |
| `cekirdek/dizin.py` | Derlem taraması: kelimenin bütün geçişleri, süzgeç, sıklık, eş dizim; arayüzü `ui/tarama.js` (`#/derlem/<kelime>`) |
| `cekirdek/ders.py` | Metin sözlükçesi, çalışma kâğıdı ve Word dosyası (yalnız standart kitaplıkla); arayüzü `ui/ders.js` (`#/ders`) |
| `cekirdek/okul.py` | Okul kipi ve ortak bilgisayar kuralı, uygunsuz kayıtların süzgeci; arayüzü `ui/okul.js` |
| `cekirdek/ders_sorusu.py` | Rehber'de doğrudan yanıtlanan ders soruları: Osmanlıca yazılış, benzetme (mazmun), dönem özellikleri, köken listesi |
| `cekirdek/yazim.py` | Yaygın yazım yanlışının bugünkü doğrusu ("yanlız" → yalnız) |

**Okul kipi.** Kural `Bengu.exe`'nin yanındaki `okul.json` dosyasındadır; kurulumdaki "okul" ve "ortak" görevleri yazar:
`{"okul_kipi": true, "ortak_bilgisayar": true}`. Dosya varsa Ayarlar kilitlenir; okunamıyorsa kip açık sayılır. Dosya yoksa
kullanıcının kendi ayarı geçerlidir. Geliştirirken klasör `BENGU_OKUL` ortam değişkeniyle değiştirilebilir.

- Süzgeç veritabanını değiştirmez: her bağlantıda `kayit`, `anlam`, `ornek`, `ilgili` adlarıyla geçici görünümler kurulur. Tabloları
  bu adlarla sorgulayan her yer kendiliğinden süzülür; `main.kayit` yazan sorgu süzülmez, kullanmayın.
- `cekirdek/ag.py` okul kipinde `okul.Kapali` hatası verir: yeni bir çevrimiçi özellik `ag` üzerinden çıkarsa kip ona da uygulanır.
- Kaba sözler `okul.py` içindeki `_KOK` listesinde çekimleriyle sayılır. Yeni söz eklerken benzer yazılan masum kelimeleri
  (boks, Göttingen, sıçan) `testler/okul_testi.py` içinde sınayın.
- Edebî metin satırları ve bilim terimleri bilerek süzülmez.

## Veri kaynakları ve lisans

- **Bengü derlemesi** — tanıklı maddeler ve yazar biyografileri; bir bölümü yapay zekâ yardımıyla hazırlandı, uzman denetiminden geçmedi.
- **Türkçe Vikisözlük** — CC BY-SA 4.0, kaikki.org (wiktextract) çıkarımı: `https://kaikki.org/trwiktionary/`
- **İngilizce Vikisözlük, Osmanlı Türkçesi ve Eski Türkçe** — CC BY-SA 4.0, kaikki.org çıkarımı.
- **Ek aktarımlar** (`araclar/aktar_ek.py`, `aktar.py` tarafından çağrılır). Büyük dökümler bir kez ayrıştırılıp sonucu
  `veri/derleme/` altında tutulur; olağan derlemede yeniden indirilmez:

  | Betik | Çıktı | İçerik |
  |---|---|---|
  | `vikipedi.py <trwiki döküm>` | `vikipedi.jsonl.gz` | Kavram, eser, kişi, kurum, yapı, yer, canlı adları, tanımda geçen eş adlar ve yazar sayfalarındaki eserler (~4 dk, `lbzip2` ile) |
  | `vikisozluk_ek.py <trwiktionary döküm>` | `vikisozluk_ek.json` | kaikki çıkarımında tanımı kaybolan maddeler ve “Doğru yazım” yönlendirmeleri |
  | `ingilizce_ceviri.py <kaikki dosyaları>` | `ingilizce_ceviri.json` | İngilizce maddelerin Türkçe ve tarihî Türkçe karşılıkları |
  | (elle) | `bengu_aciklamalar.json` | Açık kaynakta tanımı olmayan başlıkların kısa açıklamaları; yapay zekâ yardımıyla yazıldı, uzman denetiminden geçmedi |
  | (elle) | `turkce_aciklamalar.json` | Kaynağında yalnız İngilizce açıklaması ya da göndermesi olan başlıkların Türkçe açıklamaları; yapay zekâ yardımıyla yazıldı, uzman denetiminden geçmedi |
  | (elle) | `deyim_terim.json` | Kaynaklarda maddesi bulunmayan deyim, atasözü, kalıp söz ve terimler (başlık, tür, açıklama); yapay zekâ yardımıyla yazıldı, uzman denetiminden geçmedi |
  | `ozgun_havuz.py` | `ozgun_tanimlar.json` | Kanar ve Devellioğlu tanımlarının yerini alan özgün tanım havuzu (başlık, anlamlar, dayanak, güven, durum, parti). `sec` sıradaki başlıkları telifsiz dayanaklarıyla verir, `ekle` yazılanları katar, `say` kalanı sayar; kurallar: `docs/OZGUN_TANIM_KURALLARI.md`. `acik_tanimli.json`: anlamları açık kaynaklarda zaten bulunan, lügat maddesi alınmayan başlıklar |
  | (elle) | `lehce_aciklamalar.json` | Açıklaması İngilizce kalan Çağatayca maddelerin Türkçesi (başlık, söz türü, açıklama) |
  | (elle) | `okunus_ekle.json` | Türkçe Vikisözlük'te okunuşu yazılmamış Osmanlıca maddelerin okunuşu, gerekiyorsa doğru yazılışı ya da tanımı; okunuşu boş satır (ek almış biçim ya da kaynağın hatası) alınmaz. Kaynağa yeni eklenen okunuşsuz maddeler atlanır ve derlemede UYARI yazılır |
  | (elle) | `ad_yazilis.json` | 492 kişi adının Osmanlıca yazılışı: ad, yazılış, dayanak. `genel` dışındaki satırların yazılışı adı geçen kaynakta görüldü; `genel` yazan tek satır (Aysun) kaynaksızdır |
  | (elle) | `yazilis_duzeltme.json` | Kaynaktaki yanlış Arap harfli yazılış ve doğrusu: başlık, yanlış, doğru (boşsa yazılış silinir), gerekirse maddeyi ayıran tanım parçası. Eşleşmeyen satır derlemede UYARI yazar |
  | (elle) | `baslik_duzeltme.json` | Kaynaktaki yanlış başlık ve doğrusu |

  `kayit.sinif` (kavram, eser, kişi, kurum, yapı, yer, canlı, lehçe) ansiklopedik kayıtları ayırır; bu kayıtlar en sonda eklenir,
  ilk kimlikleri `bilgi.ansiklopedi_ilk_id` içindedir. `kayit.kaynak_sayfa` Vikipedi maddesinin adıdır. Türk lehçelerinden
  gelen kelimeler `dil='lhc'` taşır; çözümleme, çıkarım ve karşılık bulucu bunları kullanmaz.

- **Türkçe Vikikaynak** (tanık derlemi) — Wikimedia dökümü `dumps.wikimedia.org/trwikisource`, kamu malı / CC BY-SA.
  `araclar/vikikaynak.py` yalnız beyaz listedeki yazarları (ölümünün üzerinden 70 yıl geçmiş) ve anonim klasikleri
  (Orhun Yazıtları, Dede Korkut) alır; yazarı belli olmayan türkü, mani, ağıt, fıkra, masal ve divan manzumelerini
  kategoriye göre (`ANONIM_KATEGORI`) ekler; siyasi konuşmalar, resmî belgeler ve çeviriler alınmaz. 220 karakterden
  uzun düzyazı satırları cümle sınırından bölünür. Eserin kendisi olmayan satırlar atılır: derleme künyesi, kaynakça, telif notu
  (`METIN_DISI`), antolojilerde şiirin önündeki hayat bilgisi ve ardındaki sözlükçe (`satirlar(…, siir)`), türkü hikâyeleri. Orhun tablosundan çeviri yazı,
  Göktürk harfli asıl ve Türkiye Türkçesi çevirisi ayrı ayrı çıkarılır. Yeni yazar eklemek için `YAZARLAR` sözlüğüne
  ekleyip biyografisini `veri/derleme/yazarlar_ek.json` dosyasına yazın.
- **Türkçe Vikisöz** — "Türkçe atasözleri/A…Z" listelerinden, başka kaynakta olmayan atasözü ve deyimler (açıklamaları `bengu_aciklamalar.json`'dan).
- **Kanar ve Devellioğlu lügatleri** (telifli; proje sahibinin kararıyla) — `python araclar/lugat_derle.py --lugat <liste.txt>
  --kanar <kanar.txt>` ham metinleri temizleyip `veri/derleme/kanar.json` ve `lugat_devellioglu.json` dosyalarına yazar;
  `aktar.py` → `aktar_lugat` Türkçe anlamı olmayan başlıkları ve anlamı olup lügatte fazlası bulunanları ekler. Ayrıntı:
  `VERI_LISANSI.md`.

### Harf ve kodlama onarımı

Bütün kaynak metinleri içe aktarılırken `cekirdek/normal.py → metin_onar()` süzgecinden geçer: çözülmemiş HTML
varlıkları (`sem&acirc;ya` → semâya, `&mdash;` → —, yazımı bozuk `tell&arirc;la` → tellâla), görünmez yumuşak tire ve
sıfır genişlikli boşluk (`hik­met` aramada bulunamıyordu), Windows-1252 tırnak artıkları (`\x93…\x94` → “…”), kalmış viki
bağlantı / şablon parantezleri, `<nowiki>`, `<ref>`, `<section>` etiketleri ve noktalamadan önceki boşluk.
Testler: `python testler/onarim_testi.py`.

### Denenip şimdilik alınmayanlar

| Kaynak | Neden |
|---|---|
| Redhouse, *Turkish and English Lexicon* (1890) | Internet Archive makine okuması: ~18 bin madde ayrıştırılabildi ama yalnız ~2.800'ü doğrulanabildi ve tanımların çoğu bozuk. `araclar/redhouse.py` deneme ayrıştırıcısı olarak duruyor. |
| Redhouse, *Turkish Dictionary* (1880) | Çeviri yazı kısmı okunamayacak kadar bozuk. |
| Kāmûs-ı Türkî (1901) | Mevcut Arap harfli makine okuması kullanılamaz; Osmanlıca'ya özel bir okuma modeliyle yeniden işlenmeli. |

CC BY-SA gereği: veritabanı dağıtılırken kaynak gösterilmeli ve aynı lisansla paylaşılmalıdır.
Uygulama her kaydın kaynağını ve lisansını madde sayfasında gösterir.

## Osmanlıca ⇄ Türkçe karşılıklar (`cekirdek/ceviri.py`)

Yapay zekâ kullanmaz; aktarım sırasında kurulan `karsilik` tablosundaki belgelenmiş ilişkilerden öneri üretir:

| Güven | Yol | Örnek |
|---|---|---|
| tam karşılık | Osmanlıca/Ar./Fa. kaydın Türkçe tanımında kelime geçiyor | hasret: "özlem" |
| eş anlamlı | Vikisözlük eş anlamlı bağlantısı | özlem ↔ tahassür |
| yakın anlam | İngilizce köprü (özlem → longing → …) | en düşük güven, gürültülü olabilir |

Ters yön (Osmanlıca → Türkçe) Latin ya da Arap harfiyle çalışır; Arap harfleri harekesiz ve ي/ی, ك/ک farkı gözetilmeden eşleştirilir.
Birden çok kelime yazılırsa her kelime için ayrı öneri listesi döner.

## Beyit araması (`cekirdek/derlem.py`, `cekirdek/beyit_dizini.py`)

Derlem, veritabanı kurulurken aranacak birimlere (beyit, dörtlük, bent, düzyazı parçası) bölünür; kelimeleri iki dizeye
dağılmış söz de bulunur. Yalnız dizini yeniden kurmak için: `python araclar/beyit_dizini.py` (~30 sn).

1. **Kelime açılımı**: aranan kelimenin derlemde gerçekten geçen çekimli (gönül → gönlümü) ve eski yazımlı (oğlu → oglı)
   biçimleri `beyit_kelime`, `beyit_kok` ve ses anahtarıyla bulunur. Sonuç zayıfsa harf üçlüleriyle yanlış hatırlanan
   kelimeler de denenir.
2. **Sıralama**: aranan kelimelerin beyitte bulunma oranı (seyrek kelime ağır basar), yan yana ve aynı sırada oluşları;
   eşit değerdeki beyitlerde önce farklı şairler. Şiir adı ve şair adı da aranır ("su kasidesi").
3. **Anlamca yakın**: `cekirdek/mazmun.py → KARSILIK` bugünkü kelimenin eski şiirdeki karşılıklarını verir (saç → zülf, gîsû);
   anlam modeli varsa dizelerin vektörleri de kullanılır.
4. **Açıklama** (`cekirdek/cozumleme.py`): sık kelimelerin seçilmiş okunuşu `sik_kelime.py`, eski ve ağız biçimleri
   `eski_yazim.py`, kalıplaşmış benzetmeler `mazmun.py → MAZMUN`. Üçü de elle düzenlenebilir listelerdir.
5. **Vezin**: `cekirdek/siir.py` varsa şiirin ilk 20 dizesinden belirlenir; güveni düşük olan yazılmaz.

"Bugünkü Türkçeyle açıkla" düğmesi (`cekirdek/beyit_yorum.py`) isteğe bağlıdır: beyti ve sözlükteki kelime anlamlarını
yapay zekâya gönderir; yanıt uyarısıyla gösterilir, yalnız o bilgisayardaki önbellekte kalır.

## Verinin doğruluğu

- **`araclar/dogruluk.py`** her derlemenin sonunda çalışır. Kuralların her biri daha önce görülmüş bir kusurdur (açıklamasız madde,
  tarama artığı, Latin harfi karışmış yazılış, derleme karışmış kaynakça …) ve sayısı sıfır olmalıdır; değilse `aktar.py` hata
  koduyla biter. Biçim ve tutarlılık denetimidir, tanımın anlamca doğru olduğunu göstermez.
- **`araclar/guven.py`** `dayanak` tablosunu kurar: aynı başlığın tanımları Devellioğlu, Kanar, Vikisözlük ve Vikipedi arasında
  karşılaştırılır, anlam taşıyan sözcüklerin yarısı ortaksa ikinci kaynak yazılır. Yapay zekâ açıklaması dayanak sayılmaz.
- **`cekirdek/guven.py`** tanımı kimin yazdığını söyler (madde sayfası ve `kaynakca.py`). Yapay zekâ yardımıyla yazılan açıklama,
  başlığı hangi kaynaktan gelirse gelsin o kaynağa mal edilmez.
- **`normal.tanim_onar`** kaynaktaki yazım artıklarını (madde imi, eksik parantez, yinelenen sözcük) her derlemede giderir; sözcüklere dokunmaz.

## Rehber ve yapay zekâ (`cekirdek/rehber.py`, `cekirdek/anlam.py`)

İlke: **yapay zekâ bulur, üretmez.** Rehber'in soru yanıtları hiçbir zaman tanım ya da metin uydurmaz; gösterdiği her şey
kaynaklı kayıttır. İki istisna vardır: anlamı olmayan maddedeki isteğe bağlı “yapay zekâ tahmini” (`cekirdek/yapay.py`)
ve Beyit sayfasındaki “Bugünkü Türkçeyle açıkla”. İkisi de uyarıyla gösterilir, sözlüğe yazılmaz.

**Anlamı olmayan maddeler** (`cekirdek/yazilis.py`, `cekirdek/cikarim.py`, `cekirdek/arastirma.py → akis`; arayüzü `ui/internet.js`):
1. Bugünkü yazılış köprüsü: lügatin aslına yakın yazdığı kelimenin (garb, kalb, ahd, hakk, sabr) bugünkü yazılışlı
   maddesi (garp, kalp, ahit, hak, sabır) bulunur; Arap harfli yazılışlar karşılaştırılarak doğrulanır. Madde sayfasında
   düğmeye basmadan gösterilir.
2. Kanıta dayalı çıkarım: tamlama / bileşik kelimenin parçaları, ekler, Arapça kalıp ve kök.
3. Redhouse 1890 sayfası (yerel metin) ve çevrimiçi açık kaynaklar (Vikisözlük, Vikipedi, Vikiveri, Vikisöz, Vikikaynak):
   hepsine aynı anda sorulur (`cekirdek/ag.py → Yaris`), her yanıt geldiği anda `/api/akis`'ten satır satır JSON olarak
   gönderilir. Yetersiz kalırlarsa genel web araması da yarışa katılır (`cekirdek/web.py`).
4. Yapay zekâ bulunan kaynakları numaralı atıfla özetler; `dogrula` kaynağı tutmayan bilgiyi atar. Hiç kaynak yoksa uyarılı
   tahmin verir: anahtarsız ücretsiz servis ya da kullanıcının anahtarı; 1–3'te bulunanlar ipucu olur.

1. **Kural tabanlı çözümleyici** (modelsiz, her bilgisayarda): sorudan niyet (karşılık / anlam / kavram / tanık),
   kavram ve süzgeçleri (köken, tür, yazar, dönem, gelenek) çıkarır; kelimeyi çekim sözlüğüyle sözlük biçimine indirir.
2. **Anlamsal arama** (isteğe bağlı): `multilingual-e5-base` (MIT, int8 ONNX, 280 MB, `modeller/e5-base/`); yoksa `e5-small`.
   Vektör dizini: `python araclar/vektor.py e5-base` → `veri/vektor-e5-base.npz`.
   Kavram sözlükteki kendi tanımıyla genişletilir (küçük model tek kelimede zayıf), sonuç anlamsal puan +
   tanım örtüşmesiyle karma puanlanır ve eşik altı elenir.
3. **Tema araması**: kavram + tanımının bir parçası tam olarak kavram olan kelimeler (ayrılık → hicrân, firâk, firkat),
   derlemde geçme sıklığına göre; eski metinlerde modelden daha isabetlidir.

```
pip install -r gereksinimler.txt      # isteğe bağlı anlamsal arama için
python araclar/vektor.py              # veri/vektor.npz (~46 MB, ~3 dk); aktar.py'den sonra
python testler/rehber_testi.py        # 17 örnek soruda niyet/kavram/süzgeç/sonuç doğruluğu
```

Model ya da vektör dosyası yoksa Rehber kural tabanlı çalışır (test iki durumda da geçer).

### Rehber'in anladığı soru türleri

| Niyet | Örnek | Kaynak |
|---|---|---|
| Osmanlıca karşılık | "savaşın Osmanlıcası", "özlem için Farsça bir kelime" | karşılık tablosu |
| Anlam | "nihan ne demek", "حسرت" | Osmanlıca kayıtlar |
| Anlama/konuya göre kelime | "kibir anlamına gelen kelimeler", "sabırla ilgili atasözleri" | karma (anlamsal + tanım) |
| Tanık / tema | "Fuzûlî'nin aşk geçen beyitleri", "Divan şiirinde ayrılık temalı beyitler" | Vikikaynak derlemi |
| **Çözümleme** | "çözümle: Bir safâ bahşedelim gel şu dil-i nâşâde" (izafetli metinler kendiliğinden) | `cekirdek/cozumleme.py` |
| **Kafiye** | "gül ile kafiyeli kelimeler", "-dâr ile biten Farsça kelimeler" | sözlük + derlem sıklığı |
| **Köken** | "kitabın kökeni nedir" | kayıtların köken alanları |
| **Eş / zıt anlamlı** | "hasret kelimesinin eş anlamlısı", "güzel kelimesinin zıt anlamlısı" | Vikisözlük bağlantıları + tanımlar |
| **Karşılaştırma** | "aşk ile sevda arasındaki fark" | iki maddenin tanımları, kökenleri, tanık sayıları |
| **Yazar** | "Fuzûlî kimdir", "Tanzimat yazarları" | yazar derlemesi |

Her yanıtta şablonla kurulan bir özet ("60 kayıt bulundu. Köken dağılımı: …") ve Rehber'in anlayacağı hazır
soru önerileri bulunur. Çözümleyici, sözlükte olmayan eski Anadolu Türkçesi biçimleri için küçük bir liste kullanır
(men = ben, menüm = benim, yoh = yok, degül = değil …; `cozumleme.py` → `ESKI_BICIM`).

## Bilinen sınırlar

- Dönem bilgisi Vikisözlük kayıtlarında **kökene göre otomatik** atanır (Eski Türkçe kökenli → İslamiyet öncesi,
  Arapça/Farsça → İslamî dönem, Batı dilleri → Batı etkisi). Edebî dönem sınıflaması için uzman düzeltmesi gerekir.
- Osmanlıca ve Eski Türkçe kayıtların bir kısmında açıklamalar İngilizcedir (Wiktionary kaynaklı).
- Arap harfli yazılış, Türkçe kayıtlara Osmanlıca kaynaklardan eşleştirmeyle eklenir; eş sesli kelimelerde hatalı eşleşme olabilir.
