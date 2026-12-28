"""Bengü — ebced hesabı, tarih düşürme ve hicrî / rûmî / milâdî takvim çevirisi.

Ebced: her Arap harfinin bir sayı değeri vardır; bir sözün harfleri toplanınca bir sayı çıkar. Osmanlı şairleri bir olayın
hicrî yılını veren mısralar yazarak "tarih düşürür". Türler: tam tarih (bütün harfler), mücevher / mu'cem (yalnız noktalı
harfler), mühmel (yalnız noktasız harfler).
"""
import re
import unicodedata

from .normal import arap_mi, arap_normal

DEGER = {
    "ا": 1, "ب": 2, "ج": 3, "د": 4, "ه": 5, "و": 6, "ز": 7, "ح": 8, "ط": 9, "ی": 10, "ک": 20, "ل": 30, "م": 40, "ن": 50,
    "س": 60, "ع": 70, "ف": 80, "ص": 90, "ق": 100, "ر": 200, "ش": 300, "ت": 400, "ث": 500, "خ": 600, "ذ": 700, "ض": 800,
    "ظ": 900, "غ": 1000,
    # Farsça ve Türkçe harfler, türedikleri harfin değerini alır
    "پ": 2, "چ": 3, "ژ": 7, "گ": 20, "ڭ": 20,
    "ة": 400,  # noktalarıyla yazılmış yuvarlak te: "beldetün tayyibe" (بلدة طيبة) = 857, İstanbul'un fetih yılı
}
AD = {
    "ا": "elif", "ب": "be", "ج": "cim", "د": "dal", "ه": "he", "و": "vav", "ز": "ze", "ح": "ha", "ط": "tı", "ی": "ye", "ک": "kef",
    "ل": "lâm", "م": "mim", "ن": "nun", "س": "sin", "ع": "ayın", "ف": "fe", "ص": "sad", "ق": "kaf", "ر": "rı", "ش": "şın",
    "ت": "te", "ث": "se", "خ": "hı", "ذ": "zel", "ض": "dad", "ظ": "zı", "غ": "gayın", "پ": "pe", "چ": "çim", "ژ": "je", "گ": "gef",
    "ڭ": "nef", "ة": "yuvarlak te",
}
NOKTALI = set("بجزشتثخذضظغفقنیپچژة")
NOKTALI_SONDA_DEGIL = "ی"  # kelime sonundaki ye Osmanlı yazısında noktasızdır


def _harfler(metin):
    """Hesaba katılan harfler: hareke, şedde, tatvil ve hemze sayılmaz."""
    metin = unicodedata.normalize("NFKC", metin or "").replace("ڭ", "\ue000").replace("ة", "\ue001")
    return arap_normal(metin).replace("\ue000", "ڭ").replace("\ue001", "ة")


def hesapla(metin):
    """{toplam, noktali, noktasiz, kelimeler: [{yazi, toplam, harfler: [{h, ad, deger, noktali}]}]}"""
    kelimeler, toplam, noktali = [], 0, 0
    for k in _harfler(metin).split():
        harfler = []
        harf = [c for c in k if c in DEGER]
        for i, c in enumerate(harf):
            nk = c in NOKTALI and not (c == NOKTALI_SONDA_DEGIL and i == len(harf) - 1)
            harfler.append({"h": c, "ad": AD[c], "deger": DEGER[c], "noktali": nk})
        if not harfler:
            continue
        t = sum(h["deger"] for h in harfler)
        toplam += t
        noktali += sum(h["deger"] for h in harfler if h["noktali"])
        kelimeler.append({"yazi": k, "toplam": t, "harfler": harfler})
    return {"toplam": toplam, "noktali": noktali, "noktasiz": toplam - noktali, "kelimeler": kelimeler}


# ---------- Takvimler ----------
# Hicrî: aritmetik (tabular) takvim, 30 yıllık döngüde 11 artık yıl; hilâle göre ilan edilen günle ±1 gün oynayabilir.
# Rûmî: malî takvim; 1917'ye kadar Jülyen günleri, yılbaşı 1 Mart, yıl farkı 584; 1 Mart 1917 – 1925 arası Miladî günlerle.
HICRI_AY = ["Muharrem", "Safer", "Rebîülevvel", "Rebîülâhir", "Cemâziyelevvel", "Cemâziyelâhir", "Receb", "Şâban", "Ramazan",
            "Şevval", "Zilkade", "Zilhicce"]
RUMI_AY = ["Kânûnisânî", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Teşrînievvel", "Teşrînisânî",
           "Kânûnievvel"]
MILADI_AY = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
GUN_AD = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
_HICRI_BAS = 1948439  # 1 Muharrem 1 (16 Temmuz 622 Jülyen), Jülyen gün sayısı − 1
_GREGORYEN_BAS = 2299161  # 15 Ekim 1582


