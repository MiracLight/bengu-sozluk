"""Bengü — Türkçe Vikipedi'den sözlüğe alınacak maddeler (veri/derleme/vikipedi.jsonl.gz).

Türkçe Vikipedi'nin 700 bini aşkın maddesinin çoğu bir dil ve kültür sözlüğüne girmez: futbolcu, sezon, Latince tür adı,
galaksi, yabancı albüm, şirket, video oyunu … Bu araç yalnız şu sınıfları alır; tanım, maddenin ilk cümlesidir (yeniden yazılmaz):

  kavram   bilim, felsefe, din, sanat, hukuk, tıp, mitoloji, müzik, mutfak … kavramları ve tarihî olaylar
  canlı    Türkçe adı olan bitki ve hayvanlar (Latince adlı türler alınmaz)
  kişi     şair, yazar, sanatçı, bilgin, düşünür, hükümdar; ölmüş Türk ve Osmanlı devlet adamları, tanınmış Türk oyuncu ve ses
           sanatçıları (sporcu, manken, güncel siyasetçi alınmaz)
  eser     roman, şiir, destan, oyun, tablo, beste, dergi, gazete, film, Türk dizisi, albümü ve şarkısı … ve yazar sayfalarındaki
           eser listeleri (yabancı albüm, dizi ve video oyunları alınmaz)
  yapı     cami, medrese, kale, antik kent, köprü, müze …
  yer      ülke, tarihî devlet, bölge, dağ, akarsu, şehir; Türkiye'de ilçe düzeyi, uzun maddesi olan yabancı yerler
  köy      Türkiye'deki belde, köy ve mahalleler: çoğunun adı Vikisözlük'te vardır, aktarımda yalnız eksik adlar kullanılır

Kullanım:  python araclar/vikipedi.py <trwiki-latest-pages-articles.xml.bz2>     (~4 dk, 4 çekirdek)
Kaynak:    https://dumps.wikimedia.org/trwiki/latest/ (CC BY-SA 4.0). Döküm 1 GB olduğundan derlemede indirilmez; sonuç depoda durur.
"""
import gzip
import html
import io
import json
import re
import sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "araclar"))
from cekirdek.normal import ascii_, kucuk, metin_onar, normal  # noqa: E402
from vikimetin import dokum_ac, duz_metin, giris_paragrafi, ilk_cumle, parantez_duzelt  # noqa: E402

HEDEF = KOK / "veri" / "derleme" / "vikipedi.jsonl.gz"

# ---- Alınmayanlar -------------------------------------------------------------------------------------------------
BASLIK_DISI = re.compile(
    r"listesi\b|listeleri\b|^\d|\bsezonu\b|\bsezon\b|genel seçim|yerel seçim|senato seçim|seçimleri$|seçimi$|sonuçları$|bibliyografyası|diskografisi|filmografisi|"
    r"bölümleri\b|\bolimpiyat|şampiyonası|\bturnuva|\bligi\b|\bkupası\b|\bgrand prix\b|nüfus|istatisti|anlam ayrımı|"
    r"taslak|zaman çizelgesi|kronolojisi|askerî rütbeleri|büyükelçi|ilişkileri$|'(?:da|de|ta|te) (?:19|20)\d\d|'n[ıiuü]n (?:il|ilçe) yolları|"
    r"^MÖ \d|yüzyıl$|^\W|\b(?:19|20)\d\d\b|COVID|Eurovision|\.(?:com|org|net|tr)\b|Vikipedi|soundtrack|\balbüm", re.I)
_YAPIT_NITELIK = re.compile(r" \((?:[^()]*\b)?(?:film|dizi|albüm|şarkı|roman|kitap|oyun|şiir|öykü|dergi|gazete|opera|tablo|türkü)[^()]*\)$", re.I)


def baslik_disi(t):
    """Liste, sezon, seçim, yıl … sayfaları. Eserin ayırıcı niteliğindeki yıl ("Vesikalı Yârim (film, 1968)") engel değildir."""
    return bool(BASLIK_DISI.search(_YAPIT_NITELIK.sub("", t)))


SPOR = re.compile(r"futbol|basketbol|voleybol|hentbol|tenis|güreşçi|güreş takım|profesyonel güreş|boks(?:ör|çu)|boksör|atlet(?:i|izm)\b|sporcu|yüzücü|halterci|"
                  r"bisikletçi|pilotu|judocu|karateci|patenci|kayakçı|okçu\b|jokey|antrenör|teknik direktör|hakem|kriket|beyzbol|hokey|ragbi|rugby|golf|"
                  r"Formula 1|motosiklet yarış|\bralli(?:si|ci)?\b|satranç oyuncu|e-spor|UFC|WWE|NBA|FIFA|UEFA|olimpi|espor|kulübü oyuncu|cimnastikçi|jimnastik|eskrimci|dövüş sanat", re.I)
GUNCEL = re.compile(r"televizyon (?:dizi|program|kanal|film|yapım)|(?<!savaşlar )(?<!olaylar )(?<!reformlar )\bdizi(?:si|dir|sidir|sinin|deki|sindeki)?\b|video oyunu|bilgisayar oyunu|animasyon dizi|\banime|manga|"
                    r"\balbüm|stüdyo albüm|tekli(?:si)?\b|\bsingle\b|şarkısı|\bşarkıcı|\brapçi|DJ|müzik grubu|rock grubu|metal grubu|pop grubu|grubudur|\bkanalı\b|"
                    r"\bşirket|\bmarka|A\.Ş\.|holding|yazılım|web site|internet site|uygulaması|işletim sistemi|cep telefonu|akıllı telefon|dizüstü|"
                    r"otomobil|araba modeli|SUV|hatchback|sedan|uçak modeli|yolcu uçağı|savaş uçağı|helikopter|fırkateyn|muhrib|muhrip|denizaltı sınıf|tank modeli|"
                    r"havayolu|hava yolu şirket|havalimanı|havaalanı|metro istasyon|tren istasyon|tramvay|otoyol|karayolu|alışveriş merkezi|gökdelen|rezidans|"
                    r"üniversitesi(?:dir)?\W*$|lisesi|kolej|fakültesi|stadyum|spor salon|arena\b|siyasi parti|partisi(?:dir)?\W*$|milletvekil|seçim bölge|"
                    r"porno|manken|\bmodel(?:dir)?\W*$|fotomodel|influencer|youtuber|yayıncı kuruluş|radyo istasyon|sosyal medya|kripto para|"
                    r"film (?:serisi|şirket)|Marvel|DC Comics|süper kahraman|Star Wars|Yıldız Savaşları|Harry Potter|Pokémon|Naruto|One Piece|Star Trek|Orta Dünya|"
                    r"Tolkien|Doctor Who|Warcraft|kurgusal (?:bir )?karakter|dizisindeki|dizisinin|çizgi film|kurgusal", re.I)
