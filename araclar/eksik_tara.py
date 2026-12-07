"""Bengü — Aşama 3: tanık derleminde (Vikikaynak metinleri) geçip sözlükte madde olmayan kelimeleri bulur.

Yalnız açık lisanslı / kamu malı metinler taranır (veritabanındaki `satir` tablosu). Telifli sözlükler taranmaz.
Çıktı bir İNCELEME listesidir; veritabanına hiçbir şey yazılmaz:
    python araclar/eksik_tara.py [veri/bengu.db] [--cikti aday.json] [--en-az 2]

Ayıklama sırası (her biri adayı listeden düşürür):
  1. Sözlükte madde ya da çekimli biçim olarak var (normal yazılışla).
  2. Kökü sözlükte var: kelimenin en az yarısı kadar uzun baş kısmı bir madde (gönüllerimizde → gönül).
  3. Eski yazımı sözlükte var: yüksek ünlüler (ı i u ü), d/t, b/p, c/ç, g/ğ farkları yok sayılarak (oldı = oldu,
     olub = olup, etdi = etti, ogul = oğul, degül = değil). Kök denetimi bu iskelet üzerinde de yapılır.
  4. Özel ad: metinlerde çoğunlukla büyük harfle başlıyor (Karacoğlan, Hüseyn).
Kalanlar: sıklık, geçtiği gelenekler (Divan / Tekke / Halk …) ve bir tanık satırıyla listelenir.
"""
import argparse
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.stdout.reconfigure(encoding="utf-8")

from cekirdek.normal import normal  # noqa: E402

KELIME = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")
_ISKELET = str.maketrans({"ı": "I", "i": "I", "u": "I", "ü": "I", "d": "T", "t": "T", "b": "P", "p": "P",
                          "c": "C", "ç": "C", "ğ": "G", "g": "G"})


def iskelet(n):
    """Eski ve yeni yazım farklarını yok sayan karşılaştırma biçimi (oldı → olTI, oldu → olTI)."""
    return n.translate(_ISKELET)


# Eylem kökünden sonra gelebilen ekler (eski yazımlarıyla): oluyor, tuttuğum, neyledi, deyenler, koptu, eyitdiler
_EYLEM_EKI = re.compile(r"(?:[ıiuü]?yor|m[ıiuü]yor|[dt][ıiuü]kç[ae]|[dt][ıiuü]|[ae]r[ae]k|[ae]bil|[ıiuüae]r|[ıiuü]?[pb]|[ae]n|"
                        r"m[ıiuü]ş|[ae]c[ae]k|[dt][ıiuü][gğk]|s[ıiuü]n|s[ae]|m[ae]z|m[ae]|[ıiuü]nc[ae]|[ıiuü]?ş|[ae]l[ıi]m|"
                        r"[ıiuü]n|[dt][ıiuü]l|[ae]s[ıi]|[ae]y)")


def _eylem_mi(n, kokler):
    """n bir eylem kökü + çekim eki mi (oluyor → ol-mak, tuttuğum → tut-mak)?"""
    for i in range(min(len(n) - 1, 12), 1, -1):
        if (n[:i] in kokler or iskelet(n[:i]) in kokler) and (
                _EYLEM_EKI.match(n, i) or (n[i - 1] in "aeıioöuü" and n.startswith("y", i) and _EYLEM_EKI.match(n, i + 1))):
            return True
        # -yor önünde daralan ünlü: eyliyor ← eyle-, titriyor ← titre-, söylüyor ← söyle-
        if n[i - 1] in "ıiuü" and n.startswith("yor", i) and any(n[:i - 1] + u in kokler for u in "ae"):
            return True
    return False


_YUMUSAK = {"ğ": "k", "b": "p", "d": "t", "c": "ç", "g": "k"}


def _koku_var(n, kume, oran=0.5):
    for i in range(len(n) - 1, 2, -1):
        if i < max(3, len(n) * oran):
            break
        bas = n[:i]
        if bas in kume or (bas[-1] in _YUMUSAK and bas[:-1] + _YUMUSAK[bas[-1]] in kume):  # yanağı ← yanak
            return True
    return False


