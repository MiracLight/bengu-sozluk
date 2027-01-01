"""Bengü — 500.000 maddelik veri paketinin ayrıştırıcıları, aktarım adımları ve derleme dosyaları için birim testleri.

Döküm, tam veritabanı ya da internet gerektirmez.  Çalıştırma:  python testler/veri_testi.py
"""
import contextlib
import gzip
import io
import json
import re
import sqlite3
import sys
import tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "araclar"))
sys.stdout.reconfigure(encoding="utf-8")

from cekirdek.normal import normal, tanim_onar  # noqa: E402
import aktar  # noqa: E402
import aktar_ek  # noqa: E402
import dogruluk  # noqa: E402
import guven  # noqa: E402
import ozgun_havuz  # noqa: E402
from cekirdek import beyit_dizini, rehber  # noqa: E402
import vikimetin  # noqa: E402
import vikipedi  # noqa: E402
import vikisozluk_ek  # noqa: E402

DERLEME = KOK / "veri" / "derleme"

DUZ_METIN = [
    ("'''Gazel''', [[divan edebiyatı]]nda bir [[nazım biçimi|biçimdir]].<ref>x</ref>", "Gazel, divan edebiyatında bir biçimdir."),
    ("''Devlet'' 'nin yazarı", "Devlet'nin yazarı"),
    ("[[Türkistan (şehir)|Türkistan [Yesi]]] kentinde", "Türkistan (Yesi) kentinde"),
    ("<!-- not -->Söz{{kaynak belirt}} biter.", "Söz biter."),
]

SINIF = [  # başlık, vikimetin, beklenen sınıf (None: sözlüğe alınmaz), beklenen başlık
    ("Hayvan Çiftliği", "{{Kitap bilgi kutusu|ad=x}}'''Hayvan Çiftliği''', George Orwell'in Birleşik Krallık'ta 1945'te yayımlanan alegorik romanıdır.",
     "eser", "Hayvan Çiftliği"),  # "Krallık" içindeki "rallı" spor sayılmaz
    ("Kocatepe Camii", "'''Kocatepe Camii''', Ankara'nın Kızılay semtinde bulunan, 1987 yılında ibadete açılan camidir.", "yapı", "Kocatepe Camii"),
    ("Kaynaşma (dil bilimi)", "'''Kaynaşma''', iki ünlünün yan yana gelmesiyle ortaya çıkan ses olayıdır.", "kavram", "Kaynaşma"),
    ("Küçük balaban", "{{Taksokutu|ad=x}}'''Küçük balaban''' (''Ixobrychus minutus''), balıkçılgiller familyasından, sazlıklarda yaşayan bir kuş türüdür.",
     "canlı", "Küçük balaban"),
    ("Yüz Yıl Savaşı", "{{Savaş bilgi kutusu|ad=x}}'''Yüz Yıl Savaşı''', 1337'de başlayan ve 116 yıl sonra 1453'te sona eren savaşlar dizisidir.",
     "kavram", "Yüz Yıl Savaşı"),
    ("Hollandalılar", "{{Etnik grup bilgi kutusu|ad=x}}'''Hollandalılar''', Hollanda'nın çoğunluğunu oluşturan Cermen kökenli bir etnik gruptur.",
     "kavram", "Hollandalılar"),
    ("Erasmusbrug", "'''Erasmusbrug''' (Türkçe: Erasmus Köprüsü), eğik askılı köprü sınıfına giren ve Rotterdam'da nehrin iki yakasını bağlayan köprü.",
     "yapı", "Erasmusbrug"),  # "sınıfına giren" canlı sınıflaması sayılmaz
    ("Örnek TV", "'''Örnek TV''', Türkiye'de yayın yapan bir televizyon kanalıdır.", None, None),  # "kanalı" coğrafya değil
    ("Mehmet Örnek", "'''Mehmet Örnek''' (d. 5 Mayıs 1995), Türk futbolcudur.", None, None),
    ("Örnek (anlam ayrımı)", "'''Örnek''' şu anlamlara gelebilir:", None, None),
]

ESER_SATIRI = [
    ("* ''Tutunamayanlar'' (1972), İletişim Yayınları", ("Tutunamayanlar", "1972", "Roman")),
    ("* Kuyucaklı Yusuf - 1937", ("Kuyucaklı Yusuf", "1937", "Roman")),
    ("* 1945: Ağrı Dağı'nın Eteğinde", ("Ağrı Dağı'nın Eteğinde", "1945", "Roman")),
]


def bos_db():
    db = sqlite3.connect(":memory:")
    db.executescript(aktar.SEMA)
    return db


def baslik_anlam(db):
    return {b: (t, s, m) for b, t, s, m in db.execute(
        "SELECT k.baslik, k.tur, k.sinif, a.metin FROM kayit k LEFT JOIN anlam a ON a.kayit_id=k.id AND a.sira=0 ORDER BY k.id DESC")}


@contextlib.contextmanager
def derleme_klasoru(**dosyalar):
    """aktar_ek'i, yalnız verilen dosyaları içeren geçici bir derleme klasörüyle çalıştırır."""
    eski = aktar_ek.DERLEME
    with tempfile.TemporaryDirectory() as k:
        for ad, icerik in dosyalar.items():
            if ad == "vikipedi":
                with gzip.open(Path(k) / "vikipedi.jsonl.gz", "wt", encoding="utf-8") as f:
                    f.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in icerik)
            else:
                (Path(k) / f"{ad}.json").write_text(json.dumps(icerik, ensure_ascii=False), encoding="utf-8")
        aktar_ek.DERLEME = Path(k)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                yield
        finally:
            aktar_ek.DERLEME = eski


def test_duz_metin():
    for girdi, beklenen in DUZ_METIN:
        assert vikimetin.duz_metin(girdi).strip() == beklenen, (girdi, vikimetin.duz_metin(girdi))


def test_ilk_cumle():
    # Sıra sayısı ve kısaltma noktası cümleyi bitirmez
    assert vikimetin.ilk_cumle("II. Murad, 15. yüzyılda yaşamış Osmanlı padişahıdır. Fatih'in babasıdır.") == "II. Murad, 15. yüzyılda yaşamış Osmanlı padişahıdır."
    assert vikimetin.ilk_cumle("Mescid, Hz. Muhammed döneminden beri kullanılan addır. Sonra yaygınlaştı.").endswith("addır.")


