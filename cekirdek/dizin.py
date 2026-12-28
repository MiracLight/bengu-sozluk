"""Bengü — derlem taraması: bir kelimenin edebî metinlerdeki her geçişi, bağlamıyla (bağlamlı dizin, KWIC).

Tanık bölümünden farkı araştırma için olmasıdır: her geçiş ayrı satırdır, sonuçlar sıralanır, süzülür ve tablo olarak indirilir;
sıklık, dönemlerin metin miktarı farklı olduğundan "on bin kelimede kaç kez" oranıyla da verilir. Aynı yazarın birden çok sayfada
yinelenen satırı bir kez sayılır (kelime toplamlarında da); böylece sayı ile oran aynı ölçüye dayanır.

Yazım: "gönül" bütün çekimleriyle (gönlüm, gönülden) ve eski yazılışlarıyla aranır; tam=True yalnız yazılan biçimi, sondaki yıldız
(gönl*) o harflerle başlayan her biçimi getirir. Birden çok kelime (gönül gözü) art arda aranır.
"""
import math
import re
import sqlite3
import threading

from . import arama, bellek
from .kesif import _KELIME, _olum
from .normal import ascii_, normal

AZAMI = 5000  # bir taramada gösterilen ve indirilen en çok satır
PENCERE = 4  # eşdizim: kelimenin iki yanındaki kaç kelimeye bakılır
BAGLAM = 90  # iki yanda gösterilen en çok harf
_kilit = threading.Lock()


def toplamlar(db):
    """{(yazar_id, gelenek): derlemdeki kelime sayısı}; yinelenen satırlar bir kez sayılır. İlk çağrıda kurulur (~1 sn)."""
    d = bellek.derlem(db)
    with _kilit:
        if getattr(d, "kelime_toplam", None) is None:
            out, gorulen = {}, set()
            for mid, metin in db.execute("SELECT metin_id, metin FROM satir ORDER BY id"):
                yid, k = d.metin_yazar[mid], _KELIME.findall(metin)
                iz = hash((yid, " ".join(k).lower()))
                if iz not in gorulen:
                    gorulen.add(iz)
                    a = (yid, d.metin_gelenek[mid])
                    out[a] = out.get(a, 0) + len(k)
            d.kelime_toplam = out
        return d.kelime_toplam


def _fts(db, ifade):
    try:
        return [r[0] for r in db.execute("SELECT rowid FROM satir_fts WHERE satir_fts MATCH ? ORDER BY rowid", (ifade,))]
    except sqlite3.OperationalError:
        return []


def _aranan(db, sorgu, tam):
    """(satır kimlikleri, eşleşme işlevi(normal kelimeler, i) -> i'den başlayan eşleşmenin kelime sayısı ya da 0, eklenen eski yazılışlar)"""
    yildiz = sorgu.rstrip().endswith("*")
    kelimeler = [normal(m.group(0)) for m in _KELIME.finditer(sorgu)]
    kelimeler = [k for k in kelimeler if k]
    if not kelimeler:
        return [], None, []
    asc = [ascii_(k) for k in kelimeler]
    if len(kelimeler) > 1 or yildiz or tam:
        ifade = " + ".join(f'"{j}"' for a in asc for j in a.split())
        acik = yildiz or not tam  # son kelime ekli olabilir: "gönül gözü" → gönül gözün
        n = len(kelimeler)

        def esles(l, i):
            p = l[i:i + n]
            return n if len(p) == n and p[:-1] == kelimeler[:-1] and (p[-1].startswith(kelimeler[-1]) if acik else p[-1] == kelimeler[-1]) else 0
        return _fts(db, ifade + ("*" if acik else "")), esles, []
    n = kelimeler[0]
    d = bellek.derlem(db)
    formlar = {n, *d.bicim.get(n, ())} | {r[0] for r in db.execute("SELECT norm FROM cekim WHERE lemma=? OR lemma=?", (sorgu.strip(), n))}
    ids = d.satirlar(db, n)
    ek = {sid: v for sid, v in arama._bicim_satirlari(db, arama._diger_bicimler(db, sorgu.strip(), n, kendisi=not ids)).items() if sid not in set(ids)}
    eski = set()
    for _, eslesen in ek.values():
        eski |= eslesen
    eski -= formlar
    return ids + sorted(ek), lambda l, i: 1 if l[i] in formlar or l[i] in eski else 0, sorted(eski)