GOK = re.compile(r"\bNGC\b|\bIC \d|PGC|MCG|galaksi(?:dir|si|sidir)?\b|gökada(?:dır|sı|sıdır)|asteroit(?:tir)?\W*$|küçük gezegen|yıldız kümesi|bulutsu(?:su)?(?:dur)?\W*$|ötegezegen", re.I)
TAKSON = re.compile(r"(?:cinsi|familyası|türü|takımı|sınıfı|oymağı|şubesi|alt familyası|altfamilyası)(?:ne|na|nin|nden|ndan)? (?:bağlı|ait|giren|dahil|içinde)|"
                    r"alttürü|(?:bitki|hayvan|böcek|kelebek|güve|örümcek|kuş|balık|mantar|sürüngen|kurbağa|arı|karınca|salyangoz) (?:türü|cinsi|familyası)|taksonlar|endemik", re.I)
LATINCE = re.compile(r"^[A-Z][a-z]+(?:[ -][a-z×.-]+){0,4}$")
MUSTEHCEN = re.compile(r"\bporno|erotik|fetiş|\bseks\b|cinsel (?:ilişki pozisyon|fantezi|oyun)|BDSM|hentai|mastürbasyon|striptiz", re.I)
# ---- Kişiler ------------------------------------------------------------------------------------------------------
KISI = re.compile(r"\((?:[^()]*\b)?(?:d\.|ö\.|doğum|ölüm|h\. |hük|hd\.|saltanat)|\(\s*[^()]*\d{3,4}\s*[-–—]\s*[^()]*\d{3,4}[^()]*\)")
KISI_KAT = re.compile(r"doğumlular|ölenler|[Yy]aşayan insanlar|yılında doğanlar|ölümler$")
MESLEK = re.compile(
    r"\bşair|yazar|edebiyat|romancı|öykücü|hikâyeci|denemeci|oyun yazar|dramaturg|eleştirmen|çevirmen|mütercim|ozan|âşık|halk şair|destancı|manasçı|"
    r"ressam|heykel|hattat|minyatür|nakkaş|müzehhip|tezhip|ebru|gravür|karikatür|seramik sanat|grafik sanat|sanat tarihç|fotoğraf sanat|"
    r"bestekâr|besteci|kompozitör|orkestra şef|virtüöz|tanburi|tamburi|neyzen|udi\b|kemençe|hânende|piyanist|kemancı|opera sanat|soprano|tenor|türkü|halk müziği|"
    r"klasik Türk müziği|sanat müziği|Türk sanat|tiyatro|sinema yönetmen|film yönetmen|yönetmen|senarist|mimar|"
    r"filozof|felsefe|düşünür|bilim insan|bilim adam|bilgin|âlim|alim\b|matematikçi|fizikçi|kimyager|kimyacı|biyolog|botanik|zoolog|gökbilimci|astronom|"
    r"jeolog|coğrafya|coğrafyacı|tarihçi|vakanüvis|arkeolog|antropolog|sosyolog|toplumbilimci|psikolog|psikiyatr|dilbilim|dilci|Türkolog|türkolog|oryantalist|şarkiyat|"
    r"halkbilim|folklor|filolog|sözlükçü|leksikograf|iktisatçı|ekonomist|hukukçu|hukuk bilgin|hekim|doktor|cerrah|eczacı|mühendis|mucit|kâşif|gezgin|seyyah|"
    r"eğitimci|pedagog|gazeteci|yayıncı|matbaacı|kütüphaneci|müfessir|muhaddis|hadis|fakih|fıkıh|kelâm|kelam|mutasavvıf|sufi|sûfî|tasavvuf|şeyh|mürşid|veli\b|evliya|"
    r"imam|halife|sahabe|sahabî|peygamber|aziz|papa\b|patrik|rahip|teolog|ilahiyat|din adam|din bilgin|müftü|"
    r"padişah|sultan|sadrazam|vezir|paşa|beylerbey|şehzade|hanım sultan|valide|hükümdar|hakan|kağan|\bhan(?:ı|ıdır|dır)?\b|\bkral|kraliçe|imparator|çar\b|çariçe|firavun|şah\b|şahı|"
    r"\bbey(?:i|idir|dir)?\b|\bemir|atabey|voyvoda|prens|dük\b|dükü|kont\b|hanedan|kaptan-ı derya|kazasker|şeyhülislam|kadı\b|"
    r"devlet adam|cumhurbaşkan|başbakan|devlet başkan|kumandan|komutan|general|mareşal|amiral|asker\b|subay|kahraman|devrimci|"
    r"diplomat|siyasetçi|politikacı|halk oyun|meddah|karagöz|ortaoyun|hafız|mevlit|tuluat|zeybek|efe\b", re.I)
TURK = re.compile(r"Türk\b|Türki|Osmanlı|Selçuklu|Azerbaycan|Azeri|Kırım|Tatar|Özbek|Kazak|Kırgız|Türkmen|Uygur|Kıbrıs|Göktürk|Karahanlı|Timur|Memlûk|Memlük|Safev|"
                  r"Akkoyunlu|Karakoyunlu|Oğuz|Harezm|Gazneli|Babür|Altın Orda|Hun\b|Avrupa Hun|Bizans|Abbasî|Abbasi|Emevî|Emevi|Endülüs|Eyyûbî|Eyyubi|İlhanlı|Arap|Fars|İranlı|İslam", re.I)
# Türk dünyası dışında yalnız edebiyat, düşünce, sanat, bilim adamları alınır; siyasetçi, asker, mühendis, gazeteci alınmaz
KULTUR_KISI = re.compile(
    r"\bşair|yazar|romancı|oyun yazar|eleştirmen|ressam|heykel|hattat|bestekâr|besteci|filozof|düşünür|bilgin|âlim|matematikçi|fizikçi|kimyager|kimyacı|biyolog|"
    r"gökbilimci|astronom|tarihçi|arkeolog|antropolog|sosyolog|dilbilim|türkolog|oryantalist|şarkiyat|filolog|mucit|kâşif|seyyah|gezgin|mimar|"
    r"padişah|sultan|hükümdar|kağan|hakan|\bkral|kraliçe|imparator|firavun|halife|peygamber|sahabe|aziz|papa\b|mutasavvıf|sufi|teolog|bilim insan|bilim adam|psikanali|psikolog|iktisatçı", re.I)
