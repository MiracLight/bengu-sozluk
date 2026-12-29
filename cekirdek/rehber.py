"""Bengü Rehber — doğal dildeki soruyu anlayıp doğru aramaya çeviren katman.

İki parçadan oluşur:
  1. Kural tabanlı çözümleyici (her bilgisayarda, modelsiz, anında): niyet + kavram + süzgeçler (köken, tür, yazar, dönem)
  2. Anlamsal arama (cekirdek/anlam.py, isteğe bağlı): kavramı sözlükteki tanımıyla genişletip anlamca yakın
     kayıtları / beyitleri bulur.
Rehber hiçbir zaman tanım ya da metin üretmez; döndürdüğü her şey sözlükteki kaynaklı kayıtlardır.
"""
import logging
import re
import sqlite3
import unicodedata

from . import anlam, arama, ceviri, cozumleme, derlem
from .normal import normal, kucuk, arap_mi, tanim_parcalari

KOKEN_SOZ = [(r"\bfarsca\b|\bfarsi\b|\bacemce\b", "Fa"), (r"\barapca\b", "Ar"),
             (r"\boz turkce\b|\bturkce kokenli\b|\bturk kokenli\b", "T"),
             (r"\bfransizca\b|\bbati dil|\bitalyanca\b|\bingilizce kokenli\b", "Bt")]
TUR_SOZ = [(r"\batasoz", "atasözü"), (r"\bdeyim", "deyim"), (r"\btamlama", "tamlama")]  # sanat: SANAT_SOZ
TANIK_SOZ = r"\bbeyit|\bbeyti|\bdize|\bmisra|\bsiir|\bgecen\b|\bgectigi\b|\bgecti\b|\bkullandigi\b|\btanik|\bdortluk|\byazit"
DONEM_SOZ = [(r"islamiyet oncesi\w*|islam oncesi\w*|gokturk\w*|orhun( yazit\w*)?|eski turk\w*|\byazit\w*", ("donem", "islam-oncesi")),
             (r"\bkarahanli\w*|kutadgu|gecis donem\w*", ("donem", "gecis")),
             (r"\bdivan (siir|edebiyat)\w*|\bdivan\b|\bklasik (siir|edebiyat)\w*", ("gelenek", "Divan")),
             (r"\bhalk (siir|edebiyat|ozan)\w*|\basik\b", ("gelenek", "Halk")),
             (r"\btekke\w*|\btasavvuf\w*|\bsufi\b|\balevi\w*|\bbektasi\w*", ("gelenek", "Tekke")),
             (r"\btanzimat\w*|servet.i funun\w*|\bfecr\w*|\bmilli edebiyat\w*|\bbati etkisi\w*|\bmesrutiyet\w*", ("donem", "bati")),
             (r"\bcumhuriyet\w*|\bgunumuz\w*", ("donem", "gunumuz"))]
# "Eski / Osmanlıca bir kelime" isteğini anlatan sözler (kavramdan ayıklanır)
OSM_IPUCU = (r"\beski (bi |bir )?(kelime|sozcuk|soz|ifade|tabir|karsilig)\w*|\beski (dil|turkce|soyleyis|edebiyat dil)\w*|"
             r"\beskiden (ne|nasil) (den|soyl)\w*|\beskiden\b|\bdivan dilinde\w*|\bdivan sairleri\w*|\beskilerin\b|"
             r"\bosmanlica\w*|\blugat\w*")
OSM_KARSILIK = r"osmanlica(si|sini|ca)?\b|osmanlica karsilig|eski (dilde|turkcede|soyleyis)|karsilig|yerine kullan|" + OSM_IPUCU
# Yeni niyetler
COZUMLE_SOZ = (r"^(cozumle|coz|acikla|sadelestir|tahlil et)\b|\b(beyti|beytin|misrayi|misrain|dizeyi|ifadeyi|tamlamayi|siiri) "
               r"(cozumle|acikla|sadelestir|tahlil)|gunumuz turkcesine (cevir|aktar)|ne anlatiyor")
KAFIYE_DESEN = [
    (r"[\"“]?-?([^\s\"”]+)[\"”]? (?:ile|iyle|yla|la|le|ekiyle|hecesiyle) (?:biten|sonlanan|biter)", "son"),
    (r"[\"“]?-?([^\s\"”]+)[\"”]? (?:ile|iyle|yla|la|le) (?:baslayan|baslar)", "bas"),
    (r"[\"“]?([^\s\"”]+)[\"”]? (?:ile |kelimesiyle |kelimesine |sozcugune |ya |ye |a |e )?(?:kafiyeli|uyakli)", "kafiye"),
]
KARSILASTIR = [r"(\S+) (?:ile|ve) (\S+?) (?:arasindaki fark|arasinda ne fark|arasindaki ayrim|farki\b|farklari|nasil ayrilir|karsilastir)",
               r"(\S+) (?:ile|ve) (\S+?)(?:yi|yı|i|ı|u|ü)? karsilastir"]
KOKEN_DESEN = r"(\S+?)(?: kelimesinin| sozcugunun)? (?:kokeni|kokenini|koken nedir|etimoloji|nereden gel|hangi dilden|asli ne|aslı ne)"
ILGILI_DESEN = (r"(\S+?)(?: kelimesinin| sozcugunun| kelimesiyle| sozcuguyle| ile)? "
                r"(es ?anlamli|zit ?anlamli|karsit ?anlamli|karsiti|ziddi|zitti|benzer anlamli|ayni anlama gelen|ayni anlamli|"
                r"ayni anlamdaki)")
YAZAR_SORU = r"\bkimdir\b|\bhayati\b|\bbiyografi|\beserleri\b|\bne yazmis|\bnerede dog|\bkim\b"
YAZARLAR_SORU = r"\b(sairleri|sairler|yazarlari|yazarlar|ozanlari|ozanlar|edebiyatcilari|temsilcileri)\b"
ANLAM_SORU = (r"\bne demek|\banlami\b|\banlamini\b|\banlamlari\b|\bmanasi\b|\bnedir\b|\bne anlama gel|gunumuz turkcesi|"
              r"bugunku karsilig|turkcesi (ne|nedir)")
ANLAMINDA = r"(.+?)\s+(?:anlamina gelen|anlamina gelir|anlamindaki|anlaminda|manasina gelen|manasinda|demek olan|karsiligi olan)"
KONULU = r"(.+?)\s+(?:ile ilgili|hakkinda|konulu|temali|uzerine|anlatan|islenen|isleyen|uzerineki)"
DOLGU = set("""bir bu su o ve ile icin gibi kadar en cok daha hangi ne neler nedir nelerdir mi mu mı mü var mi
    bana bize lutfen goster listele bul ara soyle yaz verir misin ver olan olarak kelime kelimeler kelimesi sozcuk sozcukler
    sozcugu soz sozler sozleri ifade ifadeler ornek ornekler ornekleri tane birkac bazi tum butun nasil denir der dendi
    turkce turkcede edebiyat edebiyatta edebiyatinda siir siiri siirleri siirlerinde siirde beyit beyitler beyitleri beyti dize dizeler
    misra misralar kelimeyi geceni gecen gectigi gecti kullandigi kullanilan karsiligi karsiliklari osmanlica osmanlicasi osmanlicada
    farsca arapca fransizca ingilizce italyanca turk kokenli koken kokenden ozturkce oz atasozu atasozleri atasozunu deyim deyimler deyimleri tamlama tamlamalar
    anlami anlamina anlaminda anlamindaki gelen gelir demek ne nedir yazari sairi sairin yazarin divan halk tekke tanzimat
    donem doneminde donemi dair hakkinda ilgili konulu temali uzerine anlatan kelimesinin kelimesi sozcugunun sozcugu
    siirlerinde siirlerindeki siirinde metinlerde metinlerinde eserlerinde eserinde manasi anlamini anlamlari
    denir denirdi denilir denilirdi derdi derlerdi soylenir soylenirdi dilinde dilde ariyorum aradigim""".split())


_AD_EKI = r"(?:nin|nun|in|un|deki|daki|den|dan|de|da|ye|ya|yi|e|a|i)?"

# Atasözü / deyim isteklerinde biçim istekleri ve kişinin kendini anlattığı dolgu sözler
UZUN_SOZ = r"\buzun(ca)?\b|\buzunlu\w*"
KISA_SOZ = r"\bkisa\b|\bkisacik\b"
MECAZ_SOZ = (r"anlasilma(z|yan|yacak|si zor)|ilk bakista|mecaz\w*|ustu kapali|kapali anlam|derin anlam\w*|gizli anlam\w*|"
             r"dolayli|hemen anlasil|zor anlasil|anlami (gizli|derin|kapali)|dusundurucu|dusunduren")
# Kişinin kendini ya da isteğini anlattığı dolgu sözler: bütün sorularda konudan ayıklanır
KISI_DOLGU = (r"\b(ben|benim|bana|beni|kendim|kendime|biriyim|insanim|birisiyim|kisiyim|biraz|asiri|ama|fakat|ancak|"
              r"istiyorum|istedim|isterim|ariyorum|lazim|gerek|oner|onerir|onerirmisin|misin|musun|olsun|uygun|yakisan|"
              r"anlatsin|durumum|halim|halimi|durumumu|derdim|derdimi|simdi|bugun|okuyabilecegim|okumak|okuyacagim|"
              r"soyleyebilecegim|kullanabilecegim|yazabilecegim|tavsiye|et|eder|edermisin|lutfen|"
              r"merhaba|selam|selamlar|hocam|abi|abla|kanka|rica|etsem|tesekkur\w*|sagol|acaba|hani|iste|sey|seyi|bi|bisey|"
              r"galiba|sanirim|herhalde|yani|valla|vallahi|neydi|miydi|muydu|diyordu|diyorlar|derler|vardi|oluyordu|"
              r"hatirlamiyorum|hatirliyorum|tam|aklimda|unuttum|gibi)\b")
BICIM_TEMIZLE = (UZUN_SOZ + "|" + KISA_SOZ + "|" + MECAZ_SOZ + "|" + KISI_DOLGU +
                 r"|\b(insan|kisi|biri|cok|ve|ya|bul|soyle|olan|olarak|icin|anlatan|ilk|bakista|hemen|zor|kolay|anlasilir|"
                 r"anlam|anlamli|bir|tane|sanati|sanatlari|sanatina|sanat|soz|edebi|nazim|bicimi|sekli|terimi|terim|denir|ne)\b")
# Yarım hatırlanan beyit / dize: "aklımda bir beyit var ama eksik: …", "devamı neydi", "kalanını söyle"
HATIRLA_SOZ = (r"\baklimda\b|\bhatirli(yorum|yamiyorum)|\bhatirlad\w*|\beksik\b|\bdevami(ni)?\b|\bgerisi(ni)?\b|\bkalani(ni)?\b|"
               r"\btamami(ni)?\b|\btamamla\w*|\bhangi (siir|beyit|siirde|beyitte)|\bkimin (siiri|beyti|dizesi)|\bnerede gec")
HATIRLA_DOLGU = (r"(?i)^.*?\b(eksik( gibi)?|şöyle|söyle|şu|aklımda|hatırlıyorum|hatırladığım)\b\s*[:,]?\s*|"
                 r"\s*[,.;]?\s*\b(kalanını|devamını|gerisini|tamamını|bunun|bu)\b.*$|\b(xx+)\b")
# Sohbet havasında, yarım ya da yanlış hatırlanan istek ("damlaya damlaya bir şey oluyordu ya, neydi?",
# "fuzili miydi neydi o şair", "Kürk Mantolu bir kitap vardı kimindi"): hangi türden olduğu belli olmasa da parçadan bütüne gidilir
HATIRLA_GENEL = (r"\bneydi\b|\bne diyordu|\bmiydi\b|\bmuydu\b|\bhatirla(mi|yami)yorum|\bhatirlayamadim|\baklima gelmiyor|"
                 r"\bunuttum\b|\bgibi (bir )?sey|\bgibi bisey|\bbi(r)? ?sey (oluyordu|diyordu|diyorlar|derler|vardi)|\b(diyordu|derler|diyorlar) ya\b|\bkimindi\b|"
                 r"\bkim yazmisti|\badi neydi|\bismi neydi|\btam (hatirla|bilmiyorum)|\bsoyle bir (soz|atasoz|deyim|kelime|sair|kitap|roman|eser|sanat)")
SANAT_SOZ = r"\bsanati\b|\bsanatina\b|\bsanatlari\b|\bsoz sanat\w*|\bedebi sanat\w*|\bnazim (bicim|sekl)\w*|\bedebi terim\w*"
YAZAR_KISI = r"\b(sair\w*|ozan\w*|yazar\w*|asik\w*|edebiyatci\w*|romanci\w*|hikayeci\w*|mutasavvif\w*|tarihci\w*)\b"


def _yazar_bul(db, q):
    """Sorgudaki yazar adını (tam ad, görünen ad ya da kısa adı) bulur."""
    adaylar = []
    for y in db.execute("SELECT id, ad, gorunen FROM yazar"):
        adlar = {normal(y["ad"]), normal(y["gorunen"] or "")}
        adlar |= {normal(re.sub(r"\(.*?\)", "", a)).strip() for a in (y["ad"], y["gorunen"] or "")}
        kisa = {"yunus-emre": "yunus", "mehmet-akif": "akif", "pir-sultan": "pir sultan", "namik-kemal": "namik kemal",
                "tevfik-fikret": "fikret", "seyh-galib": "galib", "yollug-tigin": "kul tigin", "dede-korkut": "dede korkut",
                "kanuni": "muhibbi", "fatih": "avni", "hatayi": "hatayi", "ahmet-hasim": "hasim", "orhan-veli": "orhan veli",
                "omer-seyfettin": "omer seyfettin", "ziya-gokalp": "gokalp", "yusuf-has-hacib": "yusuf has hacib",
                "kasgarli-mahmud": "kasgarli"}.get(y["id"])
        if kisa:
            adlar.add(kisa)
        for a in adlar:
            a = _asc(a)
            if not a or len(a) < 3 or not re.search(r"\b" + re.escape(a) + _AD_EKI + r"\b", q):
                continue
            # Adı aynı zamanda sıradan kelime olan yazarlar (Hayâlî, Sâbit …) yalnız yazar / şiir bağlamında tanınır
            if " " not in a and not re.search(TANIK_SOZ + "|" + YAZAR_SORU, q) and \
                    db.execute("SELECT 1 FROM kayit WHERE ascii=? AND tur='kelime' LIMIT 1", (a,)).fetchone():
                continue
            adaylar.append((len(a), y["id"], y["gorunen"] or y["ad"], a))
    if not adaylar:
        return None
    adaylar.sort(reverse=True)
    return adaylar[0][1:]


def _kavram(q, sil):
    """Süzgeç kelimeleri ve dolgu kelimeleri atıldıktan sonra kalan içerik: aranan kavram."""
    for s in sil:
        q = re.sub(r"\b" + re.escape(s) + _AD_EKI + r"\b", " ", q)
    q = re.sub(KISI_DOLGU, " ", q)
    q = re.sub(r"\b(in|nin|nun|nün|un|ün|ın|nın|da|de|ta|te|dan|den|tan|ten|a|e|ya|ye|yi|yı|yu|yü|i|ı|u|ü)\b", " ", q)
    kelimeler = [k for k in q.split() if k not in DOLGU and len(k) > 1]
    return " ".join(kelimeler).strip()