def test_vikipedi_tanimi():
    """Satırı bölünmüş, parantezi kapanmamış ya da şablonla yazılmış girişten tam cümle çıkar."""
    def tanim(ham, baslik="Ad"):
        return vikipedi._tanim(vikimetin.ilk_cumle(vikimetin.parantez_duzelt(vikimetin.giris_paragrafi(vikimetin.duz_metin(ham)))), baslik)

    for ham, beklenen in (
            ("'''Mehmet Âkif Ersoy''' (20 Aralık 1873, İstanbul - 27 Aralık 1936,\n[[İstanbul]]), Türk şairdir. Sonra.",
             "Mehmet Âkif Ersoy (20 Aralık 1873, İstanbul - 27 Aralık 1936, İstanbul), Türk şairdir."),
            ("'''Gazze Şeridi''' (Arapça: Kıta'a Gazze, Akdeniz kıyısında bir sahil şerididir. Sonra.",
             "Gazze Şeridi (Arapça: Kıta'a Gazze, Akdeniz kıyısında bir sahil şerididir."),
            ("'''Adam Smith''' ({{EskiUsulTarihYU|16 Haziran|5 Haziran}} 1723{{snd}}17 Temmuz 1790), İskoç ekonomist.",
             "Adam Smith (16 Haziran 1723 - 17 Temmuz 1790), İskoç ekonomist."),
            ("'''Eugène Sue''' ({{IPA|fr|ø.ʒɛn sy}} (20 Ocak 1804 - 3 Ağustos 1857), Fransız romancı.",
             "Eugène Sue (20 Ocak 1804 - 3 Ağustos 1857), Fransız romancı."),
            ("{{Nihongo|'''Sadao Araki'''|荒木}} (26 Mayıs 1877 - 2 Kasım 1966), Japon asker",
             "Sadao Araki (26 Mayıs 1877 - 2 Kasım 1966), Japon asker.")):
        assert tanim(ham) == beklenen, (ham, tanim(ham))
    assert tanim("(26 Mayıs 1877 - 2 Kasım 1966), Japon asker.", "Sadao Araki").startswith("Sadao Araki (26")
    for s, atlanir in (("Lazarus, şu anlamlara geliyor olabilir;", True), ("Montmorin may refer to the following people.", True),
                       ("Metalepsi genel olarak bilinen adıyla,", True), ("Örenli, Afşin ilçesine bağlı bir mahalledir,", False),
                       ("Hicaz, Arabistan'da bir bölgedir.", False)):
        assert bool(aktar_ek.AYRIM_SAYFASI.search(s)) == atlanir, s


def sayfalar(blok):
    return [d for d in vikipedi.sayfalari_isle(blok) if "bag" not in d]  # son öge bağlantı sayımıdır


def test_vikipedi_siniflari():
    for t, metin, sinif, ad in SINIF:
        r = sayfalar(f"<page><title>{t}</title><ns>0</ns><revision><text>{metin}</text></revision></page>")
        if sinif is None:
            assert r == [], (t, r)
        else:
            assert r and (r[0]["sinif"], r[0]["baslik"]) == (sinif, ad), (t, r)
            assert r[0]["tanim"].endswith("."), r
    assert sayfalar('<page><title>Halide Edip</title><ns>0</ns><redirect title="Halide Edib Adıvar" /></page>') == [
        {"yon": "Halide Edip", "hedef": "Halide Edib Adıvar"}]


def test_vikipedi_es_adlari():
    """Yalnız maddenin kendi metninin doğruladığı eş adlar alınır."""
    d = {"baslik": "Göstergebilim", "sinif": "kavram", "tanim": "Göstergebilim ya da semiyoloji, işaretleri inceleyen bilim dalıdır."}
    assert vikipedi.es_adlar(d, "'''Göstergebilim'''", ["Semiyoloji", "Göstergebilimci", "İmbilim", "P00-P96"]) == [["Semiyoloji", "başka adı"]]
    for ad, baslik in (("P00-P96", "Doğum dönemi hastalıkları"), ("epitel hücreleri", "epitel doku"), ("Endonim", "Endonim ve egzonim")):
        assert vikipedi.es_adi_disi(ad, baslik), ad
    assert not vikipedi.es_adi_disi("Uçan balıkgiller", "Uçanbalıklar")


def test_eser_satiri():
    for satir, beklenen in ESER_SATIRI:
        assert vikipedi.eser_satiri(satir, "Romanları") == beklenen, (satir, vikipedi.eser_satiri(satir, "Romanları"))


def test_vikisozluk_ek():
    turler, _ = vikisozluk_ek.cozumle("==Türkçe==\n===Ad===\n# {{t|dil=tr|edebiyat}} [[örnek]] anlam\n")
    assert turler == [("Ad", [("edebiyat", "örnek anlam")])], turler


def test_iyelik_ve_kucultme():
    for ad, beklenen in (("Oğuz Atay", "Oğuz Atay'ın"), ("Fuzûlî", "Fuzûlî'nin"), ("Ömer Seyfettin", "Ömer Seyfettin'in"), ("Nedîm", "Nedîm'in"),
                         ("Köroğlu", "Köroğlu'nun")):
        assert aktar_ek.iyelik(ad) == beklenen, aktar_ek.iyelik(ad)
    assert aktar_ek._kucult("Gemi makineleri", {"gemi"}) == "gemi makineleri"
    assert aktar_ek._kucult("Küçük balaban", set(), canli=True) == "küçük balaban"
    assert aktar_ek._kucult("Kocatepe Camii", {"kocatepe"}) == "Kocatepe Camii"  # ikinci sözcük de büyükse özel addır


