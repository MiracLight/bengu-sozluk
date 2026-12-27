"""Bengü — Rehber araştırması (cekirdek/arastirma.py) için birim testleri.

Ağ, veritabanı ya da yapay zekâ servisi gerektirmez: çevrimiçi kaynaklar ve model yanıtı taklit edilir.
Çalıştırma:  python testler/arastirma_testi.py
"""
import json
import os
import sqlite3
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
from email.message import Message
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.stdout.reconfigure(encoding="utf-8")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()  # önbellek ve ayarlar geçici klasörde

from cekirdek import ag, arastirma, cevrimici, web, yapay  # noqa: E402

yapay.AYAR_DOSYA = Path(os.environ["LOCALAPPDATA"]) / "Bengu" / "ayarlar.json"


OKU = yapay.oku


def _ag_yok(*a, **k):
    raise AssertionError("Test gerçek ağa çıkmamalı")


GERCEK_AC, ag._ac = ag._ac, _ag_yok
arastirma.cikarim.cikar = lambda db, k: {"aciklamalar": [], "not": ""}

KAYNAKLAR = [
    {"ad": "Türkçe Vikisözlük", "lisans": "CC BY-SA 4.0", "url": "u1", "tur": "sözlük", "baslik": "darbımesel",
     "metin": "darbımesel: atasözü"},
    {"ad": "Vikisöz: Atasözleri", "lisans": "CC BY-SA 4.0", "url": "u2", "tur": "söz", "baslik": "Atasözleri",
     "metin": "Darbımesel gibi söylenir: Damlaya damlaya göl olur."},
    {"ad": "Bengü tanık derlemi (Vikikaynak)", "lisans": "Kamu malı", "url": "u3", "tur": "metin", "baslik": "Harnâme",
     "yazar": "Şeyhî", "metin": "Nesebündür mesel hatîblere"},
]


def _hazir():
    return arastirma.kaynaklari_hazirla([dict(k) for k in KAYNAKLAR], "darbımesel")


def test_kaynaklari_hazirla():
    k = arastirma.kaynaklari_hazirla([dict(x) for x in KAYNAKLAR] + [dict(KAYNAKLAR[0])], "darbımesel")
    assert [x["no"] for x in k] == [1, 2, 3]  # tekrar atılır, numaralar sıralı
    uzun = {"ad": "x", "lisans": "", "url": "", "tur": "ansiklopedi", "metin": "a " * 2000 + "darbımesel " + "b " * 2000}
    p = arastirma.kaynaklari_hazirla([uzun], "darbımesel")[0]["metin"]
    assert len(p) <= arastirma.PASAJ + 2 and "darbımesel" in p  # pasaj kelimenin çevresinden kesilir


def test_dogrula_kaynaksizi_ve_uydurmayi_atar():
    k = _hazir()
    ham = {"anlamlar": [{"metin": "atasözü, atalar sözü", "kaynak": [1]}, {"metin": "uydurma anlam", "kaynak": []},
                        {"metin": "olmayan kaynak", "kaynak": [9]}],
           "koken": {"metin": "Arapça darb ve mesel", "kaynak": "2"},
           "gecis": [{"tur": "atasözü", "metin": "Damlaya damlaya göl olur.", "kaynak": 2},
                     {"tur": "beyit", "metin": "Uydurulmuş bir mısra burada", "yazar": "Bâkî", "kaynak": 3},
                     {"tur": "mısra", "metin": "Nesebündür mesel hatîblere", "yazar": "Şeyhî", "kaynak": 3}],
           "not": ""}
    d = arastirma.dogrula(ham, k)
    assert [a["metin"] for a in d["anlamlar"]] == ["atasözü, atalar sözü"]
    assert d["koken"] == {"metin": "Arapça darb ve mesel", "kaynak": [2], "yalniz_web": False, "guven": "orta"}  # "2" gibi metin numarası da kabul
    assert [g["metin"] for g in d["gecis"]] == ["Damlaya damlaya göl olur.", "Nesebündür mesel hatîblere"]
    assert d["atilan"] == 3


def test_json_ayikla():
    assert arastirma._json_ayikla('<think>x</think>İşte:\n```json\n{"anlamlar": []}\n```') == {"anlamlar": []}
    assert arastirma._json_ayikla("Bilmiyorum") is None


def _db():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript("""CREATE TABLE kaynak (id TEXT PRIMARY KEY, ad, kisa, lisans, url, aciklama, sira);
        CREATE TABLE kayit (id INTEGER PRIMARY KEY, baslik, norm, ascii, dil, tur, soz_turu, koken, koken_ayrinti, osmanli,
                            ceviri, eski_yazi, kaynak_id, aciklama_dili);
        CREATE TABLE anlam (kayit_id, sira, metin, etiket); CREATE TABLE ornek (kayit_id, anlam_sira, metin, yazar);
        CREATE TABLE ilgili (kayit_id, baslik, tip); CREATE TABLE kayit_donem (kayit_id, donem); CREATE TABLE yazar (id, ad);""")
    return db


