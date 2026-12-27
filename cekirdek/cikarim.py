"""Bengü — anlamı sözlükte bulunmayan kelimeler için KANITA DAYALI çıkarım ("Rehber'e sor").

Hiçbir anlam uydurulmaz: yalnız sözlükteki kayıtlı anlamlar bir araya getirilir.
  * Tamlama / bileşik kelime: parçalarının sözlükteki anlamları (şems-i cemâl → şems: güneş + cemâl: güzellik).
  * Ekli kelime: tanınan Arapça / Farsça ek ve kalıplar (‑ât çoğulu, ‑iyye, ‑âne, ‑î …) atılınca kalan kelimenin anlamı.
  * Bugünkü yazılış: lügatlerin aslına yakın yazdığı kelimenin bugünkü yazılışlı maddesi (garb → garp, kalb → kalp).
  * Arapça kalıp ve kök: kelimenin kalıbı (tefe‘‘ül, istif‘âl, fevâ‘il …) tanınır, aynı kökten sözlükte bulunan
    kelimeler anlamlarıyla gösterilir (kavâfil → kâfile: kervan).
Sonuç her zaman "kesin anlam değildir" notuyla gösterilir.
"""
import re

from . import cozumleme, yazilis
from .normal import ascii_, normal

C = "[bcçdfgğhjklmnprsştvyzq']"


def _sade(s):
    """Ünlü işaretlerini atar ama ünsüzleri korur (s ≠ ş, c ≠ ç): kök karşılaştırması için."""
    s = normal(s).replace("’", "'").replace("ʿ", "'").replace("ʾ", "'")
    for a, b in (("â", "a"), ("î", "i"), ("û", "u"), ("ê", "e"), ("ô", "o"), ("ü", "u"), ("ö", "o"), ("ı", "i")):
        s = s.replace(a, b)
    return s.replace("'", "")
# Arapça kalıplar (Türk harfli yazımın ascii biçimi üzerinde): (ad, açıklama, desen)
KALIPLAR = [
    ("istif‘âl", "‘istemek, saymak, edinmek’ bildiren mastar", rf"^is?t({C})({C})a({C})$"),
    ("istif‘âl", "‘istemek, saymak, edinmek’ bildiren mastar", rf"^is?ti({C})a({C})e?$"),
    ("ifti‘âl", "dönüşlü / karşılıklı mastar", rf"^i({C})t[ie]?({C})a({C})$"),
    ("infi‘âl", "edilgen mastar (‑ılma, ‑ilme)", rf"^in({C})i({C})a({C})$"),
    ("tefe‘‘ül", "dönüşlü mastar (‑lenme, ‑leşme)", rf"^te({C})e({C})\2u({C})$"),
    ("tefâ‘ül", "karşılıklı mastar (‑leşme)", rf"^te({C})a({C})u({C})$"),
    ("tef‘îl", "ettirgen mastar (‑leme, ‑tirme)", rf"^te({C})({C})i({C})e?$"),
    ("mütefe‘‘il", "dönüşlü fiilden özne (‑lenen)", rf"^mute({C})e({C})\2i({C})$"),
    ("mütefâ‘il", "karşılıklı fiilden özne (‑leşen)", rf"^mute({C})a({C})i({C})$"),
    ("müstef‘il", "‘isteyen, sayan’ anlamında özne", rf"^muste?({C})({C})i({C})$"),
    ("müfte‘il", "dönüşlü fiilden özne", rf"^mu({C})te({C})i({C})$"),
    ("münfa‘il", "edilgen fiilden özne (‑ılan)", rf"^mun({C})a({C})i({C})$"),
    ("mef‘ûl", "edilgen ortaç (‑ilmiş, ‑ilen)", rf"^me({C})({C})u({C})e?$"),
    ("mef‘al(e)", "yer / araç adı", rf"^me({C})({C})a({C})e?$"),
    ("mufa‘‘al", "ettirgen fiilden edilgen (‑lenmiş)", rf"^mu({C})a({C})\2a({C})$"),
    ("mufa‘‘il", "ettirgen fiilden özne (‑leyen)", rf"^mu({C})a({C})\2i({C})$"),
    ("fevâ‘il", "çokluk kalıbı (tekili çoğunlukla fâ‘ile / fâ‘il)", rf"^({C})ava({C})i({C})$"),
    ("ef‘âl", "çokluk kalıbı", rf"^e({C})({C})a({C})$"),
    ("fu‘ûl", "çokluk / mastar kalıbı", rf"^({C})u({C})u({C})$"),
    ("fâ‘il", "özne (yapan)", rf"^({C})a({C})i({C})$"),
]
# Kökten türeyen ve sözlükte aranacak yaygın biçimler (r1, r2, r3 yerine kök harfleri)
TUREVLER = ["{1}a{2}{3}", "{1}a{2}i{3}", "{1}a{2}i{3}e", "me{1}{2}u{3}", "te{1}{2}i{3}", "is{1}ti{2}a{3}" if False else "i{1}ti{2}a{3}",
            "ist{1}{2}a{3}", "mu{1}a{2}{2}e{3}", "mu{1}a{2}{2}i{3}", "{1}i{2}{3}", "{1}u{2}{3}", "{1}e{2}{3}", "{1}a{2}a{3}",
            "{1}a{2}a{3}et", "me{1}{2}a{3}", "mu{1}{2}i{3}", "e{1}{2}a{3}", "te{1}a{2}u{3}", "te{1}e{2}{2}u{3}", "in{1}i{2}a{3}"]
