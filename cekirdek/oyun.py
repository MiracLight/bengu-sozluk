"""Bengü — oyunlar: Kelime Avı, Eksik Kelime, Kimin Dizesi, Vezni Bul, Sanatı Bul.

Sorular elle yazılmış bir listeden değil, sözlükten ve edebî metin derleminden üretilir; her oyunda yenileri gelir.
"""
import datetime
import random
import re

from . import siir
from .bellek import cekimli, derlem
from .normal import kucuk, normal

BASLANGIC = datetime.date(2026, 1, 1)
UZUNLUK = 5
_HARF = re.compile(r"^[abcçdefgğhıijklmnoöprsştuüvyz]+$")
_KELIME = re.compile(r"[A-Za-zÇĞİÖŞÜçğıöşüÂÎÛâîûÊê]+")
_UNLU = "aeıioöuüâîûê"


# ---------- Kelime Avı ----------
_EKLI = re.compile(r"(?:[ıiuü][nm]|[ıiuü]m[ae]|[ae]m|(?<=[aeıioöuü])[yn][ae]|(?<=er)de)$")
_GONDERME = re.compile(r"(?:sözcüğünün|kelimesinin|eyleminin|fiilinin|adının|maddesine|yazılışı|yazımı|bkz)")


def _hedefler(db, d):
    """Beş harfli, metinlerde sık geçen, Türkçe tanımlı ve yalın kelimeler; sırası sabit biçimde karıştırılmış."""
    if not hasattr(d, "av_kelimeleri"):
        uygun, ele = set(), set()
        for n, tur, dil, kaynak, anl in db.execute(f"""SELECT k.norm, k.tur, k.aciklama_dili, k.kaynak_id,
                (SELECT metin FROM anlam WHERE kayit_id=k.id ORDER BY sira LIMIT 1) FROM kayit k WHERE length(k.norm)={UZUNLUK}"""):
            if tur == "özel ad" or (anl and _GONDERME.search(anl)):
                ele.add(n)  # özel ad, çekimli biçim ya da başka yazılışa gönderme
            elif tur == "kelime" and dil == "tr" and kaynak in ("trwikt", "bengu") and anl:
                uygun.add(n)
        liste = []
        for n in sorted(uygun - ele):
            k = d.no.get(n)
            if k is None or d.siklik[k] < 25 or k in d.durak or k in d.belirsiz or not _HARF.match(n) or cekimli(db, n) or \
                    n[-1] in "bd":  # eski yazım: taleb, derd
                continue
            ek = _EKLI.search(n)
            if ek and d.no.get(n[:ek.start()]) is not None:  # kol-un, el-ime, ora-ya
                continue
            liste.append(n)
        random.Random(1907).shuffle(liste)
        d.av_kelimeleri = liste
    return d.av_kelimeleri


def av_bilgi(db):
    """Bugünün oyun numarası ve kelime sayısı. Numara gün sayısıdır; serbest oyunda arayüz 100000 ve üstünü kullanır."""
    return {"gun": (datetime.date.today() - BASLANGIC).days + 1, "uzunluk": UZUNLUK, "kelime": len(_hedefler(db, derlem(db))), "hak": 6}


def _hedef(db, no):
    liste = _hedefler(db, derlem(db))
    if not liste:
        return None
    return liste[(no - 1) % len(liste)] if no < 100000 else random.Random(no).choice(liste)