# Doğum / ölüm yılı ve kişi kategorisi olmayan maddede kişi, cümlenin sonundaki meslekten anlaşılır: "… Bizanslı tarihçi ve şairdir."
KISI_SON = re.compile(
    r"\b(?:yazar|şair|ressam|besteci|bestekâr|mimar|siyasetçi|politikacı|milletvekil|mebus|asker|general|komutan|gazeteci|tarihçi|filozof|düşünür|hekim|"
    r"hukukçu|akademisyen|padişah|hükümdar|kral|kraliçe|imparator|prens|prenses|sultan|vezir|sadrazam|vali|papa|piskopos|rahip|bilgin|âlim|matematikçi|fizikçi|"
    r"gökbilimci|astronom|kâşif|gezgin|seyyah|diplomat|devlet adam|din adam|bilim insan|bilim adam|çevirmen|heykeltıraş|teolog)"
    r"(?:l[ae]r[ıi]ndan biri|[ıiuü]|s[ıiuü])?(?:d[ıiuü]r|t[ıiuü]r|(?:[ıiuü])?yd[ıiuü]|d[ıiuü]|t[ıiuü])?\W*$", re.I)
YER_BIRI = re.compile(r"(?:bölge|eyalet|sanca[kğ]|ada|deniz|okyanus|göl|nehir|ırma[kğ]|vilayet|devlet|prensli[kğ]|krallı[kğ])(?:l[ae]r)?(?:[ıiuü]?n)?d[ae]n bir", re.I)
GENC = re.compile(r"\((?:[^()]*\b)?d\.[^()–-]*(19[6-9]\d|20\d\d)[^()–-]*\)")
YALNIZ_GOSTERI = re.compile(r"\b(?:oyuncu|aktör|aktris|sunucu|manken|model|komedyen|dansçı|şarkıcı|söz yazarı|seslendirme|senarist|yapımcı|DJ|rap)", re.I)
# ---- Eserler ------------------------------------------------------------------------------------------------------
ESER = re.compile(
    r"\b(?:roman(?:ı|ıdır|dır)?|romanlar(?:ı|ıdır)|kitab(?:ı|ıdır)|kitap(?:tır)?|öykü(?:sü|südür|dür)?|hikâye(?:si|sidir|dir)?|öykü kitabı|novella(?:sı|dır)?|şiir(?:i|idir|dir)?|"
    r"şiir kitabı(?:dır)?|gazel(?:i|idir|dir)?|kaside(?:si|sidir|dir)?|mesnevi(?:si|sidir|dir)?|divan(?:ı|ıdır|dır)?|destan(?:ı|ıdır|dır)?|masal(?:ı|ıdır|dır)?|tiyatro (?:oyunu|eseri)(?:dur|dir)?|"
    r"(?:oyun|piyes|trajedi|tragedya|komedi|komedya|dram)(?:u|udur|dur|si|sidir|dir|ı|ıdır)?|opera(?:sı|sıdır|dır)?|bale(?:si|sidir|dir)?|operet(?:i|idir|tir)?|senfoni(?:si|sidir|dir)?|konçerto(?:su|sudur)?|"
    r"tablo(?:su|sudur|dur)?|resim(?:dir)?|resmi(?:dir)?|yağlı boya|fresk(?:i|idir|tir)?|heykel(?:i|idir|dir)?|gravür(?:ü|üdür)?|minyatür(?:ü|üdür)?|mozaik(?:tir)?|"
    r"el yazması(?:dır)?|elyazması(?:dır)?|yazma(?:sıdır|dır)|yazıt(?:ı|ıdır|tır|lar|ları|larıdır)?|ansiklopedi(?:si|sidir|dir)?|sözlük(?:tür)?|sözlüğü(?:dür)?|seyahatname(?:si|sidir|dir)?|"
    r"eser(?:i|idir|dir)?|dergi(?:si|sidir|dir)?|gazete(?:si|sidir|dir)?|mecmua(?:sı|sıdır)?|risale(?:si|sidir|dir)?|türkü(?:sü|südür|dür)?|ağıt(?:ı|ıdır|tır)?|ninni(?:si|dir)?|marş(?:ı|ıdır|tır)?|"
    r"deneme(?:si|sidir|dir)?|anı kitabı|antoloji(?:si|sidir|dir)?|külliyat(?:ı|ıdır)?|makale(?:si|sidir)?|film(?:i|idir|dir)?|belgesel(?:i|idir|dir)?)\W*$", re.I)
FILM = re.compile(r"\bfilm|belgesel", re.I)
KUTU_FILM = {"film bilgi kutusu", "infobox film"}
KUTU_MUZIK = {"albüm bilgi kutusu", "tekli bilgi kutusu", "şarkı bilgi kutusu", "single bilgi kutusu"}
FILM_SON = re.compile(r"\bfilm(?:i|idir|dir|leri|lerinden biri(?:dir)?)?\W*$", re.I)
MUZIK_SON = re.compile(r"\b(?:albüm(?:ü|üdür|dür)?|tekli(?:si|sidir|dir)?|şarkı(?:sı|sıdır|dır)?|parça(?:sı|sıdır|dır)?|EP(?:'si|'sidir)?)\W*$", re.I)
TURK_MUZIK = re.compile(r"Türkçe (?:albüm|şarkı|EP|remiks)|Türk (?:halk müziği|rock|pop|sanat müziği|caz)|Klasik Türk müziği|türküleri|Azerice (?:albüm|şarkı)", re.I)
TURK_DIZI = re.compile(r"Türk (?:televizyon )?dizi|Türk televizyon|Türkçe dizi|Türk (?:dram|komedi|gençlik|tarih|polisiye)\w* dizi|Türk yapımı", re.I)
YAPIT_DISI = re.compile(r"bölümü(?:dür)?\W*$|sezonu(?:dur)?\W*$|festival|yarışma program|yayımlanması bekle|yayınlanması bekle|çekilmesi planlan", re.I)
# ---- Yapılar ve yerler --------------------------------------------------------------------------------------------
YAPI = re.compile(
    r"\b(?:cami(?:si|sidir|dir|i|idir)?|camii(?:dir)?|mescid?(?:i|idir|tir)?|medrese(?:si|sidir|dir)?|türbe(?:si|sidir|dir)?|külliye(?:si|sidir|dir)?|saray(?:ı|ıdır|dır)?|köşk(?:ü|üdür|tür)?|kasr?(?:ı|ıdır)?|konağ?(?:ı|ıdır|k|ktır)?|"
    r"yalı(?:sı|sıdır|dır)?|kale(?:si|sidir|dir)?|hisar(?:ı|ıdır)?|kule(?:si|sidir|dir)?|han(?:ı|ıdır|dır)?|kervansaray(?:ı|ıdır|dır)?|hamam(?:ı|ıdır|dır)?|çeşme(?:si|sidir|dir)?|sebil(?:i|idir)?|köprü(?:sü|südür|dür)?|"
    r"kilise(?:si|sidir|dir)?|manastır(?:ı|ıdır|dır)?|katedral(?:i|idir|dir)?|sinagog(?:u|udur|dur)?|tapına(?:k|ktır|ğı|ğıdır)|anıt(?:ı|ıdır|tır)?|anıt mezar(?:ı|ıdır)?|mezarlı(?:k|ktır|ğı|ğıdır)|müze(?:si|sidir|dir)?|kütüphane(?:si|sidir|dir)?|"
    r"höyü(?:k|ktür|ğü|ğüdür)|tümülüs(?:ü|tür)?|antik (?:kent|şehir|yerleşim|tiyatro|liman)(?:i|idir|tir|dir|dur|ı|ıdır)?|ören yeri(?:dir)?|arkeolojik (?:alan|sit|yerleşim)\w*|kervan yolu|bedesten(?:i|idir|dir)?|çarşı(?:sı|sıdır|dır)?|"
    r"tekke(?:si|sidir|dir)?|dergâh(?:ı|ıdır)?|zaviye(?:si|sidir)?|cemevi(?:dir)?|su kemeri(?:dir)?|sarnı(?:ç|çtır|cı|cıdır)|yerleşim(?:i|idir|dir)?|yapı(?:sı|sıdır|dır)?|kaya mezar\w*)\W*$", re.I)
