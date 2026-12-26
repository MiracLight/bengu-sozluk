"""Bengü — beyit dizini: arama birimleri (beyit, dörtlük, bent, düzyazı parçası) ve onların tam metin dizini.

Veritabanı kurulurken bir kez çalışır (araclar/aktar.py → kur). Aramada tek tek satırlar yerine hazır beyitler
okunur; böylece kelimeleri iki dizeye dağılmış beyitler de bulunur ve arama milisaniyeler sürer.

Tablolar:
  beyit        : metin_id, ilk satırın sırası, satır sayısı, şiir mi (1) düzyazı mı (0), sade metin, (varsa) çeviri metni
  beyit_fts    : asil (sade metin) | kunye (şair, şiir ve eser adı) | ceviri (Orhun: Türkiye Türkçesi çevirisi)
  beyit_kelime : derlemdeki kelimeler, sıklıkları ve ses anahtarı. Aranan kelimenin çekimli, eski yazımlı ve yanlış hatırlanan
                 biçimleri burada bulunur (derlem.genislet), sonra beyitlerde yalnız gerçekten geçen biçimler aranır
  beyit_kok    : sözlük biçimi → derlemde geçen çekimli biçim (gönül → gönlümü)
  beyit_son    : dize sonları ters çevrilmiş olarak (kafiye / redif araması: "…yâre" ile biten dizeler)
  siir_vezni   : cekirdek/siir.py varsa şiirin vezni ya da hece ölçüsü
"""
import functools
import re

from .normal import ascii_, normal

SEMA = """
CREATE TABLE beyit (id INTEGER PRIMARY KEY, metin_id INTEGER, sira INTEGER, boy INTEGER, nazim INTEGER, duz TEXT, ceviri TEXT);
CREATE VIRTUAL TABLE beyit_fts USING fts5(asil, kunye, ceviri, content='', tokenize='unicode61 remove_diacritics 2');
CREATE TABLE beyit_kelime (id INTEGER PRIMARY KEY, kelime TEXT, sayi INTEGER, ses TEXT);
CREATE VIRTUAL TABLE beyit_kelime_fts USING fts5(kelime, content='', tokenize='trigram');
CREATE TABLE beyit_kok (kok TEXT, kelime TEXT);
CREATE TABLE beyit_son (ters TEXT, beyit_id INTEGER, dize INTEGER);
CREATE TABLE siir_vezni (metin_id INTEGER PRIMARY KEY, tur TEXT, ad TEXT, guven REAL);
"""
DIZINLER = """
CREATE INDEX i_beyit_metin ON beyit(metin_id, sira);
CREATE UNIQUE INDEX i_beyit_kelime ON beyit_kelime(kelime);
CREATE INDEX i_beyit_ses ON beyit_kelime(ses);
CREATE INDEX i_beyit_kok ON beyit_kok(kok);
CREATE INDEX i_beyit_son ON beyit_son(ters);
CREATE INDEX i_siir_vezni ON siir_vezni(ad);
"""
TABLOLAR = ("beyit", "beyit_fts", "beyit_kelime", "beyit_kelime_fts", "beyit_kok", "beyit_son", "siir_vezni")
SON_UZUNLUK = 32  # dize sonu dizininde tutulan harf sayısı
EN_BUYUK_BENT = 5  # bu kadar dizelik kıta (dörtlük, bent) bütün gösterilir; daha uzunu beyit beyit bölünür

_AYIRICI = re.compile(r"[^a-z0-9]+")


def jetonlar(s):
    """Sade kelimeler: "Dil-i nâşâdı" → ["dili", "nasadi"]. normal() tireyi ve kesmeyi kaldırdığı için tamlama eki bitişir."""
    return [j for j in _AYIRICI.split(ascii_(s)) if j]


_KATLA = str.maketrans({"u": "i", "o": "i", "e": "i", "d": "t", "b": "p", "g": "k", "q": "k", "w": "v", "x": "k"})
_TEKRAR = re.compile(r"(.)\1+")


@functools.lru_cache(maxsize=200_000)
def ses_anahtari(k):
    """Aynı kelimenin eski ve yeni yazılışlarını birleştiren kaba ses anahtarı: oglı = oğlu, etdüm = ettim, olub = olup,
    göñül = gönül, gice = gece, virmek = vermek. Farklı kelimeler de aynı anahtara düşebilir (kul, kıl); bu yüzden yalnız
    aday bulur, yakınlık ayrıca ölçülür (derlem.yakinlik)."""
    return _TEKRAR.sub(r"\1", k.replace("ng", "n").translate(_KATLA)) or k


def _birimler(satirlar):
    """Bir metnin satırlarından arama birimleri: [(ilk_sira, boy), …]. satirlar: [(sira, kita)], sıralı.
    2-5 dizelik kıta bütün, daha uzunu ikişer ikişer; art arda gelen tek dizelik kıtalar (her dizesi ayrı yazılmış beyitler)
    ikişer birleştirilir."""
    kitalar = []
    for sira, kita in satirlar:
        if kitalar and kitalar[-1][0] == kita:
            kitalar[-1][1].append(sira)
        else:
            kitalar.append((kita, [sira]))
    out, i = [], 0
    while i < len(kitalar):
        siralar = kitalar[i][1]
        if len(siralar) == 1:
            if i + 1 < len(kitalar) and len(kitalar[i + 1][1]) == 1:
                out.append((siralar[0], 2))
                i += 2
                continue
            out.append((siralar[0], 1))
        elif len(siralar) <= EN_BUYUK_BENT:
            out.append((siralar[0], len(siralar)))
        else:
            for j in range(0, len(siralar), 2):
                out.append((siralar[j], min(2, len(siralar) - j)))
        i += 1
    return out


