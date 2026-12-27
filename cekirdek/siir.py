"""Bengü — şiir çözümleme: aruz ve hece vezni, kafiye, redif ve nazım biçimi.

Tamamı kurala dayanır; veritabanı, model ya da internet gerektirmez.

Aruz: Dize hecelere ayrılır, her hece için olası değerler (açık ".", kapalı "-", bir buçuk "-.") ve bunların bedeli
çıkarılır. Bedel, aruz kusurlarına karşılık gelir: imâle (kısa hecenin uzun okunması), zihaf (uzun hecenin kısa
okunması), uygulanmayan ulama ve med. Her kalıp için en az bedelli okuma dinamik programlamayla bulunur; şiirin bütün
dizeleri birlikte puanlanır ve en az bedelli kalıp seçilir. Bu yüzden tek dizede belirsiz kalan vezin, şiirde netleşir.
"""
import re
import unicodedata

from .normal import kucuk

UZUN = {"â": "a", "î": "i", "û": "u", "ā": "a", "ī": "i", "ū": "u", "ê": "e", "ô": "o", "ē": "e", "ō": "o"}
UNLU = set("aeıioöuü") | set(UZUN)
_KELIME = re.compile(r"[^\W\d_]+(?:['’‘ʼʾʿ`\-‐‑–][^\W\d_]+)*", re.UNICODE)
_IZAFET = {"i", "ı", "u", "ü", "yi", "yı", "yu", "yü"}
_BAGLAC = {"ü", "u", "vü", "vu"}

# ---------- Kalıplar ----------
TEFILE = {
    "fâilâtün": "-.--", "feilâtün": "..--", "fâilün": "-.-", "feilün": "..-", "fa'lün": "--", "fâilâtü": "-.-.",
    "mefâîlün": ".---", "mefâîlü": ".--.", "mefâilün": ".-.-", "feûlün": ".--", "feûl": ".-", "mef'ûlü": "--.",
    "mef'ûlün": "---", "müstef'ilün": "--.-", "müfteilün": "-..-", "mütefâilün": "..-.-", "fa'": "-",
}

# (ad, bahir, değişken ilk tef'ile, değişken son tef'ile)
_KALIPLAR = [
    ("mefâîlün mefâîlün mefâîlün mefâîlün", "Hezec"),
    ("mefâîlün mefâîlün feûlün", "Hezec"),
    ("mefâîlün mefâîlün", "Hezec"),
    ("mef'ûlü mefâîlü mefâîlü feûlün", "Hezec"),
    ("mef'ûlü mefâîlü feûlün", "Hezec"),
    ("mef'ûlü mefâilün feûlün", "Hezec"),
    ("mef'ûlü mefâîlün mef'ûlü mefâîlün", "Hezec"),
    ("mef'ûlü mefâîlün", "Hezec"),
    ("fâilâtün fâilâtün fâilâtün fâilâtün", "Remel"),
    ("fâilâtün fâilâtün fâilâtün fâilün", "Remel"),
    ("fâilâtün fâilâtün fâilün", "Remel"),
    ("fâilâtün fâilâtün", "Remel"),
    ("fâilâtün fâilün", "Remel"),
    ("feilâtün feilâtün feilâtün feilâtün", "Remel"),
    ("feilâtün feilâtün feilâtün feilün", "Remel"),
    ("feilâtün feilâtün feilün", "Remel"),
    ("feilâtün feilâtün", "Remel"),
    ("feilâtün feilün", "Remel"),
    ("mef'ûlü fâilâtü mefâîlü fâilün", "Muzâri"),
    ("mef'ûlü fâilâtün mef'ûlü fâilâtün", "Muzâri"),
    ("mefâilün feilâtün mefâilün feilün", "Müctes"),
    ("mefâilün feilâtün mefâilün feilâtün", "Müctes"),
    ("feilâtün mefâilün feilün", "Hafîf"),
    ("müstef'ilün müstef'ilün müstef'ilün müstef'ilün", "Recez"),
    ("müstef'ilün müstef'ilün", "Recez"),
    ("müfteilün mefâilün müfteilün mefâilün", "Recez"),
    ("mefâilün mefâilün mefâilün mefâilün", "Recez"),
    ("mefâilün mefâilün", "Recez"),
    ("müfteilün müfteilün fâilün", "Serî"),
    ("müfteilün fâilün müfteilün fâilün", "Münserih"),
    ("feûlün feûlün feûlün feûlün", "Mütekârib"),
    ("feûlün feûlün feûlün feûl", "Mütekârib"),
    ("fâilün fâilün fâilün fâilün", "Mütedârik"),
    ("mütefâilün mütefâilün mütefâilün mütefâilün", "Kâmil"),
    ("mütefâilün feûlün mütefâilün feûlün", "Kâmil"),
    ("mütefâilün feûlün", "Kâmil"),
]
# Rubâî: aynı rubâînin dizeleri bu kalıplardan herhangi biriyle yazılabilir
_RUBAI = ["mef'ûlü mefâilün mefâîlü feûl", "mef'ûlü mefâîlü mefâîlü feûl", "mef'ûlü mefâîlün mef'ûlü feûl",
          "mef'ûlü mefâilün mefâîlün fa'", "mef'ûlü mefâîlü mefâîlün fa'", "mef'ûlü mefâîlün mef'ûlün fa'",
          "mef'ûlün fâilün mefâîlü feûl", "mef'ûlün mef'ûlü mefâîlü feûl", "mef'ûlün mef'ûlün mef'ûlü feûl",
          "mef'ûlün fâilün mefâîlün fa'", "mef'ûlün mef'ûlü mefâîlün fa'", "mef'ûlün mef'ûlün mef'ûlün fa'"]


