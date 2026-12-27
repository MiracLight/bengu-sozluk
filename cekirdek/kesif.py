"""Bengü — keşif: kelimenin yüzyıllardaki yolculuğu, birlikte anıldığı kelimeler, şairin söz varlığı.

Bütün sonuçlar eldeki edebî metin derleminden sayılır; yorum ya da tahmin içermez. Yüzyıllar arası karşılaştırma, dönemlerin
metin miktarı çok farklı olduğundan ham sayıyla değil "on bin kelimede kaç kez" oranıyla yapılır.
"""
import math
import re

from . import oneri, siir
from .bellek import cekimli, derlem
from .normal import normal

_KELIME = re.compile(r"[A-Za-zÇĞİÖŞÜçğıöşüÂÎÛâîûÊêÔôÑñŊŋ]+(?:[-'’][A-Za-zÇĞİÖŞÜçğıöşüÂÎÛâîûÊê]+)*")


def _dize(db, d, sid):
    """Satır, varsa beytin öteki dizesi ve künyesi."""
    es = d.satir_es[sid]
    # Bazı yayınlarda beyit numarası dizenin başına yazılmış ("2660 Vasldan çün…")
    metin = {r[0]: re.sub(r"^\d+[.)]?\s+", "", r[1]) for r in db.execute("SELECT id, metin FROM satir WHERE id IN (?,?)", (sid, es))}
    mid = d.satir_metin[sid]
    eser = db.execute("SELECT eser FROM metin WHERE id=?", (mid,)).fetchone()
    y = d.yazar.get(d.satir_yazar(sid)) or {}
    return {"dizeler": [metin[i] for i in sorted(metin)], "yazar": y.get("ad"), "yazar_id": y.get("id"), "yuzyil": y.get("yy"),
            "eser": eser[0] if eser else None, "metin_id": mid}


# ---------- Kelimenin yolculuğu ----------
def yolculuk(db, baslik):
    """{toplam, yuzyillar: [{yy, sayi, oran, toplam}], ilk, son, sairler, soyleyisler, tarihsiz}"""
    n = normal(baslik)
    d = derlem(db)
    ids = d.satirlar(db, n) if n in d.no and d.no[n] not in d.belirsiz else []
    if len(ids) < 3:
        return None
    yazar_say, yuzyil = {}, {}
    for sid in ids:
        yid = d.satir_yazar(sid)
        yazar_say[yid] = yazar_say.get(yid, 0) + 1
    for yid, s in yazar_say.items():
        yy = (d.yazar.get(yid) or {}).get("yy")
        yuzyil[yy] = yuzyil.get(yy, 0) + s
    tarihsiz = yuzyil.pop(None, 0)
    toplam = d.yuzyil_toplam()
    liste = [{"yy": yy, "sayi": yuzyil.get(yy, 0), "toplam": toplam[yy], "oran": round(yuzyil.get(yy, 0) * 10000 / toplam[yy], 2)}
             for yy in sorted(toplam)]
    tarihli = [sid for sid in ids if (d.yazar.get(d.satir_yazar(sid)) or {}).get("yy")]
    ilk = min(tarihli, key=lambda s: (d.yazar[d.satir_yazar(s)]["yy"], _olum(d.yazar[d.satir_yazar(s)]), s), default=None)
    sayimlar = d.yazar_sayimlari()
    genel = len(ids) / max(1, len(d.jeton))
    sairler = []
    for yid, s in yazar_say.items():
        y, kelime = d.yazar.get(yid), sum(sayimlar[yid].values())
        if y and s >= 3 and kelime >= 200:
            # Beklenenden kaç kat çok: az metinli şairlerde şişmesin diye 300 kelimelik ortalama metinle yumuşatılır
            kat = (s + 300 * genel) / (kelime + 300) / genel
            sairler.append({"id": yid, "ad": y["ad"], "yy": y["yy"], "sayi": s, "oran": round(s * 10000 / kelime, 1), "kat": round(kat, 1)})
    sairler.sort(key=lambda x: (-x["kat"], -x["sayi"]))
    return {"baslik": baslik, "toplam": len(ids), "yazar": len(yazar_say), "yuzyillar": liste, "tarihsiz": tarihsiz,
            "ilk": _dize(db, d, ilk) if ilk else None, "sairler": [x for x in sairler if x["kat"] >= 1.2][:8],
            "soyleyisler": soyleyisler(db, n, ids)}


def _olum(y):
    yil = re.findall(r"\d{3,4}", y["yasam"] or "")
    return int(yil[-1]) if yil else 9999