EKLER = sorted("""la le yla yle nin nın nun nün in ın un ün si sı su sü yi yı yu yü i ı u ü a e ya ye da de ta te dan den
    tan ten lar ler ları leri ların lerin larda lerde lardan lerden larında lerinde ında inde unda ünde sında sinde
    ını ini unu ünü sını sini nda nde ndan nden yla yle ca ce ça çe
    ım im um üm yım yim yum yüm ımdır imdir sın sin""".split(), key=len, reverse=True)


def _sozluk_bicimi(db, k):
    """'sabırla' → sabır, 'savaşın' → savaş, 'yazıtlarında' → yazıt. Önce sözlükte, sonra çekim sözlüğünde,
    en son bilinen ekleri atarak (sonuç sözlükte varsa) dener."""
    n = normal(k)
    if db.execute("SELECT 1 FROM kayit WHERE norm=? AND tur!='özel ad' LIMIT 1", (n,)).fetchone():
        sapkali = kucuk(unicodedata.normalize("NFC", k)).strip()
        if sapkali != n and re.fullmatch(r"[\wâîûê'-]+", sapkali) and db.execute(
                "SELECT 1 FROM kayit WHERE norm=? AND lower(baslik)=? LIMIT 1", (n, sapkali)).fetchone():
            return sapkali  # yâr ≠ yar: kullanıcının düzeltme işaretini koru
        return n
    r = db.execute("SELECT lemma FROM cekim WHERE norm=? LIMIT 1", (n,)).fetchone()
    if r:
        return normal(r[0])
    for ek in EKLER:
        if n.endswith(ek) and len(n) - len(ek) >= 3:
            kok = n[:-len(ek)]
            for aday in (kok, kok[:-1] + {"b": "p", "c": "ç", "d": "t", "ğ": "k"}.get(kok[-1], kok[-1])):  # ünsüz yumuşaması
                if db.execute("SELECT 1 FROM kayit WHERE norm=? AND tur!='özel ad' LIMIT 1", (aday,)).fetchone():
                    return aday
                # sabırla → sabr+la? ünlü düşmesi: sabır
                if len(aday) >= 3 and db.execute("SELECT 1 FROM kayit WHERE norm=? LIMIT 1", (aday[:-1] + "ı" + aday[-1],)).fetchone():
                    return aday[:-1] + "ı" + aday[-1]
    return n


def _dize_mi(soru, q, yazar_var):
    """Soru değil, bir şiir dizesi / mısra mı? ("Kaldırımlar, çilekeş yalnızların annesi;")
    Noktalama ile bölünmüş, en az üç kelimelik, soru ya da istek sözü taşımayan metin dize sayılır.
    Virgülle ayrılmış tek kelimeler ("aşk, sevda, gönül") dize değildir."""
    ipucu = ""
    on, _, son = soru.partition(":")
    if son.strip() and len(on.split()) <= 4 and not re.search(r"[,;!…/]", on):
        ipucu, metin = on.strip(), son  # "Necip Fazıl: Kaldırımlar, …" → şair ipucu + dize
    elif yazar_var:
        return None
    else:
        metin = soru
    metin = metin.strip().strip("\"“”'")
    if arap_mi(metin) or metin.endswith("?") or not re.search(r"[,;!…/]|\.\.\.|\n", metin):
        return None
    if re.search(r"(\.\.\.|…)\s*\w", metin):  # ortada boşluk bırakılmış yarım dize: hatırlama aramasına kalsın
        return None
    kelimeler = re.findall(r"[^\W\d_]+", metin)
    if not 3 <= len(kelimeler) <= 40:
        return None
    if all(len(p.split()) < 2 for p in re.split(r"[,;/\n]", metin) if p.strip()):
        return None
    for desen in (ANLAM_SORU, TANIK_SOZ, YAZAR_SORU, YAZARLAR_SORU, ANLAMINDA, KONULU, HATIRLA_SOZ, HATIRLA_GENEL,
                  COZUMLE_SOZ, OSM_KARSILIK, SANAT_SOZ, KOKEN_DESEN, ILGILI_DESEN, *KARSILASTIR, *(d for d, _ in TUR_SOZ),
                  YAZAR_KISI, r"\b(icin|bul|bulur musun|listele|nasil|hangi|kim|kimin|nedir|neler|kelime\w*|sozcuk\w*|soz|sozler\w*)\b",
                  r"\b(var|vardi|varmis|yazmis|yapmis|yazan|yasamis|katilmis|diye|bisey|bi sey|sey|seyi|geciyo\w*|roman\w*|kitab\w*|"
                  r"eser\w*|adam|kadin|biri|birisi|mesnevi\w*|kaside\w*|paşa\w*|pasa\w*)\b"):
        if re.search(desen, q):
            return None
    return metin.strip(), ipucu


# "Çalıkuşu kimin eseri", "Leyla ile Mecnun'u kim yazmıştır", "Safahat'ın yazarı kim", "Yaban hangi yazarın", "kim yazdı İntibah'ı"
_ESER_TUR = (r"(?:eser|roman|kitap|kitab|siir|hikaye|oyku|oyun|tiyatro|piyes|mesnevi|kaside|gazel|destan|yapit|divan|deneme|"
             r"ani|turku|sarki|film|dizi|album|ilahi|masal)\w*")
_YAZDI = r"(?:yaz(?:di|mis|ar|an)\w*|kaleme al\w*|soyle(?:di|mis)\w*|yarat(?:ti|mis)\w*|besteledi|bestelemis\w*)"
_ESER_SORU = [re.compile(d) for d in (
    rf"^(?P<ad>.+?)(?: (?:adli|isimli|adindaki))?(?: {_ESER_TUR})? (?:kim|kimler|hangi (?:yazar|sair|ozan)|kim tarafindan|"
    rf"hangi (?:yazar|sair) tarafindan) {_YAZDI}$",
    rf"^(?:kim|hangi (?:yazar|sair)) {_YAZDI} (?P<ad>.+?)(?: (?:adli|isimli))?(?: {_ESER_TUR})?$",
    rf"^(?P<ad>.+?)(?: (?:adli|isimli))?(?: {_ESER_TUR})? (?:kimin(?:dir|di)?|kime ait(?:tir)?|hangi (?:yazar|sair|ozan)(?:in(?:dir)?|a ait(?:tir)?))"
    rf"(?: {_ESER_TUR})?$",
    rf"^(?P<ad>.+?)(?: (?:adli|isimli))?(?: {_ESER_TUR})? (?:yazari|sairi|muellifi|bestecisi)(?: (?:kim(?:dir|di)?|nedir|ne))?$",
)]
_BAG = {"ile", "vu", "ve", "u"}  # Leylâ vü Mecnûn = Leyla ile Mecnun
_eser_dizini = {}


def _eser_anahtar(ad):
    """Eser adının yazım farklarından arınmış biçimi: Dîvânu Lugâti't-Türk = Divanü Lügatit Türk, Garibnâme = Garipname."""
    kel = re.findall(r"[a-z0-9]+", _asc(normal(re.sub(r"\(.*?\)|['’‘`]", "", ad or ""))))
    return "".join(k for i, k in enumerate(kel) if not (0 < i < len(kel) - 1 and k in _BAG)).replace("b", "p")


def _eserler_dizini(db):
    """Eser adı anahtarı → [künye]; yazarı bilinen eserler: yazar sayfaları, eser kataloğu ve tanık derlemi (bu sırayla)."""
    dosya = db.execute("PRAGMA database_list").fetchone()[2] or id(db)
    if dosya in _eser_dizini:
        return _eser_dizini[dosya]
    dizin, yazar = {}, {r[0]: r[1] for r in db.execute("SELECT id, COALESCE(gorunen, ad) FROM yazar")}

    def ekle(ad, yid, **bilgi):
        a = _eser_anahtar(ad)
        if len(a) < 2 or yid not in yazar:
            return
        liste = dizin.setdefault(a, [])
        var = next((e for e in liste if e["yazar_id"] == yid), None)
        if var:  # aynı eser iki kaynakta: eksik alanlar tamamlanır
            for k, v in bilgi.items():
                var[k] = v if var.get(k) in (None, "") else var[k]
        else:
            liste.append({"ad": ad, "yazar_id": yid, "yazar": yazar[yid], **bilgi})

    bos = dict(tur=None, yil=None, kitap=None, notu=None, metin_id=None, telifli=None)
    for r in db.execute("SELECT yazar_id, ad, tarih, tur, notu FROM eser ORDER BY yazar_id, sira"):
        ekle(r["ad"], r["yazar_id"], **{**bos, "tur": r["tur"], "yil": r["tarih"], "notu": r["notu"]})
    try:
        for r in db.execute("SELECT yazar_id, ad, tur, yil, kitap, notu FROM katalog ORDER BY kitap IS NOT NULL, id"):
            ekle(r["ad"], r["yazar_id"], **{**bos, "tur": r["tur"], "yil": r["yil"], "kitap": r["kitap"], "notu": r["notu"], "telifli": True})
    except sqlite3.OperationalError:  # eski veritabanı
        pass
    for r in db.execute("SELECT id, yazar_id, eser, sayfa FROM metin ORDER BY id"):
        for ad in dict.fromkeys((r["eser"], (r["sayfa"] or "").split("/")[0], (r["sayfa"] or "").split("/")[-1])):
            if ad:
                ekle(re.sub(r"\s*\(.*?\)", "", ad), r["yazar_id"], **{**bos, "metin_id": r["id"], "telifli": False})
    _eser_dizini[dosya] = dizin
    return dizin


_UYARLAMA = re.compile(r"film|dizi|albüm|şarkı|bale|opera|belgesel|dergi|gazete|oyunudur|video|çizgi", re.I)


def _ansiklopedi_eseri(db, ad, gorsel):
    """Yazar sayfası olmayan eserler: ansiklopedi maddesinin kendi cümlesi. Film, dizi, albüm yalnız sorulduysa öne geçer."""
    try:
        satirlar = db.execute("""SELECT k.baslik, a.metin FROM kayit k JOIN anlam a ON a.kayit_id=k.id
                                 WHERE k.ascii=? AND k.sinif='eser' AND a.sira=0 LIMIT 12""", (_asc(normal(ad)),)).fetchall()
    except sqlite3.OperationalError:
        return []
    satirlar = sorted(satirlar, key=lambda r: bool(_UYARLAMA.search(r["metin"])) != gorsel)
    if satirlar and not gorsel:
        satirlar = [r for r in satirlar if not _UYARLAMA.search(r["metin"])] or satirlar
    return [dict(ad=r["baslik"], yazar=None, yazar_id=None, tur=None, yil=None, kitap=None, notu=r["metin"], metin_id=None,
                 telifli=None) for r in satirlar[:3]]


def _metindeki_yazar(db, metin):
    """Açıklama cümlesinde adı geçen, yazar sayfası olan ilk kişi: "Eylül, Mehmet Rauf'un … romanıdır" → Mehmet Rauf."""
    n, en = " " + _asc(normal(re.sub(r"['’]", " ", metin))) + " ", None
    for r in db.execute("SELECT id, ad, gorunen FROM yazar"):
        for a in {_asc(normal(r["ad"])), _asc(normal(r["gorunen"] or ""))}:
            yer = n.find(f" {a} ") if len(a) > 3 else -1
            if yer >= 0 and (en is None or (yer, -len(a)) < en[0]):
                en = ((yer, -len(a)), r["id"], r["gorunen"] or r["ad"])
    return en and en[1:]


def _sik_kelime(db, sade):
    """Şiirlerde sık geçen sıradan kelime: aşk, sen (Yaban, Safahat değil)."""
    return any(db.execute("SELECT count(*) FROM satir_dizin WHERE norm=?", (n,)).fetchone()[0] >= 100 for (n,) in
               db.execute("SELECT DISTINCT norm FROM kayit WHERE ascii=? AND tur!='özel ad'", (sade,)).fetchall())


def eser_sorusu(db, soru):
    """Bir eserin yazarını soran cümle: (eser adı, [künyeler]) ya da None. Ad kayıtlı bir eserle birebir tutmuyorsa None döner;
    soru o zaman öteki yollara (yarım hatırlama, dize araması) kalır."""
    ham = re.sub(r"[?!.“”\"«»]+", " ", soru).strip()
    if arap_mi(ham) or not 2 <= len(ham.split()) <= 14:
        return None
    # Kesmeden sonraki ek ayrılır (Safahat'ı, Mecnun'u, İntibah'ın); Lügati't-Türk ve Nef'î gibi adların kesmesi kalır
    ham = re.sub(r"(?<=\w)['’](?:n?[ıiuü]n|[yn]?[ıiuü]|[yn]?[ae])(?=\s|$)", "", ham)
    q = re.sub(r"\s+", " ", _asc(normal(re.sub(r"['’]", "", ham)))).strip()
    q = re.sub(r"^(?:acaba|peki|ya|hocam|merhaba|selam) | (?:acaba|biliyor musun|soyler misin|lutfen)$", "", q)
    for desen in _ESER_SORU:
        m = desen.match(q)
        if not m:
            continue
        ad = m.group("ad").strip()
        # Kesmesiz yazılan ek: "çalıkuşunu kim yazdı", "yabanı kim yazdı", "safahatın yazarı"
        adaylar = [ad] + [ad[:-len(e)] for e in ("nin", "nun", "yi", "yu", "ni", "nu", "in", "un", "i", "u")
                          if ad.endswith(e) and len(ad) - len(e) >= 3]
        gorsel = bool(re.search(r"\b(film|dizi|album|sarki|bestele|besteci)", q))
        # "aşk kimin", "sen kimin": eser sözü geçmiyorsa tek kelimelik ad sık bir kelime olmamalı
        if " " not in ad and not re.search(rf"\b(?:{_ESER_TUR}|{_YAZDI}|yazar\w*|sair\w*|ozan\w*|muellif\w*)", q[len(ad):]) and \
                q.startswith(ad) and _sik_kelime(db, ad):
            continue
        # Tür sözü adın parçası olabilir: "Su Kasidesi", "Genç Kız Kalbi romanı"
        tur = re.match(rf"{re.escape(ad)} {_ESER_TUR}\b", q)
        if tur:
            adaylar.insert(0, tur.group())
        dizin = {} if gorsel else _eserler_dizini(db)
        bilinen = [a for a in adaylar if _eser_anahtar(a) in dizin]  # yazar sayfalarındaki eser, ansiklopedidekinden önce
        for aday in bilinen or adaylar:
            liste = [dict(e) for e in dizin.get(_eser_anahtar(aday), ())]
            ek = _ansiklopedi_eseri(db, aday, gorsel)
            for e in ek:
                y = _metindeki_yazar(db, e["notu"])
                if y:
                    e["yazar_id"], e["yazar"] = y
            if not liste:
                liste = ek
            else:
                for e in liste:  # künyesinde açıklama yoksa ansiklopedinin cümlesi
                    e["notu"] = e["notu"] or next((x["notu"] for x in ek if x["yazar_id"] == e["yazar_id"]), None)
                # Aynı adlı eserlerde ansiklopedi maddesi ve açıklaması olan öne (Leylâ ile Mecnûn: önce Fuzûlî)
                unlu = [x["yazar_id"] for x in ek if x["yazar_id"]]
                liste.sort(key=lambda e: (e["yazar_id"] not in unlu, not e["notu"], bool(e["kitap"])))
            if liste:
                return liste[0]["ad"], liste[:6]
    return None