def av_tahmin(db, no, tahmin):
    """{gecerli, renk: ["yer"|"var"|"yok"], dogru} — sözlükte olmayan kelime hak götürmez."""
    hedef, t = _hedef(db, no), kucuk((tahmin or "").strip())
    if not hedef or len(t) != len(hedef) or not _HARF.match(t):
        return {"gecerli": False, "neden": f"{UZUNLUK} harfli bir kelime yazın."}
    if t != hedef and not db.execute("SELECT 1 FROM kayit WHERE norm=? LIMIT 1", (t,)).fetchone() and \
            not db.execute("SELECT 1 FROM cekim WHERE norm=? LIMIT 1", (t,)).fetchone():
        return {"gecerli": False, "neden": "Bu kelime sözlükte yok."}
    renk, kalan = ["yok"] * len(t), []
    for i, (a, b) in enumerate(zip(t, hedef)):
        if a == b:
            renk[i] = "yer"
        else:
            kalan.append(b)
    for i, a in enumerate(t):
        if renk[i] == "yok" and a in kalan:
            renk[i] = "var"
            kalan.remove(a)
    return {"gecerli": True, "renk": renk, "dogru": t == hedef, **(av_cevap(db, no) if t == hedef else {})}


def av_cevap(db, no):
    """Oyun bitince: kelime, anlamı ve geçtiği bir beyit."""
    from . import kesif, oneri
    hedef = _hedef(db, no)
    if not hedef:
        return None
    o = oneri._ozetler(db, [hedef]).get(hedef) or {}
    d = derlem(db)
    ids = derlem(db).satirlar(db, hedef)
    zar = random.Random(no)
    for _ in range(40 if ids else 0):
        x = kesif._dize(db, d, zar.choice(ids))
        if len(x["dizeler"]) == 2 and x["yazar"] and all(12 < len(m) < 90 for m in x["dizeler"]):
            return {"kelime": o.get("baslik") or hedef, "anlam": o.get("anlam"), "osmanli": o.get("osmanli"), "tanik": x}
    return {"kelime": o.get("baslik") or hedef, "anlam": o.get("anlam"), "osmanli": o.get("osmanli"), "tanik": None}


# ---------- Dört seçenekli oyunlar ----------
def _beyit(db, d, zar, uygun):
    """Koşula uyan rastgele bir beyit: (satır kimliği, [iki dize], yazar)"""
    from .kesif import _dize
    for _ in range(4000):
        sid = zar.randint(1, d.satir_sayisi)
        es = d.satir_es[sid]
        if not es or es < sid:
            continue
        y = d.yazar.get(d.satir_yazar(sid))
        if not y or not uygun(sid, y):
            continue
        x = _dize(db, d, sid)
        if len(x["dizeler"]) == 2 and all(15 <= len(m) <= 80 and not re.search(r"[0-9:;()\[\]]", m) for m in x["dizeler"]):
            return sid, x
    return None, None


def _secenekle(zar, dogru, yanlislar):
    s = [dogru] + yanlislar
    zar.shuffle(s)
    return {"secenekler": s, "dogru": s.index(dogru)}


def _hece(k):
    return sum(c in _UNLU for c in kucuk(k))


_SIIR = {"Divan", "Tekke", "Halk", "Yeni"}


