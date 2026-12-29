"""Bengü — arama ve madde sorguları (SQLite üzerinde).

Arama katmanları (puan sırasıyla):
  1. Tam eşleşme (yazım farkları önemsiz: â/a, ḥ/h, ş/s …)
  2. Çekim sözlüğü: "aşkın" → aşk (Vikisözlük'ün çekimli biçimleri)
  3. Kök bulma: sorgunun en uzun madde olan baş kısmı ("gönüllerimizde" → gönül)
  4. Baş kısım eşleşmesi: "gönü" → gönül, gönüllü …
  5. Tam metin: tanımlar ve örnek cümlelerde geçen kelime
"""
import datetime
import difflib
import random
import re
import threading
import sqlite3
import unicodedata
from pathlib import Path

from . import guven, okul
from . import oneri as oneri_
from .normal import normal, ascii_, arap_normal, arap_mi, metin_onar, zayif_anlam, ad_tanimi

VERITABANI = Path(__file__).resolve().parent.parent / "veri" / "bengu.db"
KAYNAK_SIRA = {"bengu": 0, "trwikt": 1, "enwikt-ota": 2, "enwikt-otk": 3}


def baglan():
    if not VERITABANI.is_file():
        raise FileNotFoundError(f"Sözlük veritabanı bulunamadı: {VERITABANI}")
    # as_uri(): boşluk / Türkçe harf / # içeren kurulum yollarında da doğru adres; immutable: kurulum klasörüne hiç yazılmaz
    db = sqlite3.connect(VERITABANI.as_uri() + "?mode=ro&immutable=1", uri=True, check_same_thread=False)
    db.row_factory = sqlite3.Row
    # Dosya belleğe eşlenir (okuma kopyasız), sıralama geçici dosyaları bellekte tutulur, diske hiç yazılmaz
    for ayar in ("mmap_size=1073741824", "cache_size=-16000", "temp_store=MEMORY"):
        db.execute("PRAGMA " + ayar)
    if okul.acik():
        okul.suz(db)  # temp_store değişince geçici tablolar silinir: ondan sonra kurulur
    db.execute("PRAGMA query_only=1")
    return db


SON = "\U0010ffff"  # önek araması: "gön" <= x < "gön" + SON (LIKE 'gön%' dizini kullanamaz, bütün tabloyu tarar)


def ansiklopedi_siniri(db):
    """Ansiklopedik kayıtların (kişi, eser, yer… `kayit.sinif`) ilk kimliği. Hepsi sözlük maddelerinden sonra gelir; böylece
    genel aramalar önce sözlüğe bakar. Bu kayıtları içermeyen veritabanında None."""
    try:
        r = db.execute("SELECT deger FROM bilgi WHERE anahtar='ansiklopedi_ilk_id'").fetchone()
        return int(r[0]) if r and r[0] else None
    except (sqlite3.OperationalError, ValueError):
        return None


def _liste(s):
    return [x for x in (s or "").split(",") if x]


def ara(db, sorgu, donem="", koken="", tur="", dil="", kaynak="", sayfa=1, boyut=25):
    q, qa = normal(sorgu), ascii_(sorgu)
    if not q:
        return {"sorgu": sorgu, "toplam": 0, "sonuclar": [], "kok": None}
    puan = {}  # kayit_id -> puan

    def ekle(satirlar, p):
        for r in satirlar:
            puan[r[0]] = max(puan.get(r[0], 0), p)

    kok, sinir = None, ansiklopedi_siniri(db)
    if arap_mi(sorgu) and not arap_normal(sorgu):
        return {"sorgu": sorgu, "toplam": 0, "sonuclar": [], "kok": None}
    if arap_mi(sorgu):  # Arap harfiyle arama: yazılışı eşleşen bütün kayıtlar
        ekle(db.execute("SELECT kayit_id FROM osmanli_dizin WHERE ar_norm=?", (arap_normal(sorgu),)), 100)
        ekle(db.execute("SELECT kayit_id FROM osmanli_dizin WHERE ar_norm>=? AND ar_norm<? ORDER BY length(ar_norm) LIMIT 60",
                        (arap_normal(sorgu), arap_normal(sorgu) + SON)), 70)
    else:
        ekle(db.execute("SELECT id FROM kayit WHERE norm=?", (q,)), 100)
        ekle(db.execute("SELECT id FROM kayit WHERE ascii=? AND norm!=?", (qa, q)), 95)
        if not puan:  # tamlama ayrı yazılmış olabilir: "serv i revan", "hüsnü talil"
            for aday in tamlama_yazimlari(q):
                ekle(db.execute("SELECT id FROM kayit WHERE norm=?", (aday,)), 95)

    # 1b. Düzeltme işaretli sorgu (yârim, kâtibi): işareti koruyan kök, işaretsiz eş yazılıştan önce gelir
    sk = unicodedata.normalize("NFC", sorgu).strip().casefold()
    sapkali = bool(re.search("[âîûê]", sk)) and " " not in sk
    tam_var = any(unicodedata.normalize("NFC", r[0]).casefold() == sk
                  for r in db.execute("SELECT baslik FROM kayit WHERE norm=?", (q,)))
    if sapkali and not tam_var:
        for n in range(len(sk) - 1, 1, -1):
            if not re.search("[âîûê]", sk[:n]):
                break
            ids = db.execute("SELECT id FROM kayit WHERE norm=? AND tur!='özel ad'", (normal(sk[:n]),)).fetchall()
            ids = [r for r in ids if unicodedata.normalize("NFC", db.execute("SELECT baslik FROM kayit WHERE id=?", (r[0],)).fetchone()[0]).casefold() == sk[:n]]
            if ids:
                ekle(ids, 97)
                kok = kok or {"sorgu": sorgu, "madde": sk[:n], "yol": "kök"}
                break

    # 1c. Yaygın yazım yanlışı (yanlız, herkez): doğrusu ilk sırada
    from . import yazim
    dogru = None if arap_mi(sorgu) else yazim.dogrusu(db, sorgu)
    if dogru:
        ekle(db.execute("SELECT id FROM kayit WHERE norm=? AND tur!='özel ad'", (normal(dogru),)), 120)

    # 2. Çekim sözlüğü
    lemmalar = [] if arap_mi(sorgu) else [r[0] for r in db.execute("SELECT DISTINCT lemma FROM cekim WHERE norm=?", (q,))]
    for lem in lemmalar:
        ids = db.execute("SELECT id FROM kayit WHERE norm=?", (normal(lem),)).fetchall()
        if ids:
            ekle(ids, 90)
            kok = kok or {"sorgu": sorgu, "madde": lem, "yol": "çekim"}
    # 3. Kök bulma (tek kelimelik sorgularda): ekler çözülebiliyorsa kök, çözülemiyorsa yazım yanlışı olabilir
    # ("muhabet" → muhabbet); o da değilse sorgunun madde olan en uzun baş kısmı
    duzeltme = []
    if not kok and not puan and " " not in q and not arap_mi(sorgu):
        from . import cozumleme  # (cozumleme arama'yı kullanmaz; yükleme sırası sorun olmasın diye burada)
        k, govde, yol = cozumleme._bul_ekli(db, q)
        ids = db.execute("SELECT id FROM kayit WHERE norm=? AND tur!='özel ad'", (govde,)).fetchall() if yol else []
        if not ids:
            duzeltme = oneri_.duzelt(db, sorgu)
            if duzeltme and duzeltme[0]["fark"] == 1:
                ekle(db.execute("SELECT id FROM kayit WHERE norm=?", (normal(duzeltme[0]["baslik"]),)), 85)
        for n in range(len(q) - 1, 1, -1) if not ids and not puan else ():
            cogul = q[n:n + 3] in ("lar", "ler")
            if n == 2 and len(q) > 5 and not cogul:
                break  # uzun bir sözün iki harfi kök sayılmaz (teşebüs → te); ev-lerdeki sayılır
            adaylar = [q[:n]] + [q[:n] + u for u in "ıiuü" if cogul and n > 3]  # gözyaş-larımla → gözyaşı
            for govde in adaylar:
                ids = db.execute("SELECT id FROM kayit WHERE norm=? AND tur!='özel ad'", (govde,)).fetchall()
                if ids:
                    break
            if ids:
                break
        if ids:
            ekle(ids, 85)
            kok = {"sorgu": sorgu, "madde": govde, "yol": "kök"}
    # 4. Baş kısım
    if len(q) >= 2 and not arap_mi(sorgu):
        bas = "SELECT id FROM kayit WHERE norm>=? AND norm<? {} ORDER BY length(norm) LIMIT {}"
        if sinir:  # sözlük maddeleri önce; kişi, eser ve yer adları onların yerini almaz
            ekle(db.execute(bas.format("AND id<?", 80), (q, q + SON, sinir)), 70)
            ekle(db.execute(bas.format("AND id>=?", 40), (q, q + SON, sinir)), 55)
        else:
            ekle(db.execute(bas.format("", 80), (q, q + SON)), 70)
    # 5. Tam metin
    if len(qa) >= 3:
        ifade = '"' + qa.replace('"', "") + '"'
        try:
            tam_metin = "SELECT rowid FROM kayit_fts WHERE kayit_fts MATCH ? {} ORDER BY bm25(kayit_fts) LIMIT {}"
            if sinir:
                ekle(db.execute(tam_metin.format("AND rowid<?", 300), (ifade, sinir)), 40)
                ekle(db.execute(tam_metin.format("AND rowid>=?", 60), (ifade, sinir)), 35)
            else:
                ekle(db.execute(tam_metin.format("", 300), (ifade,)), 40)
        except sqlite3.OperationalError:
            pass

    if tam_var:
        kok = None  # kelime yazıldığı biçimiyle sözlükte var; "sözlük biçimi …" notu yanıltır
    if not puan:
        return {"sorgu": sorgu, "toplam": 0, "sonuclar": [], "kok": kok, "eserler": _eserler(db, sorgu),
                "yazarlar": yazar_bul(db, sorgu), "duzeltme": duzeltme, "yazim": dogru}

    # Süzgeçler
    kosul, arg = [f"k.id IN ({','.join('?' * len(puan))})"], list(puan)
    for alan, deger in (("k.koken", koken), ("k.tur", tur), ("k.dil", dil), ("k.kaynak_id", kaynak)):
        l = _liste(deger)
        if l:
            kosul.append(f"{alan} IN ({','.join('?' * len(l))})")
            arg += l
    dl = _liste(donem)
    if dl:
        kosul.append(f"k.id IN (SELECT kayit_id FROM kayit_donem WHERE donem IN ({','.join('?' * len(dl))}))")
        arg += dl
    satirlar = db.execute(f"""
        SELECT k.id, k.baslik, k.norm, k.dil, k.tur, k.koken, k.osmanli, k.eski_yazi, k.kaynak_id, k.aciklama_dili,
               {"k.sinif" if sinir else "NULL"} AS sinif,
               EXISTS(SELECT 1 FROM anlam WHERE kayit_id=k.id AND sira<0) AS ana,  -- ana_anlam.json
               (SELECT metin FROM anlam WHERE kayit_id=k.id ORDER BY sira LIMIT 1) AS anlam,  -- gönderme tanımları aktarımda sona alınır
               (SELECT COALESCE(yazar,'') || '|' || COALESCE(eser,'') || '|' || COALESCE(yuzyil,'')
                  FROM ornek WHERE kayit_id=k.id AND yazar IS NOT NULL LIMIT 1) AS kunye
        FROM kayit k WHERE {' AND '.join(kosul)}""", arg).fetchall()

    # Başlığa göre grupla
    gruplar = {}
    for r in satirlar:
        p = puan[r["id"]]
        if r["tur"] == "özel ad":
            p -= 20
        if r["aciklama_dili"] == "en":
            p -= 5
        if r["kaynak_id"] == "bengu":
            p += 5
        if sapkali and p >= 95 and not re.search("[âîûê]", r["baslik"].casefold()):
            p -= 12  # "yârim" aranırken "yarım"
        g = gruplar.setdefault(r["norm"], {"baslik": r["baslik"], "puan": -999, "kayitlar": []})
        g["puan"] = max(g["puan"], p)
        g["kayitlar"].append(dict(r))
    sirali = sorted(gruplar.values(), key=lambda g: (-g["puan"], len(g["baslik"]), g["baslik"]))
    for g in sirali:
        # Türkçe tanımlı kayıt önce (Dersim: İngilizce kelime kaydı yerine Türkçe "Tunceli ilinin eski adı")
        # ve yalnız başka kelimeye gönderen kayıt gerçek tanımlı olandan sonra
        g["kayitlar"].sort(key=lambda k: (not (k["aciklama_dili"] == "tr" and k["anlam"]), not k["ana"] and _zayif(k, [k["anlam"]]), *_oncelik(k, sorgu, kok and kok["madde"]),
                                          KAYNAK_SIRA.get(k["kaynak_id"], 9)))
        g["baslik"] = g["kayitlar"][0]["baslik"]
    bas = (max(1, sayfa) - 1) * boyut
    return {"sorgu": sorgu, "toplam": len(sirali), "sonuclar": sirali[bas:bas + boyut], "kok": kok,
            "sayfa": sayfa, "boyut": boyut, "eserler": _eserler(db, sorgu) if sayfa <= 1 else [],
            "yazarlar": yazar_bul(db, sorgu) if sayfa <= 1 else [], "duzeltme": duzeltme, "yazim": dogru}


