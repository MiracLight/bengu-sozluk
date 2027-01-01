"""Bengü — Latin harfli Türkçeyi Osmanlı yazısına çevirme ve Arap harfli metni okuma.

Üç basamak, her kelimede hangisinin kullanıldığı söylenir:
  sözlük  kelimenin yazılışı sözlükte kayıtlı (kaynaklar uyuşmazsa ağırlıklı oy)
  ek      kökün yazılışı sözlükte, ekler Osmanlı imlâsının kalıplaşmış yazımıyla (ek tablosu)
  kural   kök sözlükte yok: ses kurallarıyla tahmin edilir (güvenilirliği düşük, arayüzde işaretlenir)
Aynı ek tablosu ters yönde (Arap harfli yazılıştan okunuşa) da kullanılır.
"""
import json
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

from .normal import arap_mi, arap_normal, kucuk, normal

ZWNJ = "\u200c"
UNLU = "aeıioöuü"
KALIN = "aıou"
_UZUN = {"â": "a", "î": "i", "û": "u", "ê": "e", "ô": "o"}

# ---------- Kalıplaşmış kelimeler ----------
# Sık işlev kelimeleri: yazılışları gelenekseldir, ek çözümlemesine bırakılmaz (bana → بكا)
KALIP = dict(x.split(":") for x in """
ve:و ü:و u:و vü:و ile:ایله ki:كه da:ده de:ده mı:می mi:می mu:می mü:می için:ایچون gibi:كبی kadar:قدر ne:نه bu:بو şu:شو o:او ben:بن sen:سن
biz:بز siz:سز onlar:اونلر bunlar:بونلر şunlar:شونلر bir:بر her:هر çok:چوق değil:دكل var:وار yok:یوق daha:دها en:اك sonra:صكره
önce:اوكجه evvel:اول böyle:بویله şöyle:شویله öyle:اویله nasıl:ناصل niçin:نیچون neden:ندن kim:كیم hangi:هانكی şimdi:شیمدی
bugün:بوكون yarın:یارین dün:دون bana:بكا sana:سكا ona:اوكا beni:بنی seni:سنی onu:اونی benim:بنم senin:سنك onun:اونك bizim:بزم
sizin:سزك bize:بزه size:سزه bizi:بزی sizi:سزی onlara:اونلره onları:اونلری onların:اونلرك buna:بوكا bunu:بونی bunun:بونك şunu:شونی şuna:شوكا
şunun:شونك bende:بنده sende:سنده onda:اونده bunda:بونده benden:بندن senden:سندن ondan:اوندن bundan:بوندن şey:شی idi:ایدی imiş:ایمش
ise:ایسه iken:ایكن ey:ای ya:یا hep:هپ hiç:هیچ ama:اما fakat:فقط lakin:لكن çünkü:چونكه eğer:اكر veya:ویا yahut:یاخود hem:هم
ancak:آنجق yalnız:یالكز artık:آرتق bütün:بتون kendi:كندی diye:دیه üzere:اوزره doğru:طوغری karşı:قارشو hayır:خیر evet:اوت
burada:بوراده orada:اوراده nerede:نره‌ده bura:بورا nere:نره üzerine:اوزرینه üzerinde:اوزرنده içinde:ایچنده içine:ایچنه beri:بری
""".split())

