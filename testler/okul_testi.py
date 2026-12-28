"""Bengü — okul ve akademik kullanım testleri: kaynak gösterme, derlem taraması, ders araçları, okul kipi, kullanıcı verisinin korunması,
yazım yanlışları ve ders soruları.

Atölye testinin küçük deneme veritabanını kullanır; gerçek veritabanı ya da internet gerektirmez.
Çalıştırma:  python testler/okul_testi.py
"""
import datetime
import http.client
import io
import json
import logging
import sys
import threading
import xml.dom.minidom
import zipfile
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "testler"))

import atolye_testi  # noqa: E402  (deneme veritabanı ve yollar)
import sunucu  # noqa: E402
from cekirdek import ag, arama, ders, ders_sorusu, dizin, kaynakca, okul, osmanlica, rehber, siir, yapay, yazim  # noqa: E402
from cekirdek.normal import ascii_, normal  # noqa: E402

GECICI = atolye_testi.GECICI
# Okul kipinin gizleyeceği, yazım denetiminin kullanacağı kayıtlar: (başlık, [(anlam, etiket)])
EK_KAYIT = [("orospu", [("Para karşılığı ilişkiye giren kadın.", "kaba konuşma")]), ("boks", [("Yumrukla yapılan spor.", "spor")]),
            ("kaltak", [("Eyerin ağaç bölümü.", ""), ("İffetsiz kadın.", "hakaret")]), ("hasretmek", [("Bütünüyle bir işe vermek.", "")]), ("yalnız", [("Yanında başkası bulunmayan.", "")]),
            ("sürpriz", [("Beklenmedik olay.", "")]), ("kısaaçıklama", [("Deneme için yazılmış anlam.", "Bengü açıklaması")]), ("sıpriz", [("misspelling of sürpriz (“surprise”)", "")])]


def ek_kayitlar():
    db = arama.sqlite3.connect(arama.VERITABANI)
    for baslik, anlamlar in EK_KAYIT:
        k = db.execute("INSERT INTO kayit (baslik, norm, ascii, dil, tur, koken, kaynak_id) VALUES (?,?,?,'tr','kelime','T','trwikt')",
                       (baslik, normal(baslik), ascii_(baslik))).lastrowid
        for i, (m, e) in enumerate(anlamlar):
            db.execute("INSERT INTO anlam VALUES (?,?,?,?)", (k, i + 1, m, e or None))
        db.execute("INSERT INTO kayit_fts(rowid, icerik) VALUES (?,?)", (k, ascii_(" ".join([baslik, *(m for m, _ in anlamlar)]))))
    db.commit()
    db.close()


# ---------- Kaynak gösterme ----------
def test_kaynakca(db):
    r = kaynakca.al(db, "madde", b="gül", surum="1.7.0")
    b = r["ogeler"][0]["bicimler"]
    assert all(b[k] for k, _ in kaynakca.BICIMLER)
    yil = str(datetime.date.today().year)
    for bicim in ("isnad", "apa", "mla", "chicago"):
        assert "gül" in b[bicim] and yil in b[bicim], (bicim, b[bicim])
    assert b["bibtex"].count("{") == b["bibtex"].count("}") and b["ris"].startswith("TY  - ") and b["ris"].rstrip().endswith("ER  -")
    # Örnek beytin yazarı soyadı öne alınarak yazılır; olmayan madde ve metin çökmez
    t = kaynakca.al(db, "madde", b="gül", tanik=("Birinci Şair", "Divan", "XVI. yy"))
    assert t["ogeler"][0]["etiket"] == "Örnek metin" and "Divan" in t["ogeler"][0]["bicimler"]["isnad"]
    assert kaynakca.al(db, "madde", b="yokböyle") is None and kaynakca.al(db, "metin", kimlik=9999) is None
    assert kaynakca.al(db, "metin", kimlik=1)["ogeler"] and kaynakca.al(db, "derlem", b="gül")["ogeler"] and kaynakca.al(db, "", surum="1")["ogeler"]