def tamlama_yazimlari(q):
    """Ayrı yazılan Farsça tamlamanın sözlükteki yazımı: "serv i revan" → "servi revan", "hüsnü talil" → "hüsni talil"."""
    if " " not in q:
        return []
    bitisik = re.sub(r" (y?[iıuü])(?= )", r"\1", q)
    *bas, son = bitisik.split()
    i_li = " ".join([re.sub(r"[ıuü]$", "i", s) for s in bas] + [son])
    return [a for a in dict.fromkeys((bitisik, i_li)) if a != q]


def _eserler(db, sorgu):
    """Arama sonuçlarının üstündeki eser kartları. Tek kelimelik sorgu sözlükte madde başıysa ("ses", "deniz")
    eser kartı gösterilmez; "ses şiiri" ya da "yahya kemal ses" gibi açık eser istekleri gösterilir."""
    q = normal(sorgu)
    try:
        if " " not in q and db.execute("SELECT 1 FROM kayit WHERE norm=? LIMIT 1", (q,)).fetchone():
            return []
        return katalog_bul(db, sorgu)
    except sqlite3.OperationalError:  # katalog tablosu olmayan eski veritabanı
        return []


def _kayit_ayrinti(db, k):
    d = dict(k)
    d["donem"] = [r[0] for r in db.execute("SELECT DISTINCT donem FROM kayit_donem WHERE kayit_id=?", (k["id"],))]
    d["anlamlar"] = [dict(r) for r in db.execute("SELECT sira, metin, etiket FROM anlam WHERE kayit_id=? ORDER BY sira", (k["id"],))]
    for a in d["anlamlar"]:
        if a["etiket"]:  # kaynakta yinelenen etiket: "organlar, organlar"
            a["etiket"] = ", ".join(dict.fromkeys(a["etiket"].split(", ")))
    d["ornekler"] = [dict(r) for r in db.execute(
        "SELECT o.*, y.id AS yazar_id FROM ornek o LEFT JOIN yazar y ON y.ad=o.yazar WHERE o.kayit_id=?", (k["id"],))]
    d["ilgili"] = [{"baslik": r[0], "tip": r[1],
                    "var": db.execute("SELECT 1 FROM kayit WHERE norm=? LIMIT 1", (normal(r[0]),)).fetchone() is not None}
                   for r in db.execute("SELECT baslik, tip FROM ilgili WHERE kayit_id=?", (k["id"],))]
    return d


def _oncelik(k, *bicimler):
    """Aynı yazılışa düşen kayıtlarda (yâr / yar / yar.) aranan biçimi öne, kısaltmayı ve özel adı sona alır."""
    b = unicodedata.normalize("NFC", k["baslik"]).casefold()
    tam = any(b == unicodedata.normalize("NFC", x or "").strip().casefold() for x in bicimler)
    kisaltma = k["tur"] == "kısaltma" or k["baslik"].endswith(".")
    # ana_anlam.json'da seçilen kayıt (yâr: sevgili) düzeltme işaretsiz aramada tam eş yazılıştan (yar: kıyı) da önce gelir
    ana = k["ana"] and (tam or not re.search("[âîûê]", (bicimler[0] or "").casefold()))
    return (not ana, k["tur"] == "özel ad", kisaltma, not tam)


def _zayif(k, metinler):
    """Kaydın bütün tanımları başka maddeye mi gönderiyor, yalnız ad mı bildiriyor?"""
    return all(zayif_anlam(m, k["baslik"]) or (k["tur"] == "özel ad" and ad_tanimi(m)) for m in metinler)


_YAZAR_DIZINI = {}  # veritabanı yolu -> [(aranabilir adlar, soyadı, kart)]