# ---------- Ekler ----------
# (ek, kalın yazılışı, ince yazılışı, hangi durumdan, hangi duruma)
# Ek ana biçimle yazılır: A = a/e, I = ı/i/u/ü, D = d/t, C = c/ç, K = k/ğ. Durumlar: A ad, İ iyelikli ad, H hâl ekli ad,
# F fiil kökü, O olumsuz fiil, Z zaman ekli fiil, S sıfat-fiil (ad gibi çekimlenir), B bitti
_T = """
lAr:لر:A:Ç lIK:لق,لك:AÇ:A lI:لی:A:A sIz:سز:A:A CI:جی:A:A CA:جه:AÇH:H DAş:داش:A:A ki:كی:H:A CIK:جق,جك:A:A
Im:م:AÇS:M In:ك:AÇS:M ImIz:مز:AÇS:M InIz:كز:AÇS:M m:م:AS:M n:ك:AS:M mIz:مز:AS:M nIz:كز:AS:M
I:ی:AÇS:İ sI:سی:AS:İ lArI:لری:AS:İ
I:ی:AÇMS:H yI:یی:AS:H nI:نی:İ:H
A:ه:AÇMS:H yA:یه:AS:H nA:نه:İ:H
DA:ده:AÇMS:H nDA:نده:İ:H DAn:دن:AÇMS:H nDAn:ندن:İ:H
In:ك:AÇMS:H nIn:نك:AİS:H
lA:له:AÇMİHS:H ylA:یله:AİS:H
DIr:در:AÇMİHSZ:B yDI:یدی:AİH:B yDIm:یدم:AİH:B DI:دی:AÇMH:B ymIş:یمش:AİH:B mIş:مش:AÇMH:B ysA:یسه:AİH:B sA:سه:AÇMH:B
yIm:یم:AİH:B Im:م:AÇH:B yIz:یز:AİH:B Iz:ز:AÇH:B sIn:سك:AÇMİH:B sInIz:سكز:AÇMİH:B
mAK:مق,مك:FO:S mA:مه:F:S mAyA:مه‌یه:F:H mA:م:F:O
DI:دی:FOZ:T DIm:دم:FOZ:B DIn:دك:FOZ:B DIK:دق,دك:FOZ:B DInIz:دیكز:FOZ:B DIlAr:دیلر:FOZ:B
mIş:مش:FO:Z mIşIm:مشم:FO:B mIşlAr:مشلر:FO:B
Iyor:یور:F:Z yor:یور:F:Z mIyor:میور:F:Z
AcAK:ه‌جق,ه‌جك:F:Y yAcAK:یه‌جق,یه‌جك:FO:Y AcAğI:ه‌جغی,ه‌جكی:F:İ yAcAğI:یه‌جغی,یه‌جكی:FO:İ AcAğIm:ه‌جغم,ه‌جكم:F:B yAcAğIm:یه‌جغم,یه‌جكم:FO:B AcAğIz:ه‌جغز,ه‌جكز:F:B
Ar:ر:F:Z Ir:یر,یر:F:Z r:ر:F:Z mAz:مز:F:Z mAm:مم:F:B mAyIz:مه‌یز:F:B
lArDI:لردی:ZY:B lArmIş:لرمش:ZY:B lArsA:لرسه:ZY:B lArDIr:لردر:ZYÇ:B Im:م:ZY:B sIn:سك:ZY:B Iz:ز:Z:B sInIz:سكز:Z:B lAr:لر:ZYT:B
Ip:وب:F:B yIp:یوب:FO:B ArAK:ه‌رق,ه‌رك:F:B yArAK:یه‌رق,یه‌رك:FO:B IncA:نجه:F:B yIncA:ینجه:FO:B DIKCA:دقجه,دكجه:FO:B mAdAn:مه‌دن:F:B
An:ان,ن:F:S yAn:یان,ین:FO:S DIK:دق,دك:FO:S DIğI:دیغی,دیكی:FO:İ DIğIm:دیغم,دیكم:FO:M DIğIn:دیغك,دیكك:FO:M DIklArI:دقلری,دكلری:FO:İ
sIn:سون:FO:B sInlAr:سونلر:FO:B AlIm:ه‌لم:F:B yAlIm:یه‌لم:FO:B AyIm:ه‌یم:F:B yAyIm:یه‌یم:FO:B In:ك:F:B InIz:یكز:F:B
A:ه:F:B yA:یه:FO:B mAlI:ملی:FO:Z sA:سه:FOZT:T ken:كن:Z:B
Iş:یش:F:S yIş:یش:F:S ImAz:ه‌مز:F:Z AmA:ه‌مه:F:O AmAz:ه‌مز:F:Z yAmAz:یه‌مز:F:Z AbIl:ه‌بیل:F:F yAbIl:یه‌بیل:F:F
"""
_AC = {"A": "[ae]", "I": "[ıiuü]", "D": "[dt]", "C": "[cç]", "K": "[kğg]"}


class _Ek:
    __slots__ = ("ad", "desen", "kalin", "ince", "once", "sonra", "unlu_basi", "tampon")

    def __init__(self, ad, yazi, once, sonra):
        self.ad = ad
        self.desen = re.compile("".join(_AC.get(c, c) for c in ad))
        self.kalin, _, ince = yazi.partition(",")
        self.ince = ince or self.kalin
        self.once, self.sonra = once, sonra
        self.unlu_basi = ad[0] in "AI"
        # y, s, n kaynaştırma ünsüzüyle ya da ünsüzsüz iyelikle (m, n) başlayan ekler ünlüyle biten köke gelir
        self.tampon = ad in {"m", "n", "mIz", "nIz", "sI", "nIn", "r", "yor", "ylA"} or (ad[0] == "y" and ad != "yor")


EKLER = [_Ek(*x.split(":")) for x in _T.split()]
_SONLU = set("AÇMİHSZYTB")  # kelimenin bitebileceği durumlar (F ve O dışındakiler; F: emir)


def _sade(s):
    return "".join(_UZUN.get(c, c) for c in kucuk(s) if c.isalpha() and c not in "ʿʾʼ")


def _kalin_mi(s):
    for c in reversed(s):
        if c in UNLU:
            return c in KALIN
    return True


