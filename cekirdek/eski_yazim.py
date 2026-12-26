"""Bengü — eski, yöresel ve ezgi içinde kalmış kelime biçimlerinin sözlük karşılığı.

Çözümleyici (cozumleme.py) bir kelimeyi bugünkü yazılışı ve ekleriyle bulamazsa buraya sorar. Üç kaynak vardır:
  1. Elle yazılmış kısa liste: soru eki, ek-fiil, edat ve zamirler (mı, isen, şol, andağ, neyleyim …); ninni ve türkü
     nakaratları (ninna, yalelel …) sözlük anlamı olmadığı belirtilerek işaretlenir.
  2. Ek zinciri: eski Anadolu, Çağatay ve ağız ekleri düzenli bir sırayla tanınır (canıng → can, kılğay → kılmak,
     severem → sevmek, gidiyom → gitmek, ellerinde → el). Kök sözlükte olmalıdır.
  3. Ses değişmeleri: g/k, d/t, b/v, h/k, e/i, ng/n … (gız → kız, tağ → dağ, çoh → çok, virür → vermek, bolmaz → olmaz).
Hiçbiri tutmazsa sonuç boştur; tahmin üretilmez. Bulunan her karşılık "eski ya da yöresel biçim" olarak gösterilir.
"""
import re

from .normal import kucuk, normal

# biçim: (bugünkü karşılık, açıklama)
SOZLER = {}


def _ekle(karsilik, aciklama, *bicimler):
    for b in bicimler:
        SOZLER[b] = (karsilik, aciklama)


_ekle("mi", "soru eki", *"mı mi mu mü mıdır midir mudur müdür mıdur midür mısın misin musun müsün mısan misen mıyım miyim muyum müyüm "
      "mıyam miyem mıyız miyiz mıydı miydi muydu müydü mola".split())
