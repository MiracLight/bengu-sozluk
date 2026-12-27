"""Bengü — harf / kodlama onarımı, bugünkü yazılış köprüsü ve lügat ayrıştırıcısı için birim testleri.

Veritabanı ya da internet gerektirmez.  Çalıştırma:  python testler/onarim_testi.py
"""
import contextlib
import io
import json
import sqlite3
import sys
import tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "araclar"))
sys.stdout.reconfigure(encoding="utf-8")

from cekirdek import arama, yazilis  # noqa: E402
from cekirdek.normal import arap_normal, ascii_, metin_onar, normal  # noqa: E402
import eksik_tara  # noqa: E402
import lugat_derle  # noqa: E402
import vikikaynak  # noqa: E402

METIN = [
    ("Ve bir zaman bakacaksın sem&acirc;ya ağlayarak..", "Ve bir zaman bakacaksın semâya ağlayarak.."),
    ("Oklar indikçe &mdash;aksi &acirc;lem-i d&ucirc;r&mdash;", "Oklar indikçe —aksi âlem-i dûr—"),
    ("Arı satmış namusu tell&arirc;la vermiş.", "Arı satmış namusu tellâla vermiş."),
    ("&amp;acirc;", "â"),
    ("hik­met", "hikmet"),
    ("\x93Gözümüz yılmış\x94 -A. Rasim.", "“Gözümüz yılmış” -A. Rasim."),
    ("DNA'\x92da", "DNA'’da"),
    ("Pir Sultan<nowiki>'</nowiki>ım eder", "Pir Sultan'ım eder"),
    ("erime tûtyâ<ref>Mlt. Alm. K.</ref> idi", "erime tûtyâ idi"),
    ('<section begin="A2"/>{{xx-larger|}}Gel', "Gel"),
    ("{{büyük|Gazel}} der", "Gazel der"),
    ("[[benzer]benzerlerinden]] ayıran", "benzerlerinden ayıran"),
    ("cumadan [[önce}} gelen", "cumadan önce gelen"),
    ("Oğlan dayıya, kız halaya çeker.{{VS|ağlan dayıya", "Oğlan dayıya, kız halaya çeker."),
    ("{{t|dil=tr|din|mitoloji} Bir inanışa göre", "Bir inanışa göre"),
    ("- N. Cumalı}}", "- N. Cumalı"),
    ("Şah Hatâyî''yem Hudâ’dır", "Şah Hatâyî'yem Hudâ’dır"),
    ("Old Turkic 𐰚‬𐰇‬𐰠 (köl)", "Old Turkic 𐰚𐰇𐰠 (köl)"),
    ("​Cemâli geliyor", "Cemâli geliyor"),
    ("güzel , hoş", "güzel, hoş"),
    ("x < y ve 3 > 2", "x < y ve 3 > 2"),  # gerçek küçüktür / büyüktür işaretlerine dokunulmaz
    ("san'at", "san'at"),
    ("Hoca\u201fyı da yemiş", "Hoca’yı da yemiş"),  # yazı tiplerinde olmayan simgeler
    ("i\u0307çi\u0307nde", "içinde"),
    ("Pető\ufb01", "Petőfi"),
]


def test_metin_onar():
    for girdi, beklenen in METIN:
        assert metin_onar(girdi) == beklenen, (girdi, metin_onar(girdi), beklenen)
    assert metin_onar("قره‌غول") == "قره‌غول"  # Farsça birleştirmeme işareti korunur
    assert ascii_(metin_onar("hik­met")) == "hikmet"
    assert normal("ķurb") == "kurb" and normal("luţf") == "lutf"  # tanık metinlerindeki ķ / ţ (ķamu, aķreb)


def test_yazilis_adaylari():
    a = lambda w: [x for x, _ in yazilis.adaylar(w)]
    assert a("garb")[0] == "garp"
    assert a("kalb")[0] == "kalp"
    assert "ahit" in a("ahd")
    assert a("hakk")[0] == "hak"
    assert "sabır" in a("sabr") and "hüküm" in a("hükm")
    assert "vakit" in a("vakt")
    assert a("şems-i cemâl") == []  # tamlamaya dokunulmaz


def _db():
    db = sqlite3.connect(":memory:")
    db.executescript("""CREATE TABLE kayit (id INTEGER PRIMARY KEY, baslik, norm, koken, dil, osmanli, aciklama_dili, tur, kaynak_id);
                        CREATE TABLE anlam (kayit_id, sira, metin);""")
    for i, (b, kk, osm, anl) in enumerate([("garp", "Ar", None, "batı"), ("kalp", "T", "قلب", "yürek"),
                                           ("kalıp", "Ar", "قالب", "biçim aracı"), ("kalb", "Ar", "قلب", None),
                                           ("bet", "T", None, "yüz, çehre"), ("hak", "T", None, "adalet"),
                                           ("hâk", "Fa", None, "toprak"), ("vakit", "T", "وقت", "zaman"),
                                           ("vakt", "Ar", "وقت", None)], 1):
        db.execute("INSERT INTO kayit VALUES (?,?,?,?,?,?,?,?,?)", (i, b, normal(b), kk, "tr", osm, "tr", "kelime", "trwikt"))
        if anl:
            db.execute("INSERT INTO anlam VALUES (?,?,?)", (i, 0, anl))
    return db


