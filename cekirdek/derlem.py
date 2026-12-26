"""Bengü — edebî metinlerde beyit / cümle arama.

Kelime, kelime öbeği ya da aklınızda kalan bir dize parçası verilir; geçtiği beyit, bulunduğu şiir / eser, yazar ve
tarih döner. Arama, veritabanıyla birlikte kurulan beyit dizininde yapılır (beyit_dizini.py):

  1. Aranan her kelime, derlemde gerçekten geçen biçimlerine açılır: kendisi, ekli hâlleri (gönül → gönlümde), eski
     yazılışı (oğlu → oglı, ettim → etdüm) ve gerekirse yanlış hatırlanmış ya da yazılmış hâli (mestane → mestâne).
  2. Bu biçimlerin geçtiği beyitler toplanır. Şair, şiir ve eser adı da aranır: "fuzuli su" Su Kasidesi'ni bulur.
  3. Beyitler puanlanır: seyrek kelimeler sık kelimelerden, birebir biçimler yakın biçimlerden, aynı sırada ve yan yana
     geçen kelimeler dağınık olanlardan daha çok sayılır.
  4. Söz olarak bulunamazsa anlamca yakın dizeler (anlam modeli) ya da eş anlamlı eski kelimeler gösterilir.

Yazım kolaylıkları: "tam söz" (tırnak: aynen), -kelime (geçmesin), gül* (bununla başlayan), Arap harfli kelime.
"""
import functools
import math
import re
import threading

from . import anlam, beyit_dizini, mazmun
from .beyit_dizini import jetonlar, ses_anahtari
from .normal import arap_mi, arap_normal, ascii_, kucuk, normal

_KELIME = re.compile(r"[^\W\d_]+(?:['’‘ʿʾ\-][^\W\d_]+)*", re.UNICODE)
_PARCA = re.compile(r"[^\W\d_]+", re.UNICODE)
DONEM_SIRA = {"islam-oncesi": 0, "gecis": 1, "islami": 2, "bati": 3, "gunumuz": 4}
_BOS = set("ve ile bir bu şu o da de ki mi için gibi kadar daha çok en her olan ne".split())  # anlamca aramada atlanan kelimeler
SIRALAR = ("alaka", "eski", "yeni", "sair")
KIPLER = ("soz", "anlam")
COK_SIK = 2500        # bundan çok beyitte geçen kelime, yanında daha seyrek bir kelime varsa aday toplamada kullanılmaz
EN_COK_BICIM = 220    # bir kelimenin denenecek biçim sayısı
# Üç harfli kelimede ek denetimi: aşk → aşkın, aşka, aşkımızdan (evet); yar → yarat, yarış (hayır)
_EK = re.compile(r"^(?:l[ae]r)?(?:[iu]m[iu]z|[iu]n[iu]z|m[iu]z|n[iu]z|s?[iu]|[iu]?[mn])?(?:y?[iuae]|n?[dt][ae]n?|n?[iu]n|y?l[ae]|n[ae]|n[iu])?"
                 r"(?:d[iu]r|t[iu]r|ki|s[iu]z|l[iu])?$")
_UCUZ = {frozenset(p): b for p, b in (("iu", .15), ("ei", .25), ("ae", .35), ("ou", .3), ("oa", .6), ("dt", .2), ("bp", .2), ("gk", .3),
                                      ("ck", .6), ("kh", .35), ("bv", .5), ("mb", .5), ("sz", .5), ("cs", .5), ("yg", .4), ("gv", .5))}


# ---------------- Benzerlik ----------------
@functools.lru_cache(maxsize=200_000)
def yakinlik(a, b):
    """İki sade kelimenin yazım yakınlığı (0-1). Eski yazımda birbirinin yerine geçen harfler (i/u, d/t, b/p …) az,
    başka değişiklikler tam sayılır."""
    if a == b:
        return 1.0
    onceki = onceki2 = [j * 0.9 for j in range(len(b) + 1)]
    for i, x in enumerate(a, 1):
        simdi = [i * 0.9]
        for j, y in enumerate(b, 1):
            degis = 0 if x == y else _UCUZ.get(frozenset((x, y)), 1)
            ek = 0.35 if j > 1 and b[j - 2] == y or y == "h" else 0.9    # ikizleşme (yeti / yetti) ve düşen h
            sil = 0.35 if i > 1 and a[i - 2] == x or x == "h" else 0.9
            en_az = min(onceki[j - 1] + degis, onceki[j] + sil, simdi[j - 1] + ek)
            if i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:  # yer değiştirmiş iki harf
                en_az = min(en_az, onceki2[j - 2] + 0.6)
            simdi.append(en_az)
        onceki2, onceki = onceki, simdi
    return max(0.0, 1 - onceki[-1] / max(len(a), len(b)))


def _ekli_mi(kelime, kok):
    """kelime = kok + Türkçe çekim eki gibi mi?"""
    return kelime.startswith(kok) and bool(_EK.match(kelime[len(kok):]))


# ---------------- Künye önbelleği ----------------
_kunye_kilit = threading.Lock()
_kunyeler = {}


def _yil(yasam):
    m = re.search(r"\d{3,4}", yasam or "")
    return int(m.group(0)) if m else None


