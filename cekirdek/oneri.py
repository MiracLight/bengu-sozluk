"""Bengü — yazarken anında öneri ve yazım düzeltme.

Öneri: yazılan başlangıçla başlayan maddeler edebî metinlerdeki sıklığa göre sıralanır ("gö" → göz, gönül, görmek), yanında
yazar ve eser adları gelir. Düzeltme: sözlükte bulunmayan yazılış için bir ya da iki harf farkla en yakın maddeler
("muhabet" → muhabbet, "mütevazi" → mütevazı). İkisi de var olan dizinleri kullanır; ek tablo ya da model gerekmez.
"""
import math
import re
import sqlite3
import threading
from bisect import bisect_left

from .normal import arap_mi, arap_normal, ascii_, normal

SON = "\U0010ffff"
_kilit = threading.Lock()
_bellek = {}


def unut():
    with _kilit:
        _bellek.clear()


def _anahtar(db):
    return db.execute("PRAGMA database_list").fetchone()[2] or id(db)


def _hazirla(db):
    """Sık geçen kelimeler, yazarlar ve eserler; veritabanı başına bir kez okunur (~100 ms)."""
    a = _anahtar(db)
    with _kilit:
        if a in _bellek:
            return _bellek[a]
        siklik = {n: s for n, s in db.execute("SELECT norm, count(*) FROM satir_dizin GROUP BY norm")}
        sik = sorted((ascii_(n), n) for n in siklik)
        yazarlar = [{"id": r[0], "ad": r[1], "yasam": r[2], "ara": " " + ascii_(f"{r[1]} {r[3]}"), "metin": r[4]} for r in db.execute(
            """SELECT y.id, COALESCE(y.gorunen, y.ad), y.yasam, y.ad, (SELECT count(*) FROM metin WHERE yazar_id=y.id) FROM yazar y""")]
        eserler, gorulen = [], set()
        for ad, yazar, mid in db.execute("""SELECT m.sayfa, COALESCE(y.gorunen, y.ad), m.id FROM metin m LEFT JOIN yazar y ON y.id=m.yazar_id"""):
            ad = (ad or "").split("/")[-1].strip()
            k = (ascii_(ad), yazar)
            if len(ad) >= 3 and k not in gorulen:
                gorulen.add(k)
                eserler.append({"ad": ad, "yazar": yazar, "metin_id": mid, "ara": " " + k[0]})
        try:
            katalog = db.execute("""SELECT k.ad, COALESCE(y.gorunen, y.ad), k.tur FROM katalog k LEFT JOIN yazar y ON y.id=k.yazar_id""").fetchall()
        except Exception:  # katalog tablosu olmayan eski veritabanı
            katalog = []
        for ad, yazar, tur in katalog:
            k = (ascii_(ad), yazar)
            if k not in gorulen:
                gorulen.add(k)
                eserler.append({"ad": ad, "yazar": yazar, "metin_id": None, "tur": tur, "ara": " " + k[0]})
        _bellek[a] = {"siklik": siklik, "sik": sik, "yazarlar": yazarlar, "eserler": eserler}
        return _bellek[a]


def isit(db):
    _hazirla(db)


def _ozetler(db, normlar):
    """Başlık, yazılış, tür ve ilk anlam: tek sorguda."""
    if not normlar:
        return {}
    out = {}
    for r in db.execute(f"""SELECT k.norm, k.baslik, k.osmanli, k.tur, k.koken, k.aciklama_dili,
                               (SELECT metin FROM anlam WHERE kayit_id=k.id ORDER BY sira LIMIT 1), k.kaynak_id,
                               EXISTS(SELECT 1 FROM anlam WHERE kayit_id=k.id AND sira<0)
                            FROM kayit k WHERE k.norm IN ({','.join('?' * len(normlar))}) ORDER BY k.id""", normlar):
        # Türkçe tanımlı, özel ad olmayan ve başlığı yalın yazılmış kayıt temsil eder
        puan = (r[5] == "tr" and bool(r[6]), r[3] not in ("özel ad", "kısaltma", "ek"), bool(r[8]), r[7] in ("bengu", "trwikt"))
        eski = out.get(r[0])
        if eski is None or puan > eski[0]:
            out[r[0]] = (puan, {"baslik": r[1], "osmanli": r[2] or (eski and eski[1]["osmanli"]), "tur": r[3], "koken": r[4], "anlam": r[6]})
        elif r[2] and not eski[1]["osmanli"]:
            eski[1]["osmanli"] = r[2]
    return {k: v[1] for k, v in out.items()}