_ekle("ise", "ek-fiilin şart biçimi", *"isen isem isek iseler isenüz iseniz".split())
_ekle("idi", "ek-fiilin geçmiş zamanı", *"idi idim idin idik idiler idüm idün idük ıdı irdi erdi irdim erdim erdiler".split())
_ekle("imiş", "ek-fiilin öğrenilen geçmiş zamanı", *"imiş imişsen imişsin imişem imişler ermiş irmiş".split())
_ekle("değil", "olumsuzluk sözü", *"degil degül değül dögül tügül emes ermes degilem değilem değilim değilsin degilsin".split())
_ekle("şu, o", "eski işaret sıfatı", *"şol şul oşal oşol uşol uş".split())
_ekle("çünkü; gibi; -ince", "Farsçadan alınma bağlaç ve edat", *"çü çün çünkim çünki".split())
_ekle("öyle, onun gibi", "Çağatay Türkçesi", *"andağ andak andaġ andag andaḳ".split())
_ekle("böyle, bunun gibi", "Çağatay Türkçesi", *"mundağ mundak mundag munça".split())
_ekle("nasıl", "eski soru sözü", *"neçük niçük netek niteki".split())
_ekle("gibi", "benzetme edatı", *"bigi kimi yanglığ yanglıg teg dek tek kibi".split()[:5])
_ekle("başka; artık", "eski sıfat ve zarf", *"ayruk ayrık ayruḳ".split())
_ekle("şimdiden, bundan sonra", "eski zarf", *"şimden şindən".split()[:1])
_ekle("der, söyler", "eyitmek (söylemek) fiilinin geniş zamanı", *"eydür eydur eyder eydir aydur".split())
_ekle("dedi, söyledi", "eyitmek (söylemek) fiilinin geçmiş zamanı", *"eyitdi eyitti eyütdi aytdı ayttı".split())
_ekle("söylemek", "Çağatay Türkçesi aytmak fiilinin çekimli biçimi", *"aytıng aytay aytıp aytur aytaylık aytgıl aytayın".split())
_ekle("ne eyleyeyim, ne yapayım", "ne + eylemek", *"neyleyim neyleyem nideyim nideyin nidem neydem netmeli n'ideyim neynim neyneyim n'eyleyim nedem".split())
_ekle("ne yapalım", "ne + etmek", *"nidelim neyleyelim nidelüm".split())
_ekle("ne yapar, ne yapsın", "ne + etmek / eylemek", *"nider neyler neylerse neylesin neyleyüp neylemeli neylersin neyledin neyledi nitsün netsin".split())
_ekle("ne yapıyorsun", "ne + yapmak", *"napıyorsun napıyon napıyorsunuz".split())
_ekle("ne olur, ne olsa", "ne + olmak", *"nola n'ola n’ola nolur n'olur m'olur nolaydı n'olacak n'oldu n'oldı noldu noldun m'oldun nic'olur n'olaydı".split())
_ekle("onun için", "o + için", *"anınçün anunçün anuñçün anıñçün anınçin".split())
_ekle("senin için", "sen + için", *"seninçün senünçün senüñçün seninçin senüñiçün".split())
_ekle("benim için", "ben + için", *"benimçün benümçün benimçin".split())
_ekle("kendisi için", "kendi + için", *"kendisiyçin kendisiyçün kendüçün".split())
_ekle("hakkı için", "yemin sözü: … hakkı için", *"hakkıçün hakkiçün hakkıçin hakçün hakkiçin".split())
_ekle("yoksa", "bağlaç", *"yohsa yohısa yoğısa yogısa".split())
_ekle("nerede, orada", "yer zarfı", *"handa kanda".split())
_ekle("orada", "yer zarfı", *"orda anda ordan orada".split()[:2])
_ekle("oradan", "yer zarfı", "ordan", "andın")
_ekle("ben", "birinci tekil şahıs zamiri (Azerbaycan ve Çağatay sahası)", *"menem mening meninġ menge mendin menlik benem".split())
_ekle("sen", "ikinci tekil şahıs zamiri (Çağatay sahası)", *"sening senge sendin sensen seni".split()[:4])
_ekle("onun, ona, onu", "o zamirinin Çağatay sahasındaki çekimi", *"anıng anga angar olarnı".split())
_ekle("onlar", "çokluk üçüncü şahıs zamirinin çekimi", *"anları anların anlara anlarun anlardan olar olara olarun anlaruñ alar alarnı".split())
_ekle("onunla", "o + ile", *"anunla anınla anuñla anuñıla".split())
_ekle("çok", "Çağatay Türkçesi miktar sözü", *"köb köp".split())
_ekle("dahi, da", "bağlaç", *"takı takıy dagı dakı tağı dahi".split()[:5])
_ekle("bin", "sayı", "ming", "bing", "miñ", "biñ")
_ekle("iki", "sayı", "ikki")
_ekle("sekiz", "sayı", "sekkiz")
_ekle("dört", "sayı", "tört")
_ekle("ayak, içki kadehi", "Çağatay Türkçesi", *"ayağ ayag".split())
_ekle("ey", "seslenme sözü", "iy", "eyâ", "ay")
_ekle("Allah'a hamdolsun", "Arapça şükür sözü", *"elhamdülillah elhamdulillah hamdülillah hamdülillâh elhamdülillâh".split())
_ekle("Allah'tan başka ilah yoktur", "kelime-i tevhidin ilk bölümü", *"lâilâheillallah lailaheillallah lâilâheillallâh".split())
_ekle("vallahi, Allah'a yemin olsun", "yemin sözü", *"vallah billah vallâh billâh bi’llâh bi'llâh billâhi".split())
_ekle("ben Hakk'ım", "Hallâc-ı Mansûr'un ünlü sözü", *"enelhak ene'l-hak enelhakk ene'l-hakk".split())
_ekle("Allah", "Eski Türkçe Tengri: Tanrı", *"tengrim tengri çalabım calabım çalab calab".split())
_ekle("ak, beyaz", "Azerbaycan Türkçesi ve eski yazılış", "ag")
_ekle("bırak", "komak / koymak: bırakmak", "ko", "kogıl", "koğıl")
_ekle("yüz, çehre", "Azerbaycan Türkçesi", "üz", "üzüñ", "üzün")
_ekle("yalan", "Çağatay Türkçesi", "yalğan", "yalgan")
_ekle("üzere, üzerine", "edat", *"üzre üzre uzre".split())
_ekle("ya da", "bağlaç", *"yahut yâhut yahud yâhud".split())
_ekle("iyi, güzel", "Doğu ve Azerbaycan Türkçesi", *"yahşı yahşi yakşı yaḫşı".split())
_ekle("sahibim, Rabbim", "Çağatay Türkçesi ige: sahip", *"igem egem".split())
_ekle("sevgilim", "halk ağzında okşama sözü", *"sevdiceğim sevdicek sevdiceğin".split())
_ekle("Müslüman", "eski yazılış", *"müsülman müselman müsülmân müselmân müselmanlar".split())
_ekle("dolaşma, dönüp dolaşma", "cevelân sözünün şiirdeki biçimi", *"cevlan cevlân cevlâna".split())
_ekle("viran, yıkık", "yöresel söyleyiş", "veyran", "vîrân", "verân")
_ekle("beraber", "yöresel söyleyiş", "barabar")
_ekle("mürüvvet: iyilik, insanlık", "yöresel söyleyiş", "mürvet", "mürvetli")
_ekle("toprak", "eski ve yöresel söyleyiş", "tufrak", "torpak", "topragı")
_ekle("sağlam, güçlü", "muhkem sözünün yöresel söyleyişi", "mehkem")
_ekle("budur, bu odur", "bu + -dır eki", "budur", "budurur", "bular")
_ekle("odur", "o + -dır eki", "oldur", "odur", "odurur")
_ekle("a, ey", "seslenme sözü (a canım)", "a", "e")
_ekle("Farsça tamlama eki", "önceki kelimeyi sonrakine bağlar", "i", "ı")
_ekle("sakin, yavaş; sıcak esen (yel)", "halk ağzı", "ılgıt")
_ekle("selam olsun", "Arapça selamlama", *"esselâm esselam es-selâm".split())
SOZLER.pop("ay", None)  # "ay" kendi maddesidir