def test_vikipedi_aktarimi():
    db = bos_db()
    y = aktar.Yazici(db)
    y.kayit(baslik="gazel", dil="tr", tur="kelime", kaynak="trwikt", anlamlar=[("Divan şiirinde bir nazım biçimi.", None)])
    y.kayit(baslik="Tatarlar", dil="tr", tur="özel ad", kaynak="trwikt", anlamlar=[("Eskişehir ili Çifteler ilçesine bağlı bir köy.", None)])
    y.kayit(baslik="Ankara", dil="tr", tur="özel ad", kaynak="trwikt", anlamlar=[("Türkiye'nin başkenti.", None)])
    baska = []
    with derleme_klasoru(vikipedi=[
            {"baslik": "Gazel", "sinif": "kavram", "tanim": "Gazel, bir nazım biçimidir."},
            {"baslik": "Tatarlar", "sinif": "kavram", "tanim": "Tatarlar, bir Türk halkıdır."},
            {"baslik": "Ankara", "sinif": "yer", "tanim": "Ankara, Türkiye'nin başkentidir."},
            {"baslik": "Örnek Vakfı", "sinif": "kurum", "tanim": "Örnek Vakfı, 1950'de kurulan bir vakıftır.", "es": [["ÖRVAK", "kısaltması"]]},
            {"baslik": "Göstergebilim", "sinif": "kavram", "tanim": "Göstergebilim ya da semiyoloji, bir bilim dalıdır.",
             "es": [["Semiyoloji", "başka adı"], ["Gazel", "başka adı"]]},
            {"baslik": "Kuyucaklı Yusuf", "sinif": "eser", "tanim": "Kuyucaklı Yusuf, Sabahattin Ali'nin 1937'de yayımlanan romanıdır."},
            {"baslik": "Sabahattin Ali", "sinif": "kişi", "tanim": "Sabahattin Ali, Türk yazardır.", "baska": ["Ali Sabahattin"],
             "eserler": [["Kuyucaklı Yusuf", "1937", "Roman"], ["Değirmen", "1935", "Öykü"]]}]):
        aktar_ek.aktar_vikipedi(y, db, baska)
    ilk = int(db.execute("SELECT deger FROM bilgi WHERE anahtar='ansiklopedi_ilk_id'").fetchone()[0])
    yeni = db.execute("SELECT baslik, tur, sinif FROM kayit WHERE id >= ? ORDER BY id", (ilk,)).fetchall()
    assert ("Tatarlar", "özel ad", "kavram") in yeni, yeni  # köy adı, halk adının yerini tutmaz
    assert not {"Gazel", "gazel", "Ankara"} & {b for b, *_ in yeni}, yeni  # sözlükteki tanım yeter
    assert ("Örnek Vakfı", "özel ad", "kurum") in yeni and ("ÖRVAK", "özel ad", "kurum") in yeni, yeni
    es = {b.lower(): m for b, (_, _, m) in baslik_anlam(db).items()}
    assert es["örvak"].startswith("“Örnek Vakfı” adının kısaltması. "), es["örvak"]
    assert es["semiyoloji"].endswith("ile aynı anlamda. Göstergebilim ya da semiyoloji, bir bilim dalıdır."), es["semiyoloji"]
    assert [b for b, *_ in yeni].count("Kuyucaklı Yusuf") == 1, yeni  # kendi maddesi olan eser listeden yinelenmez
    assert baslik_anlam(db)["Değirmen"][2].startswith("Sabahattin Ali'nin "), baslik_anlam(db)["Değirmen"]
    assert [b for a, b in baska if a == normal("Ali Sabahattin")] == ["Sabahattin Ali"], baska
    assert not db.execute("SELECT 1 FROM kayit WHERE id NOT IN (SELECT kayit_id FROM anlam)").fetchone()


def test_rehber_anlami_en_uste_koyar():
    """Yalnız kelime yazılınca da anlam gelir; aynı adlı şiir (Vuslat) onun önüne geçmez."""
    db = bos_db()
    db.row_factory = sqlite3.Row
    y = aktar.Yazici(db)
    db.execute("INSERT INTO kaynak VALUES ('trwikt','Türkçe Vikisözlük','','','','',1)")
    for b, tur, anlam in (("vuslat", "kelime", "Sevgiliye kavuşma."), ("suç işleyen kimse", "söz öbeği", "Suçlu."),
                          ("damlaya damlaya göl olur", "atasözü", "Küçük birikimler zamanla büyür.")):
        y.kayit(baslik=b, dil="tr", tur=tur, kaynak="trwikt", anlamlar=[(anlam, None)])
    y.kayit(baslik="Ankara", dil="tr", tur="kelime", kaynak="trwikt", aciklama_dili="en", anlamlar=[("a city", None)])
    y.kayit(baslik="Ankara", dil="tr", tur="özel ad", kaynak="trwikt", anlamlar=[("Türkiye'nin başkenti.", None)])
    db.execute("INSERT INTO katalog VALUES (1,'yahya-kemal','Vuslat','vuslat','vuslat','şiir','1961','Kendi Gökkubbemiz',NULL)")
    db.execute("INSERT INTO yazar (id, ad) VALUES ('yahya-kemal','Yahya Kemal Beyatlı')")
    db.executescript(aktar.DIZINLER)
    beyit_dizini.kur(db, lambda d: None)
    for soru, beklenen in (("vuslat", "Sevgiliye kavuşma."), ("Vuslat ne demek?", "Sevgiliye kavuşma."), ("vuslat kelimesinin anlamı nedir", "Sevgiliye kavuşma."),
                           ("suç işleyen kimse ne demek", "Suçlu."), ("damlaya damlaya göl olur", "Küçük birikimler zamanla büyür."),
                           ("Ankara", "Türkiye'nin başkenti.")):
        r = rehber.sor(db, soru)
        ilk = r["bolumler"][0]
        assert ilk["tip"] == "madde" and ilk["veri"]["bulunan"][0]["anlamlar"][0]["metin"] == beklenen, (soru, ilk)
        assert beklenen in r["ozet"], r["ozet"]
        assert not any(b["tip"] == "dize_arastir" and b["veri"]["otomatik"] for b in r["bolumler"]), soru


def test_aciklama_aktarimi():
    db = bos_db()
    y = aktar.Yazici(db)
    for b in ("rüzgar gibi geçmek...", "cevlân", "belirsiz", "leff ü neşir"):
        y.kayit(baslik=b, dil="tr", tur="kelime", kaynak="vikisoz")
    y.kayit(baslik="leff ü neşr", dil="tr", tur="sanat", kaynak="bengu", anlamlar=[("Sırayla karşılık verme sanatı.", None)])
    with derleme_klasoru(bengu_aciklamalar=[
            ["vikisoz", "rüzgar gibi geçmek...", "Çok hızlı geçmek.", "rüzgâr gibi geçmek", "deyim"],
            ["vikisoz", "cevlân", "Dolaşma, gezinme."],
            ["vikisoz", "belirsiz", None],
            ["vikisoz", "leff ü neşir", "Bir söz sanatı.", "leff ü neşr"]]):
        aktar_ek.aktar_aciklamalar(db)
    r = baslik_anlam(db)
    assert set(r) == {"rüzgâr gibi geçmek", "cevlân", "leff ü neşr"}, r
    assert r["rüzgâr gibi geçmek"] == ("deyim", None, "Çok hızlı geçmek."), r
    assert {e for e, in db.execute("SELECT etiket FROM anlam WHERE etiket IS NOT NULL")} == {aktar_ek.BENGU_ACIKLAMA}
    assert db.execute("SELECT count(*) FROM kayit_fts WHERE kayit_fts MATCH 'hizli'").fetchone()[0] == 1  # tam metin araması da güncellenir
    assert db.execute("SELECT count(*) FROM kayit_fts").fetchone()[0] == 3


