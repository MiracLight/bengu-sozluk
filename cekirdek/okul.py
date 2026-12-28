"""Bengü — Okul kipi: sınıf ve ortak bilgisayarlar için güvenli ayarlar.

Açıkken Bengü internete hiç çıkmaz (araştırma, yapay zekâ, web araması ve sürüm denetimi kapalıdır), kaba ve müstehcen sözlük
kayıtları gizlenir. "Ortak bilgisayar" seçeneğiyle Defterim ve geçmiş diske yazılmaz, Bengü kapanınca silinir.

İki yoldan açılır:
  * Ayarlar sayfasından (yalnız o kullanıcı için, istenince kapatılır),
  * Bengu.exe'nin yanındaki okul.json ile (bilişim öğretmeni kurar; Ayarlar'dan değiştirilemez):
        {"okul_kipi": true, "ortak_bilgisayar": true}

Süzgeç: gizlenen kayıtlar veritabanından silinmez. Bağlantı kurulurken aynı adlı geçici görünümler (TEMP VIEW) tanımlanır; böylece
arama, madde, öneri, çeviri ve Rehber sorgularının hiçbiri değişmeden süzülmüş veriyi görür. Bilimsel terimler (anatomi, tıp),
hayvan adları ve edebî metinlerin kendisi (tanık dizeleri) süzülmez.
"""
import json
import os
import re
import sys
import threading
from pathlib import Path

DOSYA = Path(os.environ.get("BENGU_OKUL") or (Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent) / "okul.json")
_kilit = threading.Lock()
_durum = None
_gizli = {}  # veritabanı yolu -> gizlenecekler()

# Yalnız açıkça kaba sözler, çekimleriyle açık açık sayılır: "bok" ile başlayan her kelime (boks, bokeh) ya da "göt" ile başlayan
# (Göttingen, götürmek) kaba değildir. Başka anlamı da olanlar (kahpe, kaltak: eyer, piç: aşısız ağaç) kaynağın kaba konuşma
# etiketine bırakılır; o zaman yalnız etiketli anlam gizlenir.
_KOK = (r"(?:sik(?:|i|in|e|im|tir\w*|mek\w*|me|ici|ilmek|ilme|iş|işmek|işme|iyor|erim|eyim|iyim|ik|ilmiş|ko|im|imde|inde|ini|im\w*k|tiği\w*|ip|miyor\w*)"
        r"|am(?:cık|cığ[ıa]?|ına ko\w*|lamak)|(?:ananın|bir) amı|am yalamak|amk|amq|mq"
        r"|göt(?:|ü|üm|ün|üne|ünü|ünün|ünden|ten|te|e|lek|leklik|veren|verenlik|oş|çü|lü|süz|lük)|yarra(?:k|ğı|ğa|ğını|ğımı|klı|m)|yarak kürek|dalyarak\w*"
        r"|taşak(?:|lı|sız|ları|lar)|taşağ(?:ı|a|ını)|orospu\w*|puşt(?:|luk|u|lar)|ibne(?:|lik|ler|si)|pezeven[kg]\w*|gavat(?:|lık)|kavat(?:|lık)"
        r"|dümbük(?:|lük)|godoş(?:|luk)|deyyus(?:|luk)|kulampara(?:|lık)|oğlancı(?:|lık)"
        r"|(?<!demir )bok(?! böce| choy)(?:|u|un|unu|una|unda|tan|a|lu|luk|lar|ları|lamak|lama|lanmak)|s[ıi]ç(?:mak|ma|tı|ar)|osur(?:mak|uk|uklu|ma|gan|tmak))")