def eksik_kelime(db, d, zar):
    """Beyitten bir kelime çıkarılır; çeldiriciler aynı hece sayısında ve aynı sesle biten, metinlerde geçen kelimelerdir."""
    for _ in range(30):
        sid, x = _beyit(db, d, zar, lambda s, y: d.metin_gelenek[d.satir_metin[s]] in _SIIR)
        if not x:
            return None
        yer = zar.randint(0, 1)
        kelimeler = [m for m in _KELIME.finditer(x["dizeler"][yer]) if 4 <= len(m.group()) <= 11 and m.group()[0].islower()
                     and d.no.get(normal(m.group())) is not None and d.no[normal(m.group())] not in d.durak
                     and 8 <= d.siklik[d.no[normal(m.group())]] <= 1500
                     and not re.search(r"[-'’]", x["dizeler"][yer][max(0, m.start() - 1):m.end() + 1])]
        if not kelimeler:
            continue
        m = zar.choice(kelimeler)
        dogru, yanlis = kucuk(m.group()), []
        for _ in range(1500):
            sid2 = zar.randint(1, d.satir_sayisi)
            if d.metin_gelenek.get(d.satir_metin[sid2]) != d.metin_gelenek[d.satir_metin[sid]]:
                continue
            satir = db.execute("SELECT metin FROM satir WHERE id=?", (sid2,)).fetchone()[0]
            for a in _KELIME.findall(satir):
                a = kucuk(a)
                k = d.no.get(normal(a))
                if k is not None and k not in d.durak and a[-1] == dogru[-1] and _hece(a) == _hece(dogru) and abs(len(a) - len(dogru)) <= 2 \
                        and a[:3] != dogru[:3] and all(a[:3] != b[:3] for b in yanlis) and d.siklik[k] >= 8 and len(a) >= 4:
                    yanlis.append(a)
                    break
            if len(yanlis) == 3:
                break
        if len(yanlis) < 3:
            continue
        dizeler = list(x["dizeler"])
        dizeler[yer] = dizeler[yer][:m.start()] + "▁▁▁▁" + dizeler[yer][m.end():]
        return {"dizeler": dizeler, "soru": "Boşluğa hangi kelime gelir?", **_secenekle(zar, dogru, yanlis), "tam": x["dizeler"], "kunye": x,
                "madde": normal(m.group())}
    return None


def _sairler(d):
    """Sorulabilecek şairler: kimliği belli ve en az 600 kelimelik metni olanlar."""
    if not hasattr(d, "oyun_sair"):
        s = d.yazar_sayimlari()
        d.oyun_sair = {y for y, v in s.items() if y and not str(y).startswith("anonim") and sum(v.values()) >= 600
                       and (d.yazar.get(y) or {}).get("yy") and d.yazar[y]["gelenek"] in _SIIR}
    return d.oyun_sair


def kimin_dizesi(db, d, zar):
    sairler = _sairler(d)
    if len(sairler) < 4:
        return None
    hedef = zar.choice(sorted(sairler))
    metinler = [m for m, y in d.metin_yazar.items() if y == hedef and d.metin_gelenek[m] in _SIIR]
    ad_kokleri = {n[:5] for n in normal(d.yazar[hedef]["ad"]).split()}
    for _ in range(60 if metinler else 0):
        r = db.execute("SELECT id FROM satir WHERE metin_id=? AND kita>0", (zar.choice(metinler),)).fetchall()
        if not r:
            continue
        sid = zar.choice(r)[0]
        if not d.satir_es[sid] or len(d.satir_kelimeleri(sid)) < 4:
            continue
        from .kesif import _dize
        x = _dize(db, d, sid)
        if len(x["dizeler"]) != 2 or not all(15 <= len(m) <= 80 for m in x["dizeler"]) or \
                any(normal(k)[:5] in ad_kokleri for m in x["dizeler"] for k in _KELIME.findall(m)):  # mahlas yanıtı ele vermesin
            continue
        ayni = sorted(y for y in sairler if y != hedef and d.yazar[y]["gelenek"] == d.yazar[hedef]["gelenek"])
        baska = sorted(y for y in sairler if y != hedef and y not in ayni)
        yanlis = zar.sample(ayni, min(2, len(ayni)))
        yanlis += zar.sample([y for y in baska + ayni if y not in yanlis], 3 - len(yanlis))
        return {"dizeler": x["dizeler"], "soru": "Bu beyit hangi şairin?",
                **_secenekle(zar, d.yazar[hedef]["ad"], [d.yazar[y]["ad"] for y in yanlis]), "kunye": x}
    return None