def test_deyim_terim_aktarimi():
    db = bos_db()
    y = aktar.Yazici(db)
    y.kayit(baslik="göz atmak", dil="tr", tur="deyim", kaynak="trwikt", anlamlar=[("Kısaca bakmak.", None)])
    with derleme_klasoru(deyim_terim=[["göz atmak", "deyim", "Bakmak."], ["çam devirmek", "deyim", "Farkında olmadan kırıcı söz söylemek."]]):
        aktar_ek.aktar_deyim_terim(y, db)
    r = baslik_anlam(db)
    assert r["göz atmak"][2] == "Kısaca bakmak." and r["çam devirmek"] == ("deyim", None, "Farkında olmadan kırıcı söz söylemek."), r
    assert db.execute("SELECT count(*) FROM kayit").fetchone()[0] == 2


def test_deyim_terim_dosyasi():
    veri = json.loads((aktar_ek.DERLEME / "deyim_terim.json").read_text(encoding="utf-8"))
    assert len(veri) > 2700 and len({normal(b) for b, _, _ in veri}) == len(veri)
    for b, tur, a in veri:
        assert tur in ("deyim", "atasözü", "söz öbeği", "kelime") and len(a) > 4 and a.endswith((".", "!", "?")) and a[0] == a[0].upper(), (b, a)
        assert b == b.strip() and "  " not in b + a and not re.search(r"[|\ufffd]", b + a), (b, a)


def test_aciklama_dosyasi():
    satirlar = json.loads((DERLEME / "bengu_aciklamalar.json").read_text(encoding="utf-8"))
    for s in satirlar:
        assert 3 <= len(s) <= 5 and s[0] and s[1], s
        assert s[2] is None or (len(s[2]) > 5 and s[2][-1] in ".!?)”\""), s
    assert len({(s[0], s[1]) for s in satirlar}) == len(satirlar)


def test_turkce_aciklama_aktarimi():
    db = bos_db()
    y = aktar.Yazici(db)
    y.kayit(baslik="nuşin", dil="ota", tur="kelime", kaynak="enwikt-ota", aciklama_dili="en", anlamlar=[("sweet", "İngilizce açıklama")])
    y.kayit(baslik="göz", dil="ota", tur="kelime", kaynak="enwikt-ota", aciklama_dili="en", anlamlar=[("eye", None)])
    y.kayit(baslik="göz", dil="tr", tur="kelime", kaynak="trwikt", anlamlar=[("Görme organı.", None)])
    y.kayit(baslik="libas", dil="tr", tur="kelime", kaynak="trwikt", anlamlar=[("giysi kelimesinin eş anlamlısı", None)],
            ornekler=[(0, "Libasını giydi.", None, None, None, None, None, None)])
    y.kayit(baslik="olmayan söz", dil="tr", tur="kelime", kaynak="enwikt-ceviri", aciklama_dili="en", anlamlar=[("x", None)])
    y.kayit(baslik="silâh-dâr", dil="ota", tur="kelime", kaynak="devellioglu-tanim", anlamlar=[("silâh taşıyan, (bkz. tîğ-dâr)", None)])
    y.kayit(baslik="silih-dâr", dil="ota", tur="kelime", kaynak="devellioglu-tanim", anlamlar=[("(bkz. si- lâh-dâr)", None)])
    y.kayit(baslik="karşılıksız", dil="ota", tur="kelime", kaynak="devellioglu-tanim", anlamlar=[("(bkz. bulunmaz)", None)])
    with derleme_klasoru(turkce_aciklamalar=[["enwikt-ota", "nuşin", "Tatlı, hoş."], ["enwikt-ota", "göz", "Yazılmamalı."],
                                             ["trwikt", "libas", "Giyilen şey; giysi."], ["enwikt-ceviri", "olmayan söz", ""]]):
        aktar_ek.aktar_turkce_aciklamalar(db)

    def anlamlar(b):
        return db.execute("""SELECT k.aciklama_dili, a.metin, a.etiket FROM kayit k JOIN anlam a ON a.kayit_id=k.id
                             WHERE k.baslik=? ORDER BY k.id, a.sira""", (b,)).fetchall()
    assert anlamlar("nuşin") == [("tr", "Tatlı, hoş.", aktar_ek.BENGU_ACIKLAMA), ("tr", "sweet", "İngilizce karşılığı")], anlamlar("nuşin")
    assert anlamlar("göz") == [("en", "eye", None), ("tr", "Görme organı.", None)], anlamlar("göz")  # Türkçe tanımı olan başlığa dokunulmaz
    assert [m for _, m, _ in anlamlar("libas")] == ["Giyilen şey; giysi.", "giysi kelimesinin eş anlamlısı"]
    assert db.execute("SELECT anlam_sira FROM ornek").fetchall() == [(1,)]  # örnek kendi anlamında kalır
    assert not db.execute("SELECT 1 FROM kayit WHERE baslik='olmayan söz'").fetchone()
    assert anlamlar("silih-dâr")[0][1:] == ("silâh-dâr: silâh taşıyan", None), anlamlar("silih-dâr")
    assert len(anlamlar("karşılıksız")) == 1  # hedefi bulunmayan göndermeye anlam uydurulmaz
    assert db.execute("SELECT count(*) FROM kayit_fts WHERE kayit_fts MATCH 'tatli'").fetchone()[0] == 1


def test_lehce_aciklamasi():
    db = bos_db()
    y = aktar.Yazici(db)
    y.kayit(baslik="arpa", dil="tr", tur="kelime", kaynak="trwikt", anlamlar=[("Bir tahıl.", None)])
    y.kayit(baslik="arpa", dil="lhc", tur="kelime", kaynak="enwikt-ota", soz_turu="noun", aciklama_dili="en", anlamlar=[("barley", "İngilizce açıklama")])
    with derleme_klasoru(turkce_aciklamalar=[], lehce_aciklamalar=[["arpa", "noun", "Arpa."], ["yok", "noun", "Yok."]]):
        aktar_ek.aktar_turkce_aciklamalar(db)
    r = db.execute("""SELECT k.dil, k.aciklama_dili, a.metin, a.etiket FROM kayit k JOIN anlam a ON a.kayit_id=k.id ORDER BY k.id, a.sira""").fetchall()
    # Türkiye Türkçesinde aynı yazılışlı madde olsa da lehçe maddesi Türkçe açıklanır; özgün İngilizce karşılık altında kalır
    assert r == [("tr", "tr", "Bir tahıl.", None), ("lhc", "tr", "Arpa.", aktar_ek.BENGU_ACIKLAMA), ("lhc", "tr", "barley", "İngilizce karşılığı")], r
    satirlar = json.loads((DERLEME / "lehce_aciklamalar.json").read_text(encoding="utf-8"))
    assert len({(b, t) for b, t, _ in satirlar}) == len(satirlar) == 142 and all(a[-1] in ".)" for _, _, a in satirlar)