def _ek_dizileri(ek, durum, onceki, kalin):
    """Ek dizgisinin bütün çözümleri: [[(ek, yazılış)]]; en az ekli olan önce."""
    if not ek:
        return [[]] if durum in _SONLU else []
    out = []
    for e in EKLER:
        if durum not in e.once:
            continue
        m = e.desen.match(ek)
        if not m or not m.end():
            continue
        unluyle = onceki in UNLU
        if (e.unlu_basi and unluyle) or (e.tampon and not unluyle):
            continue
        parca = m.group(0)
        k = _kalin_mi(parca) if any(c in UNLU for c in parca) else kalin
        for kalan in _ek_dizileri(ek[m.end():], e.sonra, parca[-1], k):
            out.append([(e, e.kalin if k else e.ince)] + kalan)
    return sorted(out, key=lambda c: len(c) + _ek_bedeli(c))[:4]


# ---------- Kök yazılışları ----------
_AGIRLIK = {("bengu", "tr"): 6, ("bengu", "ota"): 6, ("kanar", "ota"): 3, ("bengu-ozgun", "ota"): 3, ("trwikt", "tr"): 3, ("trwikt", "ota"): 2.5, ("enwikt-ota", "ota"): 2.5,
            ("enwikt-tr", "tr"): 1.5}
_ALISTIRMA = Path(__file__).resolve().parent.parent / "veri" / "derleme" / "alistirma.json"


