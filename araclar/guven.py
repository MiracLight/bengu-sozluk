"""Bengü — bir kaydın anlamını başka hangi kaynaklar da veriyor?

`dayanak(kayit_id, kaynak)` tablosunu kurar: Devellioğlu, Kanar, Vikisözlük ve Vikipedi'deki aynı başlıklı tanımlar
karşılaştırılır, anlam taşıyan sözcüklerinin en az yarısı ortaksa ikinci kaynak yazılır. Bu bir metin karşılaştırmasıdır,
uzman denetimi değildir; arayüz de böyle söyler. Yapay zekâ yardımıyla yazılan açıklamalar başkasına dayanak sayılmaz.

Lügatler JSON'dan okunur: aktar_lugat, başka kaynağın tanımını yineleyen lügat maddelerini veritabanına almaz, oysa
burada aranan tam da o yinelemedir.
"""
import json
import re
from pathlib import Path

from cekirdek.guven import YAPAY
from cekirdek.normal import normal

DERLEME = Path(__file__).resolve().parent.parent / "veri" / "derleme"
LUGATLER = (("lugat_devellioglu.json", "Devellioğlu"), ("kanar.json", "Kanar"))
# Dayanak sayılan kaynaklar ve adları. İngilizce Vikisözlük'ün Türkçe metinlerini Bengü yazdığı için o sayılmaz
KAYNAK_ADI = {"devellioglu-tanim": "Devellioğlu", "kanar": "Kanar", "trwikt": "Vikisözlük", "vikipedi": "Vikipedi"}
# Tek başına anlamı belirlemeyen sözcüklerin kökleri: yalnız bunlarda buluşan iki tanım aynı sayılmaz
GENEL = {"kims", "sey", "seyl", "yapm", "yapa", "olma", "soyl", "isim", "adla", "adi", "turk", "cok", "buyu", "kucu", "yer",
         "yeri", "veri", "sahi", "bagl", "ilgi", "kend", "beli", "bulu", "diye", "daha", "kada", "sifa", "biri"}


def ortak(a, b):
    """İki tanımın kök kümeleri aynı anlamı mı söylüyor? Kısa olanın en az yarısı ortak, ortaklar genel sözcük değil."""
    kesisim = a & b
    return bool(kesisim - GENEL) and len(kesisim) >= 0.5 * min(len(a), len(b))


def kur(db, anlam_kokleri):
    def kokler(baslik, metin):
        # "kalem: kalem" gibi tanımda başlığın kendisi kanıt değildir
        return anlam_kokleri(metin) - anlam_kokleri(baslik)

    tanimlar = {}  # norm -> {kaynak adı: [kökler, …]}
    for dosya, ad in LUGATLER:
        yol = DERLEME / dosya
        for m in json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else ():
            liste = tanimlar.setdefault(normal(m["baslik"]), {}).setdefault(ad, [])
            liste += [kokler(m["baslik"], p) for a in m["anlamlar"] for p in re.split(r"\s*;\s*", a)]
    satirlar = db.execute("""SELECT k.id, k.norm, k.baslik, k.kaynak_id, k.tur, a.metin, a.etiket FROM kayit k JOIN anlam a ON a.kayit_id=k.id
                             WHERE k.aciklama_dili='tr' AND k.dil!='lhc' ORDER BY k.id, a.sira""").fetchall()
    for _, norm, baslik, kaynak, tur, metin, etiket in satirlar:
        if kaynak in ("trwikt", "vikipedi") and YAPAY not in (etiket or "") and tur != "özel ad":
            tanimlar.setdefault(norm, {}).setdefault(KAYNAK_ADI[kaynak], []).append(kokler(baslik, metin))
    bulunan = {}
    for kid, norm, baslik, kaynak, tur, metin, _ in satirlar:
        diger = tanimlar.get(norm)
        if not diger or tur == "özel ad":
            continue
        parcalar = [k for k in (kokler(baslik, p) for p in re.split(r"\s*;\s*", metin or "")) if k]
        for ad, liste in diger.items():
            if ad != KAYNAK_ADI.get(kaynak) and any(ortak(p, d) for p in parcalar for d in liste if d):
                bulunan.setdefault(kid, set()).add(ad)
    db.execute("DROP TABLE IF EXISTS dayanak")
    db.execute("CREATE TABLE dayanak (kayit_id INTEGER, kaynak TEXT, PRIMARY KEY (kayit_id, kaynak)) WITHOUT ROWID")
    db.executemany("INSERT INTO dayanak VALUES (?,?)", [(k, a) for k, adlar in bulunan.items() for a in sorted(adlar)])
    print(f"  Anlamı başka bir kaynakta da bulunan: {len(bulunan)} kayıt")