def _on_ek(db, b, q, qa, n):
    """Yazılanla başlayan maddeler: tam eşleşme, sonra sık geçenler, sonra kısa olanlar."""
    adaylar = {}
    i = bisect_left(b["sik"], (qa, ""))
    while i < len(b["sik"]) and b["sik"][i][0].startswith(qa):
        nm = b["sik"][i][1]
        adaylar[nm] = b["siklik"][nm]
        i += 1
    if len(qa) >= 3 or len(adaylar) < n:
        for alan, deger in (("norm", q), ("ascii", qa)):
            for (nm,) in db.execute(f"SELECT DISTINCT norm FROM kayit WHERE {alan}>=? AND {alan}<? AND tur!='özel ad' ORDER BY length(norm) LIMIT 60",
                                    (deger, deger + SON)):
                adaylar.setdefault(nm, 0)
    turkce = q != qa  # ş, ç, ğ, ö, ü, ı yazıldıysa harfi harfine uyan önce gelir
    sira = sorted(adaylar, key=lambda x: (x != q, turkce and not x.startswith(q), ascii_(x) != qa, -adaylar[x], len(x), x))[:n * 4]
    # Başka maddenin çekimli biçimi (aşkına, gördüm) aynı listede kökü varken gösterilmez; yer başka kelimelere kalır
    cekimli = {x for x in sira if x != q and not x.endswith(("mak", "mek")) and (
        db.execute("SELECT 1 FROM cekim WHERE norm=? AND lemma!=? LIMIT 1", (x, x)).fetchone() or
        db.execute("""SELECT 1 FROM kayit k JOIN anlam a ON a.kayit_id=k.id WHERE k.norm=? AND a.metin LIKE '%n_n %çekimi%' LIMIT 1""", (x,)).fetchone())}
    return ([x for x in sira if x not in cekimli] + [x for x in sira if x in cekimli])[:n]


def _adla(liste, qa, n, sira):
    """Adının herhangi bir kelimesi yazılanla başlayan yazar ya da eserler (baştan başlayan önce)."""
    if len(qa) < 2:
        return []
    bulunan = [x for x in liste if " " + qa in x["ara"]]
    bulunan.sort(key=lambda x: (not x["ara"].startswith(" " + qa), *sira(x)))
    return [{k: v for k, v in x.items() if k != "ara"} for x in bulunan[:n]]


def _ansiklopedi(db, qa, n=4):
    """Adının bir kelimesi yazılanla başlayan kişi, eser, kurum, yapı ve yerler: [{baslik, sinif, anlam}]; yoksa boş liste."""
    from .arama import ansiklopedi_siniri
    sinir = ansiklopedi_siniri(db)
    if not sinir or len(qa) < 3:
        return []
    alan = "k.baslik, k.ascii, k.sinif, (SELECT metin FROM anlam WHERE kayit_id=k.id ORDER BY sira LIMIT 1)"
    kosul = "k.sinif IN ('kişi','eser','yapı','yer','kurum')"
    bulunan = db.execute(f"SELECT {alan} FROM kayit k WHERE k.ascii>=? AND k.ascii<? AND k.id>=? AND +{kosul} ORDER BY length(k.ascii) LIMIT ?",
                         (qa, qa + SON, sinir, n)).fetchall()
    if len(bulunan) < n and len(qa) >= 4 and qa.replace(" ", "").isalnum():  # soyadı ya da adın ortası: "ersoy", "safahat"
        try:
            bulunan += [r for r in db.execute(f"""SELECT {alan} FROM kayit_fts f JOIN kayit k ON k.id=f.rowid
                                                 WHERE kayit_fts MATCH ? AND f.rowid>=? AND {kosul} LIMIT 200""", (f'"{qa}"*', sinir))
                        if " " + qa in r[1]]
        except sqlite3.OperationalError:
            pass
    return [{"baslik": r[0], "sinif": r[2], "anlam": r[3]} for r in {r[0]: r for r in reversed(bulunan)}.values()][::-1][:n]


