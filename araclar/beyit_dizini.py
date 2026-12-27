"""Bengü — var olan veritabanında beyit dizinini yeniden kurar (aktar.py bunu zaten kendisi yapar).

Kullanım:  python araclar/beyit_dizini.py [veritabanı yolu]
"""
import sqlite3
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.stdout.reconfigure(encoding="utf-8")

from cekirdek import beyit_dizini  # noqa: E402

try:
    from cekirdek.siir import siir_vezni  # vezin çözümleyici (varsa)
except ImportError:
    siir_vezni = None


def kur(db):
    t = time.time()
    n = beyit_dizini.kur(db, siir_vezni)
    v = db.execute("SELECT count(*) FROM siir_vezni").fetchone()[0]
    print(f"  Beyit dizini: {n} beyit / parça, {v} şiirin vezni ({time.time() - t:.0f} sn)")


if __name__ == "__main__":
    yol = Path(sys.argv[1]) if len(sys.argv) > 1 else KOK / "veri" / "bengu.db"
    db = sqlite3.connect(yol)
    kur(db)
    db.commit()
    db.close()