def cozumle(db, soru):
    """Soru → {niyet, kavram, suzgec, anlasilan(etiketler)}"""
    eser = eser_sorusu(db, soru)
    if eser:
        return {"niyet": "eser", "kavram": eser[0], "suzgec": {}, "konulu": False, "ek": {"eserler": eser[1]},
                "anlasilan": [{"tip": "eser", "deger": eser[0], "etiket": "Eser: " + eser[0]}]}
    ham = re.sub(r"['’‘`]", " ", soru.strip())  # kesme işareti: Fuzûlî'nin → Fuzûlî nin
    q = _asc(normal(ham))
    suzgec, anlasilan, sil = {}, [], []

    for desen, kod in KOKEN_SOZ:
        m = re.search(desen, q)
        if m:
            suzgec["koken"] = kod
            anlasilan.append({"tip": "koken", "deger": kod, "etiket": "Köken: " + {"Fa": "Farsça", "Ar": "Arapça", "T": "Türkçe", "Bt": "Batı dilleri"}[kod]})
            sil.append(m.group(0))
            break
    for desen, tur in TUR_SOZ:
        if re.search(desen, q):
            suzgec["tur"] = tur
            anlasilan.append({"tip": "tur", "deger": tur, "etiket": "Tür: " + tur})
            break
    if "tur" not in suzgec and re.search(SANAT_SOZ, q):
        suzgec["tur"] = "sanat"
        anlasilan.append({"tip": "tur", "deger": "sanat", "etiket": "Tür: edebî sanat / terim"})
    for desen, (alan, deger) in DONEM_SOZ:
        m = re.search(desen, q)
        if m:
            suzgec[alan] = deger
            etk = {"islam-oncesi": "İslamiyet öncesi", "gecis": "Geçiş dönemi", "bati": "Batı etkisi", "gunumuz": "Günümüz",
                   "Divan": "Divan şiiri", "Halk": "Halk şiiri", "Tekke": "Tekke / Tasavvuf"}[deger]
            anlasilan.append({"tip": alan, "deger": deger, "etiket": ("Dönem: " if alan == "donem" else "Gelenek: ") + etk})
            sil.append(m.group(0))
            break
    m_osm = re.search(OSM_IPUCU, q)
    if m_osm and "koken" not in suzgec:
        sil.append(m_osm.group(0))
        suzgec["osm"] = True
        anlasilan.append({"tip": "osm", "deger": True, "etiket": "Dil: Osmanlıca (Arapça/Farsça kökenli dahil)"})
    y = _yazar_bul(db, q + " | " + _asc(normal(soru)))  # kesmeli ve kesmesiz biçim: Nef'î / Nefî
    if y:
        suzgec["yazar"] = y[0]
        anlasilan.append({"tip": "yazar", "deger": y[0], "etiket": "Yazar: " + y[1]})
        sil.append(y[2])
        if "'" in soru or "’" in soru:
            q = _asc(normal(re.sub(r"(?i)(nef)['’](i|î)", r"\1\2", soru.replace("’", "'")).replace("'", " ")))

    # --- Yeni niyetler (öncelikli) ---
    ek = {}
    if re.search(HATIRLA_SOZ, q) and re.search(r"\bbeyit|\bbeyti|\bdize|\bmisra|\bsiir|\bsarki\b|\bturku\b|\bdortluk", q):
        parca = _hatirlanan_parca(soru)
        if len(parca.split()) >= 2:
            return {"niyet": "beyit_tamamla", "kavram": parca, "suzgec": suzgec, "anlasilan":
                    anlasilan + [{"tip": "parca", "deger": parca, "etiket": "Hatırlanan parça: " + parca}],
                    "konulu": False, "ek": {"metin": parca}}
    m_coz = re.search(COZUMLE_SOZ, q)
    izafetli = len(re.findall(r"\w-[ıiuü]\b|[âîûÂÎÛ]", soru)) >= 2 and len(soru.split()) >= 4
    if m_coz or (izafetli and not re.search(TANIK_SOZ + "|" + ANLAM_SORU + "|" + OSM_KARSILIK, q)):
        metin = soru.split(":", 1)[1] if ":" in soru else (re.search(r"[\"“](.+?)[\"”]", soru).group(1) if re.search(r"[\"“](.+?)[\"”]", soru) else
                re.sub(r"(?i)^\s*(çözümle|çöz|açıkla|sadeleştir|tahlil et)\s*", "", soru))
        return {"niyet": "cozumle", "kavram": metin.strip(), "suzgec": suzgec, "anlasilan": anlasilan, "konulu": False, "ek": {"metin": metin.strip()}}
    dize = _dize_mi(soru, q, bool(y))
    if dize:
        dize, ipucu = dize
        return {"niyet": "dize", "kavram": dize, "suzgec": suzgec, "anlasilan":
                anlasilan + [{"tip": "parca", "deger": dize, "etiket": "Dize: " + dize}], "konulu": False,
                "ek": {"metin": dize, "ipucu": ipucu if not y else y[1]}}
    if re.search(HATIRLA_GENEL, q) and not arap_mi(ham):
        parca = _hatirlanan_parca(soru, genel=True)
        if parca:
            return {"niyet": "hatirla", "kavram": parca, "suzgec": suzgec, "anlasilan":
                    anlasilan + [{"tip": "parca", "deger": parca, "etiket": "Hatırlanan parça: " + parca}],
                    "konulu": False, "ek": {"metin": parca, "ne": _hatirla_turu(q)}}
    if not arap_mi(ham):
        for desen, kip in KAFIYE_DESEN:
            m = re.search(desen, q)
            if m and normal(m.group(1)) not in DOLGU:
                ek = {"kip": kip, "parca": _turkce_geri(ham, m.group(1).strip("-")) if kip == "kafiye" else _turkce_geri(ham, m.group(1).strip("-"))}
                return {"niyet": "kafiye", "kavram": ek["parca"], "suzgec": suzgec, "anlasilan": anlasilan, "konulu": False, "ek": ek}
        for desen in KARSILASTIR:
            m = re.search(desen, q)
            if m:
                k1, k2 = (_sozluk_bicimi(db, _turkce_geri(ham, m.group(i))) for i in (1, 2))
                return {"niyet": "karsilastir", "kavram": f"{k1} / {k2}", "suzgec": suzgec, "anlasilan": anlasilan, "konulu": False,
                        "ek": {"k1": k1, "k2": k2}}
        m = re.search(KOKEN_DESEN, q)
        if m and m.group(1) not in DOLGU:
            k = _sozluk_bicimi(db, _turkce_geri(ham, m.group(1)))
            return {"niyet": "koken", "kavram": k, "suzgec": suzgec, "anlasilan": anlasilan, "konulu": False, "ek": {}}
        m = re.search(ILGILI_DESEN, q)
        if m and m.group(1) not in DOLGU:
            kelime = _turkce_geri(ham, m.group(1))
            # "güzelle eş anlamlı": birliktelik eki ayrılır; "sille eş anlamlısı" gibi iyelikli sorularda kelime bütündür
            if len(kelime) >= 5 and kelime[-2:] in ("le", "la") and not q[m.end():].startswith("si") and \
                    db.execute("SELECT 1 FROM kayit WHERE norm=? AND tur!='özel ad' LIMIT 1", (normal(kelime[:-2]),)).fetchone():
                kelime = kelime[:-2]
            k = _sozluk_bicimi(db, kelime)
            tip = "zıt anlamlı" if re.match(r"zit|karsit|ziddi", m.group(2)) else "eş anlamlı"
            return {"niyet": "ilgili", "kavram": k, "suzgec": suzgec, "anlasilan": anlasilan + [{"tip": "ilgili", "deger": tip, "etiket": "İlişki: " + tip}],
                    "konulu": False, "ek": {"tip": tip}}

    # Konusu anlatılan istek (atasözü, deyim, sanat): konu + biçim istekleri (uzun, kısa, mecazlı) ayrı ayrı anlaşılır.
    # "… sanatı nedir" gibi tanım soruları da buraya girer: konu, sanatın tanımıyla karşılaştırılır.
    if suzgec.get("tur") in ("atasözü", "deyim", "sanat") and not y and \
            (suzgec["tur"] == "sanat" or not re.search(ANLAM_SORU, q)):
        bicim = {}
        if re.search(UZUN_SOZ, q):
            bicim["uzun"] = True
            anlasilan.append({"tip": "bicim", "deger": "uzun", "etiket": "Uzunluk: uzun"})
        elif re.search(KISA_SOZ, q):
            bicim["kisa"] = True
            anlasilan.append({"tip": "bicim", "deger": "kisa", "etiket": "Uzunluk: kısa"})
        if re.search(MECAZ_SOZ, q):
            bicim["mecaz"] = True
            anlasilan.append({"tip": "bicim", "deger": "mecaz", "etiket": "Anlamı ilk bakışta çıkmayan (mecazlı)"})
        m = re.search(ANLAMINDA, q) or re.search(KONULU, q)
        konu = _kavram(re.sub(BICIM_TEMIZLE, " ", m.group(1) if m else q), sil)
        konu_tr = " ".join(_sozluk_bicimi(db, k) for k in _turkce_geri(ham, konu).split())
        if konu_tr:
            anlasilan.append({"tip": "konu", "deger": konu_tr, "etiket": "Konu: " + konu_tr})
            return {"niyet": "soz_bul", "kavram": konu_tr, "suzgec": suzgec, "anlasilan": anlasilan, "konulu": True, "ek": bicim}

    # Yazar arama: belli bir ad yok, ama "gurbeti anlatan halk ozanı" gibi konu + yazar türü var
    if not y and re.search(YAZAR_KISI, q) and not re.search(TANIK_SOZ, q):
        konu = _kavram(re.sub(YAZAR_KISI + "|" + BICIM_TEMIZLE + r"|\b(kim|kimdir|hangi|hangisi|kimler|eserleri|hayati)\b", " ", q), sil)
        konu_tr = " ".join(_sozluk_bicimi(db, k) for k in _turkce_geri(ham, konu).split())
        if konu_tr:
            anlasilan.append({"tip": "konu", "deger": konu_tr, "etiket": "Konu: " + konu_tr})
            return {"niyet": "yazar_bul", "kavram": konu_tr, "suzgec": suzgec, "anlasilan": anlasilan, "konulu": True, "ek": {}}

    # Niyet
    if arap_mi(ham):
        niyet = "anlam"
    elif suzgec.get("yazar") and re.search(YAZAR_SORU, q):
        niyet = "yazar"
    elif re.search(YAZARLAR_SORU, q) and (suzgec.get("gelenek") or suzgec.get("donem")):
        niyet = "yazarlar"
    elif re.search(TANIK_SOZ, q) or (y and not suzgec.get("tur")):
        niyet = "tanik"
    elif re.search(ANLAM_SORU, q):
        niyet = "anlam"
    elif re.search(ANLAMINDA, q) or re.search(KONULU, q) or suzgec.get("tur") in ("atasözü", "deyim"):
        niyet = "kavram"
    elif re.search(OSM_KARSILIK, q) or suzgec.get("koken") in ("Fa", "Ar"):
        niyet = "karsilik"
    else:
        niyet = "ara"

    # Kavram
    m = re.search(ANLAMINDA, q) or re.search(KONULU, q)
    kavram = _kavram(m.group(1) if m else q, sil)
    if niyet == "tanik":
        kavram = re.sub(r"\b(temali|konulu)\b", "", kavram).strip()
    if arap_mi(ham):
        kavram_tr = re.sub(r"[^؀-ۿ\s]", "", ham).strip()
    else:
        # Kullanıcının asıl yazımını geri kazan (ascii'leştirmeden önceki Türkçe harfler), sonra sözlük biçimine indir
        kavram_tr = " ".join(_sozluk_bicimi(db, k) for k in _turkce_geri(ham, kavram).split())
        # Sorunun tamamı bir madde başıysa eklerine ayrılmaz: "İstiklal Marşı" → "istiklal marş" olmaz
        if niyet == "ara" and " " in normal(ham) and db.execute("SELECT 1 FROM kayit WHERE norm=? LIMIT 1", (normal(ham),)).fetchone():
            kavram_tr = normal(ham)
    if niyet in ("yazar", "yazarlar"):
        kavram_tr = ""
    return {"niyet": niyet, "kavram": kavram_tr, "suzgec": suzgec, "anlasilan": anlasilan,
            "konulu": bool(re.search(KONULU, q)), "ek": {}}


_HATIRLA_SIL = (r"(?i)\b(şey|şeyi|ya|hani|işte|galiba|sanırım|herhalde|neydi|ne diyordu|mıydı|miydi|muydu|müydü|diyordu|"
                r"diyorlar|derler|vardı|oluyordu|bir şey|bişey|bi|gibi|tam|hatırlamıyorum|hatırlayamadım|aklıma gelmiyor|unuttum|"
                r"kimindi|kim yazmıştı|kimin|adı|ismi|o|şu|ama|acaba|lütfen|söyler misin|söyle|bul|bir|diye|olan|"
                r"atasözü|atasözünü|atasözüydü|deyim|deyimi|deyimdi|söz|sözü|sözdü|kelime|kelimesi|kelimeydi|sözcük|şair|şairi|"
                r"şairdi|yazar|yazarı|yazardı|kitap|kitabı|kitaptı|roman|romanı|eser|eseri|sanat|sanatı|sanattı|anlamı|ne demek|"
                r"demekti|ne demekti)\b")


def _hatirla_turu(q):
    """Hatırlanan şeyin türü sorudan anlaşılabiliyorsa: soz / kelime / yazar / eser / sanat; değilse hepsine bakılır."""
    for desen, tur in ((r"\batasoz|\bdeyim|\bsoz(u|du)?\b", "soz"), (r"\bsair|\byazar|\bozan", "yazar"),
                       (r"\bkitap|\broman|\beser|\bhikaye|\bkimindi|\bkim yazmis", "eser"), (r"\bsanat", "sanat"),
                       (r"\bkelime|\bsozcuk|\bne demek|\banlami", "kelime")):
        if re.search(desen, q):
            return tur
    return ""


def _hatirlanan_parca(soru, genel=False):
    """'şey aklımda şöyle bir beyit var ama eksik gibi: gönlüm ki …, …' → 'gönlüm ki …'
    genel: 'damlaya damlaya bir şey oluyordu ya, neydi o atasözü' → 'damlaya damlaya'"""
    m = re.search(r"[\"“”«](.+?)[\"“”»]", soru)
    if m:
        return m.group(1).strip()
    if genel:
        parca = soru.split(":", 1)[1] if ":" in soru else soru
        parca = re.sub(r"['’](n?[ıiuü]n|[ıiuü]|y[ıiuü]|d[ae]n?|[ae])\b", "", parca)  # Fuzûlî'nin → Fuzûlî
        parca = re.sub(_HATIRLA_SIL, " ", parca)
        parca = re.sub(r"[?!.,;…]+", " ", parca)
        return re.sub(r"\s+", " ", parca).strip(" -")
    if ":" in soru:
        parca = soru.split(":", 1)[1]
    else:
        parca = re.sub(HATIRLA_DOLGU, " ", soru)
        parca = re.sub(r"(?i)\b(şey|ama|gibi|bir|beyit|dize|mısra|şiir|var|vardı|ben|benim)\b", " ", parca)
    parca = re.sub(r"(?i)\s*[,.;]?\s*\b(kalanını|devamını|gerisini|tamamını)\b.*$", "", parca)
    parca = re.sub(r"\b[xX]{2,}\b|\.{2,}|…|\?+", " ", parca)
    return re.sub(r"\s+", " ", parca).strip(" ,.;-")


def _turkce_geri(ham, kavram):
    """ascii'leştirilmiş kavramı, sorudaki Türkçe harfli asıl kelimelerle değiştirir."""
    if not kavram:
        return kavram
    # ascii'leştirme harf harf yapıldığından uzunluk korunur: baş kısmı aynen alınabilir
    asil = [(_asc(normal(k)), kucuk(unicodedata.normalize("NFC", k))) for k in re.findall(r"[\wâîûÂÎÛ]+", ham)]
    out = []
    for k in kavram.split():
        bas = next((v for a, v in asil if a == k), None) or next((v[:len(k)] for a, v in asil if a.startswith(k) and len(a) == len(v)), None)
        out.append(bas or k)
    return " ".join(out)


