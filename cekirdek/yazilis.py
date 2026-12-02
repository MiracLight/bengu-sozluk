"""Bengü — Osmanlıca çeviri yazısından bugünkü yazılışa köprü (garb → garp, kalb → kalp, ahd → ahit, hakk → hak).

Devellioğlu gibi lügatler kelimeyi Arap harfli aslına yakın yazar; Vikisözlük ise bugünkü yazılışı kullanır. Aynı
kelime iki yazılışla iki ayrı madde olunca eski yazılışlı madde "anlamsız" kalıyordu. Buradaki kurallar yalnız
düzenli ses değişmelerini uygular:
  * sondaki ötümlü ünsüz yumuşar: b→p, c→ç, d→t, g→k                    (garb → garp, kitâb → kitap)
  * sondaki ikiz ünsüz teke iner                                           (hakk → hak, hiss → his, redd → ret)
  * sondaki Türkçede bulunmayan ünsüz öbeğine dar ünlü girer               (ahd → ahit, sabr → sabır, hükm → hüküm)
  * düzeltme işareti, ayın / hemze kesmesi ve tire atılır                  (san'at → sanat, kâtib → katip)
Bir aday ancak sözlükte Türkçe anlamı olan, Türkçe ya da yabancı kökenli olmadığı bilinen bir madde ise kabul edilir
(bed "kötü" → bet "yüz" gibi rastlantıları önlemek için).
"""
from .normal import normal

UNLU = set("aeıioöuü")
YUMUSAMA = {"b": "p", "c": "ç", "d": "t", "g": "k"}
# Türkçede kelime sonunda bulunabilen ünsüz öbekleri (bunlara ünlü girmez): aks, kast, dost, şark, renk, kurt …
SON_OBEK = {"rt", "rk", "rp", "rs", "rç", "st", "şt", "ft", "ht", "kt", "nt", "nk", "nç", "ns", "lt", "lk", "lç", "ks",
            "ls", "rd", "nd", "rf", "lp", "mp", "nş", "rş", "rz", "rm", "rn", "rl"}


def _dar(kelime):
    """Son ünlüye göre dar ünlü (ı, i, u, ü)."""
    for c in reversed(kelime):
        if c in "aı":
            return "ı"
        if c in "ei":
            return "i"
        if c in "ou":
            return "u"
        if c in "öü":
            return "ü"
    return "i"


def _yumusat(k):
    return k[:-1] + YUMUSAMA[k[-1]] if k and k[-1] in YUMUSAMA else k


def adaylar(kelime):
    """Bugünkü yazılış adayları, en olasıdan başlayarak: [(aday, yol)]. Tamlamalar (boşluklu) için boş liste."""
    k = normal(kelime)
    if not k or " " in k or len(k) < 2:
        return []
    out = []

    def ekle(a, yol):
        if a and a != k and a not in (x for x, _ in out):
            out.append((a, yol))

    son2 = k[-2:]
    ikiz = len(k) >= 3 and k[-1] == k[-2] and k[-1] not in UNLU
    if ikiz:
        tek = k[:-1]
        ekle(_yumusat(tek), "ikiz ünsüz")
        ekle(tek, "ikiz ünsüz")
    ekle(_yumusat(k), "yumuşama")
    if len(k) >= 3 and not ikiz and all(c not in UNLU for c in son2) and son2 not in SON_OBEK:
        araya = k[:-1] + _dar(k[:-1]) + k[-1]
        ekle(_yumusat(araya), "ünlü türemesi")
        ekle(araya, "ünlü türemesi")
    return out


def bul(db, kelime, koken=None, en_cok=2):
    """Sözlükte Türkçe anlamı olan bugünkü yazılış(lar): [{baslik, koken, yol, anlamlar}] (en çok `en_cok` madde)."""
    out = []
    for aday, yol in adaylar(kelime):
        satirlar = db.execute(
            """SELECT k.id, k.baslik, k.koken, k.dil FROM kayit k
               WHERE k.norm=? AND k.aciklama_dili='tr' AND k.tur NOT IN ('özel ad','kısaltma')
                 AND k.kaynak_id != 'devellioglu' AND EXISTS(SELECT 1 FROM anlam WHERE kayit_id=k.id)
               ORDER BY (k.dil='tr') DESC, k.id LIMIT 4""", (aday,)).fetchall()
        for kid, baslik, kk, dil in satirlar:
            # Türkçe / Batı kökenli olduğu bilinen madde, ünlü türemesi gibi Arapça'ya özgü bir yol yoksa alınmaz
            if kk in ("T", "Bt") and yol != "ünlü türemesi":
                continue
            if koken in ("Ar", "Fa") and kk in ("Ar", "Fa") and kk != koken:
                continue
            anlamlar = [r[0] for r in db.execute("SELECT metin FROM anlam WHERE kayit_id=? ORDER BY sira LIMIT 3", (kid,))]
            out.append({"baslik": baslik, "koken": kk, "yol": yol, "anlamlar": anlamlar})
            if len(out) >= en_cok:
                return out
        if out:  # ilk tutan yazılışla yetin (garb → garp bulunduysa garıp'a bakma)
            return out
    return out