def _metinler(db):
    """Metin künyeleri bir kez okunur: {metin_id: {yazar, dönem, …}}. Anahtar veritabanı dosyasıdır."""
    yol = db.execute("PRAGMA database_list").fetchone()[2] or id(db)
    with _kunye_kilit:
        if yol not in _kunyeler:
            if not beyit_dizini.var(db):
                raise RuntimeError("Beyit dizini kurulmamış. Bir kez şunu çalıştırın: python araclar/beyit_dizini.py")
            vezin = {r[0]: (r[1], r[2]) for r in db.execute("SELECT metin_id, tur, ad FROM siir_vezni")}
            eser = {}
            for r in db.execute("SELECT yazar_id, ad, tarih FROM eser"):
                eser.setdefault((r[0], normal(r[1])), r[2])
            m = {}
            for r in db.execute("""SELECT m.id, m.yazar_id, m.eser, m.sayfa, m.donem, m.gelenek, m.url, m.tarih, y.yasam,
                                          COALESCE(y.gorunen, y.ad) AS yazar, y.ad AS ad FROM metin m LEFT JOIN yazar y ON y.id=m.yazar_id"""):
                siir = r["sayfa"].split("/")[-1]
                if re.fullmatch(r"[\d\s\-–]+", siir):  # "İskendernâme/401-500": sayfa adı yalnız beyit aralığı
                    siir = f"{r['eser']} ({siir})"
                m[r["id"]] = {
                    "yazar_id": r["yazar_id"], "yazar": r["yazar"], "eser": r["eser"], "siir": siir, "donem": r["donem"], "gelenek": r["gelenek"],
                    "url": r["url"], "yasam": r["yasam"], "tarih": r["tarih"] or eser.get((r["yazar_id"], normal(r["eser"] or ""))),
                    "vezin": vezin.get(r["id"]), "yil": _yil(r["yasam"]) or 1000 + 300 * DONEM_SIRA.get(r["donem"], 4),
                    "ad": frozenset(jetonlar(re.sub(r"\(.*", "", siir)) or jetonlar(siir)), "kunye": frozenset(beyit_dizini.kunye_jetonlari(f"{r['ad'] or ''} {r['yazar'] or ''}", r["sayfa"], r["eser"]))}
            _kunyeler[yol] = m
        return _kunyeler[yol]


# ---------------- Sorgu ----------------
_IZAFET = {"i", "yi", "ı"}


def _arap_kelime(db, k):
    """Arap harfli kelime → Latin harfli başlıkları (دل → dil)."""
    return [r[0] for r in db.execute("""SELECT k.baslik FROM osmanli_dizin o JOIN kayit k ON k.id=o.kayit_id WHERE o.ar_norm=?
                                        ORDER BY length(k.baslik) LIMIT 4""", (arap_normal(k),))]


def sorgu_coz(db, metin):
    """Yazılanı parçalar: {kelimeler: [[seçenek, …], …], haric: [...], tam: [...], son: bool}"""
    metin = re.sub(r"\.{2,}|…|\b[xX]{2,}\b", " ", metin or "")  # "gönlüm ki … bir" gibi eksik yerler
    tam = [t for t in (jetonlar(m) for m in re.findall(r"[\"“”«]([^\"“”«»]+)[\"“”»]", metin)) if t]
    govde = re.sub(r"[\"“”«»]", " ", metin)
    haric, kelimeler = [], []
    for ham in govde.split():
        if ham[0] in "-–" and len(ham) > 2 and ham[1:2].isalpha():
            haric += jetonlar(ham[1:])
            continue
        if arap_mi(ham):
            sec = [j for b in _arap_kelime(db, ham) for j in jetonlar(b)[:1]]
            if sec:
                kelimeler.append({"sec": list(dict.fromkeys(sec)), "bas": False})
            continue
        parca = jetonlar(ham)
        for i, j in enumerate(parca):
            if ham.lower() in _IZAFET and kelimeler and not kelimeler[-1]["bas"]:
                kelimeler[-1]["sec"] = [s + ("yi" if s[-1] in "aeiou" and j == "yi" else "i") for s in kelimeler[-1]["sec"]] + kelimeler[-1]["sec"]
            else:
                kelimeler.append({"sec": [j], "bas": ham.endswith("*") and i == len(parca) - 1})
    return {"kelimeler": kelimeler[:24], "haric": haric[:6], "tam": tam}


