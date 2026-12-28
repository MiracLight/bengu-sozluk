"""Bengü — bir anlamın dayanağı: tanımı kim yazdı, başka hangi kaynak aynısını söylüyor?

Akademik ve okul kullanımında tanımın kime ait olduğu bilinmelidir. Yapay zekâ yardımıyla yazılan açıklama, başlığı
hangi kaynaktan gelirse gelsin o kaynağa mal edilmez. "Aynı anlam şurada da var" bilgisi derlemede kurulan `dayanak`
tablosundan (araclar/guven.py) gelir; metin karşılaştırmasıdır, uzman denetimi değildir.
"""
import sqlite3

YAPAY = "Bengü açıklaması"  # yapay zekâ yardımıyla yazılmış tanımın etiketi (araclar/aktar_ek.BENGU_ACIKLAMA)
BASILI = {"devellioglu-tanim", "kanar", "redhouse1890"}
METIN = {
    "yapay": "Açıklamayı Bengü, yapay zekâ yardımıyla yazdı; uzman denetiminden geçmedi.",
    "karma": "“Bengü açıklaması” etiketli anlam yapay zekâ yardımıyla yazıldı; uzman denetiminden geçmedi. Öbürleri bu kaynağındır.",
    "basili": "Basılı sözlükten bilgisayarla aktarıldı.",
    "derleme": "Bengü'nün kendi derlemesi; uzman denetiminden geçmedi.",
    "derlem": "Vikikaynak'taki eser bilgisinden hazırlandı.",
    "topluluk": "Gönüllülerin yazdığı açık kaynaktan alındı.",
}
_BULUNMA = {"Redhouse 1880": "Redhouse'ta (1880)", "Redhouse 1890": "Redhouse'ta (1890)", "Steingass": "Steingass'ta (1892)",
            "Youssouf": "Youssouf'ta (1890)", "Wiktionary": "Wiktionary'de", "Devellioğlu": "Devellioğlu'nda", "Kanar": "Kanar'da", "Vikisözlük": "Vikisözlük'te", "Vikipedi": "Vikipedi'de"}


def duzey(kaynak_id, etiketler):
    """etiketler: kaydın anlam etiketleri. Tanımın yazarı kaynağa değil, etikete göre belirlenir."""
    yapay = [YAPAY in (e or "") for e in etiketler]
    if yapay and all(yapay):
        return "yapay"
    if any(yapay):
        return "karma"
    if kaynak_id in BASILI:
        return "basili"
    return "derleme" if kaynak_id.startswith("bengu") else "derlem" if kaynak_id == "vikikaynak" else "topluluk"


def ekle(db, kayitlar):
    """Kayıtlara "guven" alanını ekler: {duzey, metin, ayni: [kaynak adı, …], ek}. Tanımı olmayan kayda eklenmez."""
    for k in kayitlar:
        if not k["anlamlar"]:
            continue
        d = duzey(k["kaynak_id"], [a["etiket"] for a in k["anlamlar"]])
        try:
            ayni = [r[0] for r in db.execute("SELECT kaynak FROM dayanak WHERE kayit_id=? ORDER BY kaynak", (k["id"],))]
        except sqlite3.OperationalError:  # tablosu olmayan eski veritabanı
            ayni = []
        yerler = [_BULUNMA.get(a, a) for a in ayni]
        ek = ""
        if yerler:
            liste = " ve ".join(filter(None, [", ".join(yerler[:-1]), yerler[-1]]))
            da = "de" if ayni[-1] in ("Vikisözlük", "Vikipedi", "Wiktionary") else "da"
            ek = f"{'Aynı anlam' if len(k['anlamlar']) == 1 else 'Anlamlardan en az biri'} {liste} {da} var."
        k["guven"] = {"duzey": d, "metin": METIN[d], "ayni": ayni, "ek": ek}
    return kayitlar
