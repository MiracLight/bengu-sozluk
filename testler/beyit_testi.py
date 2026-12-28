"""Bengü — beyit araması: derlem okuyucusu, beyit dizini, sıralama, bulanık arama, süzgeçler, kelime açıklamaları.

Küçük bir deneme veritabanı kurar; gerçek veritabanı, anlam modeli ya da internet gerektirmez.
Çalıştırma:  python testler/beyit_testi.py
"""
import sqlite3
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "araclar"))

import aktar  # noqa: E402  (şema tek yerde dursun)
import vikikaynak  # noqa: E402
from cekirdek import beyit_dizini, beyit_yorum, cozumleme, derlem, mazmun, sik_kelime  # noqa: E402
from cekirdek.normal import ascii_, normal  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")

YAZARLAR = [("muhibbi", "Kanuni Sultan Süleyman (Muhibbî)", "1494 – 1566", "islami", "Divan"),
            ("fuzuli", "Fuzûlî", "1480? – 1556", "islami", "Divan"), ("yunus", "Yunus Emre", "1240 – 1321", "gecis", "Tekke"),
            ("fikret", "Tevfik Fikret", "1867 – 1915", "bati", "Yeni"), ("halk", "Anonim türküler", None, "islami", "Halk")]
# (yazar, eser, sayfa, kıtalar)
METINLER = [
    ("muhibbi", "Divan", "Halk içinde muteber", ["Halk içinde mu’teber bir nesne yok devlet gibi\nOlmaya devlet cihânda bir nefes sıhhat gibi",
                                                 "Saltanat didükleri ancak cihân gavgâsıdur\nOlmaya baht u sa‘âdet dünyede vahdet gibi"]),
    ("fuzuli", "Divan", "Su Kasidesi", ["Saçma ey göz eşkden gönlümdeki odlara su\nKim bu denlü dutuşan odlara kılmaz çâre su",
                                        "Âb-gûndur günbed-i devvâr rengi bilmezem\nYâ muhît olmış gözümden günbed-i devvâre su"]),
    ("fuzuli", "Divan", "Beni candan usandırdı", ["Beni cândan usandırdı cefâdan yâr usanmaz mı\nFelekler yandı âhımdan murâdım şem‘i yanmaz mı",
                                                  "Kamu bîmârına cânân devâ-yı derd eder ihsân\nNiçün kılmaz mana dermân meni bîmâr sanmaz mı"]),
    ("yunus", "Divan", "Aşkın aldı benden beni", ["Aşkın aldı benden beni\nBana seni gerek seni\nBen yanarım dünü günü\nBana seni gerek seni"]),
    ("fikret", "Rübâb-ı Şikeste", "Sis", ["Sarmış yine âfâkını bir dûd-ı munannid,\nBir zulmet-i beyzâ ki peyâpey mütezâyid."]),
    ("halk", "Türküler", "Gülüm", ["Gül dalında öter bülbül\nYârin zülfü kara sümbül"]),
    ("fikret", "Mektup", "Bir mektup", ["Dün akşam uzun uzadıya konuştuğumuz meseleyi bugün yeniden düşündüm ve size bu mektubu yazmaya karar verdim efendim."]),
]
# (başlık, tür, köken, anlam)
MADDELER = [("yâr", "kelime", "Fa", "sevgili"), ("yar", "kelime", "T", "uçurum"), ("aşk", "kelime", "Ar", "aşırı sevgi"),
            ("cihân", "kelime", "Fa", "dünya"), ("nefes", "kelime", "Ar", "soluk"), ("gönül", "kelime", "T", "kalbin duygu kaynağı"),
            ("usanmak", "kelime", "T", "bıkmak"), ("yanmak", "kelime", "T", "tutuşmak"), ("olmak", "kelime", "T", "varlık kazanmak"),
            ("gibi olmak", "deyim", "T", "bir duyguya yaklaşmak"), ("göz", "kelime", "T", "görme organı"), ("devlet", "kelime", "Ar", "talih"),
            ("oğul", "kelime", "T", "erkek evlat"), ("vermek", "kelime", "T", "sunmak"), ("gece", "kelime", "T", "günün karanlık bölümü")]