def test_arastir_akisi_ve_onbellek():
    cagri = []
    arastirma.yerel_kaynaklar = lambda db, k: [dict(x) for x in KAYNAKLAR]
    arastirma.kaynak_isleri = lambda k, mod="tam": {}
    yapay.hazir = lambda: True
    yanit = {"anlamlar": [{"metin": "atasözü", "kaynak": [1]}], "koken": None,
             "gecis": [{"tur": "atasözü", "metin": "Damlaya damlaya göl olur.", "kaynak": 2}], "not": ""}
    yapay.sohbet = lambda s, i, azami=0, ozen="low": (cagri.append(i), {"metin": json.dumps(yanit), "saglayici": "Deneme", "model": "m"})[1]
    r = arastirma.arastir(_db(), "darbımesel")
    assert r["sentez"]["anlamlar"][0]["metin"] == "atasözü" and r["sentez"]["gecis"]
    assert "[2] Vikisöz: Atasözleri" in cagri[0]  # model numaralı kaynakları görür
    r2 = arastirma.arastir(_db(), "Darbımesel")
    assert r2.get("onbellekten") and len(cagri) == 1  # ikinci soruda model çağrılmaz
    arastirma.arastir(_db(), "darbımesel", yenile=True)
    assert len(cagri) == 2


def test_yapay_zeka_yoksa_kaynaklar_gosterilir():
    arastirma.yerel_kaynaklar = lambda db, k: [dict(x) for x in KAYNAKLAR]
    arastirma.kaynak_isleri = lambda k, mod="tam": {}
    yapay.hazir = lambda: False
    r = arastirma.arastir(_db(), "mesel", yenile=True)
    assert r["sentez"] is None and r["yapay_hata"] and len(r["kaynaklar"]) == 3
    assert [g["metin"] for g in r["gecis_dogrudan"]] == ["Nesebündür mesel hatîblere"]


def test_web_telifli_sozlukleri_atar():
    web._brave = lambda a, q, n: [{"baslik": "TDK", "url": "https://sozluk.gov.tr/x", "metin": "telifli tanım"},
                                  {"baslik": "Blog", "url": "https://www.ornek.com/a", "metin": "<b>darbımesel</b> atasözü demektir"},
                                  {"baslik": "Boş", "url": "https://bos.com", "metin": ""}]
    r = web.ara({"web_saglayici": "brave", "web_anahtar": "x"}, "darbımesel")
    assert [(x["alan"], x["metin"]) for x in r] == [("ornek.com", "darbımesel atasözü demektir")]
    assert not web.hazir({"web_saglayici": "brave", "web_anahtar": ""}) and web.hazir({"web_saglayici": "searxng", "web_adres": "http://x"})


def test_web_yalniz_acik_kaynak_yetersizse_ve_isaretli():
    cagri = []
    eski_oku, eski_sayfa, eski_ara = yapay.oku, arastirma.sayfa_oku, web.ara
    arastirma.yerel_kaynaklar = lambda db, k: []
    arastirma.kaynak_isleri = lambda k, mod="tam": {"Türkçe Vikisözlük": lambda: [dict(KAYNAKLAR[0])]}  # tek sözlük kaydı: yetersiz
    web.ara = lambda a, q, n=6: (cagri.append(q), [{"baslik": "Blog", "url": "https://ornek.com", "alan": "ornek.com",
                                                    "metin": "darbımesel: atalar sözü, mesel"}])[1]
    arastirma.sayfa_oku = lambda u: ""
    yapay.oku = lambda: {**yapay.VARSAYILAN, "cevrimici": True, "web_saglayici": "brave", "web_anahtar": "x"}
    yapay.hazir = lambda: True
    yanit = {"anlamlar": [{"metin": "atalar sözü", "kaynak": [2]}, {"metin": "atasözü", "kaynak": [1, 2]}], "gecis": []}
    yapay.sohbet = lambda s, i, azami=0, ozen="low": {"metin": json.dumps(yanit), "saglayici": "Deneme", "model": "m"}
    try:
        r = arastirma.arastir(_db(), "darbımesel", yenile=True)
    finally:
        yapay.oku, arastirma.sayfa_oku, web.ara = eski_oku, eski_sayfa, eski_ara
    assert cagri and r["web"]["sonuc"] == 1 and r["kaynaklar"][-1]["tur"] == "web"
    assert [a["yalniz_web"] for a in r["sentez"]["anlamlar"]] == [True, False]