# Ekler: (ek, açıklama, kökün sonuna eklenecek adaylar)
EKLER = [
    ("ât", "Arapça çokluk eki (‑ler)", ("", "e", "et", "a")),
    ("at", "Arapça çokluk eki (‑ler)", ("", "e", "et")),
    ("îyye", "‑lık, ‑e ait olan", ("", "î")), ("iyye", "‑lık, ‑e ait olan", ("", "î", "i")),
    ("iyyet", "‑lık (soyut ad)", ("", "î", "i")), ("iyyât", "‑e ait olanlar", ("", "î", "i")),
    ("âne", "‑ce, ‑e yakışır biçimde (Farsça)", ("",)), ("ane", "‑ce, ‑e yakışır biçimde (Farsça)", ("",)),
    ("în", "Arapça çokluk eki (‑ler; kişiler)", ("",)), ("ân", "Farsça çokluk eki (‑ler; canlılar)", ("",)),
    ("istân", "‑lık, ‑ülke (yer adı yapar)", ("",)), ("hâne", "‑evi, ‑yeri", ("",)), ("gâh", "‑yeri, ‑zamanı", ("",)),
    ("dâr", "‑sahibi, ‑tutan", ("",)), ("kâr", "‑yapan", ("",)), ("ger", "‑yapan, ‑işleyen", ("",)),
    ("perver", "‑besleyen, ‑koruyan", ("",)), ("nâk", "‑li, ‑dolu", ("",)), ("mend", "‑li, ‑sahibi", ("",)),
    ("zâde", "‑oğlu, ‑den doğan", ("",)), ("î", "‑e ait, ‑li (nispet)", ("",)),
]
ON_EKLER = [("bî", "‑siz (Farsça olumsuzluk)"), ("nâ", "‑siz, değil (Farsça olumsuzluk)"), ("na", "‑siz, değil (Farsça)"),
            ("hem", "birlikte, aynı (Farsça)"), ("lâ", "yok, değil (Arapça)"), ("gayr", "olmayan, dışında (Arapça)")]


def _anlamli(db, adaylar):
    """Verilen biçimlerden sözlükte Türkçe anlamı olanlar: [(başlık, anlam, köken)]"""
    out = []
    for a in dict.fromkeys(adaylar):
        if len(a) < 2:
            continue
        for r in db.execute("""SELECT k.baslik, k.koken, (SELECT metin FROM anlam WHERE kayit_id=k.id ORDER BY sira LIMIT 1) AS anlam
                               FROM kayit k WHERE k.ascii=? AND k.aciklama_dili='tr' AND k.dil!='lhc' AND k.tur NOT IN ('özel ad','kısaltma')
                                 AND EXISTS(SELECT 1 FROM anlam WHERE kayit_id=k.id)
                               ORDER BY (k.dil='ota' OR k.koken IN ('Ar','Fa')) DESC, k.id LIMIT 8""", (ascii_(a),)):
            if _sade(r["baslik"]) == a:  # ünsüzler birebir aynı olmalı (nasr ≠ naşir)
                out.append({"baslik": r["baslik"], "anlam": r["anlam"], "koken": r["koken"]})
                break
    return out


