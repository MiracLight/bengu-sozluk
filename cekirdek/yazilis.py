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
from .normal import arap_normal, normal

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
    if len(k) >= 3 and not ikiz and all(c not in UNLU for c in son2):
        # Türkçede de bulunan son öbeklerde (vakt, kast) ünlü türemesi yalnız Arap harfli yazılışla ya da kökenle doğrulanırsa
        yol_adi = "ünlü türemesi" if son2 not in SON_OBEK else "ünlü türemesi (doğrulanmalı)"
        for unlu in dict.fromkeys([_dar(k[:-1]), "i"]):  # ahd → ahit, vakt → vakit: Arapça'dan gelenlerde uyum bozulur
            araya = k[:-1] + unlu + k[-1]
            ekle(_yumusat(araya), yol_adi)
            ekle(araya, yol_adi)
    return out


def _osmanlilar(db, norm):
    return {arap_normal(r[0]) for r in db.execute("SELECT DISTINCT osmanli FROM kayit WHERE norm=? AND osmanli IS NOT NULL",
                                                  (norm,)) if r[0]}


def bul(db, kelime, koken=None, en_cok=2):
    """Sözlükte Türkçe anlamı olan bugünkü yazılış(lar): [{baslik, koken, yol, anlamlar}] (en çok `en_cok` madde).

    Kanıt sırası: 1) iki maddenin Arap harfli yazılışı aynıysa (kalb قلب = kalp قلب) kesin kabul, farklıysa (kalb قلب ≠
    kalıp قالب) ret; 2) yazılış bilinmiyorsa kökene bakılır: Türkçe / Batı kökenli olarak işaretli madde yalnız Arapça'ya özgü
    yollarla (ikiz ünsüz, ünlü türemesi) alınır; yumuşamayla alınmaz (bed "kötü" → bet "yüz" rastlantısı)."""
    if kelime[:1].isupper():
        return []  # özel ad (Yezd ≠ yezit)
    kaynak_arap = _osmanlilar(db, normal(kelime))
    kesin, olasi = [], []
    for aday, yol in adaylar(kelime):
        satirlar = db.execute(
            """SELECT k.id, k.baslik, k.koken, k.dil, k.osmanli FROM kayit k
               WHERE k.norm=? AND k.aciklama_dili='tr' AND k.dil!='lhc' AND k.tur NOT IN ('özel ad','kısaltma')
                 AND k.kaynak_id NOT IN ('devellioglu') AND EXISTS(SELECT 1 FROM anlam WHERE kayit_id=k.id)
               ORDER BY (k.dil='tr') DESC, k.id LIMIT 4""", (aday,)).fetchall()
        aday_arap = _osmanlilar(db, aday)
        tam = [r for r in satirlar if r[1].casefold() == aday]
        satirlar = tam or satirlar  # düzeltme işaretli başka kelime (hâk "toprak") yalnız düz yazılışlı yoksa
        for kid, baslik, kk, dil, osm in satirlar:
            if kaynak_arap and aday_arap:
                if not (kaynak_arap & aday_arap):
                    continue
                hedef = kesin
            else:
                if yol.endswith("(doğrulanmalı)") and kk not in ("Ar", "Fa"):
                    continue
                if kk in ("T", "Bt") and yol == "yumuşama":  # ikiz ünsüz ve ünlü türemesi Türkçe kelimede olmaz
                    continue
                if koken in ("Ar", "Fa") and kk in ("Ar", "Fa") and kk != koken:
                    continue
                hedef = olasi
            anlamlar = [r[0] for r in db.execute("SELECT metin FROM anlam WHERE kayit_id=? ORDER BY sira LIMIT 3", (kid,))]
            hedef.append({"baslik": baslik, "koken": kk, "yol": yol.replace(" (doğrulanmalı)", ""), "anlamlar": anlamlar})
        if kesin:
            break  # Arap harfli yazılışla doğrulanan ilk yazılış yeter
    secilen = kesin or olasi
    if secilen:  # ilk tutan yazılışla yetin (garb → garp bulunduysa garıp'a bakma)
        secilen = [x for x in secilen if x["baslik"] == secilen[0]["baslik"]]
    return secilen[:en_cok]