NAKARAT = re.compile(r"(?:n[iae]n+[iae]?(?:n?[aeiu]?y?)?|n[ae]nn[ie]\w{0,3}|nin+[ao]\w{0,4}|yal+el\w*|l[eoi]y?l?l?[iyo]?|loy|lo|la+y+|hüde?y|hudey|hüdayda|"
                     r"hel+es+a|tir+na\w*|dıv|oy+|o+[hy]+|a+[hy]+|e+[hy]+|ha{2,}y*|hay+da+h?|vuy|vıy|hoy|peh|heh|ho+p*bah|nari?nay|riray|şına|yessa|"
                     r"dilo+y?|delilo\w*|dılo|livanoy|trala\w*|tral+a\w*)$")

UNLU = "aeıioöuü"
_U, _A = "[ıiuü]", "[ae]"
_IYE = rf"(?:l{_A}r)?(?:{_U}?m|{_U}?ng?|s?{_U}|{_U}?m{_U}z|{_U}?n{_U}z|{_U}?ng{_U}z|{_A}m)?"
_HAL = (rf"(?:[yn]?{_U}|[yn]?{_A}|n?[dt]{_A}n?|n?[dt]{_A}ki|n?{_U}n|y?l{_A}|y?n?[ıi]n{_A}n|n?c{_A}|"  # bugünkü ve ağız
        rf"n[ıi]|n?[gğk]{_A}|n?[dt]{_U}n|n[ıi]ng)?")                                               # Çağatay: -nı -ğa -dın -nıng
_BILDIR = (rf"(?:y?{_U}[mz]|y?{_A}m|s{_U}n(?:{_U}z)?|s{_A}n|[dt]{_U}r(?:l{_A}r)?|y?m{_U}ş(?:{_U}m|{_A}m)?|y?[dt]{_U}[mnk]?|y?s{_A}[mnk]?|y?ken|"
           rf"m{_U}(?:s{_U}n|y{_U}m|d{_U}r)?|{_U}?çün|y?{_U}çün)?")