def _bicimler(ad):
    """Kalıbın açılımları: [(tef'ile adları, ek bedel)]. Feilâtün ile başlayan kalıpta ilk tef'ile fâilâtün, sondaki
    feilün ise fa'lün olabilir; bunlar kusur değil, kuraldır."""
    t = ad.split()
    out = [(t, 0.0)]
    if t[0] == "feilâtün":
        out.append((["fâilâtün"] + t[1:], 0.12))
    if t[-1] == "feilün" and len(t) > 1:
        out += [(x[:-1] + ["fa'lün"], b + 0.12) for x, b in list(out)]
    return out


class _Kalip:
    __slots__ = ("ad", "bahir", "bicimler", "rubai")

    def __init__(self, ad, bahir, rubai=None):
        self.ad, self.bahir, self.rubai = ad, bahir, bool(rubai)
        acik = [(r.split(), 0.0) for r in rubai] if rubai else _bicimler(ad)
        self.bicimler = [(t, "".join(TEFILE[x] for x in t), b) for t, b in acik]


# Ders kitaplarında en çok geçen, birbirinden kolay ayrılan kalıplar (Vezni Bul oyunu)
SIK_KALIPLAR = ["mefâîlün mefâîlün mefâîlün mefâîlün", "fâilâtün fâilâtün fâilâtün fâilün", "feilâtün feilâtün feilâtün feilün",
                "mefâîlün mefâîlün feûlün", "fâilâtün fâilâtün fâilün", "feilâtün mefâilün feilün", "mefâilün feilâtün mefâilün feilün",
                "mef'ûlü mefâîlü mefâîlü feûlün", "mef'ûlü fâilâtü mefâîlü fâilün", "mef'ûlü mefâilün feûlün"]
KALIPLAR = [_Kalip(a, b) for a, b in _KALIPLAR] + [_Kalip("rubâî kalıpları (ahreb ve ahrem)", "Hezec", _RUBAI)]

# ---------- Heceleme ----------
IMALE, IMALE_HAFIF, ZIHAF = 1.0, 0.35, 1.6
KAPALI_KISA = 3.0   # kapalı hecenin kısa okunması: aruzda yok, yalnız yazım yanlışlarına dayanıklılık için
# Hece başına ortalama bedel bunun altındaysa şiir aruzla yazılmış sayılır. Tanık derleminde ölçüldü: divan şiirlerinin
# %90'ı 0,25'in altında, hece vezniyle yazılmış halk şiirlerinin %90'ı 0,27'nin üstünde.
SON_ESIK = 0.24


def _harfler(s):
    return kucuk(unicodedata.normalize("NFC", s or ""))


def kelimeler(dize):
    return [m.group(0) for m in _KELIME.finditer(dize or "")]


def heceler(dize):
    """Dizenin heceleri: [{metin, unlu, uzun, son (kapanış ünsüzleri), kelime, bas, izafet, ulama}]."""
    out = []
    for ki, ham in enumerate(kelimeler(dize)):
        k = _harfler(ham)
        izafet_yeri = set()
        harf, konum = [], []  # yalnız harfler ve özgün metindeki yerleri
        for parca in re.finditer(r"[^\W\d_]+", k):
            if parca.start() and k[parca.start() - 1] in "-‐‑–" and parca.group(0) in _IZAFET:
                izafet_yeri.add(len(harf) + len(parca.group(0)) - 1)
            for i, c in enumerate(parca.group(0)):
                harf.append(c)
                konum.append(parca.start() + i)
        unluler = [i for i, c in enumerate(harf) if c in UNLU]
        if not unluler:
            if out:  # ünlüsüz parça (kısaltma, tek ünsüz): önceki heceye katılır
                out[-1]["metin"] += " " + ham
            continue
        bas = 0
        for n, u in enumerate(unluler):
            sonraki = unluler[n + 1] if n + 1 < len(unluler) else None
            bitis = len(harf) if sonraki is None else max(u + 1, sonraki - 1)
            out.append({"metin": ham[konum[bas]:konum[bitis - 1] + 1] if len(ham) == len(k) else "".join(harf[bas:bitis]),
                        "uzun": harf[u] in UZUN, "son": "".join(harf[u + 1:bitis]), "kelime": ki, "bas": n == 0,
                        "acilis": u > bas, "izafet": u in izafet_yeri or (k in _BAGLAC), "ulama": False})
            bas = bitis
    for a, b in zip(out, out[1:]):
        a["ulama"] = b["bas"] and not b["acilis"] and bool(a["son"])
    return out