def test_okunusu_eksik_osmanlica_maddeler():
    satirlar = json.loads((DERLEME / "okunus_ekle.json").read_text(encoding="utf-8"))
    assert len({(s[0], s[1]) for s in satirlar}) == len(satirlar) > 400
    assert all(re.search("[\u0600-\u06ff]", s[0]) and not re.search("[\u0600-\u06ff]|gerekiyor", s[2]) for s in satirlar)
    eksik = "alfabe çevirisi gerekiyor"

    def madde(yazi, tur, *tanimlar):
        return {"word": yazi, "lang_code": "ota", "pos_title": tur, "senses": [{"glosses": t} for t in tanimlar],
                "forms": [{"form": eksik, "tags": ["transliteration"]}, {"form": yazi}]}
    maddeler = [madde("بس", "Ad", ["yeter"]), madde("ارضا", "Belirteç", ["enine"]), madde("وهاب", "Özel ad", ["yanlış tanım"]),
                madde("ابالت", "Ad", ["abalet"]), madde("ككك", "Ad", ["okunuşu listede olmayan"]),
                madde("اغنام", "Ad", ["Çoğul ad çekimi.", "koyunlar"], ["Çoğul ad çekimi.", "koyunlar"])]
    db, eski, eski_derleme = bos_db(), aktar.HAM, aktar.DERLEME
    with tempfile.TemporaryDirectory() as k:
        (Path(k) / "trwiktionary").mkdir()
        with gzip.open(Path(k) / "trwiktionary" / "trwiktionary.jsonl.gz", "wt", encoding="utf-8") as f:
            f.writelines(json.dumps(m, ensure_ascii=False) + "\n" for m in maddeler)
        (Path(k) / "okunus_ekle.json").write_text(json.dumps([
            ["بس", "Ad", "bes"], ["ارضا", "Belirteç", "arzan", "عرضا"], ["وهاب", "Özel ad", "Vehhâb", "Karşılıksız veren."],
            ["ابالت", "Ad", ""], ["اغنام", "Ad", "ağnâm"]], ensure_ascii=False), encoding="utf-8")
        cikti = io.StringIO()
        try:
            aktar.HAM = aktar.DERLEME = Path(k)
            with contextlib.redirect_stdout(cikti):
                aktar.aktar_trwikt(aktar.Yazici(db), db, {})
        finally:
            aktar.HAM, aktar.DERLEME = eski, eski_derleme
    r = db.execute("SELECT k.baslik, k.osmanli, a.metin FROM kayit k JOIN anlam a ON a.kayit_id=k.id ORDER BY k.id").fetchall()
    assert r == [("bes", "بس", "yeter"), ("arzan", "عرضا", "enine"), ("Vehhâb", "وهاب", "Karşılıksız veren."), ("ağnâm", "اغنام", "(çoğul) koyunlar")], r
    assert "bilinmeyen 1 Osmanlıca" in cikti.getvalue(), cikti.getvalue()


def test_turkce_aciklama_dosyasi():
    satirlar = json.loads((DERLEME / "turkce_aciklamalar.json").read_text(encoding="utf-8"))
    assert len(satirlar) > 12000 and len({(k, b) for k, b, _ in satirlar}) == len(satirlar)
    kaynaklar = {k[0] for k in aktar.KAYNAKLAR}
    for kaynak, baslik, aciklama in satirlar:
        assert kaynak in kaynaklar and baslik, (kaynak, baslik)
        assert not aciklama or (len(aciklama) > 3 and aciklama[-1] in ".!?)”\"…"), (baslik, aciklama)
        assert not re.search(r"eş ?anlamlısı\W*$|^\W*bkz", aciklama), (baslik, aciklama)


def test_sanatlar_dosyasi():
    liste = json.loads((DERLEME / "sanatlar.json").read_text(encoding="utf-8"))
    kimlik = {s["id"] for s in liste}
    assert len(kimlik) == len(liste) >= 200
    for s in liste:
        assert s["tur"] in ("sanat", "terim") and s["alt_tur"] and s["donem"] and s["anlamlar"] and all(s["anlamlar"]), s["id"]
        assert not [i for i in s["ilgili"] if i not in kimlik], (s["id"], s["ilgili"])
        assert not s["osmanli"] or re.search(r"[\u0600-\u06ff]", s["osmanli"]), s["id"]


# Taranmış lügatlerde düzeltilen maddeler: başlık -> anlamında geçmesi gereken, geçmemesi gereken
LUGAT_DUZELTMELERI = [
    ("ser-tarîk", "tâbirlerindendir", "tâbirlerindendirl"),
    ("şeyh-i fâni", "kadir olmayan", "olmıyan"),
    ("hıyâr-ı şart", "huk. akitte", "meçe"),
    ("anka", "olmayan bir kuş", "bir kus,"),
    ("tenâfür", "bir arada bulunması", "a, rada"),
]


def _lugatler():
    for dosya in ("lugat_devellioglu.json", "kanar.json"):
        for m in json.loads((DERLEME / dosya).read_text(encoding="utf-8")):
            yield dosya, m


def test_lugat_yazimi():
    """Tarama artıkları, kaymış simgeler ve eski yazımlar lügat tanımlarına geri dönmesin."""
    cop = re.compile(r"[•^■£®©$@\\~►♦✓€±°«»_<>{}|#*�]")
    harf_ici = re.compile(r"[a-zçğıöşüâîû][A-ZÇĞİÖŞÜÂÎÛ]")
    eski = re.compile(r"(?:mıyan|miyen)\b")
    etiket = re.compile(r"(?:mec|huk|tas|ed|bot|zool|mat|fiz|kim|müz|gr|hek|ask|astr|fels)\.")
    gorulen = set()
    for dosya, m in _lugatler():
        kimlik = (dosya, m["baslik"], m.get("osmanli"), tuple(m["anlamlar"]))
        assert kimlik not in gorulen, kimlik
        gorulen.add(kimlik)
        assert dosya == "kanar.json" or not re.search(r"-(?:ı|i|ül|ün|ür|üs|üş)$", m["baslik"]), kimlik  # yarım kalmış başlık: "şeyh-ül"
        assert m["anlamlar"] and all(a.strip() == a and a for a in m["anlamlar"]), kimlik
        for a in m["anlamlar"]:
            assert not cop.search(a) and "\u0307" not in a, kimlik
            assert not harf_ici.search(a) and not eski.search(a), kimlik
            assert not etiket.fullmatch(a), kimlik  # yalnız "mec." yazan boş anlam
            assert not re.search(r"(?:^|[\s:;,.])(?:mec|huk|bot|zool|gr|hek|astr|fiz|kim|mat|fr|lât)$|[:;,(\-=]$", a), kimlik  # yarım kalmış anlam
            assert a.count("(") == a.count(")") and a.count("[") == a.count("]") and a.count('"') % 2 == 0, kimlik
            assert "  " not in a and not re.search(r"\s[,;](?:\s|$)", a), kimlik