def _asc(s):
    return s.replace("ı", "i").replace("ş", "s").replace("ç", "c").replace("ğ", "g").replace("ö", "o").replace("ü", "u")


# ---------------- Anlamsal yardımcılar ----------------
def genislet(db, kavram):
    """Kavramı sözlükteki kendi tanımıyla genişletir (küçük model tek kelimede zayıf; tanım bağlam verir)."""
    if not kavram or len(kavram.split()) > 3:
        return kavram
    r = db.execute("""SELECT group_concat(metin, '; ') FROM (
                        SELECT a.metin FROM kayit k JOIN anlam a ON a.kayit_id=k.id
                        WHERE k.norm=? AND k.aciklama_dili='tr' AND k.tur!='özel ad' ORDER BY k.kaynak_id='bengu' DESC, a.sira LIMIT 3)""",
                   (normal(kavram),)).fetchone()[0]
    if not r:
        return kavram
    if len(r) < 18 and " " not in r.strip(" ."):  # "hasret: Özlem" → özlem'in tanımını da ekle
        r2 = db.execute("""SELECT group_concat(metin, '; ') FROM (SELECT a.metin FROM kayit k JOIN anlam a ON a.kayit_id=k.id
                           WHERE k.norm=? AND k.aciklama_dili='tr' AND k.tur!='özel ad' ORDER BY a.sira LIMIT 2)""",
                        (normal(r.strip(" .")),)).fetchone()[0]
        if r2:
            r += "; " + r2
    return f"{kavram}: {r[:300]}"


def _kayit_ozet(db, ids_puan, yol):
    out = []
    for kid, p in ids_puan:
        k = db.execute("""SELECT k.baslik, k.osmanli, k.koken, k.tur, k.dil,
                                 (SELECT metin FROM anlam WHERE kayit_id=k.id ORDER BY sira LIMIT 1) AS anlam
                          FROM kayit k WHERE k.id=?""", (kid,)).fetchone()
        if k:
            d = dict(k)
            d.update(puan=round(p, 3), yol=yol)
            out.append(d)
    return out


def _aday_kayitlar(db, suzgec):
    kosul, arg = ["k.tur NOT IN ('özel ad','kısaltma','ek')"], []
    if suzgec.get("osm") and not suzgec.get("koken"):
        kosul.append("(k.dil='ota' OR k.koken IN ('Ar','Fa'))")
    if suzgec.get("koken"):
        kosul.append("k.koken=?")
        arg.append(suzgec["koken"])
    if suzgec.get("tur"):
        kosul.append("k.tur=?")
        arg.append(suzgec["tur"])
    if suzgec.get("donem"):
        kosul.append("k.id IN (SELECT kayit_id FROM kayit_donem WHERE donem=?)")
        arg.append(suzgec["donem"])
    if len(kosul) == 1:
        return None
    return {r[0] for r in db.execute(f"SELECT k.id FROM kayit k WHERE {' AND '.join(kosul)}", arg)}


def _aday_satirlar(db, suzgec):
    kosul, arg = [], []
    if suzgec.get("yazar"):
        kosul.append("m.yazar_id=?")
        arg.append(suzgec["yazar"])
    if suzgec.get("donem"):
        kosul.append("m.donem=?")
        arg.append(suzgec["donem"])
    if suzgec.get("gelenek"):
        kosul.append("m.gelenek=?")
        arg.append(suzgec["gelenek"])
    if not kosul:
        return None
    return {r[0] for r in db.execute(f"SELECT s.id FROM satir s JOIN metin m ON m.id=s.metin_id WHERE {' AND '.join(kosul)}", arg)}


def _satir_ozet(db, ids_puan):
    out = []
    for sid, p in ids_puan:
        r = db.execute("""SELECT s.metin, s.ceviri, s.metin_id, s.sira, s.kita, m.eser, m.url, m.donem, m.yazar_id,
                                 COALESCE(y.gorunen, y.ad, m.yazar_id) AS yazar
                          FROM satir s JOIN metin m ON m.id=s.metin_id LEFT JOIN yazar y ON y.id=m.yazar_id WHERE s.id=?""", (sid,)).fetchone()
        if not r:
            continue
        d = dict(r)
        if not r["ceviri"]:
            for x in derlem.beyit_satirlari(db, r["metin_id"], r["kita"], r["sira"]):
                if x["sira"] != r["sira"]:
                    d["sonra" if x["sira"] > r["sira"] else "once"] = x["metin"]
        d["puan"] = round(p, 3)
        d["vurgu"] = []
        out.append(d)
    return out


_DURAK = set("bir ve ile ya da veya olan olarak icin gibi kimse sey seyi yapma etme olma durumu hali birine bir seyi "
             "turlu cok az daha en bu su o".split())


def _kokler(metin, uzunluk=5):
    """Metnin içerik kelimelerinin kaba kökleri (ilk 5 harf, ascii): sözcük örtüşmesi puanı için."""
    out = set()
    for k in re.findall(r"\w+", _asc(normal(metin))):
        if len(k) >= 3 and k not in _DURAK:
            out.add(k[:uzunluk])
    return out


def karma_kayit(db, kavram, sz, n=20):
    """Anlamsal benzerlik + sözcük örtüşmesi. Küçük modelin puanları dar aralıkta toplandığından, tanımında kavramın
    (ya da sözlükteki tanımının) kelimeleri geçen kayıtlar öne alınır; eşiğin altındakiler elenir."""
    gen = genislet(db, kavram)
    kavram_k = _kokler(kavram)
    gen_k = _kokler(gen) - kavram_k
    aday = _aday_kayitlar(db, sz)
    puan = {}
    if anlam.hazir():
        try:
            for kid, p in anlam.benzer(gen, "kayit", 80, aday):
                puan[kid] = p
        except Exception:  # model sorunu: sözcük temelli sonuçlarla devam et
            logging.getLogger("bengu").exception("Anlamsal arama hatası")
    # Sözcük adayları: tanımında kavram geçen kayıtlar (tam metin dizini)
    jeton = _asc(normal(kavram)).split()
    if jeton:
        ifade = " ".join(f'"{j[:max(4, len(j) - 2)]}"*' for j in jeton)
        try:
            for (kid,) in db.execute("SELECT rowid FROM kayit_fts WHERE kayit_fts MATCH ? LIMIT 400", (ifade,)):
                if aday is None or kid in aday:
                    puan.setdefault(kid, min(puan.values(), default=0.85) - 0.01)
        except Exception:
            pass
    sonuc = []
    for kid, p in puan.items():
        k = db.execute("""SELECT k.baslik, k.norm, k.osmanli, k.koken, k.tur, k.dil, k.aciklama_dili,
                                 (SELECT group_concat(metin, '; ') FROM (SELECT metin FROM anlam WHERE kayit_id=k.id ORDER BY sira LIMIT 3)) AS anlamlar
                          FROM kayit k WHERE k.id=?""", (kid,)).fetchone()
        if not k or k["tur"] in ("özel ad", "kısaltma", "ek") or k["norm"] == normal(kavram):
            continue
        metin_k = _kokler((k["anlamlar"] or ""))
        baslik_k = _kokler(k["baslik"])
        ortusme = 2 * len(kavram_k & metin_k) + len(gen_k & (metin_k | baslik_k))
        if aday is None and not sz.get("tur") and k["tur"] not in ("kelime", "tamlama"):
            ortusme -= 1  # kelime sorulduysa deyimleri biraz geri al
        sonuc.append({"baslik": k["baslik"], "osmanli": k["osmanli"], "koken": k["koken"], "tur": k["tur"], "dil": k["dil"],
                      "anlam": (k["anlamlar"] or "").split("; ")[0], "ingilizce": k["aciklama_dili"] == "en",
                      "puan": round(p + 0.025 * max(min(ortusme, 4), -1), 3), "ortusme": ortusme,
                      "yol": "tanımda geçiyor" if kavram_k & metin_k else ("anlam benzerliği" if kid in puan else "")})
    sonuc.sort(key=lambda s: -s["puan"])
    if sonuc:
        # Tanımı kavramla örtüşmeyenler yalnız en iyiye çok yakınsa kalır (küçük modelin gürültüsünü keser)
        en_iyi = sonuc[0]["puan"]
        sonuc = [s for i, s in enumerate(sonuc) if s["ortusme"] >= 2 or (s["ortusme"] >= 1 and s["puan"] >= en_iyi - 0.045)
                 or (i < 3 and s["puan"] >= en_iyi - 0.02)]
    # Aynı başlığı tekrarlama
    gorulen, tekil = set(), []
    for s in sonuc:
        if normal(s["baslik"]) not in gorulen:
            gorulen.add(normal(s["baslik"]))
            tekil.append(s)
    return tekil[:n]


def tanimi_esit(db, kavram, sinir=30):
    """Tanım parçalarından biri tam olarak kavram olan (özel ad olmayan) kayıtların başlıkları."""
    from .normal import tanim_parcalari
    n = normal(kavram)
    out = []
    from .normal import ascii_
    jeton = " ".join(f'"{j}"' for j in ascii_(kavram).split() if j)
    if not jeton:
        return []
    try:  # tam metin dizininden adaylar (tanım tablosunu baştan sona taramaktan ~20 kat hızlı)
        ids = [r[0] for r in db.execute("SELECT rowid FROM kayit_fts WHERE kayit_fts MATCH ? LIMIT 3000", (jeton,))]
    except sqlite3.OperationalError:
        ids = []
    if not ids:
        return []
    yer = ",".join("?" * len(ids))
    for baslik, metin in db.execute(f"""SELECT k.baslik, a.metin FROM anlam a JOIN kayit k ON k.id=a.kayit_id
                                        WHERE k.id IN ({yer}) AND k.tur IN ('kelime','tamlama') AND k.aciklama_dili='tr'""", ids):
        if n in tanim_parcalari(metin) and normal(baslik) != n:
            out.append(baslik)
    return list(dict.fromkeys(out))[:sinir]


def karma_tanik(db, kavram, sz):
    """Tema araması: kavram + Osmanlıca eş anlamlıları (ayrılık → hicr, cüdâyî …) geçen satırlar, sözcük düzeyinde."""
    kelimeler = [kavram]
    if len(kavram.split()) == 1:
        adaylar = []
        r = ceviri.turkceden_osmanlicaya(db, kavram, sinir=12)
        adaylar += [b for o in r["oneriler"] if o["guven"] != "yakın anlam" for b in o["basliklar"]]
        # Tanımının bir parçası tam olarak kavram olan kelimeler (firâk: "Ayrılış, ayrılık"; hicrân: "ayrılık");
        # kökeni boş ya da yanlış etiketli olsalar bile. "gitmek: bir yerden ayrılmak" gibiler girmez.
        adaylar += tanimi_esit(db, kavram)
        siklik = {}
        for a in dict.fromkeys(adaylar):
            n_ = db.execute("SELECT count(*) FROM satir_dizin WHERE norm=?", (normal(a),)).fetchone()[0]
            if n_ and normal(a) != normal(kavram):
                siklik[a] = n_
        kelimeler += sorted(siklik, key=lambda a: -siklik[a])[:6]
    birlesik, say = [], {}
    for k in kelimeler:
        r = arama.tanik(db, k, yazar=sz.get("yazar", ""), donem=sz.get("donem", ""), gelenek=sz.get("gelenek", ""), boyut=40)
        satirlar = r["satirlar"]
        if satirlar:
            say[k] = r["toplam"]
            for s in satirlar:
                s["kelime"] = k
            birlesik += satirlar
    # Kelime çeşitliliği: her kelimeden sırayla al
    kuyruk = {k: [s for s in birlesik if s["kelime"] == k] for k in say}
    sirali = []
    while any(kuyruk.values()) and len(sirali) < 30:
        for k in list(kuyruk):
            if kuyruk[k]:
                sirali.append(kuyruk[k].pop(0))
    return sirali, say


# ---------------- Ana giriş ----------------
KAPSAMLAR = ("hepsi", "kelime", "karsilik", "deyim", "beyit", "sanat", "yazar")


def sor(db, soru, kapsam="hepsi", yazar="", donem="", gelenek="", sayfa=1):
    """kapsam: hepsi → sorunun yanıtı + anahtar kelimeyle ilgili bütün sonuçlar; diğerleri → yalnız o tür."""
    from . import ders_sorusu
    yazilan, soru = soru, ders_sorusu.duzelt(soru)
    if (kapsam not in KAPSAMLAR or kapsam == "hepsi") and not (yazar or donem or gelenek):
        ders = ders_sorusu.coz(db, soru)
        if ders:  # doğrudan yanıtı olan ders sorusu: anahtar kelime araması sonuçları bulandırırdı
            yanit = {"soru": yazilan, "suzgec": {}, "anlasilan": [], "ek": {}, "anlamsal": anlam.hazir(), "kapsam": "hepsi", **ders}
            return {**yanit, "ozet": _ozet(yanit), "oneriler": []}
    c = cozumle(db, soru)
    for alan, deger in (("yazar", yazar), ("donem", donem), ("gelenek", gelenek)):
        if deger:
            c["suzgec"][alan] = deger
    yanit = {"soru": soru, **c, "anlamsal": anlam.hazir(), "bolumler": [], "kapsam": kapsam if kapsam in KAPSAMLAR else "hepsi"}
    anahtar = c["kavram"] if c["niyet"] != "cozumle" and c["kavram"] else soru.strip()
    if yanit["kapsam"] != "hepsi":
        # Beyit aramada, soru kalıbı yoksa yazılan dize aynen aranır
        metin = anahtar if c["niyet"] not in ("ara", "cozumle") else re.sub(r"(?i)^\s*çözümle\s*:?\s*", "", soru.strip())
        _kapsam_bolumu(db, yanit, yanit["kapsam"], metin, sayfa, 20)
        yanit["kavram"] = metin
    else:
        if c["kavram"] or c["niyet"] in ("tanik", "yazar", "yazarlar"):
            _yeni_niyetler(db, yanit)
            if not yanit["bolumler"]:
                _eski_niyetler(db, yanit)
        # Uzun, sohbet ya da tarif havasındaki sorular: birden çok yolu birlikte dene, güçlü sonuçları öne al
        kip = _performans()
        esik = {"hizli": 99, "tam": 3}.get(kip, 5)  # hızlı kipte birleşik çözücü çalışmaz
        if len(soru.split()) >= esik and c["niyet"] not in ("cozumle", "kafiye", "karsilastir", "koken", "ilgili", "yazar", "yazarlar", "eser", "beyit_tamamla", "dize"):
            ek_b = birlesik(db, soru, c)
            if ek_b:
                var_b = {b["baslik"] for b in yanit["bolumler"]}
                yanit["bolumler"] = [b for b in ek_b if b["baslik"] not in var_b] + yanit["bolumler"]
        madde, katalog = _madde_bolumu(db, soru, c), _katalog_bolumu(db, soru, c)
        if madde:
            # Anlam varken ayrı "anlam" bölümünün yalnız Türkçe karşılıkları yenidir; aynı adlı eser en sonda, istenirse aranır
            yanit["bolumler"] = [b for b in yanit["bolumler"] if b["tip"] != "anlam" or b["veri"]["karsiliklar"]]
            if not madde[0]["veri"]["ozel"]:
                for k in katalog:
                    k["veri"]["otomatik"] = False
        ozel = madde and madde[0]["veri"]["ozel"]
        yanit["bolumler"] = madde + (katalog if not madde or ozel else []) + _tekillestir(yanit["bolumler"])
        if c["niyet"] not in ("cozumle", "kafiye", "yazar", "yazarlar", "eser", "karsilastir", "beyit_tamamla", "hatirla", "dize") and anahtar:
            var = {b["tip"] for b in yanit["bolumler"]}
            turler = ("kelime", "karsilik", "deyim") if kip == "hizli" else ("kelime", "karsilik", "deyim", "sanat", "yazar", "beyit")
            for tur in turler:
                if tur == "karsilik" and var & {"karsilik", "anlam"} or tur == "beyit" and var & {"tanik", "tanik_tema"} \
                        or c["niyet"] == "soz_bul" and tur in ("deyim", "sanat") or c["niyet"] == "yazar_bul" and tur == "yazar":
                    continue
                _kapsam_bolumu(db, yanit, tur, anahtar, 1, 10 if kip == "tam" else 6, ozet=True)
        if madde and not ozel:
            yanit["bolumler"] += katalog
    yanit["ozet"] = _ozet(yanit)
    yanit["oneriler"] = _soru_onerileri(db, yanit)
    return yanit