def soyleyisler(db, n, ids, en_cok=10):
    """Kelimenin en çok geçtiği ikili söyleyişler ("gönül gözü", "ah etmek"): en az 3 kez ve en az 2 ayrı metinde."""
    d, sayac = derlem(db), {}
    bicim = {n} | {r[0] for r in db.execute("SELECT norm FROM cekim WHERE lemma=?", (n,))} | {*d.bicim.get(n, ())}
    bosluk = {d.kelime[k] for k in d.durak}
    for i in range(0, min(len(ids), 6000), 500):
        parca = ids[i:i + 500]
        for sid, metin in db.execute(f"SELECT id, metin FROM satir WHERE id IN ({','.join('?' * len(parca))})", parca):
            k = [normal(x) for x in _KELIME.findall(metin)]
            for a, b in zip(k, k[1:]):
                es, yer = (b, 0) if a in bicim else (a, 1)
                if (a in bicim) != (b in bicim) and es not in bosluk and len(es) > 2:
                    # "deli gönül", "deli gönlüm": öteki kelime ve yeri aynıysa bir söyleyiştir; en sık biçimiyle gösterilir
                    s = sayac.setdefault((es, yer), [0, set(), {}])
                    s[0] += 1
                    s[1].add(d.satir_metin[sid])
                    s[2][a + " " + b] = s[2].get(a + " " + b, 0) + 1
    uygun = [(s, len(m), max(b, key=lambda x: (b[x], x))) for s, m, b in sayac.values() if s >= 3 and len(m) >= 2]
    return [{"soz": x[2], "sayi": x[0], "metin": x[1]} for x in sorted(uygun, key=lambda x: (-x[1], -x[0], x[2]))[:en_cok]]


# ---------- Kelime haritası ----------
def _beyitler(d, ids):
    return {min(s, d.satir_es[s] or s) for s in ids}


def _yakinlik(ortak, a, b, toplam):
    """Normalleştirilmiş noktasal karşılıklı bilgi: 0 bağımsız, 1 hep birlikte."""
    return math.log(ortak * toplam / (a * b)) / -math.log(ortak / toplam) if ortak else 0


def harita(db, baslik, en_cok=14):
    """Kelimenin aynı beyitte birlikte anıldığı kelimeler ve sözlükteki ilişkileri:
    {merkez, dugumler: [{ad, tip, sayi, yakinlik, anlam}], baglar: [[i, j, yakinlik]], beyit}"""
    n = normal(baslik)
    if not n:
        return None
    d = derlem(db)
    ids = d.satirlar(db, n) if n in d.no and d.no[n] not in d.belirsiz and d.no[n] not in d.durak else []
    beyitler = _beyitler(d, ids)
    toplam = d.satir_sayisi * 0.55  # beyit sayısının yaklaşık değeri (dizelerin çoğu ikişerli)
    kendi = d.no.get(n)
    ortak = {}
    for b in beyitler:
        yid = d.satir_yazar(b)
        for k in {*d.satir_kelimeleri(b), *(d.satir_kelimeleri(d.satir_es[b]) if d.satir_es[b] else ())}:
            if k != kendi and k not in d.durak and k not in d.belirsiz:
                o = ortak.setdefault(k, {})
                o[yid] = o.get(yid, 0) + 1
    adaylar = []
    for k, yazarlar in ortak.items():
        # Aynı şairin nakaratı ya da redifi tek başına bağ kurmasın: bir şairden en çok 3 beyit sayılır
        s, ad = sum(min(3, v) for v in yazarlar.values()), d.kelime[k]
        if s >= 4 and len(yazarlar) >= 3 and len(ad) >= 3 and d.siklik[k] >= 8 and not _ayni_kok(n, ad):
            y = _yakinlik(s, len(beyitler), d.siklik[k], toplam)
            if y > 0.12:
                adaylar.append((y * math.sqrt(math.log(1 + s)), y, s, k))
    adaylar.sort(reverse=True)
    dugumler = []
    for _, y, s, k in adaylar:
        ad = d.kelime[k]
        if len(dugumler) >= en_cok:
            break
        if not cekimli(db, ad) and not any(_ayni_kok(ad, x["norm"]) for x in dugumler) and _madde_mi(db, ad):
            dugumler.append({"norm": ad, "tip": "birlikte", "sayi": sum(ortak[k].values()), "yakinlik": round(y, 3)})
    kumeler = [_beyitler(d, d.satirlar(db, x["norm"])) for x in dugumler]
    baglar = []
    for i in range(len(dugumler)):
        for j in range(i + 1, len(dugumler)):
            o = len(kumeler[i] & kumeler[j])
            y = _yakinlik(o, len(kumeler[i]), len(kumeler[j]), toplam) if o >= 4 else 0
            if y >= 0.16:
                baglar.append([i, j, round(y, 3)])
    # Sözlük ilişkileri: eş ve zıt anlamlılar, türevler
    var = {x["norm"] for x in dugumler} | {n}
    for tip, sinir in (("eş anlamlı", 6), ("zıt anlamlı", 3), ("türev", 6)):
        for (b,) in db.execute("""SELECT DISTINCT i.baslik FROM ilgili i JOIN kayit k ON k.id=i.kayit_id
                                  WHERE k.norm=? AND i.tip=? AND k.tur!='özel ad' LIMIT 40""", (n, tip)):
            bn = normal(b)
            if bn in var or not bn or sinir <= 0 or not db.execute("SELECT 1 FROM kayit WHERE norm=? LIMIT 1", (bn,)).fetchone():
                continue
            var.add(bn)
            sinir -= 1
            dugumler.append({"norm": bn, "tip": tip, "sayi": None, "yakinlik": None})
    if len(dugumler) < 3:
        return None
    o = oneri._ozetler(db, [x["norm"] for x in dugumler])
    for x in dugumler:
        oz = o.get(x.pop("norm")) or {}
        x["ad"], x["anlam"], x["osmanli"] = oz.get("baslik"), oz.get("anlam"), oz.get("osmanli")
    return {"merkez": baslik, "dugumler": dugumler, "baglar": sorted(baglar, key=lambda b: -b[2])[:24], "beyit": len(beyitler)}


