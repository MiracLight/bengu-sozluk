"""Bengü — Atölye, keşif, oyunlar, öneri / yazım düzeltme ve sunucu altyapısı testleri.

Küçük bir deneme veritabanı ve metin derlemi kurar; gerçek veritabanı ya da internet gerektirmez.
Çalıştırma:  python testler/atolye_testi.py
"""
import http.client
import json
import random
import sqlite3
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote, urlencode

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "araclar"))

import aktar  # noqa: E402  (şema tek yerde dursun)
import sunucu  # noqa: E402
from cekirdek import arama, bellek, ebced, havuz, kesif, oneri, osmanlica, oyun, siir  # noqa: E402
from cekirdek.normal import arap_normal, ascii_, normal  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
_gecici = tempfile.TemporaryDirectory()
GECICI = Path(_gecici.name)

GAZEL = """Beni candan usandırdı cefâdan yâr usanmaz mı
Felekler yandı âhımdan murâdım şem’i yanmaz mı

Kamu bîmârına cânân devâ-yı derd eder ihsân
Niçin kılmaz bana dermân beni bîmâr sanmaz mı

Şeb-i hicrân yanar cânım döker kan çeşm-i giryânım
Uyarır halkı efgânım kara bahtım uyanmaz mı

Gül-i ruhsârına karşı gözümden kanlı akar su
Habîbim fasl-ı güldür bu akar sular bulanmaz mı"""
KOSMA = """İncecikten bir kar yağar
Tozar Elif Elif diye
Deli gönül abdal olmuş
Gezer Elif Elif diye

Elif’in uğru nakışlı
Yavru balaban bakışlı
Yayla çiçeği kokuşlu
Kokar Elif Elif diye"""
MARS = """Korkma, sönmez bu şafaklarda yüzen al sancak;
Sönmeden yurdumun üstünde tüten en son ocak.
O benim milletimin yıldızıdır, parlayacak;
O benimdir, o benim milletimindir ancak."""
MANI = """Dağlar dağımdır benim
Gam ortağımdır benim
Söyletmen çok ağlarım
Yaman çağımdır benim"""

# (başlık, yazılış, köken, anlam)
MADDELER = [
    ("gönül", "كوكل", "T", "Duyguların kaynağı sayılan iç dünya; kalp."), ("gül", "گل", "Fa", "Güzel kokulu çiçek."),
    ("bülbül", "بلبل", "Fa", "Ötüşü güzel bir kuş."), ("gonca", "غنچه", "Fa", "Açılmamış çiçek."), ("kitap", "كتاب", "Ar", "Basılı yaprakların bütünü."),
    ("muhabbet", "محبت", "Ar", "sevgi"), ("okumak", "اوقومق", "T", "Yazıyı anlamak ya da seslendirmek."), ("deniz", "دكز", "T", "Büyük su kütlesi."),
    ("dalga", "طالغه", "T", "Suyun kabarması."), ("gemi", "كمی", "T", "Büyük su taşıtı."), ("yağmur", "یاغمور", "T", "Buluttan düşen su."),
    ("bulut", "بولوت", "T", "Gökteki su buharı."), ("kalem", "قلم", "Ar", "Yazı aracı."), ("kâğıt", "كاغد", "Fa", "Yazı yazılan yaprak."),
    ("defter", "دفتر", "Ar", "Yazı yazılan kâğıtlar."), ("dökmek", "دوكمك", "T", "Boşaltmak."), ("sevgi", "سوگی", "T", "İnsanı bağlayan duygu."),
    ("gece", "كیجه", "T", "Güneşin batışından doğuşuna kadar geçen süre."), ("yıldız", "ییلدیز", "T", "Gökte parlayan cisim."), ("seher", "سحر", "Ar", "Tan vakti."),
    ("güzel", "گوزل", "T", "Göze hoş görünen."), ("çiçek", "چیچك", "T", "Bitkinin üreme organı."), ("bahar", "بهار", "Fa", "İlk yaz."),
    ("hasret", "حسرت", "Ar", "Özlem."), ("sevda", "سودا", "Ar", "Güçlü sevgi."), ("turna", "طورنه", "T", "Göçmen bir kuş."),
    ("yayla", "یایلا", "T", "Dağlık yerlerde yazın çıkılan düzlük."), ("rüzgâr", "روزگار", "Fa", "Yel."), ("güneş", "كونش", "T", "Gündüzü yapan yıldız."), ("akmak", "آقمق", "T", "Sıvının ilerlemesi."),
]
KUME = [["gül", "bülbül", "gonca", "bahar"], ["deniz", "dalga", "gemi", "rüzgâr"], ["kalem", "kâğıt", "defter", "kitap"],
        ["yağmur", "bulut", "dökerim", "çiçek"], ["gece", "yıldız", "seher", "güneş"], ["gönül", "sevda", "hasret", "muhabbet"]]