def test_web_ayarlari_anahtari_disari_vermez():
    o = yapay.yaz({"web_saglayici": "brave", "web_anahtar": "gizli"})
    assert o["web_saglayici"] == "brave" and o["web_anahtar_var"] and "gizli" not in json.dumps(o)
    assert yapay.yaz({"web_saglayici": "kotu"})["web_saglayici"] == ""
    assert not yapay.yaz({"web_anahtar_sil": True})["web_anahtar_var"]


VIKISOZ_METIN = """== Kaldırımlar ==
Sokakta yürüyorum, kimsecikler yok
* Kaldırımlar, çilekeş yalnızların annesi;
* Kaldırımlar, içimde yaşayan bir insan.
== Başka şiir ==
* Başka bir dize burada"""


def _sahte_getir(cagri):
    def getir(url):
        cagri.append(url)
        if "wikiquote" in url:  # arama sonucu ve sayfanın vikimetni aynı yanıtta
            return {"query": {"search": [{"title": "Necip Fazıl Kısakürek",
                                          "snippet": "<span class=\"searchmatch\">Kaldırımlar</span>, çilekeş yalnızların annesi;"}],
                              "pages": [{"title": "Necip Fazıl Kısakürek",
                                         "revisions": [{"slots": {"main": {"content": VIKISOZ_METIN}}}]}]}}
        return {"query": {"search": []}}
    return getir


def test_dize_arastir_kaynak_ve_siir_adi():
    cagri, model = [], []
    eski = (arastirma._getir, yapay.oku, yapay.hazir, yapay.sohbet)
    arastirma._getir = _sahte_getir(cagri)
    yapay.oku = lambda: {**yapay.VARSAYILAN, "web_saglayici": ""}
    yapay.hazir = lambda: True
    yanit = {"sair": {"metin": "Necip Fazıl Kısakürek", "kaynak": [1]}, "siir": {"metin": "Kaldırımlar", "kaynak": [1]},
             "eser": {"metin": "Çile", "kaynak": [1]},  # kaynakta geçmiyor: atılmalı
             "dizeler": [{"metin": "Kaldırımlar, çilekeş yalnızların annesi;", "kaynak": 1},
                         {"metin": "Uydurma bir dize burada yazıyor", "kaynak": 1}], "not": ""}
    yapay.sohbet = lambda s, i, azami=0, ozen="low": (model.append(i), {"metin": json.dumps(yanit), "saglayici": "Deneme", "model": "m"})[1]
    try:
        r = arastirma.dize_arastir(_db(), "Kaldırımlar, çilekeş yalnızların annesi;", "Necip Fazıl", yenile=True)
    finally:
        arastirma._getir, yapay.oku, yapay.hazir, yapay.sohbet = eski
    assert r["kaynaklar"][0]["ad"] == "Vikisöz: Necip Fazıl Kısakürek"
    assert r["kaynaklar"][0]["bolum"] == "Kaldırımlar"  # sayfa vikimetninden şiirin başlığı
    assert r["eslesme"] and r["eslesme"][0]["kapsama"] == 1.0
    s = r["sentez"]
    assert s["sair"]["metin"] == "Necip Fazıl Kısakürek" and s["siir"]["metin"] == "Kaldırımlar" and s["eser"] is None
    assert [d["metin"] for d in s["dizeler"]] == ["Kaldırımlar, çilekeş yalnızların annesi;"] and s["atilan"] == 2
    assert "Necip Fazıl" in model[0]  # kullanıcının ipucu modele gider
    assert any("srsearch=" in u and "Kald" in urllib.parse.unquote(u) for u in cagri)


def test_dize_arastir_yapay_zekasiz_eslesme_gosterir():
    eski = (arastirma._getir, yapay.oku, yapay.hazir)
    arastirma._getir = _sahte_getir([])
    yapay.oku = lambda: {**yapay.VARSAYILAN, "web_saglayici": ""}
    yapay.hazir = lambda: False
    try:
        r = arastirma.dize_arastir(_db(), "Kaldırımlar, çilekeş yalnızların annesi", yenile=True)
        r2 = arastirma.dize_arastir(_db(), "kaldırımlar çilekeş yalnızların annesi")
    finally:
        arastirma._getir, yapay.oku, yapay.hazir = eski
    assert r["sentez"] is None and r["eslesme"][0]["bolum"] == "Kaldırımlar"
    assert r2.get("onbellekten")  # noktalama / büyük harf farkı aynı önbellek kaydı


def test_pasaj_kelimeyi_aciklayan_yeri_secer():
    dolgu = "Bu sitede çerez kullanılır ve menü bağlantıları burada durur. " * 12
    metin = dolgu + "Mekteb kelimesi Arapça kökenlidir ve okul anlamına gelir. Eski dilde sıkça geçer. " + dolgu
    p = arastirma._pasaj(metin, "mekteb")
    assert "okul anlamına gelir" in p and len(p) <= arastirma.PASAJ + 2


