"""Bengü — Rehber araştırması (cekirdek/arastirma.py) için birim testleri.

Ağ, veritabanı ya da yapay zekâ servisi gerektirmez: çevrimiçi kaynaklar ve model yanıtı taklit edilir.
Çalıştırma:  python testler/arastirma_testi.py
"""
import json
import os
import sqlite3
import sys
import tempfile
import urllib.parse
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.stdout.reconfigure(encoding="utf-8")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()  # önbellek ve ayarlar geçici klasörde

from cekirdek import arastirma, web, yapay  # noqa: E402

yapay.AYAR_DOSYA = Path(os.environ["LOCALAPPDATA"]) / "Bengu" / "ayarlar.json"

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
    arastirma.cevrimici_kaynaklar = lambda k, h: []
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
    arastirma.cevrimici_kaynaklar = lambda k, h: []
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
    arastirma.yerel_kaynaklar = lambda db, k: []
    arastirma.cevrimici_kaynaklar = lambda k, h: [dict(KAYNAKLAR[0])]  # tek sözlük kaydı: yetersiz
    web.ara = lambda a, q, n=6: (cagri.append(q), [{"baslik": "Blog", "url": "https://ornek.com", "alan": "ornek.com",
                                                    "metin": "darbımesel: atalar sözü, mesel"}])[1]
    eski_oku, eski_sayfa = yapay.oku, arastirma.sayfa_oku
    arastirma.sayfa_oku = lambda u: ""
    yapay.oku = lambda: {**yapay.VARSAYILAN, "cevrimici": True, "web_saglayici": "brave", "web_anahtar": "x"}
    yapay.hazir = lambda: True
    yanit = {"anlamlar": [{"metin": "atalar sözü", "kaynak": [2]}, {"metin": "atasözü", "kaynak": [1, 2]}], "gecis": []}
    yapay.sohbet = lambda s, i, azami=0, ozen="low": {"metin": json.dumps(yanit), "saglayici": "Deneme", "model": "m"}
    try:
        r = arastirma.arastir(_db(), "darbımesel", yenile=True)
    finally:
        yapay.oku, arastirma.sayfa_oku = eski_oku, eski_sayfa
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
        if "action=parse" in url:
            return {"parse": {"wikitext": VIKISOZ_METIN}}
        if "wikiquote" in url:
            return {"query": {"search": [{"title": "Necip Fazıl Kısakürek",
                                          "snippet": "<span class=\"searchmatch\">Kaldırımlar</span>, çilekeş yalnızların annesi;"}]}}
        return {"query": {"search": []}}
    return getir


def test_dize_arastir_kaynak_ve_siir_adi():
    cagri, model = [], []
    eski = (arastirma._getir, yapay.oku, yapay.hazir, yapay.sohbet)
    arastirma._getir = _sahte_getir(cagri)
    yapay.oku = lambda: {**yapay.VARSAYILAN, "cevrimici": True}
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
    yapay.oku = lambda: {**yapay.VARSAYILAN, "cevrimici": True}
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
    yapay.oku = lambda: {**yapay.VARSAYILAN, "cevrimici": True}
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


def normal_(q):
    from cekirdek.normal import ascii_
    return ascii_(q).strip()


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