def yazar_bul(db, sorgu, n=4):
    """Aranan söz bir şairin ya da yazarın adıysa kişi kartı. Yalnız soyadı yazılmışsa (Tanpınar), o söz ayrıca bir
    kelime değilse gösterilir (Kaya, Güneş)."""
    q = ascii_(sorgu)
    if len(q) < 3 or arap_mi(sorgu):
        return []
    yol = db.execute("PRAGMA database_list").fetchone()[2]
    if not yol or yol not in _YAZAR_DIZINI:
        dizin = []
        for y in db.execute("SELECT id, ad, gorunen, yasam, biyografi FROM yazar"):
            adlar = {ascii_(re.sub(r"\([^)]*\)", " ", a)) for a in (y[1], y[2]) if a}
            soyadlar = {a.split()[-1] for a in adlar if " " in a}
            adlar |= {ascii_(m) for a in (y[1], y[2]) for m in re.findall(r"\(([^)]*)\)", a or "")}  # mahlas: Muhibbî, Avnî
            dizin.append((adlar, soyadlar,
                          {"id": y[0], "ad": y[2] or y[1], "yasam": y[3], "biyografi": y[4]}))
        if yol:
            _YAZAR_DIZINI[yol] = dizin
    else:
        dizin = _YAZAR_DIZINI[yol]
    bulunan = [k for adlar, _, k in dizin if q in adlar]
    if not bulunan and " " not in q and \
            not db.execute("SELECT 1 FROM kayit WHERE norm=? AND tur!='özel ad' LIMIT 1", (normal(sorgu),)).fetchone():
        bulunan = [k for _, soyadlar, k in dizin if q in soyadlar]
    return bulunan[:n]


_PARCA = re.compile(r"\s*[;,]\s*")


def gonderme_coz(db, k, en_cok=6):
    """Anlamı yalnız başka bir maddenin adı olan tanımlara (darbımesel: "atasözü") o maddenin anlamını ekler.

    Veritabanına bir şey eklenmez; gösterim anında çözülür. Her anlamın "gonderme" alanı {baslik, anlamlar} olur."""
    kendi = k["norm"]
    # yalnız "ince" maddelerde: zengin tanımlı maddede (göz: "oda", "bakış") yanlış anlama gönderme riski var
    if len(k["anlamlar"]) > 2 or any(len(a["metin"] or "") > 40 for a in k["anlamlar"]):
        return k
    for a in k["anlamlar"][:en_cok]:
        metin = (a["metin"] or "").strip().rstrip(".")
        if not metin or len(metin) > 40:
            continue
        parcalar = [normal(p) for p in _PARCA.split(metin) if p.strip()]
        if not parcalar or any(len(p.split()) > 2 for p in parcalar):
            continue
        for p in parcalar:
            if not p or p == kendi:
                continue
            hedef = db.execute(
                """SELECT k.id, k.baslik FROM kayit k WHERE k.norm=? AND k.aciklama_dili='tr'
                   AND k.tur NOT IN ('özel ad','kısaltma') AND EXISTS(SELECT 1 FROM anlam WHERE kayit_id=k.id)
                   ORDER BY (k.dil='tr') DESC, k.id LIMIT 3""", (p,)).fetchall()
            for kid, hb in hedef:
                # hedefin kendisi de kısa bir göndermeyse (atasözü: "darbımesel") döngüye girmemek için uzun tanımlar seçilir
                anlamlar = [r[0] for r in db.execute("SELECT metin FROM anlam WHERE kayit_id=? ORDER BY sira", (kid,))
                            if r[0] and len(r[0]) > len(metin) + 3 and normal(r[0]) != kendi]
                # hedef tanımda kaynak kelime geçiyorsa (atasözü: "… darbımesel") doğru anlam odur: öne al
                anlamlar = sorted(anlamlar, key=lambda m: kendi not in normal(m))[:2]
                if anlamlar:
                    a["gonderme"] = {"baslik": hb, "anlamlar": anlamlar}
                    break
            if "gonderme" in a:
                break
    return k


# "alternative form of قزان (qazān)", "synonym of erkenek": İngilizce açıklamalı kayıt başka bir maddeye gönderiyor
_ING_BICIM = re.compile(
    r"^(?:(?:deliberate )?misspelling|alternative (?:spelling|form)|synonym|(?:obsolete|archaic|dated) (?:form|spelling)|"
    r"syncopic form|pronunciation spelling|abbreviation|clipping|ellipsis|initialism) of (?!the\b)"
    r"([^,;:(]+?)\s*(?:\(\s*([^,\u201c\u201d)]*)[^)]*\))?(?:[,;:.]|$)", re.I)


def ingilizce_gonderme(db, k):
    """Açıklaması yalnız başka bir biçime gönderen İngilizce kayda, o maddenin Türkçe anlamını ekler (gösterim anında)."""
    for a in k["anlamlar"]:
        m = _ING_BICIM.match(a["metin"] or "")
        if not m:
            continue
        hedef, okunus = m.group(1).strip(), (m.group(2) or "").strip()
        adaylar = [normal(okunus.replace("ʼ", ""))] if okunus and not arap_mi(okunus) else []
        if arap_mi(hedef):  # okunuş tutmazsa (qazān ↔ kazan): Arap harfli yazılış tek bir kelimeye gidiyorsa o
            yazi = {r[0] for r in db.execute(
                "SELECT k.norm FROM osmanli_dizin o JOIN kayit k ON k.id=o.kayit_id WHERE o.ar_norm=? AND k.aciklama_dili='tr'",
                (arap_normal(hedef),))}
            adaylar += list(yazi) if len(yazi) == 1 else []
        else:
            adaylar.append(normal(hedef))
        for aday in adaylar:
            if not aday or aday == k["norm"]:
                continue
            r = db.execute("""SELECT k.id, k.baslik FROM kayit k WHERE k.norm=? AND k.aciklama_dili='tr'
                              AND k.tur NOT IN ('özel ad','kısaltma') AND EXISTS(SELECT 1 FROM anlam WHERE kayit_id=k.id)
                              ORDER BY (k.dil='tr') DESC, k.id LIMIT 1""", (aday,)).fetchone()
            if r:
                a["gonderme"] = {"baslik": r[1], "anlamlar": [x[0] for x in db.execute(
                    "SELECT metin FROM anlam WHERE kayit_id=? ORDER BY sira LIMIT 2", (r[0],))]}
                break
    if k["anlamlar"] and not any(a.get("gonderme") for a in k["anlamlar"]):
        _yazilistan_gonderme(db, k)
    return k


def _yazilistan_gonderme(db, k):
    """Aynı Arap harfli yazılışı VE yakın okunuşu olan Türkçe açıklamalı madde (teñri ↔ tanrı, guruş ↔ kuruş).

    Yalnız yazılış yetmez: ünlüler yazılmadığından سر hem "ser" hem "sırr" okunur."""
    if not k.get("osmanli"):
        return
    okunus = lambda x: re.sub(r"[^a-z]", "", ascii_(x).replace("q", "k"))
    biz = okunus(k["baslik"])
    adaylar = [(difflib.SequenceMatcher(None, biz, okunus(r[1])).ratio(), -r[0], r[1]) for r in db.execute(
        """SELECT k.id, k.baslik FROM osmanli_dizin o JOIN kayit k ON k.id=o.kayit_id
           WHERE o.ar_norm=? AND k.aciklama_dili='tr' AND k.norm<>? AND k.tur NOT IN ('özel ad','kısaltma','ek')
             AND EXISTS(SELECT 1 FROM anlam WHERE kayit_id=k.id)""", (arap_normal(k["osmanli"]), k["norm"]))]
    if not adaylar:
        return
    oran, eksi_id, baslik = max(adaylar)
    if oran >= 0.7:
        k["anlamlar"][0]["gonderme"] = {"baslik": baslik, "yol": "yazılış", "anlamlar": [x[0] for x in db.execute(
            "SELECT metin FROM anlam WHERE kayit_id=? ORDER BY sira LIMIT 2", (-eksi_id,))]}