def test_sayfa_metni_menuyu_atar():
    h = ("<html><nav>Ana sayfa Hakkımızda İletişim bağlantıları</nav><script>var x=1;</script>"
         "<article><h1>Mekteb ne demek</h1><p>Mekteb, Arapça kökenli bir kelime olup okul demektir.</p>"
         "<p>Bu satır da makalenin bir parçası olarak okunmalıdır, yeterince uzun bir paragraf.</p>" + "<p>ek paragraf metni burada duruyor</p>" * 30
         + "</article><footer>Telif hakkı her hakkı saklıdır</footer></html>")
    m = arastirma.sayfa_metni(h)
    assert "okul demektir" in m and "var x" not in m and "Telif hakkı" not in m and "Hakkımızda" not in m


def test_kaynak_siralama_ve_ilgisiz_arama_sonucu():
    k = arastirma.kaynaklari_hazirla([
        {"ad": "Web: blog", "tur": "web", "url": "w", "lisans": "", "arama": True, "metin": "mekteb okul demek"},
        {"ad": "Vikikaynak: x", "tur": "metin", "url": "v", "lisans": "", "arama": True, "metin": "hiç ilgisi olmayan bir sayfa"},
        {"ad": "Türkçe Vikisözlük", "tur": "sözlük", "url": "s", "lisans": "", "metin": "mekteb: okul"}], "mekteb")
    assert [x["ad"] for x in k] == ["Türkçe Vikisözlük", "Web: blog"]  # sözlük önce, kelimeyi geçirmeyen arama sonucu atılır


def test_guven_kaynaktan_hesaplanir():
    k = arastirma.kaynaklari_hazirla([
        {"ad": "Türkçe Vikisözlük", "tur": "sözlük", "url": "", "lisans": "", "metin": "mekteb: okul"},
        {"ad": "Web: a", "tur": "web", "url": "", "lisans": "", "metin": "mekteb mektep okul"}], "mekteb")
    d = arastirma.dogrula({"ozet": "Okul.", "anlamlar": [{"metin": "okul", "kaynak": [1, 2]}, {"metin": "Okul", "kaynak": [2]},
                                                       {"metin": "yazı yeri", "kaynak": [2]}], "celiski": ""}, k)
    assert [(a["metin"], a["guven"]) for a in d["anlamlar"]] == [("okul", "yüksek"), ("yazı yeri", "düşük")]  # tekrar atılır
    assert d["ozet"] == "Okul."


def test_web_oku_sayfayi_okur_ve_birlestirir():
    eski = (web.ara, arastirma.sayfa_oku)
    web.ara = lambda a, q, n=6: [{"baslik": "Mekteb", "url": "https://a.com/1", "alan": "a.com", "metin": "kısa parça mekteb"}]
    arastirma.sayfa_oku = lambda u: "Giriş yazısı burada. Mekteb kelimesi okul anlamına gelir ve Arapçadır. Son."
    try:
        r = arastirma.web_oku({"web_saglayici": "brave"}, ["q1", "q2"], "mekteb", [])
    finally:
        web.ara, arastirma.sayfa_oku = eski
    assert len(r) == 1 and r[0]["okundu"] and "okul anlamına gelir" in r[0]["metin"]


def test_dize_katalogla_sairi_bulur():
    eski = (arastirma._getir, yapay.oku, yapay.hazir, getattr(arastirma.arama, "katalog_bul", None))
    sorgular = []
    arastirma._getir = lambda u: (sorgular.append(urllib.parse.unquote(u)), {"query": {"search": []}})[1]
    yapay.oku = lambda: {**yapay.VARSAYILAN, "web_saglayici": ""}
    yapay.hazir = lambda: False
    arastirma.arama.katalog_bul = lambda db, q, n=6: ([{"ad": "Kaldırımlar", "yazar": "Necip Fazıl Kısakürek", "yil": 1928,
                                                       "kitap": "Çile", "tur": "şiir", "notu": None, "url": None,
                                                       "metin_id": None, "telifli": True, "puan": 100}]
                                                     if normal_(q) == "kaldirimlar" else [])
    try:
        r = arastirma.dize_arastir(_db(), "Kaldırımlar, çilekeş yalnızların annesi", yenile=True)
    finally:
        arastirma._getir, yapay.oku, yapay.hazir = eski[:3]
        if eski[3]:
            arastirma.arama.katalog_bul = eski[3]
        else:
            del arastirma.arama.katalog_bul
    assert r["katalog"][0]["yazar"] == "Necip Fazıl Kısakürek" and r["ipucu"] == "Necip Fazıl Kısakürek"
    assert r["kaynaklar"][0]["tur"] == "katalog"
    assert any("Kaldırımlar Necip Fazıl" in u for u in sorgular)  # şiir adı + şairle de aranır


