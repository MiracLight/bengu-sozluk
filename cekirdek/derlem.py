"""Bengü — edebî metinlerde beyit / cümle arama.

Kelime, kelime öbeği ya da aklınızda kalan bir dize parçası verilir; geçtiği beyit, bulunduğu şiir / eser, yazar ve
tarih döner. Yazım farkları (â/a, ş/s …) önemsizdir; kelimeler beytin iki dizesine dağılmış olabilir.
"""
import difflib
import functools
import re

from . import anlam
from .normal import ascii_, normal

_KELIME = re.compile(r"[^\W\d_]+", re.UNICODE)
DONEM_SIRA = {"islam-oncesi": 0, "gecis": 1, "islami": 2, "bati": 3, "gunumuz": 4}


def _jetonlar(s):
    return [j for j in re.split(r"\W+", ascii_(s)) if j]


def _eser_tarihi(db, yazar_id, eser):
    if not yazar_id or not eser:
        return None
    n = normal(eser)
    return next((r["tarih"] for r in db.execute("SELECT ad, tarih FROM eser WHERE yazar_id=?", (yazar_id,)) if normal(r["ad"]) == n), None)


def _kita_basi(db, metin_id, kita):
    return db.execute("SELECT min(sira) FROM satir WHERE metin_id=? AND kita=?", (metin_id, kita)).fetchone()[0]


def beyit_satirlari(db, metin_id, kita, sira):
    """Satırın içinde bulunduğu beyit: kıtanın başından sayılan ikili (tek kalan satır tek döner).
    Bazı Vikikaynak sayfalarında beytin her dizesi ayrı bir kıta olarak kaydedilmiştir; ardışık tek satırlı
    kıtalar ikişer ikişer birleştirilir."""
    boy = db.execute("SELECT count(*) FROM satir WHERE metin_id=? AND kita=?", (metin_id, kita)).fetchone()[0]
    if boy == 1:
        tekler = [r[0] for r in db.execute("""SELECT min(sira) FROM satir WHERE metin_id=? GROUP BY kita
                                              HAVING count(*)=1 ORDER BY 1""", (metin_id,))]
        if sira in tekler:
            # ardışık tek satırlı kıtalar zinciri içindeki sıraya göre çiftle
            i = tekler.index(sira)
            bas_i = i
            while bas_i > 0 and tekler[bas_i - 1] == tekler[bas_i] - 1:
                bas_i -= 1
            es = sira + 1 if (i - bas_i) % 2 == 0 else sira - 1
            if es in tekler and abs(tekler.index(es) - i) == 1:
                return db.execute("SELECT id, sira, metin, ceviri, eski_yazi FROM satir WHERE metin_id=? AND sira IN (?,?) ORDER BY sira",
                                  (metin_id, min(sira, es), max(sira, es))).fetchall()
    bas = _kita_basi(db, metin_id, kita)
    ilk = sira - (sira - bas) % 2
    return db.execute("SELECT id, sira, metin, ceviri, eski_yazi FROM satir WHERE metin_id=? AND kita=? AND sira IN (?,?) ORDER BY sira",
                      (metin_id, kita, ilk, ilk + 1)).fetchall()


def vurgula(metin, jetonlar, formlar=(), esnek=False):
    out = []
    for m in _KELIME.finditer(metin):
        a = ascii_(m.group(0))
        if a in formlar or any(a == j or (len(j) >= 4 and a.startswith(j)) or (esnek and _benzer_kelime(a, j)) for j in jetonlar):
            out.append([m.start(), m.end()])
    return out


@functools.lru_cache(maxsize=200_000)
def _benzer_kelime(k, j):
    """Yanlış hatırlanan / yazılan kelime: 'gönlüm' ~ 'gönlümü', 'yâr' ~ 'yar', 'mestane' ~ 'mestâne', 'aşkınla' ~ 'aşkın'."""
    if k == j or (len(j) >= 4 and k.startswith(j)) or (len(k) >= 4 and j.startswith(k)):
        return True
    if len(j) < 4 or len(k) < 3 or abs(len(k) - len(j)) > 3 or (k[0] != j[0] and k[:2] != j[1:3] and j[:2] != k[1:3]):
        return False  # hızlı eleme: uzunluğu çok farklı ya da başı tutmayan kelimeler
    m = difflib.SequenceMatcher(None, k, j)
    return m.quick_ratio() >= 0.78 and m.ratio() >= 0.78


