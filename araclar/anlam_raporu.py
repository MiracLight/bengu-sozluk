"""Bengü — anlam boşluğu raporu: anlamı olmayan ve "ince" (yalnız kısa bir gönderme) maddeleri sayar.

Derlemeden sonra, sürüm notlarına önce / sonra sayılarını yazmak için çalıştırılır:
    python araclar/anlam_raporu.py [veri/bengu.db]
Gösterim anında çözülen göndermeleri (darbımesel → atasözü) ve yazılış eşlerini (darb-ı mesel) cekirdek/arama.py ile
aynı kurallarla sayar; veritabanını değiştirmez.
"""
import sqlite3
import sys
from collections import Counter
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.stdout.reconfigure(encoding="utf-8")

from cekirdek import arama  # noqa: E402


def rapor(yol):
    db = sqlite3.connect(Path(yol).resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    q = lambda s, *a: db.execute(s, a).fetchall()
    toplam = q("SELECT count(*) FROM kayit")[0][0]
    db.execute("CREATE TEMP TABLE dolu AS SELECT DISTINCT kayit_id FROM anlam")
    db.execute("CREATE INDEX temp.i_dolu ON dolu(kayit_id)")
    bos = q("SELECT k.id, k.norm, k.tur, k.kaynak_id FROM kayit k WHERE k.id NOT IN (SELECT kayit_id FROM dolu)")
    es_dolu = sum(1 for r in bos if any(e["anlamlar"] for e in arama.yazilis_esleri(db, r["norm"])))
    ince = q("""SELECT k.* FROM kayit k JOIN anlam a ON a.kayit_id=k.id WHERE k.aciklama_dili='tr'
                GROUP BY k.id HAVING count(*) <= 2 AND max(length(a.metin)) <= 40""")
    cozulen = 0
    for k in ince:
        d = dict(k)
        d["anlamlar"] = [dict(r) for r in db.execute("SELECT sira, metin FROM anlam WHERE kayit_id=? ORDER BY sira", (k["id"],))]
        if any(a.get("gonderme") for a in arama.gonderme_coz(db, d)["anlamlar"]):
            cozulen += 1
    print(f"Toplam madde                          : {toplam:,}")
    print(f"Anlamı olmayan                         : {len(bos):,}")
    print(f"  türe göre                            : {dict(Counter(r['tur'] for r in bos).most_common())}")
    print(f"  kaynağa göre                         : {dict(Counter(r['kaynak_id'] for r in bos).most_common())}")
    print(f"  başka yazılışlı eşinde anlam bulunan : {es_dolu:,}")
    print(f"İnce anlamlı (≤2 kısa anlam, Türkçe)   : {len(ince):,}")
    print(f"  gönderme ile anlamı gösterilen       : {cozulen:,}")


if __name__ == "__main__":
    rapor(sys.argv[1] if len(sys.argv) > 1 else KOK / "veri" / "bengu.db")