def hizli(db, sorgu, n=8):
    """Arama kutusunun açılır listesi: {maddeler, yazarlar, eserler, ansiklopedi, duzeltme}."""
    sorgu = (sorgu or "").strip()[:80]
    bos = {"sorgu": sorgu, "maddeler": [], "yazarlar": [], "eserler": [], "ansiklopedi": [], "duzeltme": []}
    if arap_mi(sorgu):
        a = arap_normal(sorgu)
        if not a:
            return bos
        ids = [r[0] for r in db.execute("""SELECT kayit_id FROM osmanli_dizin WHERE ar_norm>=? AND ar_norm<?
                                           ORDER BY ar_norm!=?, length(ar_norm) LIMIT 60""", (a, a + SON, a))]
        normlar = list(dict.fromkeys(r[0] for i in ids for r in db.execute("SELECT norm FROM kayit WHERE id=?", (i,))))[:n]
        o = _ozetler(db, normlar)
        return {**bos, "maddeler": [o[x] for x in normlar if x in o]}
    q, qa = normal(sorgu), ascii_(sorgu)
    if not qa:
        return bos
    b = _hazirla(db)
    normlar = _on_ek(db, b, q, qa, n)
    o = _ozetler(db, normlar)
    maddeler = [o[x] for x in normlar if x in o]
    return {"sorgu": sorgu, "maddeler": maddeler,
            "yazarlar": _adla(b["yazarlar"], qa, 3, lambda x: (-x["metin"], len(x["ad"]))),
            "eserler": _adla(b["eserler"], qa, 3, lambda x: (len(x["ad"]), x["ad"])) if len(qa) >= 3 else [],
            "ansiklopedi": _ansiklopedi(db, qa),
            "duzeltme": duzelt(db, sorgu, 3) if len(maddeler) < 3 and len(qa) >= 4 else []}


# ---------- Yazım düzeltme ----------
_HARFLER = "abcdefghijklmnopqrstuvwxyz"


def _bir_fark(k):
    """Bir harf eksik, fazla, yanlış ya da iki harfi yer değiştirmiş bütün biçimler (ascii)."""
    bol = [(k[:i], k[i:]) for i in range(len(k) + 1)]
    out = {a + b[1:] for a, b in bol if b}
    out |= {a + b[1] + b[0] + b[2:] for a, b in bol if len(b) > 1}
    out |= {a + c + b[1:] for a, b in bol if b for c in _HARFLER}
    out |= {a + c + b for a, b in bol for c in _HARFLER}
    out.discard(k)
    return out


def _uzaklik(a, b, sinir=2):
    """Damerau–Levenshtein uzaklığı (sınırı aşınca sınır + 1)."""
    if abs(len(a) - len(b)) > sinir:
        return sinir + 1
    onceki2, onceki = None, list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        simdi = [i]
        for j, y in enumerate(b, 1):
            m = min(onceki[j] + 1, simdi[j - 1] + 1, onceki[j - 1] + (x != y))
            if i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:
                m = min(m, onceki2[j - 2] + 1)
            simdi.append(m)
        if min(simdi) > sinir:
            return sinir + 1
        onceki2, onceki = onceki, simdi
    return onceki[-1]