# ---------------- Aynı anda sorma, akış, hız sınırı ----------------
def _kaynak(ad, metin, tur="sözlük"):
    return {"ad": ad, "lisans": "CC BY-SA 4.0", "url": "u", "tur": tur, "baslik": "mekteb", "metin": metin}


def _yavas(sure, sonuc):
    def islev():
        time.sleep(sure)
        if isinstance(sonuc, Exception):
            raise sonuc
        return sonuc
    return islev


class _Ortam:
    """Ayarları, kaynakları ve yapay zekâyı geçici olarak değiştirir."""

    def __init__(self, isler, ayar=None, **yz):
        self.isler, self.ayar, self.yz = isler, {**yapay.VARSAYILAN, "web_saglayici": "", **(ayar or {})}, yz

    def __enter__(self):
        self.eski = (arastirma.kaynak_isleri, arastirma.yerel_kaynaklar, yapay.oku, {k: getattr(yapay, k) for k in ["hazir", *self.yz]})
        arastirma.kaynak_isleri = lambda k, mod="tam": self.isler
        arastirma.yerel_kaynaklar = lambda db, k: []
        yapay.oku = lambda: self.ayar
        yapay.hazir = lambda: bool(self.yz)
        for k, v in self.yz.items():
            setattr(yapay, k, v)

    def __exit__(self, *a):
        arastirma.kaynak_isleri, arastirma.yerel_kaynaklar, yapay.oku, eski = self.eski
        for k, v in eski.items():
            setattr(yapay, k, v)


def test_kaynaklar_ayni_anda_ve_geldikce():
    isler = {"A": _yavas(0.5, [_kaynak("A", "mekteb: okul")]), "B": _yavas(0.1, [_kaynak("B", "mekteb: yazı yeri")]),
             "C": _yavas(0.3, urllib.error.URLError("yok"))}
    with _Ortam(isler):
        basla = time.monotonic()
        olaylar = [(round(time.monotonic() - basla, 2), o) for o in arastirma.akis(_db(), "mekteb", yenile=True) if o]
        toplam = time.monotonic() - basla
    turler = [o["t"] for _, o in olaylar]
    assert turler == ["yerel", "kaynak", "kaynak", "kaynak", "numarali", "bitti"], turler
    assert olaylar[0][1]["bekleyen"] == ["A", "B", "C"] and olaylar[0][0] < 0.09  # yerel bilgi ağı beklemez
    assert [o["ad"] for _, o in olaylar[1:4]] == ["B", "C", "A"]  # bitiş sırası
    assert olaylar[2][1]["hata"] == "ulasilamadi" and toplam < 0.8  # sırayla sorulsaydı 0,9 sn
    son = olaylar[-1][1]["sonuc"]
    assert [k["ad"] for k in son["kaynaklar"]] == ["A", "B"] and son["hatalar"] == ["C: URLError"]  # numaralar geliş sırasına bağlı değil


def test_kaynak_yaniti_saklanir_hata_saklanmaz():
    say = {"iyi": 0, "kotu": 0}

    def iyi():
        say["iyi"] += 1
        return [_kaynak("İyi", "kitabet: yazma işi")]

    def kotu():
        say["kotu"] += 1
        raise TimeoutError
    with _Ortam({"İyi": iyi, "Kötü": kotu}):
        for _ in range(2):
            r = arastirma.arastir(_db(), "kitabet")
    assert say == {"iyi": 1, "kotu": 2} and r["kaynaklar"][0]["ad"] == "İyi"


def test_sentez_yazildikca_ve_denetlenerek_gosterilir():
    parcalar = ['{"ozet":"Okul.","anlamlar":[{"metin":"okul","kay', 'nak":[1]}', ',{"metin":"uydurma","kaynak":[7]}',
                ',{"metin":"yazı yeri","kaynak":[2]}],', '"koken":null,"gecis":[],"celiski":"","not":""}']

    def akis_(sistem, istem, azami=0, ozen="low", haric=()):
        yield "servis", "Deneme", "m"
        for p in parcalar:
            yield "metin", p
    isler = {"A": lambda: [_kaynak("A", "mekteb: okul")], "B": lambda: [_kaynak("B", "mekteb: yazı yeri")]}
    with _Ortam(isler, sohbet_akis=akis_):
        olaylar = [o for o in arastirma.akis(_db(), "mekteb", yenile=True) if o]
    ara = [[a["metin"] for a in o["sentez"]["anlamlar"]] for o in olaylar if o["t"] == "sentez"]
    assert ["okul"] in ara and ara[-1] == ["okul", "yazı yeri"] and not any("uydurma" in x for x in ara)  # kaynaksız olan hiç görünmez
    son = olaylar[-1]["sonuc"]["sentez"]
    assert son["ozet"] == "Okul." and son["atilan"] == 1 and son["saglayici"] == "Deneme"