def _kirp(s, sol):
    """Bağlamı kelime ortasından bölmeden kısaltır."""
    if len(s) <= BAGLAM:
        return s
    return "… " + s[-BAGLAM:].split(" ", 1)[-1] if sol else s[:BAGLAM].rsplit(" ", 1)[0] + " …"


def _gecisler(db, sorgu, tam):
    ids, esles, eski = _aranan(db, sorgu, tam)
    d, out, gorulen = bellek.derlem(db), [], set()
    ids = sorted(set(ids))
    for b in range(0, len(ids), 900):
        parca = ids[b:b + 900]
        for r in db.execute(f"SELECT id, metin_id, sira, metin FROM satir WHERE id IN ({','.join('?' * len(parca))}) ORDER BY id", parca):
            yid = d.metin_yazar[r["metin_id"]]
            km = list(_KELIME.finditer(r["metin"]))
            norm = [normal(m.group(0)) for m in km]
            iz = (yid, " ".join(norm))
            if iz in gorulen:
                continue
            gorulen.add(iz)
            i = 0
            while i < len(norm):
                boy = esles(norm, i)
                if boy:
                    out.append({"sid": r["id"], "metin_id": r["metin_id"], "sira": r["sira"], "yazar_id": yid, "metin": r["metin"],
                                "bas": km[i].start(), "son": km[i + boy - 1].end(), "norm": norm, "i": i, "boy": boy})
                i += boy or 1
    return out, eski


def _esdizim(db, d, gecis):
    """Kelimenin yakınında beklenenden çok geçenler: en az 3 kez ve 2 ayrı yazarda; logDice yakınlığına göre."""
    say, yazar, ham = {}, {}, {}
    for g in gecis:
        l, i, boy = g["norm"], g["i"], g["boy"]
        for k in {*l[max(0, i - PENCERE):i], *l[i + boy:i + boy + PENCERE]}:
            if len(k) > 2:
                ham.setdefault(k, []).append(g["yazar_id"])
    bicimler, kok = list(ham), {}
    for b in range(0, len(bicimler), 900):
        parca = bicimler[b:b + 900]
        for n, lemma in db.execute(f"SELECT norm, lemma FROM cekim WHERE norm IN ({','.join('?' * len(parca))}) ORDER BY rowid DESC", parca):
            kok[n] = normal(lemma)
    for k, y in ham.items():
        a = kok.get(k, k)
        say[a] = say.get(a, 0) + len(y)
        yazar.setdefault(a, set()).update(y)
    kendi = {kok.get(x, x) for g in gecis[:200] for x in g["norm"][g["i"]:g["i"] + g["boy"]]}
    out = []
    for k, s in say.items():
        no = d.no.get(k)
        if s < 3 or len(yazar[k]) < 2 or k in kendi or k in bellek.DURAK or no is None:
            continue
        f = max(d.siklik[no], s)
        out.append({"kelime": k, "sayi": s, "yazar": len(yazar[k]), "yakinlik": round(14 + math.log2(2 * s / (len(gecis) + f)), 1)})
    return sorted(out, key=lambda x: (-x["yakinlik"], -x["sayi"], x["kelime"]))[:30]