AD_EKI = re.compile(rf"(?:c{_U}[kğ]|c{_A}[kğ]{_U}?z?)?(?:l{_U}[kğg]?|s{_U}z)?{_IYE}{_HAL}{_BILDIR}$")
_KISI = rf"(?:{_U}m|{_A}m|m|s{_U}n(?:{_U}z)?|s{_A}n|m{_A}n|{_U}z|{_U}k|n|k|n{_U}z|ng|ng{_U}z|l{_A}r)?"
FIIL_EKI = re.compile(
    rf"(?:(?:[dt]{_U}r|t|{_U}?l|{_U}?n|{_U}?ş)(?={_A}|{_U}|m|d|t|s|r|y|g|ğ|$))?(?:y?{_A}?m{_A}|y?{_A}?m{_U}(?=yo)|y?{_A}b{_U}l)?(?:y?{_U}ver|y?{_A}g[öo]r|y?{_A}g{_A}l)?"
    rf"(?:{_A}?{_U}?[rzs]{_KISI}(?:[dt]{_U}[mnk]?|s{_A}[mnk]?|m{_U}ş|ken|m{_U}s{_U}n|m{_U})?|"      # geniş zaman, -mas
    rf"[dt]{_U}{_KISI}|m{_U}ş{_KISI}(?:[dt]{_U}[mnk]?|s{_A}[mnk]?|t{_U}r|[dt]{_U}r)?|"
    rf"y?{_A}c{_A}[kğ]{_IYE}{_HAL}{_BILDIR}|{_U}?yo[rmn]?{_KISI}(?:d{_U}[mnk]?|s{_A})?|m{_A}l{_U}{_KISI}|"
    rf"y?{_A}y?{_U}[mn]|y?{_A}[mk]|y?{_A}l{_U}[mk]?|y?{_A}s{_U}n?|s{_U}n(?:l{_A}r)?|y?{_A}yd{_U}[mnk]?|y?{_A}|"
    rf"s{_A}(?:m|n|k|n{_U}z|l{_A}r|ng|ng{_U}z|n{_A})?|y?{_A}n{_IYE}{_HAL}{_BILDIR}|[dt]{_U}[kğg]{_IYE}{_HAL}{_BILDIR}|[dt]{_U}k[çdt]{_A}|"
    rf"m{_A}[kğ]?{_IYE}{_HAL}{_BILDIR}|y?{_U}nc{_A}|y?{_U}c{_A}[kğ](?:{_A}z)?|y?{_U}[pb](?:{_A}n|{_A}m|s{_A}n)?(?:[dt]{_U}r)?|y?{_A}[pb]|y?{_A}r{_A}k|m{_A}d{_A}n|"
    rf"y?{_U}n(?:{_U}z)?|(?<=m{_A})(?:m|y{_U}z)|(?<=[{UNLU}])[pbk](?:{_A}n)?(?:[dt]{_U}r)?|"
    rf"[gğk]{_U}l|[gğk]{_A}y?(?:m{_A}n|s{_A}n)?|[gğk]{_A}n{_IYE}{_HAL}|{_A}?y(?:m{_A}n)?|{_U}ng(?:{_U}z)?|{_A}?d{_U}r|"  # Çağatay
    rf"{_U}?n[ae]n)?$")