def test_yazilis_bul():
    db = _db()
    ilk = lambda w: (yazilis.bul(db, w) or [{}])[0].get("baslik")
    assert ilk("garb") == "garp"
    assert ilk("kalb") == "kalp"  # Arap harfli yazılış aynı (قلب): Vikisözlük'ün yanlış "T" kökeni engel olmaz
    assert ilk("bed") is None  # bed (kötü) → bet (yüz) rastlantısı alınmaz
    assert ilk("hakk") == "hak"  # hâk (toprak) değil
    assert ilk("vakt") == "vakit"


def _madde_db():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript("""CREATE TABLE kaynak (id TEXT PRIMARY KEY, ad, kisa, lisans, url, aciklama, sira);
        CREATE TABLE kayit (id INTEGER PRIMARY KEY, baslik, norm, ascii, dil, tur, soz_turu, koken, koken_ayrinti, osmanli,
                            ceviri, eski_yazi, kaynak_id, aciklama_dili);
        CREATE TABLE anlam (kayit_id, sira, metin, etiket); CREATE TABLE ornek (kayit_id, anlam_sira, metin, yazar);
        CREATE TABLE ilgili (kayit_id, baslik, tip); CREATE TABLE kayit_donem (kayit_id, donem); CREATE TABLE yazar (id, ad);
        INSERT INTO kaynak VALUES ('trwikt','Türkçe Vikisözlük','Vikisözlük','CC BY-SA 4.0','',NULL,1),
                                  ('devellioglu-tanim','Devellioğlu','Devellioğlu','telifli','',NULL,2);""")
    for i, (b, dil, kaynak, anlamlar) in enumerate([
            ("darbımesel", "tr", "trwikt", ["atasözü"]),
            ("atasözü", "tr", "trwikt", ["uzun deneme ve gözlemlere dayanılarak söylenmiş, öğüt verici söz; darbımesel"]),
            ("darb-ı mesel", "ota", "devellioglu-tanim", ["atalar sözü, ata sözleri"]),
            ("darb-ı mesel", "ota", "devellioglu-tanim", ["atalar sözü, ata sözleri"]),
            ("göz", "tr", "trwikt", ["görme organı", "oda", "bakış"]),
            ("oda", "tr", "trwikt", ["evin oturma, yatma gibi işlere yarayan bölmesi"])], 1):
        db.execute("INSERT INTO kayit (id, baslik, norm, ascii, dil, tur, kaynak_id, aciklama_dili) VALUES (?,?,?,?,?,?,?,?)",
                   (i, b, normal(b), ascii_(b), dil, "kelime", kaynak, "tr"))
        for j, a in enumerate(anlamlar):
            db.execute("INSERT INTO anlam VALUES (?,?,?,NULL)", (i, j, a))
    return db


def test_gonderme_ve_yazilis_esleri():
    db = _madde_db()
    m = arama.madde(db, "darbımesel")
    g = m["kayitlar"][0]["anlamlar"][0].get("gonderme")
    assert g and g["baslik"] == "atasözü" and "öğüt" in g["anlamlar"][0], g
    assert [e["baslik"] for e in m["esler"]] == ["darb-ı mesel"], m["esler"]  # çift Devellioğlu kaydı teke iner
    m = arama.madde(db, "darb-ı mesel")
    assert len(m["kayitlar"]) == 1  # aynı kaynakta aynı tanımlı çift kayıt gösterilmez
    assert [e["baslik"] for e in m["esler"]] == ["darbımesel"]
    m = arama.madde(db, "göz")  # zengin tanımlı maddede kısa anlamlar ("oda") başka maddeye bağlanmaz
    assert not any(a.get("gonderme") for a in m["kayitlar"][0]["anlamlar"])


def test_eksik_tara_ayiklama():
    bilinen = {"olmak", "oğul", "gönül", "tutmak", "yanak", "söylemek", "değil", "efken"}
    kokler = {b[:-3] for b in bilinen if b[-3:] in ("mak", "mek")}
    kokler |= {eksik_tara.iskelet(k) for k in kokler}
    isk = {eksik_tara.iskelet(b) for b in bilinen}
    yol = lambda w: eksik_tara.neden_bilinir(normal(w), bilinen, isk, kokler)
    assert yol("gönülden") == "kök"
    assert yol("yanağının") == "kök"  # k → ğ yumuşaması
    assert yol("ogul") == "eski yazım" and yol("degül") == "eski yazım"
    assert yol("oluyor") == "eylem çekimi" and yol("tuttuğum") == "eylem çekimi" and yol("olub") == "eylem çekimi"
    assert yol("söylüyor") == "eylem çekimi"  # -yor önünde daralan ünlü
    assert yol("üzre") is None and yol("müsehhar") is None  # gerçek eksik kavramlar elenmez