DOLGU = ["güzel", "yayla", "turna", "sevgi", "vakit", "yâr", "yüce", "ince", "uzun"]
YAZARLAR = [("a1", "Birinci Şair", "1494 – 1556", "Divan"), ("a2", "İkinci Şair", "1520 – 1600", "Divan"), ("a3", "Üçüncü Şair", "XVII. yy", "Halk"),
            ("a4", "Dördüncü Şair", "1800 – 1870", "Halk"), ("a5", "Beşinci Şair", "1867 – 1915", "Yeni"), ("a6", "Altıncı Şair", "1870 – 1936", "Yeni")]


def deneme_veritabani():
    """Her beyti tek bir kelime kümesinden kurulan 6 şairli derlem: birlikte geçen kelimeler önceden bellidir."""
    yol, zar = GECICI / "bengu.db", random.Random(5)
    db = sqlite3.connect(yol)
    db.executescript(aktar.SEMA)
    db.executemany("INSERT INTO kaynak VALUES (?,?,?,?,?,?,?)", aktar.KAYNAKLAR)

    def kayit(baslik, osm, koken, anlam, tur="kelime"):
        k = db.execute("INSERT INTO kayit (baslik, norm, ascii, dil, tur, koken, osmanli, kaynak_id) VALUES (?,?,?,'tr',?,?,?,'trwikt')",
                       (baslik, normal(baslik), ascii_(baslik), tur, koken, osm)).lastrowid
        db.execute("INSERT INTO anlam VALUES (?,1,?,NULL)", (k, anlam))
        db.execute("INSERT INTO kayit_fts(rowid, icerik) VALUES (?,?)", (k, ascii_(baslik + " " + anlam)))
        if osm:
            db.execute("INSERT INTO osmanli_dizin VALUES (?,?)", (arap_normal(osm), k))
        return k
    for m in MADDELER:
        kayit(*m)
    kayit("dökerim", None, None, "dökmek fiilinin bildirme kipi geniş zaman 1. teklik şahıs olumlu çekimi")
    for i, ad in enumerate(("teşbih", "tezat", "kinaye", "tecahül", "mübalağa")):
        k = kayit(ad, None, None, "Bir söz sanatı.", "sanat")
        db.execute("UPDATE kayit SET alt_tur='Söz sanatları' WHERE id=?", (k,))
        db.execute("INSERT INTO ornek (kayit_id, anlam_sira, metin, yazar, eser) VALUES (?,1,?,'Birinci Şair','Divan')", (k, f"Örnek dize {ad} / İkinci dize {i}"))
    db.execute("INSERT INTO cekim VALUES ('gönlüm','gönül')")
    db.execute("INSERT INTO bilgi VALUES ('olusturma','2026-12-27 00:00')")
    db.execute("INSERT INTO katalog (yazar_id, ad, norm, ascii, tur) VALUES ('a6','Gönül Kitabı','gönül kitabı','gonul kitabi','şiir')")

    def metin(yid, gelenek, ad, dizeler):
        mid = db.execute("INSERT INTO metin (yazar_id, eser, donem, gelenek, kaynak_id, url) VALUES (?,?,'islami',?,'vikikaynak','')", (yid, ad, gelenek)).lastrowid
        for i, (kita, d) in enumerate(dizeler):
            sid = db.execute("INSERT INTO satir (metin_id, sira, kita, metin) VALUES (?,?,?,?)", (mid, i, kita, d)).lastrowid
            db.execute("INSERT INTO satir_fts(rowid, icerik) VALUES (?,?)", (sid, ascii_(d)))
            db.executemany("INSERT INTO satir_dizin VALUES (?,?)", [(normal(w), sid) for w in kesif._KELIME.findall(d)])
    for yid, ad, yasam, gelenek in YAZARLAR:
        db.execute("INSERT INTO yazar (id, ad, yasam, gelenek) VALUES (?,?,?,?)", (yid, ad, yasam, gelenek))
        for t in range(2):
            dizeler = []
            for b in range(20):
                k = zar.sample(zar.choice(KUME), 4)
                dizeler += [(b + 1, " ".join(zar.sample(k[i:i + 2] + zar.sample(DOLGU, 6), 8))) for i in (0, 2)]
            metin(yid, gelenek, f"Metin {t + 1}", dizeler)
    metin("a1", "Divan", "Gazel", [(i // 2 + 1, d) for i, d in enumerate(x for x in GAZEL.split("\n") if x)])
    db.executescript(aktar.DIZINLER)
    db.commit()
    db.close()
    arama.VERITABANI = yol
    return arama.baglan()


# ---------- Şiir ----------
def test_vezin(db):
    r = siir.cozumle(GAZEL, db)
    assert r["vezin"]["tur"] == "aruz" and r["vezin"]["ad"] == "mefâîlün mefâîlün mefâîlün mefâîlün", r["vezin"]
    assert r["bicim"]["ad"].startswith("gazel") and [r["dizeler"][i]["kafiye"] for i in range(4)] == ["a", "a", "x", "a"]
    assert siir.siir_vezni(MARS.split("\n"))["ad"].startswith("feilâtün feilâtün feilâtün feilün")
    k = siir.cozumle(KOSMA, db)
    assert k["vezin"]["tur"] == "hece" and all(d["hece"] == 8 for d in k["dizeler"])
    assert siir.cozumle(MANI, db)["bicim"]["ad"] == "mâni"
    # İki beyit de gazel düzeni gösterir; tek dize ve boş metin çökmez
    assert siir.cozumle("\n\n".join(GAZEL.split("\n\n")[:2]), db)["bicim"]["ad"] == "gazel düzeninde beyitler"
    for bozuk in ("", "   \n\n", "aşk", "1234 !!!", "ş" * 500, "a\n" * 300):
        json.dumps(siir.cozumle(bozuk, db), ensure_ascii=False)


# ---------- Osmanlı yazısı ----------
def test_osmanlica(db):
    y = osmanlica.yaz(db, "Kitap ve gönül")
    kelime = [k for k in y["satirlar"][0] if "osmanli" in k]
    assert [k["osmanli"] for k in kelime] == ["كتاب", "و", "كوكل"], kelime
    assert {k["yol"] for k in kelime} == {"sözlük"}
    k = osmanlica.kelime_cevir(db, "kitabını")
    assert k["yol"] == "ek" and k["kok"] == "kitap" and arap_normal(k["osmanli"]) == arap_normal("كتابنی"), k
    assert osmanlica.kelime_cevir(db, "akan")["kok"] == "akmak"  # "aka-n" değil
    assert osmanlica.kelime_cevir(db, "zırtapoz")["yol"] == "kural"
    oku = lambda s: [o["okunus"] for o in osmanlica.kelime_oku(db, s)]  # noqa: E731
    assert oku("كوكل")[0] == "gönül" and oku("كتاب")[0] == "kitap"
    assert oku("گوڭل") == ["gönül"], oku("گوڭل")  # گ ve ڭ ile yazılmış biçim
    assert oku("آقان")[0] == "akan" and oku("اوقودم")[0] == "okudum"
    assert osmanlica.oku(db, "كتاب ؟ xyz\n")["bulunan"] == 1


# ---------- Ebced ve takvim ----------
def test_ebced_ve_takvim(db):
    assert ebced.ebced(db, "بسم الله الرحمن الرحیم")["toplam"] == 786
    r = ebced.ebced(db, "بلدة طيبة")
    assert r["toplam"] == 857 and r["tarihler"][0]["miladi"] == "1453"  # İstanbul'un fethi
    c = ebced.cevir("miladi", "1923", "10", "29")
    assert "Teşrînievvel 1339" in c["rumi"]["yazi"] and "Rebîülevvel 1342" in c["hicri"]["yazi"], c
    assert ebced.cevir("hicri", "857", "", "")["ilk"]["miladi"]
    for bozuk in (("miladi", "", "", ""), ("miladi", "abc", "1", "1"), ("rumi", "1339", "13", "1"), ("yok", "1", "1", "1"), ("miladi", "2023", "2", "31")):
        assert "hata" in ebced.cevir(*bozuk), bozuk


# ---------- Öneri ve yazım düzeltme ----------
def test_oneri(db):
    h = oneri.hizli(db, "gön")
    assert h["maddeler"][0]["baslik"] == "gönül" and h["maddeler"][0]["osmanli"] == "كوكل" and h["eserler"][0]["ad"] == "Gönül Kitabı"
    assert oneri.hizli(db, "birinci")["yazarlar"][0]["id"] == "a1"
    for yanlis, dogru in (("muhabet", "muhabbet"), ("kitpa", "kitap"), ("kalm", "kalem"), ("bülbul", "bülbül"), ("yağmr", "yağmur")):
        assert dogru in [x["baslik"] for x in oneri.duzelt(db, yanlis)] or arama.ara(db, yanlis)["sonuclar"][0]["baslik"] == dogru, yanlis
    r = arama.ara(db, "muhabet")
    assert r["duzeltme"][0]["baslik"] == "muhabbet" and r["sonuclar"][0]["baslik"] == "muhabbet"
    assert not arama.ara(db, "gönül")["duzeltme"]
    for q in ("", " ", "%", "_", "'", '"', "a" * 300, "كوكل", "🙂", "ş", "gül-i"):
        oneri.hizli(db, q)
        arama.ara(db, q)


# ---------- Keşif ----------
def test_derlem_dizini(db):
    assert [bellek.yuzyil(y) for y in ("1494 – 1556", "XVI. yy", "? – 1582", "1867 – 1915", "", None)] == [16, 16, 16, 19, None, None]
    d = bellek.derlem(db)
    assert d is bellek.derlem(db)  # bir kez kurulur
    sayi = db.execute("SELECT count(*) FROM satir_dizin WHERE norm='dökerim'").fetchone()[0]
    assert sayi and d.siklik[d.no["dökmek"]] == sayi and d.siklik[d.no["dökerim"]] == 0  # çekim mastarda sayılır
    assert bellek.cekimli(db, "dökerim") and not bellek.cekimli(db, "dökmek") and not bellek.cekimli(db, "gül")
    s = db.execute("SELECT id FROM satir WHERE metin_id=1 ORDER BY sira LIMIT 2").fetchall()
    assert d.satir_es[s[0][0]] == s[1][0] and d.satir_es[s[1][0]] == s[0][0]


def test_kesif(db):
    y = kesif.yolculuk(db, "gül")
    gercek = db.execute("SELECT count(DISTINCT satir_id) FROM satir_dizin WHERE norm='gül'").fetchone()[0]
    assert y["toplam"] == gercek == sum(x["sayi"] for x in y["yuzyillar"]) + y["tarihsiz"]
    assert [x["yy"] for x in y["yuzyillar"]] == sorted(x["yy"] for x in y["yuzyillar"]) and y["ilk"]["yuzyil"] == 16
    assert kesif.yolculuk(db, "yokböylebirkelime") is None and kesif.yolculuk(db, "") is None
    h = kesif.harita(db, "gül")
    adlar = {x["ad"] for x in h["dugumler"]}
    assert {"bülbül", "gonca", "bahar"} <= adlar and not adlar & {"deniz", "kalem", "gül"}, adlar
    assert "dökmek" in {x["ad"] for x in kesif.harita(db, "yağmur")["dugumler"]}  # dökerim değil
    assert all(0 <= a < len(h["dugumler"]) and 0 <= b < len(h["dugumler"]) for a, b, _ in h["baglar"])
    s = kesif.soz_varligi(db, "a1")
    assert s["farkli"] <= s["kelime"] and (not s["koken"] or abs(sum(s["koken"].values()) - 100) < 0.5)
    assert kesif.soz_varligi(db, "yok") is None


# ---------- Oyunlar ----------
def test_oyunlar(db):
    for tur in ("eksik", "sair", "vezin", "sanat"):
        r = oyun.sorular(db, tur, 3, tohum=11)
        assert r["sorular"], tur
        for s in r["sorular"]:
            assert len(set(s["secenekler"])) == 4 and 0 <= s["dogru"] < 4, (tur, s)
        assert json.dumps(oyun.sorular(db, tur, 3, tohum=11)) == json.dumps(r), tur  # aynı tohum aynı sorular
    assert oyun.sorular(db, "yok", 3) is None


def test_kelime_avi(db):
    b = oyun.av_bilgi(db)
    assert b["uzunluk"] == 5 and b["kelime"] >= 5
    hedef = oyun.av_cevap(db, 1)["kelime"]
    r = oyun.av_tahmin(db, 1, hedef)
    assert r["gecerli"] and r["dogru"] and r["renk"] == ["yer"] * 5
    assert not oyun.av_tahmin(db, 1, "zzzzz")["gecerli"] and not oyun.av_tahmin(db, 1, "ab")["gecerli"]
    assert {normal(oyun.av_cevap(db, i)["kelime"]) for i in range(1, b["kelime"] + 1)} == set(oyun._hedefler(db, bellek.derlem(db)))
    # Yinelenen harf: hedefte bir tane varsa yalnız biri işaretlenir
    asil, oyun._hedef = oyun._hedef, lambda db, no: "kalem"
    try:
        assert oyun.av_tahmin(db, 1, "kitap")["renk"] == ["yer", "yok", "yok", "var", "yok"]
        assert oyun.av_tahmin(db, 1, "dalga")["renk"] == ["yok", "yer", "yer", "yok", "yok"]
    finally:
        oyun._hedef = asil


# ---------- Ansiklopedik kayıtlar ----------
def test_ansiklopedi():
    """Kişi, eser, yer kayıtları aranır ama sözlük maddelerinin önüne geçmez."""
    yol = GECICI / "ansiklopedi.db"
    yol.write_bytes((GECICI / "bengu.db").read_bytes())
    db = sqlite3.connect(yol)
    db.execute("ALTER TABLE kayit ADD COLUMN sinif TEXT")
    db.execute("ALTER TABLE kayit ADD COLUMN kaynak_sayfa TEXT")
    ilk = db.execute("SELECT max(id) FROM kayit").fetchone()[0] + 1
    db.execute("INSERT INTO bilgi VALUES ('ansiklopedi_ilk_id', ?)", (str(ilk),))
    for i, (ad, sinif, anlam) in enumerate([("Gönül Yazar", "kişi", "Türk şarkıcı."), ("Gönül Dağı", "eser", "Neşet Ertaş türküsü, gönül üstüne."),
                                            ("Deniz Gülsoy", "kişi", "Ressam.")] + [(f"Gönül {n}", "yer", "Bir köy, gönül.") for n in range(400)]):
        db.execute("INSERT INTO kayit (id, baslik, norm, ascii, dil, tur, kaynak_id, sinif, kaynak_sayfa) VALUES (?,?,?,?,'tr','özel ad','trwikt',?,?)",
                   (ilk + i, ad, normal(ad), ascii_(ad), sinif, ad))
        db.execute("INSERT INTO anlam VALUES (?,1,?,NULL)", (ilk + i, anlam))
        db.execute("INSERT INTO kayit_fts(rowid, icerik) VALUES (?,?)", (ilk + i, ascii_(ad + " " + anlam)))
    db.commit()
    db.close()
    asil, arama.VERITABANI = arama.VERITABANI, yol
    try:
        db = arama.baglan()
        assert arama.ansiklopedi_siniri(db) == ilk
        r = arama.ara(db, "gönül", boyut=200)
        assert r["sonuclar"][0]["baslik"] == "gönül" and any(k["sinif"] for g in r["sonuclar"] for k in g["kayitlar"])
        h = oneri.hizli(db, "gönül")
        assert h["maddeler"][0]["baslik"] == "gönül" and len(h["ansiklopedi"]) == 4 and not {m["baslik"] for m in h["maddeler"]} & {"Gönül Yazar"}
        assert [x["baslik"] for x in oneri.hizli(db, "gülsoy")["ansiklopedi"]] == ["Deniz Gülsoy"]  # soyadıyla
        assert arama.madde(db, "Gönül Yazar")["kayitlar"][0]["kaynak_sayfa"] == "Gönül Yazar"
        db.close()
    finally:
        arama.VERITABANI = asil


# ---------- Altyapı ----------
def test_onbellek():
    o, say, basla = havuz.Onbellek(1000), [], threading.Barrier(8)

    def uret():
        say.append(1)
        time.sleep(0.05)
        return b"x" * 100

    def iste(_):
        basla.wait()
        return o.al("a", uret)
    with ThreadPoolExecutor(8) as p:
        sonuc = list(p.map(iste, range(8)))
    assert len(say) == 1 and len(set(sonuc)) == 1  # aynı anda gelen eş istekler bir kez hesaplanır
    assert o.al("yok", lambda: None) is None and o.al("yok", lambda: b"var")[0] == b"var"  # bulunamadı yanıtı saklanmaz
    try:
        o.al("hata", lambda: 1 / 0)
        raise AssertionError("hata iletilmedi")
    except ZeroDivisionError:
        pass
    assert o.al("hata", lambda: b"duzeldi")[0] == b"duzeldi"
    for i in range(50):
        o.al(i, lambda: b"y" * 200)
    assert o._boy <= 1000 and len(o._d) <= 5
    assert o.al("cok-buyuk", lambda: b"z" * 900)[0] == b"z" * 900 and "cok-buyuk" not in o._d

    acik = []
    h = havuz.Havuz(lambda: acik.append(1) or sqlite3.connect(":memory:", check_same_thread=False), 2)
    a = h.al()
    h.birak(a)
    assert h.al() is a and len(acik) == 1


ORNEK = {  # her uç için geçerli bir istek; yeni uç eklenince buraya da yazılır
    "ara": {"q": "gönül"}, "madde": {"b": "gönül"}, "oneri": {"q": "gö"}, "hizli": {"q": "gön"}, "tanik": {"b": "gül"}, "yazar": {"id": "a1"},
    "metin": {"id": 1}, "ozet": {"b": "gül|kitap"}, "katalog": {"q": "gönül kitabı"}, "ceviri": {"q": "kitap"}, "donem": {"d": "islami"},
    "siir": {"q": KOSMA}, "osmanlica_yaz": {"q": "kitap"}, "osmanlica_oku": {"q": "كتاب"}, "ebced": {"q": "عشق"},
    "takvim": {"takvim": "miladi", "yil": 1923, "ay": 10, "gun": 29}, "yolculuk": {"b": "gül"}, "harita": {"b": "gül"}, "soz_varligi": {"id": "a1"},
    "oyun": {"tur": "eksik", "n": 2}, "av": {}, "av_tahmin": {"no": 1, "t": "kalem"}, "av_cevap": {"no": 1}, "gunun": {}, "istatistik": {},
    "yazarlar": {}, "kaynaklar": {}, "sanatlar": {},
}


def test_sunucu():
    sunucu.KULLANICI_DOSYA = GECICI / "kullanici.json"
    s = sunucu.olustur(0)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    port = s.server_address[1]

    def iste(b, yol, p=None, **bas):
        b.request("GET", yol + ("?" + urlencode(p, quote_via=quote) if p else ""), headers=bas)
        y = b.getresponse()
        return y.status, y.headers, y.read()
    try:
        b = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
        b.connect()
        soket = b.sock
        for ad, p in ORNEK.items():
            kod, bas, govde = iste(b, "/api/" + ad, p)
            assert kod == 200, (ad, kod, govde[:200])
            veri = json.loads(govde)
            assert veri and int(bas["Content-Length"]) == len(govde), ad
            # Önbellekli uç ikinci kez aynı yanıtı ve etiketi verir; tarayıcı etiketle sorarsa gövde yeniden gitmez
            if "/api/" + ad in sunucu.ONBELLEKLI:
                assert iste(b, "/api/" + ad, p)[2] == govde, ad
                kod2, _, bos = iste(b, "/api/" + ad, p, **{"If-None-Match": bas["ETag"]})
                assert (kod2, bos) == (304, b""), ad
            else:
                assert not bas["ETag"], ad
        assert b.sock is soket  # bütün istekler tek bağlantıdan gitti
        assert iste(b, "/api/madde", {"b": "yokböyle"})[0] == 404 and iste(b, "/api/yokboyle")[0] == 404
        assert iste(b, "/api/harita", {"b": "yokböyle"})[::2] == (200, b"null")
        assert iste(b, "/../surum.py")[0] == 404
        # Boş ve bozuk girdi hiçbir uçta sunucu hatası vermez
        for ad in ORNEK:
            for p in ({}, {k: "%'\"_ş" for k in ("q", "b", "id", "d", "tur", "no", "n", "t", "sayfa", "yil")}):
                assert iste(b, "/api/" + ad, p)[0] in (200, 404), (ad, p)
        # Bir uç hata verirse yanıtı 500 olur, bağlantı ve sunucu çalışmayı sürdürür
        sunucu.ROTALAR["/api/bozuk"] = lambda p: 1 / 0
        import logging
        logging.getLogger("bengu").setLevel(logging.CRITICAL)
        kod, _, govde = iste(b, "/api/bozuk")
        assert kod == 500 and "division" in json.loads(govde)["hata"] and iste(b, "/api/av")[0] == 200

        def isci(i):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
            return [iste(c, "/api/ara", {"q": MADDELER[(i + k) % len(MADDELER)][0]})[0] for k in range(5)]
        with ThreadPoolExecutor(12) as p:
            assert all(k == 200 for l in p.map(isci, range(24)) for k in l)
    finally:
        sunucu.ROTALAR.pop("/api/bozuk", None)
        s.shutdown()
        s.server_close()


def test_arayuz_dosyalari():
    """index.html'in çağırdığı her dosya var; her yeni uç önbellek ya da serbest listesinde bilinçli yer alır."""
    import re
    html = (KOK / "ui" / "index.html").read_text(encoding="utf-8")
    for dosya in re.findall(r'(?:src|href)="([\w.-]+\.(?:js|css|png))"', html):
        assert (KOK / "ui" / dosya).is_file(), dosya
    assert sunucu.ONBELLEKLI <= set(sunucu.ROTALAR) and sunucu.BOS_OLABILIR <= set(sunucu.ROTALAR)


if __name__ == "__main__":
    db = deneme_veritabani()
    for ad, f in list(globals().items()):
        if ad.startswith("test_"):
            f(db) if f.__code__.co_argcount else f()
            print("✓", ad)
    db.close()
    print("Tüm testler geçti.")