def benzer_sozler(db, baslik, en_cok=2):
    """Anlamı olmayan atasözü / deyime, yazımı çok yakın ve anlamı olan söyleyişler
    ("Adı çıktı dokuza, inmez sekize" → "adı çıkmış dokuza, inmez sekize")."""
    anahtar = re.sub(r"[^a-z]", "", ascii_(baslik))
    if len(anahtar) < 10:
        return []
    olcer = difflib.SequenceMatcher(autojunk=False)
    olcer.set_seq2(anahtar)
    adaylar = []
    for kid, aday in db.execute(
            """SELECT id, baslik FROM kayit WHERE ascii>=? AND ascii<? AND tur IN ('atasözü','deyim','söz öbeği')
               AND aciklama_dili='tr'""", (anahtar[0], chr(ord(anahtar[0]) + 1))):
        a = re.sub(r"[^a-z]", "", ascii_(aday))
        if abs(len(a) - len(anahtar)) > len(anahtar) * 0.15:
            continue
        olcer.set_seq1(a)
        if olcer.quick_ratio() >= 0.9 and olcer.ratio() >= 0.9:
            adaylar.append((olcer.ratio(), kid, aday))
    out, gorulen = [], set()
    for _, kid, aday in sorted(adaylar, key=lambda x: (-x[0], x[1])):
        anlamlar = [x[0] for x in db.execute("SELECT metin FROM anlam WHERE kayit_id=? ORDER BY sira LIMIT 2", (kid,))]
        if anlamlar and normal(aday) not in gorulen:
            gorulen.add(normal(aday))
            out.append({"baslik": aday, "anlamlar": anlamlar})
        if len(out) >= en_cok:
            break
    return out


def yazilis_esleri(db, norm_baslik, en_cok=6):
    """Aynı kelimenin boşluk / tire / izafet farkıyla yazılmış başka maddeleri (darbımesel = darb-ı mesel).

    Karşılaştırma boşluksuz normal biçimle yapılır (ş/s gibi harf farkları eş sayılmaz). Aynı kaynakta aynı tanımı
    taşıyan çift kayıtlar teke indirilir."""
    sikisik = norm_baslik.replace(" ", "")
    if len(sikisik) < 4:
        return []
    out, gorulen = [], set()
    for r in db.execute(
            """SELECT k.id, k.baslik, k.dil, k.tur, k.aciklama_dili, s.kisa, s.ad, s.lisans FROM kayit k
               JOIN kaynak s ON s.id=k.kaynak_id WHERE replace(k.norm,' ','')=? AND k.norm<>? AND k.tur<>'özel ad'
               ORDER BY s.sira, k.id LIMIT 30""", (sikisik, norm_baslik)):
        anlamlar = [x[0] for x in db.execute("SELECT metin FROM anlam WHERE kayit_id=? ORDER BY sira LIMIT 3", (r[0],))]
        imza = (r[1], r[5], tuple(anlamlar))
        if imza in gorulen:
            continue
        gorulen.add(imza)
        out.append({"baslik": r[1], "dil": r[2], "tur": r[3], "aciklama_dili": r[4], "kaynak_kisa": r[5],
                    "kaynak_ad": r[6], "kaynak_lisans": r[7], "anlamlar": anlamlar})
        if len(out) >= en_cok:
            break
    return out


def _lugat_birlestir(kayitlar):
    """Bir lügatin aynı başlık altındaki eş sesli / alt maddeleri (ser: dört Devellioğlu kaydı) tek kartta gösterilir."""
    out, ilk = [], {}
    for k in kayitlar:
        if k["kaynak_id"] not in ("kanar", "devellioglu-tanim"):
            out.append(k)
            continue
        anahtar = (k["kaynak_id"], k["baslik"])
        if anahtar not in ilk:
            ilk[anahtar] = k
            out.append(k)
            continue
        ana = ilk[anahtar]
        var = {a["metin"] for a in ana["anlamlar"]}
        for a in k["anlamlar"]:
            if a["metin"] not in var:
                var.add(a["metin"])
                ana["anlamlar"].append({**a, "sira": len(ana["anlamlar"])})
        for alan in ("osmanli", "koken", "koken_ayrinti"):
            ana[alan] = ana[alan] or k[alan]
    return out


def _cifti_at(kayitlar):
    """Aynı kaynakta aynı başlık ve aynı tanımla iki kez geçen kayıtların (derleme artığı) ikincisini atar."""
    out, gorulen = [], set()
    for k in kayitlar:
        imza = (k["kaynak_id"], k["baslik"], tuple(a["metin"] for a in k["anlamlar"]))
        if k["anlamlar"] and imza in gorulen:
            continue
        gorulen.add(imza)
        out.append(k)
    return out


def madde(db, baslik):
    n = normal(baslik)
    kayitlar = db.execute("""SELECT k.*, s.ad AS kaynak_ad, s.kisa AS kaynak_kisa, s.lisans AS kaynak_lisans, s.url AS kaynak_url,
                                    EXISTS(SELECT 1 FROM anlam WHERE kayit_id=k.id AND sira<0) AS ana
                             FROM kayit k JOIN kaynak s ON s.id=k.kaynak_id WHERE k.norm=?
                             ORDER BY k.tur='özel ad', ana DESC, s.sira, k.id""", (n,)).fetchall()
    kayitlar = sorted(kayitlar, key=lambda k: _oncelik(k, baslik))
    if not kayitlar:
        return None
    ayrinti = [_kayit_ayrinti(db, k) for k in kayitlar]
    # Aynı türde Türkçe açıklamalı kayıt İngilizce açıklamalıdan önce gelir (sıralama kararlı: diğer öncelikler korunur)
    # Tanımı yalnız kelimenin kendisi olan kayıt ("cevr: cevr") gerçek tanımların ardından gelir
    # Türkçe kelime kaydı yalnız başka maddeye gönderiyorsa ("Türk: Türk") tanımlı özel ad kaydı onun önüne geçer
    def sira(k):
        if k["ana"]:
            return 0
        turkce, ozel = k["aciklama_dili"] == "tr" and bool(k["anlamlar"]), k["tur"] == "özel ad"
        zayif = _zayif(k, [a["metin"] for a in k["anlamlar"]])
        return (1 if turkce and not zayif else 4) if ozel else (0 if turkce and not zayif else 2 if turkce else 3)
    siralar = {k["id"]: sira(k) for k in ayrinti}
    if 0 in siralar.values() or 2 not in siralar.values():
        siralar = {i: 4 if s == 1 else s for i, s in siralar.items()}
    ayrinti.sort(key=lambda k: siralar[k["id"]])
    sonuc = {"baslik": kayitlar[0]["baslik"], "kayitlar": guven.ekle(db, _lugat_birlestir(_cifti_at(ayrinti)))}
    for k in sonuc["kayitlar"]:
        if k["aciklama_dili"] == "tr":
            gonderme_coz(db, k)
    sonuc["esler"] = yazilis_esleri(db, n)
    if not any(k["anlamlar"] and k["aciklama_dili"] == "tr" for k in sonuc["kayitlar"]):
        for k in sonuc["kayitlar"]:
            if k["aciklama_dili"] == "en":
                ingilizce_gonderme(db, k)
        if not any(e["anlamlar"] for e in sonuc["esler"]) and \
                not any(a.get("gonderme") for k in sonuc["kayitlar"] for a in k["anlamlar"]):
            # Türkçe anlamı olmayan madde (garb): bugünkü yazılışlı maddenin anlamı varsa doğrudan göster (garp: batı)
            from . import yazilis
            sonuc["yazilis"] = yazilis.bul(db, sonuc["baslik"])
            if any(k["tur"] in ("atasözü", "deyim") for k in sonuc["kayitlar"]):
                sonuc["benzer"] = benzer_sozler(db, sonuc["baslik"])
    return sonuc


def _gun(tarih=None):
    return ((tarih or datetime.date.today()) - datetime.date(2024, 1, 1)).days


def _sec(db, sql, tuz=0, tarih=None):
    n = db.execute(f"SELECT count(*) FROM ({sql})").fetchone()[0]
    if not n:
        return None
    return db.execute(f"{sql} LIMIT 1 OFFSET ?", (((_gun(tarih) * 7919) + tuz * 104729) % n,)).fetchone()


def _yokla(db, tablo, kosul, tuz, deneme=6000, tarih=None):
    """Koşula uyan rastgele bir satırın kimliği (gün boyunca aynı). Bütün tabloyu sayıp sıralamak yerine kimlikleri yoklar;
    tablo büyüse de süresi değişmez. Bulamazsa None."""
    ust = db.execute(f"SELECT max(id) FROM {tablo}").fetchone()[0]
    zar = random.Random(_gun(tarih) * 7919 + tuz)
    sorgu = f"SELECT s.id FROM {tablo} s WHERE s.id=? AND {kosul}"
    for _ in range(deneme if ust else 0):
        r = db.execute(sorgu, (zar.randint(1, ust),)).fetchone()
        if r:
            return r[0]
    return None