def genislet(db, kelime, esnek=False, bas=False):
    """Aranan kelimenin derlemde geçen biçimleri: {biçim: (yakınlık, beyit sayısı)}."""
    out = {}

    def ekle(satirlar, puan):
        for k, n in satirlar:
            p = puan(k) if callable(puan) else puan
            if p and p > out.get(k, (0, 0))[0]:
                out[k] = (p, n)

    bas_ara = db.execute("SELECT kelime, sayi FROM beyit_kelime WHERE kelime>=? AND kelime<? ORDER BY sayi DESC LIMIT 1500",
                         (kelime, kelime + "{")).fetchall() if len(kelime) >= 2 else \
        db.execute("SELECT kelime, sayi FROM beyit_kelime WHERE kelime=?", (kelime,)).fetchall()
    if bas:
        ekle(bas_ara, lambda k: 1.0)
        return dict(sorted(out.items(), key=lambda x: -x[1][1])[:EN_COK_BICIM * 3])
    ekle(((k, n) for k, n in bas_ara if k == kelime), 1.0)
    ekle(db.execute("SELECT k.kelime, k.sayi FROM beyit_kok b JOIN beyit_kelime k ON k.kelime=b.kelime WHERE b.kok=?", (kelime,)), 0.92)
    if len(kelime) >= 3:
        ekle(bas_ara, lambda k: 0.9 if _ekli_mi(k, kelime) else (0.72 if len(kelime) >= 4 else 0))
    if len(kelime) >= 4:
        # Eski yazım: aynı ses anahtarı (oglı) ve aynı anahtarla başlayan ekli biçimler (oglınuñ)
        a = ses_anahtari(kelime)
        if len(a) >= 3:
            def eski(k):
                y = max(yakinlik(kelime, k), yakinlik(kelime, k[:len(kelime)]) - 0.06 if len(k) > len(kelime) else 0)
                return round(0.95 * y, 3) if y >= 0.8 else 0
            ekle(db.execute("SELECT kelime, sayi FROM beyit_kelime WHERE ses=?", (a,)), eski)
            if len(a) >= 4:
                ekle(db.execute("SELECT kelime, sayi FROM beyit_kelime WHERE ses>=? AND ses<? ORDER BY sayi DESC LIMIT 400", (a, a + "{")), eski)
    if esnek and len(kelime) >= 4:
        # Yanlış hatırlanan / yazılan kelime: harf üçlüleri ortak olanlar, yakınlığa göre
        uclu = sorted({kelime[i:i + 3] for i in range(len(kelime) - 2)})
        ifade = " OR ".join(f'"{u}"' for u in uclu)
        esik = 0.7 if len(kelime) >= 6 else 0.74
        adaylar = db.execute("""SELECT k.kelime, k.sayi FROM beyit_kelime_fts f JOIN beyit_kelime k ON k.id=f.rowid
                                WHERE beyit_kelime_fts MATCH ? ORDER BY bm25(beyit_kelime_fts) LIMIT 250""", (ifade,)).fetchall()
        ekle(adaylar, lambda k: round(0.88 * y, 3) if (y := yakinlik(kelime, k)) >= esik else 0)
        # Kelime ekli hatırlanmış olabilir: "gönlüm" arandı, dizede "gönül" geçiyor
        kokler = [k for (k,) in db.execute("SELECT kok FROM beyit_kok WHERE kelime=?", (kelime,))]
        if kokler:
            soru = ",".join("?" * len(kokler))
            ekle(db.execute(f"SELECT kelime, sayi FROM beyit_kelime WHERE kelime IN ({soru})", kokler), 0.8)
            ekle(db.execute(f"SELECT k.kelime, k.sayi FROM beyit_kok b JOIN beyit_kelime k ON k.kelime=b.kelime WHERE b.kok IN ({soru})", kokler), 0.75)
        ekle(db.execute("SELECT kelime, sayi FROM beyit_kelime WHERE kelime IN (%s)" % ",".join("?" * (len(kelime) - 3)),
                        [kelime[:i] for i in range(4, len(kelime))] + ["-"]),
             lambda k: 0.78 if _ekli_mi(kelime, k) else 0)
    if len(out) > EN_COK_BICIM:
        out = dict(sorted(out.items(), key=lambda x: (-x[1][0] >= -0.85, -x[1][1]))[:EN_COK_BICIM])
    return out


def _ifade(alan, bicimler):
    return alan + " : (" + " OR ".join(f'"{b}"' for b in bicimler) + ")"