def test_yapay_zeka_aciklamasi_kaynaga_mal_edilmez(db):
    r = kaynakca.al(db, "madde", b="kısaaçıklama")
    o = r["ogeler"][0]
    assert "Vikisözlük" not in o["bicimler"]["isnad"] and "Bengü" in o["bicimler"]["isnad"] and "yapay zekâ" in o["uyari"], o
    k = arama.madde(db, "kısaaçıklama")["kayitlar"][0]
    assert k["guven"]["duzey"] == "yapay" and "uzman denetiminden geçmedi" in k["guven"]["metin"]


# ---------- Derlem taraması ----------
def test_dizin(db):
    r = dizin.tara(db, "gül")
    elle = [m for (m,) in db.execute("SELECT metin FROM satir") for w in atolye_testi.kesif._KELIME.findall(m) if normal(w) == "gül"]
    assert dizin.tara(db, "gül", tam=True)["toplam"] == len(elle) > 20 and r["toplam"] >= len(elle)
    assert sum(y["sayi"] for y in r["yazarlar"]) == r["genel"]["sayi"] == sum(y["sayi"] for y in r["yuzyillar"])
    # Süzgeç ve sayfalama toplamı değiştirmez, satırlar tekrarlanmaz
    a1 = dizin.tara(db, "gül", yazar="a1")
    assert a1["toplam"] == next(y["sayi"] for y in r["yazarlar"] if y["id"] == "a1")
    hepsi = dizin.tara(db, "gül", hepsi=True)["satirlar"]
    sayfali = [s for n in range(1, r["toplam"] // 20 + 2) for s in dizin.tara(db, "gül", sayfa=n, boyut=20)["satirlar"]]
    assert len(hepsi) == len(sayfali) == r["toplam"] and sayfali == hepsi
    # hasretmek fiilinin çekimi ("hasredip") hasret kelimesinin eski yazılışı sayılmaz
    assert "hasred" not in [b for b, _ in arama._diger_bicimler(db, "hasret", "hasret")]
    for bozuk in ("", "   ", '"', "%_*", "a" * 500):
        assert dizin.tara(db, bozuk)["toplam"] == 0, bozuk


# ---------- Ders araçları ----------
def _istek(db, **ek):
    k = ders.sozlukce(db, atolye_testi.GAZEL + "\ngül bülbül kitap deniz kalem defter")["kelimeler"]
    return {"baslik": "Deneme & <Kâğıt>", "kelimeler": k, "bolumler": list(ders.BOLUMLER), "metin": atolye_testi.GAZEL, "metin_yaz": True, "sozlukce": True, "tohum": 7, **ek}


def test_ders(db):
    s = ders.sozlukce(db, "gül gülü bülbül zzqx kitap")
    basliklar = [k["baslik"] for k in s["kelimeler"]]
    assert basliklar[0] == "gül" and basliklar.count("gül") == 1 and {"bülbül", "kitap"} <= set(basliklar) and "zzqx" in s["bulunamayan"]
    k = ders.kagit(db, _istek(db))
    assert k == ders.kagit(db, _istek(db)) and k != ders.kagit(db, _istek(db, tohum=8))  # aynı tohum aynı kâğıdı verir
    bolum = {b["tur"]: b for b in k["bolumler"]}
    anahtar = {b["baslik"]: b["satirlar"] for b in k["anahtar"]}
    anlam = {x["baslik"]: x["anlam"] for x in _istek(db)["kelimeler"]}
    # Yanıt anahtarı her soruda gerçekten doğru şıkkı gösterir ve doğru şık tektir
    yanit = dict(p.split("-") for p in anahtar[bolum["test"]["baslik"]][0].split())
    for soru in bolum["test"]["sorular"]:
        dogru = [x["harf"] for x in soru["secenekler"] if x["anlam"] == anlam[soru["kelime"]]]
        assert dogru == [yanit[str(soru["no"])]], soru
    es = dict(p.split("-") for p in anahtar[bolum["eslestirme"]["baslik"]][0].split())
    for g in bolum["eslestirme"]["gruplar"]:
        sag = {x["harf"]: x["anlam"] for x in g["sag"]}
        assert all(sag[es[str(x["no"])]] == anlam[x["kelime"]] for x in g["sol"])
    assert ders.kagit(db, {"kelimeler": "bozuk", "bolumler": ["test"]})["uyarilar"] and not ders.kagit(db, {})["bolumler"]


def test_docx(db):
    with zipfile.ZipFile(io.BytesIO(ders.docx(ders.kagit(db, _istek(db))))) as z:
        assert z.testzip() is None and {"[Content_Types].xml", "word/document.xml"} <= set(z.namelist())
        for ad in z.namelist():
            if ad.endswith((".xml", ".rels")):
                xml.dom.minidom.parseString(z.read(ad))
        assert "Deneme &amp; &lt;Kâğıt&gt;" in z.read("word/document.xml").decode("utf-8")


# ---------- Okul kipi ----------
def _kip(**kural):
    """okul.json yazar (kural yoksa siler) ve ona göre süzülmüş yeni bağlantı döndürür."""
    okul.DOSYA.write_text(json.dumps(kural), encoding="utf-8") if kural else okul.DOSYA.unlink(missing_ok=True)
    eski = okul.acik()
    okul.yenile()
    sunucu._okul_uygula(eski)
    return arama.baglan()


def test_okul(db):
    assert not okul.acik() and arama.madde(db, "orospu")
    try:
        d = _kip(okul_kipi=True)
        assert okul.durum() == {"acik": True, "ortak": False, "kilitli": True}
        assert arama.madde(d, "orospu") is None and not arama.ara(d, "orospu")["sonuclar"]
        assert [a["metin"] for a in arama.madde(d, "kaltak")["kayitlar"][0]["anlamlar"]] == ["Eyerin ağaç bölümü."]
        assert arama.madde(d, "boks") and arama.madde(d, "gönül")
        # Açık ayar olsa da okul.json üstündür: internet ve yapay zekâ kapalı kalır
        ozet = yapay.yaz({"okul_kipi": False})
        assert okul.acik() and ozet["okul"]["kilitli"]
        try:
            ag._ac("https://example.org/", 1)
            raise AssertionError("okul kipinde ağa çıkıldı")
        except okul.Kapali:
            pass
        # Bozuk dosya güvenli yana sayılır
        okul.DOSYA.write_text("{bozuk", encoding="utf-8")
        okul.yenile()
        assert okul.acik() and okul.durum()["kilitli"]
    finally:
        d = _kip()
    assert not okul.acik() and arama.madde(d, "orospu")
    for temiz in ("Göttingen", "götürmek", "bokeh", "sıçan", "amca", "siklon", "boks"):
        assert not okul.kaba_mi(temiz), temiz


def test_kullanici_verisi(db):
    dosya = sunucu.KULLANICI_DOSYA = GECICI / "veri" / "kullanici.json"
    ad = sorted(sunucu.KULLANICI_ANAHTAR)[0]
    sunucu.kullanici_yaz({ad: "1", "yabanci": "x"})
    sunucu.kullanici_yaz({ad: "2"})
    assert sunucu.kullanici_oku() == {ad: "2"} and json.loads(dosya.with_suffix(".yedek").read_text(encoding="utf-8")) == {ad: "1"}
    # Yarım kalmış ya da silinmiş dosyada yedek kullanılır, bozuk dosya saklanır
    dosya.write_text('{"' + ad, encoding="utf-8")
    assert sunucu.kullanici_oku() == {ad: "1"} and dosya.with_suffix(".bozuk").exists()
    sunucu.kullanici_yaz({ad: "3"})
    assert sunucu.kullanici_oku() == {ad: "3"}
    try:  # ortak bilgisayarda diske yazılmaz, eski dosya da okunmaz
        _kip(okul_kipi=False, ortak_bilgisayar=True)
        assert sunucu.kullanici_oku() == {}
        sunucu.kullanici_yaz({ad: "gizli"})
        assert sunucu.kullanici_oku() == {ad: "gizli"} and "gizli" not in dosya.read_text(encoding="utf-8")
    finally:
        _kip()
        sunucu._ortak_veri.clear()
    assert sunucu.kullanici_oku() == {ad: "3"}


def test_gonderilen_uclar(db):
    s = sunucu.olustur(0)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        b = http.client.HTTPConnection("127.0.0.1", s.server_address[1], timeout=20)

        def gonder(yol, veri, tur="application/json", **bas):
            b.request("POST", yol, body=veri if isinstance(veri, bytes) else json.dumps(veri).encode("utf-8"), headers={"Content-Type": tur, **bas})
            y = b.getresponse()
            return y.status, y.read()
        kod, g = gonder("/api/sozlukce", {"metin": "gül ile bülbül"})
        assert kod == 200 and [k["baslik"] for k in json.loads(g)["kelimeler"]][0] == "gül"
        assert json.loads(gonder("/api/kagit", _istek(db))[1])["bolumler"] and gonder("/api/kagit_docx", _istek(db))[1][:2] == b"PK"
        for yol in sunucu.GONDERILEN:
            assert gonder(yol, {})[0] == 200, yol
            assert gonder(yol, b"[1]")[0] == 400 and gonder(yol, {}, tur="text/plain")[0] == 403, yol
            assert gonder(yol, {}, Host="kotu.example")[0] == 403, yol
    finally:
        s.shutdown()
        s.server_close()


# ---------- Yazım yanlışları, ders soruları ----------
def test_yazim(db):
    assert yazim.dogrusu(db, "yanlız") == "yalnız" and yazim.dogrusu(db, "Süpriz") == yazim.dogrusu(db, "sıpriz") == "sürpriz"
    assert not any(yazim.dogrusu(db, k) for k in ("yalnız", "gönül", "", "yokböyle", "herkez"))  # "herkes" bu veritabanında yok
    r = arama.ara(db, "yanlız")
    assert r["yazim"] == "yalnız" and r["sonuclar"][0]["baslik"] == "yalnız" and not arama.ara(db, "gönül")["yazim"]


def test_ders_sorusu(db):
    assert ders_sorusu.duzelt("gönül ne dmek") == "gönül ne demek" and ders_sorusu.duzelt("teşbih nedr") == "teşbih nedir"
    r = rehber.sor(db, "kitap Osmanlıca nasıl yazılır")
    assert r["bolumler"][0]["tip"] == "yazilis" and r["bolumler"][0]["veri"]["osmanli"] == "كتاب"
    assert ders_sorusu.coz(db, "Sevgilinin saçı neye benzetilir?")["bolumler"][0]["veri"]
    for soru in ("Arapça kökenli kelimeler", "arapça kökenli kelimeler", "FARSÇA KÖKENLİ KELİMELER"):
        b = ders_sorusu.coz(db, soru)
        assert b and {k["koken"] for k in b["bolumler"][0]["veri"]} == {"Ar" if "rap" in soru else "Fa"}, soru
    assert ders_sorusu.coz(db, "gönül ne demek") is None and ders_sorusu.coz(db, "كتاب") is None
    assert osmanlica.yaz(db, "öğretmen")["osmanli"].endswith("تمن")


def test_serbest_siir(db):
    """Üç dizelik parçada iki dizenin rastlantıyla eşit olması hece vezni sayılmaz."""
    assert siir.siir_vezni(["Yaşamak bir ağaç gibi tek ve hür", "ve bir orman gibi kardeşçesine,", "bu hasret bizim."])["tur"] == "serbest"
    assert siir.siir_vezni(atolye_testi.KOSMA.split("\n")[:4])["ad"] == "8'li hece"


if __name__ == "__main__":
    okul.DOSYA, yapay.AYAR_DOSYA = GECICI / "okul.json", GECICI / "ayarlar.json"
    okul.yenile()
    logging.getLogger("bengu").setLevel(logging.CRITICAL)  # bozuk istek ve bozuk dosya denemeleri günlüğü doldurmasın
    atolye_testi.deneme_veritabani().close()
    ek_kayitlar()
    db = arama.baglan()
    for ad, f in list(globals().items()):
        if ad.startswith("test_"):
            f(db)
            print("✓", ad[5:].replace("_", " "))
    db.close()
    print("Okul ve akademik kullanım testleri geçti.")
