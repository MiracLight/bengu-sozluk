"""Bengü Android — telefonsuz sınama: paket dosyalarından kurulum, erişim anahtarı, telefon arayüzü, anlam modeli.

Kullanım:  python android/testler/paket_testi.py          (önce android/araclar/hazirla.py; onnxruntime ve numpy gerekir)
           python android/testler/paket_testi.py --hizli  (paket dosyaları olmadan yapılabilenler)
"""
import json
import os
import sqlite3
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(KOK / "android" / "app" / "src" / "main" / "python"), str(KOK / "android" / "araclar")]
sys.stdout.reconfigure(encoding="utf-8")
ASSETS = KOK / "android" / "app" / "src" / "main" / "assets" / "bengu"
sonuc = []


def dene(ad, dogru):
    sonuc.append(bool(dogru))
    print("✓" if dogru else "✗", ad)


def hizli():
    import bengu_bolucu
    import hazirla
    dene("cihaz dili", hazirla.cihaz_dili("Bilgisayarınızda; ortak_bilgisayar: bu bilgisayarda, bilgisayarla bulundu; açmak için tıklayın")
         == "Cihazınızda; ortak_bilgisayar: bu cihazda, bilgisayarla bulundu; açmak için dokunun")
    dene("paketteki dosyalar depoda var", all((KOK / p).is_file() for p in hazirla.PAKET) and "ui/android.js" in hazirla.PAKET)
    kalan = [p for p in hazirla.PAKET if p.startswith("ui/") and p.endswith((".js", ".html"))
             and "%LOCALAPPDATA%" in (KOK / p).read_text(encoding="utf-8") and "telefon ?" not in (KOK / p).read_text(encoding="utf-8")]
    dene(f"telefonda Windows yolu anlatılmıyor {kalan}", not kalan)
    with tempfile.TemporaryDirectory() as g:
        d = sqlite3.connect(Path(g) / "p.db")
        d.executescript("CREATE TABLE parca (parca TEXT PRIMARY KEY, id INTEGER, puan REAL) WITHOUT ROWID; CREATE TABLE bilgi (en_uzun INTEGER, en_az REAL);"
                        "INSERT INTO bilgi VALUES (4, -9)")
        d.executemany("INSERT INTO parca VALUES (?, ?, ?)", [("▁", 5, -4), ("▁gü", 6, -3), ("l", 7, -3), ("g", 8, -6), ("ü", 9, -6), ("ül", 10, -4)])
        d.commit()
        d.close()
        b = bengu_bolucu.Bolucu(Path(g) / "p.db")
        dene("bölücü en iyi bölünüşü seçiyor", b.bol("gül") == [0, 6, 7, 2])
        dene("bölücü: bilinmeyen harfler tek parça, uzun metin kesiliyor", b.bol("xyz") == [0, 5, 3, 2] and len(b.bol("gül " * 200)) == 128)
        b._db.close()


class Paket:
    """Paket.kt'nin masaüstü karşılığı: assets klasöründen okur, model onnxruntime'ın Python sürümüyle çalışır."""

    def ac(self, ad):
        return os.open(ASSETS / ad, os.O_RDONLY), 0, (ASSETS / ad).stat().st_size

    def model(self, _):
        import numpy as np
        import onnxruntime as ort
        o = ort.InferenceSession(str(ASSETS / "model.onnx"))

        class M:
            def calistir(self, ids, maske, satir, boy):
                a, m = (np.frombuffer(x, dtype="<i8").reshape(satir, boy) for x in (ids, maske))
                return o.run(None, {"input_ids": a, "attention_mask": m, "token_type_ids": np.zeros_like(a)})[0].astype("<f4").tobytes()
        return M()


def tam():
    import bengu_android
    yuzde = []

    class Ilerleme:
        ilerle = staticmethod(yuzde.append)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as g:
        kok = Path(g) / "kok"
        (kok / "sozluk-eski.db").parent.mkdir()
        (kok / "sozluk-eski.db").write_bytes(b"eski")
        (kok / "sozluk-yarim.yeni").write_bytes(b"yarim")
        b = json.loads(bengu_android.baslat(Paket(), str(kok), g, Ilerleme, True))

        def al(yol, cerez=b["anahtar"], **p):
            i = urllib.request.Request(b["adres"] + yol + ("?" + urllib.parse.urlencode(p) if p else ""), headers={"Cookie": f"bengu={cerez}"} if cerez else {})
            with urllib.request.urlopen(i, timeout=60) as r:
                return r.read().decode()

        def yasak(*a):
            try:
                al(*a)
                return False
            except urllib.error.HTTPError as e:
                return e.code == 403
        dene("kurulum ilerlemesi bildirildi", yuzde[-1] == 100 and len(yuzde) > 20)
        dene("eski ve yarım dosyalar silindi", sorted(p.name.split("-")[0] for p in kok.iterdir()) == ["sozluk", "uygulama"])
        dene("anahtarsız ve yanlış anahtarlı istek reddediliyor", yasak("/", "") and yasak("/api/kullanici", "") and yasak("/api/kullanici", "x"))
        ana = al("/")
        dene("telefon arayüzü yükleniyor", 'data-android="1"' in ana and "android.css" in ana and ana.index("android.js") < ana.index("veri.js"))
        dene("arayüz cihaz dilinde", "cihazınızda" in al("/uygulama.js") and "ortak_bilgisayar" in al("/okul.js"))
        dene("güncelleme denetimi kapalı", json.loads(al("/api/guncelleme"))["durum"] == "kapali")
        durum = json.loads(al("/api/durum"))
        dene("anlam modeli açık", durum["anlamsal"] and durum["model"].endswith("e5-small"))
        dene("arama: gönüllerimizde → gönül", json.loads(al("/api/ara", q="gönüllerimizde"))["sonuclar"][0]["baslik"] == "gönül")
        r = json.loads(al("/api/rehber", q="kibir anlamına gelen kelimeler"))
        dene("Rehber anlamca buluyor: kibir → gurur", any(k["baslik"] == "gurur" for k in r["bolumler"][0]["veri"]))
        r = json.loads(al("/api/rehber", q="gurbeti anlatan halk ozanı"))
        dene("Rehber yazar buluyor", any(x["tip"] == "yazarlar" for x in r["bolumler"]))
        from cekirdek import rehber
        dene("yazar vektörleri pakette hazır (telefonda hesaplanmıyor)", len(rehber._yazar_vektor) == 1)
        gunler = json.loads(bengu_android.gunun_kelimeleri(5))
        dene("ana ekran aracı: beş günün kelimesi, ilki ana sayfadakiyle aynı", len(gunler) == 5 and
             next(iter(gunler.values()))["baslik"] == json.loads(al("/api/gunun"))["kelime"]["baslik"])
        dene("ikinci açılışta yeniden kurulmuyor", (lambda y: bengu_android.kur(Paket(), str(kok), type("I", (), {"ilerle": staticmethod(y.append)})) and not y)([]))


hizli()
if "--hizli" not in sys.argv:
    tam()
print(f"{sum(sonuc)}/{len(sonuc)} başarılı")
sys.stdout.flush()
os._exit(0 if all(sonuc) else 1)  # sunucu iş parçacıkları beklenmez