def gunun_kelimesi(db, tarih=None):
    # Günün kelimesi: tanıklı derleme maddeleri ile örnekli, kökeni belli eski/Arapça/Farsça kökenli kelimeler dönüşümlü
    if _gun(tarih) % 3 == 0:
        k = _sec(db, "SELECT k.norm FROM kayit k WHERE k.kaynak_id='bengu' AND k.tur='kelime' AND EXISTS(SELECT 1 FROM ornek WHERE kayit_id=k.id)", 1, tarih)
    else:
        kid = _yokla(db, "kayit", """s.kaynak_id='trwikt' AND s.dil='tr' AND s.tur='kelime' AND s.osmanli IS NOT NULL AND length(s.norm) > 3
                        AND (s.koken IN ('Ar','Fa') OR EXISTS(SELECT 1 FROM kayit_donem WHERE kayit_id=s.id AND donem='islam-oncesi'))
                        AND EXISTS(SELECT 1 FROM ornek WHERE kayit_id=s.id)""", 2, tarih=tarih)
        k = db.execute("SELECT norm FROM kayit WHERE id=?", (kid,)).fetchone()
    return madde(db, k[0]) if k else None


def gunun_seckisi(db):
    deyim = _sec(db, "SELECT baslik, (SELECT metin FROM anlam WHERE kayit_id=k.id ORDER BY sira LIMIT 1) AS anlam FROM kayit k WHERE tur='deyim' AND dil='tr' AND kaynak_id NOT LIKE 'enwikt%' AND aciklama_dili='tr' AND EXISTS(SELECT 1 FROM anlam WHERE kayit_id=k.id) ORDER BY id", 3)
    atasozu = _sec(db, "SELECT baslik, (SELECT metin FROM anlam WHERE kayit_id=k.id ORDER BY sira LIMIT 1) AS anlam FROM kayit k WHERE tur='atasözü' AND kaynak_id NOT LIKE 'enwikt%' AND aciklama_dili='tr' AND EXISTS(SELECT 1 FROM anlam WHERE kayit_id=k.id) ORDER BY id", 4)
    beyit = None
    if _gun() % 4 != 0:  # çoğu gün tanık derleminden (Divan / Tekke / Halk), arada Bengü derlemesinden
        sid = _yokla(db, "satir", """s.ceviri IS NULL AND s.kita > 0 AND length(s.metin) BETWEEN 25 AND 90
                          AND EXISTS(SELECT 1 FROM metin WHERE id=s.metin_id AND gelenek IN ('Divan','Tekke','Halk'))
                          AND EXISTS(SELECT 1 FROM satir x WHERE x.metin_id=s.metin_id AND x.kita=s.kita AND x.sira=s.sira+1 AND length(x.metin) > 20)
                          AND NOT EXISTS(SELECT 1 FROM satir x WHERE x.metin_id=s.metin_id AND x.kita=s.kita AND x.sira=s.sira-1)""", 5)
        s = db.execute("SELECT id, metin_id, sira, kita, metin FROM satir WHERE id=?", (sid,)).fetchone()
        if s:
            ikinci = db.execute("SELECT metin FROM satir WHERE metin_id=? AND sira=?", (s["metin_id"], s["sira"] + 1)).fetchone()[0]
            m = db.execute("SELECT m.eser, m.url, m.yazar_id, COALESCE(y.gorunen, y.ad) AS yazar FROM metin m LEFT JOIN yazar y ON y.id=m.yazar_id WHERE m.id=?",
                           (s["metin_id"],)).fetchone()
            beyit = {"metin": s["metin"] + " / " + ikinci, "aciklama": None, "yazar": m["yazar"], "yazar_id": m["yazar_id"],
                     "eser": m["eser"], "yuzyil": None, "url": m["url"], "metin_id": s["metin_id"]}
    if not beyit:
        b = _sec(db, "SELECT o.metin, o.aciklama, o.yazar, o.eser, o.yuzyil, y.id AS yazar_id FROM ornek o LEFT JOIN yazar y ON y.ad=o.yazar WHERE o.metin LIKE '% / %' AND o.yazar IS NOT NULL ORDER BY o.rowid", 5)  # yazarsız biçim örnekleri "günün beyti" olmasın
        beyit = dict(b) if b else None
    sanat = _sec(db, "SELECT baslik, osmanli, (SELECT metin FROM anlam WHERE kayit_id=k.id ORDER BY sira LIMIT 1) AS anlam FROM kayit k WHERE tur='sanat' ORDER BY id", 6)
    return {"kelime": gunun_kelimesi(db),
            "deyim": dict(deyim) if deyim else None, "atasozu": dict(atasozu) if atasozu else None,
            "beyit": beyit, "sanat": dict(sanat) if sanat else None}


# ---------- Rastgele Osmanlıca kelime ----------
# Havuz: Arap harfli yazılışı ve Türkçe anlamı olan, Arapça / Farsça kökenli (ya da Osmanlıca maddesi olup Türkçe kökenli
# olmadığı bilinen) kelime ve tamlamalar. Bozuk, gönderme niteliğinde ya da İngilizce tanımlar elenir.
# Veritabanı salt okunur olduğundan havuz ilk istekte bir kez kurulur.
_OSM_HAVUZ = None
_OSM_KILIT = threading.Lock()


def unut():
    """Kayıtlardan kurulmuş listeleri bırakır (okul kipi değişince)."""
    global _OSM_HAVUZ
    with _OSM_KILIT:
        _OSM_HAVUZ = None
_OSM_YAZI = re.compile(r"^[\u0600-\u06FF\u200c ]+$")  # yalnız Arap harfleri (Farsça birleştirmeme işareti ve boşluk serbest)
_TR_EK = re.compile(r"(?:m[ae]k|l[ıiuü]k?|[cç][ıiuü](?:l[ıiuü]k)?|s[ıiuü]z)$")  # kökeni bilinmeyenlerde Türkçe yapım ekleri
_ING = re.compile(r"\b(?:the|of|and|with|which|from|is|are)\b", re.I)
_GONDERME = re.compile(r"çekimi|yazılışı|yazımı|sözcüğünün|kelimesinin|biçimi\b|\bbkz\b|bakınız|→|=|"
                       r"erkek adı|kadın adı|kız adı|\bbir ad\b|\?", re.I)
_KAYNAK_ONCELIK = {"kanar": 1, "trwikt": 2, "bengu": 0}


def _osm_anlamlar(baslik, metinler, en_cok=3):
    """Tanımları temizler; gönderme, İngilizce, Arap harfli ya da başlığın kendisinden ibaret olanları atar."""
    def sade(x):  # vasiyyet = vasiyet, mu'cize = mucize, sarâhat = sarahat
        return re.sub(r"(.)\1", r"\1", re.sub(r"['’‘ʿʾ`\-]", "", ascii_(x)))
    kendisi = {sade(baslik)}
    out, gorulen = [], set()
    for m in metinler:
        m = metin_onar(m or "").strip(" .;,|")
        if len(m) < 3 or arap_mi(m) or _GONDERME.search(m) or _ING.search(m):
            continue
        a = sade(m)
        if a in kendisi or a in gorulen:
            continue
        gorulen.add(a)
        ilk = {"i": "İ", "ı": "I"}.get(m[0], m[0].upper())  # Türkçe büyük harf: ilim → İlim
        out.append(ilk + m[1:])
        if len(out) == en_cok:
            break
    return out


def _osm_havuz(db):
    global _OSM_HAVUZ
    with _OSM_KILIT:
        if _OSM_HAVUZ is not None:
            return _OSM_HAVUZ
        satirlar = db.execute("""
            SELECT k.id, k.baslik, k.norm, k.osmanli, k.koken, k.kaynak_id, k.dil
            FROM kayit k WHERE k.osmanli IS NOT NULL AND k.aciklama_dili='tr' AND k.tur IN ('kelime','tamlama')
              AND k.kaynak_id IN ('trwikt','kanar','bengu') AND length(k.norm) BETWEEN 3 AND 24
              AND (k.koken IN ('Ar','Fa') OR (k.dil='ota' AND k.koken IS NULL))""").fetchall()
        turkce = {r[0] for r in db.execute("SELECT DISTINCT norm FROM kayit WHERE koken IN ('T','Bt','Diğer')")}
        anlam = {}
        for kid, metin in db.execute("""SELECT a.kayit_id, a.metin FROM anlam a JOIN kayit k ON k.id=a.kayit_id
                                        WHERE k.osmanli IS NOT NULL AND k.kaynak_id IN ('trwikt','kanar','bengu')
                                        ORDER BY a.kayit_id, a.sira"""):
            anlam.setdefault(kid, []).append(metin)
        secilen = {}
        for r in satirlar:
            osm = metin_onar(r["osmanli"])
            if not osm or not _OSM_YAZI.match(osm) or not re.fullmatch(r"[^\d\s(][^\d()]*", r["baslik"]) \
                    or r["baslik"][0].isupper() or arap_mi(r["baslik"]):
                continue
            n = r["norm"]
            if n.endswith(("mak", "mek")) or (" " in n and "-" not in r["baslik"]) or \
                    ((r["koken"] is None or r["dil"] == "tr") and len(n) >= 6 and _TR_EK.search(n)) or \
                    (r["koken"] is None and n in turkce):
                continue  # Türkçe ekle türemiş kelimeler (faydalanmak, kahveci) ve söz öbekleri Osmanlıca seçkiye girmesin
            anl = _osm_anlamlar(r["baslik"], anlam.get(r["id"], []))
            if not anl:
                continue
            aday = {"baslik": r["baslik"], "osmanli": osm, "koken": r["koken"], "anlamlar": anl, "kaynak_id": r["kaynak_id"]}
            onceki = secilen.get(r["norm"])
            # Aynı kelimenin birden çok kaydı varsa: kökeni yazılı olan, sonra daha çok anlamlı olan, sonra kaynak önceliği
            if onceki is None or (aday["koken"] is not None, len(anl), -_KAYNAK_ONCELIK[r["kaynak_id"]]) > \
                    (onceki["koken"] is not None, len(onceki["anlamlar"]), -_KAYNAK_ONCELIK[onceki["kaynak_id"]]):
                if onceki and not aday["koken"]:
                    aday["koken"] = onceki["koken"]
                secilen[r["norm"]] = aday
            elif not onceki["koken"] and aday["koken"]:
                onceki["koken"] = aday["koken"]
        _OSM_HAVUZ = sorted(secilen.values(), key=lambda x: normal(x["baslik"]))
        return _OSM_HAVUZ