def _jgs(y, a, g, jul=False):
    """Yıl, ay, gün → Jülyen gün sayısı."""
    x = (14 - a) // 12
    yy, m = y + 4800 - x, a + 12 * x - 3
    t = g + (153 * m + 2) // 5 + 365 * yy + yy // 4
    return t - 32083 if jul else t - yy // 100 + yy // 400 - 32045


def _tarih(j, jul=False):
    if jul:
        b, c = 0, j + 32082
    else:
        a = j + 32044
        b = (4 * a + 3) // 146097
        c = a - 146097 * b // 4
    d = (4 * c + 3) // 1461
    e = c - 1461 * d // 4
    m = (5 * e + 2) // 153
    return 100 * b + d - 4800 + m // 10, m + 3 - 12 * (m // 10), e - (153 * m + 2) // 5 + 1


def _miladi(j):
    """Tarihî milâdî gün: 15 Ekim 1582'den önce Jülyen takvimi kullanılır."""
    return _tarih(j, jul=j < _GREGORYEN_BAS)


def _hicriden(y, a, g):
    return g + (59 * (a - 1) + 1) // 2 + (y - 1) * 354 + (3 + 11 * y) // 30 + _HICRI_BAS


def _hicriye(j):
    y = (30 * (j - _HICRI_BAS - 1) + 10646) // 10631
    a = min(12, (2 * (j - _hicriden(y, 1, 1)) + 1) // 59 + 1)
    if a < 12 and j >= _hicriden(y, a + 1, 1):
        a += 1
    while j < _hicriden(y, a, 1):
        a -= 1
    return y, a, j - _hicriden(y, a, 1) + 1


_RUMI_BAS = _jgs(1840, 3, 13)      # 1 Mart 1256 = 13 Mart 1840
_RUMI_YENI = _jgs(1917, 3, 1)      # 1 Mart 1333: gün farkı kaldırıldı
_RUMI_SON = _jgs(1925, 12, 31)


def _rumiye(j):
    if not _RUMI_BAS <= j <= _RUMI_SON:
        return None
    if j < _RUMI_YENI:
        y, a, g = _tarih(j, jul=True)
        return (y - 584 if a >= 3 else y - 585), a, g
    y, a, g = _tarih(j)
    return (y - 584, a, g)  # 1333'ten sonra yılbaşı 1 Ocak (1334 Kânûnisânî'den beri)


def _rumiden(y, a, g):
    if y < 1333:
        return _jgs(y + 584 + (a < 3), a, g, jul=True)
    return _jgs(y + 584, a, g)


def _ozet(j):
    my, ma, mg = _miladi(j)
    hy, ha, hg = _hicriye(j)
    r = _rumiye(j)
    return {"miladi": {"yil": my, "ay": ma, "gun": mg, "yazi": f"{mg} {MILADI_AY[ma - 1]} {my}", "gun_adi": GUN_AD[j % 7],
                       "julyen": j < _GREGORYEN_BAS},
            "hicri": {"yil": hy, "ay": ha, "gun": hg, "yazi": f"{hg} {HICRI_AY[ha - 1]} {hy}"} if j > _HICRI_BAS else None,
            "rumi": {"yil": r[0], "ay": r[1], "gun": r[2], "yazi": f"{r[2]} {RUMI_AY[r[1] - 1]} {r[0]}"} if r else None}


def cevir(takvim, yil, ay=0, gun=0):
    """Tarihi üç takvimde verir. Ay ve gün verilmezse yılın karşılığı olan aralık: 1453 → Hicrî 856–857."""
    try:
        yil, ay, gun = int(yil), int(ay or 0), int(gun or 0)
    except (TypeError, ValueError):
        return {"hata": "Yıl sayı olmalı."}
    sinir = {"miladi": (622, 2200), "hicri": (1, 1650), "rumi": (1256, 1341)}
    if takvim not in sinir:
        return {"hata": "Bilinmeyen takvim."}
    alt, ust = sinir[takvim]
    ad = {"miladi": "Milâdî", "hicri": "Hicrî", "rumi": "Rûmî (malî)"}[takvim]
    if not alt <= yil <= ust:
        return {"hata": f"{ad} yıl {alt} ile {ust} arasında olmalı."}

    def gunu(a, g):
        if takvim == "hicri":
            return _hicriden(yil, a, g)
        if takvim == "rumi":
            return _rumiden(yil, a, g)
        return _jgs(yil, a, g, jul=(yil, a, g) < (1582, 10, 15))
    if ay and gun:
        if not 1 <= ay <= 12 or not 1 <= gun <= 31:
            return {"hata": "Ay 1–12, gün 1–31 arasında olmalı."}
        j = gunu(ay, gun)
        o = _ozet(j)
        x = o[takvim]
        if not x or (x["yil"], x["ay"], x["gun"]) != (yil, ay, gun):
            return {"hata": "Bu takvimde böyle bir gün yok."}
        return {"tam": True, **o}
    if takvim == "rumi":  # malî yıl 1 Mart'ta başlar (1334'ten sonra 1 Ocak'ta)
        ilk = _rumiden(yil, 3 if yil <= 1333 else 1, 1)
        son = (_rumiden(yil + 1, 3 if yil + 1 <= 1333 else 1, 1) if yil < 1341 else _jgs(1926, 1, 1)) - 1
    elif takvim == "hicri":
        ilk, son = _hicriden(yil, 1, 1), _hicriden(yil + 1, 1, 1) - 1
    else:
        ilk, son = gunu(1, 1), gunu(12, 31)
    return {"tam": False, "ilk": _ozet(max(ilk, _HICRI_BAS + 1)), "son": _ozet(son)}


def _yil_araligi(t):
    a, b = t["ilk"]["miladi"]["yil"], t["son"]["miladi"]["yil"]
    return str(a) if a == b else f"{a}–{b}"


# ---------- Tarih düşürme ve eş değerli kelimeler ----------
_dizin = {}


def unut():
    _dizin.clear()


def _ebced_dizini(db):
    """Sözlükteki Arap harfli yazılışların ebced değerleri: {değer: [(yazılış, kayıt kimliği)]}; veritabanı başına bir kez."""
    anahtar = db.execute("PRAGMA database_list").fetchone()[2] or id(db)
    if anahtar not in _dizin:
        d = {}
        for ar, kid in db.execute("SELECT DISTINCT ar_norm, kayit_id FROM osmanli_dizin"):
            t = sum(DEGER.get(c, 0) for c in ar)
            d.setdefault(t, []).append((ar, kid))
        _dizin[anahtar] = d
    return _dizin[anahtar]


def es_degerliler(db, toplam, haric="", n=24):
    """Aynı ebced değerini veren sözlük maddeleri (ad olarak bilinen, Türkçe açıklamalı olanlar önce)."""
    liste = _ebced_dizini(db).get(toplam, [])
    if not liste:
        return []
    kimlik = {kid: ar for ar, kid in liste[:900]}
    out, gorulen = [], {arap_normal(haric)}
    for r in db.execute(f"""SELECT k.id, k.baslik, k.osmanli, k.norm, (SELECT metin FROM anlam WHERE kayit_id=k.id ORDER BY sira LIMIT 1),
                               (SELECT count(*) FROM (SELECT 1 FROM satir_dizin WHERE norm=k.norm LIMIT 50))
                            FROM kayit k WHERE k.id IN ({','.join('?' * len(kimlik))}) AND k.tur!='özel ad' AND k.aciklama_dili='tr'""", list(kimlik)):
        ar = kimlik[r[0]]
        if ar in gorulen or arap_mi(r[1]) or not r[4]:
            continue
        gorulen.add(ar)
        out.append({"baslik": r[1], "osmanli": r[2], "anlam": r[4], "siklik": r[5]})
    out.sort(key=lambda x: -x["siklik"])
    return out[:n]


def ebced(db, metin):
    """Ebced sayfası: Latin harfliyse önce Osmanlı yazısına çevrilir; toplam hicrî yıl sayılırsa milâdî karşılığı verilir."""
    from . import osmanlica
    metin = (metin or "").strip()[:400]
    if not metin:
        return {"hata": "Bir kelime ya da mısra yazın."}
    ceviri = None
    if not arap_mi(metin):
        c = osmanlica.yaz(db, metin)
        ceviri = {"yazilan": metin, "osmanli": c["osmanli"], "tahmin": [k["yazilan"] for s in c["satirlar"] for k in s if k.get("yol") == "kural"]}
    yazi = ceviri["osmanli"] if ceviri else metin
    h = hesapla(yazi)
    if not h["kelimeler"]:
        return {"hata": "Metinde ebced değeri olan harf yok."}

    def yil(t):
        c = cevir("hicri", t) if 1 <= t <= 1500 else None
        return _yil_araligi(c) if c and "hata" not in c else None
    tarihler = [{"tur": ad, "toplam": t, "miladi": yil(t)} for ad, t in
                (("Tam tarih (bütün harfler)", h["toplam"]), ("Mücevher (yalnız noktalı harfler)", h["noktali"]),
                 ("Mühmel (yalnız noktasız harfler)", h["noktasiz"]))]
    return {"metin": metin, "yazi": re.sub(r"\s+", " ", yazi).strip(), "ceviri": ceviri, **h, "tarihler": tarihler,
            "esler": es_degerliler(db, h["toplam"], yazi) if len(h["kelimeler"]) <= 3 else []}