YER = re.compile(
    r"\b(?:ülke(?:si|sidir|dir)?|cumhuriyet(?:i|idir|tir)?|devlet(?:i|idir|tir)?|krallı(?:k|ktır|ğı|ğıdır)|imparatorlu(?:k|ktur|ğu|ğudur)|beyli(?:k|ktir|ği|ğidir)|hanlı(?:k|ktır|ğı|ğıdır)|hanedan(?:ı|ıdır|dır)?|sultanlı(?:k|ktır|ğı|ğıdır)|"
    r"emirli(?:k|ktir|ği|ğidir)|eyalet(?:i|idir|tir)?|başkent(?:i|idir|tir)?|şehir(?:dir)?|şehri(?:dir)?|kent(?:i|idir|tir)?|kasaba(?:sı|sıdır|dır)?|il(?:i|idir|dir)?|ilçe(?:si|sidir|dir)?|bölge(?:si|sidir|dir)?|yarımada(?:sı|sıdır|dır)?|ada(?:sı|sıdır|dır)?|adalar|adaları(?:dır)?|takımada(?:sı|dır)?|"
    r"dağ(?:ı|ıdır|dır)?|dağlar(?:ı|ıdır)?|dağ silsilesi|yanardağ(?:ı|ıdır|dır)?|volkan(?:ı|ıdır|dır)?|tepe(?:si|sidir|dir)?|ova(?:sı|sıdır|dır)?|yayla(?:sı|sıdır|dır)?|plato(?:su|sudur|dur)?|vadi(?:si|sidir|dir)?|kanyon(?:u|udur|dur)?|çöl(?:ü|üdür|dür)?|"
    r"nehir(?:dir)?|nehri(?:dir)?|ırma(?:k|ktır|ğı|ğıdır)|çay(?:ı|ıdır|dır)?|dere(?:si|sidir|dir)?|akarsu(?:yu|yudur|dur)?|göl(?:ü|üdür|dür)?|deniz(?:i|idir|dir)?|körfez(?:i|idir|dir)?|boğaz(?:ı|ıdır|dır)?|koy(?:u|udur|dur)?|burun(?:dur)?|burnu(?:dur)?|"
    r"kıta(?:sı|sıdır|dır)?|okyanus(?:u|udur|tur)?|şelale(?:si|sidir|dir)?|mağara(?:sı|sıdır|dır)?|semt(?:i|idir|tir)?|liman(?:ı|ıdır|dır)?|orman(?:ı|ıdır|dır)?|geçid?(?:i|idir|t|ttir)|park(?:ı|ıdır|tır)?|barajı?(?:dır)?|kaplıca(?:sı|sıdır|dır)?)\W*$", re.I)
KOY = re.compile(r"\b(?:köy|köyü|köydür|köyüdür|mahalle|mahallesi|mahalledir|mahallesidir|belde|beldesi|beldedir|beldesidir|komün|komündür|belediye|belediyesi|belediyedir|belediyesidir|bucak|bucaktır|kontluk|kontluktur|mezra|mezrasıdır|civil parish|yerleşim yeri|yerleşim yeridir|yerleşim birimidir|idari birim\w*|nahiye\w*|sayım bölgesi\w*)\W*$", re.I)
KOY_TR = re.compile(r"\b(?:köy|mahalle|belde)(?:ü|si|sidir|dir|dür|üdür)?\W*$", re.I)
IL_ILCE = re.compile(r"\bil(?:i|inin|ine|inde)\b|ilçesi", re.I)
IL_DISI = re.compile(r"Hindistan|İran|Azerbaycan|Yunan|Bulgar|Pakistan|Çin|Kosova|Makedonya|Romanya|Irak|Suriye|Ermenistan|Vietnam|Endonezya", re.I)
COGRAFYA = re.compile(r"\b(?:nehir|nehri|ırmak|ırmağı|akarsu|göl|gölü|deniz|denizi|körfez|körfezi|boğaz|boğazı|dağ|dağı|dağları|yanardağ|yanardağı|volkan|ada|adası|adaları|takımada|"
                      r"yarımada|yarımadası|çöl|çölü|okyanus|okyanusu|şelale|şelalesi|vadi|vadisi|ova|ovası|plato|platosu|kanyon|kanyonu|mağara|mağarası|burun|burnu|"
                      r"cumhuriyet|cumhuriyeti|krallık|krallığı|imparatorluk|imparatorluğu|hanlık|hanlığı|devlet|devleti|başkent|başkenti)(?:d[ıiuü]r|t[ıiuü]r)?\W*$", re.I)
KUTU_YER = {"ülke bilgi kutusu", "akarsu bilgi kutusu", "su kütlesi bilgi kutusu", "dağ bilgi kutusu", "ada bilgi kutusu", "türkiye ilçe bilgi kutusu", "türkiye il bilgi kutusu",
            "eski idari birim bilgi kutusu", "şelale bilgi kutusu", "mağara bilgi kutusu", "korunan alan bilgi kutusu"}