CAGATAY_EKI = re.compile(rf"(?:n[ıi]|[gğk][ae]|[dt][ıiuü]n|n[ıi]ng|ng|[ıiuü]ng)$")  # adlarda: bedelli okuma
KISA_AD = set("el ev iş öz iç üç ay ok at et il uç ön ün ad aş av ot od an un su us on ağ".split())
KISA_FIIL = set("ol et ed al öl iç aç at it in ez öp uç es as ak er ur uy de ye aş ek em".split())
# Bugün başka sesle söylenen eski fiil gövdeleri; kendi yazılışındaki maddeden (bol, bar, kel) önce denenir
ESKI_GOVDE = [("bol", "olmak"), ("bar", "varmak"), ("ber", "vermek"), ("kel", "gelmek"), ("kör", "görmek"), ("ket", "gitmek"),
              ("keç", "geçmek"), ("kir", "girmek"), ("tüş", "düşmek"), ("tur", "durmak"), ("tile", "dilemek"), ("tut", "tutmak"),
              ("yığla", "ağlamak"), ("yürü", "yürümek"), ("yür", "yürümek"), ("yüri", "yürümek"), ("yörü", "yürümek"), ("ayt", "söylemek"),
              ("eyit", "eyitmek"), ("dile", "dilemek"), ("işit", "işitmek"), ("di", "demek"), ("vir", "vermek"), ("eyle", "eylemek"), ("tın", "dinmek")]
ESKI_GOVDE.sort(key=lambda g: -len(g[0]))
AD_KOK = set("sine yare suna turna dane tane sıla çare hane name lale hale cane kane yayla nene nine ana baba ağa hoca".split())  # sine-m, turna-m
ESKI_AD = re.compile(r"[kh]öng[uüiı]?l")  # köngül, könglüm, höngül: gönül
TURKU_ADI = set("ayşe emine fadime hatice hatçe leyla zeyneb zeynep elif zehra adile naciye nuriye huriye münire necibe refiye naime feride "
                "zübeyde ramize kazibe kâzibe".split())
SAYI = re.compile(r"(on|yirmi|otuz|kırk|elli|altmış|yetmiş|seksen|doksan|yüz|bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz)"
                  r"((?:on|yirmi|otuz|kırk|elli|altmış|yetmiş|seksen|doksan|yüz|bin|bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz)+)(?:nci|ncı|ncu|ncü|inci|ıncı|uncu|üncü)?$")
SAYI_PARCA = re.compile("on|yirmi|otuz|kırk|elli|altmış|yetmiş|seksen|doksan|yüz|bin|bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz")
YUMUSAMA = {"b": "p", "c": "ç", "d": "t", "ğ": "k", "g": "k"}

# Ses değişmeleri: (bulunan, konan, bedel). "^" yalnız kelime başı, "." kelime içi demektir.
DEGISIM = [("^bol", "ol", 1), ("^bar", "var", 1), ("^ber", "ver", 1), ("^g", "k", 1), ("^k", "g", 1), ("^d", "t", 1), ("^t", "d", 1),
           (".h", "k", 1), (".g", "ğ", 1), (".ng", "n", 1), (".ğ", "g", 2), (".d", "t", 1), ("^b", "p", 2), (".b", "v", 2), (".k", "h", 2)]
ILK_UNLU = [("i", "e", 1), ("e", "i", 1), ("ö", "ü", 1), ("ü", "ö", 1), ("o", "u", 1), ("u", "o", 1), ("e", "a", 1), ("a", "e", 2), ("ı", "a", 2)]
SON_UNLU = [("ü", "i", 1), ("u", "ı", 1), ("i", "ü", 1), ("ı", "u", 1), ("i", "ı", 1), ("ı", "i", 1), ("u", "ü", 1), ("e", "a", 1), ("a", "e", 1)]


