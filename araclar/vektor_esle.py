"""Bengü — veritabanı yeniden kurulunca anlamsal dizindeki kayıt numaralarını yeni veritabanına eşler.

aktar.py kayıtları baştan yazdığından kimlik numaraları kayabilir. Dizine giren metin değişmediyse (yalnız anlamı
olmayan başlıklar eklendiyse) modeli yeniden çalıştırmaya gerek yoktur: her kayıt (kaynak, başlık, ilk üç anlam)
ile eski ve yeni veritabanında eşlenir. Eşlenemeyen kayıt varsa betik bunu söyler; o zaman vektor.py çalıştırılmalıdır.

Kullanım:  python araclar/vektor_esle.py <eski_bengu.db> [e5-base|e5-small]
"""
import sqlite3
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.stdout.reconfigure(encoding="utf-8")

import numpy as np  # noqa: E402

from cekirdek import anlam  # noqa: E402

ANAHTAR_SQL = """SELECT k.id, k.kaynak_id, k.baslik,
       (SELECT group_concat(metin, '; ') FROM (SELECT metin FROM anlam WHERE kayit_id=k.id ORDER BY sira LIMIT 3))
FROM kayit k"""


def anahtarlar(db, ters=False):
    d = {}
    for kid, kaynak, baslik, metin in db.execute(ANAHTAR_SQL):
        a = (kaynak, baslik, metin)
        if ters:
            d.setdefault(a, kid)
        else:
            d[kid] = a
    return d


def main():
    eski_db = sqlite3.connect(sys.argv[1])
    if len(sys.argv) > 2:
        anlam.sec(sys.argv[2])
    yol = anlam._vektor_yolu(anlam.MODEL_ADI)
    v = dict(np.load(yol))
    eski = anahtarlar(eski_db)
    yeni = anahtarlar(sqlite3.connect(KOK / "veri" / "bengu.db"), ters=True)
    k_id = v["kayit_id"]
    yeni_id = np.array([yeni.get(eski.get(int(i)), -1) for i in k_id], dtype=np.int32)
    kayip = int((yeni_id < 0).sum())
    degisen = int((yeni_id != k_id).sum())
    print(f"{len(k_id)} kayıt vektörü: {degisen} numara değişti, {kayip} eşlenemedi")
    if kayip:
        print("Eşlenemeyen kayıtlar var: python araclar/vektor.py çalıştırın.")
        sys.exit(1)
    v["kayit_id"] = yeni_id
    np.savez(yol, **v)
    print("Yazıldı:", yol.name)


if __name__ == "__main__":
    main()