KUTU_YAPI = {"cami bilgi kutusu", "dinî yapı bilgi kutusu", "arkeolojik sit bilgi kutusu", "dünya mirasları bilgi kutusu", "müze bilgi kutusu", "köprü bilgi kutusu", "çeşme bilgi kutusu", "anıt bilgi kutusu",
             "kilise bilgi kutusu", "yapı bilgi kutusu", "mezarlık bilgi kutusu", "askerî yapı bilgi kutusu", "askeri yapı bilgi kutusu"}
KUTU_KAVRAM = {"-", "mineral bilgi kutusu", "yiyecek bilgi kutusu", "hazır gıda bilgi kutusu", "i̇çecek bilgi kutusu", "dil bilgi kutusu", "dil ailesi bilgi kutusu", "etnik grup bilgi kutusu", "hastalık bilgi kutusu",
               "infobox medical condition (new)", "anatomi bilgi kutusu", "müzik türü bilgi kutusu", "sure bilgi kutusu", "i̇lah bilgi kutusu", "bayram bilgi kutusu", "kimya bilgi kutusu", "antlaşma bilgi kutusu",
               "savaş bilgi kutusu", "olay bilgi kutusu", "sivil çatışma bilgi kutusu", "çatışma bilgi kutusu", "para bilgi kutusu", "gezegen bilgi kutusu", "yıldızkutusu", "sayı bilgi kutusu", "ipa temel bilgi kutusu", "i̇laç bilgi kutusu",
               "siyasi makam bilgi kutusu", "aile bilgi kutusu", "köpek ırkı bilgi kutusu", "bilgi kutusu", "deprem bilgi kutusu", "arma bilgi kutusu", "bayrak bilgi kutusu", "silah bilgi kutusu", "aziz bilgi kutusu",
               "askeri ödül bilgi kutusu", "takvim bilgi kutusu", "müzik aleti bilgi kutusu", "çalgı bilgi kutusu", "yazı sistemi bilgi kutusu", "element bilgi kutusu", "oyun bilgi kutusu", "tören bilgi kutusu", "kumaş bilgi kutusu"}
# Kurum, konsolosluk, tatbikat gibi sözlük maddesi sayılmayacak başlar (Türk kültür kurumları hariç)
KURUM = re.compile(r"\b(?:kurum|kuruluş|örgüt|derne[kğ]|dernek|vak[ıf]f|vakıf|federasyon|konfederasyon|sendika|kulüb|kulüp|bakanlı|müdürlü|enstitü|ajans|"
                   r"komisyon|komite|konsey|merkez|organizasyon|topluluk|topluluğ|birli[kğ]|fakülte|üniversite|okul|parti|grup|grub|takım|şube|firma|banka|"
                   r"konsoloslu|büyükelçili|tatbikat|operasyon|yarışma|festival|ödül|konferans|sergi|proje|program|etkinli|kampanya|kasırga|tayfun|fırtına|"
                   r"fenomen|mem|internet)\w*\W*$", re.I)
KULTUR_KURUM = re.compile(r"Türk\b|Osmanlı|Selçuklu|İslam|tasavvuf|edebiyat|\bşiir|tarihî|tarikat|Orta Çağ|Antik", re.I)
KUTU_CANLI = re.compile(r"takso|taxobox|mikomorf")
KUTU_DISI = {"video oyunu bilgi kutusu", "doctor who bölüm bilgi kutusu", "akademik dergi bilgi kutusu"}
KUTU_ESER = {"kitap bilgi kutusu", "tiyatro oyunu bilgi kutusu", "opera bilgi kutusu", "sanat eseri bilgi kutusu", "dergi bilgi kutusu", "gazete bilgi kutusu", "marş bilgi kutusu", "infobox book"}


