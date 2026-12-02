"""Bengü — harf / kodlama onarımı, bugünkü yazılış köprüsü ve lügat ayrıştırıcısı için birim testleri.

Veritabanı ya da internet gerektirmez.  Çalıştırma:  python testler/onarim_testi.py
"""
import sqlite3
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "araclar"))
sys.stdout.reconfigure(encoding="utf-8")

from cekirdek import yazilis  # noqa: E402
from cekirdek.normal import ascii_, metin_onar, normal  # noqa: E402
import lugat_derle  # noqa: E402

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
]


def test_metin_onar():
    for girdi, beklenen in METIN:
        assert metin_onar(girdi) == beklenen, (girdi, metin_onar(girdi), beklenen)
    assert metin_onar("قره‌غول") == "قره‌غول"  # Farsça birleştirmeme işareti korunur
    assert ascii_(metin_onar("hik­met")) == "hikmet"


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


def test_lugat_ayristirma():
    b, m = "âhen-dest", "demir elli, eli demir gibi olan. âhen-destâne 4 >L~'-Caİ (b. zf.) : demir elli olanlara yakışırcasına."
    assert lugat_derle._gomuluyu_ayir(b, m) == [("âhen-dest", "demir elli, eli demir gibi olan. "),
                                                 ("âhen-destâne", "demir elli olanlara yakışırcasına.")]
    assert lugat_derle.anlamlara_bol("1.su. 2.deniz. 3.ırmak.") == ["su", "deniz", "ırmak"]
    assert lugat_derle.anlamlara_bol("1) kırmızı şarap; 2) gözyaşı.") == ["kırmızı şarap", "gözyaşı"]
    assert lugat_derle.ocr_temizle("kabile başkan|arı. bo§azlar") == "kabile başkanları. boğazlar"
    assert not lugat_derle.baslik_gecerli("SmSI") and lugat_derle.baslik_gecerli("âb-ı hayat")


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