def _madde_mi(db, norm):
    """Sözlükte özel ad ve ek dışında bir maddesi var mı?"""
    return bool(db.execute("SELECT 1 FROM kayit WHERE norm=? AND +tur NOT IN ('özel ad','ek','kısaltma') AND baslik NOT LIKE '-%' LIMIT 1", (norm,)).fetchone())


def _ayni_kok(a, b):
    """Aynı kelimenin ekli ya da türemiş biçimi olabilir: ilk 4 harf (kısa kelimede kısa olanın bütünü) ortak."""
    kisa = min(len(a), len(b), 4)
    return a[:kisa] == b[:kisa] if min(len(a), len(b)) >= 3 else a == b


# ---------- Şairin söz varlığı ----------
def _koken_dizini(db, d):
    """Derlemde geçen kelimelerin kökeni (sözlükte tek ve belirli olanlar); derlem başına bir kez."""
    if not hasattr(d, "koken"):
        koken = {}
        for norm, k in db.execute("SELECT norm, koken FROM kayit WHERE koken IN ('T','Ar','Fa') AND tur!='özel ad'"):
            koken.setdefault(norm, set()).add(k)
        d.koken = {d.no[n]: next(iter(k)) for n, k in koken.items() if len(k) == 1 and n in d.no}
        d.koken.update({k: "T" for k, n in enumerate(d.kelime) if k not in d.koken and n.endswith(("mak", "mek"))})
    return d.koken


def _oranlar(koken, sayim):
    say = {"T": 0, "Ar": 0, "Fa": 0}
    for k, s in sayim.items():
        if k in koken:
            say[koken[k]] += s
    t = sum(say.values())
    return {a: round(b * 100 / t, 1) for a, b in say.items()} if t >= 100 else None