_INGILIZCE = r"\w*fuck\w*|shit|\w*whore\w*|cunt|bitch"
KABA = re.compile(rf"(?<!\w){_KOK}(?!\w)|\b(?:{_INGILIZCE})\b|\(kaba\)")  # "(kaba)": Bengü'nün kendi açıklamalarındaki işaret
_ADAY = ("sik* OR amcik OR amcig* OR amina OR got* OR yarrak* OR yarrag* OR dalyarak* OR tasak* OR tasag* OR orospu* OR pust* OR ibne* "
         "OR pezeven* OR gavat* OR kavat* OR dumbuk* OR godos* OR deyyus* OR kulampara* OR oglanci* OR bok* OR sicma* OR sict* OR sicar "
         "OR osur* OR amlamak OR yalamak OR amk OR amq OR mq OR yarram OR ami OR yarak OR kaba OR fuck* OR motherfuck* OR goatfuck* "
         "OR shit OR whore* OR cunt OR bitch OR porno* OR erotik OR hentai OR fisting OR milf OR vibrator* OR dildo OR seks OR bdsm")  # tam metin dizini kelimeleri şapkasız ve noktasız tutar ("ı" dışında)
# Ansiklopedi maddelerinde kaba söz aranmaz (kişi, yer, eser adıdır); yalnız müstehcen konular gizlenir
_MUSTEHCEN = re.compile(r"porno|erotik film|seks oyunca|hentai|\bfuck\b|\bfisting\b|\bmilf\b|vibratör|\bdildo|\bbdsm\b|ereksiyon halkası"
                        r"|(?:meme|bacak arası cinsel) ilişkisi?\b|testis işkencesi|(?:oral|anal|grup) seks|seks pozisyon")
_KABA_ETIKET = re.compile(r"kaba konuşma|hakaret|aşağılayıcı|küfür|müstehcen|porno|BDSM|erotik")
_ARGO_ETIKET = re.compile(r"cinsel|üreme|anatomi|organ|LGBT|fahişelik")  # "argo" ile birlikteyse; tek başına tıp, hukuk, biyoloji terimidir


_BILIM = re.compile(r"anatomi|fizyoloji|mantar|tıp")  # "anüs", "dışkı" gibi maddeler tanımında kaba bir eş anlam geçse de kalır
_SERBEST = {"defol", "defolma", "defolmak"}  # kaynakta "kaba konuşma" etiketli, sınıfta sakıncasız


def _kucuk(s):
    return (s or "").replace("İ", "i").replace("I", "ı").lower().translate(str.maketrans("âîûāēīōū", "aiuaeiou"))


class Kapali(OSError):
    """Okul kipi açıkken internete çıkılmak istendi (ağ hatası gibi ele alınır)."""