def _secenekler(h, sonda):
    """Hecenin olası aruz değerleri: [(değer, bedel, ad)]."""
    if sonda:
        return [("-", 0.0, "")]  # dize sonundaki hece her zaman kapalı sayılır
    def deger(uzun, son):
        if not son:
            if uzun:
                return [("-", 0.0, ""), (".", ZIHAF, "zihaf")]
            return [(".", 0.0, ""), ("-", IMALE_HAFIF if h["izafet"] else IMALE, "imâle")]
        if uzun and len(son) == 1:
            return [("-", 0.0, ""), ("-.", 0.6, "med")] if son == "n" else [("-.", 0.0, "med"), ("-", 0.35, "")]
        if len(son) >= 2:
            return [("-.", 0.0, "med"), ("-", 0.35, "")]
        return [("-", 0.0, ""), ("-.", 1.3, "med"), (".", KAPALI_KISA, "?")]
    if not h["ulama"]:
        return deger(h["uzun"], h["son"])
    out = {}
    for d, b, ad in deger(h["uzun"], h["son"][:-1]):
        out[d] = (b, "ulama" if not ad else ad + " (ulamayla)")
    for d, b, ad in deger(h["uzun"], h["son"]):
        b += 0.12  # ulama yapılabilecek yerde yapılmaması
        if d not in out or b < out[d][0]:
            out[d] = (b, ad)
    return [(d, b, ad) for d, (b, ad) in out.items()]


def _okut(secenekler, desen):
    """Hecelerin desene en az bedelli yerleşimi: (bedel, [seçenek sırası]) ya da None (uymuyor)."""
    n, m = len(secenekler), len(desen)
    # durum: desende kaç yer dolduruldu → (bedel, önceki durum, seçenek)
    katman = {0: (0.0, None, None)}
    izler = []
    kalan = [0] * (n + 1)  # kalan hecelerin en çok kaplayabileceği yer
    for i in range(n - 1, -1, -1):
        kalan[i] = kalan[i + 1] + max(len(s[0]) for s in secenekler[i])
    for i, sec in enumerate(secenekler):
        yeni = {}
        for j, (b, _, _) in katman.items():
            for si, (d, bedel, _) in enumerate(sec):
                y = j + len(d)
                if y > m or m - y > kalan[i + 1] or m - y < n - i - 1 or not desen.startswith(d, j):
                    continue
                t = b + bedel
                if y not in yeni or t < yeni[y][0]:
                    yeni[y] = (t, j, si)
        if not yeni:
            return None
        izler.append(yeni)
        katman = yeni
    if m not in katman:
        return None
    yol, j = [], m
    for iz in reversed(izler):
        _, onceki, si = iz[j]
        yol.append(si)
        j = onceki
    return katman[m][0], yol[::-1]


def _dize_puani(secenekler, kalip):
    """(bedel, tef'ile adları, seçenek yolu); kalıba uymuyorsa None."""
    en_iyi = None
    for tefileler, desen, ek in kalip.bicimler:
        r = _okut(secenekler, desen)
        if r and (en_iyi is None or r[0] + ek < en_iyi[0]):
            en_iyi = (r[0] + ek, tefileler, r[1])
    return en_iyi


UYMAZ = 5.0  # kalıba hiç uymayan dizenin bedeli


def _hazirla(dizeler):
    out = []
    for d in dizeler:
        h = heceler(d)
        out.append((h, [_secenekler(x, i == len(h) - 1) for i, x in enumerate(h)]))
    return out


def _kalip_puanlari(hazir):
    """Bütün kalıpların şiir üzerindeki ortalama hece bedeli, en iyiden başlayarak: [(puan, uyan oranı, kalıp)]."""
    dolu = [(h, s) for h, s in hazir if len(h) >= 4]
    if not dolu:
        return []
    out = []
    for k in KALIPLAR:
        toplam = uyan = hece = 0
        for h, s in dolu:
            r = _dize_puani(s, k)
            toplam += min(r[0], UYMAZ) if r else UYMAZ
            uyan += r is not None and r[0] < UYMAZ
            hece += len(h)
        out.append((toplam / hece, uyan / len(dolu), k))
    out.sort(key=lambda x: x[0])
    return out