def soz_varligi(db, yid):
    """Şairin derlemdeki söz varlığı: {kelime, farkli, koken, koken_genel, ayirt, sik, yalniz, vezinler, yakin}"""
    d = derlem(db)
    sayimlar = d.yazar_sayimlari()
    sayim = sayimlar.get(yid)
    if not sayim or sum(sayim.values()) < 150:
        return None
    toplam, koken = sum(sayim.values()), _koken_dizini(db, d)
    gelenek = (d.yazar.get(yid) or {}).get("gelenek")
    ayni = {}
    for y, s in sayimlar.items():
        if y != yid and (d.yazar.get(y) or {}).get("gelenek") == gelenek:
            for k, v in s.items():
                ayni[k] = ayni.get(k, 0) + v
    # Ayırt edici kelimeler: derlemin bütününe göre log-olasılık oranı, sık kelimeye doğru yumuşatılmış z puanı
    gecme = d.durak | d.belirsiz | {d.no[x] for x in normal((d.yazar.get(yid) or {}).get("ad") or "").split() if x in d.no}  # mahlas
    N, puan = len(d.jeton), []
    for k, s in sayim.items():
        if s < 4 or k in gecme or len(d.kelime[k]) < 3:
            continue
        g = d.siklik[k]
        on = 200 * g / N  # önsel: derlem genelindeki sıklık
        fark = math.log((s + on) / (toplam + 200 - s - on)) - math.log((g - s + on) / (N - toplam + 200 - g + s - on))
        puan.append((fark / math.sqrt(1 / (s + on) + 1 / (g - s + on)), k))
    puan.sort(reverse=True)

    def sec(sirali, n):
        out = []
        for k in sirali:
            ad = d.kelime[k]
            if not cekimli(db, ad) and not any(_ayni_kok(ad, x["ad"]) for x in out):
                out.append({"ad": ad, "sayi": sayim[k]})
            if len(out) >= n:
                break
        return out
    ayirt = sec([k for p, k in puan if p > 1.5], 16)
    sik = sec([k for k in sorted(sayim, key=lambda k: -sayim[k]) if k not in gecme and len(d.kelime[k]) >= 3], 12)
    yalniz = sec([k for k in sorted(sayim, key=lambda k: (-sayim[k], d.kelime[k])) if sayim[k] >= 2 and d.siklik[k] == sayim[k] and len(d.kelime[k]) >= 4], 12)
    o = oneri._ozetler(db, list(dict.fromkeys(x["ad"] for x in ayirt + sik + yalniz)))
    for x in ayirt + sik + yalniz:
        oz = o.get(x["ad"])
        if oz:
            x["ad"], x["anlam"] = oz["baslik"], oz["anlam"]
    return {"id": yid, "kelime": toplam, "farkli": len(sayim), "koken": _oranlar(koken, sayim), "koken_genel": _oranlar(koken, ayni),
            "gelenek": gelenek, "ayirt": ayirt, "sik": sik, "yalniz": yalniz, "vezinler": vezinler(db, yid), "yakin": yakin_sairler(d, yid)}


def vezinler(db, yid, en_cok=80):
    """Şairin şiirlerinde en çok görülen ölçüler: şiir başına ilk 8 dize ölçülür."""
    sayac, n = {}, 0
    for (mid,) in db.execute("SELECT id FROM metin WHERE yazar_id=? ORDER BY id LIMIT ?", (yid, en_cok)):
        dizeler = [r[0] for r in db.execute("SELECT metin FROM satir WHERE metin_id=? AND kita>0 ORDER BY sira LIMIT 8", (mid,))]
        if len(dizeler) < 4 or max(map(len, dizeler)) > 90:
            continue
        v = siir.siir_vezni(dizeler)
        n += 1
        if v["tur"] != "serbest" and v["guven"] >= 0.6:
            sayac[(v["tur"], v["ad"])] = sayac.get((v["tur"], v["ad"]), 0) + 1
    liste = [{"tur": t, "ad": a, "sayi": s} for (t, a), s in sorted(sayac.items(), key=lambda x: -x[1]) if s > 1 or n < 10][:6]
    return {"siir": n, "liste": liste} if n >= 3 and liste else None


def yakin_sairler(d, yid, en_cok=5):
    """Söz varlığı en çok benzeyen şairler (en az 400 kelimelik metni olanlar).

    Her şair, derlem geneline göre daha çok kullandığı 300 kelimeyle temsil edilir; böylece metni uzun olan şair herkese
    yakın çıkmaz. Benzerlik bu ağırlıkların kosinüsüdür."""
    if not hasattr(d, "vektor"):
        N, vektor = len(d.jeton), {}
        for y, s in d.yazar_sayimlari().items():
            t = sum(s.values())
            if t < 400 or str(y).startswith("anonim"):
                continue
            v = {}
            for k, x in s.items():
                kat = (x + 1) / (t + 1 + N / (d.siklik[k] + 1)) * N / d.siklik[k]
                if x >= 2 and kat > 1.3 and k not in d.durak and k not in d.belirsiz:
                    v[k] = math.log(kat) * math.sqrt(math.log(1 + x))
            en = sorted(v, key=lambda k: -v[k])[:300]
            boy = math.sqrt(sum(v[k] ** 2 for k in en)) or 1
            vektor[y] = {k: v[k] / boy for k in en}
        d.vektor = vektor
    v = d.vektor.get(yid)
    if not v:
        return []
    benzer = sorted(((sum(x * w[k] for k, x in v.items() if k in w), y) for y, w in d.vektor.items() if y != yid), reverse=True)[:en_cok]
    return [{"id": y, "ad": d.yazar[y]["ad"], "yy": d.yazar[y]["yy"], "benzerlik": round(b, 3)} for b, y in benzer if b > 0.05]