def test_kismi_json():
    k = arastirma._kismi_json('<think>{"anlamlar":[]}</think>{"ozet":"a \\"b\\"","anlamlar":[{"metin":"x","kaynak":[1]},{"metin":"y')
    assert k == {"ozet": 'a "b"', "anlamlar": [{"metin": "x", "kaynak": [1]}]}
    assert arastirma._kismi_json('{"gecis":[{"metin":"m","eser":"E","kaynak":1}],"koken":{"metin":"Ar.","kaynak":[1]}') == {
        "gecis": [{"metin": "m", "eser": "E", "kaynak": 1}], "koken": {"metin": "Ar.", "kaynak": [1]}}
    assert arastirma._kismi_json("") == {}


def test_okunamayan_yanitta_baska_servis_denenir():
    haricler = []

    def sohbet(s, i, azami=0, ozen="low", haric=()):
        haricler.append(haric)
        return {"metin": "Üzgünüm" if not haric else '{"anlamlar":[{"metin":"okul","kaynak":[1]}]}', "saglayici": f"S{len(haricler)}", "model": "m"}
    with _Ortam({"A": lambda: [_kaynak("A", "mekteb: okul")]}, sohbet=sohbet):
        r = arastirma.arastir(_db(), "mekteb", yenile=True)
    assert haricler == [(), ("S1",)] and r["sentez"]["saglayici"] == "S2"


def test_kaynaksiz_kelimede_uyarili_tahmin_ve_kisa_saklama():
    tahmin = lambda k, i="": {"metin": "- belki şu", "saglayici": "Deneme", "model": "m", "uyari": "kaynağa dayanmıyor"}  # noqa: E731
    with _Ortam({"A": lambda: []}, tahmin=tahmin):
        olaylar = [o for o in arastirma.akis(_db(), "zzbilinmez", yenile=True) if o]
        assert [o["t"] for o in olaylar][-2:] == ["tahmin", "bitti"]
        r = olaylar[-1]["sonuc"]
        assert r["tahmin"]["metin"] == "- belki şu" and r["sentez"] is None  # tahmin, kaynaklı özetin yerine geçmez
        assert arastirma.onbellek_oku("zzbilinmez")
        assert arastirma.arastir(_db(), "zzbilinmez2")["tahmin"] is None  # tek parça sonuç tahmin içermez
    eski = arastirma.time.time
    arastirma.time.time = lambda: eski() + 8 * 86400
    try:
        assert arastirma.onbellek_oku("zzbilinmez") is None  # bir hafta sonra kaynaklar yeniden denenir
    finally:
        arastirma.time.time = eski


def test_kapaliyken_aga_cikilmaz():
    def olmaz():
        raise AssertionError("sorulmamalıydı")
    with _Ortam({"A": olmaz}, tahmin=lambda *a: olmaz(), sohbet_akis=lambda *a: olmaz()):
        r = [o for o in arastirma.akis(_db(), "kapalikelime", baglanti=False) if o]
    assert [o["t"] for o in r] == ["yerel", "numarali", "bitti"] and r[0]["bekleyen"] == [] and not r[-1]["sonuc"]["hatalar"]
    with _Ortam({"A": olmaz}, ayar={"cevrimici": False}):
        assert arastirma.arastir(_db(), "kapalikelime")["kaynaklar"] == []


def test_cevrimdisi_yalniz_paketteki_redhouse():
    def olmaz():
        raise AssertionError("sorulmamalıydı")
    with _Ortam({"Vikisöz": olmaz, "Redhouse 1890": lambda: [_kaynak("Redhouse", "(OCR) mekteb, a school")]}):
        r = [o for o in arastirma.akis(_db(), "mektebyerel", baglanti=False) if o]
    assert r[0]["bekleyen"] == ["Redhouse 1890"] and not r[0]["agda"] and not r[-1]["sonuc"]["hatalar"]
    assert [k["ad"] for k in r[-1]["sonuc"]["kaynaklar"]] == ["Redhouse"]


def test_sunucu_olaylari_beklemeden_gonderir_ve_cikinca_durur():
    import http.client
    import sunucu
    kapandi = threading.Event()

    def uretec(p):
        try:
            yield {"t": "yerel", "kelime": p["q"]}
            time.sleep(0.3)
            yield {"t": "kaynak"}
            while True:  # sayfadan çıkılınca yazma hata verir, üreteç kapatılır
                time.sleep(0.02)
                yield None
        finally:
            kapandi.set()
    eski = dict(sunucu.AKISLAR)
    s = sunucu.olustur(0)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        sunucu.AKISLAR["/api/akis"] = uretec
        c = http.client.HTTPConnection("127.0.0.1", s.server_address[1], timeout=5)
        basla = time.monotonic()
        c.request("GET", "/api/akis?q=%C5%9F%C4%B1k")
        y = c.getresponse()
        ilk = json.loads(y.readline())
        assert ilk == {"t": "yerel", "kelime": "şık"} and time.monotonic() - basla < 0.25  # ikinci olay beklenmedi
        assert json.loads(y.readline()) == {"t": "kaynak"} and y.getheader("Connection") == "close"
        y.close()
        c.close()
        assert kapandi.wait(3), "sayfadan çıkıldığı halde araştırma sürüyor"
    finally:
        sunucu.AKISLAR.update(eski)
        s.shutdown()
        s.server_close()