def deneme_veritabani():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript(aktar.SEMA)
    for i, (baslik, tur, koken, anlam) in enumerate(MADDELER, 1):
        db.execute("INSERT INTO kayit (id, baslik, norm, ascii, dil, tur, koken, kaynak_id) VALUES (?,?,?,?,'tr',?,?,'trwikt')",
                   (i, baslik, normal(baslik), ascii_(baslik), tur, koken))
        db.execute("INSERT INTO anlam VALUES (?,1,?,NULL)", (i, anlam))
    db.execute("INSERT INTO cekim (norm, lemma) VALUES ('gönlümdeki', 'gönül')")
    for k, ad, yasam, donem, gelenek in YAZARLAR:
        db.execute("INSERT INTO yazar (id, ad, gorunen, yasam, donem, gelenek) VALUES (?,?,?,?,?,?)", (k, ad, ad, yasam, donem, gelenek))
    bilgi = {k: (d, g) for k, _, _, d, g in YAZARLAR}
    sid = 0
    for mid, (yid, eser, sayfa, kitalar) in enumerate(METINLER, 1):
        db.execute("INSERT INTO metin (id, yazar_id, eser, sayfa, donem, gelenek) VALUES (?,?,?,?,?,?)", (mid, yid, eser, sayfa, *bilgi[yid]))
        sira = 0
        for kita, dizeler in enumerate(kitalar):
            for d in dizeler.split("\n"):
                sid += 1
                db.execute("INSERT INTO satir (id, metin_id, sira, kita, metin) VALUES (?,?,?,?,?)", (sid, mid, sira, kita, d))
                sira += 1
    db.executescript(aktar.DIZINLER)
    beyit_dizini.kur(db, lambda d: {"tur": "aruz", "ad": "deneme vezni", "guven": 0.9} if "devlet gibi" in d[0] else None)
    db.commit()
    return db


def bul(db, soz, **k):
    return derlem.ara(db, soz, anlamsal=k.pop("anlamsal", False), **k)


def ilk(r):
    return r["satirlar"][0]["dizeler"][0]["metin"] if r["satirlar"] else None


def test_soz_iki_dizeye_dagilsa_da_bulunur(db):
    r = bul(db, "halk içinde muteber nefes sıhhat")
    assert ilk(r).startswith("Halk içinde") and r["satirlar"][0]["kapsama"] == 1 and not r["yakin"], r
    d = r["satirlar"][0]["dizeler"][0]
    assert [d["metin"][a:b] for a, b in d["vurgu"]] == ["Halk", "içinde", "mu’teber"], d


def test_eski_yazim_ve_isaretsiz_yazim(db):
    for soz in ("beni candan usandirdi", "BENİ CANDAN USANDIRDI", "sema yanmaz mı muradım", "dedikleri ancak cihan kavgasıdır"):
        assert bul(db, soz)["toplam"], soz
    assert ilk(bul(db, "saltanat dedikleri ancak cihan kavgasıdır")).startswith("Saltanat didükleri")


def test_yanlis_hatirlanan_dize(db):
    r = bul(db, "halk arasında mutebar bir şey yok devlet gbi")
    assert ilk(r).startswith("Halk içinde"), r["satirlar"][:2]
    assert ilk(bul(db, "aşkın beni aldı bana seni gerek")).startswith("Aşkın aldı")


def test_tirnak_haric_ve_joker(db):
    assert bul(db, '"nefes sıhhat"')["toplam"] == 1
    assert bul(db, '"sıhhat nefes"')["toplam"] == 0
    hepsi, haric = bul(db, "devlet")["toplam"], bul(db, "devlet -halk")["toplam"]
    assert haric < hepsi, (hepsi, haric)
    assert bul(db, "usan*")["toplam"] == 1


def test_siir_adi_ve_sair_adi(db):
    r = bul(db, "su kasidesi")
    assert r["toplam"] == 2 and all(x["yazar"] == "Fuzûlî" for x in r["satirlar"]), r
    siirler, sairler = derlem.siir_bul(db, "su kasidesi")
    assert siirler[0]["siir"] == "Su Kasidesi", siirler
    assert derlem.siir_bul(db, "yunus emre")[1][0]["id"] == "yunus"