def test_tanik_maddeleri_aktarimi():
    import aktar
    db = sqlite3.connect(":memory:")
    db.executescript(aktar.SEMA)
    db.executemany("INSERT INTO kaynak VALUES (?,?,?,?,?,?,?)", aktar.KAYNAKLAR)
    y = aktar.Yazici(db)
    y.kayit(baslik="bezirgân", dil="tr", tur="kelime", kaynak="trwikt", anlamlar=[("tüccar", None)])
    y.kayit(baslik="feylesûf", dil="ota", tur="kelime", kaynak="kanar", anlamlar=[("filozof", None)])
    aktar.aktar_tanik_maddeleri(y, db)
    kaynak = dict(db.execute("SELECT baslik, kaynak_id FROM kayit"))
    assert kaynak["üzre"] == "bengu-tanik" and kaynak["feylesûf"] == "kanar"  # var olan madde yeniden eklenmez
    assert db.execute("SELECT count(*) FROM ornek o JOIN kayit k ON k.id=o.kayit_id WHERE k.baslik='üzre'").fetchone()[0] == 1
    assert ("bazirgan", "bezirgân") in db.execute("SELECT norm, lemma FROM cekim").fetchall()
    assert db.execute("SELECT tip FROM ilgili WHERE baslik='bâzirgân'").fetchone() == ("eski yazılışı",)


def test_tanik_yazim_farklari():
    import aktar
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript(aktar.SEMA)
    db.executemany("INSERT INTO kaynak VALUES (?,?,?,?,?,?,?)", aktar.KAYNAKLAR)
    y = aktar.Yazici(db)
    for b in ("değil", "kul", "kıl", "darbımesel", "darb-ı mesel"):
        y.kayit(baslik=b, dil="tr", tur="kelime", kaynak="trwikt", anlamlar=[("x", None)])
    db.execute("INSERT INTO metin (id, yazar_id, eser, donem) VALUES (1, 'fuzuli', 'Divan', 'islami')")
    for i, m in enumerate(["Gam degül itmazse ayruk", "Bu bir darb-ı meseldir", "Kul ile kıl"], 1):
        db.execute("INSERT INTO satir (id, metin_id, sira, kita, metin) VALUES (?,1,?,1,?)", (i, i, m))
        db.execute("INSERT INTO satir_fts(rowid, icerik) VALUES (?,?)", (i, ascii_(m)))
    assert "kil" not in arama.eski_yazim_adaylari(db, "kul")  # kıl ayrı madde: kul'un eski yazımı sayılmaz
    r = arama.tanik(db, "değil")
    assert [s["metin"] for s in r["satirlar"]] == ["Gam degül itmazse ayruk"] and r["satirlar"][0]["bicim"] == "yazım farkıyla"
    assert r["satirlar"][0]["vurgu"] == [[4, 9]]
    r = arama.tanik(db, "darbımesel")
    assert r["satirlar"] and r["satirlar"][0]["bicim"].startswith("başka yazılışı")


def test_lugat_ayristirma():
    b, m = "âhen-dest", "demir elli, eli demir gibi olan. âhen-destâne 4 >L~'-Caİ (b. zf.) : demir elli olanlara yakışırcasına."
    assert lugat_derle._gomuluyu_ayir(b, m) == [("âhen-dest", "demir elli, eli demir gibi olan. "),
                                                 ("âhen-destâne", "demir elli olanlara yakışırcasına.")]
    assert lugat_derle.anlamlara_bol("1.su. 2.deniz. 3.ırmak.") == ["su", "deniz", "ırmak"]
    assert lugat_derle.anlamlara_bol("1) kırmızı şarap; 2) gözyaşı.") == ["kırmızı şarap", "gözyaşı"]
    assert lugat_derle.ocr_temizle("kabile başkan|arı. bo§azlar") == "kabile başkanları. boğazlar"
    assert not lugat_derle.baslik_gecerli("SmSI") and lugat_derle.baslik_gecerli("âb-ı hayat")