def politika():
    """okul.json: {okul_kipi, ortak_bilgisayar} ya da dosya yoksa None. Bozuk dosya güvenli yana sayılır: kip açık."""
    try:
        d = json.loads(DOSYA.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        d = {}
    d = d if isinstance(d, dict) else {}
    return {"okul_kipi": bool(d.get("okul_kipi", True)), "ortak_bilgisayar": bool(d.get("ortak_bilgisayar", False))}


def durum():
    """{acik, ortak, kilitli}: kilitli ise ayarı okul.json belirler. Ayar değişince yenile() çağrılır."""
    global _durum
    if _durum is None:
        from . import yapay
        kural = politika()
        a = kural or yapay.ham()
        _durum = {"acik": bool(a.get("okul_kipi")), "ortak": bool(a.get("ortak_bilgisayar")), "kilitli": kural is not None}
    return _durum


def acik():
    return durum()["acik"]


def ortak():
    return durum()["ortak"]


def yenile():
    global _durum
    _durum = None


def kaba_mi(s):
    return bool(KABA.search(_kucuk(s)))


def gizlenecekler(db):
    """(kayıtlar, anlamlar, örnekler): gizlenecek kayıt kimlikleri, (kayıt, anlam sırası) çiftleri ve örnek satırları.
    Başlığı kaba olan ya da bütün anlamları gizlenen kayıt tümüyle gizlenir. Adaylar tam metin dizininden bulunur; bütün
    sözlük taranmaz (~0,3 sn)."""
    kayit, anlam = set(), set()
    aday = {r[0] for r in db.execute("SELECT rowid FROM main.kayit_fts WHERE kayit_fts MATCH ?", (_ADAY,))}
    etiketli = {}
    for kid, sira, etiket in db.execute("SELECT kayit_id, sira, etiket FROM main.anlam WHERE etiket IS NOT NULL AND etiket<>''"):
        if _KABA_ETIKET.search(etiket) or ("argo" in etiket and _ARGO_ETIKET.search(etiket)):
            etiketli.setdefault(kid, set()).add(sira)
    for kid in aday | set(etiketli):
        k = db.execute("SELECT baslik, sinif FROM main.kayit WHERE id=?", (kid,)).fetchone()
        if not k or k[0] in _SERBEST:
            continue
        if k[1] and k[1] != "lehçe":
            ilk = db.execute("SELECT metin FROM main.anlam WHERE kayit_id=? ORDER BY sira LIMIT 1", (kid,)).fetchone()
            if _MUSTEHCEN.search(_kucuk(k[0]) + " " + _kucuk(ilk and ilk[0])):
                kayit.add(kid)
            continue
        if kaba_mi(k[0]) or _kucuk(k[0]).startswith("porno"):
            kayit.add(kid)
            continue
        hepsi = db.execute("SELECT sira, metin, etiket FROM main.anlam WHERE kayit_id=?", (kid,)).fetchall()
        kotu = {s for s, m, e in hepsi if s in etiketli.get(kid, ()) or (kaba_mi(m) and not _BILIM.search(e or ""))}
        if hepsi and len(kotu) == len({s for s, _, _ in hepsi}):
            kayit.add(kid)
        else:
            anlam.update((kid, s) for s in kotu)
    ornek = {r[0] for r in db.execute("SELECT rowid, metin, aciklama FROM main.ornek") if kaba_mi(r[1]) or kaba_mi(r[2])}
    return kayit, anlam, ornek


def suz(db):
    """Bağlantıya süzgeci kurar. Sorgular tablo adını önce geçici şemada aradığından `kayit`, `anlam`, `ornek` ve `ilgili` artık
    aynı adlı süzülmüş görünümlerdir. Bağlantı "query_only" yapılmadan önce çağrılmalıdır."""
    yol = db.execute("PRAGMA database_list").fetchone()[2]
    with _kilit:
        if yol not in _gizli:
            _gizli[yol] = gizlenecekler(db)
        kayit, anlam, ornek = _gizli[yol]
    db.executescript("""
        CREATE TEMP TABLE gizli_kayit (id INTEGER PRIMARY KEY);
        CREATE TEMP TABLE gizli_anlam (kayit_id INTEGER, sira INTEGER, PRIMARY KEY (kayit_id, sira)) WITHOUT ROWID;
        CREATE TEMP TABLE gizli_ornek (id INTEGER PRIMARY KEY);""")
    db.executemany("INSERT INTO temp.gizli_kayit VALUES (?)", [(k,) for k in kayit])
    db.executemany("INSERT INTO temp.gizli_anlam VALUES (?,?)", list(anlam))
    db.executemany("INSERT INTO temp.gizli_ornek VALUES (?)", [(o,) for o in ornek])
    db.create_function("kaba_mi", 1, kaba_mi, deterministic=True)
    db.executescript("""
        CREATE TEMP VIEW kayit AS SELECT * FROM main.kayit WHERE id NOT IN (SELECT id FROM temp.gizli_kayit);
        CREATE TEMP VIEW anlam AS SELECT * FROM main.anlam a WHERE kayit_id NOT IN (SELECT id FROM temp.gizli_kayit)
            AND NOT EXISTS (SELECT 1 FROM temp.gizli_anlam g WHERE g.kayit_id=a.kayit_id AND g.sira=a.sira);
        CREATE TEMP VIEW ornek AS SELECT rowid AS rowid, * FROM main.ornek o WHERE kayit_id NOT IN (SELECT id FROM temp.gizli_kayit)
            AND rowid NOT IN (SELECT id FROM temp.gizli_ornek)
            AND NOT EXISTS (SELECT 1 FROM temp.gizli_anlam g WHERE g.kayit_id=o.kayit_id AND g.sira=o.anlam_sira);
        CREATE TEMP VIEW ilgili AS SELECT * FROM main.ilgili WHERE kayit_id NOT IN (SELECT id FROM temp.gizli_kayit) AND NOT kaba_mi(baslik);""")
    db.commit()
