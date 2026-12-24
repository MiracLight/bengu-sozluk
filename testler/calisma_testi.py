"""Bengü — çalışma araçları (Defterim, Alıştırma) ve yerel sunucunun güvenlik davranışı.

Küçük bir deneme veritabanı kurar; gerçek veritabanı ya da internet gerektirmez.
Çalıştırma:  python testler/calisma_testi.py
"""
import json
import random
import sqlite3
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "araclar"))

import aktar  # noqa: E402  (şema tek yerde dursun)
import sunucu  # noqa: E402
from cekirdek import arama, calisma  # noqa: E402
from cekirdek.normal import arap_normal, normal  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
_gecici = tempfile.TemporaryDirectory()
GECICI = Path(_gecici.name)

# (başlık, yazılış, anlam, kaynak, açıklama dili)
MADDELER = [
    ("kitap", "كتاب", "Ciltli veya ciltsiz olarak bir araya getirilmiş, basılı veya yazılı kâğıt yaprakların bütünü; betik.", "trwikt", "tr"),
    ("aşk", "عشق", "Aşırı sevgi, tutku.", "trwikt", "tr"),
    ("göz", "كوز", "Görme organı.", "trwikt", "tr"),
    ("hicran", "هجران", "ayrılık", "kanar", "tr"),
    ("nigâh", "نگاه", "bakış", "kanar", "tr"),
    ("sürur", "سرور", "sevinç", "kanar", "tr"),
    ("melal", "ملال", "sıkıntı, usanç", "kanar", "tr"),
    ("şafak", "شفق", "tan kızıllığı", "kanar", "tr"),
    ("garip", "غريب", "strange", "enwikt-ota", "en"),
    ("yalnız", None, "Tek başına.", "trwikt", "tr"),
]


def deneme_veritabani():
    yol = GECICI / "bengu.db"
    db = sqlite3.connect(yol)
    db.executescript(aktar.SEMA)
    db.executemany("INSERT INTO kaynak VALUES (?,?,?,?,?,?,?)", aktar.KAYNAKLAR)
    for i, (baslik, osmanli, anlam, kaynak, dil) in enumerate(MADDELER, 1):
        db.execute("INSERT INTO kayit (id, baslik, norm, ascii, dil, tur, osmanli, kaynak_id, aciklama_dili) "
                   "VALUES (?,?,?,?,'tr','kelime',?,?,?)", (i, baslik, normal(baslik), normal(baslik), osmanli, kaynak, dil))
        db.execute("INSERT INTO anlam VALUES (?,1,?,NULL)", (i, anlam))
    db.executescript(aktar.DIZINLER)
    db.commit()
    db.close()
    arama.VERITABANI = yol
    return arama.baglan()


def test_baslangic_listesi():
    veri = json.loads(calisma.BASLANGIC_DOSYA.read_text(encoding="utf-8"))
    assert len(veri) >= 150, len(veri)
    assert all(len(x) == 3 and all(isinstance(s, str) and s == s.strip() and s for s in x) for x in veri)
    basliklar = [normal(b) for b, _, _ in veri]
    assert len(set(basliklar)) == len(basliklar), "yinelenen madde başı"
    for baslik, osmanli, _ in veri:
        assert calisma._ARAP_YAZI.match(osmanli), (baslik, osmanli)


def test_ozet(db):
    o = {x["baslik"]: x for x in calisma.ozet(db, "kitap|hicran|yok böyle|garip|kitap| ")}
    assert list(o) == ["kitap", "hicran", "yok böyle", "garip"]  # yinelenen ve boş adlar atılır
    assert o["kitap"]["osmanli"] == "كتاب" and o["kitap"]["anlam"].startswith("Ciltli")
    assert o["yok böyle"]["yok"] is True
    assert o["garip"]["ingilizce"] is True
    assert len(calisma.ozet(db, "|".join(f"k{i}" for i in range(500)))) == 300


def _sorulari_denetle(sonuc, mod):
    alan = {"yazi": "baslik", "yazim": "osmanli", "anlam": "anlam"}[mod]
    for s in sonuc["sorular"]:
        assert len(s["secenekler"]) == 4 and len(set(s["secenekler"])) == 4, s
        assert 0 <= s["dogru"] < 4 and s["secenekler"][s["dogru"]] == s[alan], s