def vezni_bul(db, d, zar):
    aruz = [k for k in siir.SIK_KALIPLAR]
    metinler = [m for m, g in d.metin_gelenek.items() if g in ("Divan", "Yeni")]
    for _ in range(80 if metinler else 0):
        mid = zar.choice(metinler)
        r = db.execute("SELECT id, metin FROM satir WHERE metin_id=? AND kita>0 ORDER BY sira LIMIT 10", (mid,)).fetchall()
        if len(r) < 4 or any(len(x[1]) > 80 or re.search(r"\d", x[1]) for x in r):
            continue
        v = siir.siir_vezni([x[1] for x in r])
        if v["tur"] != "aruz" or v["guven"] < 0.8 or v["ad"] not in aruz:
            continue
        # Kalıba iki dizesi de tam oturan bir beyit (başlık ya da bozuk dize sorulmasın)
        from .kesif import _dize
        uyum = {s[0]: y["uyum"] or 0 for s, y in zip(r, siir.cozumle("\n".join(s[1] for s in r), db)["dizeler"])}
        uygun = [i for i in uyum if d.satir_es[i] > i and min(uyum[i], uyum.get(d.satir_es[i], 0)) >= 0.7]
        x = _dize(db, d, zar.choice(uygun)) if uygun else None
        if x and len(x["dizeler"]) == 2:
            return {"dizeler": x["dizeler"], "soru": "Bu beyit hangi aruz kalıbıyla yazılmış?",
                    **_secenekle(zar, v["ad"], zar.sample([k for k in aruz if k != v["ad"]], 3)), "kunye": x, "atolye": True}
    return None


_YAKIN_SANAT = [{k[:5] for k in g.split()} for g in (
    "tevriye iham kinaye", "teşbih istiare mecaz alegori", "tezat mukabele paradoks oksimoron", "teşhis intak", "tariz ironi",
    "tekrir akis iştikak cinas reddül", "aliterasyon asonans seci", "telmih iktibas irsal tezmin", "cem tefrik taksim leff tenasüp")]


def sanati_bul(db, d, zar):
    r = db.execute("""SELECT k.baslik, k.alt_tur, o.metin, o.aciklama, o.yazar, o.eser FROM kayit k JOIN ornek o ON o.kayit_id=k.id
                      WHERE k.tur='sanat' AND k.alt_tur IN ('Söz sanatları','Anlam sanatları') AND o.metin IS NOT NULL ORDER BY k.id""").fetchall()
    if len(r) < 4:
        return None
    x = zar.choice(r)
    # Birbirini içeren ya da birbirine çok yakın sanatlar (teşbih ile teşbih-i beliğ, tevriye ile iham) aynı soruda olmasın
    def kok(b):
        k = normal(b).split(" ")[0].split("-")[0][:5]
        return next((i for i, g in enumerate(_YAKIN_SANAT) if k in g), k)
    adlar = sorted({y["baslik"] for y in r if kok(y["baslik"]) != kok(x["baslik"])})
    yanlis, kokler = [], set()
    for b in zar.sample(adlar, len(adlar)):
        if kok(b) not in kokler:
            kokler.add(kok(b))
            yanlis.append(b)
        if len(yanlis) == 3:
            break
    return {"dizeler": x["metin"].split(" / "), "soru": "Bu örnekte öne çıkan söz sanatı hangisidir?", **_secenekle(zar, x["baslik"], yanlis),
            "aciklama": x["aciklama"], "kunye": {"yazar": x["yazar"], "eser": x["eser"]}, "madde": x["baslik"]}


OYUNLAR = {"eksik": eksik_kelime, "sair": kimin_dizesi, "vezin": vezni_bul, "sanat": sanati_bul}


def sorular(db, tur, n=5, tohum=None):
    """Seçilen oyundan n soru (en çok 10); aynı oyunda soru yinelenmez."""
    uret = OYUNLAR.get(tur)
    if not uret:
        return None
    d, zar = derlem(db), random.Random(tohum)
    out, gorulen = [], set()
    for _ in range(max(1, min(10, n)) * 4):
        s = uret(db, d, zar)
        if s and tuple(s["dizeler"]) not in gorulen:
            gorulen.add(tuple(s["dizeler"]))
            out.append(s)
        if len(out) >= max(1, min(10, n)):
            break
    return {"tur": tur, "sorular": out}