def test_vikisozluk_yazilis_esleri_tek_istekte():
    cagri = []

    def getir(url, *a, **k):
        cagri.append(urllib.parse.unquote(url))
        return {"query": {"normalized": [], "redirects": [{"from": "garp", "to": "Garp"}], "pages": [
            {"title": "garb", "missing": True},
            {"title": "Garp", "revisions": [{"slots": {"main": {"content": "==Türkçe==\n# [[batı]]\n"}}}]}]}}
    eski, ag.getir_json = ag.getir_json, getir
    try:
        r = cevrimici.trwikt("garb")
    finally:
        ag.getir_json = eski
    assert len(cagri) == 1 and "garb|garp" in cagri[0]
    assert r[0]["anlamlar"] == [{"dil": "Türkçe", "anlam": "batı"}] and r[0]["bicim"] == "Garp"
    assert cevrimici.bicimler("şık") == ["şık"]  # Türkçe harfler başka bir kelimeye çevrilmez


def test_vikipedi_ve_vikiveri():
    eski = arastirma._getir

    def getir(url):
        if "wikidata" in url:
            return {"search": [{"id": "Q1", "label": "Zerzevan", "description": "Diyarbakır'da kale", "match": {"text": "Zerzevan"}},
                               {"id": "Q2", "label": "Zerzevan", "description": "Vikimedya anlam ayrımı sayfası", "match": {"text": "zerzevan"}},
                               {"id": "Q3", "label": "Zerzevan Kalesi", "description": "başka", "match": {"text": "Zerzevan Kalesi"}}]}
        return {"query": {"pages": [{"title": "Diyarbakır", "index": 1, "extract": "Bir il.", "fullurl": "d"},
                                    {"title": "Zerzevan Kalesi", "index": 2, "extract": "Bir kale.", "fullurl": "z"}]}}
    arastirma._getir = getir
    try:
        v, d = arastirma._vikipedi("zerzevan"), arastirma._vikiveri("zerzevan")
    finally:
        arastirma._getir = eski
    assert [(k["baslik"], k["url"]) for k in v] == [("Zerzevan Kalesi", "z")]
    assert [k["metin"] for k in d] == ["Zerzevan: Diyarbakır'da kale"]


def test_ucretsiz_web_kotasi_dolunca_yedege_gecer():
    cagri = []

    def getir(url, veri=None, basliklar=None, zaman=0):
        cagri.append((url, basliklar))
        if "tavily" in url:
            raise ag.Yogun("tavily")
        return {"success": True, "data": {"web": [{"url": "https://ornek.com/a", "title": "A", "description": "mekteb okul demek"}]}}
    eski, ag.getir_json = ag.getir_json, getir
    try:
        r = web.ara({"web_saglayici": "ucretsiz"}, "mekteb")
    finally:
        ag.getir_json = eski
    assert r[0]["alan"] == "ornek.com" and cagri[0][1] == {"X-Tavily-Access-Mode": "keyless"} and "firecrawl" in cagri[1][0]


def test_eski_ayarda_web_aramasi_acilir_secim_korunur():
    yapay.AYAR_DOSYA.parent.mkdir(parents=True, exist_ok=True)
    yapay.AYAR_DOSYA.write_text(json.dumps({"ayar_surumu": 2, "saglayici": "", "web_saglayici": ""}), encoding="utf-8")
    try:
        assert OKU()["web_saglayici"] == "ucretsiz" and OKU()["saglayici"] == ""
        yapay.yaz({"web_saglayici": "", "otomatik_arastir": False})
        assert OKU()["web_saglayici"] == "" and OKU()["otomatik_arastir"] is False  # yeni sürümde yapılan seçim ezilmez
    finally:
        yapay.AYAR_DOSYA.unlink()