def _hece_olcusu(hazir):
    """(hece sayısı, o sayıdaki dizelerin oranı)."""
    say = {}
    for h, _ in hazir:
        if h:
            say[len(h)] = say.get(len(h), 0) + 1
    if not say:
        return None, 0.0
    n = max(say, key=lambda x: (say[x], x))
    return n, say[n] / sum(say.values())


_ORNEK_DIZE = 40  # uzun şiirlerde vezin ilk 40 dizeden belirlenir


def _vezin(hazir):
    """Şiirin vezni: (tur, ad, guven, kalıp, puanlar)."""
    ornek = [x for x in hazir if x[0]][:_ORNEK_DIZE]
    puanlar = _kalip_puanlari(ornek)
    hece, oran = _hece_olcusu(ornek)
    if puanlar:
        en, uyan, kalip = puanlar[0]
        ikinci = puanlar[1][0] if len(puanlar) > 1 else 1.0
        # Az dizede rastlantı payı yüksektir: eşik dize sayısıyla gevşer
        esik = SON_ESIK * (0.55 if len(ornek) == 1 else 0.8 if len(ornek) < 4 else 1.0)
        # Hece sayısı sabit değilse hece vezni olamaz; aruzda bir buçuk heceler sayıyı oynatır
        if oran < 0.7:
            esik *= 1.1
        if en <= esik and uyan >= 0.6:
            ayrim = min((ikinci - en) / 0.06, 1.0)
            guven = max(0.05, min(1.0, (1 - en / esik) * 0.7 + 0.45)) * (0.55 + 0.45 * ayrim) * min(1.0, 0.7 + len(ornek) * 0.05)
            return "aruz", kalip.ad, round(guven, 2), kalip, puanlar
    if hece and oran >= 0.6 and len(ornek) >= 2 and 4 <= hece <= 20:
        return "hece", f"{hece}'{_ek(hece)} hece", round(min(1.0, oran * min(1.0, 0.6 + len(ornek) * 0.07)), 2), None, puanlar
    return "serbest", "serbest ya da belirsiz", 0.0, None, puanlar