def tara(db, sorgu, tam=False, yazar="", gelenek="", yuzyil="", sirala="tarih", sayfa=1, boyut=50, hepsi=False):
    sorgu = (sorgu or "")[:80]
    d = bellek.derlem(db)
    gecis, eski = _gecisler(db, sorgu, tam)
    toplam = toplamlar(db)
    gelenekler = {}
    for g in gecis:
        x = d.metin_gelenek[g["metin_id"]] or ""
        gelenekler[x] = gelenekler.get(x, 0) + 1
    if gelenek:
        gecis = [g for g in gecis if d.metin_gelenek[g["metin_id"]] == gelenek]
        toplam = {a: n for a, n in toplam.items() if a[1] == gelenek}
    yy = lambda yid: (d.yazar.get(yid) or {}).get("yy")  # noqa: E731
    # Sıklık: yüzyıl ve yazar başına geçiş, metin miktarı ve on bin kelimedeki oran
    yazar_kelime, yy_kelime, yazar_say, yy_say, yy_yazar = {}, {}, {}, {}, {}
    for (yid, _), n in toplam.items():
        yazar_kelime[yid] = yazar_kelime.get(yid, 0) + n
        yy_kelime[yy(yid)] = yy_kelime.get(yy(yid), 0) + n
    for g in gecis:
        y = g["yazar_id"]
        yazar_say[y] = yazar_say.get(y, 0) + 1
        yy_say[yy(y)] = yy_say.get(yy(y), 0) + 1
        yy_yazar.setdefault(yy(y), set()).add(y)
    oran = lambda s, n: round(s * 10000 / n, 2) if n else 0  # noqa: E731
    yuzyillar = [{"yy": k, "sayi": yy_say.get(k, 0), "kelime": n, "oran": oran(yy_say.get(k, 0), n), "yazar": len(yy_yazar.get(k, ()))}
                 for k, n in sorted(yy_kelime.items(), key=lambda x: x[0] or 99)]
    yazarlar = [{"id": k, "ad": (d.yazar.get(k) or {}).get("ad") or k, "yy": yy(k), "sayi": s, "kelime": yazar_kelime.get(k, 0), "oran": oran(s, yazar_kelime.get(k, 0))}
                for k, s in sorted(yazar_say.items(), key=lambda x: (-x[1], x[0] or ""))]
    genel = {"sayi": len(gecis), "kelime": sum(toplam.values()), "oran": oran(len(gecis), sum(toplam.values())), "yazar": len(yazar_say)}
    secili = [g for g in gecis if (not yazar or g["yazar_id"] == yazar) and (not yuzyil or str(yy(g["yazar_id"]) or "yok") == yuzyil)]
    sira = {"sol": lambda g: ([*reversed(g["norm"][:g["i"]])][:4], g["sid"]), "sag": lambda g: (g["norm"][g["i"] + g["boy"]:][:4], g["sid"]),
            "bicim": lambda g: (g["norm"][g["i"]:g["i"] + g["boy"]], g["sid"])}.get(
        sirala, lambda g: (yy(g["yazar_id"]) or 99, _olum(d.yazar.get(g["yazar_id"]) or {"yasam": ""}), g["yazar_id"] or "", g["sid"]))
    secili.sort(key=sira)
    esdizim = _esdizim(db, d, secili)
    adet = len(secili)
    secili = secili[:AZAMI]
    if not hepsi:
        secili = secili[(max(1, sayfa) - 1) * boyut:][:boyut]
    return {"sorgu": sorgu, "tam": bool(tam), "toplam": adet, "genel": genel, "sayfa": 1 if hepsi else sayfa, "boyut": AZAMI if hepsi else boyut, "azami": AZAMI,
            "eski": eski[:12], "yuzyillar": yuzyillar, "yazarlar": yazarlar, "gelenekler": gelenekler, "esdizim": esdizim,
            "satirlar": _baglam(db, d, secili)}


def _baglam(db, d, gecis):
    """Gösterilecek satırlara iki yandaki dizeyi ve künyeyi ekler."""
    if not gecis:
        return []
    mids = sorted({g["metin_id"] for g in gecis})
    eser, komsu = {}, {}
    for b in range(0, len(mids), 900):
        parca = mids[b:b + 900]
        for r in db.execute(f"SELECT id, sayfa, eser, url FROM metin WHERE id IN ({','.join('?' * len(parca))})", parca):
            eser[r[0]] = (bellek.metin_adi(r[1], r[2]), r[2], r[3])
    kimlik = sorted({s for g in gecis for s in (g["sid"] - 1, g["sid"], g["sid"] + 1)})
    for b in range(0, len(kimlik), 900):
        parca = kimlik[b:b + 900]
        komsu.update({r[0]: (r[1], r[2], r[3]) for r in db.execute(
            f"SELECT id, metin_id, kita, metin FROM satir WHERE id IN ({','.join('?' * len(parca))})", parca)})
    out = []
    for g in gecis:
        s, y = g["sid"], d.yazar.get(g["yazar_id"]) or {}
        ayni = lambda k: k in komsu and komsu[k][:2] == komsu[s][:2]  # noqa: E731,B023  aynı metnin aynı kıtası
        sol = re.sub(r"^\d+[.)]?\s+", "", g["metin"][:g["bas"]])
        sag = g["metin"][g["son"]:]
        if ayni(s - 1) and len(sol) < BAGLAM:
            sol = komsu[s - 1][2] + " / " + sol
        if ayni(s + 1) and len(sag) < BAGLAM:
            sag = sag + " / " + komsu[s + 1][2]
        ad, kitap, url = eser[g["metin_id"]]
        out.append({"sol": _kirp(sol, True), "kelime": g["metin"][g["bas"]:g["son"]], "sag": _kirp(sag, False), "yazar": y.get("ad"), "yazar_id": g["yazar_id"],
                    "yy": y.get("yy"), "metin_id": g["metin_id"], "sira": g["sira"], "siir": ad, "eser": kitap if kitap != ad else None, "url": url})
    return out