def test_rastgele_osmanlica():
    """Rastgele Osmanlıca kelime seçkisi: yalnız Arap harfli, Türkçe anlamlı, Arapça/Farsça kökenli düzgün kayıtlar."""
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript("""CREATE TABLE kaynak (id TEXT, ad TEXT, kisa TEXT);
        CREATE TABLE kayit (id INTEGER PRIMARY KEY, baslik TEXT, norm TEXT, dil TEXT, tur TEXT, koken TEXT, osmanli TEXT,
                            kaynak_id TEXT, aciklama_dili TEXT);
        CREATE TABLE anlam (kayit_id INTEGER, sira INTEGER, metin TEXT);
        INSERT INTO kaynak VALUES ('kanar','Kanar','Kanar'), ('trwikt','Türkçe Vikisözlük','Vikisözlük');""")
    kayitlar = [  # (başlık, dil, köken, Arap harfli, kaynak, açıklama dili, anlamlar)
        ("hasnâ", "ota", "Ar", "حسنا", "kanar", "tr", ["güzel kız, güzel kadın"]),
        ("ilim", "tr", "Ar", "علم", "trwikt", "tr", ["ilim", "bilgi", "bilgi", "Çoğul ad çekimi."]),
        ("şems", "ota", None, "شمس", "trwikt", "tr", ["güneş"]),
        ("faydalanmak", "tr", "Ar", "فائده‌لنمك", "trwikt", "tr", ["yararlanmak"]),
        ("toprak", "ota", None, "طوپراق", "trwikt", "tr", ["yer"]),
        ("tehlike", "ota", "Ar", "تهلكه", "trwikt", "en", ["danger"]),
        ("melul", "tr", "Ar", "ملول", "trwikt", "tr", ["sad and the like"]),
        ("yalancı", "ota", None, "یلانجی", "trwikt", "tr", ["یالانجی sözcüğünün farklı yazılışı"]),
        ("vasiyyet", "ota", "Ar", "وصيت", "kanar", "tr", ["vasiyet"]),
        ("Veli", "tr", "Ar", "ولی", "trwikt", "tr", ["Bir erkek adı."]),
        ("aşk", "tr", "Ar", "ask", "trwikt", "tr", ["sevgi"]),
    ]
    for i, (b, dil, koken, osm, kaynak, ad, anl) in enumerate(kayitlar, 1):
        db.execute("INSERT INTO kayit VALUES (?,?,?,?,?,?,?,?,?)", (i, b, normal(b), dil, "kelime", koken, osm, kaynak, ad))
        db.executemany("INSERT INTO anlam VALUES (?,?,?)", [(i, j, m) for j, m in enumerate(anl, 1)])
    db.execute("INSERT INTO kayit VALUES (99,'toprak','toprak','tr','kelime','T',NULL,'trwikt','tr')")
    arama._OSM_HAVUZ = None
    havuz = {k["baslik"]: k for k in arama._osm_havuz(db)}
    arama._OSM_HAVUZ = None
    assert set(havuz) == {"hasnâ", "ilim", "şems"}, sorted(havuz)
    assert havuz["ilim"]["anlamlar"] == ["Bilgi"], havuz["ilim"]
    assert havuz["hasnâ"]["anlamlar"] == ["Güzel kız, güzel kadın"]
    k = arama.rastgele_osmanlica(db, "hasnâ,şems")
    arama._OSM_HAVUZ = None
    assert k["toplam"] == 3 and k["osmanli"] and k["kaynak"] in ("Kanar", "Vikisözlük"), k


def test_lugat_gomulu_madde_sinirlari():
    """Taramada bozulmuş madde işaretleri sonraki maddeyi öncekinin tanımına karıştırmamalı."""
    ayir = lambda b, m: [(x, y.strip(" .*")) for x, y in lugat_derle._gomuluyu_ayir(b, m)]
    basliklar = lambda b, m: [x for x, _ in lugat_derle._gomuluyu_ayir(b, m)]
    # Bildirilen hata: "tekehhün: kâhinlik, falcılık etme. tekellüf İ< (a külfet'den: te- kellüfât):"
    m = ("(bkz: iktihâl). tekehhün (a. ••) : kâhinlik, falcılık etme. * tekellüf >— İ&LT (a i. külfet'den c. : te- "
         "kellüfât) : 1. külfetli, zahmetli iş görme. 2. özenme.")
    sonuc = ayir("tekehhül", m)
    assert [b for b, _ in sonuc] == ["tekehhül", "tekehhün", "tekellüf"], sonuc
    assert sonuc[1][1] == "kâhinlik, falcılık etme", sonuc
    # açılan ayraç kaybolmuş / tire ile yazılmış / ":" yerine gönderme
    assert basliklar("rüveyde", "1. hoş, ince, nâzik. 2. kadın adı. rüveyha a. i.) : 1. incelik, zariflik.") == \
        ["rüveyde", "rüveyha"]
    assert basliklar("seyyâh", "yolcu; gezici, fr. touriste. seyyâhîn ( a - seyyâh'ın c. ) : seyyahlar") == \
        ["seyyâh", "seyyâhîn"]
    assert basliklar("ülüm ülüm", "bölük bölük, takım takım. ümm (a. i.), (bkz : ümm).") == ["ülüm ülüm", "ümm"]
    # küçük harfli tarama çöpü başlık sanılmaz; virgüllü başlık dizisinin ilki alınır
    assert basliklar("lüzüb", "yapışma. lüzûcî, lezcî ıjrj t ı j: )') (a. s.) : lüzûcetli, yapışkan.") == ["lüzüb", "lüzûcî"]
    assert basliklar("destek", "elcik, küçük el. destere, dest-erre ojl C — O t aJv-O f. b. i.) : 1. el bıçkısı.") == \
        ["destek", "destere"]
    # izafetli ve çok sözcüklü başlıklar bütün kalır
    assert basliklar("Bi-s-suhûle", "kolaylıkla. bism-i şâh cA-î» *•.-) (a. f. b. i.) : Bektâşilerce") == \
        ["Bi-s-suhûle", "bism-i şâh"]
    # başlığı okunamayan parça önceki maddeye eklenmez, atılır
    assert ayir("tekehhül", "kâhinlik etme. ^-^ (a. i.) : külfet.") == [("tekehhül", "kâhinlik etme")]
    # aynı maddenin numaralı anlamı ayrılmaz
    assert basliklar("sünûh", "1. sağlam ve emin olma. 2. adamakıllı bilme. 3. (sinh'in c. ) : diş yuvaları.") == ["sünûh"]
    # baştaki kendi etiketi madde başlatmaz
    assert basliklar("büzürg-meniş", "(f. b. s.) : yaşlı, ulu.") == ["büzürg-meniş"]

