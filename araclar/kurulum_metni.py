"""Bengü — kurulum ekranının ve Bengu.exe'nin bilgilerini derlenen sürümden yazar.

paket/*.sablon.txt içindeki {surum}, {madde} … yerlerini surum.py ve veri/bengu.db'deki gerçek değerlerle doldurur; böylece
kurulum ekranında eski sürümden kalma sayı olamaz. Çalıştırma (veritabanı kurulduktan sonra):  python araclar/kurulum_metni.py
"""
import sqlite3
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
import surum  # noqa: E402

def degerler(db):
    from cekirdek import arama
    i = arama.istatistik(db)  # uygulamanın ana sayfasındaki sayılarla aynı
    d = {"madde": i["kayit"], "baslik": i["baslik"], "deyim": i["deyim"] + i["atasozu"], "metin": i["eser"], "satir": i["satir"],
         "yazar": db.execute("SELECT count(*) FROM yazar").fetchone()[0], "sanat": len(arama.sanatlar(db))}
    d = {ad: f"{n:,}".replace(",", ".") for ad, n in d.items()}
    return {**d, "surum": surum.SURUM, "demet": "(" + ", ".join([*surum.SURUM.split("."), "0"]) + ")"}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    db = sqlite3.connect(f"file:{(KOK / 'veri' / 'bengu.db').as_posix()}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    d = degerler(db)
    for sablon in sorted((KOK / "paket").glob("*.sablon.txt")):
        with open(sablon, encoding="utf-8", newline="") as f:
            metin = f.read()
        for ad, deger in d.items():
            metin = metin.replace("{" + ad + "}", deger)
        if "{" in metin:
            sys.exit(f"{sablon.name}: doldurulamayan yer var: {metin[metin.index('{'):][:30]}")
        with open(sablon.with_name(sablon.name.replace(".sablon", "")), "w", encoding="utf-8", newline="") as f:
            f.write(metin)
    print("Kurulum metni: " + ", ".join(f"{k}={v}" for k, v in d.items()))


if __name__ == "__main__":
    main()