def _parca_aciklamasi(db, kelime):
    r = cozumleme.cozumle(db, kelime)
    parcalar = [{"yazilan": k["yazilan"], "bicim": k["bicim"], "anlam": k["anlam"], "ek": bool(k.get("ek"))}
                for k in r["kelimeler"]]
    asil = [p for p in parcalar if not p["ek"]]
    if len(asil) < 2 or not all(p["anlam"] for p in asil):
        return None
    return {"tip": "parcalar", "baslik": "Parçalarının sözlükteki anlamları", "parcalar": parcalar}


def _bilesik(db, kelime):
    """Tireli bileşik kelime (sahrâ-nişîn, bî-hemâl): her parçanın anlamı."""
    if "-" not in kelime:
        return None
    parcalar = []
    for p in kelime.split("-"):
        a = _sade(p)
        on = next((o for o in ON_EKLER if a == _sade(o[0])), None)
        if on:
            parcalar.append({"yazilan": p, "bicim": p, "anlam": on[1], "ek": True})
            continue
        ek = next((e for e in EKLER if a == _sade(e[0])), None)
        bulunan = _anlamli(db, [a])
        if bulunan:
            parcalar.append({"yazilan": p, "bicim": bulunan[0]["baslik"], "anlam": bulunan[0]["anlam"], "ek": False})
        elif ek:
            parcalar.append({"yazilan": p, "bicim": p, "anlam": ek[1], "ek": True})
        else:
            return None
    if not any(not p["ek"] for p in parcalar):
        return None
    return {"tip": "parcalar", "baslik": "Bileşik kelimenin parçaları", "parcalar": parcalar}


def _ekli(db, kelime):
    a = _sade(kelime)
    for ek, aciklama, sonlar in EKLER:
        e = _sade(ek)
        if a.endswith(e) and len(a) - len(e) >= 3:
            kok = a[:-len(e)]
            bulunan = _anlamli(db, [kok + s for s in sonlar] + ([kok[:-1]] if kok.endswith(kok[-1] * 2) else []))
            if bulunan:
                return {"tip": "ek", "baslik": f"‑{ek} ekli biçim", "ek": ek, "ek_aciklama": aciklama, "kok": bulunan[0]}
    return None


def _kalip(db, kelime):
    a = _sade(kelime)
    for ad, aciklama, desen in KALIPLAR:
        m = re.match(desen, a)
        if not m:
            continue
        kok = [g for g in m.groups()]
        if len(kok) == 2:  # istif‘âl'in ikinci biçimi: ikinci kök harfi uzun ünlüde kaybolmuş (istiâne)
            continue
        r1, r2, r3 = kok
        adaylar = [t.format("", r1, r2, r3) for t in TUREVLER]
        if ad == "fevâ‘il":  # çokluktan tekile: kâfile, hâsıla …
            adaylar = [f"{r1}a{r2}i{r3}e", f"{r1}a{r2}i{r3}", f"{r1}a{r2}ile"] + adaylar
        akraba = [x for x in _anlamli(db, adaylar) if _sade(x["baslik"]) != a][:6]
        if akraba:
            return {"tip": "kalip", "baslik": "Arapça kalıp ve kök", "kalip": ad, "kalip_aciklama": aciklama,
                    "kok": "-".join(x.upper() for x in (r1, r2, r3)), "akraba": akraba}
    return None


def _yazilis(db, kelime):
    """garb → garp: aynı kelimenin bugünkü yazılışlı maddesindeki anlam (Vikisözlük vb.)."""
    bulunan = yazilis.bul(db, kelime)
    if not bulunan:
        return None
    return {"tip": "yazilis", "baslik": "Bugünkü yazılışı", "esler": bulunan}


def cikar(db, kelime):
    """Kanıta dayalı açıklama adayları; hiçbiri yoksa boş liste."""
    kelime = (kelime or "").strip()
    out = []
    for islev in (_yazilis, _bilesik, _parca_aciklamasi, _ekli, _kalip):
        try:
            r = islev(db, kelime)
        except Exception:  # bir yöntemin hatası diğerlerini durdurmasın
            r = None
        if r:
            out.append(r)
        if out and islev in (_yazilis, _bilesik, _parca_aciklamasi):
            break  # bileşik / tamlama açıklandıysa ek ve kalıp tahminine gerek yok
    return {"kelime": kelime, "aciklamalar": out,
            "not": "Bu açıklama kelimenin parçalarından ve sözlükteki akrabalarından çıkarılmıştır; kesin anlam değildir."}