def test_lugat_gonderme_ve_kurtarma():
    """Göndermenin yarısı köken etiketi sanılıp silinmemeli; başka maddenin içinde kalan alt maddenin tanımı alınmalı."""
    assert lugat_derle.ocr_temizle("doğruluk, (bkz : adâlet, dâd).") == "doğruluk, (bkz: adâlet, dâd)."
    assert lugat_derle._temiz_anlamlar("etine dolgun delikanlı. (bkz : burzag 2 ).") == ["etine dolgun delikanlı. (bkz. burzag)"]
    assert lugat_derle.ocr_temizle("erkek adı. v") == "erkek adı."
    with tempfile.TemporaryDirectory() as d:
        yol = Path(d) / "lugat.txt"
        yol.write_text("âkil --- yiyen. âkil ül-beşer : insan eti yiyen [adam] | âkil-ül-hevâm --- haşaratla beslenen.\n"
                       "âlam-sOz --- cihânı yakan.\n"
                       "in'ikâs --- yansıma. kavs-i in'ikâs : fiz. yansıma eğrisi. başka söz.\n", encoding="utf-8")
        r = {m["baslik"]: m["anlamlar"] for m in lugat_derle.basliklari_kurtar(
            yol, ["âkil ül-beşer", "âlam-soz", "kavs-i in'ikâs", "olmayan madde"], set())}
    assert r == {"âkil ül-beşer": ["insan eti yiyen [adam]"], "âlam-soz": ["cihânı yakan"],
                 "kavs-i in'ikâs": ["fiz. yansıma eğrisi"]}, r


def _bos_db():
    import aktar
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript(aktar.SEMA)
    db.executemany("INSERT INTO kaynak VALUES (?,?,?,?,?,?,?)", aktar.KAYNAKLAR)
    return aktar, db, aktar.Yazici(db)


def test_lugat_ikinci_kaynak():
    """Türkçe anlamı olan başlığa lügat maddesi yalnız yeni bir şey söylüyorsa eklenir; tekrar olan atlanır."""
    aktar, db, y = _bos_db()
    y.kayit(baslik="hâmî", dil="tr", tur="kelime", kaynak="trwikt", anlamlar=[("gözeten, himaye eden.", None)], donem=["islami"])
    y.kayit(baslik="dilhırâş", dil="tr", tur="kelime", kaynak="trwikt", anlamlar=[("yürek parçalayan.", None)])
    madde = lambda b, *a: {"baslik": b, "anlamlar": list(a)}
    eski = aktar.DERLEME
    with tempfile.TemporaryDirectory() as d:
        aktar.DERLEME = Path(d)
        try:
            (Path(d) / "kanar.json").write_text(json.dumps([
                madde("hâmî", "koruyan, koruyucu"), madde("dilhırâş", "yürek parçalayan"), madde("yeni", "taze")]),
                encoding="utf-8")
            (Path(d) / "lugat_devellioglu.json").write_text(json.dumps([
                madde("hâmî", "koruyucu"), madde("hâmî", "hamlık"), madde("yeni", "taze (bkz. tâze)"),
                madde("dilhırâş", "yürek parçalayan")]), encoding="utf-8")
            aktar.aktar_lugat(y, db)
        finally:
            aktar.DERLEME = eski
    r = sorted((k, b, m) for k, b, m in db.execute(
        "SELECT k.kaynak_id, k.baslik, a.metin FROM kayit k JOIN anlam a ON a.kayit_id=k.id WHERE k.kaynak_id<>'trwikt'"))
    assert r == [("devellioglu-tanim", "hâmî", "hamlık"), ("kanar", "hâmî", "koruyan, koruyucu"), ("kanar", "yeni", "taze")], r
    # başlık dönem listesinde zaten varsa ikinci kayıt onu çiftlemez
    assert db.execute("SELECT count(*) FROM kayit_donem d JOIN kayit k ON k.id=d.kayit_id WHERE k.norm='hami'").fetchone()[0] == 1


def test_lugat_kartlari_birlesir():
    aktar, db, y = _bos_db()
    for anlam in ("baş, kafa", "uç, sınır"):
        y.kayit(baslik="ser", dil="ota", tur="kelime", kaynak="devellioglu-tanim", anlamlar=[(anlam, None)])
    k = arama.madde(db, "ser")["kayitlar"]
    assert len(k) == 1 and [(a["sira"], a["metin"]) for a in k[0]["anlamlar"]] == [(0, "baş, kafa"), (1, "uç, sınır")], k


def test_cekim_maddeleri():
    import aktar
    var = {"kedi", "yan etki", "hal"}
    assert aktar.cekim_kokleri(["third-person singular single-possession possessive nominative of kedi"], var) == {"kedi"}
    assert aktar.cekim_kokleri(["third-person singular possessive of yan etki"], var) == {"yan etki"}
    assert aktar.cekim_kokleri(["third-person singular (“his”) possessive form of hal in the dative case."], var) == {"hal"}
    assert not aktar.cekim_kokleri(["third-person singular possessive of enferans"], var)  # kökü yok: madde kalır
    assert not aktar.cekim_kokleri(["first-person singular possessive of kedi", "a kind of cat"], var)