def rastgele_osmanlica(db, haric=""):
    """Havuzdan rastgele bir Osmanlıca kelime: Arap harfli yazılışı, kökeni ve en çok üç anlamıyla.
    haric: art arda aynı kelime gelmesin diye son gösterilen başlıklar (virgülle)."""
    havuz = _osm_havuz(db)
    if not havuz:
        return None
    atla = set(_liste(haric)[-20:])
    for _ in range(10):
        k = random.choice(havuz)
        if k["baslik"] not in atla:
            break
    kaynak = db.execute("SELECT kisa, ad FROM kaynak WHERE id=?", (k["kaynak_id"],)).fetchone()
    return {**k, "kaynak": (kaynak["kisa"] or kaynak["ad"]) if kaynak else k["kaynak_id"], "toplam": len(havuz)}


_ESER_EKI = re.compile(r"\s+(şiiri|şiir|romanı|roman|kitabı|kitap|öyküsü|hikâyesi|hikayesi|türküsü|deyişi|oyunu|eseri|adlı eser)$")


_METIN_ESER = {}


def _metin_eser_dizini(db):
    """Vikikaynak eser adı / sayfa başlığı (normal biçim) → metin kimlikleri; veritabanı başına bir kez kurulur."""
    anahtar = db.execute("PRAGMA database_list").fetchone()[2] or id(db)
    if anahtar not in _METIN_ESER:
        d = {}
        for mid, eser, sayfa in db.execute("SELECT id, eser, sayfa FROM metin ORDER BY id"):
            for ad in {normal(eser or ""), normal((sayfa or "").split("/")[0])}:
                if ad:
                    d.setdefault(ad, []).append(mid)
        _METIN_ESER[anahtar] = d
    return _METIN_ESER[anahtar]


def katalog_bul(db, sorgu, n=6):
    """Eser adıyla arama: telifli eser kataloğu (tam metin yok) + Vikikaynak derlemindeki eser sayfaları (tam metin var).
    "Kaldırımlar", "kaldırımlar şiiri", "necip fazıl kaldırımlar" → [{ad, yazar, yazar_id, tur, yil, kitap, notu, metin_id, url, telifli}]"""
    q = _ESER_EKI.sub("", normal(sorgu))
    if len(q) < 3:
        return []
    yazar_adlari = [(r[0], normal(r[1] or ""), normal(r[2] or "")) for r in db.execute("SELECT id, ad, gorunen FROM yazar")]
    yazar_filtre = None
    for yid, ad, gor in yazar_adlari:  # sorguda yazar adı da geçiyorsa ayıkla: "necip fazıl kaldırımlar"
        for a in (ad, gor, " ".join(ad.split()[:2])):
            if a and len(a) > 3 and (q.startswith(a + " ") or q.endswith(" " + a)):
                yazar_filtre, q = yid, q.replace(a, "").strip()
                break
        if yazar_filtre:
            break
    if len(q) < 3:
        return []
    qa = ascii_(q)
    out, gorulen = [], set()

    def uygun(yid):
        return not yazar_filtre or yid == yazar_filtre

    sorgular = [("k.norm=? OR k.ascii=?", (q, qa), 100), ("k.norm LIKE ?", (q.replace("%", "") + "%",), 70)]
    for kosul, arg, puan in sorgular:
        for r in db.execute(f"""SELECT k.*, COALESCE(y.gorunen, y.ad) AS yazar FROM katalog k LEFT JOIN yazar y ON y.id=k.yazar_id
                                WHERE {kosul} ORDER BY k.kitap IS NOT NULL, length(k.norm) LIMIT 20""", arg):
            a = (r["yazar_id"], r["norm"], r["kitap"])
            if a in gorulen or not uygun(r["yazar_id"]):
                continue
            gorulen.add(a)
            out.append({"ad": r["ad"], "yazar": r["yazar"], "yazar_id": r["yazar_id"], "tur": r["tur"], "yil": r["yil"],
                        "kitap": r["kitap"], "notu": r["notu"], "metin_id": None, "url": None, "telifli": True, "puan": puan})
    for mid in _metin_eser_dizini(db).get(q, [])[:10]:
        r = db.execute("""SELECT m.id, m.eser, m.url, m.yazar_id, m.tarih, COALESCE(y.gorunen, y.ad, m.yazar_id) AS yazar
                          FROM metin m LEFT JOIN yazar y ON y.id=m.yazar_id WHERE m.id=?""", (mid,)).fetchone()
        a = (r["yazar_id"], q, "vk")
        if a in gorulen or not uygun(r["yazar_id"]):
            continue
        gorulen.add(a)
        out.append({"ad": r["eser"], "yazar": r["yazar"], "yazar_id": r["yazar_id"], "tur": None, "yil": r["tarih"],
                    "kitap": None, "notu": None, "metin_id": r["id"], "url": r["url"], "telifli": False, "puan": 95})
    out.sort(key=lambda d: -d["puan"])
    return out[:n]


def oneri(db, sorgu, n=8):
    q = normal(sorgu)
    if len(q) < 2:
        return []
    return [r[0] for r in db.execute(
        "SELECT baslik FROM kayit WHERE norm>=? AND norm<? AND tur!='özel ad' GROUP BY norm ORDER BY length(norm), norm LIMIT ?",
        (q, q + SON, n))]


def yazarlar(db, yid=None):
    """Bütün yazarlar (yid verilirse yalnız o); sayımlar tek sorguda (yazar sayısı arttıkça yavaşlamasın)."""
    arg = (yid,) if yid else ()
    tanik_ = dict(db.execute("SELECT yazar, count(*) FROM ornek WHERE yazar IS NOT NULL GROUP BY yazar" if not yid else
                             "SELECT yazar, count(*) FROM ornek WHERE yazar=(SELECT ad FROM yazar WHERE id=?) GROUP BY yazar", arg))
    eser = {}
    for e in db.execute(f"SELECT yazar_id, ad, tarih, tur, notu FROM eser {'WHERE yazar_id=?' if yid else ''} ORDER BY yazar_id, sira", arg):
        d = dict(e)
        eser.setdefault(d.pop("yazar_id"), []).append(d)
    metin_ = {r[0]: (r[1], r[2]) for r in db.execute(f"""SELECT m.yazar_id, count(DISTINCT m.id), count(s.id) FROM metin m
                                                         JOIN satir s ON s.metin_id=m.id {'WHERE m.yazar_id=?' if yid else ''}
                                                         GROUP BY m.yazar_id""", arg)}
    out = []
    for y in db.execute(f"SELECT * FROM yazar {'WHERE id=?' if yid else ''}", arg):
        d = dict(y)
        d["tur"] = _liste(d["tur"])
        d["eserler"] = eser.get(y["id"], [])
        d["tanik_sayisi"] = tanik_.get(y["ad"], 0)
        d["metin_sayisi"], d["satir_sayisi"] = metin_.get(y["id"], (0, 0))
        yil = re.search(r"\d{3,4}", y["yasam"] or "")
        yy = re.search(r"\b([XVI]+)\.? ?yy|\b([XVI]+)\b", y["yasam"] or "")
        roma = {"VIII": 8, "IX": 9, "X": 10, "XI": 11, "XII": 12, "XIII": 13, "XIV": 14, "XV": 15, "XVI": 16, "XVII": 17, "XVIII": 18, "XIX": 19, "XX": 20}
        d["yil"] = int(yil.group(0)) if yil else (roma.get((yy.group(1) or yy.group(2)), 30) - 1) * 100 + 50 if yy else 3000
        out.append(d)
    out.sort(key=lambda d: (DONEM_SIRA.get(d["donem"], 9), d["yil"], d["ad"]))
    return out


