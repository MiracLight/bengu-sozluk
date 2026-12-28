"""Bengü — Rehber'e sık sorulan ders soruları: yazılış, benzetme (mazmun), edebiyat dönemi, köken listesi.

Bu soruların yanıtı anahtar kelime aramasıyla bulunmaz: "kitap Osmanlıca nasıl yazılır" kelimenin anlamını değil yazılışını,
"sevgilinin saçı neye benzetilir" benzetme geleneğini sorar. Yanıtlar yalnız sözlükten ve Bengü derlemesinden gelir.
"""
import re

from . import mazmun, osmanlica
from .normal import arap_mi, ascii_, normal

_YANLIS = [(re.compile(r"(?i)\bne\s*(?:dmek|demk|demke|dmeek|deemk|edmek|demej|demk?e)\b"), "ne demek"), (re.compile(r"(?i)\bn(?:dir|edr|edri|eidr|ediir)\b"), "nedir"),
           (re.compile(r"(?i)\b(?:anlmaı|anlmı|anlaımı|anlmai)\b"), "anlamı"), (re.compile(r"(?i)\bosman?l?[ıi]?ca(?=[sy]?[ıi]|\b)"), "Osmanlıca")]


def duzelt(soru):
    """Soru kalıbındaki tuş yanlışları ("ne dmek", "nedr"); sorulan kelimeye dokunulmaz."""
    for desen, dogru in _YANLIS:
        soru = desen.sub(dogru, soru)
    return soru


_YAZILIS = re.compile(r"""(?ix)^\s*[“"']?(?P<k>.+?)[”"']?\s+(?:(?:kelimesi|sözcüğü|ismi|adı)(?:nin|n[ıi]n)?\s+)?
    (?:(?:Osmanlıca|eski\s+(?:yazı|harf)\w*|Arap\s+harf\w*)(?:da|yla|de|yle|sı|le)?\s+(?:nasıl\s+yazılı[ry]\w*|yazılışı(?:\s+(?:nedir|nasıl\w*))?|yazımı(?:\s+nedir)?|imlası)
     |nasıl\s+yazılır\s+Osmanlıca\w*)\s*[?.!]*\s*$""")
_BENZET = re.compile(r"(?i)\b(?:neye|neyi|nelere|ne\s+ile|neyle)\s+(?:benze\w*|simgele\w*|sembol\w*|temsil\s+e\w*)|\b(?:neyi|ne)\s+(?:simgele\w*|temsil\s+e\w*)")
_DONEM = re.compile(r"(?i)^\s*(?P<k>.+?)\s+(?:edebiyat[ıi]|şiiri?)(?:n[ıi]n|nin|nde|nda)?\s+(?:genel\s+)?(?:özellik\w*|nitelik\w*|ne\s+demek|nedir|hakkında\s+bilgi)")
_KOKEN = re.compile(r"(?i)^\s*(?P<d>Fransızca|İngilizce|İtalyanca|Yunanca|Rumca|Almanca|Latince|Rusça|İspanyolca|Macarca|Arapça|Farsça|Moğolca|Soğdca|Çince|Ermenice)"
                    r"(?:dan|den|'?dan|'?den)?\s+(?:kökenli|geçen|geçmiş|gelen|alınan|alınma|kaynaklı)\s+(?:kelime|sözcük|söz)\w*")
_DIL_ADI = {normal(d): d for d in "Fransızca İngilizce İtalyanca Yunanca Rumca Almanca Latince Rusça İspanyolca Macarca Arapça Farsça Moğolca Soğdca Çince Ermenice".split()}
# Şairin bugünkü kelimesi → mazmun kümelerindeki kelime
_KAVRAM = {"sac": "zulf", "yuz": "ruh", "yanak": "ruh", "kas": "kas", "kirpik": "kirpik", "dudak": "leb", "dis": "dis", "boy": "boy", "agiz": "dehan", "goz": "goz",
           "asik": "bulbul", "sevgili": "gul", "gonul": "gonul", "ruh": "can"}


def _govde(k):
    """"saçı", "kaşının", "gözleri" → saç, kaş, göz: benzetme sorularında sorulan ad iyelik eki almış gelir."""
    k = ascii_(normal(k))
    for ek in ("larinin", "lerinin", "larini", "lerini", "lari", "leri", "sinin", "inin", "unun", "nin", "nun", "ini", "unu", "lar", "ler", "i", "u"):
        if k.endswith(ek) and len(k) - len(ek) >= 2:
            return {"dudag": "dudak", "yanag": "yanak", "kirpig": "kirpik", "agz": "agiz", "gonl": "gonul", "asig": "asik"}.get(k[:-len(ek)], k[:-len(ek)])
    return k