def ara(db, metin, yazar="", donem="", gelenek="", sayfa=1, boyut=20, anlamsal=True, esnek=False):
    """esnek: yarım / yanlış hatırlanan dize — kelimeler eksik, sırası farklı ya da harfleri hatalı olabilir."""
    jet = _jetonlar(metin)
    bos = {"sorgu": metin, "toplam": 0, "satirlar": [], "sayfa": sayfa, "boyut": boyut, "yol": None}
    if not jet:
        return bos
    kosul, arg = [], []
    for alan, deger in (("m.yazar_id", yazar), ("m.donem", donem), ("m.gelenek", gelenek)):
        if deger:
            kosul.append(f"{alan}=?")
            arg.append(deger)
    ek = (" AND " + " AND ".join(kosul)) if kosul else ""
    formlar = set()
    if len(jet) == 1:
        n = normal(metin)
        formlar = {ascii_(r[0]) for r in db.execute("SELECT norm FROM cekim WHERE lemma=? OR lemma=?", (metin.strip(), n))}
        satirlar = db.execute(f"""SELECT DISTINCT s.id, s.metin_id, s.kita, s.sira FROM satir_dizin d JOIN satir s ON s.id=d.satir_id
                                  JOIN metin m ON m.id=s.metin_id WHERE d.norm=?{ek}""", [n] + arg).fetchall()
    else:
        satirlar = []
    if not satirlar:
        ifade = " OR ".join(f'"{j}"*' if len(j) >= 4 else f'"{j}"' for j in jet)
        satirlar = db.execute(f"""SELECT s.id, s.metin_id, s.kita, s.sira FROM satir_fts f JOIN satir s ON s.id=f.rowid
                                  JOIN metin m ON m.id=s.metin_id WHERE satir_fts MATCH ?{ek} ORDER BY bm25(satir_fts) LIMIT 1500""",
                              [ifade] + arg).fetchall()
    if esnek and len(jet) > 1:
        # Harfleri hatalı hatırlanan kelimeler için kelime başlarıyla (ilk 3 harf) geniş aday toplama
        bas = sorted({j[:3] for j in jet if len(j) >= 4}, key=len, reverse=True)
        if bas:
            ifade = " OR ".join(f'"{b}"*' for b in bas)
            gorulen = {s["id"] for s in satirlar}
            satirlar += [s for s in db.execute(f"""SELECT s.id, s.metin_id, s.kita, s.sira FROM satir_fts f JOIN satir s ON s.id=f.rowid
                                  JOIN metin m ON m.id=s.metin_id WHERE satir_fts MATCH ?{ek} ORDER BY bm25(satir_fts) LIMIT 4000""",
                                  [ifade] + arg).fetchall() if s["id"] not in gorulen]
    # Beyitlere topla, kapsama ölç
    tam = " ".join(jet)
    beyitler, gorulen = {}, set()
    for s in satirlar:
        bas = _kita_basi(db, s["metin_id"], s["kita"])
        anahtar = (s["metin_id"], s["kita"], (s["sira"] - bas) // 2)
        if anahtar in beyitler:
            continue
        ikili = beyit_satirlari(db, s["metin_id"], s["kita"], s["sira"])
        govde = " ".join(" ".join(_jetonlar(x["metin"])) for x in ikili)
        kelimeler = govde.split()
        if esnek:
            bulunan = sum(any(_benzer_kelime(k, j) or k in formlar for k in kelimeler) for j in set(jet))
        else:
            bulunan = sum(any(k == j or (len(j) >= 4 and k.startswith(j)) or k in formlar for k in kelimeler) for j in set(jet))
        kapsama = bulunan / len(set(jet))
        if len(jet) > 1 and kapsama < (0.5 if esnek else 0.6):
            continue
        beyitler[anahtar] = (tam in govde, kapsama, ikili)
    yol = "metin"
    secili = []
    for (mid, _, _), (bitisik, kapsama, ikili) in beyitler.items():
        m = db.execute("""SELECT m.*, COALESCE(y.gorunen, y.ad) AS yazar, y.yasam FROM metin m LEFT JOIN yazar y ON y.id=m.yazar_id
                          WHERE m.id=?""", (mid,)).fetchone()
        tekrar = (m["yazar_id"], " ".join(normal(x["metin"]) for x in ikili))
        if tekrar in gorulen:
            continue
        gorulen.add(tekrar)
        secili.append((not bitisik, -kapsama, DONEM_SIRA.get(m["donem"], 9), m["yazar"] or "", mid, ikili[0]["sira"], m, ikili, kapsama))
    secili.sort(key=lambda x: x[:6])
    if not secili and anlamsal and anlam.hazir():
        yol = "anlam"
        aday = {r[0] for r in db.execute(f"SELECT s.id FROM satir s JOIN metin m ON m.id=s.metin_id WHERE 1=1{ek}", arg)} if ek else None
        for sid, p in anlam.benzer(metin, "satir", 15, aday):
            s = db.execute("SELECT * FROM satir WHERE id=?", (sid,)).fetchone()
            m = db.execute("""SELECT m.*, COALESCE(y.gorunen, y.ad) AS yazar, y.yasam FROM metin m LEFT JOIN yazar y ON y.id=m.yazar_id
                              WHERE m.id=?""", (s["metin_id"],)).fetchone()
            secili.append((0, -p, 0, "", 0, 0, m, beyit_satirlari(db, s["metin_id"], s["kita"], s["sira"]), p))
    out = []
    b = (max(1, sayfa) - 1) * boyut
    for x in secili[b:b + boyut]:
        m, ikili = x[6], x[7]
        out.append({"dizeler": [{"metin": s["metin"], "vurgu": vurgula(s["metin"], jet, formlar, esnek) if yol == "metin" else [],
                                 "ceviri": s["ceviri"], "eski_yazi": s["eski_yazi"]} for s in ikili],
                    "metin_id": m["id"], "sira": ikili[0]["sira"], "siir": m["sayfa"].split("/")[-1], "eser": m["eser"],
                    "tarih": m["tarih"] or _eser_tarihi(db, m["yazar_id"], m["eser"]), "yazar": m["yazar"], "yazar_id": m["yazar_id"],
                    "yasam": m["yasam"], "donem": m["donem"], "gelenek": m["gelenek"], "url": m["url"], "kapsama": round(x[8], 2)})
    return {"sorgu": metin, "toplam": len(secili), "satirlar": out, "sayfa": sayfa, "boyut": boyut, "yol": yol}