def test_lugat_duzeltmeleri():
    anlam = {}
    for _, m in _lugatler():
        anlam.setdefault(m["baslik"], []).extend(m["anlamlar"])
    for baslik, var, yok in LUGAT_DUZELTMELERI:
        metin = " ".join(anlam.get(baslik, []))
        assert metin and var in metin and yok not in metin, (baslik, metin)


def test_lugat_korunur():
    """Ayrıştırıcı, elle düzeltilmiş lügat dosyasının üzerine açıkça istenmeden yazmaz."""
    import lugat_derle
    once, eski = (DERLEME / "kanar.json").read_bytes(), sys.argv
    try:
        sys.argv = ["lugat_derle.py", "--kanar", "olmayan.txt"]
        try:
            lugat_derle.main()
        except SystemExit as e:
            assert "--uzerine-yaz" in str(e.code)
        else:
            raise AssertionError("uyarı verilmedi")
    finally:
        sys.argv = eski
    assert (DERLEME / "kanar.json").read_bytes() == once


# ---------- 1.6.0: ilk anlam, kişi kartı, karşılık etiketi ----------
def test_zayif_anlam():
    from cekirdek.normal import ad_tanimi, karsilik_mi, zayif_anlam
    for metin, baslik in (("uçurum kelimesinin eş anlamlısı", "yar"), ("Türk", "Türk"), ("hayal sözcüğünün çekimi:; belirtme tekil", "hayali"),
                          ("hayalî kavramının yanlış kullanımı", "hayali"), ("(bkz. sıbyân)", "sıbye")):
        assert zayif_anlam(metin, baslik), metin
    for metin in ("yer çekiminin etkisiyle aşağıya inmek.", "Bir erkek adı.", "cümle içinde iki yüklemi birbirine bağlar", "kıyı"):
        assert not zayif_anlam(metin, "x"), metin
    assert ad_tanimi("Bir erkek adı.") and not ad_tanimi("Türkiye Cumhuriyeti sınırları içinde yaşayan halk")
    assert karsilik_mi("öğretici, öğretmen, muallim", "öğretmen") and karsilik_mi("su", "su") and karsilik_mi("deniz (bkz. bahr)", "deniz")
    for metin, kelime in (("kitap, mecmua, makale başlığı", "kitap"), ("at, araba, otomobil gibi kara taşıtları", "araba"),
                          ("deniz, nehir, göl kenarı, yalı, kıyı", "deniz"), ("dört unsur ateş, hava, su, toprak", "su")):
        assert not karsilik_mi(metin, kelime), metin


def test_ilk_anlam_ve_kisi_karti():
    from cekirdek import arama, ceviri
    db = bos_db()
    db.row_factory = sqlite3.Row
    db.executemany("INSERT INTO kaynak VALUES (?,?,?,?,?,?,?)", aktar.KAYNAKLAR)
    y = aktar.Yazici(db)
    y.kayit(baslik="baki", dil="tr", tur="kelime", kaynak="trwikt", anlamlar=[("ölümsüz kelimesinin eş anlamlısı", None), ("Kalıcı olan.", None)],
            ornekler=[(0, "birinci", None, None, None, None, None, None), (1, "ikinci", None, None, None, None, None, None)])
    y.kayit(baslik="Türk", dil="tr", tur="kelime", kaynak="trwikt", anlamlar=[("Türk", None)])
    y.kayit(baslik="Türk", dil="tr", tur="özel ad", kaynak="trwikt", anlamlar=[("Türkçe konuşan soy.", None)])
    y.kayit(baslik="yar", dil="tr", tur="kelime", kaynak="trwikt", anlamlar=[("kıyı", None)])
    y.kayit(baslik="yâr", dil="tr", tur="kelime", kaynak="trwikt", koken="Fa", anlamlar=[("sevgili", None)])
    y.kayit(baslik="bilgi", dil="tr", tur="kelime", kaynak="trwikt", anlamlar=[("Öğrenilen şey.", None)])
    mal = y.kayit(baslik="malumat", dil="ota", tur="kelime", kaynak="trwikt", koken="Ar", anlamlar=[("bilgi", None)])
    y.kayit(baslik="bilgisayar", dil="tr", tur="kelime", kaynak="trwikt", anlamlar=[("Elektronik aygıt.", None)])
    db.execute("INSERT INTO karsilik (tr_norm,kayit_id,puan,yol,bonus) VALUES ('bilgi',?,3.1,'tanım',0)", (mal,))
    db.executemany("INSERT INTO yazar (id, ad, gorunen, yasam, biyografi) VALUES (?,?,?,?,?)",
                   [("fuzuli", "Fuzûlî", None, "ö. 1556", "Divan şairi."), ("kanuni", "Kanuni Sultan Süleyman", "Kanuni Sultan Süleyman (Muhibbî)", "", ""),
                    ("tanpinar", "Ahmet Hamdi Tanpınar", None, "", ""), ("bilgi", "Ayşe Bilgi", None, "", "")])
    aktar.gondermeleri_sona_al(db)
    with derleme_klasoru(ana_anlam={"yâr": "sevgili"}):
        aktar.ana_anlamlari_sec(db)
    assert [r[0] for r in db.execute("SELECT metin FROM ornek ORDER BY anlam_sira")] == ["ikinci", "birinci"]  # örnek anlamıyla gider

    def ilk(q):
        return arama.ara(db, q)["sonuclar"][0]["kayitlar"][0]["anlam"], arama.madde(db, q)["kayitlar"][0]["anlamlar"][0]["metin"]
    assert ilk("baki") == ("Kalıcı olan.",) * 2, ilk("baki")
    assert ilk("Türk") == ("Türkçe konuşan soy.",) * 2, ilk("Türk")
    assert ilk("yar") == ("sevgili",) * 2, ilk("yar")
    for q, beklenen in (("fuzuli", ["fuzuli"]), ("Muhibbî", ["kanuni"]), ("Tanpınar", ["tanpinar"]), ("bilgi", []), ("baki", [])):
        assert [k["id"] for k in arama.ara(db, q)["yazarlar"]] == beklenen, q  # sözlükte kelime olan soyadı kişi kartı açmaz
    assert ceviri.turkceden_osmanlicaya(db, "bilgiler")["oneriler"][0]["madde"] == "malumat"
    assert not ceviri.turkceden_osmanlicaya(db, "bilgisayar")["oneriler"]