def test_ingilizce_gonderme_ve_benzer_soz():
    aktar, db, y = _bos_db()
    y.kayit(baslik="kazan", dil="tr", tur="kelime", kaynak="trwikt", osmanli="قزان", anlamlar=[("büyük kap", None)])
    db.execute("INSERT INTO osmanli_dizin VALUES ('قزان', 1)")
    y.kayit(baslik="kazğan", dil="ota", tur="kelime", kaynak="enwikt-ota", aciklama_dili="en",
            anlamlar=[("alternative form of قزان (qazān)", None)])
    y.kayit(baslik="adı çıkmış dokuza, inmez sekize", dil="tr", tur="atasözü", kaynak="trwikt",
            anlamlar=[("kötü ün kolay silinmez", None)])
    y.kayit(baslik="Adı çıktı dokuza, inmez sekize.", dil="tr", tur="atasözü", kaynak="vikisoz")
    y.kayit(baslik="Damlaya damlaya göl olur.", dil="tr", tur="atasözü", kaynak="vikisoz")
    a = arama.madde(db, "kazğan")["kayitlar"][0]["anlamlar"][0]
    assert a["gonderme"] == {"baslik": "kazan", "anlamlar": ["büyük kap"]}, a
    m = arama.madde(db, "Adı çıktı dokuza, inmez sekize.")
    assert [b["baslik"] for b in m["benzer"]] == ["adı çıkmış dokuza, inmez sekize"], m
    assert arama.madde(db, "Damlaya damlaya göl olur.")["benzer"] == []


def test_yazilistan_gonderme():
    """Aynı Arap harfli yazılışta okunuş da yakınsa Türkçe anlam gösterilir; "sırr" için "ser"in anlamı gösterilmez."""
    aktar, db, y = _bos_db()
    for i, (b, osm, anlam) in enumerate([("kuruş", "غروش", "para birimi"), ("ser", "سر", "baş")], 1):
        y.kayit(baslik=b, dil="ota", tur="kelime", kaynak="trwikt", osmanli=osm, anlamlar=[(anlam, None)])
        db.execute("INSERT INTO osmanli_dizin VALUES (?,?)", (arap_normal(osm), i))
    for b, osm in (("guruş", "غروش"), ("sırr", "سر")):
        y.kayit(baslik=b, dil="ota", tur="kelime", kaynak="enwikt-ota", osmanli=osm, aciklama_dili="en",
                anlamlar=[("English gloss", None)])
    a = arama.madde(db, "guruş")["kayitlar"][0]["anlamlar"][0]
    assert a["gonderme"]["baslik"] == "kuruş" and a["gonderme"]["yol"] == "yazılış", a
    assert "gonderme" not in arama.madde(db, "sırr")["kayitlar"][0]["anlamlar"][0]


def test_vikikaynak_anonim_ve_duzyazi():
    """Anonim halk/divan ürünleri kategoriyle alınır; söz yazarı ya da çevirmeni belli olanlar alınmaz; düzyazı bölünür."""
    v = vikikaynak
    turku = "{{eser|yazar=Anonim}}\nKarşıdan gelen yâr\nAl yanaklı yâr\n[[Kategori:Kırşehir türküleri]]"
    assert v.anonim_bul("X", turku) == ("anonim-turku", "islami", "Halk")
    assert v.anonim_bul("X", turku.replace("Karşıdan", "Söz: Neşet Ertaş\nKarşıdan")) is None
    assert v.anonim_bul("X", turku.replace("yazar=Anonim", "yazar=Nâzım Hikmet")) is None
    assert v.anonim_bul("X", turku.replace("yazar=Anonim", "yazar=Anonim|çevirmen=Biri")) is None
    assert v.anonim_bul("X", "a\nb\n[[Kategori:Vikikaynak kullanıcıları tarafından çevrilmiş eserler]][[Kategori:Gazeller]]") is None
    assert v.anonim_bul("X", "a\nb\n[[Kategori:Nasreddin Hoca fıkraları]]")[0] == "nasreddin-hoca"
    assert v.anonim_bul("X", "a\nb\n[[Kategori:Türkiye Cumhuriyeti kanunları]]") is None
    parca = v.parcala("Hoca bir gün eşeğine ters binmiş. " * 20)
    assert len(parca) > 1 and all(len(p) <= 220 for p in parca), parca
    assert v.kimlik("İbrahim Alâeddin Gövsa") == "ibrahim-alaeddin-govsa"
    assert v.YAZARLAR["Nâbi"][0] == "nabi" and v.YAZARLAR["Ahmed Yesevi"][0] == "ahmed-yesevi"
    assert all(o is None or o <= 1955 for _, _, _, o in v.YAZARLAR.values()), "telif süresi dolmamış yazar"