def siniflandir(d):
    """(tür, önem) ya da None. d: t başlık, b bilgi kutusu, k kategoriler, c ilk cümle, n madde uzunluğu."""
    t, b, c, n = d["t"], d["b"], d["c"], d["n"]
    kat = " ; ".join(d["k"])
    if len(c) < 25 or len(c) > 700 or c.endswith(":") or "nlam ayrım" in kat or baslik_disi(t):
        return None
    if re.search(r"gelebilir|aşağıdaki|şunlar", c[-60:]) or re.search(r"\{|\}|\|", c):
        return None
    if re.search(r"(?:^|[\s,(])['’](?:n?[ıiuü]n|n?[ae]|[dt][ae]n?|y[ıiuü]|l[ae])\b|(?:^|, )tarafından", c):
        return None  # şablondan gelen ad düşmüş: "Yönetmenliğini 'ın yaptığı, tarafından yazılan …"
    if KOY_TR.search(c) and IL_ILCE.search(c) and not IL_DISI.search(c):
        return "köy"  # Türkiye'de köy, mahalle ve belde: yalnız adı sözlükte olmayanlar aktarılır (aktar_ek.py)
    if MUSTEHCEN.search(t + " " + c) or b in KUTU_DISI:
        return None
    if b in KUTU_FILM or (FILM_SON.search(c) and not KISI.search(c[:200])):
        return "eser" if FILM.search(c) and not YAPIT_DISI.search(c) else None
    if b in KUTU_MUZIK:
        return "eser" if MUZIK_SON.search(c) and TURK_MUZIK.search(kat + " " + c) else None
    if b == "televizyon bilgi kutusu":
        return "eser" if re.search(r"dizi", c, re.I) and TURK_DIZI.search(kat + " " + c) and not YAPIT_DISI.search(c) else None
    if SPOR.search(c) or SPOR.search(kat):
        return None
    # canlılar: yalnız Türkçe adı olanlar
    if KUTU_CANLI.search(b) or TAKSON.search(c) or "taksonlar" in kat:
        ad = t.split(" (")[0]
        if re.search(rf"\([^)]*\b{re.escape(ad)}\b", c) or (LATINCE.match(ad) and not re.search(r"^[^,(]*\([^)]*[A-Z][a-z]+", c)):
            return None  # başlığın kendisi Latince ad; Türkçe adı olan türler "Kızıl tilki (Vulpes vulpes)" biçimindedir
        ilk = t.split(" (")[0].split()[0].lower()
        if re.search(rf"\b{re.escape(ilk)}\w* (?:cinsi|familyası|türü|takımı)", c, re.I) and LATINCE.match(t):
            return None
        if not re.search(r"[çğışöüÇĞİŞÖÜ]", t) and re.match(rf"{re.escape(t.split(' (')[0])}\W", c) and LATINCE.match(t) and not re.search(r"\([^)]*[A-Z][a-z]+", c):
            return None
        return "canlı"
    if GOK.search(c) or GOK.search(t):
        return None
    if b not in KUTU_YER and (KISI.search(c[:260]) or KISI_KAT.search(kat)):  # Vichy Fransası (Temmuz 1940 - Eylül 1944) kişi değil
        s = c
        turk = TURK.search(s) or TURK.search(kat)
        if turk and re.search(r"\boyuncu|aktör|aktris|şarkıcı|ses sanatçı|yorumcu", s, re.I) and not re.search(r"manken|\bmodel|influencer|youtuber|yarışmacı", s, re.I):
            return "kişi" if n > 2500 else None  # sahne, perde ve müzik sanatçıları
        if n > 2500 and re.search(r"\bTürk\b|Türkiye|Osmanlı", s + " " + kat) and (re.search(r"ölenler|ölümler", kat) or re.search(r"\bö\.", c)):
            return "kişi"  # Osmanlı ve Cumhuriyet döneminin ölmüş kişileri: devlet adamı, asker, bürokrat, iş insanı …
        if not MESLEK.search(s):
            return None
        if turk:
            if n < 4000 and GENC.search(c) and YALNIZ_GOSTERI.search(s) and not re.search(r"\bşair|yazar\b|romancı|ressam|besteci|bilim|profesör|tarihçi", s, re.I):
                return None
            if re.search(r"siyasetçi|milletvekil|politikacı|bürokrat", s, re.I) and not KULTUR_KISI.search(s) and not re.search(r"Osmanlı|başbakan|cumhurbaşkan|devlet adam", s):
                return None
            return "kişi"
        if not KULTUR_KISI.search(s) or (YALNIZ_GOSTERI.search(s) and not re.search(r"\bşair|romancı|ressam|filozof|besteci(?!.*(?:rock|pop|caz))", s, re.I)):
            return None
        return "kişi"
    if b == "kitap serisi bilgi kutusu" and re.search(r"\bTürk", kat) and re.search(r"roman|kitap", c, re.I):
        return "eser"  # İnce Memed dörtlüsü
    if (b in KUTU_ESER or ESER.search(c)) and not re.search(r"(?:zek[aâ]|çocuk|halk|seyirlik|sokak|akıl|strateji|köy|şans|talih|top) oyunu(?:dur)?\W*$", c, re.I):
        if FILM.search(c):
            return None  # yukarıda karara bağlandı
        if re.search(r"video oyun|bilgisayar oyun|kart oyunu|masa oyunu|konsol|Nintendo|PlayStation|Xbox|televizyon|\balbüm|\banime|\bmanga|çizgi roman|strateji|platform oyun|rol yapma|nişancı|tarafından geliştirilen|geliştirilmekte|MMORPG|masaüstü", c, re.I):
            return None
        return "eser"
    if b in KUTU_YAPI or YAPI.search(c):
        if GUNCEL.search(c):
            return None
        if re.search(r"\byapı(?:sı|sıdır|dır|lar\w*)?\W*$", c, re.I) and re.search(r"v[üu]cu[td]|hücre|be[yh]?yin|beyn|doku|sinir|kemi[kğ]|\bkas|protein|molekül|"
                                                                               r"matemat|cebir|organ|embriyo|bitki|anatomi|kristal|dilbilim|toplum", c, re.I):
            return "kavram"
        return "yapı"
    if b in KUTU_YER or YER.search(c) or "yerleşim" in b:
        if KOY.search(c):
            return None
        yakin = re.search(r"Türkiye|Kıbrıs|Azerbaycan|Osmanlı|Selçuklu|Anadolu", c) or re.search(r"Türkiye|Osmanlı|Kıbrıs", kat)
        if yakin and not re.search(r"ABD|Amerika", c):
            return "yer"
        # Türkiye dışında: ülke, tarihî devlet, büyük şehir ve coğrafya; ilçe ve kasaba düzeyi alınmaz
        if re.search(r"ilçe|kasaba|kontluğ|eyaletinde yer alan|idari", c[-90:], re.I) or ", " in t:
            return None
        return "yer" if n > 4000 or (COGRAFYA.search(c) and n > 1200) else None
    if KOY.search(c):
        return None
    if b not in KUTU_KAVRAM or GUNCEL.search(c):
        return None
    if re.search(r"(?:köy|mahalle|ilçe|belde|kasaba|belediye)(?:l[ae]r)?(?:[ıi]?n|sin)?d[ae]n bir", c, re.I):
        return None  # "… ilçesindeki köylerden biridir"
    ad = t.split(" (")[0].split()
    if KISI_SON.search(c) and all(w[0].isupper() or w in ("bin", "ibn", "de", "von", "van", "ve") for w in ad) and (len(ad) > 1 or re.search(r"d[ıiuü]\W*$", c)):
        return "kişi"
    if YER_BIRI.search(c[-60:]):
        return "yer"
    if re.search(r"şarkıları|albümleri|dizileri|oyunları\b|filmleri|şirketleri|yazılım|markaları|karakterleri|bölümleri|partileri|kulüpleri|grupları|üniversiteleri|(?<!psikoloji )(?<!felsefe )okulları|havaliman|istasyon|kurumları|kuruluşları|örgütleri|dernekleri|ödülleri|festivalleri|yarışmaları|takımları|ordusu|birlikleri|web siteleri|programlama dilleri|otomobiller|mayınlar|silahları|uçaklar|gemileri|roketler|uyduları|uzay görev", kat, re.I):
        return None
    if KURUM.search(c) and not KULTUR_KURUM.search(c) and b != "etnik grup bilgi kutusu":
        return None
    # "İran'da vahşi yaşam", "Japonya'daki resmî tatiller": madde başı değil, konu başlığı
    if re.search(r"['’](?:da|de|ta|te|nda|nde)(?:ki)?\b|\btarihi$|\btarihçesi$|\bkültürü$|\bekonomisi$|\bcoğrafyası$", t) or len(t.split(" (")[0].split()) > 6:
        return None
    kokler = [k[:4] for k in re.findall(r"[a-z0-9]+", ascii_(t.split(" (")[0])) if len(k) > 1]
    if len(c) < 35 or (kokler and not any(k in ascii_(c) for k in kokler)):
        return None  # cümle maddeyi anmıyor: "Phasmidia olarak da bilinirler."
    if re.search(r"\btablet|akıllı saat|kamera modeli|bilgisayar modeli|sunucu|dosya biçimi|protokolü|programlama dili|ürün(?:ü|üdür|dür)?\W*$|yayımlanan|kurucusu|ABD (?:Ordusu|Donanması)", c, re.I):
        return None
    return "kavram"