def _yazilis(db, kelime):
    r = osmanlica.yaz(db, kelime)
    parca = [p for satir in r["satirlar"] for p in satir if p.get("yol")]
    if not r["osmanli"] or not parca:
        return []
    kural = [p["yazilan"] for p in parca if p["yol"] not in ("sözlük", "ek")]
    return [{"tip": "yazilis", "baslik": f"“{kelime}” Osmanlıca nasıl yazılır?",
             "veri": {"yazilan": kelime, "osmanli": r["osmanli"], "kural": kural,
                      "ekli": [{"yazilan": p["yazilan"], "kok": p["kok"]} for p in parca if p["yol"] == "ek"]}}]


def _benzetme(soru):
    kokler = [_govde(j) for j in re.findall(r"\w+", re.split(_BENZET, soru)[0])]
    aranan = [k for k in kokler if k in _KAVRAM or len(k) > 3]
    ozgul = [k for k in aranan if k != "sevgili"] or aranan
    out = []
    for ad, kumeler, aciklama in mazmun.MAZMUN:
        for k in ozgul:
            adlar = {k, _KAVRAM.get(k, k)}
            if adlar & {x.lstrip("~") for x in kumeler[0]} or adlar & set(ascii_(normal(ad)).split()):
                out.append({"ad": ad, "aciklama": aciklama})
                break
    return [{"tip": "mazmun", "baslik": "Şiir geleneğinde", "veri": out}] if out else []


def _donem(db, ad):
    from . import rehber
    for aday in (f"{ad} edebiyatı", ad):
        b = rehber._madde_bolumu(db, aday, {"niyet": "anlam", "kavram": aday})
        if b and not b[0]["veri"]["ozel"]:
            b[0]["baslik"] = f"{b[0]['veri']['bulunan'][0]['baslik']}: tanımı ve özellikleri"
            return b
    return []


def _koken(db, dil):
    """Eş yazılışlı başka kökenden kelimesi ya da çekimi olanlar (hal, kara, dara) alınmaz: metinlerdeki sıklık onlara ait olabilir."""
    dil = "Yunanca" if dil == "Rumca" else dil
    kod = {"Arapça": "Ar", "Farsça": "Fa"}.get(dil)
    kosul, arg = ("k.koken=?", [kod]) if kod else ("k.koken_ayrinti LIKE ?", [f"%{dil}%"])
    satir = db.execute(f"""SELECT k.baslik, k.osmanli, k.koken, k.tur, k.dil, min(a.metin) AS anlam, (SELECT count(*) FROM satir_dizin d WHERE d.norm=k.norm) AS siklik
                           FROM kayit k JOIN anlam a ON a.kayit_id=k.id AND a.sira=(SELECT min(sira) FROM anlam WHERE kayit_id=k.id)
                           WHERE {kosul} AND k.tur='kelime' AND k.dil='tr' AND k.aciklama_dili='tr' AND k.sinif IS NULL AND length(k.norm)>2
                             AND NOT EXISTS (SELECT 1 FROM kayit e WHERE e.norm=k.norm AND +e.tur='kelime' AND e.koken<>k.koken)
                             AND NOT EXISTS (SELECT 1 FROM cekim c WHERE c.norm=k.norm)
                           GROUP BY k.norm ORDER BY siklik DESC, k.norm""", arg).fetchall()
    satir = [r for r in satir if len(r["anlam"]) > 12 and r["baslik"][0].islower() and not re.search(r"(?:fiilinin|sözcüğünün|kelimesinin) ", r["anlam"])]
    if not satir:
        return []
    return [{"tip": "kelimeler", "baslik": f"{dil} kökenli kelimeler ({len(satir):,} kelimeden metinlerde en sık geçenler)".replace(",", "."),
             "veri": [{"baslik": r["baslik"], "osmanli": r["osmanli"], "koken": r["koken"], "dil": r["dil"], "tur": r["tur"], "anlam": r["anlam"], "ingilizce": False, "yol": ""}
                      for r in satir[:48]]}]


def coz(db, soru):
    """Soru bu kalıplardan birine uyuyorsa {niyet, kavram, bolumler}, değilse None."""
    soru = re.sub(r"\s+", " ", soru).strip()
    if arap_mi(soru):
        return None
    m = _YAZILIS.match(soru)
    if m:
        b = _yazilis(db, m["k"])
        return {"niyet": "yazilis", "kavram": m["k"], "bolumler": b} if b else None
    m = _KOKEN.match(soru)
    if m:
        b = _koken(db, _DIL_ADI[normal(m["d"])])
        return {"niyet": "koken_liste", "kavram": m["d"], "bolumler": b} if b else None
    if _BENZET.search(soru):
        b = _benzetme(soru)
        if b:
            return {"niyet": "benzetme", "kavram": re.split(_BENZET, soru)[0].strip(), "bolumler": b}
        return None
    m = _DONEM.match(soru)
    if m:
        b = _donem(db, m["k"])
        return {"niyet": "donem_ozet", "kavram": b[0]["veri"]["bulunan"][0]["baslik"], "bolumler": b} if b else None
    return None