def sanatlar(db):
    return [dict(r) for r in db.execute("""SELECT k.id, k.baslik, k.tur, k.alt_tur, k.osmanli, k.koken,
               (SELECT metin FROM anlam WHERE kayit_id=k.id ORDER BY sira LIMIT 1) AS anlam,
               (SELECT group_concat(baslik, ', ') FROM ilgili WHERE kayit_id=k.id AND tip='diğer adı') AS diger,
               (SELECT count(*) FROM ornek WHERE kayit_id=k.id) AS ornek
           FROM kayit k WHERE k.tur IN ('sanat','terim') AND k.alt_tur IS NOT NULL ORDER BY k.norm""")]


def yazar(db, yid):
    y = next(iter(yazarlar(db, yid)), None) if yid else None
    if not y:
        return None
    y["taniklar"] = [dict(r) for r in db.execute(
        "SELECT o.metin, o.eser, o.yuzyil, k.baslik FROM ornek o JOIN kayit k ON k.id=o.kayit_id WHERE o.yazar=?", (y["ad"],))]
    # Vikikaynak'taki metinleri (eser sayfaları) ve ilk dörtlük/beyit
    y["metinler"] = []
    for m in db.execute("""SELECT m.id, m.eser, m.sayfa, m.url, count(s.id) AS satir FROM metin m JOIN satir s ON s.metin_id=m.id
                           WHERE m.yazar_id=? GROUP BY m.id ORDER BY m.sayfa""", (yid,)):
        ilk = [r[0] for r in db.execute("SELECT metin FROM satir WHERE metin_id=? ORDER BY sira LIMIT 2", (m["id"],))]
        d = dict(m)
        d["ilk"] = ilk
        y["metinler"].append(d)
    return y


def metin(db, mid):
    """Bir eser sayfasının tam metni (okuma görünümü)."""
    m = db.execute("""SELECT m.*, COALESCE(y.gorunen, y.ad) AS yazar FROM metin m LEFT JOIN yazar y ON y.id=m.yazar_id
                      WHERE m.id=?""", (mid,)).fetchone()
    if not m:
        return None
    d = dict(m)
    d["satirlar"] = [dict(r) for r in db.execute("SELECT sira, kita, metin, ceviri, eski_yazi FROM satir WHERE metin_id=? ORDER BY sira", (mid,))]
    return d


DONEM_SIRA = {"islam-oncesi": 0, "gecis": 1, "islami": 2, "bati": 3, "gunumuz": 4}
_KELIME = re.compile(r"[A-Za-zÇĞİÖŞÜçğıöşüÂÎÛâîûÊêÔôÑñŊŋ]+")


def _vurgular(db, metin, n, formlar):
    """Satırda aranan kelimenin (ve çekimli biçimlerinin) geçtiği konumlar."""
    out = []
    for m in _KELIME.finditer(metin):
        k = normal(m.group(0))
        if k == n or k in formlar or normal(m.group(0).lower().replace("ñ", "ng").replace("ŋ", "ng")) == n:
            out.append([m.start(), m.end()])
    return out


_ESKI_HARF = {"i": "u", "u": "i", "d": "t", "t": "d", "b": "p", "p": "b"}


def eski_yazim_adaylari(db, n, en_cok=24):
    """Eski metinlerdeki yazım farklarıyla (oglı / ogul, etdi / etti, olub / olup) aynı kelimenin olası biçimleri.

    Karşılaştırma ascii biçimde yapılır (ğ/g, ş/s, ı/i farkı tam metin dizininde zaten yok sayılır). Yüksek ünlüler
    (i ↔ u), d ↔ t, b ↔ p ve sondaki k → h değiştirilir. Sözlükte ayrı madde olan biçimler atılır (kul ≠ kıl)."""
    a = ascii_(n)
    if " " in a or len(a) < 4 or a.endswith(("mak", "mek")):
        return []
    secenek = [[c, _ESKI_HARF[c]] if c in _ESKI_HARF and i > 0 else [c] for i, c in enumerate(a)]
    if a[-1] == "k":
        secenek[-1] = ["k", "h"]
    out = [""]
    for s_ in secenek:
        out = [o + c for o in out for c in s_][:400]
    adaylar = []
    for v in out:
        if v != a and not db.execute("SELECT 1 FROM kayit WHERE ascii=? LIMIT 1", (v,)).fetchone():
            adaylar.append(v)
        if len(adaylar) >= en_cok:
            break
    return adaylar


def _diger_bicimler(db, baslik, n, kendisi=False):
    """Tanık aramasında ayrıca denenecek yazılışlar: [(ascii biçim, yol)]. kendisi: kelimenin kendisi de tam metinde aransın
    (sözlükte olmayan, bu yüzden kelime dizininde bulunmayan kelimeler için: yavlak)."""
    out = [(ascii_(n), None)] if kendisi else []
    out += [(ascii_(e["baslik"]), "başka yazılışı: " + e["baslik"]) for e in yazilis_esleri(db, n, en_cok=4)]
    out += [(ascii_(r[0]), "eski yazılışı: " + r[0]) for r in db.execute(
        "SELECT DISTINCT i.baslik FROM ilgili i JOIN kayit k ON k.id=i.kayit_id WHERE k.norm=? AND i.tip='eski yazılışı'", (n,))]
    # "hasret" için t → d değişimi "hasred-" biçimini verir; bu, hasretmek ve haşretmek fiilinin çekimidir (hasredip), eski yazılış değil
    fiil = ascii_(n)[:-1] + "d" if n.endswith("t") and db.execute("SELECT 1 FROM kayit WHERE norm=? LIMIT 1", (n + "mek",)).fetchone() else None
    out += [(v, "yazım farkıyla") for v in eski_yazim_adaylari(db, n) if v != fiil]
    gorulen, tekil = set() if kendisi else {ascii_(n)}, []
    for b, yol in out:
        if b and b not in gorulen:
            gorulen.add(b)
            tekil.append((b, yol))
    return tekil


def _bicim_satirlari(db, bicimler):
    """Diğer yazılışların geçtiği satırlar: {satir_id: (yol, {satırdaki normal biçimler})}. Ekli biçimler de (ogulı) sayılır."""
    bulunan = {}
    for b, yol in bicimler:
        jeton = b.split()
        ifade = " + ".join(f'"{j}"' for j in jeton) + ("*" if len(b) >= 5 else "")
        try:
            satirlar = db.execute("SELECT s.id, s.metin FROM satir_fts f JOIN satir s ON s.id=f.rowid WHERE satir_fts MATCH ? LIMIT 300",
                                  (ifade,)).fetchall()
        except sqlite3.OperationalError:
            continue
        for sid, metin in satirlar:
            if sid in bulunan:
                continue
            kelimeler = [m.group(0) for m in _KELIME.finditer(metin)]
            eslesen = {normal(k) for k in kelimeler if any(ascii_(k).startswith(j) for j in jeton)}
            if eslesen:
                bulunan[sid] = (yol, eslesen)
    return bulunan