_ANLAM_KALIBI = re.compile(r"""(?ix)^\s*[“"']?(.+?)[”"']?\s*
    (?:(?:kelimesi|sözcüğü|deyimi|atasözü|sözü|tamlaması|terimi)(?:nin|nün)?\s*)?
    (?:ne\s+demek(?:tir|ti)?|ne\s+anlama\s+gel\w*|(?:anlamı|manası|mânâsı)(?:nı)?(?:\s+(?:ne|nedir))?|nedir)?\s*[?.!]*\s*$""")


def _madde_bolumu(db, soru, c):
    """Yazılan söz sözlükte madde başıysa anlamı her zaman en üstte: "vuslat", "vuslat ne demek", "suç işleyen kimse nedir".
    Sorunun tamamı aranır; bulunmazsa tek kelimelik kavram (vuslatın → vuslat) denenir."""
    if arap_mi(soru) or c["niyet"] in ("yazar", "yazarlar", "eser", "beyit_tamamla", "cozumle"):
        return []
    adaylar = [soru.strip(), _ANLAM_KALIBI.sub(r"\1", soru.strip())]
    if c["niyet"] in ("ara", "anlam") and c["kavram"] and (" " not in c["kavram"] or c["niyet"] == "anlam"):
        adaylar.append(c["kavram"])
    for aday in dict.fromkeys(a for a in adaylar if a and len(a) <= 120):
        m = arama.madde(db, aday)
        kayitlar = [k for k in (m or {}).get("kayitlar", ()) if k["anlamlar"]]
        genel = [k for k in kayitlar if k["tur"] != "özel ad" and k["dil"] != "lhc"]
        if not kayitlar:
            continue
        if genel and all(k["aciklama_dili"] == "en" for k in genel) and any(k["aciklama_dili"] == "tr" for k in kayitlar):
            genel = []  # Ankara: Türkçe açıklaması yalnız özel ad kaydında
            kayitlar.sort(key=lambda k: k["aciklama_dili"] != "tr")
        # Bengü kaydı tek sözcükse (kavuşma) daha açık bir tanım varsa o öne geçer (Sevgiliye kavuşma)
        (genel or kayitlar).sort(key=lambda k: k["kaynak_id"] == "bengu" and all(" " not in a["metin"].strip() for a in k["anlamlar"]))
        tek_kaynak = sum(k["aciklama_dili"] == "tr" for k in genel or kayitlar) < 2
        bulunan = [{"baslik": k["baslik"], "osmanli": k["osmanli"], "koken": k["koken"], "dil": k["dil"], "tur": k["tur"],
                    "sinif": k.get("sinif"), "kaynak": k["kaynak_ad"], "ingilizce": k["aciklama_dili"] == "en",
                    "anlamlar": [{"metin": a["metin"], "etiket": a["etiket"], "gonderme": tek_kaynak and a.get("gonderme") or None} for a in k["anlamlar"][:6]]}
                   for k in (genel or kayitlar)[:6]]
        yz = m.get("yazilis") if all(b["ingilizce"] for b in bulunan) else None
        return [{"tip": "madde", "baslik": f"“{bulunan[0]['baslik']}” ne demek?",
                 "veri": {"sorgu": aday, "bulunan": bulunan, "ozel": not genel,
                          "yazilis": yz if yz and yz.get("anlamlar") else None}}]
    # Madde başı olmayan eski ya da çekimli biçim (diyü, birlen, mısın): çözümleyicinin bildiği okunuş
    tek = adaylar[1].split()
    if len(tek) == 1 and c["niyet"] in ("ara", "anlam"):
        k = next(iter(cozumleme.cozumle(db, tek[0])["kelimeler"]), None)
        if k and k["bulundu"] and k["anlam"]:
            return [{"tip": "madde", "baslik": f"“{tek[0]}” ne demek?", "veri": {"sorgu": tek[0], "ozel": False, "yazilis": None, "bulunan": [
                {"baslik": k["bicim"], "osmanli": k.get("osmanli"), "koken": k.get("koken"), "dil": k.get("dil"), "tur": k.get("tur"), "sinif": None,
                 "kaynak": "Bengü çözümleyicisi", "ingilizce": False, "anlamlar": [{"metin": k["anlam"], "etiket": None, "gonderme": None}]}]}}]
    return []


def _katalog_bolumu(db, soru, c):
    """"Kaldırımlar şiiri", "Necip Fazıl Kaldırımlar" gibi bir eser adı sorulduysa eser kataloğundaki künye en üste gelir;
    telifli eserin metni pakette olmadığı için Rehber onu açık kaynaklarda (ve ayarlıysa webde) kendiliğinden arar."""
    bul = getattr(arama, "katalog_bul", None)
    if not bul or c["niyet"] not in ("tanik", "ara", "anlam", "yazar", "hatirla"):
        return []
    try:
        k = [x for x in bul(db, soru) if x.get("puan", 0) >= 95]
    except Exception:  # noqa: BLE001 — eski veritabanında katalog yok
        return []
    if not k:
        return []
    k = k[0]
    if not k.get("telifli", True):
        return []  # Vikikaynak derlemindeki eser: tam metin zaten yerelde, tanık bölümleri gösterir
    return [{"tip": "dize_arastir", "baslik": f"“{k['ad']}”" + (f" — {k['yazar']}" if k.get("yazar") else ""),
             "veri": {"metin": k["ad"], "ipucu": k.get("yazar") or "", "otomatik": True}}]


def _performans():
    """Ayarlar'daki performans kipi: hizli | dengeli | tam."""
    try:
        from . import yapay
        return yapay.oku().get("performans", "dengeli")
    except Exception:  # noqa: BLE001
        return "dengeli"


def _tekillestir(bolumler):
    """Farklı yollardan gelen aynı sonuçları tek göster: bir bölümde daha önce gösterilmiş öğeler atılır, boşalan bölüm düşer."""
    def anahtar(tip, x):
        if not isinstance(x, dict):
            return None
        if "dizeler" in x:
            return ("beyit", x.get("metin_id"), x.get("sira"))
        if tip in ("yazarlar",):
            return ("yazar", x.get("id"))
        if tip in ("tanik", "tanik_tema", "tanik_anlam"):
            return ("satir", x.get("metin_id"), x.get("sira"))
        return ("kayit", normal(x.get("baslik") or "")) if x.get("baslik") else None

    gorulen, out = set(), []
    for b in bolumler:
        v = b.get("veri")
        liste = v["satirlar"] if isinstance(v, dict) and isinstance(v.get("satirlar"), list) else v if isinstance(v, list) else None
        if liste is None:
            out.append(b)
            continue
        kalan = []
        for x in liste:
            a = anahtar(b["tip"], x)
            if a is None or a not in gorulen:
                kalan.append(x)
                if a is not None:
                    gorulen.add(a)
        if not kalan and liste:
            continue
        if isinstance(v, dict):
            b = {**b, "veri": {**v, "satirlar": kalan}}
        else:
            b = {**b, "veri": kalan}
        out.append(b)
    return out


def _kapsam_bolumu(db, yanit, kapsam, metin, sayfa, boyut, ozet=False):
    sz, ekle = yanit["suzgec"], yanit["bolumler"].append
    if kapsam == "beyit":
        r = derlem.ara(db, metin, sz.get("yazar", ""), sz.get("donem", ""), sz.get("gelenek", ""), sayfa, boyut, anlamsal=not ozet)
        if r["satirlar"] or not ozet:
            ekle({"tip": "beyitler", "kapsam": "beyit", "baslik": f"Beyit ve cümleler: “{metin}”", "veri": r})
    elif kapsam == "karsilik":
        yon = "anlam" if arap_mi(metin) else "karsilik"
        r = ceviri.osmanlicadan_turkceye(db, metin) if yon == "anlam" else ceviri.turkceden_osmanlicaya(db, metin, sinir=boyut)
        if r.get("oneriler") or r.get("bulunan") or not ozet:
            ekle({"tip": yon, "kapsam": "karsilik", "baslik": f"“{metin}” için Osmanlıca karşılıklar", "veri": r})
    elif kapsam == "yazar":
        n = normal(metin)
        ys = [y for y in arama.yazarlar(db) if n and (n in normal(y["ad"] + " " + (y["gorunen"] or "")) or
              any(n in normal(e["ad"]) for e in y["eserler"]) or (not ozet and n in normal(y["biyografi"])))]
        ys = [y for y in ys if (not sz.get("donem") or y["donem"] == sz["donem"]) and (not sz.get("gelenek") or y["gelenek"] == sz["gelenek"])]
        if ys or not ozet:
            ekle({"tip": "yazarlar", "kapsam": "yazar", "baslik": f"Yazarlar ve eserler: “{metin}”", "veri": ys[:boyut]})
    else:
        tur = {"kelime": "kelime,tamlama,söz öbeği", "deyim": "deyim,atasözü", "sanat": "sanat,terim"}[kapsam]
        r = arama.ara(db, metin, donem=sz.get("donem", ""), koken=sz.get("koken", ""), tur=tur, sayfa=sayfa, boyut=boyut)
        liste = [{**{k: g["kayitlar"][0][k] for k in ("osmanli", "koken", "dil", "tur", "anlam")}, "baslik": g["baslik"],
                  "ingilizce": g["kayitlar"][0]["aciklama_dili"] == "en", "yol": ""} for g in r["sonuclar"]]
        if kapsam == "deyim" and not ozet and len(liste) < 10 and sayfa == 1:
            gorulen = {normal(x["baslik"]) for x in liste}
            for t in ("atasözü", "deyim"):
                liste += [e for e in karma_kayit(db, metin, {"tur": t}, n=8) if normal(e["baslik"]) not in gorulen]
        ad = {"kelime": "Kelimeler", "deyim": "Deyimler ve atasözleri", "sanat": "Edebî sanatlar ve terimler"}[kapsam]
        if liste or not ozet:
            ekle({"tip": "kelimeler", "kapsam": kapsam, "baslik": f"{ad}: “{metin}”", "veri": liste,
                  "toplam": r["toplam"], "sayfa": sayfa, "boyut": boyut})


def _yeni_niyetler(db, yanit):
    niyet, kavram, sz, ek = yanit["niyet"], yanit["kavram"], yanit["suzgec"], yanit.get("ek") or {}
    if niyet == "cozumle":
        yanit["bolumler"].append({"tip": "cozumleme", "baslik": "Kelime kelime çözümleme", "veri": cozumleme.cozumle(db, ek["metin"])})
    elif niyet == "kafiye":
        yanit["bolumler"].append({"tip": "kafiye", "baslik": _kafiye_baslik(ek), "veri": kafiye(db, ek["parca"], ek["kip"], sz)})
    elif niyet == "koken":
        m = arama.madde(db, kavram)
        if m:
            yanit["bolumler"].append({"tip": "koken", "baslik": f"“{m['baslik']}” kelimesinin kökeni", "veri": _koken_ozet(m)})
    elif niyet == "ilgili":
        yanit["bolumler"].append({"tip": "kelimeler", "baslik": f"“{kavram}” için {ek['tip']} kelimeler",
                                  "veri": ilgili_kelimeler(db, kavram, ek["tip"], sz)})
    elif niyet == "karsilastir":
        yanit["bolumler"].append({"tip": "karsilastir", "baslik": f"“{ek['k1']}” ile “{ek['k2']}”", "veri": karsilastir(db, ek["k1"], ek["k2"])})
    elif niyet == "yazar":
        y = arama.yazar(db, sz["yazar"])
        if y:
            y["metinler"] = y["metinler"][:12]
            yanit["bolumler"].append({"tip": "yazar", "baslik": y.get("gorunen") or y["ad"], "veri": y})
    elif niyet == "eser":
        eserler = ek.pop("eserler")
        yanit["bolumler"].append({"tip": "eser", "baslik": f"“{kavram}” kimin eseri?", "veri": eserler})
        for yid in list(dict.fromkeys(e["yazar_id"] for e in eserler if e["yazar_id"]))[:1]:
            y = arama.yazar(db, yid)
            y["metinler"] = y["metinler"][:12]
            yanit["bolumler"].append({"tip": "yazar", "baslik": y.get("gorunen") or y["ad"], "veri": y})
    elif niyet == "yazarlar":
        ys = [y for y in arama.yazarlar(db) if (not sz.get("gelenek") or y["gelenek"] == sz["gelenek"])
              and (not sz.get("donem") or y["donem"] == sz["donem"])]
        yanit["bolumler"].append({"tip": "yazarlar", "baslik": "Yazarlar", "veri": ys})
    elif niyet == "hatirla":
        yanit["bolumler"] += hatirla(db, ek["metin"], ek.get("ne", ""), sz)
    elif niyet == "beyit_tamamla":
        r = derlem.ara(db, ek["metin"], sz.get("yazar", ""), sz.get("donem", ""), sz.get("gelenek", ""), 1, 10, anlamsal=True, esnek=True)
        yanit["bolumler"].append({"tip": "beyitler", "kapsam": "beyit", "tamamla": True,
                                  "baslik": f"Hatırladığınız parçaya uyan beyitler: “{ek['metin']}”", "veri": r})
    elif niyet == "dize":
        # Şiir dizesi: önce tanık derleminde birebir; yoksa (ya da yalnız yakın dizeler varsa) Rehber internette arar
        r = derlem.ara(db, ek["metin"], sz.get("yazar", ""), sz.get("donem", ""), sz.get("gelenek", ""), 1, 10, anlamsal=True)
        tam = bool(r["satirlar"]) and r["yol"] == "metin" and r["satirlar"][0]["kapsama"] >= 0.8
        if r["satirlar"]:
            yanit["bolumler"].append({"tip": "beyitler", "kapsam": "beyit", "baslik": f"Bu dizeye uyan beyit ve satırlar: “{ek['metin']}”",
                                      "veri": r})
        yanit["bolumler"].append({"tip": "dize_arastir", "baslik": "Rehber internette arıyor" if not tam else "İnternette de arayın",
                                  "veri": {"metin": ek["metin"], "ipucu": ek.get("ipucu", ""), "otomatik": not tam}})
    elif niyet == "yazar_bul":
        yanit["bolumler"].append({"tip": "yazarlar", "baslik": f"“{kavram}” ile ilgili yazarlar", "veri": yazar_bul(db, kavram, sz)})
    elif niyet == "soz_bul":
        liste = soz_bul(db, kavram, sz["tur"], ek)
        ad = {"atasözü": "Atasözleri", "deyim": "Deyimler", "sanat": "Edebî sanatlar ve terimler"}[sz["tur"]]
        nit = [x for x, v in (("uzun", ek.get("uzun")), ("kısa", ek.get("kisa")), ("mecazlı", ek.get("mecaz"))) if v]
        yanit["bolumler"].append({"tip": "kelimeler", "baslik": f"{ad}: “{kavram}”" + (f" ({', '.join(nit)})" if nit else ""),
                                  "veri": liste})