def kunye_jetonlari(yazar, sayfa, eser):
    return list(dict.fromkeys(jetonlar(f"{yazar} {(sayfa or '').split('/')[-1]} {eser or ''}")))


def nazim_mi(metinler):
    """Sayfa şiir mi? Dizeler kısadır; düzyazıda satırlar cümle uzunluğundadır."""
    boylar = sorted(len(m) for m in metinler)
    return bool(boylar) and boylar[len(boylar) // 2] <= 62 and boylar[int(len(boylar) * 0.9)] <= 95


VEZIN_ORNEK, VEZIN_ESIK = 20, 0.4  # vezin ilk 20 dizeden belirlenir; güveni düşük olan yazılmaz


def kur(db, vezin=None):
    """Dizini baştan kurar. vezin: siir.siir_vezni (varsa). Döner: birim sayısı."""
    for t in TABLOLAR:
        db.execute(f"DROP TABLE IF EXISTS {t}")
    db.executescript(SEMA)
    koken = {}
    for form, lem in db.execute("SELECT norm, lemma FROM cekim"):
        if " " not in lem:
            koken.setdefault(ascii_(form), set()).add(ascii_(lem).replace(" ", ""))
    yazar = {r[0]: f"{r[1] or ''} {r[2] or ''}" for r in db.execute("SELECT id, ad, gorunen FROM yazar")}
    kelime, bid = {}, 0
    beyitler, dizin, sonlar, vezinler = [], [], [], []
    for mid, yid, eser, sayfa in db.execute("SELECT id, yazar_id, eser, sayfa FROM metin ORDER BY id").fetchall():
        satirlar = db.execute("SELECT sira, kita, metin, ceviri FROM satir WHERE metin_id=? ORDER BY sira", (mid,)).fetchall()
        metin = {r[0]: r[2] for r in satirlar}
        cevirili = any(r[3] for r in satirlar)
        nazim = int(nazim_mi(list(metin.values())) or cevirili)
        kunye = kunye_jetonlari(yazar.get(yid, ""), sayfa, eser)
        # Düzyazıda her satır kendi başına bir parçadır
        birim = _birimler([(r[0], r[1]) for r in satirlar]) if nazim else [(r[0], 1) for r in satirlar]
        for ilk, boy in birim:
            bid += 1
            dizeler = [jetonlar(metin[s]) for s in range(ilk, ilk + boy) if s in metin]
            ceviri = [j for r in satirlar if r[3] and ilk <= r[0] < ilk + boy for j in jetonlar(r[3])] if cevirili else []
            for j in {j for d in dizeler for j in d} | set(ceviri):
                kelime[j] = kelime.get(j, 0) + 1
            beyitler.append((bid, mid, ilk, boy, nazim, " / ".join(" ".join(d) for d in dizeler), " ".join(ceviri) or None))
            dizin.append((bid, " ".join(" ".join(d) for d in dizeler), " ".join(kunye), " ".join(ceviri)))
            if nazim:
                sonlar += [(" ".join(d)[::-1][:SON_UZUNLUK], bid, i) for i, d in enumerate(dizeler) if d]
        if vezin and nazim and len(satirlar) >= 4 and not cevirili:
            v = vezin([r[2] for r in satirlar[:VEZIN_ORNEK]])
            if v and v.get("tur") in ("aruz", "hece") and float(v.get("guven") or 0) >= VEZIN_ESIK:
                vezinler.append((mid, v["tur"], v["ad"], round(float(v.get("guven") or 0), 3)))
    db.executemany("INSERT INTO beyit VALUES (?,?,?,?,?,?,?)", beyitler)
    db.executemany("INSERT INTO beyit_fts(rowid, asil, kunye, ceviri) VALUES (?,?,?,?)", dizin)
    db.executemany("INSERT INTO beyit_son VALUES (?,?,?)", sonlar)
    db.executemany("INSERT INTO siir_vezni VALUES (?,?,?,?)", vezinler)
    kelimeler = [(i, k, n, ses_anahtari(k)) for i, (k, n) in enumerate(sorted(kelime.items()), 1)]
    db.executemany("INSERT INTO beyit_kelime VALUES (?,?,?,?)", kelimeler)
    db.executemany("INSERT INTO beyit_kelime_fts(rowid, kelime) VALUES (?,?)", [(k[0], k[1]) for k in kelimeler if len(k[1]) >= 4])
    db.executemany("INSERT INTO beyit_kok VALUES (?,?)", sorted({(x, k) for k in kelime for x in koken.get(k, ()) if x != k}))
    db.executescript(DIZINLER)
    db.execute("INSERT INTO beyit_fts(beyit_fts) VALUES ('optimize')")
    db.execute("INSERT INTO beyit_kelime_fts(beyit_kelime_fts) VALUES ('optimize')")
    return bid


def var(db):
    return bool(db.execute("SELECT 1 FROM sqlite_master WHERE name='beyit_fts'").fetchone())