def tanik(db, baslik, yazar="", donem="", sayfa=1, boyut=20, gelenek=""):
    """Edebî metinlerde (Vikikaynak derlemi) kelimenin geçtiği satırlar; beyit bağlamıyla."""
    n = normal(baslik)
    if not n:
        return {"toplam": 0, "satirlar": [], "yazarlar": [], "donemler": {}}
    if " " in n:
        # Çok kelimeli madde: kelime dizisi; son kelime ekli olabilir (dil-i nâşâd → dil-i nâşâde)
        jetonlar = [j for j in re.split(r"\W+", ascii_(baslik)) if j]
        ifade = " + ".join(f'"{j}"' for j in jetonlar[:-1]) + (" + " if len(jetonlar) > 1 else "") + f'"{jetonlar[-1]}"*'
        try:
            ids = [r[0] for r in db.execute("SELECT rowid FROM satir_fts WHERE satir_fts MATCH ? LIMIT 2000", (ifade,))]
        except sqlite3.OperationalError:
            ids = []
        formlar = set()
    else:
        ids = [r[0] for r in db.execute("SELECT satir_id FROM satir_dizin WHERE norm=?", (n,))]
        formlar = {r[0] for r in db.execute("SELECT norm FROM cekim WHERE lemma=? OR lemma=?", (baslik, n))}
    # başka yazılışlar (darbımesel / darb-ı mesel), eski yazılış eşleri (bâzirgân) ve eski yazım biçimleri (oglı, olub)
    ek = {sid: v for sid, v in _bicim_satirlari(db, _diger_bicimler(db, baslik, n, kendisi=not ids)).items() if sid not in set(ids)}
    for _, eslesen in ek.values():
        formlar |= eslesen
    ids = list(ids) + list(ek)
    if not ids:
        return {"toplam": 0, "satirlar": [], "yazarlar": [], "donemler": {}}
    yer = ",".join("?" * len(ids))
    tum = db.execute(f"""SELECT s.id, s.metin_id, s.sira, s.kita, s.metin, s.ceviri, s.eski_yazi,
                                m.yazar_id, m.eser, m.url, m.donem, m.gelenek, m.sayfa AS sayfa_adi, m.tarih, y.yasam,
                                COALESCE(y.gorunen, y.ad, m.yazar_id) AS yazar
                         FROM satir s JOIN metin m ON m.id=s.metin_id LEFT JOIN yazar y ON y.id=m.yazar_id
                         WHERE s.id IN ({yer})""", ids).fetchall()
    # Aynı şiir birden çok sayfada olabilir: yazar + satır metni tekrarını at
    gorulen, tekil = set(), []
    for r in tum:
        a = (r["yazar_id"], normal(r["metin"]))
        if a not in gorulen:
            gorulen.add(a)
            tekil.append(r)
    yazar_say, donem_say = {}, {}
    for r in tekil:
        d = yazar_say.setdefault(r["yazar_id"], {"id": r["yazar_id"], "ad": r["yazar"], "donem": r["donem"], "sayi": 0})
        d["sayi"] += 1
        donem_say[r["donem"]] = donem_say.get(r["donem"], 0) + 1
    secili = [r for r in tekil if (not yazar or r["yazar_id"] in yazar.split(",")) and (not donem or r["donem"] in donem.split(","))
              and (not gelenek or r["gelenek"] in gelenek.split(","))]
    secili.sort(key=lambda r: (DONEM_SIRA.get(r["donem"], 9), r["yazar"] or "", r["metin_id"], r["sira"]))
    # Kelime beytin iki satırında da geçiyorsa beyit bir kez gösterilsin (parite kıtanın başından sayılır)
    kita_basi = {}

    def yer_(r):
        a = (r["metin_id"], r["kita"])
        if a not in kita_basi:
            kita_basi[a] = db.execute("SELECT min(sira) FROM satir WHERE metin_id=? AND kita=?", a).fetchone()[0]
        return r["sira"] - kita_basi[a]
    konum = {(r["metin_id"], r["kita"], r["sira"]) for r in secili}
    secili = [r for r in secili if not (yer_(r) % 2 == 1 and (r["metin_id"], r["kita"], r["sira"] - 1) in konum and r["ceviri"] is None)]
    bas = (max(1, sayfa) - 1) * boyut
    out = []
    for r in secili[bas:bas + boyut]:
        # Beyit bağlamı: aynı kıtadaki sonraki satır (yoksa önceki)
        komsu = db.execute("SELECT metin, sira FROM satir WHERE metin_id=? AND kita=? AND sira IN (?,?) ORDER BY sira",
                           (r["metin_id"], r["kita"], r["sira"] - 1, r["sira"] + 1)).fetchall()
        sonraki = next((k for k in komsu if k["sira"] == r["sira"] + 1), None)
        onceki = next((k for k in komsu if k["sira"] == r["sira"] - 1), None)
        d = {k: r[k] for k in ("metin", "ceviri", "eski_yazi", "yazar_id", "yazar", "eser", "url", "donem", "gelenek", "metin_id", "sira", "sayfa_adi", "tarih", "yasam")}
        d["vurgu"] = _vurgular(db, r["metin"], n, formlar) if " " not in n or r["id"] in ek else []
        if r["id"] in ek and ek[r["id"]][0]:
            d["bicim"] = ek[r["id"]][0]  # arayüz: "(eski yazımla)" gibi, bulunma yolu
        if r["ceviri"] is None:  # Orhun satırlarında bağlam yerine çeviri gösterilir
            if sonraki and (yer_(r) % 2 == 0 or not onceki):
                d["sonra"] = sonraki["metin"]
                d["sonra_vurgu"] = _vurgular(db, sonraki["metin"], n, formlar) if " " not in n else []
            elif onceki:
                d["once"] = onceki["metin"]
                d["once_vurgu"] = _vurgular(db, onceki["metin"], n, formlar) if " " not in n else []
        out.append(d)
    yazarlar_ = sorted(yazar_say.values(), key=lambda d: (DONEM_SIRA.get(d["donem"], 9), -d["sayi"]))
    return {"toplam": len(secili), "genel_toplam": len(tekil), "sayfa": sayfa, "boyut": boyut, "satirlar": out,
            "yazarlar": yazarlar_, "donemler": donem_say}


def kaynaklar(db):
    kayit = dict(db.execute("SELECT kaynak_id, count(*) FROM kayit GROUP BY kaynak_id"))
    eser = dict(db.execute("SELECT kaynak_id, count(*) FROM metin GROUP BY kaynak_id"))
    satir = dict(db.execute("""SELECT m.kaynak_id, sum(x.n) FROM (SELECT metin_id, count(*) AS n FROM satir GROUP BY metin_id) x
                               JOIN metin m ON m.id=x.metin_id GROUP BY m.kaynak_id"""))
    return [{**dict(r), "kayit_sayisi": kayit.get(r["id"], 0), "eser_sayisi": eser.get(r["id"], 0), "satir_sayisi": satir.get(r["id"], 0)}
            for r in db.execute("SELECT * FROM kaynak ORDER BY sira")]


def istatistik(db):
    q = lambda s: db.execute(s).fetchone()[0]
    return {
        "kayit": q("SELECT count(*) FROM kayit"),
        "baslik": q("SELECT count(DISTINCT norm) FROM kayit"),
        "deyim": q("SELECT count(DISTINCT norm) FROM kayit WHERE tur='deyim'"),  # iki kaynaktaki deyim bir sayılır
        "atasozu": q("SELECT count(DISTINCT norm) FROM kayit WHERE tur='atasözü'"),
        "osmanli": q("SELECT count(*) FROM kayit WHERE osmanli IS NOT NULL"),
        "ornek": q("SELECT count(*) FROM ornek"),
        "satir": q("SELECT count(*) FROM satir"),
        "eser": q("SELECT count(*) FROM metin"),
        "donem": {r[0]: r[1] for r in db.execute("SELECT donem, count(*) FROM kayit_donem GROUP BY donem")},
        "olusturma": q("SELECT max(deger) FROM bilgi WHERE anahtar='olusturma'"),
    }


def donem_listesi(db, donem, sayfa=1, boyut=40, tur="", q=""):
    kosul, arg = "d.donem=?", [donem]
    if tur:
        kosul += " AND k.tur=?"
        arg.append(tur)
    qa = re.sub(r"[%_\\]", "", ascii_(q or "")).strip()
    if qa:  # dönem içinde arama: başlıkta geçen ya da anlamında geçen
        kosul += " AND (k.ascii LIKE ? OR k.id IN (SELECT rowid FROM kayit_fts WHERE kayit_fts MATCH ?))"
        arg += [f"%{qa}%", '"' + qa.replace('"', "") + '"']
    # Önce derleme ve tanıklı kayıtlar
    rows = db.execute(f"""
        SELECT k.baslik, k.tur, k.koken, k.osmanli, k.eski_yazi, k.dil, k.kaynak_id,
               (SELECT metin FROM anlam WHERE kayit_id=k.id ORDER BY sira LIMIT 1) AS anlam
        FROM kayit_donem d JOIN kayit k ON k.id=d.kayit_id
        WHERE {kosul} AND k.tur!='özel ad'
        ORDER BY k.ascii!=?, k.ascii NOT LIKE ?, k.kaynak_id!='bengu', k.eski_yazi IS NULL, NOT EXISTS(SELECT 1 FROM ornek WHERE kayit_id=k.id), k.norm
        LIMIT ? OFFSET ?""", arg + [qa, qa + "%", boyut, (max(1, sayfa) - 1) * boyut]).fetchall()
    toplam = db.execute(f"SELECT count(*) FROM kayit_donem d JOIN kayit k ON k.id=d.kayit_id WHERE {kosul} AND k.tur!='özel ad'", arg).fetchone()[0]
    return {"toplam": toplam, "sayfa": sayfa, "boyut": boyut, "kayitlar": [dict(r) for r in rows]}