def test_sozun_kendisi_varsa_yalniz_kunyesi_uyanlar_gelmez(db):
    r = bul(db, "beni candan")
    assert [x["siir"] for x in r["satirlar"]] == ["Beni candan usandırdı"], [x["siir"] for x in r["satirlar"]]


def test_suzgecler_ve_sayilari(db):
    r = bul(db, "su", yazar="fuzuli")
    assert r["toplam"] and all(x["yazar_id"] == "fuzuli" for x in r["satirlar"])
    r = bul(db, "", vezin="deneme vezni")  # kelimesiz: yalnız süzgeçle gezme
    assert r["toplam"] == 2 and r["satirlar"][0]["vezin"] == "deneme vezni", r
    assert bul(db, "mektubu", tur="siir")["toplam"] == 0 and bul(db, "mektubu", tur="duzyazi")["toplam"] == 1
    assert bul(db, "")["toplam"] == 0


def test_dize_sonu(db):
    r = bul(db, "", son="su")
    assert r["toplam"] == 2 and all(any(d["metin"].endswith("su") for d in x["dizeler"]) for x in r["satirlar"])
    assert bul(db, "günbed", son="su")["toplam"] == 1
    assert bul(db, "", son="usanmaz mı")["toplam"] == 1


def test_anlamca_arama_eski_kelimeleri_bilir(db):
    r = bul(db, "sevgilinin saçı", kip="anlam")
    assert r["yol"] == "anlam" and "zülfü" in " ".join(d["metin"] for d in r["satirlar"][0]["dizeler"]), r
    assert r["satirlar"][0]["dizeler"][1]["vurgu"], "karşılık kelimeler vurgulanmalı"
    kelimeler = [e["kelime"] for e in derlem.es_anlamlilar(db, "sevgili")]
    assert "yâr" in kelimeler and "cânân" in kelimeler, kelimeler


def test_arama_guvenli(db):
    for soz in ('"', "''", "-", "*", "%", "a' OR 1=1 --", "()", "NEAR(", "ﷲ", "x" * 5000, "gül " * 300, "\x00"):
        r = bul(db, soz)
        assert isinstance(r["satirlar"], list), soz
    assert bul(db, "gül", sayfa=-3)["sayfa"] == -3 and bul(db, "gül", sayfa=999)["satirlar"] == []


def test_beyit_ayrintisi(db):
    bid = bul(db, "gül dalında bülbül")["satirlar"][0]["id"]
    b = derlem.beyit(db, bid)
    assert b["mazmunlar"][0]["ad"] == "Gül ile bülbül", b["mazmunlar"]
    assert derlem.beyit(db, 10 ** 9) is None
    b = derlem.beyit(db, bul(db, "saltanat didükleri")["satirlar"][0]["id"])
    assert b["once"][-1].startswith("Olmaya devlet cihânda") and b["sonra"] == [], b


def test_kelime_aciklamalari(db):
    k = {x["yazilan"]: x for x in cozumleme.cozumle(db, "Halk içinde bir nesne yok devlet gibi / Olmaya devlet cihânda bir nefes sıhhat gibi")["kelimeler"]}
    assert "gibi Olmaya" not in k and k["gibi"]["bicim"] == "gibi", k.keys()  # kalıp dize sonunu aşmaz
    assert k["Olmaya"]["bicim"] == "olmak" and k["cihânda"]["bicim"] == "cihân"
    k = {x["yazilan"]: x for x in cozumleme.cozumle(db, "yâr usanmaz mı oglına virdüm gicesi")["kelimeler"]}
    assert k["yâr"]["anlam"].startswith("sevgili") and k["usanmaz"]["bicim"] == "usanmak"
    assert k["oglına"]["bicim"] == "oğul" and k["virdüm"]["bicim"] == "vermek" and k["gicesi"]["bicim"] == "gece", k
    assert not cozumleme.cozumle(db, "zxqwrt")["kelimeler"][0]["bulundu"]