def test_ad_yazilislari():
    satirlar = json.loads((DERLEME / "ad_yazilis.json").read_text(encoding="utf-8"))
    from cekirdek.normal import arap_mi
    assert len(satirlar) > 450 and all(arap_mi(json.dumps(s, ensure_ascii=False)) for s in (satirlar if isinstance(satirlar, list) else satirlar.items()))


def test_vektor_nicelemesi():
    try:
        import numpy as np
    except ImportError:
        print("  (numpy yok, atlandı)")
        return
    from cekirdek import anlam
    v = np.random.default_rng(1).normal(size=(200, 64)).astype("float32")
    v /= np.linalg.norm(v, axis=1, keepdims=True)
    q, olcek = anlam.nicele(v)
    assert q.dtype == np.int8 and np.abs(q * np.asarray(olcek).reshape(-1, 1) - v).max() < 0.005


def test_tanim_onar():
    for ham, dogru in [
            ("# Pide yapan veya satan kimse", "Pide yapan veya satan kimse"), ("Sona ermek, tamamlanmak:", "Sona ermek, tamamlanmak"),
            ("Deve) Çöktürülerek oturtulmak.", "(Deve) Çöktürülerek oturtulmak."), ("/eskimiş)Kerpiç", "(eskimiş) Kerpiç"),
            ("kokulu bir bitki (Geranium", "kokulu bir bitki (Geranium)"), ("sularının yükselme|yükselmesi, çekilme", "sularının yükselmesi, çekilme"),
            ("atom numarası 59 ,simgesi Pr", "atom numarası 59, simgesi Pr"), ("3. tekil şahıs şahıs zamiri", "3. tekil şahıs zamiri"),
            ("Bir moğol klanı http://en.wikipedia.org/wiki/Kiyad", "Bir moğol klanı"), ("(*Yalvaç)-(Isparta ağzı) ölmek", "(Yalvaç)-(Isparta ağzı) ölmek"),
            (".", ""), ("<", ""), (": [:]", ""),
            # dokunulmayacaklar: ikilemeler, bilimsel ad, maddeli tanım, üç nokta
            ("azar azar, zaman zaman", "azar azar, zaman zaman"), ("bir kuş (Grus grus).", "bir kuş (Grus grus)."),
            ("...-den, ...-e kadar", "...-den, ...-e kadar"), ("sessiz olun:)", "sessiz olun:)"), ("için için yanmak", "için için yanmak"),
            ("(A*b) kümesi", "(A*b) kümesi"), ("W", "W")]:
        assert tanim_onar(ham) == dogru, (ham, tanim_onar(ham))


def test_ayrim_sayfasi_tanim_degildir():
    for m in ("Bree, şu anlamlara geliyor olabilir;", "Nelson ile şu maddeler kastedilmiş olabilir", "Müftü Camii, şu yapıları niteleyebilir;"):
        assert aktar_ek.AYRIM_SAYFASI.search(m), m
    for m in ("Mizantropi, insanlardan nefret etmek anlamına gelir.", "Dioksin, çeşitli farklı maddeleri ifade edebilir."):
        assert not aktar_ek.AYRIM_SAYFASI.search(m), m


def _guven_db():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript(aktar.SEMA)
    db.executemany("INSERT INTO kaynak VALUES (?,?,?,?,?,?,?)", aktar.KAYNAKLAR)
    y = aktar.Yazici(db)
    for baslik, kaynak, anlam, etiket in [
            ("denemekelime", "trwikt", "yürek parçalayan, acıklı", None), ("denemekelime", "devellioglu-tanim", "yürek paralayan, parçalayan", None),
            ("denemekelime", "enwikt-ceviri", "acıklı, yürek parçalayan", aktar_ek.BENGU_ACIKLAMA), ("başkakelime", "trwikt", "bir tür kuş", None),
            ("başkakelime", "vikipedi", "Fransa'da bir köprü", None)]:
        y.kayit(baslik=baslik, dil="tr", tur="kelime", kaynak=kaynak, anlamlar=[(anlam, etiket)])
    return db


def test_guven():
    """Aynı anlam başka kaynakta da varsa yazılır; yapay zekâ açıklaması kaynağına mal edilmez ve başkasına dayanak olmaz."""
    db, eski = _guven_db(), guven.DERLEME
    with tempfile.TemporaryDirectory() as k, contextlib.redirect_stdout(io.StringIO()):
        (Path(k) / "lugat_devellioglu.json").write_text(json.dumps(
            [{"baslik": "denemekelime", "anlamlar": ["yürek paralayan, parçalayan"]}]), encoding="utf-8")
        guven.DERLEME = Path(k)
        try:
            guven.kur(db, aktar.anlam_kokleri)
        finally:
            guven.DERLEME = eski
    dayanak = {(k, a) for k, a in db.execute("SELECT kayit_id, kaynak FROM dayanak")}
    assert {(1, "Devellioğlu"), (2, "Vikisözlük"), (3, "Vikisözlük"), (3, "Devellioğlu")} == dayanak, dayanak
    from cekirdek import guven as oku
    assert [oku.duzey(k, e) for k, e in [("devellioglu", [oku.YAPAY]), ("enwikt-ota", [oku.YAPAY, "İngilizce açıklama"]), ("kanar", [None]),
                                         ("bengu", [None]), ("vikikaynak", [None]), ("vikipedi", ["eser"])]] == \
        ["yapay", "karma", "basili", "derleme", "derlem", "topluluk"]
    k = oku.ekle(db, [{"id": 1, "kaynak_id": "trwikt", "anlamlar": [{"etiket": None}]}])[0]
    assert k["guven"]["ek"] == "Aynı anlam Devellioğlu'nda da var." and "uzman" not in k["guven"]["metin"]
    db.execute("DROP TABLE dayanak")  # tablosu olmayan eski veritabanı
    assert oku.ekle(db, [{"id": 1, "kaynak_id": "trwikt", "anlamlar": [{"etiket": None}]}])[0]["guven"]["ek"] == ""


def test_dogruluk_denetimi_kusuru_bulur():
    db = _guven_db()
    sayim = lambda: {ad: len(liste) for ad, liste in dogruluk.kurallar(db) if liste}  # noqa: E731
    assert sayim() == {}, sayim()
    db.execute("INSERT INTO kayit (id, baslik, norm, ascii, dil, tur, kaynak_id, osmanli) VALUES (90,'boş','boş','bos','tr','kelime','trwikt','اندازه cm')")
    db.execute("INSERT INTO kayit (id, baslik, norm, ascii, dil, tur, kaynak_id) VALUES (91,'cefâ','cefa','cefa','ota','kelime','devellioglu-tanim')")
    db.executemany("INSERT INTO anlam VALUES (?,?,?,?)", [(91, 0, "[[eziyet]] yap arak", None), (99, 0, "yetim", None)])
    db.execute("INSERT INTO metin (id, sayfa) VALUES (1, 'x')")
    db.execute("INSERT INTO satir (metin_id, sira, kita, metin) VALUES (1, 0, 0, 'Derleyen: Muzaffer Sarısözen')")
    assert len(sayim()) == 6, sayim()