def bilinen_kumeler(db):
    bilinen = {r[0] for r in db.execute("SELECT norm FROM kayit")} | {r[0] for r in db.execute("SELECT norm FROM cekim")}
    bilinen |= {b.replace(" ", "") for b in bilinen}
    kokler = {b[:-3] for b in bilinen if " " not in b and len(b) > 4 and b[-3:] in ("mak", "mek")}
    return bilinen, {iskelet(b) for b in bilinen}, kokler | {iskelet(k) for k in kokler}


def neden_bilinir(n, bilinen, iskeletler, kokler=frozenset()):
    """Kelime sözlükte bir yolla karşılanıyorsa yolun adı, karşılanmıyorsa None."""
    if n in bilinen:
        return "madde"
    if _koku_var(n, bilinen):
        return "kök"
    if _eylem_mi(n, kokler) or _eylem_mi(iskelet(n), kokler):
        return "eylem çekimi"
    i = iskelet(n)
    if i in iskeletler:
        return "eski yazım"
    if _koku_var(i, iskeletler, 0.6):
        return "eski yazım kökü"
    return None


def tara(db, en_az=2, en_kisa=4):
    bilinen, iskeletler, kokler = bilinen_kumeler(db)
    sayi, buyuk, gelenek, tanik = Counter(), Counter(), defaultdict(Counter), {}
    satirlar = db.execute("""SELECT s.id, s.metin, m.gelenek, m.eser, m.url, COALESCE(y.gorunen, y.ad)
                             FROM satir s JOIN metin m ON m.id=s.metin_id LEFT JOIN yazar y ON y.id=m.yazar_id
                             WHERE s.ceviri IS NULL""")
    for sid, metin, gel, eser, url, yazar in satirlar:
        for w in KELIME.findall(metin or ""):
            n = normal(w)
            if len(n) < en_kisa or n in bilinen:
                continue
            sayi[n] += 1
            buyuk[n] += w[:1].isupper()
            gelenek[n][gel or "?"] += 1
            tanik.setdefault(n, {"satir_id": sid, "metin": metin, "eser": eser, "yazar": yazar, "url": url, "yazilis": w})
    adaylar, yollar = [], Counter()
    for n, k in sayi.items():
        if k < en_az:
            continue
        yol = neden_bilinir(n, bilinen, iskeletler, kokler)
        if not yol and buyuk[n] > k / 2:
            yol = "özel ad"
        if yol:
            yollar[yol] += 1
            continue
        adaylar.append({"kelime": n, "yazilis": tanik[n]["yazilis"], "sayi": k, "gelenek": dict(gelenek[n].most_common()),
                        "tanik": tanik[n]})
    adaylar.sort(key=lambda a: (-a["sayi"], a["kelime"]))
    return {"taranan_tur": len(sayi), "ayiklanan": dict(yollar), "adaylar": adaylar}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("db", nargs="?", default=str(KOK / "veri" / "bengu.db"))
    ap.add_argument("--cikti", help="aday listesini JSON olarak yaz")
    ap.add_argument("--en-az", type=int, default=2, help="en az kaç kez geçenler (varsayılan 2)")
    a = ap.parse_args()
    db = sqlite3.connect(Path(a.db).resolve().as_uri() + "?mode=ro", uri=True)
    r = tara(db, a.en_az)
    print(f"Sözlükte doğrudan bulunmayan kelime türü : {r['taranan_tur']:,}")
    print(f"En az {a.en_az} kez geçip ayıklananlar   : {r['ayiklanan']}")
    print(f"İncelenecek aday                         : {len(r['adaylar']):,}")
    for x in r["adaylar"][:25]:
        print(f"  {x['sayi']:>4}  {x['yazilis']:<18} {next(iter(x['gelenek']))}: {x['tanik']['metin'][:70]}")
    if a.cikti:
        Path(a.cikti).write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