def _sunucu(davranis):
    """Yerel sahte servis: davranis(yol, isleyici) yanıtı yazar. (adres, kapat)"""
    class I(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            davranis(self.path, self)
        do_GET = do_POST
    s = ThreadingHTTPServer(("127.0.0.1", 0), I)
    s.daemon_threads = True
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{s.server_address[1]}", s.shutdown


def _yaz_sse(h, parcalar, once=0.0, son=True):
    h.send_response(200)
    h.send_header("Content-Type", "text/event-stream")
    h.end_headers()
    time.sleep(once)
    for p in parcalar:
        h.wfile.write(b": bekleyin\n\ndata: " + json.dumps({"choices": [{"delta": {"content": p}}]}).encode() + b"\n\n")
        h.wfile.flush()
    if son:
        h.wfile.write(b"data: [DONE]\n\n")


def _gercek_ac(istek, zaman):
    return ag._acici().open(istek, timeout=zaman)


def _servislerle(davranis, islev):
    adres, kapat = _sunucu(davranis)
    eski = (yapay.UCRETSIZ, yapay.SABIR, ag._ac, yapay.oku, yapay.hazir)
    yapay.UCRETSIZ = [("Bir", adres + "/bir", "m1", None), ("İki", adres + "/iki", "m2", "Bearer x")]
    yapay.SABIR, ag._ac, yapay.oku, yapay.hazir = 0.4, _gercek_ac, lambda: dict(yapay.VARSAYILAN), lambda: True
    try:
        return islev()
    finally:
        yapay.UCRETSIZ, yapay.SABIR, ag._ac, yapay.oku, yapay.hazir = eski
        kapat()


def test_yavas_servis_bekletmez():
    def davranis(yol, h):
        _yaz_sse(h, ["geç"] if yol == "/bir" else ["<think>x</think>", "mer", "haba"], once=3 if yol == "/bir" else 0)
    basla = time.monotonic()
    y = _servislerle(davranis, lambda: yapay.sohbet("s", "i"))
    assert y == {"metin": "merhaba", "saglayici": "İki", "model": "m2"} and time.monotonic() - basla < 2


def test_hizli_servis_varken_ikincisi_cagrilmaz():
    cagri = []

    def davranis(yol, h):
        cagri.append(yol)
        _yaz_sse(h, ["ta", "mam"])
    assert _servislerle(davranis, lambda: yapay.sohbet("s", "i"))["metin"] == "tamam" and cagri == ["/bir"]


def test_reddeden_servisin_yerine_oteki_ve_akissiz_yanit():
    def davranis(yol, h):
        if yol == "/bir":
            h.send_response(500)
            h.end_headers()
            return
        h.send_response(200)  # akışı desteklemeyen servis: tek JSON
        h.send_header("Content-Type", "application/json")
        h.end_headers()
        h.wfile.write(json.dumps({"choices": [{"message": {"content": "tek parça"}}]}).encode())
    assert _servislerle(davranis, lambda: yapay.sohbet("s", "i"))["metin"] == "tek parça"
    assert _servislerle(lambda yol, h: (h.send_response(500), h.end_headers()), lambda: yapay.sohbet("s", "i"))["hata"]


def test_hiz_sinirinda_kisa_beklenir_uzunda_kaynak_dinlendirilir():
    cagri = []

    def acici(sureler):
        class A:
            def open(self, istek, timeout):
                cagri.append(istek.full_url)
                if sureler:
                    m = Message()
                    m["Retry-After"] = str(sureler.pop(0))
                    raise urllib.error.HTTPError(istek.full_url, 429, "çok istek", m, None)
                return "yanıt"
        return lambda: A()
    eski, eski_uyku = ag._acici, ag.time.sleep
    uyku = []
    istek = lambda: ag._istek("https://tr.wikipedia.org/w/api.php")  # noqa: E731
    try:
        ag.time.sleep = uyku.append
        ag._acici = acici([2])
        assert GERCEK_AC(istek(), 5) == "yanıt" and len(cagri) == 2 and 1 < uyku[0] <= 2
        ag._bekleme.clear()
        ag._acici = acici([60])
        for _ in range(2):  # ikinci denemede ağa hiç çıkılmaz; kardeş siteler de aynı sınırda sayılır
            try:
                GERCEK_AC(ag._istek("https://tr.wikiquote.org/x"), 5)
                raise AssertionError("Yogun bekleniyordu")
            except ag.Yogun:
                pass
        assert len(cagri) == 3
    finally:
        ag._acici, ag.time.sleep = eski, eski_uyku
        ag._bekleme.clear()


def normal_(q):
    from cekirdek.normal import ascii_
    return ascii_(q).strip()


def main():
    hata = 0
    for ad, islev in list(globals().items()):
        if ad.startswith("test_"):
            # bir testin taklitleri sonrakine sızmasın: modüller her testten sonra eski haline döner
            onceki = [(m, dict(vars(m))) for m in (ag, arastirma, cevrimici, web, yapay)]
            try:
                islev()
                print(f"✓ {ad}")
            except AssertionError as e:
                hata += 1
                print(f"✗ {ad}: {e}")
            finally:
                for m, d in onceki:
                    vars(m).update(d)
    return hata == 0


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