# ---- Yazar sayfalarındaki eser listeleri --------------------------------------------------------------------------
_BOLUM = re.compile(r"^(={2,6})[ \t]*(.*?)[ \t]*\1[ \t]*$", re.M)
_ESER_BOLUM = re.compile(r"^(?:başlıca |bazı |seçilmiş |seçme |yayımlanmış |basılı |önemli )?(?:eser|yapıt|kitap|roman|öykü|hik[aâ]ye|şiir|oyun|tiyatro oyun|deneme|beste|"
                         r"divan|inceleme|araştırma|anı|hatıra|gezi|çocuk kitap|çocuk roman|masal|mizah|biyografi|antoloji|mesnevi|manzum|mensur|piyes|libretto|opera|senfoni|"
                         r"tablo|heykel)", re.I)
_BOLUM_DISI = re.compile(r"hakkında|çevir|rol aldığı|yönettiği|oynadığı|filmograf|diskograf|makale|ödül|başvuru|kaynak|sadeleştir|yayına hazır|hazırladı|editör|çocukları|çocukluğ|"
                         r"besteleyen|besteciler|uyarlama|üzerine|seslendir|görev|sergi|tez\b|bildiri|ortak|İngilizce|Almanca|Fransızca|Rusça|Arapça$|Farsça$", re.I)
_TUR_ADI = [(r"şiirler[ıi]?\s*$", "Şiir"), (r"şiir", "Şiir kitabı"), (r"çocuk", "Çocuk kitabı"), (r"roman", "Roman"), (r"öykü|hik[aâ]ye", "Öykü kitabı"), (r"oyun|piyes|tiyatro", "Tiyatro oyunu"), (r"deneme", "Deneme"),
            (r"\banı|hatıra", "Anı"), (r"gezi", "Gezi yazısı"), (r"masal", "Masal"), (r"mesnevi", "Mesnevi"), (r"antoloji", "Antoloji"), (r"biyografi", "Biyografi"), (r"inceleme|araştırma", "İnceleme"),
            (r"beste|senfoni|opera", "Beste"), (r"tablo|resim", "Resim"), (r"heykel", "Heykel"), (r"mizah", "Mizah")]
_YAZAR = re.compile(r"\bşair|yazar|romancı|öykücü|hikâyeci|denemeci|eleştirmen|ozan|âşık|bestekâr|besteci|ressam|heykel|filozof|düşünür|âlim|alim\b|bilgin|tarihçi|edebiyat|mutasavvıf|"
                    r"mütercim|dilbilimci|türkolog|folklor|halkbilim|müfessir|muhaddis|fakih|gezgin|seyyah|sözlükçü|vakanüvis", re.I)
_YIL = re.compile(r"(?<!\d)(1[0-9]\d\d|20[0-3]\d)(?!\d)")
_YAYINEVI = re.compile(r"yay[ıi]n|yay\.|matbaa|basımevi|kitabevi|neşriyat|press|vakfı|üniversitesi|\bs\.|cilt|baskı|ISBN|https?:|www\.", re.I)


def _tur_adi(metin):
    return next((ad for desen, ad in _TUR_ADI if re.search(desen, metin, re.I)), None)


def eser_satiri(ham, bolum=""):
    """Eser listesindeki bir satır → (ad, yıl, tür) ya da None. "* ''Kör Kuyu'' (roman, 1973)" → ("Kör Kuyu", "1973", "Roman")"""
    ham = re.sub(r"^[*#:\s]+", "", ham).strip()
    if not ham or ham[0] in "{|!;=":
        return None
    vurgulu = re.match(r"(?:[\d/. –-]{4,12}[:\s–-]+)?(?:'{2,5}|[\"“”«„])+\s*(.+?)\s*(?:'{2,5}|[\"“”»])", ham) or re.match(r"(?:\d{4}\s*[:–-]\s*)?(\[\[[^\]]+\]\])", ham)
    duz = parantez_duzelt(duz_metin(ham))
    duz = metin_onar(re.sub(r"[\"“”«»„]", "", duz)) or ""
    tur = _tur_adi(re.sub(r"^[^(,–-]*", "", duz)) or _tur_adi(bolum)
    if vurgulu:
        ad = metin_onar(re.sub(r"[\"“”«»„]", "", duz_metin(vurgulu.group(1)))) or ""
    else:
        ad = re.sub(r"^(?:\d{1,2}[/.])?\d{4}\s*[:–-]\s*|^\d{1,3}[.)-]\s+", "", duz)
        ad = re.split(r"\s*\(|,\s|\s[–—-]\s|\s/\s|/\d{4}|;|\.\s|:\s*$", ad)[0]
    ad = re.sub(r"\s*[(\[].*$|,\s*(?:1[0-9]|20)\d\d$", "", re.sub(r"^\d\d\?+\s*[:–-]\s*", "", ad)).strip(" .,:;–-*'’")
    if not (3 <= len(ad) <= 80) or len(ad.split()) > 10 or not (ad[0].isupper() or ad[0].isdigit()) or ad.isdigit():
        return None
    if _YAYINEVI.search(ad) or re.search(r"[^\W\d_A-Za-zÇĞİÖŞÜçğıöşüÂÎÛâîûêéô]", ad) or re.search(r"\b(?:vb|vs|bkz|ile birlikte|adlı|üzerine bir|hakkında)\b", ad):
        return None
    if re.search(r"(?:[dt][ıiuü]r|[ae]r|[ıiuü]r|mıştır|miştir)$", ad) and len(ad.split()) > 2 and not vurgulu:
        return None  # eser adı değil, eseri anlatan cümle: "Müretteb bir divandır"
    yil = _YIL.search(duz.replace(ad, " ", 1))
    return ad, yil.group(1) if yil else None, tur