def test_duzeltme_dosyalari():
    """Elle düzeltme dosyalarının biçimi: bozuk satır derlemede sessizce atlanmasın."""
    arap = re.compile(r"[\u0600-\u06ff]")
    for eski, yeni, *sart in json.loads((DERLEME / "baslik_duzeltme.json").read_text(encoding="utf-8")):
        assert eski and yeni and eski != yeni and len(sart) <= 1, eski
    gorulen = set()
    for baslik, eski, yeni, *parca in json.loads((DERLEME / "yazilis_duzeltme.json").read_text(encoding="utf-8")):
        assert arap.search(eski) and (not yeni or arap.search(yeni)) and eski != yeni and len(parca) <= 1, baslik
        assert (baslik, eski, *parca) not in gorulen, baslik
        gorulen.add((baslik, eski, *parca))
    adlar = json.loads((DERLEME / "ad_yazilis.json").read_text(encoding="utf-8"))
    kaynaksiz = [x for x in (adlar if isinstance(adlar, list) else adlar.get("adlar", [])) if "genel" in x]
    assert len(kaynaksiz) <= 1, kaynaksiz
    for dosya in ("lugat_devellioglu.json", "kanar.json"):
        for m in json.loads((DERLEME / dosya).read_text(encoding="utf-8")):
            assert m["anlamlar"] and all(re.search(r"\w{2}", a) and not dogruluk.LUGAT.search(a) for a in m["anlamlar"]), (dosya, m["baslik"])


def test_ozgun_havuz_dosyasi():
    """Havuzdaki her madde kurallara uygun, tek ve telifli tanımdan alıntı içermiyor."""
    havuz = ozgun_havuz.havuz_oku()
    kusur = [(m["baslik"], k) for m in havuz if (k := ozgun_havuz.madde_denetle(m))]
    assert havuz and not kusur, kusur[:5]
    normlar = [normal(m["baslik"]) for m in havuz]
    assert len(set(normlar)) == len(normlar)
    assert not (b := ozgun_havuz.benzerlik(havuz)), b
    acik, lugat = ozgun_havuz.acik_tanimli(), {b for k in ozgun_havuz.telifli_basliklar().values() for b in k["yazilislar"]}
    assert acik == sorted(set(acik)) and set(acik) <= lugat, sorted(set(acik) - lugat)[:20]
    assert ozgun_havuz.madde_denetle({"baslik": "x", "durum": "tamam", "guven": "yüksek", "anlamlar": ["(bkz. y) bkz. z"], "dayanak": []})
    dusuk = {"baslik": "x", "guven": "düşük", "anlamlar": ["uzaklık"], "dayanak": ["turetme"]}
    assert ozgun_havuz.madde_denetle({**dusuk, "durum": "tamam"}) and not ozgun_havuz.madde_denetle({**dusuk, "durum": "incele"})


def test_ozgun_tanim_lugatin_yerini_alir():
    """tamam: lügat maddesi alınmaz · eksik: yalnız yeni anlamı eklenir · incele: lügat kalır ·
    açık tanımlı listesindeki başlığın lügat maddesi alınmaz · izin çıkınca hepsi geri gelir."""
    havuz = [{"baslik": "nây", "durum": "tamam", "guven": "yüksek", "anlamlar": ["kamıştan üflemeli çalgı"], "dayanak": ["steingass", "metin"], "osmanli": "نای"},
             {"baslik": "illâ", "durum": "eksik", "guven": "yüksek", "anlamlar": ["dışında"], "dayanak": ["wikt-ota"]},
             {"baslik": "herr", "durum": "incele", "guven": "yok", "anlamlar": [], "dayanak": []}]
    lugat = [{"baslik": b, "anlamlar": [a]} for b, a in (("nây", "boru, düdük"), ("na'y", "uzaklık"), ("illâ", "mutlaka"), ("herr", "kedi"), ("âb", "su"))]
    eski, sonuc = (aktar.DERLEME, ozgun_havuz.HAVUZ, aktar.TELIF_IZNI), {}
    with tempfile.TemporaryDirectory() as k, contextlib.redirect_stdout(io.StringIO()):
        aktar.DERLEME, ozgun_havuz.HAVUZ = Path(k), Path(k) / "havuz.json"
        (Path(k) / "lugat_devellioglu.json").write_text(json.dumps(lugat), encoding="utf-8")
        ozgun_havuz.HAVUZ.write_text(json.dumps(havuz), encoding="utf-8")
        (Path(k) / "acik_tanimli.json").write_text(json.dumps(["âb"]), encoding="utf-8")
        try:
            for izin in (False, True):
                aktar.TELIF_IZNI, db = izin, bos_db()
                y = aktar.Yazici(db)
                aktar.aktar_ozgun(y, db)
                aktar.aktar_lugat(y, db)
                db.execute("CREATE TABLE dayanak (kayit_id INTEGER, kaynak TEXT, PRIMARY KEY (kayit_id, kaynak))")
                aktar.ozgun_dayanaklari(db)
                sonuc[izin] = [(b, s) for b, s in db.execute("SELECT baslik, kaynak_id FROM kayit ORDER BY id")]
                assert db.execute("SELECT kaynak FROM dayanak WHERE kayit_id=1").fetchall() == [("Steingass",)]
        finally:
            aktar.DERLEME, ozgun_havuz.HAVUZ, aktar.TELIF_IZNI = eski
    ozgun = [("nây", "bengu-ozgun"), ("illâ", "bengu-ozgun")]
    lug = [(b, "devellioglu-tanim") for b in ("nây", "na'y", "illâ", "herr", "âb")]
    assert sonuc[False] == ozgun + lug[1:-1], sonuc[False]
    assert sonuc[True] == ozgun + lug, sonuc[True]


def test_ozgun_havuz_ses_esleme():
    ses = ozgun_havuz.ses
    assert ses("çâk") == ses("chāk", "en") == ses("tchak", "fr") and ses("şeb") == ses("shab", "en") == ses("šab", "en") != ses("seb")
    assert ozgun_havuz.es_yazimlar("sebeb") == ["sebep"] and "nutuk" in ozgun_havuz.es_yazimlar("nutk") and "hat" in ozgun_havuz.es_yazimlar("hatt")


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