def _ek(n):
    """7'li, 8'li, 9'lu, 10'lu, 11'li … (sayının okunuşuna göre)."""
    birler = {1: "li", 2: "li", 3: "lü", 4: "lü", 5: "li", 6: "lı", 7: "li", 8: "li", 9: "lu"}
    return birler.get(n % 10) or {1: "lu", 2: "li"}.get(n // 10, "lı")


def siir_vezni(dizeler):
    """Şiirin bütün dizeleri birlikte puanlanır: {"tur": aruz | hece | serbest, "ad", "guven": 0-1}."""
    tur, ad, guven, _, _ = _vezin(_hazirla(dizeler[:_ORNEK_DIZE * 2]))
    return {"tur": tur, "ad": ad, "guven": guven}


# ---------- Hece vezninde durak ----------
_DURAK = {6: [(3, 3)], 7: [(4, 3), (3, 4)], 8: [(4, 4), (5, 3)], 10: [(5, 5)], 11: [(6, 5), (4, 4, 3)],
          12: [(6, 6), (4, 4, 4)], 13: [(7, 6)], 14: [(7, 7)], 15: [(8, 7)], 16: [(8, 8)]}


def _duraklar(hazir, hece):
    """Dizelerin çoğunda kelime sonuna denk gelen bölünme: "6+5" ya da None."""
    tam = [h for h, _ in hazir if len(h) == hece]
    en = None
    for bolum in _DURAK.get(hece, []):
        kesim, t = [], 0
        for b in bolum[:-1]:
            t += b
            kesim.append(t)
        oran = sum(all(h[k]["bas"] for k in kesim) for h in tam) / len(tam)
        if oran >= 0.7 and (en is None or oran > en[1] + 0.05):
            en = (bolum, oran)
    return {"bolum": "+".join(map(str, en[0])), "kesim": [sum(en[0][:i + 1]) for i in range(len(en[0]) - 1)],
            "oran": round(en[1], 2)} if en else None


# ---------- Kafiye ve redif ----------
# Kafiyeden sonra gelen, aynı görevdeki ekler redif sayılır. Ünlü uyumu ve ünsüz benzeşmesi eki değiştirse de
# (yol-dayım / hal-deyim, taş-tan / göz-den) ek aynıdır; bu yüzden ekler ana biçimle karşılaştırılır:
# A = a/e, I = ı/i/u/ü, D = d/t, C = c/ç, K = k/g/ğ
_ANA = str.maketrans({"a": "A", "e": "A", "ı": "I", "i": "I", "u": "I", "ü": "I", "d": "D", "t": "D", "c": "C", "ç": "C",
                      "k": "K", "g": "K", "ğ": "K"})
_CEKIM = """lArInDAn lArInDA lArInI lArInIn lArInA lArImIz lArIm lArIn lArI lArDAn lArDA lArA lArlA lAr ImIzDAn ImIzDA ImIzI ImIzA ImIz
InIzDAn InIzDA InIzI InIzA InIz InDAn InDA InI InIn InA IndA sInDAn sInDA sInI sInIn sInA ImDAn ImDA ImI ImIn ImA DAnDIr DADIr DAyIm
DAsIn DAyIz DIr yIm yIz sInIz sIn sIz IylA ylA lA DAn DA IyorIm IyorsIn IyorDI IyorlAr Iyor ACAKDIr ACAK ACAKIm ACAKIz mIşDIr mIşIm
mIş DIm DIn DIK DIlAr DI DIKCA ArIm ArsIn ArIz ArlAr IrIm IrsIn IrIz IrlAr mAzlAr mAzsIn mAz mAm mAyA mAyI mAK mAK mA mADAn mADI mADIm
sAm sAn sAK sA IrsA ArsA IncA IncA ArAK Ip sIDIr sI yA yI nIn nI nA InCA mIz nIz Im In I A m n""".split()
_YAPIM = "lIK lI sIz CI CA Ar Ir r An mAn".split()  # kelimenin kendisi sözlükteyse ayrılmaz: zam-an, bah-ar, ev-lat
_EK_REDIF = sorted(set(_CEKIM + _YAPIM), key=lambda e: (-len(e), e))
_FIIL_SON = ("mak", "mek")


def _sade(s):
    return "".join(UZUN.get(c, c) for c in _harfler(s) if c.isalpha())


def _ortak_son(kelimeler_):
    kisa = min(len(k) for k in kelimeler_)
    n = 0
    while n < kisa and len({k[-1 - n] for k in kelimeler_}) == 1:
        n += 1
    return kelimeler_[0][len(kelimeler_[0]) - n:] if n else ""


def _var(db, bicimler):
    return db.execute(f"SELECT 1 FROM kayit WHERE norm IN ({','.join('?' * len(bicimler))}) LIMIT 1", bicimler).fetchone() is not None


_IYELIK = ("I", "sI", "Im", "In", "lArI", "lAr")


def _govde_mi(db, g, derin=True):
    """Ek ayrıldığında kalan gövde sözlükte var mı? Fiil gövdesi mastarıyla (gid-er → gitmek), ekli gövde
    (saadeti-dir) iyelik ya da çoğul eki de ayrılarak aranır."""
    if len(g) < 2:
        return False
    yumusak = {"b": "p", "c": "ç", "d": "t", "ğ": "k"}.get(g[-1])
    bicimler = [g] + [g + f for f in _FIIL_SON] + ([g[:-1] + yumusak] + [g[:-1] + yumusak + f for f in _FIIL_SON] if yumusak else [])
    if _var(db, bicimler):
        return True
    ana = g.translate(_ANA)
    return derin and any(ana.endswith(e) and len(g) - len(e) >= 3 and _govde_mi(db, g[:-len(e)], False) for e in _IYELIK)


def _redif_eki(kelimeler_, db):
    """Bütün kelimelerin sonundaki ortak ek: harf sayısı (0: yok). Kökler arasında kafiye bırakan en uzun ek yeğlenir."""
    ana = [k.translate(_ANA) for k in kelimeler_]
    hepsi_madde = db is not None and all(_var(db, [k]) for k in kelimeler_)
    yedek = 0
    for e in _EK_REDIF:
        n = len(e)
        if not all(a.endswith(e) and len(a) - n >= 2 for a in ana) or (db is None and n < 3) or (hepsi_madde and e in _YAPIM):
            continue
        govde = [k[:-n] for k in kelimeler_]
        if db is not None:
            bulunan = sum(_govde_mi(db, g) for g in govde)
            # Uzun eklerde sözlükte olmayan birkaç kelimeye (özel ad, eski biçim) göz yumulur
            if bulunan < len(govde) and (n < 3 or bulunan < 0.6 * len(govde)):
                continue
        if _ortak_son(govde):
            return n
        yedek = yedek or n
    return 0 if _ortak_son(kelimeler_) else yedek


def _ses_sayisi(kafiye, ozgun):
    """Kafiyedeki ses sayısı; uzun ünlü iki ses sayılır."""
    son = "".join(c for c in _harfler(ozgun) if c.isalpha())
    return sum(2 if c in UZUN else 1 for c in (son[len(son) - len(kafiye):] if kafiye else ""))


def kafiye_coz(dizeler, db=None):
    """Aynı kafiyeyi paylaşan dizelerde redif ve kafiye: {redif, kafiye, tur, kelimeler} ya da None."""
    ks = [kelimeler(d) for d in dizeler]
    if len(ks) < 2 or any(not k for k in ks):
        return None
    if len({tuple(_sade(x) for x in k) for k in ks}) == 1:
        return {"redif": " ".join(ks[0]), "kafiye": "", "tur": "nakarat", "kelimeler": []}
    redif = []
    while all(len(k) > 1 for k in ks) and len({_sade(k[-1]) for k in ks}) == 1:
        redif.insert(0, ks[0][-1])
        ks = [k[:-1] for k in ks]
    tekil = {_sade(k[-1]): k[-1] for k in ks}  # yinelenen kafiye kelimesi bir kez sayılır
    kelime_ = list(tekil)
    if len(kelime_) < 2:
        return {"redif": " ".join([ks[0][-1]] + redif), "kafiye": "", "tur": "yalnız redif", "kelimeler": []}
    n = _redif_eki(kelime_, db)
    govdeler = [k[:-n] if n else k for k in kelime_]
    ek = kelime_[0][-n:] if n else ""
    kafiye = _ortak_son(govdeler)
    ses = max(_ses_sayisi(kafiye, "".join(c for c in _harfler(o) if c.isalpha())[:len(k)]) for o, k in zip(tekil.values(), govdeler))
    if not kafiye:
        tur = "yalnız redif" if redif or ek else "kafiye yok"
    elif len(kafiye) >= 3 and kafiye in govdeler:
        tur = "tunç kafiye"
    else:
        tur = "yarım kafiye" if ses == 1 else "tam kafiye" if ses == 2 else "zengin kafiye"
    return {"redif": " ".join((["-" + ek] if ek else []) + redif), "kafiye": kafiye, "tur": tur, "kelimeler": [k[-1] for k in ks]}


def _kafiye_gucu(a, b, db=None):
    """İki dizenin sonlarının benzerliği (0: kafiyesiz, 1: yalnız bir ünsüz, 2+: ses sayısı)."""
    ka, kb = kelimeler(a), kelimeler(b)
    ortak_kelime = 0
    while len(ka) > 1 and len(kb) > 1 and _sade(ka[-1]) == _sade(kb[-1]):
        ka, kb = ka[:-1], kb[:-1]
        ortak_kelime += 1
    if not ka or not kb:
        return 0
    x, y = _sade(ka[-1]), _sade(kb[-1])
    if x == y:
        return 4
    n = len(_ortak_son([x, y]))
    if ortak_kelime:
        return 3 + min(n, 3)
    if db is not None:
        e = _redif_eki([x, y], db)  # indir-di / soldur-du: ek uyumla değişse de redif aynı, kafiye "r"
        if e:
            k = len(_ortak_son([x[:-e], y[:-e]]))
            return max(n, k + 1) if k else (n if e == 1 else 1)
    if n == 1 and x[-1] in UNLU:
        return 0
    return n


def kafiye_duzeni(dizeler, kita, db=None):
    """Her dizeye kafiye harfi verir. kita: dizenin kıta sırası. Zayıf (tek ünsüzlük) benzerlik yalnız dörtlükte aranır."""
    harf, siniflar = [None] * len(dizeler), []  # siniflar: dizelerin sıra listeleri
    for i, d in enumerate(dizeler):
        en = None
        for s in siniflar:
            uzak = i - s[-1]
            if uzak > 6 and s[0] > 1 and len(s) < 3:
                continue  # uzaktaki rastlantı
            g = max(_kafiye_gucu(d, dizeler[j], db) for j in (s[0], s[-1]))
            if g >= 2 and (en is None or g > en[0] or (g == en[0] and s[-1] > en[1][-1])):
                en = (g, s)
        if en:
            en[1].append(i)
        else:
            siniflar.append([i])
    # Dörtlüklerde yarım kafiye: ilk üç dizeden (ya da 1-3) eşleşmeyenler tek ünsüzle bağlanır
    tek = {s[0]: s for s in siniflar if len(s) == 1}
    gruplar = {}
    for i, k in enumerate(kita):
        gruplar.setdefault(k, []).append(i)
    for g in gruplar.values():
        if len(g) != 4:
            continue
        for a, b in ((g[0], g[2]), (g[0], g[1]), (g[1], g[2]), (g[1], g[3])):
            for x, y in ((a, b), (b, a)):
                if x in tek and _kafiye_gucu(dizeler[x], dizeler[y], db) == 1:
                    hedef = next(s for s in siniflar if y in s)
                    if hedef is tek[x]:
                        continue
                    son = {_sade(kelimeler(dizeler[i])[-1]) for i in hedef}
                    if len(hedef) > 1 and len(son) == 1 and _sade(kelimeler(dizeler[x])[-1]) not in son:
                        continue  # ötekiler kelime redifiyle bağlı (… benim); redifsiz dize onlarla kafiyeli sayılmaz
                    hedef.append(x)
                    hedef.sort()
                    siniflar.remove(tek.pop(x))
                    if len(hedef) == 2 and y in tek:
                        tek.pop(y, None)
                    break
    siniflar.sort(key=lambda s: s[0])
    ad = 0
    for s in siniflar:
        if len(s) == 1:
            harf[s[0]] = "x"
            continue
        h = chr(97 + ad) if ad < 23 else f"a{ad - 22}"
        ad += 1
        for i in s:
            harf[i] = h
    return harf, [s for s in siniflar if len(s) > 1]


# ---------- Nazım biçimi ----------
def _bicim(tur, kalip, hece, kitalar, harfler):
    """Olası nazım biçimi: (ad, gerekçe) ya da None. Yalnız biçim özelliklerine bakar; konu (kaside, ilahi) ayırt edilemez."""
    n = sum(len(k) for k in kitalar)
    duz = [harfler[i] for k in kitalar for i in k]
    boy = {len(k) for k in kitalar}
    ilk4 = "".join("a" if h == duz[0] else "x" for h in duz[:4])
    if tur == "aruz":
        if n == 4 and ilk4 == "aaxa":
            if kalip and kalip.rubai:
                return "rubâî", "dört dize, aaxa kafiye düzeni ve rubâî kalıbı"
            if kalip and kalip.ad == "fâilâtün fâilâtün fâilün":
                return "tuyuğ", "dört dize, aaxa kafiye düzeni ve fâilâtün fâilâtün fâilün kalıbı"
        ciftler = [(duz[i], duz[i + 1]) for i in range(0, n - 1, 2)]
        beyitli = boy <= {2} or (all(b % 2 == 0 for b in boy) and (len(boy) > 1 or max(boy) > 8))
        if beyitli and (n >= 6 or (n == 4 and boy == {2})):
            ayni = sum(a == b != "x" for a, b in ciftler)
            tekrar = sum(b == duz[1] != "x" for _, b in ciftler)
            if ciftler[0][0] == ciftler[0][1] != "x" and tekrar >= 0.75 * len(ciftler) and (len(ciftler) >= 4 or boy == {2}):
                if len(ciftler) > 15:
                    return "kaside", f"{len(ciftler)} beyit, aa xa xa kafiye düzeni (15 beyitten uzun)"
                if len(ciftler) < 5:
                    return "gazel düzeninde beyitler", f"{len(ciftler)} beyit, aa xa xa kafiye düzeni (gazel en az beş beyittir)"
                return "gazel", f"{len(ciftler)} beyit, aa xa xa kafiye düzeni"
            if ayni >= 0.8 * len(ciftler) and len({b for _, b in ciftler}) > 1:
                return "mesnevî", "her beyit kendi içinde kafiyeli (aa bb cc)"
            if tekrar >= 0.75 * len(ciftler):
                return "kıt'a", "yalnız ikinci dizeler kafiyeli (xa xa)"
        if len(kitalar) >= 2 and len(boy) == 1:
            b = next(iter(boy))
            ad = {4: "murabba ya da şarkı", 5: "muhammes", 6: "müseddes", 7: "müsebba", 8: "müsemmen"}.get(b)
            if ad:
                return ad, f"{b} dizelik bentler"
    if tur == "hece":
        if n == 4 and ilk4 == "aaxa" and hece == 7:
            return "mâni", "dört dize, yedi hece, aaxa kafiye düzeni"
        if len(kitalar) >= 2 and boy == {4}:
            ic = sum(harfler[k[0]] == harfler[k[1]] == harfler[k[2]] != "x" for k in kitalar[1:])
            nakarat = len({harfler[k[3]] for k in kitalar}) == 1 and harfler[kitalar[0][3]] != "x"
            if ic >= 0.6 * (len(kitalar) - 1) and nakarat:
                ad = {11: "koşma", 8: "semâi ya da varsağı", 7: "türkü ya da ilâhî"}.get(hece, "koşma düzeninde dörtlükler")
                return ad, f"{len(kitalar)} dörtlük, {hece} hece, her dörtlüğün son dizesi ortak kafiyeli"
            return "dörtlüklerle kurulu şiir", f"{len(kitalar)} dörtlük, {hece} hece"
    if n == 14 and [len(k) for k in kitalar] == [4, 4, 3, 3]:
        return "sone", "iki dörtlük ve iki üçlük"
    return None


EN_COK_DIZE, EN_COK_HARF = 80, 6000


def _goster(h):
    """Hecenin görünen metni: kesme ve tire atılır (şâ-hı, Mec-nû-nun)."""
    return re.sub(r"[^\w ]", "", h["metin"])


def _kitala(metin, kes):
    """Metni dizelere ve kıtalara ayırır. " / " tek satırda yazılmış dizeleri ayırır."""
    kitalar, dizeler = [[]], []
    for satir in re.split(r"\r?\n", metin):
        if not satir.strip():
            if kitalar[-1]:
                kitalar.append([])
            continue
        for d in re.split(r"\s+/\s+|\s*\|\s*", satir.strip()):
            if kelimeler(d) and len(dizeler) < kes:
                kitalar[-1].append(len(dizeler))
                dizeler.append(d.strip())
    return dizeler, [k for k in kitalar if k]


def cozumle(metin, db=None):
    """Şiirin (ya da tek beytin) tam çözümlemesi; arayüzün Şiir Atölyesi bunu gösterir."""
    dizeler, kitalar = _kitala((metin or "")[:EN_COK_HARF], EN_COK_DIZE)
    if not dizeler:
        return {"dizeler": [], "hata": "Çözümlenecek dize yok."}
    hazir = _hazirla(dizeler)
    tur, ad, guven, kalip, puanlar = _vezin(hazir)
    hece, oran = _hece_olcusu(hazir)
    if len(kitalar) > 1 and all(len(k) == 1 for k in kitalar):  # her dizeden sonra boş satır
        kitalar = [list(range(len(dizeler)))]
    if len(kitalar) == 1 and len(dizeler) > 4:  # boş satır konmamış: aruzda ve uzun hecede beyit, ötekilerde dörtlük varsayılır
        b = 2 if tur == "aruz" or (hece or 0) >= 13 else 4
        if len(dizeler) % b == 0:
            kitalar = [list(range(i, i + b)) for i in range(0, len(dizeler), b)]
    kita_no = [0] * len(dizeler)
    for n, k in enumerate(kitalar):
        for i in k:
            kita_no[i] = n
    harfler, siniflar = kafiye_duzeni(dizeler, kita_no, db)
    kusur = {"imâle": 0, "zihaf": 0, "ulama": 0, "med": 0}
    satirlar = []
    for i, (h, sec) in enumerate(hazir):
        s = {"metin": dizeler[i], "hece": len(h), "kita": kita_no[i], "kafiye": harfler[i], "heceler": [], "tefileler": None, "uyum": None}
        r = _dize_puani(sec, kalip) if kalip and h else None
        if r and r[0] < UYMAZ:
            sinir, t = [], 0
            for tf in r[1]:
                sinir.append(t)
                t += len(TEFILE[tf])
            s["tefileler"] = r[1]
            s["uyum"] = round(max(0.0, 1 - r[0] / (len(h) * 0.5)), 2)
            konum = 0
            for hc, sc, si in zip(h, sec, r[2]):
                d, _, isim = sc[si]
                etiket = isim if not hc is h[-1] else ""
                for k_ in kusur:
                    kusur[k_] += k_ in etiket
                s["heceler"].append({"m": _goster(hc), "d": d, "ad": etiket, "bas": hc["bas"],
                                     "tef": max(j for j, x in enumerate(sinir) if x <= konum)})
                konum += len(d)
        else:
            for hc in h:
                kapali = bool(hc["son"]) or hc["uzun"]
                s["heceler"].append({"m": _goster(hc), "d": "-" if kapali else ".", "ad": "", "bas": hc["bas"], "tef": None})
        satirlar.append(s)
    kafiyeler = []
    for sn in siniflar:
        k = kafiye_coz([dizeler[i] for i in sn], db)
        if k:
            kafiyeler.append({"harf": harfler[sn[0]], "dizeler": sn, **k})
    b = _bicim(tur, kalip, hece, kitalar, harfler)
    return {
        "vezin": {"tur": tur, "ad": ad, "guven": guven, "bahir": kalip.bahir if kalip else None,
                  "desen": kalip.bicimler[0][1] if kalip and not kalip.rubai else None,
                  "digerleri": [{"ad": k.ad, "uyum": round(max(0.0, 1 - p / 0.5), 2)} for p, _, k in puanlar[1:3]] if tur == "aruz" else []},
        "hece": {"sayi": hece, "oran": round(oran, 2), "durak": _duraklar(hazir, hece) if tur == "hece" else None},
        "dizeler": satirlar, "kitalar": kitalar, "duzen": " ".join("".join(harfler[i] for i in k) for k in kitalar),
        "kafiyeler": kafiyeler, "bicim": {"ad": b[0], "gerekce": b[1]} if b else None,
        "kusurlar": kusur if tur == "aruz" else None,
    }