def _benzer(a, b):
    import difflib
    return difflib.SequenceMatcher(None, a, b).ratio()


def _kelime_uyar(k, j):
    return k == j or (len(j) >= 4 and k.startswith(j)) or (len(k) >= 4 and j.startswith(k)) or \
        (len(j) >= 4 and len(k) >= 3 and _benzer(k, j) >= 0.78)


def hatirla(db, parca, ne, sz):
    """Yarım / yanlış hatırlanan parçadan bütüne: atasözü-deyim, kelime, sanat, yazar, eser ve beyit adayları.
    Her tür kendi içinde parçaya benzerliğe göre sıralanır; bölümler en iyi eşleşmeye göre dizilir."""
    from .normal import ascii_
    jet = [j for j in re.findall(r"[a-z0-9]+", ascii_(parca)) if len(j) >= 2]
    if not jet:
        return []
    bolumler = []

    def kapsama(metin):
        kel = re.findall(r"[a-z0-9]+", ascii_(metin))
        return sum(any(_kelime_uyar(k, j) for k in kel) for j in set(jet)) / len(set(jet))

    # Sözlük başlıkları: kelime başlarıyla aday toplama, sonra benzerlik
    bas = sorted({j[:3] for j in jet if len(j) >= 3})
    turler = {"soz": ("atasözü", "deyim"), "sanat": ("sanat", "terim"), "kelime": ("kelime", "tamlama", "söz öbeği")}
    istenen = turler.get(ne) or ("atasözü", "deyim", "sanat", "terim", "kelime", "tamlama", "söz öbeği")
    if ne in ("yazar", "eser"):
        bas = []  # yalnız yazar / eser aranıyor
    adaylar = {}
    if bas:
        kosul = " OR ".join("k.ascii LIKE ?" for _ in bas)
        # çok kelimelide herhangi bir kelimesi parçanın kelimeleriyle başlayan başlıklar (FTS: başlık + tanım)
        ifade = " OR ".join(f'"{b}"*' for b in bas)
        try:
            ids = [r[0] for r in db.execute("SELECT rowid FROM kayit_fts WHERE kayit_fts MATCH ? LIMIT 6000", (ifade,))]
        except sqlite3.OperationalError:
            ids = []
        ids += [r[0] for r in db.execute(f"SELECT k.id FROM kayit k WHERE {kosul} LIMIT 3000", [b + "%" for b in bas])]
        for i in range(0, len(ids), 900):
            dilim = ids[i:i + 900]
            for r in db.execute(f"""SELECT k.id, k.baslik, k.tur, k.osmanli, k.koken, k.dil, k.aciklama_dili,
                                    (SELECT metin FROM anlam WHERE kayit_id=k.id ORDER BY sira LIMIT 1) AS anlam
                                    FROM kayit k WHERE k.id IN ({','.join('?' * len(dilim))})
                                      AND k.tur IN ({','.join('?' * len(istenen))})""", dilim + list(istenen)):
                adaylar[r["id"]] = r
    gruplar = {}
    tam = ascii_(parca)
    for r in adaylar.values():
        b = ascii_(r["baslik"])
        if len(jet) == 1:
            p = max(_benzer(tam, b), _benzer(tam, b[:len(tam) + 2]) - 0.05)
            if p < 0.78:
                continue
        else:
            p = kapsama(r["baslik"])
            if p < 0.5:
                continue
            p += 0.1 * _benzer(tam, b[:len(tam) + 4])
        if r["anlam"] is None and r["tur"] in ("kelime", "tamlama"):
            p -= 0.05
        grup = "soz" if r["tur"] in ("atasözü", "deyim") else ("sanat" if r["tur"] in ("sanat", "terim") else "kelime")
        gruplar.setdefault(grup, []).append((p, r))
    adlar = {"soz": "Atasözleri ve deyimler", "sanat": "Edebî sanatlar ve terimler", "kelime": "Kelimeler"}
    for grup, liste in gruplar.items():
        liste.sort(key=lambda x: -x[0])
        gorulen, veri = set(), []
        for p, r in liste:
            if normal(r["baslik"]).rstrip(".") in gorulen:
                continue
            gorulen.add(normal(r["baslik"]).rstrip("."))
            veri.append({"baslik": r["baslik"], "osmanli": r["osmanli"], "koken": r["koken"], "tur": r["tur"], "dil": r["dil"],
                         "anlam": r["anlam"] or "", "ingilizce": r["aciklama_dili"] == "en", "puan": round(p, 3),
                         "yol": "hatırlanan parçaya benziyor"})
            if len(veri) >= 8:
                break
        bolumler.append((liste[0][0], {"tip": "kelimeler", "baslik": f"{adlar[grup]}: “{parca}”", "veri": veri}))

    # Yazarlar ve eserler: adlar küçük bir liste, doğrudan benzerlik
    if ne in ("", "yazar", "eser"):
        ys, bulunan = arama.yazarlar(db), []
        for y in ys:
            adlar_ = [y["ad"], y.get("gorunen") or ""] + y["ad"].split()
            p_ad = max((_benzer(tam, ascii_(a)) for a in adlar_ if a), default=0) if len(jet) <= 2 else kapsama(y["ad"])
            p_eser, eser = 0, None
            for e in y["eserler"]:
                pe = kapsama(e["ad"]) + 0.1 * _benzer(tam, ascii_(e["ad"])[:len(tam) + 3])
                if pe > p_eser:
                    p_eser, eser = pe, e
            p = max(p_ad if ne != "eser" else 0, p_eser if ne != "yazar" else 0)
            if p >= (0.78 if p == p_ad else 0.55):
                bulunan.append((p, {**y, "puan": round(p, 3),
                                    "yol": f"eseri: {eser['ad']}" if p == p_eser and eser else "adı hatırlanan parçaya benziyor"}))
        if bulunan:
            bulunan.sort(key=lambda x: -x[0])
            bolumler.append((bulunan[0][0], {"tip": "yazarlar", "baslik": f"Yazarlar ve eserler: “{parca}”",
                                             "veri": [y for _, y in bulunan[:6]]}))
    # Beyit / cümle: üç ve daha çok kelimelik parçalar
    if len(jet) >= 3 and ne in ("", "soz"):
        r = derlem.ara(db, parca, sz.get("yazar", ""), sz.get("donem", ""), sz.get("gelenek", ""), 1, 6, anlamsal=False, esnek=True)
        if r["satirlar"]:
            bolumler.append((max(x["kapsama"] for x in r["satirlar"]) - 0.05,
                             {"tip": "beyitler", "kapsam": "beyit", "baslik": f"Geçtiği beyit ve cümleler: “{parca}”", "veri": r}))
    bolumler.sort(key=lambda x: -x[0])
    return [b for _, b in bolumler]


# ---------------- Birleşik çözümleyici: birden çok yolu birlikte dener ----------------
IPUCU = {
    "soz": r"\batasoz\w*|\bdeyim\w*|\bsoz(u|un|unu|du)?\b|\blaf\b|\bderler ya\b|\bsoylenen\b|\bdiyen soz|\bbuna ne denir",
    "kelime": (r"\bkelime\w*|\bsozcu\w*|\bosmanlica\w*|\beski (bi|bir)? ?(kelime|soz)|\barapca\w*|\bfarsca\w*|\beski dilde|"
               r"\bne (denir|deniyo\w*|derler|deniliyor)\b|\badi ne"),
    "sanat": r"\bsanat\w*|\bedebiyatta adi|\bnazim (bicim|sekl)\w*|\bgazelin\b|\bbeytine\b|\bdizelerin\b|\bpalindrom|\bona ne deni",
    "yazar": r"\bkimin\b|\bkimdi\b|\byazar\w*|\bsair\w*|\bozan\w*|\broman\w*|\bkitab\w*|\beser\w*|\bhikaye\w*",
    "beyit": r"\bbeyit\w*|\bbeyti\b|\bdize\w*|\bmisra\w*|\bsiir\w*|\bdortluk",
}
_PARCA_DESEN = [
    r"[\"“”«](.+?)[\"“”»]",
    r":\s*(.+)$",
    r"((?:[^\s,.;:!?]+\s+){1,10}?[^\s,.;:!?]+)\s+(?:diye|diyen)\b",
    r"((?:[^\s,.;:!?]+\s+){0,3}[^\s,.;:!?]+)\s+(?:mi|mı|mu|mü)(?:ydi|ydı|ydu|ydü|dir)?\b",
    r"((?:[^\s,.;:!?]+\s+){0,2}[^\s,.;:!?]+)\s+gibi\s+(?:bi|bir)\s*(?:şey|sey)",
]


def _parcalar(soru):
    """Sorudaki hatırlanan parçalar: tırnak içi, iki noktadan sonrası, 'X diye', 'X miydi', 'X gibi bişey', '…' çevresi."""
    out = []
    for d in _PARCA_DESEN:
        for m in re.finditer(d, soru, re.I):
            out.append(m.group(1))
    # '...' içeren bölüm: noktalarla ayrılmış parçaların birleşimi
    for bolum in re.split(r"[,;]\s*(?=[^.]*$)", soru):
        if "..." in bolum or "…" in bolum:
            out.append(re.sub(r"\.{2,}|…", " ", bolum))
    # 'X miydi' / 'X gibi bişey': hatırlanan çoğunlukla işaretten hemen önceki bir-iki kelimedir
    for d in _PARCA_DESEN[3:5]:
        for m in re.finditer(d, soru, re.I):
            kel = m.group(1).split()
            out += [" ".join(kel[-n:]) for n in (1, 2) if len(kel) >= n]
    temiz = []
    for p in out:
        p = re.sub(r"(?i)\s*[,.;]?\s*\b(kalanını|devamını|gerisini|tamamını|sonrasını)\b.*$", "", p)
        p = re.sub(_HATIRLA_SIL, " ", p)
        p = re.sub(r"\b(bişey|bi şey|bi|sadece|sonunu|başını|hatırlıyorum|başlayan|biten|şiir|dizesi|beyti|dize|beyit|"
                   r"yazarı|romanı|roman|kalın|karakteri|olan|kökenli|kokenli|arapça|farsça|için|derler|denir|deniyo|"
                   r"anlamına|gelen|osmanlıca|eski|divan|şiirinde)\b", " ", p, flags=re.I)
        p = re.sub(r"[?!.,;…]+", " ", p)
        p = re.sub(r"\s+", " ", p).strip(" -")
        if p and len(p) >= 3 and p not in temiz:
            temiz.append(p)
    return temiz


def birlesik(db, soru, c):
    """Tek bir niyete karar vermek yerine olası bütün yolları dener: hatırlanan parçalar (atasözü, kelime, sanat,
    yazar, eser, beyit) ve tarif (açıklamasıyla eşleşen söz, kelime, sanat, yazar / eser, beyit teması).
    Sorudaki ipuçları ('kimin', 'deyim', 'dize', 'ne denir') yalnız sıralamayı belirler."""
    q = _asc(normal(soru))
    sz = c["suzgec"]
    ipucu = {t: bool(re.search(d, q)) for t, d in IPUCU.items()}
    if sz.get("tur") in ("atasözü", "deyim"):
        ipucu["soz"] = True
    if sz.get("tur") == "sanat":
        ipucu["sanat"] = True
    if sz.get("koken") or sz.get("osm"):
        ipucu["kelime"] = True
    bolumler = []  # (puan, bölüm)

    def ekle(puan, b, tur):
        if b and b.get("veri") and (not isinstance(b["veri"], dict) or b["veri"].get("satirlar")):
            bolumler.append((puan + (0.3 if ipucu.get(tur) else 0), b))

    # 1) Hatırlanan parçalar (eksik beyit niyetinde beyit zaten arandı: yalnız ilk parça, beyitsiz)
    parcalar = _parcalar(soru)[:1 if c["niyet"] == "beyit_tamamla" else 3]
    for parca in parcalar:
        ne = "yazar" if ipucu["yazar"] and not (ipucu["soz"] or ipucu["kelime"] or ipucu["sanat"]) else ""
        for b in hatirla(db, parca, ne, sz):
            tur = {"yazarlar": "yazar", "beyitler": "beyit"}.get(b["tip"]) or \
                  ("soz" if b["veri"] and b["veri"][0].get("tur") in ("atasözü", "deyim") else
                   "sanat" if b["veri"] and b["veri"][0].get("tur") in ("sanat", "terim") else "kelime")
            ilk = b["veri"]["satirlar"][0]["kapsama"] if b["tip"] == "beyitler" else b["veri"][0].get("puan", 0.5)
            ekle(0.4 + min(ilk, 1.2), b, tur)
        # (beyit araması hatirla() içinde yapılır; aynı parça için ikinci kez aranmaz)
    # 2) Tarif: parçalar çıkarıldıktan sonra kalan anlatım
    tarif = soru
    for parca in _parcalar(soru):
        tarif = tarif.replace(parca, " ")
    tarif_q = _kavram(re.sub(BICIM_TEMIZLE + "|" + YAZAR_KISI + r"|\b(kim|kimin|kimdi|neydi|deniyo\w*|denir|derler|"
                             r"atasozu|deyim|soz|laf|kelime|osmanlica|eski|sanat\w*|siir\w*|dize\w*|beyit\w*|roman\w*|kitab\w*)\b",
                             " ", _asc(normal(tarif))), [])
    tarif_tr = _turkce_geri(normal(re.sub(r"['’]", " ", tarif)), tarif_q)
    if len(tarif_tr.split()) >= 2:
        if ipucu["soz"] or not any(ipucu.values()):
            liste = soz_bul(db, tarif_tr, "atasözü" if sz.get("tur") != "deyim" else "deyim", {})
            ekle(0.6, {"tip": "kelimeler", "baslik": "Bu anlatıma uyan atasözü ve deyimler", "veri": liste}, "soz")
        if ipucu["sanat"]:
            ekle(0.6, {"tip": "kelimeler", "baslik": "Bu tarife uyan edebî sanatlar ve terimler",
                       "veri": soz_bul(db, tarif_tr, "sanat", {})}, "sanat")
        if ipucu["kelime"]:
            ekle(0.55, {"tip": "kelimeler", "baslik": "Bu anlama gelen kelimeler",
                        "veri": karma_kayit(db, tarif_tr, {**sz, "osm": sz.get("osm") or not sz.get("koken")}, n=12)}, "kelime")
        if ipucu["yazar"]:
            ekle(0.6, {"tip": "yazarlar", "baslik": "Bu anlatıma uyan yazarlar ve eserler", "veri": yazar_bul(db, tarif_tr, sz)}, "yazar")
        if ipucu["beyit"] and not ipucu["sanat"] and anlam.hazir():
            try:
                satirlar = _satir_ozet(db, anlam.benzer(tarif_tr, "satir", 12, _aday_satirlar(db, sz)))
                ekle(0.45, {"tip": "tanik_anlam", "baslik": "Bu anlatıma yakın dizeler", "veri": satirlar}, "beyit")
            except Exception:
                logging.getLogger("bengu").exception("Anlamsal arama hatası")
    bolumler.sort(key=lambda x: -x[0])
    gorulen, out = set(), []
    for _, b in bolumler:
        if b["baslik"] not in gorulen:
            gorulen.add(b["baslik"])
            out.append(b)
    return out


_yazar_vektor = {}


