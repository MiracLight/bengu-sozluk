"""Bengü — kurulan veritabanının doğruluk denetimi. Derlemenin sonunda kendiliğinden çalışır, elle de çalıştırılabilir:

    python araclar/dogruluk.py [veri/bengu.db]

Her kural daha önce gerçekten görülmüş bir kusura karşılık gelir ve sayısı sıfır olmalıdır; bir kaynak yenilenince ya da
yeni kaynak eklenince aynı kusur geri dönerse derleme durur ve hangi kayıtta olduğunu yazar. Denetim biçim ve tutarlılık
denetimidir: bir tanımın anlamca doğru olduğunu göstermez, uzman denetiminin yerine geçmez.
"""
import json
import re
import sqlite3
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(KOK), str(KOK / "araclar")]
from cekirdek.guven import YAPAY  # noqa: E402
from vikikaynak import METIN_DISI  # noqa: E402

DERLEME = KOK / "veri" / "derleme"
ISARET = re.compile(r"\{\{|\}\}|\[\[|\]\]|<(?:ref|br|sup|div|span)\b|&(?:nbsp|amp|quot|lt|gt|#\d+);|[\x00-\x08\x0b-\x1f\x80-\x9f\ufffd]")
HARF = re.compile(r"[^\W_]")
LATIN = re.compile(r"[A-Za-zÇĞİÖŞÜçğıöşüâîû]")
# Lügatlerin tarama artıkları: bölünmüş ek (yap arak), kitabın zeyl satırı (cefâ : 2) …), başka maddenin başlığı
LUGAT = re.compile(r"[a-zçğıöşü] (?:arak|erek|ıcı|ici|ması|mesi)\b(?! )|\w\s*:\s*\d\)|\s\d\)\s*$")


def kurallar(db):
    """(kural, kusurlu kayıtların listesi) çiftleri"""
    def sorgu(sql, *p):
        return [" | ".join(str(x) for x in r) for r in db.execute(sql, p)]

    yield "Açıklaması olmayan madde", sorgu("SELECT id, baslik, kaynak_id FROM kayit WHERE id NOT IN (SELECT kayit_id FROM anlam)")
    yield "Kaynağı tanımsız madde", sorgu("SELECT id, baslik, kaynak_id FROM kayit WHERE kaynak_id NOT IN (SELECT id FROM kaynak)")
    yield "Maddesi olmayan açıklama", sorgu("SELECT kayit_id, metin FROM anlam WHERE kayit_id NOT IN (SELECT id FROM kayit)")
    anlamlar = db.execute("SELECT k.id, k.baslik, k.kaynak_id, a.metin, a.etiket FROM anlam a JOIN kayit k ON k.id=a.kayit_id").fetchall()
    yield "Boş açıklama", [f"{i} | {b}" for i, b, _, m, _ in anlamlar if not HARF.search(m or "")]
    yield "Biçim kodu ya da bozuk karakter kalmış açıklama", [f"{i} | {b} | {m[:80]}" for i, b, _, m, _ in anlamlar if ISARET.search(m or "")]
    yield "Lügat açıklamasında tarama artığı", [f"{i} | {b} | {LUGAT.search(m).group()} | {m[:80]}" for i, b, k, m, _ in anlamlar
                                                if k in ("devellioglu-tanim", "kanar") and LUGAT.search(m or "")]
    yazilan = set()
    for dosya in ("bengu_aciklamalar.json", "turkce_aciklamalar.json", "deyim_terim.json", "ozgun_tanimlar.json"):
        if (DERLEME / dosya).exists():
            yazilan |= _metinler(json.loads((DERLEME / dosya).read_text(encoding="utf-8")))
    yield "Yapay zekâ yardımıyla yazıldığı belirtilmeyen açıklama", [
        f"{i} | {b} | {k} | {m[:80]}" for i, b, k, m, e in anlamlar if k in ("devellioglu", "vikisoz", "bengu-tanik", "bengu", "bengu-ozgun") and YAPAY not in (e or "") and m in yazilan]
    yield "Arap harfli yazılışta Latin harfi", [
        f"{i} | {b} | {o}" for i, b, o in db.execute("SELECT id, baslik, osmanli FROM kayit WHERE osmanli IS NOT NULL") if LATIN.search(o)]
    yield "Edebî metinde künye, kaynakça ya da internet adresi", [
        f"{s} | {m[:90]}" for s, m in db.execute("SELECT m.sayfa, s.metin FROM satir s JOIN metin m ON m.id=s.metin_id") if METIN_DISI.search(m)]


def _metinler(v):
    """JSON'daki uzun metinler (açıklamalar): dosya biçiminden bağımsız"""
    if isinstance(v, str):
        return {v} if " " in v else set()
    return set().union(*map(_metinler, v.values() if isinstance(v, dict) else v)) if isinstance(v, (dict, list)) and v else set()


def denetle(db, ornek=8):
    """Kusurlu kural sayısı. Her kuralın sonucunu yazar."""
    kusur = 0
    for ad, liste in kurallar(db):
        print(f"  {'✗' if liste else '✓'} {ad}: {len(liste)}")
        for s in liste[:ornek]:
            print(f"      {s}")
        kusur += bool(liste)
    return kusur


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    yol = Path(sys.argv[1]) if len(sys.argv) > 1 else KOK / "veri" / "bengu.db"
    sys.exit(1 if denetle(sqlite3.connect(f"file:{yol}?mode=ro", uri=True)) else 0)