@lru_cache(maxsize=1)
def _denetli():
    """Elle denetlenmiş yazılışlar (alıştırma listesi)."""
    try:
        return {normal(b): o for b, o, _ in json.loads(_ALISTIRMA.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return {}


_ADLAR = _ALISTIRMA.with_name("ad_yazilis.json")


@lru_cache(maxsize=1)
def _adlar():
    """Kişi adlarının gelenekteki yazılışı (Mehmet → محمد). Üçüncü alan dayanağıdır: Vikisözlük'ün köken bilgisi, sözlükteki
    başka kayıtlar ("derlem"), Arapça ve Farsça Vikipedi'nin sayfa adları ("vikipedi"), yazılışı bilinen köküyle kurulan ad
    ("köken": Sabriye, sabrî + ye) ya da yalnız genel bilgi ("genel")."""
    try:
        return {normal(a): o for a, o, _ in json.loads(_ADLAR.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return {}


_BIRLIK = str.maketrans({"ک": "ك", "گ": "ك", "ڭ": "ك", "ي": "ی", "ى": "ی"})


@lru_cache(maxsize=1)
def _denetli_ters():
    d = {}
    for b, o in _denetli().items():
        d.setdefault(arap_normal(o), []).append(b)
    return d


def _duzelt(o):
    """Yazılışların harf biçimi bir olsun. Osmanlı matbaasında kef, gef ve nef çoğunlukla aynı harfle (ك) dizilir."""
    o = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", (o or "").strip()).translate(_BIRLIK)
    return re.sub(r"(?<=.)ه(?=ج[كق]$)", "ه" + ZWNJ, o)  # gelecek: كله‌جك (ه sonraki harfe bitişmez)


def yazilis(db, kelime, haric=None):
    """Kelimenin sözlükteki yazılışları, en güvenilirinden başlayarak."""
    n = normal(kelime)
    if not n:
        return []
    oy = Counter()
    if n in _denetli() and haric is None:
        oy[_duzelt(_denetli()[n])] += 8
    # Büyük harfle yazılan ya da başka anlamı olmayan ad: Ali علی (âlî عالی değil), Kadir قادر
    sapka = any(c in _UZUN for c in kucuk(kelime))
    ad = _adlar().get(n) if haric is None and not sapka else None
    if ad and (kelime[:1].isupper() or n == "ali" or not any(kucuk(r[0]) == kucuk(kelime) for r in db.execute(
            "SELECT baslik FROM kayit WHERE norm=? AND tur!='özel ad' AND osmanli IS NOT NULL", (n,)))):
        oy[ad] += 20
    for r in db.execute("SELECT osmanli, kaynak_id, dil, baslik, tur FROM kayit WHERE norm=? AND osmanli IS NOT NULL", (n,)):
        for o in re.split(r"\s*[,،;/]\s*", r[0]):
            o = _duzelt(o)
            if o and arap_mi(o):
                a = _AGIRLIK.get((r[1], r[2]), 1)
                if sapka and kucuk(r[3]) == kucuk(kelime):
                    a += 4  # hâl ≠ hal: düzeltme işareti tutan kayıt
                oy[o] += a - (1.5 if r[4] == "özel ad" else 0)
    return [o for o, _ in oy.most_common()]


_YUMUSAK = {"b": "p", "c": "ç", "d": "t", "ğ": "k", "g": "k"}
_DUSEN = re.compile(r"[^aeıioöuü][^aeıioöuü]$")


def _kok_adaylari(g):
    """Ekten önceki gövdenin sözlük biçimleri: kitab → kitap, çocuğ → çocuk, oğl → oğul, hakk → hak."""
    out = [g]
    if g[-1] in _YUMUSAK:
        out.append(g[:-1] + _YUMUSAK[g[-1]])
    if len(g) >= 3 and _DUSEN.search(g):
        if g[-1] == g[-2]:
            out.append(g[:-1])
        dar = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}
        son = next((c for c in reversed(g) if c in UNLU), "i")
        for u in dict.fromkeys((dar[son], "i")):
            out.append(g[:-1] + u + g[-1])
            if g[-1] in _YUMUSAK:
                out.append(g[:-1] + u + _YUMUSAK[g[-1]])
    return out


def _yumusat(osm, govde, kok, ek):
    """Ünlüyle başlayan ek gelince kökün son harfi: çocuk/چوجوق → چوجوغ-, git/كیت → كید-, ağaç/آغاچ → آغاج-."""
    if govde == kok or not osm:
        return osm
    son = {("ğ", "ق"): "غ", ("g", "ق"): "غ", ("d", "ت"): "د", ("d", "ط"): "د", ("c", "چ"): "ج", ("b", "پ"): "ب"}.get((govde[-1], osm[-1]))
    return osm[:-1] + son if son else osm


def _bitistir(kok, ekler, latin):
    """Kök ve ekleri yazar; kelime sonundaki a/e sesini gösteren ه sonraki harfe bitişmez (كیجه‌لر)."""
    out = kok
    son = latin[-1:]
    iyelik = False
    for e, yazi in ekler:
        # Üçüncü kişi iyeliğinin ی'si hâl ekinden önce yazılmaz (evi اوی, evinde اونده); çoğulda yalnız bulunma ve
        # ayrılma hâlinde düşer (evlerini اولرینی, evlerinde اولرنده)
        if iyelik and out.endswith("ی") and (e.ad in ("nDA", "nDAn") or (iyelik != "lArI" and e.ad in ("nI", "nA", "nIn"))):
            out = out[:-1]
        if out.endswith("ه") and son in "ae":
            out += ZWNJ
        out += yazi
        son = e.ad[-1].lower() if e.ad[-1] in "AI" else ""
        iyelik = e.ad if e.sonra == "İ" else False
    return out


# ---------- Ses kuralları (sözlükte olmayan kökler) ----------
_UNSUZ = {"b": "ب", "c": "ج", "ç": "چ", "d": "د", "f": "ف", "h": "ه", "j": "ژ", "l": "ل", "m": "م", "n": "ن", "p": "پ", "r": "ر",
          "s": "س", "ş": "ش", "t": "ت", "v": "و", "y": "ی", "z": "ز", "q": "ق", "w": "و", "x": "كس", "ñ": "ك", "ŋ": "ك"}


def kurala_gore(kelime):
    """Sözlükte bulunmayan Türkçe kelimenin ses kurallarıyla yazılışı (tahmin)."""
    k = "".join(c for c in kucuk(kelime) if c.isalpha() and c not in "ʿʾʼ")
    m = re.search(r"(?<=..)(?:m[ae]k|l[ae]r)$|(?<=...)(?:l[ıiuü]k|l[ıiuü]|[cç][ıiuü]|s[ıiuü]z)$", k)
    if m and any(c in UNLU or c in _UZUN for c in k[:m.start()]):  # sondaki yapım / çekim eki kalıplaşmış yazımıyla
        e = {"m": "مق,مك", "s": "سز", "c": "جی", "ç": "جی"}.get(m.group(0)[0]) or \
            {"r": "لر", "k": "لق,لك"}.get(m.group(0)[-1], "لی")
        kalin, _, ince = e.partition(",")
        govde = kurala_gore(k[:m.start()])
        if e == "مق,مك" and k[m.start() - 1] in "ae":
            govde = govde[:-1] if govde.endswith("ه") else govde  # karışla-mak: قارشلامق, bekle-mek: بكلمك
            govde += "ا" if k[m.start() - 1] == "a" else ""
        return govde + (kalin if _kalin_mi(m.group(0)) or not ince else ince)
    out = []
    for i, c in enumerate(k):
        son, bas = i == len(k) - 1, i == 0
        if c in _UZUN:
            out.append({"â": "آ" if bas else "ا", "î": "ای" if bas else "ی", "û": "او" if bas else "و", "ê": "ا" if bas else "", "ô": "او" if bas else "و"}[c])
        elif c == "a":
            out.append("آ" if bas else "ه" if son else "ا")
        elif c == "e":
            out.append("ا" if bas else "ه" if son else "")
        elif c in "ıi":
            ilk_hece = not any(x in UNLU or x in _UZUN for x in k[:i])
            acik = i + 2 < len(k) and k[i + 2] in UNLU or i + 1 == len(k) - 1
            out.append("ای" if bas else "ی" if son or (ilk_hece and acik) else "")
        elif c in "oöuü":
            ilk_hece = not any(x in UNLU or x in _UZUN for x in k[:i])
            out.append("او" if bas else "و" if c in "oö" or ilk_hece or son else "")
        elif c in "kgğ":
            kalin = _kalin_mi(k[:i + 2]) if i + 1 < len(k) else _kalin_mi(k)
            if i + 1 < len(k) and k[i + 1] in UNLU:
                kalin = k[i + 1] in KALIN
            out.append(("ق" if c == "k" else "غ") if kalin else "ك")
        elif c == "s":
            out.append("ص" if i + 1 < len(k) and k[i + 1] in KALIN else "س")
        elif c == "t":
            out.append("ط" if bas and i + 1 < len(k) and k[i + 1] in KALIN else "ت")
        elif c == "d":
            out.append("ط" if bas and i + 1 < len(k) and k[i + 1] in KALIN else "د")
        else:
            out.append(_UNSUZ.get(c, ""))
    return "".join(out)


# ---------- Latin → Osmanlı ----------
_KELIME = re.compile(r"[^\W\d_]+(?:['’‘ʼ\-‐‑–][^\W\d_]+)*", re.UNICODE)
_NOKTA = str.maketrans({",": "،", ";": "؛", "?": "؟"})
_RAKAM = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
_RAKAM_TERS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


_IKINCI_KISI = {"n", "In", "nIz", "InIz", "sIn", "sInIz", "DIn", "DInIz"}


def _ek_bedeli(ekler):
    """İkinci kişi ekleri daha seyrektir: yılında = yıl-ı-nda (yıl-ın-da değil), akan = ak-an (aka-n değil)."""
    return 1.6 * sum(e.ad in _IKINCI_KISI for e, _ in ekler)


def _ekli(db, k, haric=None):
    """Kök + ek çözümü: (yazılış, kök, [ekler]) ya da None. Kök ne kadar uzunsa o kadar güvenilirdir."""
    en = None
    for i in range(len(k) - 1, 0, -1):
        govde, ek = k[:i], k[i:]
        if not any(c in UNLU for c in govde) or (en and i < len(en[3]) - 2):
            continue
        kokler = _kok_adaylari(govde)
        if ek.startswith("yor") and govde[-1] in "ıiuü":  # söylü-yor, bekli-yor: a/e daralması
            kokler.append(govde[:-1] + ("a" if govde[-1] in KALIN else "e"))
        for kok in kokler:
            if kok != govde and ek[0] not in UNLU and not ek.startswith("yor"):
                continue  # yumuşama ve ünlü düşmesi yalnız ünlüyle başlayan ekten önce
            for durum, aranan in (("A", kok), ("F", kok + ("mak" if _kalin_mi(kok) else "mek"))):
                if len(kok) < 2 and durum == "A" and kok != "o":
                    continue
                cozum = _ek_dizileri(ek, durum, govde[-1], _kalin_mi(govde))
                if not cozum:
                    continue
                y = yazilis(db, aranan)
                y = [x for x in y if x != haric]
                if not y:
                    continue
                osm = y[0]
                if durum == "F":
                    if osm[-2:] not in ("مق", "مك"):
                        continue
                    osm = osm[:-2].rstrip(ZWNJ)
                daralma = ek.startswith("yor") and kok != govde
                osm = osm[:-1] if daralma and osm.endswith("ه") else _yumusat(osm, govde, kok, ek)
                puan = (1.5 * daralma + (0 if _siklik(db, normal(aranan), 1) else 1.2) + len(cozum[0]) + _ek_bedeli(cozum[0]) + (0.5 if durum == "F" else 0) + (0.4 if kok != govde else 0) - 0.9 * len(govde))
                if en is None or puan < en[4]:
                    en = (_bitistir(osm, cozum[0], govde), aranan, [e.ad for e, _ in cozum[0]], govde, puan)
    return en[:3] if en else None


def kelime_cevir(db, ham):
    """Bir kelimenin Osmanlı yazısı: {yazilan, osmanli, yol, kok, ekler, diger}."""
    k = _sade(ham)
    if k in KALIP:
        return {"yazilan": ham, "osmanli": KALIP[k], "yol": "sözlük", "kok": k, "ekler": [], "diger": []}
    y = yazilis(db, ham)
    if y:
        return {"yazilan": ham, "osmanli": y[0], "yol": "sözlük", "kok": normal(ham), "ekler": [], "diger": y[1:3]}
    # Tamlama: gül-i handân → گل خندان (izafet i'si çoğunlukla yazılmaz; ünlüden sonra ی ya da ء)
    if re.search(r"[-‐‑–]", ham):
        parca = [p for p in re.split(r"[-‐‑–]", ham) if p]
        if len(parca) == 2 and _sade(parca[1]) in ("i", "ı", "u", "ü", "yi", "yı"):
            r = kelime_cevir(db, parca[0])
            ek = "ی" if _sade(parca[1]).startswith("y") else ""
            return {**r, "yazilan": ham, "osmanli": r["osmanli"] + ek, "ekler": ["izafet"]}
    # Özel ad + kesme: İstanbul'da → استانبولده
    # -man/-men ile türemiş ad (öğretmen, yönetmen): "öğretme-n" diye çekim ekine bölünmesin
    if k.endswith(("man", "men")) and len(k) > 5 and _madde_mi(db, k):
        fiil = yazilis(db, k[:-3] + ("mak" if k.endswith("man") else "mek"))
        if fiil and fiil[0][-2:] in ("مق", "مك"):
            return {"yazilan": ham, "osmanli": fiil[0][:-2].rstrip(ZWNJ) + "من", "yol": "ek", "kok": k[:-1] + "k", "ekler": ["man"], "diger": []}
        return {"yazilan": ham, "osmanli": kurala_gore(ham), "yol": "kural", "kok": k, "ekler": [], "diger": []}
    e = _ekli(db, k)
    if e:
        return {"yazilan": ham, "osmanli": e[0], "yol": "ek", "kok": e[1], "ekler": e[2], "diger": []}
    # Kök bilinmiyor: ekler yine de tanınabiliyorsa kalıplaşmış yazımıyla, kök kurala göre
    for i in range(3, len(k)):
        if not any(c in UNLU for c in k[:i]) or len(k) - i < 2:
            continue
        for durum in "AF":
            c = [x for x in _ek_dizileri(k[i:], durum, k[i - 1], _kalin_mi(k[:i])) if x]
            if c and _madde_mi(db, k[:i] + ("" if durum == "A" else "mak" if _kalin_mi(k[:i]) else "mek")):
                return {"yazilan": ham, "osmanli": _bitistir(kurala_gore(k[:i]), c[0], k[:i]), "yol": "kural", "kok": k[:i],
                        "ekler": [x.ad for x, _ in c[0]], "diger": []}
    return {"yazilan": ham, "osmanli": kurala_gore(ham), "yol": "kural", "kok": k, "ekler": [], "diger": []}


def _madde_mi(db, n):
    return db.execute("SELECT 1 FROM kayit WHERE norm=? LIMIT 1", (n,)).fetchone() is not None


EN_COK_KELIME = 200


def yaz(db, metin):
    """Latin harfli metni Osmanlı yazısına çevirir: {satirlar: [[{…kelime} | {"ara": …}]], osmanli, ozet}."""
    metin = (metin or "")[:4000]
    satirlar, say, n = [], Counter(), 0
    for satir in metin.split("\n"):
        out, son = [], 0
        for m in _KELIME.finditer(satir):
            if n >= EN_COK_KELIME:
                break
            n += 1
            if m.start() > son:
                out.append({"ara": satir[son:m.start()].translate(_NOKTA).translate(_RAKAM)})
            r = kelime_cevir(db, m.group(0))
            say[r["yol"]] += 1
            out.append(r)
            son = m.end()
        if son < len(satir) and n < EN_COK_KELIME:
            out.append({"ara": satir[son:].translate(_NOKTA).translate(_RAKAM)})
        satirlar.append(out)
    osm = "\n".join("".join(x.get("ara", x.get("osmanli", "")) for x in s) for s in satirlar)
    return {"satirlar": satirlar, "osmanli": osm, "ozet": dict(say), "kelime": n, "kesildi": n >= EN_COK_KELIME}


# ---------- Osmanlı → Latin (okuma) ----------
def _arap_ekleri():
    """Ek yazılışı (karşılaştırma biçimi) → ekler."""
    d = {}
    for e in EKLER:
        for y in {e.kalin, e.ince}:
            d.setdefault(arap_normal(y), []).append([e])
    for i in (e for e in EKLER if e.sonra == "İ"):  # iyelik + hâl: ی düşer (kitaplarında: كتابلرنده)
        for h in (e for e in EKLER if e.ad in ("nI", "nA", "nIn", "nDA", "nDAn")):
            for y in {i.kalin, i.ince}:
                d.setdefault(arap_normal(y)[:-1] + arap_normal(h.kalin), []).append([i, h])
    return d


_AR_EK = _arap_ekleri()
_AR_EN_UZUN = max(len(x) for x in _AR_EK)


def _uyumlu(ek, govde):
    """Ekin ana biçimini gövdenin son ünlüsüne ve ünsüzüne göre okur: lArI + kitap → ları."""
    out = ""
    for c in ek:
        son = next((x for x in reversed(govde + out) if x in UNLU), "e")
        if c == "A":
            out += "a" if son in KALIN else "e"
        elif c == "I":
            out += {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}[son]
        elif c in "DC":
            sert = (govde + out)[-1:] in "fstkçşhp"
            out += {"D": "t" if sert else "d", "C": "ç" if sert else "c"}[c]
        elif c == "K":
            out += "k"
        else:
            out += c
    return out


def _cekimde(db, k):
    return db.execute("SELECT 1 FROM cekim WHERE norm=? LIMIT 1", (k,)).fetchone() is not None


def _okunus_kur(db, kok, ekler, fiil, t_yumusak=True):
    """Kök ve ekleri okunuşa çevirir. Ünsüz yumuşaması ve ünlü uyumu kökten kesin bilinemez (Türk-üm, saat-imiz);
    birden çok olasılık varsa çekim sözlüğünde bulunan biçim yeğlenir."""
    govdeler = [kok]
    # Fiil kökünde yalnız t yumuşar (git-, et-) ve bu yazıda da د olarak görünür: آقان ağan değil akan
    if ekler[0].unlu_basi and kok[-1] in ("t" if fiil else "pçtk") and (t_yumusak or not fiil):
        yumusak = kok[:-1] + {"p": "b", "ç": "c", "t": "d", "k": "ğ"}[kok[-1]]
        tek_heceli = sum(c in UNLU for c in kok) == 1
        govdeler = [kok, yumusak] if tek_heceli or fiil or kok[-1] == "t" else [yumusak, kok]
    out = []
    for g in govdeler:
        for son in ("", "e" if _kalin_mi(kok) else "a"):  # ikinci tur: uyuma aykırı ince / kalın ek (saatimiz, harfi)
            o = g
            for e in ekler:
                if e.ad == "yor" and o[-1] in "ae":  # söyle-yor → söylüyor
                    o = o[:-1] + _uyumlu("I", o[:-1])
                o += _uyumlu(e.ad, o if not son or len(o) > len(g) else g + son)
            out.append(o)
    return next((o for o in out if _cekimde(db, o)), out[0]) if len(out) > 1 else out[0]


def _ar_ek_dizileri(ek, durum, onceki):
    if not ek:
        return [[]] if durum in _SONLU else []
    out = []
    for n in range(1, min(len(ek), _AR_EN_UZUN) + 1):
        for grup in _AR_EK.get(ek[:n], []):
            e = grup[0]
            if durum not in e.once:
                continue
            unluyle = onceki in UNLU
            if (e.unlu_basi and unluyle) or (e.tampon and not unluyle):
                continue
            son = {"A": "a", "I": "ı", "K": "k", "D": "d"}.get(grup[-1].ad[-1], grup[-1].ad[-1])
            for kalan in _ar_ek_dizileri(ek[n:], grup[-1].sonra, son):
                out.append(grup + kalan)
    return sorted(out, key=lambda c: len(c) + _ek_bedeli([(e, "") for e in c]))[:3]


def _siklik(db, n, sinir=500):
    """Kelimenin edebî metinlerdeki sıklığı: aynı yazılışın olası okunuşlarını ve kök adaylarını sıralamak için."""
    return db.execute("SELECT count(*) FROM (SELECT 1 FROM satir_dizin WHERE norm=? LIMIT ?)", (n, sinir)).fetchone()[0]


def _kok_okunuslari(db, ar, sinir=12):
    satirlar = db.execute("""SELECT DISTINCT k.baslik, k.norm, k.aciklama_dili, k.tur, k.id FROM osmanli_dizin o JOIN kayit k ON k.id=o.kayit_id
                             WHERE o.ar_norm=? LIMIT 40""", (ar,)).fetchall()
    satirlar += [(b, normal(b), "tr", "kelime", None) for b in _denetli_ters().get(ar, []) if normal(b) not in {x[1] for x in satirlar}]
    out = {}
    for b, n, dil, tur, kid in satirlar:
        if arap_mi(b) or (" " in b and " " not in ar) or tur == "özel ad" and any(x[1] == n for x in satirlar if x[3] != "özel ad"):
            continue
        a = db.execute("SELECT metin FROM anlam WHERE kayit_id=? ORDER BY sira LIMIT 1", (kid,)).fetchone() if kid else \
            db.execute("""SELECT a.metin FROM kayit k JOIN anlam a ON a.kayit_id=k.id WHERE k.norm=? AND k.aciklama_dili='tr'
                          ORDER BY k.id, a.sira LIMIT 1""", (n,)).fetchone()
        eski = out.get(n)
        if eski is None or (eski["dil"] != "tr" and dil == "tr"):
            out[n] = {"baslik": b, "norm": n, "anlam": a[0] if a else None, "dil": dil, "siklik": _siklik(db, n)}
    return sorted(out.values(), key=lambda x: (-x["siklik"], x["dil"] != "tr", len(x["baslik"])))[:sinir]


_KALIP_TERS = {}
for _l, _o in KALIP.items():
    _KALIP_TERS.setdefault(arap_normal(_o), []).append(_l)


def kelime_oku(db, ham, en_cok=4):
    """Arap harfli bir kelimenin olası okunuşları: [{okunus, kok, anlam, yol}]."""
    ar = arap_normal(ham).replace("ڭ", "ک")
    out = _oku(db, ar, en_cok)
    if "گ" in ar and (not out or out[0]["puan"] < 100):
        # Osmanlı imlâsında g çoğunlukla ك ile yazılır (كوكل); گ ile yazılmış metinde bu yazılış da aranır
        out += [x for x in _oku(db, ar.replace("گ", "ک"), en_cok) if x["okunus"] not in {y["okunus"] for y in out}]
        out.sort(key=lambda x: -x["puan"])
    return out[:en_cok]


def _oku(db, ar, en_cok):
    out, gorulen = [], set()

    def ekle(okunus, kok, anlam, yol, puan, dil="tr"):
        if okunus not in gorulen:
            gorulen.add(okunus)
            out.append({"okunus": okunus, "kok": kok, "anlam": anlam, "yol": yol, "puan": puan, "ingilizce": dil == "en"})

    for l in _KALIP_TERS.get(ar, []):
        a = db.execute("""SELECT a.metin FROM kayit k JOIN anlam a ON a.kayit_id=k.id WHERE k.norm=? AND k.aciklama_dili='tr'
                          ORDER BY k.id, a.sira LIMIT 1""", (l,)).fetchone()
        ekle(l, l, a[0] if a else None, "sözlük", 1000)
    for r in _kok_okunuslari(db, ar):
        ekle(r["baslik"], r["baslik"], r["anlam"], "sözlük", 100 + min(r["siklik"], 400), r["dil"])
    if len(out) < en_cok:
        for i in range(len(ar) - 1, 1, -1):
            govde, ek = ar[:i], ar[i:]
            if len(ek) > 10:
                break
            for durum, aranan in (("A", [govde] + ([govde[:-1] + "ق"] if govde[-1] == "غ" else [])),
                                  ("F", [g + s for g in ([govde] + ([govde[:-1] + "ت"] if govde[-1] == "د" else [])) for s in ("مق", "مک")])):
                for a_ in aranan:
                    kokler = _kok_okunuslari(db, a_, 3)
                    for r in kokler:
                        l = _sade(r["norm"])
                        if durum == "F":
                            if l[-3:] not in ("mak", "mek"):
                                continue
                            l = l[:-3]
                        if not l:
                            continue
                        c = _ar_ek_dizileri(ek, durum, l[-1])
                        if not c:
                            continue
                        okunus = _okunus_kur(db, l, c[0], durum == "F", govde[-1] == "د")
                        ekle(okunus, r["baslik"], r["anlam"], "ek", 40 + min(r["siklik"], 50) / 5 + 6 * len(govde) - 8 * len(c[0]), r["dil"])
            if sum(x["yol"] == "ek" for x in out) >= en_cok:
                break
    out.sort(key=lambda x: -x["puan"])
    return out[:en_cok]


_AR_KELIME = re.compile(r"[\u0620-\u065f\u066e-\u06d3\u06d5-\u06ef\u06fa-\u06ff\u200c]+")


def oku(db, metin):
    """Arap harfli metni kelime kelime okur: {satirlar: [[{yazilan, okunuslar} | {ara}]], okunus, bulunan, kelime}."""
    metin = (metin or "")[:3000]
    satirlar, n, bulunan = [], 0, 0
    for satir in metin.split("\n"):
        out, son = [], 0
        for m in _AR_KELIME.finditer(satir):
            if n >= EN_COK_KELIME:
                break
            n += 1
            if m.start() > son:
                out.append({"ara": satir[son:m.start()].translate(_RAKAM_TERS)})
            okunuslar = kelime_oku(db, m.group(0))
            bulunan += bool(okunuslar)
            out.append({"yazilan": m.group(0), "okunuslar": okunuslar})
            son = m.end()
        if son < len(satir):
            out.append({"ara": satir[son:].translate(_RAKAM_TERS)})
        satirlar.append(out)
    okunus = "\n".join("".join(x["ara"].replace("،", ",").replace("؛", ";").replace("؟", "?") if "ara" in x
                               else (x["okunuslar"][0]["okunus"] if x["okunuslar"] else "…") for x in s) for s in satirlar)
    return {"satirlar": satirlar, "okunus": okunus, "bulunan": bulunan, "kelime": n}