def _yazar_metni(y):
    return " ".join([y["ad"], ", ".join(y["tur"]), y["biyografi"] or ""] +
                    [f"{e['ad']} ({e['tur'] or ''}): {e['notu'] or ''}" for e in y["eserler"]])


def yazar_vektorleri(db):
    """Bütün yazarların (kimlikleri, anlam vektörleri); ilk istekte bir kez hesaplanır, süzgeçler bunun içinden seçer."""
    ys = arama.yazarlar(db)
    anahtar = (anlam.MODEL_ADI, len(ys))
    if anahtar not in _yazar_vektor:
        _yazar_vektor[anahtar] = ([y["id"] for y in ys], anlam.kodla([_yazar_metni(y)[:600] for y in ys], "passage", parti=32))
    return _yazar_vektor[anahtar]


def yazar_bul(db, konu, sz, n=12):
    """Konusu verilen yazarları hayatları, eserleri ve eser notlarıyla karşılaştırarak bulur
    ("gurbeti anlatan halk ozanı", "Batılılaşmayı eleştiren romancı")."""
    ys = [y for y in arama.yazarlar(db) if (not sz.get("gelenek") or y["gelenek"] == sz["gelenek"])
          and (not sz.get("donem") or y["donem"] == sz["donem"])]
    if not ys:
        return []
    metin = {y["id"]: _yazar_metni(y) for y in ys}
    gen = genislet(db, konu)
    konu_k, gen_k = _kokler(konu), _kokler(gen)
    benzer = {}
    if anlam.hazir():
        try:
            import numpy as np
            kimlik, mat = yazar_vektorleri(db)
            yer = [i for i, k in enumerate(kimlik) if k in metin]
            kimlik, mat = [kimlik[i] for i in yer], mat[yer]
            puanlar = mat @ anlam.kodla([gen], "query")[0]
            benzer = {kimlik[i]: float(puanlar[i]) for i in np.argsort(-puanlar)[:40]}
        except Exception:
            logging.getLogger("bengu").exception("Anlamsal arama hatası")
    sonuc = []
    for y in ys:
        mk = _kokler(metin[y["id"]])
        sozcuk = 2 * len(konu_k & mk) + len((gen_k - konu_k) & mk)
        if y["id"] not in benzer and sozcuk < 2:
            continue
        p = benzer.get(y["id"], min(benzer.values(), default=0.80) - 0.02) + 0.02 * min(sozcuk, 4)
        sonuc.append((p, sozcuk, y))
    sonuc.sort(key=lambda x: -x[0])
    if sonuc:
        en_iyi = sonuc[0][0]
        sonuc = [x for x in sonuc if x[1] >= 2 or x[0] >= en_iyi - 0.05]
    return [{**y, "puan": round(p, 3), "yol": "hayatında / eserlerinde geçiyor" if s >= 2 else "anlam benzerliği"}
            for p, s, y in sonuc[:n]]


def soz_bul(db, konu, tur, bicim, n=15):
    """Konusu verilen atasözü / deyimleri AÇIKLAMALARINA göre bulur (sözün kendisinde konu kelimesi geçmeyebilir:
    kararsızlık → “İki cami arasında kalmış beynamaz”). Biçim istekleri sıralamayı etkiler:
      uzun / kısa: kelime sayısı;  mecaz: sözün kelimeleri açıklamasında ne kadar az geçiyorsa o kadar mecazlıdır.
    Biçim istenmediyse konu kelimesi sözün KENDİSİNDE geçenlerin en iyi beşi başa alınır (emek → “emek olmadan yemek olmaz”)."""
    # Atasözü istendiğinde deyimler de aday olur (halk arasında ikisi karıştırılır), ama biraz geride sıralanır
    turler = {"atasözü": ("atasözü", "deyim"), "deyim": ("deyim", "atasözü"), "sanat": ("sanat", "terim")}.get(tur, (tur,))
    adaylar = {r[0]: r for r in db.execute(
        f"""SELECT k.id, k.baslik, (SELECT group_concat(metin, '; ') FROM (SELECT metin FROM anlam WHERE kayit_id=k.id ORDER BY sira LIMIT 3)) AS a,
                  k.osmanli, k.koken, k.dil, k.kaynak_id, k.tur
           FROM kayit k WHERE k.tur IN ({','.join('?' * len(turler))}) AND k.aciklama_dili='tr'
             AND EXISTS(SELECT 1 FROM anlam WHERE kayit_id=k.id)""", turler)}
    if not adaylar:
        return []
    gen = genislet(db, konu)
    konu_k, gen_k = _kokler(konu), _kokler(gen)
    one_al = tur in ("atasözü", "deyim") and not any(bicim.get(b) for b in ("uzun", "kisa", "mecaz"))
    konu_n = normal(konu)  # kelimenin kendisi ve çekimleri ("emek", "emeği"); kök benzerliği yanıltır (kararsızlık ≠ gözü kararmak)
    bicimler = {konu_n} | {r[0] for r in db.execute("SELECT norm FROM cekim WHERE lemma=? OR lemma=?", (konu, konu_n))} if one_al else set()
    puan = {}
    if anlam.hazir():
        try:
            puan = dict(anlam.benzer(gen, "kayit", 150, set(adaylar)))
        except Exception:
            logging.getLogger("bengu").exception("Anlamsal arama hatası")
    sonuc = []
    for kid, r in adaylar.items():
        aciklama = r["a"] or ""
        acik_k = _kokler(aciklama)
        sozcuk = 2 * len(konu_k & acik_k) + len((gen_k - konu_k) & acik_k)  # açıklamada konu ve tanım kelimeleri
        soz_k = _kokler(r["baslik"])
        icinde = r["tur"] == tur and not bicimler.isdisjoint(re.findall(r"\w+", normal(r["baslik"])))
        if kid not in puan and sozcuk < 2 and not icinde:
            continue
        p = puan.get(kid, min(puan.values(), default=0.80) - 0.02) + 0.02 * min(sozcuk, 4)
        kelime = len(re.findall(r"\w+", r["baslik"]))
        mecaz = 1 - (len(soz_k & acik_k) / len(soz_k) if soz_k else 0)  # 1: sözün hiçbir kelimesi açıklamada yok
        if bicim.get("uzun"):
            p += 0.012 * max(min(kelime - 4, 4), -3)
        if bicim.get("kisa"):
            p += 0.012 * max(min(4 - kelime, 2), -4)
        if bicim.get("mecaz"):
            p += 0.04 * (mecaz - 0.5)
        if r["tur"] != turler[0]:
            p -= 0.035  # istenen türden olmayan (atasözü yerine deyim) yalnız çok yakınsa öne geçer
        nit = ([f"{kelime} kelime"] + (["mecazlı"] if mecaz >= 0.75 else [])) if tur != "sanat" else []
        sonuc.append({"baslik": r["baslik"], "osmanli": r["osmanli"], "koken": r["koken"], "tur": r["tur"], "dil": r["dil"],
                      "anlam": aciklama.split("; ")[0], "ingilizce": False, "puan": round(p, 3), "sozcuk": sozcuk, "icinde": icinde,
                      "yol": " · ".join([("sözün içinde geçiyor" if icinde else "açıklamasında geçiyor" if konu_k & acik_k else "anlam benzerliği")] + nit)})
    sonuc.sort(key=lambda s: -s["puan"])
    if sonuc:
        en_iyi = sonuc[0]["puan"]
        bas = [s for s in sonuc if s.pop("icinde")][:5]
        sonuc = bas + [s for s in sonuc if s not in bas and (s["sozcuk"] >= 2 or s["puan"] >= en_iyi - 0.06)]
    gorulen, tekil = set(), []
    for s in sonuc:
        if normal(s["baslik"]) not in gorulen:
            gorulen.add(normal(s["baslik"]))
            tekil.append(s)
    return tekil[:n]


def _kafiye_baslik(ek):
    return {"son": f"“-{ek['parca']}” ile biten kelimeler", "bas": f"“{ek['parca']}” ile başlayan kelimeler",
            "kafiye": f"“{ek['parca']}” ile kafiyeli olabilecek kelimeler"}[ek["kip"]]


def kafiye(db, parca, kip, sz, sinir=60):
    """Kafiye / uyak bulucu. Derlemde (şiirde) sık geçenler önde; köken / Osmanlıca süzgeci uygulanır."""
    n = normal(parca)
    if kip == "kafiye":  # son hece(ler): gül → -ül, dildâr → -dâr
        son = n[-3:] if len(n) >= 4 else n[-2:]
        desen, haric = "%" + son, n
    elif kip == "son":
        desen, haric = "%" + n, None
    else:
        desen, haric = n + "%", None
    kosul, arg = ["k.norm LIKE ?", "k.tur IN ('kelime','tamlama')", "k.norm NOT LIKE '% %'", "k.aciklama_dili='tr'"], [desen]
    if sz.get("koken"):
        kosul.append("k.koken=?")
        arg.append(sz["koken"])
    elif sz.get("osm"):
        kosul.append("(k.dil='ota' OR k.koken IN ('Ar','Fa'))")
    rows = db.execute(f"""SELECT k.baslik, k.norm, k.osmanli, k.koken, k.dil,
                                 (SELECT metin FROM anlam WHERE kayit_id=k.id ORDER BY sira LIMIT 1) AS anlam,
                                 (SELECT count(*) FROM satir_dizin d WHERE d.norm=k.norm) AS siklik
                          FROM kayit k WHERE {' AND '.join(kosul)} AND EXISTS(SELECT 1 FROM anlam WHERE kayit_id=k.id)
                          ORDER BY siklik DESC, k.osmanli IS NOT NULL DESC, length(k.norm) LIMIT 400""", arg).fetchall()
    out, gorulen = [], {haric}
    for r in rows:
        if r["norm"] in gorulen:
            continue
        gorulen.add(r["norm"])
        d = dict(r)
        d["yol"] = f"şiirde {r['siklik']} kez" if r["siklik"] else ""
        d["tur"] = "kelime"
        out.append(d)
    return out[:sinir]


def _koken_ozet(m):
    kayitlar = [k for k in m["kayitlar"] if k["tur"] != "özel ad"] or m["kayitlar"]
    out = {"baslik": m["baslik"], "osmanli": next((k["osmanli"] for k in kayitlar if k["osmanli"]), None), "kaynaklar": []}
    for k in kayitlar:
        if k["koken"] or k["koken_ayrinti"]:
            out["kaynaklar"].append({"kaynak": k["kaynak_ad"], "koken": k["koken"], "ayrinti": k["koken_ayrinti"], "dil": k["dil"],
                                     "donem": k["donem"]})
    out["koken"] = next((k["koken"] for k in kayitlar if k["koken"]), None)
    return out


def ilgili_kelimeler(db, kavram, tip, sz):
    n = normal(kavram)
    out, gorulen = [], {n}

    def ekle(baslik, yol):
        nb = normal(baslik)
        if nb in gorulen:
            return
        k = db.execute("""SELECT k.baslik, k.osmanli, k.koken, k.dil, k.tur,
                                 (SELECT metin FROM anlam WHERE kayit_id=k.id ORDER BY sira LIMIT 1) AS anlam
                          FROM kayit k WHERE k.norm=? AND k.tur!='özel ad' ORDER BY k.aciklama_dili='tr' DESC LIMIT 1""", (nb,)).fetchone()
        if sz.get("koken") and (not k or k["koken"] != sz["koken"]):
            return
        gorulen.add(nb)
        d = dict(k) if k else {"baslik": baslik, "osmanli": None, "koken": None, "dil": None, "tur": "kelime", "anlam": None}
        d["yol"] = yol
        out.append(d)

    # Vikisözlük bağlantıları (iki yönlü)
    for (b,) in db.execute("SELECT i.baslik FROM ilgili i JOIN kayit k ON k.id=i.kayit_id WHERE k.norm=? AND i.tip=?", (n, tip)):
        ekle(b, "Vikisözlük bağlantısı")
    for (b,) in db.execute("SELECT k.baslik FROM ilgili i JOIN kayit k ON k.id=i.kayit_id WHERE i.tip=? AND i.baslik=?", (tip, kavram)):
        ekle(b, "Vikisözlük bağlantısı (karşı yön)")
    if tip == "eş anlamlı":
        for b in tanimi_esit(db, kavram):  # tanımı doğrudan bu kelime olanlar
            ekle(b, "tanımı bu kelime")
        tanimlar = db.execute("""SELECT a.metin FROM anlam a JOIN kayit k ON k.id=a.kayit_id
                                 WHERE k.norm=? AND k.tur!='özel ad' AND k.aciklama_dili='tr' AND a.sira<2""", (n,)).fetchall()
        for (metin,) in tanimlar:
            for parca in tanim_parcalari(metin):
                if len(parca.split()) == 1 and db.execute("SELECT 1 FROM kayit WHERE norm=? AND tur='kelime' LIMIT 1", (parca,)).fetchone():
                    ekle(parca, "kendi tanımında geçiyor")
                    # Aynı tanımı paylaşanlar: hasret → "özlem" → tanımı "özlem" olan diğer kelimeler (tahassür …)
                    for b in tanimi_esit(db, parca, sinir=12):
                        # ikinci düzeyde yalnız Osmanlıca olduğu belgelenmiş kelimeler (veri gürültüsünü keser)
                        if db.execute("""SELECT 1 FROM kayit WHERE norm=? AND (osmanli IS NOT NULL OR koken IN ('Ar','Fa') OR dil='ota')
                                         LIMIT 1""", (normal(b),)).fetchone():
                            ekle(b, f"tanımı “{parca}”")
    elif len(out) < 3:
        # Doğrudan zıt anlam bağlantısı azsa: eş anlamlılarının zıt anlamlıları (cesur → yiğit → korkak)
        for es in ilgili_kelimeler(db, kavram, "eş anlamlı", {})[:8]:
            for (b,) in db.execute("SELECT i.baslik FROM ilgili i JOIN kayit k ON k.id=i.kayit_id WHERE k.norm=? AND i.tip=?",
                                   (normal(es["baslik"]), tip)):
                ekle(b, f"eş anlamlısı “{es['baslik']}” üzerinden")
    return out[:40]


def karsilastir(db, k1, k2):
    def ozet(k):
        m = arama.madde(db, k)
        if not m:
            return {"baslik": k, "bulundu": False}
        ks = [x for x in m["kayitlar"] if x["tur"] != "özel ad"] or m["kayitlar"]
        anlamlar = []
        for x in ks:
            for a in x["anlamlar"][:3]:
                if a["metin"] not in anlamlar and x["aciklama_dili"] == "tr":
                    anlamlar.append(a["metin"])
        tanik = arama.tanik(db, m["baslik"], boyut=1)
        return {"baslik": m["baslik"], "bulundu": True, "osmanli": next((x["osmanli"] for x in ks if x["osmanli"]), None),
                "koken": next((x["koken"] for x in ks if x["koken"]), None),
                "koken_ayrinti": next((x["koken_ayrinti"] for x in ks if x["koken_ayrinti"]), None),
                "donem": sorted({d for x in ks for d in x["donem"]}), "anlamlar": anlamlar[:5],
                "tanik_sayisi": tanik.get("genel_toplam", 0), "tanik_ornek": (tanik["satirlar"][:1] or [None])[0]}
    a, b = ozet(k1), ozet(k2)
    ortak = []
    if a["bulundu"] and b["bulundu"]:
        e1 = {normal(x["baslik"]) for x in ilgili_kelimeler(db, a["baslik"], "eş anlamlı", {})}
        e2 = {normal(x["baslik"]) for x in ilgili_kelimeler(db, b["baslik"], "eş anlamlı", {})}
        ortak = sorted(e1 & e2)[:12]
        a["digerinde"] = any(normal(b["baslik"]) in normal(t) for t in a["anlamlar"])
        b["digerinde"] = any(normal(a["baslik"]) in normal(t) for t in b["anlamlar"])
    return {"a": a, "b": b, "ortak": ortak}