def _ses(k):
    """Türkçede sık karıştırılan sesler bir sayılır: ikiz ünsüz, d/t, b/p, c/ç, g/k, ı/i/u/ü, v/f, a/e."""
    k = re.sub(r"(.)\1+", r"\1", k)
    return k.translate(str.maketrans("dbcgvueo", "tpckfiai")).replace("h", "")


_FIIL_EKI = re.compile(r"yor|[ae]ca[kğ]|[ae]ce[kğ]|m[ıiuü]ş|d[ıiuü]|t[ıiuü]|m[ae]kt|m[ae]l[ıi]|s[ae][mnkl]|[ae]r[ae]k")


def _cekimli_fiil(db, q):
    """Fiil gövdesi + uzun ek dizisi (yap-amıyorum, dalgalan-maktaydı): yazım yanlışı değil, çekimli biçimdir."""
    return any(_FIIL_EKI.search(q, i) and db.execute("SELECT 1 FROM kayit WHERE norm IN (?,?) LIMIT 1", (q[:i] + "mak", q[:i] + "mek")).fetchone()
               for i in range(len(q) - 5, 2, -1))


def duzelt(db, sorgu, n=3):
    """Sözlükte bulunmayan tek kelime için en yakın maddeler: [{baslik, anlam, osmanli, …, fark}]."""
    q, qa = normal(sorgu), ascii_(sorgu)
    if len(qa) < 4 or len(qa) > 24 or " " in qa or arap_mi(sorgu):
        return []
    if db.execute("SELECT 1 FROM kayit WHERE ascii=? LIMIT 1", (qa,)).fetchone() or \
            db.execute("SELECT 1 FROM cekim WHERE norm=? LIMIT 1", (q,)).fetchone() or _cekimli_fiil(db, q):
        return []
    b = _hazirla(db)
    bulunan = {}

    def ekle(satirlar, fark):
        for nm, a in satirlar:
            bulunan.setdefault(nm, (fark, a))
    bicimler = list(_bir_fark(qa))
    for i in range(0, len(bicimler), 400):
        parca = bicimler[i:i + 400]
        ekle(db.execute(f"""SELECT DISTINCT norm, ascii FROM kayit WHERE ascii IN ({','.join('?' * len(parca))})
                            AND tur NOT IN ('özel ad','kısaltma','ek')""", parca), 1)
    if not any(b["siklik"].get(x) for x in bulunan) and len(qa) >= 6:
        # İki harf fark: ilk iki harfi tutan ve uzunluğu yakın maddeler
        ekle(((nm, a) for nm, a in db.execute("""SELECT DISTINCT norm, ascii FROM kayit WHERE ascii>=? AND ascii<?
                AND length(ascii) BETWEEN ? AND ? AND tur NOT IN ('özel ad','kısaltma','ek') AND instr(ascii,' ')=0""",
                (qa[:2], qa[:2] + SON, len(qa) - 2, len(qa) + 2)) if _uzaklik(a, qa) <= 2), 2)
    s = _ses(qa)

    def puan(x):  # metinlerde sık geçen, sesi yakın, ilk harfi tutan ve çekimsiz biçim önce
        fark, a = bulunan[x]
        return (fark, -0.8 * math.log10(1 + b["siklik"].get(x, 0)) - 1.2 * (_ses(a) == s) - 0.8 * (a[0] == qa[0]) - 0.6 * (x[0] == q[0]) + 0.1 * abs(len(a) - len(qa)), x)
    sira = sorted(bulunan, key=puan)
    # Hem uzak hem ses olarak farklı ve metinlerde hiç geçmeyen kelime öneri sayılmaz
    sira = [x for x in sira if bulunan[x][0] == 1 or _ses(bulunan[x][1]) == s or b["siklik"].get(x)][:n]
    o = _ozetler(db, sira)
    return [{**o[x], "fark": bulunan[x][0]} for x in sira if x in o]