def test_eser_katalogu():
    """Telifli eser kataloğu: eser adıyla (ekli ya da yazar adlı sorgularla) bulunur; tam metni derlemde olan eser okunabilir."""
    import aktar
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript(aktar.SEMA)
    db.execute("INSERT INTO yazar VALUES ('necip-fazil','Necip Fazıl Kısakürek',NULL,'1904 – 1983','gunumuz','Cumhuriyet','şair','')")
    db.execute("INSERT INTO yazar VALUES ('faruk-nafiz','Faruk Nafiz Çamlıbel',NULL,'1898 – 1973','gunumuz','Cumhuriyet','şair','')")
    db.execute("INSERT INTO eser VALUES ('necip-fazil',0,'Kaldırımlar','1928','şiir','İlk kitabı.')")
    aktar.aktar_katalog(db)
    k = json.loads((KOK / "veri" / "derleme" / "eser_katalogu.json").read_text(encoding="utf-8"))
    assert all(e["yazar_id"] for e in k["eserler"]) and not any("metin" in e for e in k["eserler"])  # tam metin yok
    assert db.execute("SELECT count(*) FROM eser WHERE yazar_id='necip-fazil' AND ad='Kaldırımlar'").fetchone()[0] == 1
    for q in ("Kaldırımlar", "kaldırımlar şiiri", "Necip Fazıl Kaldırımlar", "KALDIRIMLAR"):
        r = arama.katalog_bul(db, q)
        assert r and r[0]["yazar_id"] == "necip-fazil" and r[0]["telifli"], (q, r)
    assert any(e["kitap"] == "Kaldırımlar" for e in arama.katalog_bul(db, "kaldırımlar"))  # şiir de kitap da
    assert arama.katalog_bul(db, "Faruk Nafiz Kaldırımlar") == []
    db.execute("PRAGMA foreign_keys=OFF")
    db.execute("INSERT INTO kayit (id, baslik, norm, ascii, dil, tur, kaynak_id) VALUES (1, 'ses', 'ses', 'ses', 'tr', 'kelime', 'trwikt')")
    assert arama._eserler(db, "ses") == [] and arama._eserler(db, "kaldırımlar")  # sözlük kelimesine eser kartı yok
    db.execute("INSERT INTO metin (id, yazar_id, eser, sayfa, url) VALUES (7, 'cenap', 'Elhân-ı Şitâ', 'Elhân-ı Şitâ', 'u')")
    arama._METIN_ESER.clear()
    r = arama.katalog_bul(db, "elhan-ı şita")
    assert r and r[0]["metin_id"] == 7 and not r[0]["telifli"], r


def test_sonradan_aciklanan_baslik_koku_golgelemez():
    from cekirdek import cozumleme
    db = _madde_db()
    db.execute("CREATE TABLE cekim (norm TEXT, lemma TEXT)")
    db.execute("CREATE TABLE satir_dizin (norm TEXT, satir_id INTEGER)")
    for i, (b, dil, kaynak, anlam, etiket) in enumerate([
            ("ön", "tr", "trwikt", "Bir şeyin esas tutulan yüzü", None),
            ("ken", "tr", "trwikt", "Japonya'da kılıç", None),
            ("önünde", "tr", "enwikt-tr", "Bir şeyin ön yanında.", "Bengü açıklaması"),
            ("kendü", "ota", "enwikt-ota", "Kişinin kendisi.", "Bengü açıklaması"),
            ("webinar", "tr", "enwikt-tr", "İnternet üzerinden yapılan seminer.", "Bengü açıklaması")], 100):
        db.execute("INSERT INTO kayit (id, baslik, norm, ascii, dil, tur, kaynak_id, aciklama_dili) VALUES (?,?,?,?,?,'kelime',?,'tr')",
                   (i, b, normal(b), ascii_(b), dil, kaynak))
        db.execute("INSERT INTO anlam VALUES (?,0,?,?)", (i, anlam, etiket))
    db.execute("INSERT INTO cekim VALUES ('önünde','ön')")
    r = {k["yazilan"]: k["bicim"] for k in cozumleme.cozumle(db, "önünde kendü webinar")["kelimeler"]}
    assert r == {"önünde": "ön", "kendü": "kendü", "webinar": "webinar"}, r


def _cozumleme_db(tr, sonradan=()):
    db = _madde_db()
    db.execute("CREATE TABLE cekim (norm TEXT, lemma TEXT)")
    db.execute("CREATE TABLE satir_dizin (norm TEXT, satir_id INTEGER)")
    satirlar = [(b, "trwikt", None) for b in tr] + [(b, "enwikt-ota", "Bengü açıklaması") for b in sonradan]
    for i, (b, kaynak, etiket) in enumerate(satirlar, 200):
        db.execute("INSERT INTO kayit (id, baslik, norm, ascii, dil, tur, kaynak_id, aciklama_dili) VALUES (?,?,?,?,'tr','kelime',?,'tr')",
                   (i, b, normal(b), ascii_(b), kaynak))
        db.execute("INSERT INTO anlam VALUES (?,0,?,?)", (i, f"tanım: {b} sözü", etiket))
    return db