def test_alistirma(db):
    for mod in calisma.MODLAR:
        for seviye, adet in (("baslangic", 10), ("ileri", 5), ("defter", 3)):
            sonuc = calisma.alistirma(db, mod, seviye, 10, "kitap|aşk|göz|garip|yalnız", rng=random.Random(7))
            assert len(sonuc["sorular"]) == adet, (mod, seviye, len(sonuc["sorular"]))
            _sorulari_denetle(sonuc, mod)
    # İngilizce açıklamalı ve Arap harfli yazılışı olmayan maddeler defter alıştırmasına girmez
    assert calisma.alistirma(db, "yazi", "defter", 10, "garip|yalnız")["sorular"] == []
    # Geçersiz istek varsayılana döner
    sonuc = calisma.alistirma(db, "x", "y", "çok")
    assert (sonuc["mod"], sonuc["seviye"], len(sonuc["sorular"])) == ("yazi", "baslangic", 10)


def test_secenekler_ele_vermez(db):
    """Anlam sorusunda doğru yanıt biçimiyle (büyük harf, nokta, aşırı uzunluk) ayırt edilmesin."""
    for tohum in range(20):
        for s in calisma.alistirma(db, "anlam", "defter", 10, "kitap|aşk|göz", rng=random.Random(tohum))["sorular"]:
            for x in s["secenekler"]:
                assert x[0] == x[0].upper() and not x.endswith(".") and len(x) <= calisma._EN_UZUN_ANLAM + 1, x
    assert calisma._sik("ışık.") == "Işık" and calisma._sik("iz") == "İz"


def test_celdirici_ayni_yazilis():
    """Aynı yazılışlı iki kelime (şeker / şükür) birbirinin yanlış seçeneği olamaz."""
    havuz = calisma._baslangic()
    for s in havuz:
        for tohum in range(3):
            for x in calisma._celdiriciler(s, havuz, "baslik", random.Random(tohum)):
                assert arap_normal(x["osmanli"]) != arap_normal(s["osmanli"]), (s, x)


def _iste(adres, basliklar=None, govde=None):
    istek = urllib.request.Request(adres, data=govde, headers=basliklar or {})
    ac = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
    try:
        with ac(istek, timeout=20) as y:
            return y.status, y.headers, y.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


def test_sunucu():
    sunucu.KULLANICI_DOSYA = GECICI / "kullanici.json"
    s = sunucu.olustur(0)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    kok = f"http://127.0.0.1:{s.server_address[1]}"
    try:
        kod, bas, govde = _iste(kok + "/")
        assert kod == 200 and b"ek.js" in govde
        assert "script-src 'self'" in bas["Content-Security-Policy"] and bas["X-Content-Type-Options"] == "nosniff"
        for yol in ("/ek.js", "/ek.css"):
            assert _iste(kok + yol)[0] == 200, yol

        kod, _, govde = _iste(kok + "/api/alistirma?mod=yazi&n=4", {"Sec-Fetch-Site": "same-origin"})
        assert kod == 200 and len(json.loads(govde)["sorular"]) == 4
        kod, _, govde = _iste(kok + "/api/ozet?b=kitap%7Chicran")
        assert kod == 200 and [x["baslik"] for x in json.loads(govde)] == ["kitap", "hicran"]
        for site in ("cross-site", "same-site"):
            assert _iste(kok + "/api/alistirma", {"Sec-Fetch-Site": site})[0] == 403, site
        assert _iste(kok + "/api/ozet?b=kitap", {"Origin": "http://ornek.invalid"})[0] == 403

        veri = json.dumps({"bengu-notlar": "{}", "baska-anahtar": "x"}).encode()
        assert _iste(kok + "/api/kullanici", {"Content-Type": "application/json"}, veri)[0] == 200
        assert json.loads(_iste(kok + "/api/kullanici")[2]) == {"bengu-notlar": "{}"}
    finally:
        s.shutdown()
        s.server_close()


def test_arayuz_csp_uyumlu():
    """CSP satır içi betiği engeller: arayüzde onclick= / onsubmit= gibi öznitelik kalmasın."""
    import re
    for dosya in (KOK / "ui").glob("*"):
        if dosya.suffix in (".js", ".html"):
            bulunan = re.findall(r"<[a-z][^<>]*\son[a-z]+\s*=\s*[\"']", dosya.read_text(encoding="utf-8"))
            assert not bulunan, (dosya.name, bulunan)


if __name__ == "__main__":
    db = deneme_veritabani()
    for ad, f in list(globals().items()):
        if ad.startswith("test_"):
            f(db) if f.__code__.co_argcount else f()
            print("✓", ad)
    db.close()
    print("Tüm testler geçti.")