# ---------------- Arama ----------------
class _Sorgu:
    """Açılmış sorgu: her kelimenin derlemdeki biçimleri, ağırlığı ve beyit puanlama."""

    def __init__(self, db, coz, metinler, esnek=False):
        self.db, self.coz, self.metinler, self.esnek = db, coz, metinler, esnek
        self.toplam = db.execute("SELECT max(id) FROM beyit").fetchone()[0] or 1
        tam = {j for t in coz["tam"] for j in t}
        self.kelimeler = [k["sec"] for k in coz["kelimeler"]]
        self.bicimler = []
        for k in coz["kelimeler"]:
            b = {}
            for i, s in enumerate(k["sec"]):
                if s in tam:
                    r = db.execute("SELECT sayi FROM beyit_kelime WHERE kelime=?", (s,)).fetchone()
                    yeni = {s: (1.0, r[0])} if r else {}
                else:
                    yeni = genislet(db, s, esnek, k["bas"])
                for a, (p, n) in yeni.items():
                    if p > b.get(a, (0, 0))[0]:
                        b[a] = (p, n)
            self.bicimler.append(b)
        # Ayrı yazılmış birleşik: "pây bend" → pây-bend
        for i in range(len(self.kelimeler) - 1):
            bit = self.kelimeler[i][0] + self.kelimeler[i + 1][0]
            r = db.execute("SELECT sayi FROM beyit_kelime WHERE kelime=?", (bit,)).fetchone() if len(bit) >= 5 else None
            if r:
                for j in (i, i + 1):
                    self.bicimler[j].setdefault(bit, (0.95, r[0]))
        self.sayilar = [sum(n for _, n in b.values()) for b in self.bicimler]
        self.agirlik = [math.log(1 + self.toplam / (n + 1)) for n in self.sayilar]
        # Derlemde hiç geçmeyen kelime (yanlış hatırlanmış olabilir) bütün puanı düşürmesin
        bilinen = sorted(a for a, n in zip(self.agirlik, self.sayilar) if n)
        if bilinen:
            orta = bilinen[len(bilinen) // 2]
            self.agirlik = [a if n else min(a, orta) for a, n in zip(self.agirlik, self.sayilar)]
        self.harita = {}
        for i, b in enumerate(self.bicimler):
            for k, (p, _) in b.items():
                self.harita.setdefault(k, []).append((i, p))
        self._kunye = {}

    def adaylar(self):
        """Puanlanacak beyitler: [(id, metin_id, sira, boy, nazim, duz, ceviri)]"""
        ifadeler = []
        if self.coz["tam"]:
            ifadeler.append(" AND ".join('{asil ceviri} : "' + " ".join(t) + '"' for t in self.coz["tam"]))
        else:
            grup = {}
            for i, b in enumerate(self.bicimler):
                p = [_ifade("{asil ceviri}", b)] if b else []
                p += [f'kunye : "{s}"' + ("*" if len(s) >= 4 else "") for s in self.kelimeler[i] if len(s) >= 3 or len(self.kelimeler) > 1]
                if p:
                    grup[i] = "(" + " OR ".join(p) + ")"
            if not grup:
                return []
            seyrek = [i for i in grup if 0 < self.sayilar[i] <= COK_SIK]
            if len(grup) == 1:
                ifadeler.append(next(iter(grup.values())))
            else:
                if seyrek:
                    ifadeler.append(" OR ".join(_ifade("{asil ceviri}", self.bicimler[i]) for i in seyrek))
                else:
                    ifadeler.append(" AND ".join(grup.values()))
                ifadeler.append(" AND ".join(grup.values()))
                if self.esnek or not seyrek:
                    sira = sorted(grup, key=lambda i: self.sayilar[i])[:7]
                    ifadeler.append(" OR ".join(f"({grup[a]} AND {grup[b]})" for x, a in enumerate(sira) for b in sira[x + 1:]))
        gorulen = {}
        for f in dict.fromkeys(ifadeler):
            for r in self.db.execute("""SELECT b.id, b.metin_id, b.sira, b.boy, b.nazim, b.duz, b.ceviri FROM beyit_fts f
                                        JOIN beyit b ON b.id=f.rowid WHERE beyit_fts MATCH ? LIMIT 25000""", (f,)):
                gorulen.setdefault(r[0], r)
        return list(gorulen.values())

    def _kunyede(self, mid):
        """Sorgu kelimelerinden hangileri şair, şiir ya da eser adında geçiyor?"""
        if mid not in self._kunye:
            k = self.metinler[mid]["kunye"]
            self._kunye[mid] = {i for i, sec in enumerate(self.kelimeler)
                                if any(s in k or (len(s) >= 4 and any(x.startswith(s) for x in k)) for s in sec)}
        return self._kunye[mid]

    def puan(self, mid, duz, ceviri, nazim, boy=2):
        """(puan, kapsama, metinde geçen kelime sayısı). Kapsama: aranan kelimelerin ağırlıklı ne kadarı bulundu (0-1)."""
        n = len(self.kelimeler)
        en, yerler = [0.0] * n, [[] for _ in range(n)]
        yer = 0
        for j in duz.split():
            if j == "/":
                continue
            for i, p in self.harita.get(j, ()):
                if p > en[i]:
                    en[i] = p
                yerler[i].append(yer)
            yer += 1
        for j in (ceviri or "").split():
            for i, p in self.harita.get(j, ()):
                en[i] = max(en[i], 0.85 * p)
        metinde = sum(1 for e in en if e)
        kunyede = self._kunyede(mid)
        if kunyede:
            # Bütün kelimeler künyede ve şiirin adını karşılıyorsa ("su kasidesi") o şiirin kendisi aranıyordur
            ad = self.metinler[mid]["ad"]
            adi = len(kunyede) == n and sum(any(s in ad for s in self.kelimeler[i]) for i in kunyede) >= 0.6 * len(ad)
            for i in kunyede:
                en[i] = max(en[i], 0.96 if adi and n > 1 else 0.55)
        kapsama = sum(a * e for a, e in zip(self.agirlik, en)) / (sum(self.agirlik) or 1)
        yan = sira = 0
        for i in range(n - 1):
            if yerler[i] and yerler[i + 1]:
                sonraki = set(yerler[i + 1])
                if any(y + 1 in sonraki for y in yerler[i]):
                    yan += 1
                if min(yerler[i]) < max(yerler[i + 1]):
                    sira += 1
        bag = (0.25 * yan + 0.1 * sira) / (n - 1) if n > 1 else 0
        hepsi = all(en)
        return kapsama + bag + (0.1 if nazim and boy > 1 else 0.05 if nazim else 0) - min(yer, 60) * 0.0015 + (0.05 if hepsi else 0), kapsama, metinde, hepsi

    def esik(self):
        n = len(self.kelimeler)
        if self.esnek:
            return 0.6 if n <= 2 else 0.45
        return 0.7 if n <= 2 else 0.6 if n == 3 else 0.52

    def bul(self):
        haric = {}
        for h in self.coz["haric"]:
            haric.update(genislet(self.db, h))
        tek = len(self.kelimeler) == 1
        out = []
        for bid, mid, sira, boy, nazim, duz, ceviri in self.adaylar():
            if haric and any(j in haric for j in duz.split()):
                continue
            p, kapsama, metinde, hepsi = self.puan(mid, duz, ceviri, nazim, boy)
            if not self.coz["tam"] and not tek and kapsama < self.esik() and not hepsi:
                continue
            out.append({"id": bid, "metin_id": mid, "sira": sira, "boy": boy, "nazim": nazim, "duz": duz, "puan": p,
                        "kapsama": kapsama, "metinde": metinde})
        return out


def _cesitle(sonuclar, metinler, tek):
    """Eşit değerdeki beyitlerde önce farklı şairler gösterilir; bir şairin bütün beyitleri ilk sayfayı doldurmaz."""
    basamak = 0.12 if tek else 0.04
    say = {}
    sonuclar.sort(key=lambda s: -s["puan"])
    for s in sonuclar:
        s["_b"] = round(s["puan"] / basamak)
        a = (s["_b"], metinler[s["metin_id"]]["yazar_id"])
        say[a] = say.get(a, 0) + 1
        s["_n"] = say[a]
    sonuclar.sort(key=lambda s: (-s["_b"], s["_n"], metinler[s["metin_id"]]["yil"], s["id"]))


def _sirala(sonuclar, metinler, sirala, tek):
    m = metinler
    if sirala == "eski":
        sonuclar.sort(key=lambda s: (m[s["metin_id"]]["yil"], s["id"]))
    elif sirala == "yeni":
        sonuclar.sort(key=lambda s: (-m[s["metin_id"]]["yil"], s["id"]))
    elif sirala == "sair":
        sonuclar.sort(key=lambda s: (ascii_(m[s["metin_id"]]["yazar"] or "~"), s["id"]))
    else:
        _cesitle(sonuclar, m, tek)


def _suz(sonuclar, metinler, secim):
    """Süzgeçleri uygular; her süzgecin seçeneklerini, öteki süzgeçler uygulanmışken kaç sonuç vereceğiyle birlikte döndürür."""
    deger = {"yazar": lambda s, m: m["yazar_id"], "donem": lambda s, m: m["donem"], "gelenek": lambda s, m: m["gelenek"],
             "tur": lambda s, m: "siir" if s["nazim"] else "duzyazi", "vezin": lambda s, m: m["vezin"][1] if m["vezin"] else None}
    secim = {k: set(v.split(",")) for k, v in secim.items() if v}
    say = {k: {} for k in deger}
    kalan = []
    for s in sonuclar:
        m = metinler[s["metin_id"]]
        d = {k: f(s, m) for k, f in deger.items()}
        uymayan = [k for k, v in secim.items() if d[k] not in v]
        if not uymayan:
            kalan.append(s)
        for k in deger:
            if d[k] and all(u == k for u in uymayan):
                say[k][d[k]] = say[k].get(d[k], 0) + 1
    return kalan, say


def _tekillestir(sonuclar, metinler):
    """Aynı beyit birden çok sayfada olabilir (antoloji ve divan): en iyi puanlısı kalır."""
    gorulen, out = {}, []
    for s in sorted(sonuclar, key=lambda s: -s["puan"]):
        a = (metinler[s["metin_id"]]["yazar_id"], s["duz"])
        if a in gorulen:
            gorulen[a]["tekrar"] = gorulen[a].get("tekrar", 0) + 1
            continue
        gorulen[a] = s
        out.append(s)
    return out


def vurgula(metin, harita):
    """Aranan biçimlerin satırdaki yerleri: [[başlangıç, bitiş], …]"""
    out = []
    for m in _KELIME.finditer(metin):
        if any(j in harita for j in jetonlar(m.group(0))):
            out.append([m.start(), m.end()])
        elif "-" in m.group(0) or "'" in m.group(0) or "’" in m.group(0):
            out += [[m.start() + p.start(), m.start() + p.end()] for p in _PARCA.finditer(m.group(0)) if ascii_(p.group(0)) in harita]
    return out


def _son_vurgu(metin, son):
    """Dize sonunda aranan ses: "…yâre" → son kelimedeki yeri."""
    parca = [(m.start(), m.end()) for m in _PARCA.finditer(metin)]
    if not parca:
        return []
    harf = [(i, c) for i, c in enumerate(metin) if ascii_(c).strip()]
    sade, yer = "", len(metin)
    for i, c in reversed(harf):
        sade, yer = ascii_(c) + sade, i
        if len(sade) >= len(son.replace(" ", "")):
            break
    return [[yer, parca[-1][1]]]


def _kart(db, s, metinler, harita=None, son=""):
    """Bir beyit sonucu: dizeler (vurgularıyla), şiir, eser, yazar, tarih, vezin."""
    m = metinler[s["metin_id"]]
    satirlar = db.execute("SELECT id, sira, metin, ceviri, eski_yazi FROM satir WHERE metin_id=? AND sira>=? AND sira<? ORDER BY sira",
                          (s["metin_id"], s["sira"], s["sira"] + s["boy"])).fetchall()
    dizeler = []
    for r in satirlar:
        v = vurgula(r[2], harita) if harita else []
        if son and jetonlar(r[2]) and " ".join(jetonlar(r[2])).endswith(son):
            v = [x for x in v if x[1] <= _son_vurgu(r[2], son)[0][0]] + _son_vurgu(r[2], son)
        dizeler.append({"metin": r[2], "vurgu": v, "ceviri": r[3], "eski_yazi": r[4]})
    return {"id": s["id"], "dizeler": dizeler, "metin_id": s["metin_id"], "sira": s["sira"], "siir": m["siir"], "eser": m["eser"],
            "tarih": m["tarih"], "yazar": m["yazar"], "yazar_id": m["yazar_id"], "yasam": m["yasam"], "donem": m["donem"],
            "gelenek": m["gelenek"], "url": m["url"], "nazim": bool(s["nazim"]), "vezin": m["vezin"][1] if m["vezin"] else None,
            "kapsama": round(s.get("kapsama", 1), 2), "tekrar": s.get("tekrar", 0)}


def _birim(db, bid):
    r = db.execute("SELECT id, metin_id, sira, boy, nazim, duz FROM beyit WHERE id=?", (bid,)).fetchone()
    return dict(zip(("id", "metin_id", "sira", "boy", "nazim", "duz"), r)) if r else None


def _birimler_oku(db, alan, degerler):
    return [dict(zip(("id", "metin_id", "sira", "boy", "nazim", "duz"), r), puan=1, kapsama=1) for r in db.execute(
        f"SELECT id, metin_id, sira, boy, nazim, duz FROM beyit WHERE {alan} IN ({','.join('?' * len(degerler))})", degerler)]


def _satir_birimi(db, metin_id, sira):
    r = db.execute("SELECT id FROM beyit WHERE metin_id=? AND sira<=? ORDER BY sira DESC LIMIT 1", (metin_id, sira)).fetchone()
    return _birim(db, r[0]) if r else None


def _son_ara(db, son):
    """Dize sonu (kafiye / redif) araması: "yare" ile biten dizelerin bulunduğu beyitler."""
    ters = son[::-1][:beyit_dizini.SON_UZUNLUK]
    return {r[0] for r in db.execute("SELECT DISTINCT beyit_id FROM beyit_son WHERE ters>=? AND ters<? LIMIT 30000", (ters, ters + "{"))}


def es_anlamlilar(db, metin, sinir=8):
    """Aranan günümüz kelimesinin eski şiirdeki karşılıkları ve derlemde geçtiği beyit sayısı: sevgili → yâr, cânân, dilber."""
    n = normal(metin)
    if not n or len(n.split()) > 2:
        return []
    secilmis = mazmun.KARSILIK.get(ascii_(n))
    puan = {b: 6 - 0.15 * i for i, b in enumerate(secilmis or [])}
    if not secilmis:
        for b, p in db.execute("""SELECT k.baslik, max(c.puan + c.bonus) FROM karsilik c JOIN kayit k ON k.id=c.kayit_id WHERE c.tr_norm=?
                                  GROUP BY k.baslik ORDER BY 2 DESC LIMIT 60""", (n,)):
            if p >= 3.15:  # zayıf karşılıklar tanımın içinden gelir (göz → oda, kafa)
                puan[b] = p + 0.01 * bool(re.search("[âîûÂÎÛ]", b))  # aynı kelimenin uzun ünlüsü gösterilen yazılışı (yâr) öne geçer
        for (b,) in db.execute("""SELECT DISTINCT i.baslik FROM ilgili i JOIN kayit k ON k.id=i.kayit_id WHERE k.norm=? AND i.tip='eş anlamlı' LIMIT 20""", (n,)):
            puan.setdefault(b, 2.0)
    out, gorulen = [], {ascii_(metin)}
    for b, p in sorted(puan.items(), key=lambda x: -x[1]):
        j = jetonlar(b)
        if len(j) != 1 or j[0] in gorulen or len(j[0]) < 2:
            continue
        gorulen.add(j[0])
        sayi = sum(n for y, n in genislet(db, j[0]).values() if y >= 0.88)
        if sayi:
            out.append({"kelime": b.strip(" .,;"), "sayi": sayi, "puan": round(p * math.log(2 + sayi), 2)})
    out.sort(key=lambda x: -x["puan"])
    return out[:sinir]


def siir_bul(db, metin, sinir=5):
    """Adı aranan şiirler ("su kasidesi", "fikret sis") ve şairler ("yunus emre")."""
    jet = set(jetonlar(metin))
    if not jet:
        return [], []
    metinler = _metinler(db)
    siirler, sairler = [], {}
    for mid, m in metinler.items():
        ad = m["ad"]
        if jet & ad and jet <= m["kunye"] and len(jet & ad) >= 0.5 * len(ad):
            siirler.append((-len(jet & ad) / len(ad), m["yil"], mid))
        if m["yazar_id"] not in sairler:
            sairler[m["yazar_id"]] = (m, set(jetonlar(m["yazar"] or "")))
    siirler.sort()
    bulunan = [{"id": y, "ad": m["yazar"], "yasam": m["yasam"], "donem": m["donem"]} for y, (m, ad) in sairler.items()
               if jet <= ad and any(len(j) >= 4 for j in jet)]
    return ([{"metin_id": mid, "siir": metinler[mid]["siir"], "eser": metinler[mid]["eser"], "yazar": metinler[mid]["yazar"],
              "yazar_id": metinler[mid]["yazar_id"]} for _, _, mid in siirler[:sinir]], bulunan[:4])


def _eski_soyleyis(metin):
    """Birkaç kelimelik bugünkü sözün eski şiirdeki kelimeleri: "sevgilinin saçı" → [yâr / cânân / …] + [zülf / gîsû / …].
    Hiçbir kelimenin karşılığı yoksa boş döner."""
    out, var = [], False
    for w in _KELIME.findall(metin):
        if len(w) < 2 or kucuk(w) in _BOS:
            continue
        eski = mazmun.karsilik(w, _ekli_mi)
        var = var or bool(eski)
        out.append({"sec": list(dict.fromkeys(jetonlar(w)[:1] + [j for e in eski for j in jetonlar(e)[:1]])), "bas": False})
    return out if var else []


def _anlamca(db, metin, metinler, sinir=60):
    """Anlamca yakın beyitler: anlam modeli varsa vektörle, ayrıca eş anlamlı eski kelimelerle. → (beyitler, vurgu haritası)"""
    out, harita = {}, {}
    if anlam.hazir():
        from . import rehber  # döngüsel içe aktarma: yalnız burada gerekir
        for sira, (sid, p) in enumerate(anlam.benzer(rehber.genislet(db, metin), "satir", sinir)):
            r = db.execute("SELECT metin_id, sira FROM satir WHERE id=?", (sid,)).fetchone()
            b = r and _satir_birimi(db, r[0], r[1])
            if b and b["id"] not in out:
                out[b["id"]] = {**b, "kapsama": p, "puan": 1 / (20 + sira)}
    esler = es_anlamlilar(db, metin, 6)
    kelimeler = [{"sec": [jetonlar(e["kelime"])[0] for e in esler], "bas": False}] if esler else _eski_soyleyis(metin)
    if kelimeler:
        q = _Sorgu(db, {"kelimeler": kelimeler, "haric": [], "tam": []}, metinler)
        for i, k in enumerate(kelimeler):  # karşılığın kendisi ve çekimleri: dîde aranırken "didi" (dedi) gelmesin
            q.bicimler[i] = {b: v for b, v in q.bicimler[i].items() if any(b.startswith(j) for j in k["sec"])}
        es, harita = q.bul(), {b: p for x in q.bicimler for b, p in x.items()}
        es = [s for s in es if s["metinde"] and s["nazim"]]
        _cesitle(es, metinler, True)
        for sira, s in enumerate(es[:400]):
            if s["id"] in out:
                out[s["id"]]["puan"] += 1 / (20 + sira)
            else:
                out[s["id"]] = {**s, "puan": 1 / (20 + sira), "kapsama": 0.7}
    return list(out.values()), harita


def ara(db, metin, yazar="", donem="", gelenek="", sayfa=1, boyut=20, anlamsal=True, esnek=False, tur="", vezin="", son="",
        sirala="alaka", kip="soz"):
    """esnek: yarım / yanlış hatırlanan dize (kelimeler eksik, sırası farklı ya da harfleri hatalı olabilir). Esnek arama,
    birebir arama zayıf kaldığında kendiliğinden de devreye girer.
    kip: "soz" (söylenen kelimeler) | "anlam" (anlamca yakın beyitler). son: dize sonu (kafiye / redif)."""
    metinler = _metinler(db)
    coz = sorgu_coz(db, metin)
    son = " ".join(jetonlar(son))
    yanit = {"sorgu": metin, "toplam": 0, "satirlar": [], "sayfa": sayfa, "boyut": boyut, "yol": None, "yakin": False, "suzgecler": {}}
    harita, sonuclar, tek = {}, [], len(coz["kelimeler"]) == 1
    secim = {"yazar": yazar, "donem": donem, "gelenek": gelenek, "tur": tur, "vezin": vezin}
    if not coz["kelimeler"] and not son and not any(secim.values()):
        return yanit
    if coz["kelimeler"] and kip != "anlam":
        s = _Sorgu(db, coz, metinler, esnek)
        sonuclar = s.bul()
        guclu = max((x["kapsama"] for x in sonuclar), default=0)
        if not esnek and not coz["tam"] and (guclu < 0.8 if not tek else not sonuclar):
            e = _Sorgu(db, coz, metinler, True)
            var = {x["id"] for x in sonuclar}
            yeni = [x for x in e.bul() if x["id"] not in var]
            if yeni:
                yanit["yakin"] = not sonuclar
                sonuclar += yeni
                s = e
        harita = s.harita
        yanit["yol"] = "metin"
        n = len(coz["kelimeler"])
        if any(x["metinde"] >= n for x in sonuclar):  # sözün kendisi bulunduysa yalnız şiir adı uyanlar gürültüdür
            jet = {j for k in coz["kelimeler"] for j in k["sec"]}
            sonuclar = [x for x in sonuclar if x["metinde"] or jet <= set(jetonlar(metinler[x["metin_id"]]["yazar"] or ""))]
    elif not coz["kelimeler"] and not son:  # yalnız süzgeç: şairin, veznin ya da dönemin beyitleri
        uygun = [mid for mid, m in metinler.items() if all(
            not v or m[k] in v.split(",") for k, v in (("yazar_id", yazar), ("donem", donem), ("gelenek", gelenek)))
            and (not vezin or m["vezin"] and m["vezin"][1] in vezin.split(","))]
        for i in range(0, len(uygun), 900):
            sonuclar += _birimler_oku(db, "metin_id", uygun[i:i + 900])
        if not tur:
            sonuclar = [s for s in sonuclar if s["nazim"]] or sonuclar
        yanit["yol"], tek = "metin", True
    elif not coz["kelimeler"]:
        ids = sorted(_son_ara(db, son))
        for i in range(0, len(ids), 900):
            sonuclar += _birimler_oku(db, "id", ids[i:i + 900])
        yanit["yol"], tek = "metin", True
    if coz["kelimeler"] and son:
        uygun = _son_ara(db, son)
        sonuclar = [s for s in sonuclar if s["id"] in uygun]
    sonuclar = _tekillestir(sonuclar, metinler)
    kalan, say = _suz(sonuclar, metinler, secim)
    if coz["kelimeler"] and not son and (kip == "anlam" or (not kalan and anlamsal)):
        yakinlar, eski = _anlamca(db, metin, metinler)
        if yakinlar:
            kalan, say = _suz(_tekillestir(yakinlar, metinler), metinler, secim)
            yanit["yol"], harita = "anlam", eski
            if sirala == "alaka":
                kalan.sort(key=lambda s: -s["puan"])
            else:
                _sirala(kalan, metinler, sirala, tek)
    if yanit["yol"] == "metin":
        _sirala(kalan, metinler, sirala, tek)
    b = (max(1, sayfa) - 1) * boyut
    yanit["toplam"] = len(kalan)
    yanit["satirlar"] = [_kart(db, s, metinler, harita, son) for s in kalan[b:b + boyut]]
    yazar_ad = {m["yazar_id"]: m["yazar"] for m in metinler.values()} if say["yazar"] else {}
    yanit["suzgecler"] = {k: [{"id": d, "ad": yazar_ad.get(d) if k == "yazar" else d, "sayi": n}
                              for d, n in sorted(v.items(), key=lambda x: (-x[1], str(x[0])))] for k, v in say.items()}
    return yanit


def giris(db):
    """Beyit sayfasının açılışı: rastgele bir beyit; vezin, gelenek ve dönemlere göre şiir sayıları."""
    metinler = _metinler(db)
    say = {"vezin": {}, "gelenek": {}, "donem": {}}
    for m in metinler.values():
        for k in say:
            d = m[k] and (m[k][1] if k == "vezin" else m[k])
            if d:
                say[k][d] = say[k].get(d, 0) + 1
    return {"beyit": rastgele(db), "siir": len(metinler), "sayi": db.execute("SELECT count(*) FROM beyit WHERE nazim=1").fetchone()[0],
            "sair": len({m["yazar_id"] for m in metinler.values()}),
            **{k: [{"id": d, "sayi": n} for d, n in sorted(v.items(), key=lambda x: -x[1])] for k, v in say.items()}}


def sayfa_ara(db, metin, sayfa=1, **secim):
    """Beyit sayfasının araması: sonuçlar, süzgeçler, adı uyan şiir ve şairler, eski karşılıklar."""
    yanit = ara(db, metin, sayfa=sayfa, **secim)
    if sayfa == 1 and metin.strip():
        yanit["siirler"], yanit["sairler"] = siir_bul(db, metin)
        yanit["esler"] = es_anlamlilar(db, metin)
    yanit["anlamsal"] = anlam.hazir()
    return yanit


# ---------------- Tek beyit ----------------
def beyit(db, bid):
    """Beytin ayrıntısı: öncesi ve sonrası, kelime kelime açıklaması, benzer beyitler."""
    from . import cozumleme
    s = _birim(db, bid)
    if not s:
        return None
    metinler = _metinler(db)
    k = _kart(db, s, metinler)
    komsu = lambda kosul, sira: [r[0] for r in db.execute(  # noqa: E731
        f"SELECT metin FROM satir WHERE metin_id=? AND sira {kosul} ORDER BY sira {sira} LIMIT 4", (s["metin_id"],))]
    k["once"] = komsu(f"< {int(s['sira'])}", "DESC")[::-1]
    k["sonra"] = komsu(f">= {int(s['sira'] + s['boy'])}", "ASC")
    k["cozumleme"] = cozumleme.cozumle(db, " / ".join(d["metin"] for d in k["dizeler"]))
    k["mazmunlar"] = mazmun.bul(s["duz"].replace("/", " ").split(), _ekli_mi, metinler[s["metin_id"]]["gelenek"]) if s["nazim"] else []
    k["benzer"] = benzer_beyitler(db, bid)
    return k


def benzer_beyitler(db, bid, n=5):
    """Aynı söyleyişe ya da anlama yakın beyitler. Anlam dizini varsa dizelerin vektörleriyle (model yüklenmez), yoksa ortak
    seyrek kelimelerle."""
    s = _birim(db, bid)
    metinler = _metinler(db)
    yid = metinler[s["metin_id"]]["yazar_id"]
    bulunan = []
    if anlam.hazir():
        ids = [r[0] for r in db.execute("SELECT id FROM satir WHERE metin_id=? AND sira>=? AND sira<?", (s["metin_id"], s["sira"], s["sira"] + s["boy"]))]
        for sid, p in anlam.benzer_kimlik(ids, "satir", 40):
            r = db.execute("SELECT metin_id, sira FROM satir WHERE id=?", (sid,)).fetchone()
            b = r and _satir_birimi(db, r[0], r[1])
            if b:
                bulunan.append({**b, "kapsama": p, "puan": p})
    if not bulunan:
        jet = [j for j in dict.fromkeys(s["duz"].split()) if len(j) >= 4]
        sayi = {j: (db.execute("SELECT sayi FROM beyit_kelime WHERE kelime=?", (j,)).fetchone() or [0])[0] for j in jet}
        seyrek = sorted((j for j in jet if 1 < sayi[j] <= 600), key=lambda j: sayi[j])[:6]
        if seyrek:
            coz = {"kelimeler": [{"sec": [j], "bas": False} for j in seyrek], "haric": [], "tam": []}
            q = _Sorgu(db, coz, metinler)
            q.esik = lambda: 0.3
            bulunan = [x for x in q.bul() if x["metinde"] >= 2 and x["nazim"] >= s["nazim"]]  # şiire düzyazı benzer diye gösterilmez
    gorulen, out = {s["duz"]}, []
    for x in sorted(bulunan, key=lambda x: -x["puan"]):
        if x["metin_id"] == s["metin_id"] or x["duz"] in gorulen or (metinler[x["metin_id"]]["yazar_id"] == yid and x["puan"] > 0.985):
            continue
        gorulen.add(x["duz"])
        out.append(_kart(db, x, metinler))
        if len(out) >= n:
            break
    return out


def rastgele(db, donem="", gelenek=""):
    """Rastgele bir beyit (şiirden, orta uzunlukta)."""
    metinler = _metinler(db)
    en = db.execute("SELECT max(id) FROM beyit").fetchone()[0]
    import random
    for _ in range(400):
        s = _birim(db, random.randint(1, en))
        if not s or not s["nazim"] or not 2 <= s["boy"] <= 4:
            continue
        m = metinler[s["metin_id"]]
        dizeler = [d.split() for d in s["duz"].split(" / ")]
        if (donem and m["donem"] != donem) or (gelenek and m["gelenek"] != gelenek) or not all(3 <= len(d) <= 12 for d in dizeler):
            continue
        return _kart(db, s, metinler)
    return None


def beyit_satirlari(db, metin_id, kita, sira):
    """Satırın içinde bulunduğu beyit: dizin birimindeki ikili (tek kalan satır tek döner)."""
    b = _satir_birimi(db, metin_id, sira)
    ilk = sira - (sira - b["sira"]) % 2 if b and b["nazim"] else sira
    son = min(ilk + 1, b["sira"] + b["boy"] - 1) if b else sira
    return db.execute("SELECT id, sira, metin, ceviri, eski_yazi FROM satir WHERE metin_id=? AND sira BETWEEN ? AND ? ORDER BY sira",
                      (metin_id, ilk, max(ilk, son))).fetchall()