def test_sik_kelime_ve_mazmun_listeleri():
    assert sik_kelime.fiil_koku("uyandı") == ("uyanmak", True) and sik_kelime.fiil_koku("kitap")[0] is None
    for ad, kumeler, aciklama in mazmun.MAZMUN:
        assert ad and aciklama.endswith(".") and all(kumeler) and all(k.lstrip("~").isascii() for x in kumeler for k in x), ad
    for bugun, eski in mazmun.KARSILIK.items():
        assert bugun == ascii_(bugun) and all(beyit_dizini.jetonlar(e) for e in eski), bugun
    m = lambda s, g="": [x["ad"] for x in mazmun.bul(s.split(), derlem._ekli_mi, g)]  # noqa: E731
    assert m("humayunda bir saban") == [] and m("gul acmis") == []
    assert "Lâle ve bağrı yanık âşık" in m("lalenun yuregine kim urdi dag", "Divan") and not m("lale acmis dag basinda", "Halk")


def test_vikikaynak_okuyucusu():
    v = vikikaynak
    assert [s for _, s in v.satirlar(v.temizle("{{eser bilgisi|yazar=x}}\n:Birinci dize burada\n:İkinci dize burada"))] == \
        ["Birinci dize burada", "İkinci dize burada"]
    assert [s for _, s in v.satirlar(v.temizle("{{orta|<poem>\nGül açtı bağda\nBülbül öttü dalda\n</poem>}}"))] == ["Gül açtı bağda", "Bülbül öttü dalda"]
    d = v.satirlar(v.temizle("Dize bir burada<br>\nDize iki burada"))
    assert len({k for k, _ in d}) == 1 and len(d) == 2, d
    assert v.numara_at([(0, "101 Gel ey gönül"), (0, "102 Git ey gönül"), (0, "103 Dur ey gönül"), (0, "104 Gör ey gönül")])[0][1] == "Gel ey gönül"
    assert v.numara_at([(0, "1. madde"), (0, "Bu bir yazıdır")])[0][1] == "1. madde"


def test_derlemde_edebi_metin_disi_satir_kalmaz():
    v = vikikaynak
    ham = "Derleyen: Muzaffer Sarısözen\nBuna er meydanı derler\nBunda söz olmaz ey canım\n\nGüneş, Mustafa (1994). Dîvânı. Malatya: İnönü Üniversitesi"
    assert [s for _, s in v.satirlar(ham)] == ["Buna er meydanı derler", "Bunda söz olmaz ey canım"]
    hayat = "XVI ncı asır Bektaşî şairlerindendir. " + "Hayatı hakkında tezkirelerde hiçbir bilgi yoktur. " * 4
    siir = "\n\nYeri göğü ins ü cinni yarattın\nSen ey mimar başı eyvancı mısın\nAyı günü çarhı burcu var ettin"
    assert len(v.satirlar(hayat + siir, True)) == 3 < len(v.satirlar(hayat + siir))
    # düzyazı eserin uzun cümlesi kalır: sayfanın çoğu dize değil
    assert len(v.satirlar("\n".join([hayat] * 5), True)) > 5
    assert v.TURKU_HIKAYESI.search("Drama Köprüsü Bre Hasan'ın öyküsü") and not v.TURKU_HIKAYESI.search("Forsa hikâyesi")


def test_yapay_zeka_yaniti_cozulur():
    assert beyit_yorum.coz('Tabii: {"gunumuz": "Halk  için", "aciklama": "x", "fazla": 1}') == {"gunumuz": "Halk için", "aciklama": "x"}
    for bozuk in (None, "", "yanıt yok", "{bozuk", '["liste"]', '{"aciklama": "gunumuz yok"}', '{"gunumuz": 5}'):
        assert beyit_yorum.coz(bozuk) is None, bozuk


if __name__ == "__main__":
    db = deneme_veritabani()
    for ad, f in list(globals().items()):
        if ad.startswith("test_"):
            f(db) if f.__code__.co_argcount else f()
            print("✓", ad)
    db.close()
    print("Tüm testler geçti.")