def _degistir(k):
    """Bir kelimenin tek adımlı ses değişmeleri: {yeni biçim: bedel}"""
    out = {}

    def koy(y, b):
        if y != k and len(y) >= 2 and b < out.get(y, 99):
            out[y] = b
    for eski, yeni, bedel in DEGISIM:
        if eski[0] == "^":
            if k.startswith(eski[1:]):
                koy(yeni + k[len(eski) - 1:], bedel)
        else:
            ara = eski.lstrip(".")
            i = k.find(ara, 1)
            while i > 0:
                koy(k[:i] + yeni + k[i + len(ara):], bedel)
                i = k.find(ara, i + 1)
            if ara != eski and k.count(ara, 1) > 1:
                koy(k[0] + k[1:].replace(ara, yeni), bedel)
    yer = [i for i, c in enumerate(k) if c in UNLU]
    if yer:
        i = yer[0]
        for e, y, b in ILK_UNLU:
            if k[i] == e:
                koy(k[:i] + y + k[i + 1:], b)
        for e, y, b in SON_UNLU:
            if any(k[i] == e for i in yer[1:]):
                koy(k[:yer[0] + 1] + k[yer[0] + 1:].replace(e, y), b)
    ikiz = re.sub(r"([bcçdfgğhjklmnprsştvyz])\1", r"\1", k)
    koy(ikiz, 1)
    if k[-1] in "bdcg" and len(k) > 2:
        koy(k[:-1] + {"b": "p", "d": "t", "c": "ç", "g": "ğ"}[k[-1]], 0)
    if len(k) > 4 and re.search(r"l[ıiuü][ğg]$", k):  # atlığ → atlı
        koy(k[:-1], 0.5)
    if k[-1] == "g":
        koy(k[:-1] + "y", 1)
    return out


def _govdeler(kok):
    """Ek almış gövdenin sözlükteki biçimleri ve bedeli: ağac → ağaç, hakk → hak, gönl → gönül"""
    yield kok, 0
    if kok[-1] in YUMUSAMA:
        yield kok[:-1] + YUMUSAMA[kok[-1]], 0
    if len(kok) >= 3 and kok[-1] == kok[-2]:
        yield kok[:-1], .1
    if len(kok) >= 3 and kok[-1] not in UNLU and kok[-2] not in UNLU and kok[-1] != kok[-2]:
        for u in "ıiuü":
            yield kok[:-1] + u + kok[-1], 1


# Ad sanılan ama çekimli fiil olan gövde artıkları: ölmüş-em, bilmez-em, çekem-em
_FIIL_ARTIGI = re.compile(rf"(?:|m{_U}ş|{_A}?{_U}?r|m{_A}z?|y?{_A}m?{_A}?|[dt]{_U}|y?{_U}[pb])$")
_YALIN_AD_EKI = re.compile(rf"(?:l{_A}r)?(?:{_U}?m|{_U}?n|s?{_U}|{_U}?m{_U}z|{_U}?n{_U}z)?(?:n?[dt]{_A}n?|n?{_U}n|n?{_A}|n?{_U})?(?:[dt]{_U}r)?$")