def _ozet(y):
    """Şablonla kurulan, sayılara dayalı kısa özet (metin üretimi değil)."""
    kok_adi = {"Ar": "Arapça", "Fa": "Farsça", "T": "Türkçe", "Bt": "Batı dillerinden geçmiş"}
    for b in y["bolumler"]:
        v, t = b["veri"], b["tip"]
        if t == "madde":
            b0 = next((x for x in v["bulunan"] if not x["ingilizce"]), v["bulunan"][0])
            return f"{b0['baslik']}: {b0['anlamlar'][0]['metin']}"
        if t == "yazilis":
            return f"“{v['yazilan']}” Arap harfleriyle {v['osmanli']} yazılır."
        if t == "mazmun":
            return v[0]["aciklama"]
        if t == "eser":
            e = v[0]
            yazarlar = list(dict.fromkeys(x["yazar"] for x in v if x["yazar"]))
            kunye = ", ".join(x for x in (e["tur"], e["yil"]) if x)
            if len(yazarlar) > 1:
                return f"“{e['ad']}” adlı eserin yazarı: {yazarlar[0]}. Aynı adı kullanan başka yazarlar: {', '.join(yazarlar[1:5])}."
            return f"“{e['ad']}”" + (f" ({kunye})" if kunye else "") + f" adlı eserin yazarı: {yazarlar[0]}." if yazarlar else e["notu"]
        if t in ("kelimeler", "kafiye") and isinstance(v, list) and v:
            say = {}
            for x in v:
                if x.get("koken"):
                    say[x["koken"]] = say.get(x["koken"], 0) + 1
            kisa = {"Ar": "Arapça", "Fa": "Farsça", "T": "Türkçe", "Bt": "Batı dilleri"}
            dag = ", ".join(f"{kisa[k]} {n}" for k, n in sorted(say.items(), key=lambda s: -s[1]) if k in kisa)
            return f"{len(v)} kayıt bulundu." + (f" Köken dağılımı: {dag}." if dag else "")
        if t == "karsilik":
            n = len(v["oneriler"])
            tam = sum(1 for o in v["oneriler"] if o["guven"] == "tam karşılık")
            return f"{n} Osmanlıca karşılık önerisi; {tam} tanesi tam karşılık." if n else "Osmanlıca karşılık bulunamadı."
        if t == "cozumleme":
            return (f"{v['toplam']} kelimeden {v['bulunan']} tanesi sözlükte bulundu"
                    + (f", {v['kalip']} kalıp/tamlama bütün olarak tanındı" if v["kalip"] else "") + ".")
        if t in ("tanik_tema", "tanik_anlam") and v:
            yazar = len({s["yazar"] for s in v})
            return f"{len(v)} satır, {yazar} farklı yazardan."
        if t == "tanik":
            return f"{v['toplam']} beyit / satır bulundu."
        if t == "koken":
            k = v.get("koken")
            return f"“{v['baslik']}” {kok_adi.get(k, 'kökeni belirsiz')}{' kökenli' if k in ('Ar', 'Fa', 'T') else ''}" + (f"; Osmanlıca yazılışı {v['osmanli']}." if v.get("osmanli") else ".")
        if t == "karsilastir":
            return f"İki kelimenin {len(v['ortak'])} ortak eş anlamlısı var." if v["ortak"] else "İki kelimenin tanımları ve kaynakları yan yana."
        if t == "yazarlar":
            return f"{len(v)} yazar."
        if t == "beyitler":
            if v["toplam"] and v.get("yakin"):
                return "Söz birebir geçmiyor; kelimeleri ve yazılışı en yakın beyitler gösteriliyor."
            return (f"{v['toplam']} beyit / cümle bulundu." if v["yol"] == "metin" else "Birebir geçen dize yok; anlamca yakın dizeler gösteriliyor.") if v["toplam"] else "Derlemde bulunamadı."
        if t == "dize_arastir":
            return "Bu dize Bengü'nün yerel derleminde yok; Rehber açık kaynaklarda ve (ayarlıysa) internette arıyor."
        if t == "yazar":
            return f"{v.get('gorunen') or v['ad']} ({v['yasam']}): {len(v['eserler'])} önemli eser, derlemde {v.get('satir_sayisi', 0)} satır."
        if t == "kelimeler" and not v:
            return "Kayıtlı ilişki bulunamadı."
    return ""


def _soru_onerileri(db, y):
    """Sonraki adım için Rehber'in anlayacağı hazır sorular."""
    k, n = y.get("kavram") or "", y["niyet"]
    if n in ("yazar", "eser") and any(b["tip"] == "yazar" for b in y["bolumler"]):
        ad = next(b["baslik"] for b in y["bolumler"] if b["tip"] == "yazar")
        return [f"{ad} aşk geçen beyitleri", f"{ad} ölüm ile ilgili şiirleri"]
    if y.get("kapsam") != "hepsi" or not k or " " in k or n in ("cozumle", "karsilastir", "yazarlar") or arap_mi(k):
        return []
    sablon = {"karsilik": f"{k} kelimesinin Osmanlıcası", "tanik": f"{k} geçen beyitler", "kavram": f"{k} anlamına gelen kelimeler",
              "koken": f"{k} kelimesinin kökeni", "es": f"{k} kelimesinin eş anlamlısı", "zit": f"{k} kelimesinin zıt anlamlısı",
              "atasozu": f"{k} ile ilgili atasözleri", "kafiye": f"{k} ile kafiyeli kelimeler"}
    sira = {"karsilik": ["kavram", "tanik", "koken", "atasozu"], "anlam": ["tanik", "koken", "es", "kafiye"],
            "kavram": ["karsilik", "tanik", "atasozu", "zit"], "tanik": ["karsilik", "kavram", "koken", "atasozu"],
            "koken": ["karsilik", "tanik", "es"], "ilgili": ["karsilik", "tanik", "koken"], "kafiye": ["tanik", "karsilik"]}.get(n, [])
    return [sablon[s] for s in sira][:4]


def _eski_niyetler(db, yanit):
    niyet, kavram, sz, c = yanit["niyet"], yanit["kavram"], yanit["suzgec"], yanit
    if niyet == "karsilik":
        r = ceviri.turkceden_osmanlicaya(db, kavram, koken=sz.get("koken") if sz.get("koken") in ("Ar", "Fa") else None)
        oneriler = [o for o in r["oneriler"] if not sz.get("koken") or o["koken"] == sz["koken"]]
        yanit["bolumler"].append({"tip": "karsilik", "baslik": f"“{kavram}” için Osmanlıca karşılıklar", "veri": {**r, "oneriler": oneriler}})
        if len(oneriler) < 6:  # azsa anlamca yakın Osmanlıca kelimelerle tamamla
            ek = karma_kayit(db, kavram, {**sz, "koken": sz.get("koken") or None, "osm": True}, n=10)
            gorulen = {normal(b) for o in oneriler for b in o["basliklar"]}
            ek = [e for e in ek if normal(e["baslik"]) not in gorulen and (e["koken"] in ("Ar", "Fa") or e["dil"] == "ota")
                  and e["ortusme"] >= 2]  # yalnız tanımı kavramla belirgin örtüşenler: gürültüyü keser
            if ek:
                yanit["bolumler"].append({"tip": "kelimeler", "baslik": "Anlamca yakın başka kelimeler", "veri": ek[:8]})

    elif niyet == "anlam":
        r = ceviri.osmanlicadan_turkceye(db, kavram)
        yanit["bolumler"].append({"tip": "anlam", "baslik": f"“{kavram}” ne demek?", "veri": r})

    elif niyet == "kavram":
        sonuc = []
        if sz.get("koken") in ("Ar", "Fa") and not sz.get("tur"):
            r = ceviri.turkceden_osmanlicaya(db, kavram, sinir=10)
            for o in r["oneriler"]:
                if o["koken"] == sz["koken"]:
                    sonuc.append({"baslik": o["basliklar"][0], "osmanli": o["osmanli"], "koken": o["koken"], "tur": "kelime",
                                  "anlam": o["anlam"], "puan": o["puan"], "yol": o["guven"]})
        ek = karma_kayit(db, kavram, sz, n=25)
        gorulen = {normal(s["baslik"]) for s in sonuc} | {normal(kavram)}
        sonuc += [e for e in ek if normal(e["baslik"]) not in gorulen]
        tur_adi = {"atasözü": "Atasözleri", "deyim": "Deyimler", "tamlama": "Tamlamalar"}.get(sz.get("tur"), "Kelimeler")
        yanit["bolumler"].append({"tip": "kelimeler", "baslik": f"{tur_adi}: “{kavram}”", "veri": sonuc[:25]})

    elif niyet == "tanik":
        # 1) Kelimenin kendisinin geçtiği satırlar (sözlük dizini)
        tek_kelime = kavram and len(kavram.split()) == 1 and not c["konulu"]
        if tek_kelime:
            r = arama.tanik(db, kavram, yazar=sz.get("yazar", ""), donem=sz.get("donem", ""), gelenek=sz.get("gelenek", ""))
            if r["satirlar"]:
                yanit["bolumler"].append({"tip": "tanik", "baslik": f"“{kavram}” geçen satırlar", "veri": r})
        # 2) Tema: kavram + Osmanlıca eş anlamlıları geçen satırlar (ayrılık → hicr, cüdâyî …)
        if kavram and (c["konulu"] or not yanit["bolumler"]):
            satirlar, say = karma_tanik(db, kavram, sz)
            if satirlar:
                yanit["bolumler"].append({"tip": "tanik_tema", "baslik": "Tema kelimeleri: " + ", ".join(f"{k} ({n})" for k, n in say.items()),
                                          "veri": satirlar})
        # 3) Konusu / anlamı yakın satırlar (anlamsal; eski metinlerde daha zayıf, en sonda)
        bulunan = sum(len(b["veri"]["satirlar"]) if b["tip"] == "tanik" else len(b["veri"]) for b in yanit["bolumler"])
        if anlam.hazir() and kavram and bulunan < 10:
            aday = _aday_satirlar(db, sz)
            try:
                satirlar = _satir_ozet(db, anlam.benzer(genislet(db, kavram) if tek_kelime else kavram, "satir", 15, aday))
            except Exception:
                logging.getLogger("bengu").exception("Anlamsal arama hatası")
                satirlar = []
            if satirlar:
                yanit["bolumler"].append({"tip": "tanik_anlam", "baslik": f"“{kavram}” temasına yakın satırlar", "veri": satirlar})
        elif not kavram and sz.get("yazar"):
            yz = arama.yazar(db, sz["yazar"])
            if yz:
                yz["metinler"] = yz["metinler"][:12]
                yanit["bolumler"].append({"tip": "yazar", "baslik": yz.get("gorunen") or yz["ad"], "veri": yz})
    return yanit


# ---------------- Yapay zekâyla soru yorumlama (kural tabanlı çözümleyici anlayamadığında) ----------------
YORUM_SISTEM = (
    "Sen Bengü adlı Türkçe / Osmanlıca sözlük uygulamasının Rehber'isin. Kullanıcının serbest yazdığı soruyu, uygulamanın "
    "kesin olarak anladığı soru kalıplarından birine çevireceksin. Uygulama bu kalıplarla yalnız kendi sözlüğünde ve kaynaklı "
    "metinlerde arama yapar; senin yazdığın soru kullanıcıya bilgi diye gösterilmez, yalnız arama için kullanılır.\n"
    "Kalıplar:\n"
    "- <kavram> anlamına gelen kelimeler | <kavram> anlamında Arapça / Farsça / Osmanlıca kelimeler\n"
    "- <kelime>'nin Osmanlıcası | <kelime> ne demek | <kelime> kelimesinin kökeni\n"
    "- <kelime> kelimesinin eş anlamlısı | <kelime> kelimesinin zıt anlamlısı | <k1> ile <k2> arasındaki fark\n"
    "- <konu> ile ilgili atasözleri | <konu> hakkında deyimler | <konu> için uzun / kısa bir atasözü\n"
    "- <şair> <kelime> geçen beyitler | Divan / Halk / Tekke şiirinde <tema> temalı beyitler | Orhun yazıtlarında <kelime>\n"
    "- <şair> kimdir | Tanzimat / Servet-i Fünûn / Cumhuriyet yazarları | <konu> anlatan halk ozanı\n"
    "- <ek> ile biten Farsça kelimeler | <kelime> ile kafiyeli kelimeler | <edebî sanat> sanatı nedir\n"
    "- çözümle: <metin> | aklımda bir beyit var: <hatırlanan parça>\n"
    "- Şair ipucuyla bir dize: <Şair Adı>: <dize>\n"
    "Kurallar: (1) Kullanıcının asıl niyetini bul; yazım ve Türkçe karakter hatalarını düzelt (kacip → kaçıp). "
    "(2) Kullanıcının kastettiği kelimeyi, şairi, eseri ya da kavramı kendi bilginle tahmin edebilirsin (ör. 'yalnızların "
    "annesi diyen şiir' → 'Necip Fazıl Kısakürek: Kaldırımlar, çilekeş yalnızların annesi'), ama emin değilsen tahmin etme. "
    "(3) En çok iki soru yaz; en iyisi önce. (4) Kullanıcının sorusu zaten bir kalıba uyuyorsa onu iyileştir ya da boş liste ver. "
    "Yalnız şu JSON nesnesini döndür, başka hiçbir metin yazma:\n"
    '{"sorular":["…"],"aciklama":"soruyu nasıl anladığını bir kısa cümleyle"}'
)


def yorumla(db, soru):
    """Kural tabanlı çözümleyicinin zayıf kaldığı serbest soruyu yapay zekâyla Rehber'in anladığı kalıplara çevirir.
    Yapay zekâ yanıt metni üretmez, yalnız arama sorusu önerir; sonuçlar yine sözlükten ve kaynaklı metinlerden gelir.
    {sorular: [{soru, niyet}], aciklama, saglayici} ya da {hata}."""
    from . import arastirma, yapay
    soru = re.sub(r"\s+", " ", soru or "").strip()[:300]
    if len(soru) < 3:
        return {"hata": "Soru çok kısa."}
    anahtar = "yorum:" + normal(soru)
    eski = arastirma.onbellek_oku(anahtar)
    if eski:
        return dict(eski, onbellekten=True)
    if not yapay.hazir():
        return {"hata": "Yapay zekâ ayarlanmamış."}
    y = yapay.sohbet(YORUM_SISTEM, f"Kullanıcının sorusu: {soru}", azami=600)
    if y.get("hata"):
        return {"hata": y["hata"]}
    ham = arastirma._json_ayikla(y["metin"]) or {}
    out, gorulen = [], {normal(soru)}
    for s in (ham.get("sorular") or [])[:3]:
        s = re.sub(r"\s+", " ", str(s or "")).strip().strip('"“”')[:200]
        if not s or normal(s) in gorulen:
            continue
        gorulen.add(normal(s))
        c = cozumle(db, s)
        if c["niyet"] == "ara" and not c["kavram"]:
            continue  # Rehber'in de anlamadığı öneri işe yaramaz
        out.append({"soru": s, "niyet": c["niyet"]})
    sonuc = {"sorular": out[:2], "aciklama": str(ham.get("aciklama") or "").strip()[:200], "saglayici": y["saglayici"]}
    if out:
        arastirma.onbellek_yaz(anahtar, sonuc)
    return sonuc