def eserler(x):
    """Madde metnindeki "Eserleri / Kitapları / Şiir …" bölümlerinden eser listesi."""
    baslar = list(_BOLUM.finditer(x))
    out, ust, gorulen = [], None, set()
    for i, b in enumerate(baslar):
        sev, ad = len(b.group(1)), re.sub(r"['\[\]]", "", _REF_BASLIK.sub("", b.group(2)))
        if ust and sev <= ust[0]:
            ust = None
        if _BOLUM_DISI.search(ad):
            if not ust:
                continue
            ust = ust if sev > ust[0] else None
            continue
        if not ust and not _ESER_BOLUM.search(ad):
            continue
        ust = ust or (sev, ad)
        govde, alt = x[b.end():baslar[i + 1].start() if i + 1 < len(baslar) else len(x)], ad
        for satir in govde.split("\n"):
            s = satir.strip()
            if s[:1] == ";" or (s.startswith(") and s.endswith(")):
                alt = re.sub(r"[;':]", "", s)  # ";Romanları" ara başlığı
                continue
            if s[:1] not in ("*", "#") or _BOLUM_DISI.search(alt):
                continue
            e = eser_satiri(s, alt if _tur_adi(alt) else ad)
            if e and normal(e[0]) not in gorulen:
                gorulen.add(normal(e[0]))
                out.append(e)
    return out[:80]


_REF_BASLIK = re.compile(r"<ref\b.*", re.S)

# ---- Döküm okuma --------------------------------------------------------------------------------------------------
_SAYFA = re.compile(r"<page>(.*?)</page>", re.S)
_KUTU = re.compile(r"\{\{\s*([^{}|\n]+?)\s*(?=[|\n}]|<!--)")
_KUTU_MU = re.compile(r"kutusu|taksokutu|taxobox|taksobox|infobox|^kişi$|yerleşim")
_NITELIK = re.compile(r"^(.+?) \(([^()]+)\)$")
_IPA = re.compile(r"[\u0250-\u02af\u02c8\u02cc\u0300-\u036f\u0700-\u074f]")


def _baslik_harfi(ad, metin, sinif):
    """Vikipedi her başlığı büyük harfle başlatır; metinde küçük harfle geçen kavramın ilk harfi küçültülür (Öjenik → öjenik)."""
    if sinif not in ("kavram", "canlı") or not ad[0].isupper() or (len(ad) > 1 and ad[1].isupper()):
        return ad
    kucugu = kucuk(ad[0]) + ad[1:]
    kucuk_say = len(re.findall(rf"(?<![\w.]){re.escape(kucugu)}", metin))
    buyuk_say = len(re.findall(rf"(?<=[a-zçğıöşü,] ){re.escape(ad)}", metin))  # cümle içinde büyük harfle
    return kucugu if kucuk_say > buyuk_say else ad


def _tanim(c, t):
    """İlk cümle: söyleniş (IPA) parçaları ayıklanır, başlığı düşmüş cümle tamamlanır."""
    if c.startswith(","):
        c = _NITELIK.sub(r"\1", t) + c
    if _IPA.search(c):
        c = re.sub(r"\(([^()]*)\)", lambda m: "(" + ";".join(p for p in m.group(1).split(";") if not _IPA.search(p)) + ")", c)
        c = _IPA.sub("", c)
    c = re.sub(r"([dt][ıiuü]r)\s*:$", r"\1.", c)  # listeye bağlanan tam cümle: "… kabul edilmektedir:"
    return metin_onar(parantez_duzelt(c)) or ""


def sayfalari_isle(blok):
    out = []
    for p in _SAYFA.findall(blok):
        if "<ns>0</ns>" not in p:
            continue
        t = html.unescape(re.search(r"<title>(.*?)</title>", p, re.S).group(1))
        yon = re.search(r'<redirect title="(.*?)"', p)
        if yon:
            out.append({"yon": t, "hedef": html.unescape(yon.group(1))})
            continue
        m = re.search(r"<text[^>]*>(.*?)</text>", p, re.S)
        if not m or baslik_disi(t):
            continue
        x = m.group(1)
        kat = [html.unescape(k).strip() for k in re.findall(r"\[\[\s*(?:Kategori|Category|kategori)\s*:\s*([^\]|]+)", x)]
        i = x.find("\n==")
        giris = (x[:i] if i > 0 else x)[:90000]  # uzun bilgi kutuları girişi geriye iter
        kutu = next((a for a in (k.lower() for k in _KUTU.findall(html.unescape(giris))[:40]) if _KUTU_MU.search(a)), "-")
        c = _tanim(ilk_cumle(parantez_duzelt(giris_paragrafi(duz_metin(giris)))), t)
        sinif = siniflandir({"t": t, "b": kutu, "k": kat, "c": c, "n": len(x)})
        if not sinif:
            continue
        n = _NITELIK.match(t)
        ad = _baslik_harfi(n.group(1) if n else t, duz_metin(html.unescape(x[:20000])), sinif)
        d = {"baslik": ad, "sinif": sinif, "tanim": c, "sayfa": t}
        if n:
            d["nitelik"] = n.group(2)
        out.append(d)
        if sinif == "kişi" and _YAZAR.search(c) and (TURK.search(c) or TURK.search(" ; ".join(kat))) and not re.search(r"oyuncu|şarkıcı|sunucu", c):
            es = eserler(html.unescape(x))
            if es:
                d["eserler"] = es
    return out


def bloklar(akis):
    b = ""
    while parca := akis.read(1 << 24):
        b += parca
        i = b.rfind("</page>") + 7
        if i > 7:
            yield b[:i]
            b = b[i:]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    maddeler, yonler = [], []
    akis = io.TextIOWrapper(dokum_ac(sys.argv[1]), encoding="utf-8")
    with Pool() as havuz:
        for sonuc in havuz.imap(sayfalari_isle, bloklar(akis)):
            for d in sonuc:
                (yonler if "yon" in d else maddeler).append(d)
    sayfa = {d["sayfa"]: d for d in maddeler}
    for y in yonler:  # yönlendirmeler: "Halide Edip" → "Halide Edib Adıvar"
        d = sayfa.get(y["hedef"])
        if d and "(" not in y["yon"] and len(y["yon"]) <= 60 and normal(y["yon"]) not in (normal(d["baslik"]), ""):
            d.setdefault("baska", []).append(y["yon"])
    maddeler.sort(key=lambda d: d["sayfa"])
    with open(HEDEF, "wb") as ham, gzip.GzipFile(fileobj=ham, mode="wb", mtime=0, filename="") as f:  # belirlenimci çıktı
        for d in maddeler:
            if d["sayfa"] == d["baslik"]:
                del d["sayfa"]
            f.write((json.dumps(d, ensure_ascii=False) + "\n").encode("utf-8"))
    print(f"{len(maddeler)} madde: {dict(Counter(d['sinif'] for d in maddeler))}; yazar sayfalarından "
          f"{sum(len(d.get('eserler', ())) for d in maddeler)} eser, {sum(len(d.get('baska', ())) for d in maddeler)} başka ad; "
          f"{HEDEF.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