# Dizede geçen biçim → sözlük biçimi
ESKI_CEKIMLER = {
    "döymeyem": "döymek", "döymez": "döymek", "döyer": "döymek",  # açıklaması sonradan yazılmış eski fiil (Bâkî)
    "boluban": "olmak", "kalkubanı": "kalkmak", "varalum": "varmak", "sormayasın": "sormak", "bilesiz": "bilmek", "virmeyeler": "vermek",
    "olısar": "olmak", "bilmeyiserem": "bilmek", "umaram": "ummak", "başaram": "başarmak", "diyüben": "demek", "idesin": "etmek",
    "irişüben": "erişmek", "söyliyen": "söylemek", "etmiyen": "etmek", "sarılcam": "sarılmak", "olmur": "olmak",
    "kulmen": "kul", "bilirmisiz": "bilmek", "mestoldu": "mest + olmak", "zulmeyleyen": "zulüm + eylemek", "kutl'olsun": "kutlu + olmak",
    "n'eylesin": "ne yapar, ne yapsın", "neylemişem": "ne + eylemek", "onbeşinde": "on beş", "ikibuçuk": "iki buçuk", "nerkis": "nergis",
    "hatçam": "Hatice",
    # Fiil sanılmaması gereken adlar
    "cemâlüm": "cemal", "mâhitâb": None,
}


def test_eski_cekimli_bicimler():
    from cekirdek import cozumleme, eski_yazim
    db = _cozumleme_db("""olmak kalkmak varmak sormak bilmek vermek ummak umar başarmak başmak demek diymek etmek etmemek ermek erişmek söylemek
                          sarılmak kul mest zulüm kutlu nergis cemal ne ney bol var sana ide bile mah kalık sorma""".split(), ["döymek"])
    db.execute("UPDATE kayit SET koken='Ar' WHERE baslik='cemal'")
    yanlis = {}
    for yazilan, beklenen in ESKI_CEKIMLER.items():
        k = cozumleme.cozumle(db, yazilan)["kelimeler"][0]
        bulunan = k["bicim"] if k["bulundu"] else None
        if bulunan != beklenen:
            yanlis[yazilan] = (bulunan, beklenen)
    assert not yanlis, yanlis
    assert eski_yazim.ne_fiili("neler") is None and eski_yazim.ne_fiili("nice") is None


def test_kendini_tekrar_eden_tanim_sonda():
    db = _cozumleme_db(["cevr", "cevr"])
    db.execute("UPDATE anlam SET metin='cevr' WHERE kayit_id=200")
    db.execute("UPDATE anlam SET metin='haksızlık, zulüm' WHERE kayit_id=201")
    assert [k["anlamlar"][0]["metin"] for k in arama.madde(db, "cevr")["kayitlar"]] == ["haksızlık, zulüm", "cevr"]


def test_cozumleme_ve_veri_duzeltmeleri():
    import aktar
    from cekirdek import cozumleme, rehber
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript(aktar.SEMA)
    db.executemany("INSERT INTO kaynak VALUES (?,?,?,?,?,?,?)", aktar.KAYNAKLAR)
    y = aktar.Yazici(db)

    def ekle(baslik, *anlamlar, osmanli=None, dil="tr", koken=None):
        return y.kayit(baslik=baslik, dil=dil, tur="kelime", kaynak="trwikt", osmanli=osmanli, koken=koken,
                       anlamlar=[(a, None) for a in anlamlar])

    ekle("ben", "(kişi adılı): Teklik birinci kişiyi gösteren söz.")
    ekle("ben", "Tende bulunan ufak leke.", osmanli="بن")
    ekle("el", "Arapça harf-i târif olup kelimelerin başında bulunur.", dil="ota")
    ekle("el", "kolun bilekten parmak uçlarına kadar olan bölümü")
    ekle("kar", "buz kristallerinden oluşan yağış", osmanli="قعر")
    ekle("bakar", "öküz")
    ekle("bakmak", "bakışı bir şeye çevirmek")
    ekle("art", "arka, geri")
    ekle("ard", "un")
    ekle("güzel", "göze hoş gelen")
    db.executescript(aktar.DIZINLER)
    with contextlib.redirect_stdout(io.StringIO()):  # küçük veritabanında olmayan kelimeler için uyarı basar
        aktar.yazilislari_duzelt(db)
        aktar.ana_anlamlari_sec(db)
    assert db.execute("SELECT osmanli FROM kayit WHERE baslik='kar'").fetchone()[0] == "قار"

    r = cozumleme.cozumle(db, "ben el ardından bakar")["kelimeler"]
    assert [k["bicim"] for k in r] == ["ben", "el", "art", "bakmak"], r
    assert r[0]["anlam"].startswith("(kişi adılı)") and r[1]["anlam"].startswith("kolun"), r
    assert r[3]["baska"]["bicim"] == "bakar", r[3]
    assert arama.madde(db, "ben")["kayitlar"][0]["anlamlar"][0]["metin"].startswith("(kişi adılı)")
    for soru in ("güzel ile eş anlamlı", "güzelle eş anlamlı", "güzel ile aynı anlama gelen kelimeler"):
        c = rehber.cozumle(db, soru)
        assert (c["niyet"], c["kavram"]) == ("ilgili", "güzel"), (soru, c["niyet"], c["kavram"])
    assert arama.tamlama_yazimlari("serv i revan") == ["servi revan"]
    assert "hüsni talil" in arama.tamlama_yazimlari("hüsnü talil")


def main():
    hata = 0
    for ad, islev in list(globals().items()):
        if ad.startswith("test_"):
            try:
                islev()
                print(f"✓ {ad}")
            except AssertionError as e:
                hata += 1
                print(f"✗ {ad}: {e}")
    return hata == 0


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