class Cozucu:
    """Bir veritabanı için ek ve ses çözümü. kayit(n, ozel) → kayıt ; fiil(govde) → (kayıt, mastar)"""

    def __init__(self, kayit, fiil):
        self.kayit, self.fiil = kayit, fiil

    def _ad(self, k, ozel=False):
        """En uzun ad kökü: (bedel, uzunluk, kayıt, biçim)"""
        for n in range(len(k), 1, -1):
            kok, ek = k[:n], k[n:]
            if n < 3 and (kok not in KISA_AD or not re.match(rf"l{_A}r|{_U}[mn]|s?{_U}n|[dt]{_A}|{_A}$|[dt]{_U}r$", ek)) or not AD_EKI.match(k, n):
                continue
            for g, bedel in _govdeler(kok):
                r = self.kayit(g, ozel) if not ozel or len(g) >= 4 else None
                if r:
                    return bedel + (.4 if CAGATAY_EKI.search(ek) else 0), n, r, g
        return None

    def _fiil(self, k):
        for n in range(len(k), 1, -1):
            kok, ek = k[:n], k[n:]
            if n < 3 and kok not in KISA_FIIL or not FIIL_EKI.match(k, n):
                continue
            adaylar = [kok]
            if ek.startswith("yo") and kok[-1] in "ıiuü":  # söylü-yom → söyle-
                adaylar = [kok[:-1] + u for u in "ea"] + adaylar
            for g in adaylar:
                r, mastar = self.fiil(g)
                if r:
                    return 0, n, r, mastar
        return None

    def _ekli(self, k):
        a, f = self._ad(k), self._fiil(k)
        if a and f:
            if f[1] > a[1]:
                return f
            if f[1] == a[1]:
                return a if _YALIN_AD_EKI.match(k, a[1]) or CAGATAY_EKI.match(k, a[1]) else f
            if k[:a[1]] in AD_KOK:
                return a
            return f if _FIIL_ARTIGI.match(k[f[1]:a[1]]) and a[1] < len(k) else a
        return a or f

    def coz(self, yazilan):
        """→ (kayıt ya da None, sözlük biçimi, açıklama ya da None) ; bulunamazsa None"""
        ham = kucuk(yazilan).replace("’", "'").strip("'")
        n = normal(ham)
        for b in (ham, n):
            if b in SOZLER:
                return None, SOZLER[b][0], f"{SOZLER[b][0]} ({SOZLER[b][1]})"
        if NAKARAT.match(n):
            return None, "nakarat sözü", "Ninni ve türkülerde ezgiyi tamamlayan söz; sözlük anlamı yoktur"
        if len(n) < 2:
            return None
        if re.fullmatch(r"[xvıcl]{2,}", n):
            return None, n.upper(), "Romen rakamı"
        if SAYI.match(n):
            return None, " ".join(SAYI_PARCA.findall(n)), "Sayı (bitişik yazılmış)"
        if n[-1] == "m" and n[:-1] in TURKU_ADI:
            return None, n[:-1].capitalize(), "Kadın adı; -m eki okşama bildirir (Ayşem: benim Ayşe'm)"
        if n.endswith(("eddin", "uddin", "üddin", "ullah")) and len(n) > 7:
            return None, yazilan, "Özel ad (…-eddin: dinin …; …-ullah: Allah'ın …)"
        if "'" in ham and len(ham.split("'")[0]) >= 3:  # Ayşe'm, Hakk'dın: kök kesme işaretinden öncedir
            for g, _ in _govdeler(normal(ham.split("'")[0])):
                r = self.kayit(g, True) or self.kayit(g, False)
                if r:
                    return r, g, None
            if yazilan[:1] != kucuk(yazilan[:1]):
                return None, yazilan.replace("’", "'").split("'")[0], "Özel ad (kişi, yer ya da eser adı)"
        if ESKI_AD.match(n) and AD_EKI.match(ESKI_AD.sub("", n, count=1)):
            r = self.kayit("gönül", False)
            if r:
                return r, "gönül", None
        for govde, mastar in ESKI_GOVDE:
            if n.startswith(govde) and n != govde and FIIL_EKI.match(n, len(govde)):
                r = self.kayit(mastar, False)
                if r:
                    return r, mastar, None
        if len(n) >= 7:  # memleket sıfatı: Konyalı-m
            m = re.match(rf"(.{{5,}})l{_U}(?:m|n{_U}n|y{_U}m)?$", n)
            r = m and self.kayit(m.group(1), True)
            if r and r["tur"] == "özel ad":
                return r, m.group(1), None
        # Ses değişmeleri en çok iki adımdır. Puan: değişme bedeli + ek bedeli + açıklanmayan kısmın oranı
        bir = {n: 0, **_degistir(n)}
        aday = dict(bir)
        for b, bedel in bir.items():
            if bedel and len(n) >= 5:
                for y, b2 in _degistir(b).items():
                    if bedel + b2 <= 2 and bedel + b2 < aday.get(y, 99):
                        aday[y] = bedel + b2
        en = None
        for b, bedel in aday.items():
            r = self._ekli(b)
            if not r or bedel and r[1] < 3 or bedel > 1 and r[1] < max(4, len(b) * .75) or len(n) == 3 and bedel > 1:
                continue
            puan = bedel + r[0] + 1.2 * (1 - r[1] / len(b))
            if not en or puan < en[0]:
                en = (puan, r[2], r[3])
        o = self._ad(n, ozel=True) if len(n) >= 5 or n != b else None
        if o and (not en or en[0] > 1.2) and o[1] >= len(n) * .6:
            return o[2], o[3], None
        return (en[1], en[2], None) if en else None
