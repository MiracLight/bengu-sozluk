"""Bengü — veri aktarımı.

Ham kaynakları (veri/ham) okuyup tek bir SQLite veritabanı üretir: veri/bengu.db

Kaynaklar:
  bengu        Bengü derlemesi (veri/derleme/*.json) — elle hazırlanan, tanıklı maddeler
  trwikt       Türkçe Vikisözlük (kaikki.org çıkarımı) — Türkçe ve Osmanlıca maddeler, CC BY-SA
  enwikt-ota   İngilizce Vikisözlük, Osmanlı Türkçesi — Arap harfli yazılış ve köken, CC BY-SA
  enwikt-otk   İngilizce Vikisözlük, Eski Türkçe — Göktürk harfli maddeler, CC BY-SA
  enwikt-ceviri, vikipedi   araclar/aktar_ek.py (İngilizce Vikisözlük çeviri kutuları, Türkçe Vikipedi), CC BY-SA

Kullanım:  python araclar/aktar.py
"""
import gzip
import json
import math
import re
import sqlite3
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "araclar"))
import aktar_ek  # noqa: E402
import dogruluk  # noqa: E402
import guven  # noqa: E402
import ozgun_havuz  # noqa: E402
from cekirdek.normal import kucuk, normal, ascii_, arap_normal, tanim_parcalari, metin_onar, tanim_onar, zayif_anlam, karsilik_mi  # noqa: E402
import beyit_dizini  # noqa: E402 — araclar/beyit_dizini.py

sys.stdout.reconfigure(encoding="utf-8")
HAM = KOK / "veri" / "ham"
DERLEME = KOK / "veri" / "derleme"
HEDEF = KOK / "veri" / "bengu.db"

SEMA = """
CREATE TABLE kaynak (id TEXT PRIMARY KEY, ad TEXT, kisa TEXT, lisans TEXT, url TEXT, aciklama TEXT, sira INTEGER);
CREATE TABLE kayit (
  id INTEGER PRIMARY KEY, baslik TEXT NOT NULL, norm TEXT NOT NULL, ascii TEXT NOT NULL,
  dil TEXT NOT NULL,            -- tr | ota | otk | lhc (Türk lehçeleri; lehçenin adı koken_ayrinti ve tanım etiketinde)
  tur TEXT NOT NULL,            -- kelime | tamlama | söz öbeği | deyim | atasözü | sanat | özel ad | ek | kısaltma
  soz_turu TEXT,                -- kaynaktaki sözcük türü (Ad, Eylem, …)
  koken TEXT,                   -- T | Ar | Fa | Bt (Batı dilleri) | Diğer
  koken_ayrinti TEXT,
  osmanli TEXT, ceviri TEXT, eski_yazi TEXT,
  kaynak_id TEXT NOT NULL REFERENCES kaynak(id),
  aciklama_dili TEXT DEFAULT 'tr',  -- tanımlar İngilizceyse 'en'
  alt_tur TEXT,                    -- sanat / terim alt başlığı
  sinif TEXT,                      -- ansiklopedik maddeler: kavram | canlı | kişi | eser | kurum | yapı | yer; ayrıca lehçe
  kaynak_sayfa TEXT                -- maddenin kaynaktaki sayfa adı (Vikipedi)
);
CREATE TABLE kayit_donem (kayit_id INTEGER, donem TEXT);
CREATE TABLE anlam (kayit_id INTEGER, sira INTEGER, metin TEXT, etiket TEXT);
CREATE TABLE ornek (kayit_id INTEGER, anlam_sira INTEGER, metin TEXT, aciklama TEXT, ref TEXT,
                    yazar TEXT, eser TEXT, yuzyil TEXT, kaynak_turu TEXT);
CREATE TABLE ilgili (kayit_id INTEGER, baslik TEXT, tip TEXT);
CREATE TABLE cekim (norm TEXT, lemma TEXT);
CREATE TABLE yazar (id TEXT PRIMARY KEY, ad TEXT, gorunen TEXT, yasam TEXT, donem TEXT, gelenek TEXT, tur TEXT, biyografi TEXT);
CREATE TABLE eser (yazar_id TEXT, sira INTEGER, ad TEXT, tarih TEXT, tur TEXT, notu TEXT);
CREATE TABLE bilgi (anahtar TEXT PRIMARY KEY, deger TEXT);
CREATE TABLE ingilizce (tr_norm TEXT, en TEXT);          -- Türkçe kelimenin İngilizce karşılıkları (köprü için)
CREATE TABLE osmanli_dizin (ar_norm TEXT, kayit_id INTEGER); -- Arap harfiyle arama
CREATE TABLE karsilik (tr_norm TEXT, kayit_id INTEGER, puan REAL, yol TEXT, bonus REAL DEFAULT 0);  -- Günümüz Türkçesi → Osmanlıca
-- Tanık metin derlemi (Vikikaynak): eser sayfaları ve satırları
-- Telifli eserlerin kataloğu (yalnız künye; tam metin yok): eser adıyla arama ve Rehber'in doğrulaması için
CREATE TABLE katalog (id INTEGER PRIMARY KEY, yazar_id TEXT, ad TEXT, norm TEXT, ascii TEXT, tur TEXT, yil TEXT, kitap TEXT, notu TEXT);
CREATE TABLE metin (id INTEGER PRIMARY KEY, yazar_id TEXT, eser TEXT, sayfa TEXT, donem TEXT, gelenek TEXT, kaynak_id TEXT, url TEXT, tarih TEXT);
CREATE TABLE satir (id INTEGER PRIMARY KEY, metin_id INTEGER, sira INTEGER, kita INTEGER, metin TEXT, ceviri TEXT, eski_yazi TEXT);
CREATE TABLE satir_dizin (norm TEXT, satir_id INTEGER);
CREATE VIRTUAL TABLE satir_fts USING fts5(icerik, tokenize = 'unicode61 remove_diacritics 2');
CREATE VIRTUAL TABLE kayit_fts USING fts5(icerik, tokenize = 'unicode61 remove_diacritics 2');
"""
DIZINLER = """
CREATE INDEX i_kayit_norm ON kayit(norm);
CREATE INDEX i_kayit_ascii ON kayit(ascii);
CREATE INDEX i_kayit_sikisik ON kayit(replace(norm,' ',''));  -- yazılış eşleri: darbımesel = darb-ı mesel
CREATE INDEX i_kayit_tur ON kayit(tur);
CREATE INDEX i_kayit_sinif ON kayit(sinif);
CREATE INDEX i_donem ON kayit_donem(donem, kayit_id);
CREATE INDEX i_donem_k ON kayit_donem(kayit_id);
CREATE INDEX i_anlam ON anlam(kayit_id);
CREATE INDEX i_ornek ON ornek(kayit_id);
CREATE INDEX i_ornek_yazar ON ornek(yazar);
CREATE INDEX i_ilgili ON ilgili(kayit_id);
CREATE INDEX i_cekim ON cekim(norm);
CREATE INDEX i_ing ON ingilizce(tr_norm);
CREATE INDEX i_osm ON osmanli_dizin(ar_norm);
CREATE INDEX i_karsilik ON karsilik(tr_norm);
CREATE INDEX i_karsilik_k ON karsilik(kayit_id);
CREATE INDEX i_satir_dizin ON satir_dizin(norm);
CREATE INDEX i_satir_metin ON satir(metin_id, sira);
CREATE INDEX i_katalog_norm ON katalog(norm);
CREATE INDEX i_katalog_ascii ON katalog(ascii);
CREATE INDEX i_metin_eser ON metin(eser);
CREATE INDEX i_metin_yazar ON metin(yazar_id);
"""

KAYNAKLAR = [
    ("bengu", "Bengü Derlemesi", "Bengü", "Bengü", "", "Bengü'nün hazırladığı, tanıklı maddeler; uzman denetiminden geçmedi.", 0),
    ("bengu-ozgun", "Bengü özgün tanımları", "Bengü (özgün)", "CC BY-SA 4.0", "",
     "Telifli lügatlerin yerini alacak, Bengü'nün kendi tanımları: telifi dolmuş sözlüklere (Redhouse 1880, Steingass 1892, Youssouf 1890), "
     "açık sözlüklere ve edebî metinlerdeki kullanıma dayanarak yapay zekâ yardımıyla yazıldı; uzman denetiminden geçmedi.", 1),
    ("bengu-tanik", "Bengü tanık taraması", "Bengü (tanık)", "Kamu malı / CC BY-SA 4.0 (tanık metni)", "https://tr.wikisource.org",
     "Tanık derleminde geçip sözlükte bulunmayan, elle onaylanmış kelimeler: madde başı ve tanık satırı. "
     "Kısa açıklamalarını Bengü, yapay zekâ yardımıyla yazmıştır; uzman denetiminden geçmedi.", 7),
    ("trwikt", "Türkçe Vikisözlük", "Vikisözlük", "CC BY-SA 4.0", "https://tr.wiktionary.org",
     "Türkçe ve Osmanlıca maddeler; kaikki.org (wiktextract) çıkarımı.", 1),
    ("enwikt-ota", "İngilizce Vikisözlük — Osmanlı Türkçesi", "Wiktionary (ota)", "CC BY-SA 4.0", "https://en.wiktionary.org",
     "Arap harfli yazılış, köken ve İngilizce açıklamalar; kaikki.org çıkarımı.", 2),
    ("enwikt-otk", "İngilizce Vikisözlük — Eski Türkçe", "Wiktionary (otk)", "CC BY-SA 4.0", "https://en.wiktionary.org",
     "Göktürk harfli maddeler ve İngilizce açıklamalar; kaikki.org çıkarımı.", 3),
    ("enwikt-tr", "İngilizce Vikisözlük — Türkçe", "Wiktionary (tr)", "CC BY-SA 4.0", "https://en.wiktionary.org",
     "Türkçe Vikisözlük'te bulunmayan kelimeler; köken ve Osmanlıca yazılış bilgisi; kaikki.org çıkarımı.", 6),
    ("vikikaynak", "Türkçe Vikikaynak", "Vikikaynak", "Kamu malı / CC BY-SA 4.0", "https://tr.wikisource.org",
     "Tanık metin derlemi: kamu malı edebî eserler (Orhun Yazıtları, Dede Korkut, Divan, Halk ve Tekke şiiri, Tanzimat sonrası; "
     "anonim türkü, mani, ağıt, masal, Nasreddin Hoca fıkraları). "
     "Yalnız ölümünün üzerinden 70 yıl geçmiş yazarlar alınmıştır.", 4),
    ("vikisoz", "Türkçe Vikisöz", "Vikisöz", "CC BY-SA 4.0", "https://tr.wikiquote.org",
     "“Türkçe atasözleri” listelerinden, başka kaynakta bulunmayan atasözü ve deyimler. "
     "Listelerde açıklama yoktur; açıklamaları Bengü, yapay zekâ yardımıyla yazmıştır; uzman denetiminden geçmedi.", 5),
    ("devellioglu", "Ferit Devellioğlu, Osmanlıca-Türkçe Ansiklopedik Lûgat — kelime listesi", "Devellioğlu (liste)",
     "Yalnız madde başı", "",
     "Bengü'de başka kaynakta bulunmayan kelime ve tamlamaların BAŞLIKLARI, köken ve sözcük türü etiketleriyle. "
     "Kısa açıklamalar Lûgat'tan alınmamış, Bengü tarafından yapay zekâ yardımıyla yazılmıştır; uzman denetiminden geçmedi. Başlıklar taranmış metinden "
     "otomatik çıkarıldığından yazım hataları olabilir.", 8),
    ("kanar", "Mehmet Kanar, Osmanlı Türkçesi Sözlüğü", "Kanar", "Telif hakkı eser sahibine aittir", "",
     "Osmanlıca kelime ve deyimlerin anlamları, Arap harfli yazılışları ve kökenleri: anlamı başka kaynakta olmayan "
     "maddeler ve diğer tanımlara yeni bir şey ekleyenler. "
     "PDF metninden otomatik aktarıldı (araclar/lugat_derle.py); satır kaymaları ve yazım hataları sonradan düzeltildi.", 9),
    ("devellioglu-tanim", "Ferit Devellioğlu, Osmanlıca-Türkçe Ansiklopedik Lûgat — tanımlar", "Devellioğlu",
     "Telif hakkı eser sahibine aittir", "",
     "Osmanlıca kelime ve tamlamaların anlamları: anlamı başka kaynakta olmayan maddeler ve diğer tanımlara yeni bir "
     "şey ekleyenler. Taranmış metinden otomatik "
     "aktarıldı (araclar/lugat_derle.py), tarama (OCR) hataları sonradan düzeltildi; tek tük yazım hatası kalmış olabilir.", 10),
    ("redhouse1890", "Redhouse, A Turkish and English Lexicon (1890)", "Redhouse 1890", "Kamu malı",
     "https://archive.org/details/redhouse-a-turkish-and-english-lexicon-1890",
     "Diğer kaynaklarda bulunmayan, edebî metinlerde geçen Osmanlıca kelimeler. Taranmış sayfalardan iki bağımsız okumayla "
     "aktarıldı; yalnız iki okumanın uyuştuğu maddeler alındı. İngilizce açıklamalar özgün hâliyle verilir.", 7),
    ("enwikt-ceviri", "İngilizce Vikisözlük — çeviri kutuları", "Wiktionary (çeviri)", "CC BY-SA 4.0", "https://en.wiktionary.org",
     "İngilizce maddelerin altındaki Türkçe ve Osmanlıca karşılıklar: başka kaynakta maddesi bulunmayan kelime ve söz öbekleri. "
     "Anlam, aynı kutudaki Türkçe eş anlamlı ya da İngilizce karşılıktır; kaikki.org çıkarımı.", 11),
    ("vikipedi", "Türkçe Vikipedi", "Vikipedi", "CC BY-SA 4.0", "https://tr.wikipedia.org",
     "Bilim, sanat, din ve kültür kavramları, bitki ve hayvan adları, edebî eserler, yazar, sanatçı ve tarihî kişiler, yapılar ve yerler. "
     "Tanım, maddenin ilk cümlesidir (araclar/vikipedi.py).", 12),
]

TUR_ESLE = {"Deyim": "deyim", "Atasözü": "atasözü", "Özel ad": "özel ad", "Son ek": "ek", "Ön ek": "ek",
            "Kısaltma": "kısaltma", "Kısaltmalar": "kısaltma"}
ATLA_TUR = {"Yanlış", "Harf", "Sembol"}
BOZUK = re.compile(r"çevirisi gerekiyor|^\W+$")  # Vikisözlük şablon artıkları
IZAFET = re.compile(r"\S-[ıiuüyı]\s|\S-[ıiuü]$|\S-yi\s| ü | u |-ı |-i ")
ARAP = re.compile(r"[؀-ۿ]")
BATI = {"Fransızca", "İtalyanca", "İngilizce", "Almanca", "Latince", "Yunanca", "Eski Yunanca", "İspanyolca",
        "Portekizce", "Rusça", "Lehçe", "Macarca", "Felemenkçe", "Pontus Rumcası", "Bulgarca", "Sırpça"}
TURKCE = {"Eski Türkçe", "Ana Türkçe", "Osmanlı Türkçesi", "Eski Anadolu Türkçesi", "Türkçe", "Moğolca"}


def koken_bul(kategoriler):
    """'Arapça kökenli Türkçe sözcükler' gibi kategorilerden köken çıkarır."""
    diller = []
    for c in kategoriler:
        m = re.match(r"(.+?) kökenli (Türkçe|Osmanlı Türkçesi) sözcükler$", c)
        if m:
            diller.append(m.group(1))
    if not diller:
        return None, None
    ayr = ", ".join(dict.fromkeys(diller))
    if "Arapça" in diller:
        return "Ar", ayr
    if "Farsça" in diller:
        return "Fa", ayr
    if any(d in BATI for d in diller):
        return "Bt", ayr
    if all(d in TURKCE for d in diller):
        return "T", ayr
    return "Diğer", ayr


def koken_ing(ety):
    """İngilizce Vikisözlük etimoloji metninden köken."""
    if not ety:
        return None
    ilk = ety.split(".")[0]
    for anahtar, kod in (("Arabic", "Ar"), ("Persian", "Fa"), ("French", "Bt"), ("Italian", "Bt"),
                         ("Greek", "Bt"), ("Latin", "Bt"), ("Proto-Turkic", "T"), ("Old Anatolian Turkish", "T"),
                         ("Old Turkic", "T"), ("Inherited", "T")):
        if anahtar in ilk:
            return kod
    return None


def donemler(dil, koken, ayr):
    """Otomatik dönem ataması (kaba sezgisel; uzman düzeltmesine açık)."""
    if dil == "otk":
        return ["islam-oncesi"]
    if dil == "ota":
        return ["islami"]
    d = []
    if ayr and ("Eski Türkçe" in ayr or "Ana Türkçe" in ayr):
        d.append("islam-oncesi")
    if koken in ("Ar", "Fa") or (ayr and "Osmanlı Türkçesi" in ayr):
        d.append("islami")
    if koken == "Bt":
        d.append("bati")
    return d or ["gunumuz"]


def ref_ayir(ref):
    if not ref:
        return None, None
    p = [x.strip() for x in ref.split(",")]
    return p[0] or None, (p[1] if len(p) > 1 else None)


class Yazici:
    def __init__(self, db):
        self.db = db
        self.sayac = 0
        # veri/derleme/baslik_duzeltme.json: [kaynaktaki başlık, doğrusu, (gerekliyse) kaydın taşıması gereken yazılış]
        self.basliklar = {}
        yol = DERLEME / "baslik_duzeltme.json"
        for eski, yeni, *sart in json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else ():
            self.basliklar[eski] = (yeni, sart[0] if sart else None)

    def kayit(self, *, baslik, dil, tur, kaynak, soz_turu=None, koken=None, koken_ayrinti=None, osmanli=None,
              ceviri=None, eski_yazi=None, aciklama_dili="tr", anlamlar=(), ornekler=(), ilgililer=(), donem=(),
              sinif=None, kaynak_sayfa=None, fts_metin=None):
        # Kaynak artıkları (HTML varlıkları, yumuşak tire, viki parantezleri …) her kaynak için burada giderilir
        baslik = metin_onar(baslik) or baslik
        dogru, sart = self.basliklar.get(baslik, (None, None))
        if dogru and sart in (None, osmanli):
            if ARAP.search(baslik):  # Arap harfiyle yazılmış başlık, okunuşu başlık olunca yazılış alanına geçer
                osmanli = osmanli or baslik
            if ceviri == baslik:
                ceviri = dogru
            baslik = dogru
        anlamlar = [(m2, e) for m2, e in ((tanim_onar(metin_onar(m), kaynak == "vikipedi"), e) for m, e in anlamlar) if m2]
        ornekler = [(o[0], metin_onar(o[1]), metin_onar(o[2]), o[3], metin_onar(o[4]), metin_onar(o[5]), *o[6:])
                    for o in ornekler if metin_onar(o[1])]
        koken_ayrinti, ceviri = metin_onar(koken_ayrinti), metin_onar(ceviri)
        c = self.db.execute(
            "INSERT INTO kayit (baslik,norm,ascii,dil,tur,soz_turu,koken,koken_ayrinti,osmanli,ceviri,eski_yazi,kaynak_id,aciklama_dili,sinif,kaynak_sayfa)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (baslik, normal(baslik), ascii_(baslik), dil, tur, soz_turu, koken, koken_ayrinti, osmanli, ceviri,
             eski_yazi, kaynak, aciklama_dili, sinif, kaynak_sayfa))
        kid = c.lastrowid
        self.db.executemany("INSERT INTO kayit_donem VALUES (?,?)", [(kid, d) for d in dict.fromkeys(donem)])
        self.db.executemany("INSERT INTO anlam VALUES (?,?,?,?)", [(kid, i, m, e) for i, (m, e) in enumerate(anlamlar)])
        self.db.executemany("INSERT INTO ornek VALUES (?,?,?,?,?,?,?,?,?)", [(kid, *o) for o in ornekler])
        self.db.executemany("INSERT INTO ilgili VALUES (?,?,?)", [(kid, b, t) for b, t in ilgililer])
        metin = " ".join([baslik, ceviri or ""] + [m for m, _ in anlamlar] + [o[1] or "" for o in ornekler] +
                         [o[3] or "" for o in ornekler])
        self.db.execute("INSERT INTO kayit_fts(rowid, icerik) VALUES (?,?)", (kid, ascii_(fts_metin or metin)))
        self.sayac += 1
        return kid


def aktar_sanatlar(y: Yazici):
    """Edebî sanatlar, nazım biçimleri ve terimler (veri/derleme/sanatlar.json)."""
    liste = json.loads((DERLEME / "sanatlar.json").read_text(encoding="utf-8"))
    ad = {x["id"]: x["madde"] for x in liste}
    for x in liste:
        orn = []
        for o in x.get("ornekler", []):
            k = o.get("kurgu")
            orn.append((0, o["metin"], o.get("aciklama"), "Açıklayıcı örnek (Bengü; alıntı değildir)" if k else None,
                        None if k else o.get("yazar"), None if k else o.get("eser"), None, None))
        kid = y.kayit(baslik=x["madde"], dil="tr", tur=x["tur"], kaynak="bengu", koken=x.get("koken"), osmanli=x.get("osmanli"),
                      ceviri=x.get("ceviri"), anlamlar=[(a, None) for a in x["anlamlar"]], ornekler=orn,
                      ilgililer=[(a, "diğer adı") for a in x.get("diger_adlar") or []] +
                                [(ad[i], "ilgili") for i in x.get("ilgili") or [] if i in ad],
                      donem=x.get("donem") or ["islami"])
        y.db.execute("UPDATE kayit SET alt_tur=? WHERE id=?", (x.get("alt_tur"), kid))
    print(f"  Sanatlar ve terimler: {len(liste)} madde")


def aktar_derleme(y: Yazici, db):
    maddeler = json.loads((DERLEME / "maddeler.json").read_text(encoding="utf-8"))
    idden = {m["id"]: m["madde"] for m in maddeler}
    for m in maddeler:
        if m['tur'] == 'sanat':
            continue  # sanatlar.json'daki geniş maddesi kullanılır
        dil = "otk" if m["donem"] == ["islam-oncesi"] else "tr"
        yz = m.get("yazilis", {})
        ornekler = [(0, o["metin"], o.get("aciklama"), None, o["kaynak"]["yazar"], o["kaynak"]["eser"],
                     o["kaynak"]["yuzyil"], o["kaynak"]["tur"]) for o in m.get("ornekler", [])]
        ilg = [(t, "tamlama") for t in m.get("tamlamalar", [])] + [(d, "deyim") for d in m.get("deyimler", [])] + \
              [(idden[i], "ilgili") for i in m.get("ilgili", []) if i in idden]
        y.kayit(baslik=m["madde"], dil=dil, tur=m["tur"], kaynak="bengu", koken=m["koken"],
                osmanli=yz.get("osmanli"), ceviri=yz.get("ceviri") or yz.get("eski"),
                anlamlar=[(a, None) for a in m["anlamlar"]], ornekler=ornekler, ilgililer=ilg, donem=m["donem"])
    aktar_sanatlar(y)
    tum_yazarlar, gorulen = [], set()
    for dosya in ("yazarlar.json", "yazarlar_ek.json", "yazarlar_klasik.json", "yazarlar_modern.json"):
        for yz in json.loads((DERLEME / dosya).read_text(encoding="utf-8")):
            if yz["id"] not in gorulen:
                gorulen.add(yz["id"])
                tum_yazarlar.append(yz)
    for y_ in tum_yazarlar:
        db.execute("INSERT INTO yazar VALUES (?,?,?,?,?,?,?,?)",
                   (y_["id"], y_["ad"], y_.get("gorunen"), y_["yasam"], y_["donem"], y_["gelenek"],
                    ",".join(y_["tur"]), y_["biyografi"]))
        db.executemany("INSERT INTO eser VALUES (?,?,?,?,?,?)",
                       [(y_["id"], i, e["ad"], e["tarih"], e["tur"], e.get("not")) for i, e in enumerate(y_["eserler"])])
    print(f"  Bengü derlemesi: {len(maddeler)} madde")


def okunuslar():
    """Türkçe Vikisözlük'te okunuşu yazılmamış ("alfabe çevirisi gerekiyor") Osmanlıca maddeler: veri/derleme/okunus_ekle.json,
    [kaynaktaki yazılış, söz türü, okunuş, (düzeltme …)]. Okunuşu boş satır alınmaz (kaynağın hatası). Düzeltme Arap harfliyse
    doğru yazılış, değilse doğru tanımdır. → {(yazılış, söz türü): (okunuş, doğru yazılış, doğru tanım)}"""
    out = {}
    for yazi, tur, okunus, *duzeltme in json.loads((DERLEME / "okunus_ekle.json").read_text(encoding="utf-8")):
        out[yazi, tur] = (okunus, next((d for d in duzeltme if ARAP.search(d)), None), next((d for d in duzeltme if not ARAP.search(d)), None))
    return out


def tanim_duzelt(parcalar):
    """Vikisözlük tanım parçaları → tek metin. "Çoğul ad çekimi." şablon notu kısaltılır: (çoğul) perdeler"""
    parcalar = [p for p in parcalar if p]
    if len(parcalar) > 1 and parcalar[0] == "Çoğul ad çekimi.":
        return "(çoğul) " + "; ".join(parcalar[1:])
    return "; ".join(parcalar)


def aktar_trwikt(y: Yazici, db, osm_harita):
    yol = HAM / "trwiktionary" / "trwiktionary.jsonl.gz"
    okunus, okunussuz = okunuslar(), 0
    n = cekim = ota = 0
    cekimler, ingilizce = [], []
    with gzip.open(yol, "rt", encoding="utf-8") as f:
        for satir in f:
            d = json.loads(satir)
            lc = d.get("lang_code")
            if lc not in ("tr", "ota"):
                continue
            kelime = d.get("word", "").strip()
            anlamlar_ham = d.get("senses", [])
            if not kelime or BOZUK.search(kelime):
                continue
            if lc == "tr":
                for t in d.get("translations", []):
                    if t.get("lang_code") == "en" and t.get("word"):
                        ingilizce.append((normal(kelime), t["word"].strip().lower()))
            # Çekimli biçim maddeleri → kök bulma sözlüğü
            if lc == "tr" and anlamlar_ham and all(s.get("form_of") for s in anlamlar_ham):
                for s in anlamlar_ham:
                    for fo in s["form_of"]:
                        if fo.get("word"):
                            cekimler.append((normal(kelime), fo["word"]))
                cekim += 1
                continue
            pt = d.get("pos_title") or ""
            if pt in ATLA_TUR:
                continue
            anlamlar, ornekler = [], []
            for i, s in enumerate(anlamlar_ham):
                gl = tanim_duzelt(s.get("glosses", []))
                if not gl or not s.get("examples") and any(gl == a for a, _ in anlamlar):  # kaynakta yinelenen tanım
                    continue
                etk = ", ".join(dict.fromkeys(s.get("raw_tags", []) + [c.replace("Türkçede ", "").replace("Türkçe ", "")
                                                                        for c in s.get("categories", [])][:2])) or None
                anlamlar.append((gl, etk))
                for e in s.get("examples", [])[:3]:
                    if not e.get("text"):
                        continue
                    yz, es = ref_ayir(e.get("ref"))
                    metin = e["text"]
                    if "|" in metin:  # şablon kalıntısı: "dil=tr|Cümle.|Yazar|Kısa ad}}"
                        parca = [x.strip(' }"') for x in metin.split("|") if x.strip() and not re.match(r"\w+=", x.strip())]
                        if not parca:
                            continue
                        metin = parca[0]
                        if not yz and len(parca) > 1:
                            yz = parca[1].rstrip(".")
                    ornekler.append((len(anlamlar) - 1, metin, e.get("translation"), e.get("ref"), yz, es, None, None))
            if not anlamlar:
                continue
            koken, ayr = koken_bul(d.get("categories", []))
            ilg = []
            for anahtar, tip in (("idioms", "deyim"), ("proverbs", "atasözü"), ("derived", "türev"),
                                 ("related", "ilgili"), ("synonyms", "eş anlamlı"), ("antonyms", "zıt anlamlı")):
                ilg += [(x["word"], tip) for x in d.get(anahtar, [])[:25] if x.get("word")]
            tur = TUR_ESLE.get(pt)
            if not tur:
                tur = "tamlama" if IZAFET.search(kelime + " ") else ("söz öbeği" if " " in kelime else "kelime")
            if lc == "ota":
                cev = next((fm["form"] for fm in d.get("forms", []) if "transliteration" in fm.get("tags", [])), None)
                arap = kelime if ARAP.search(kelime) else next(
                    (fm["form"] for fm in d.get("forms", []) if ARAP.search(fm.get("form", ""))), None)
                baslik = cev or (kelime if not ARAP.search(kelime) else None)
                if baslik and BOZUK.search(baslik):
                    baslik, dogru_yazi, dogru_tanim = okunus.get((arap, pt)) or (None, None, None)
                    okunussuz += baslik is None  # kaynağa yeni eklenmiş, okunuşu daha yazılmamış madde
                    arap = dogru_yazi or arap
                    if dogru_tanim:
                        anlamlar, ornekler = [(dogru_tanim, None)], []
                    tur = "özel ad" if pt == "Özel ad" else "tamlama" if IZAFET.search((baslik or "") + " ") else tur
                if not baslik:
                    continue
                if arap:
                    osm_harita.setdefault(normal(baslik), arap)
                y.kayit(baslik=baslik, dil="ota", tur=tur, kaynak="trwikt", soz_turu=pt, koken=koken, koken_ayrinti=ayr,
                        osmanli=arap, anlamlar=anlamlar, ornekler=ornekler, ilgililer=ilg,
                        donem=donemler("ota", koken, ayr))
                ota += 1
            else:
                arap = next((fm["form"] for fm in d.get("forms", []) if ARAP.search(fm.get("form", ""))), None)
                y.kayit(baslik=kelime, dil="tr", tur=tur, kaynak="trwikt", soz_turu=pt, koken=koken, koken_ayrinti=ayr,
                        osmanli=arap, anlamlar=anlamlar, ornekler=ornekler, ilgililer=ilg,
                        donem=donemler("tr", koken, ayr))
                n += 1
            if (n + ota) % 50000 == 0:
                print(f"    … {n + ota} kayıt")
    db.executemany("INSERT INTO cekim VALUES (?,?)", cekimler)
    db.executemany("INSERT INTO ingilizce VALUES (?,?)", ingilizce)
    print(f"  Türkçe Vikisözlük: {n} Türkçe, {ota} Osmanlıca kayıt; {len(cekimler)} çekimli biçim")
    if okunussuz:
        print(f"  UYARI: okunuşu bilinmeyen {okunussuz} Osmanlıca madde alınmadı (veri/derleme/okunus_ekle.json)")


def aktar_enwikt_ota(y: Yazici, osm_harita, koken_harita):
    n = 0
    with open(HAM / "kaikki-ota" / "ota.jsonl", encoding="utf-8") as f:
        for satir in f:
            d = json.loads(satir)
            if d.get("pos") in ("romanization", "character", "symbol"):
                continue
            arap = d.get("word", "")
            if not ARAP.search(arap):
                continue
            latin = next((fm["form"] for fm in d.get("forms", []) if "romanization" in fm.get("tags", [])), None)
            if not latin:
                continue
            kk = koken_ing(d.get("etymology_text"))
            hedefler = {normal(latin)} | {normal(x["word"]) for x in d.get("descendants", [])
                                          if x.get("lang_code") == "tr" and x.get("word")}
            for h in hedefler:
                osm_harita.setdefault(h, arap)
                if kk:
                    koken_harita.setdefault(h, kk)
            anlamlar = [("; ".join(s.get("glosses", [])), "İngilizce açıklama") for s in d.get("senses", [])
                        if s.get("glosses") and "form-of" not in s.get("tags", [])]
            if not anlamlar:
                continue
            ayr = (d.get("etymology_text") or "").split("\n")[-1][:300] or None
            y.kayit(baslik=latin, dil="ota", tur="kelime", kaynak="enwikt-ota", soz_turu=d.get("pos"), koken=kk,
                    koken_ayrinti=ayr, osmanli=arap, ceviri=latin, aciklama_dili="en", anlamlar=anlamlar,
                    donem=["islami"])
            n += 1
    print(f"  İngilizce Vikisözlük (Osmanlıca): {n} kayıt")


def aktar_enwikt_otk(y: Yazici):
    n = 0
    with open(HAM / "kaikki-otk" / "otk.jsonl", encoding="utf-8") as f:
        for satir in f:
            d = json.loads(satir)
            if d.get("pos") in ("romanization", "character", "symbol"):
                continue
            yazi = d.get("word", "")
            latin = next((fm["form"] for fm in d.get("forms", []) if "romanization" in fm.get("tags", [])), None)
            if not latin:
                latin = next((t["args"].get("tr") for t in d.get("head_templates", []) if t.get("args", {}).get("tr")), None)
            if not latin:
                if re.search(r"[\U00010C00-\U00010C4F]", yazi):
                    continue
                latin, yazi = yazi, None
            latin = re.sub(r"\s+/[^/]*/?\s*$", "", latin).strip()  # "a /a", "w /u/": okunuş başlığa sızmış
            if not latin:
                continue
            anlamlar = [("; ".join(s.get("glosses", [])), "İngilizce açıklama") for s in d.get("senses", [])
                        if s.get("glosses") and "form-of" not in s.get("tags", [])]
            if not anlamlar:
                continue
            y.kayit(baslik=latin, dil="otk", tur="kelime", kaynak="enwikt-otk", soz_turu=d.get("pos"), koken="T",
                    eski_yazi=yazi, ceviri=latin, aciklama_dili="en", anlamlar=anlamlar, donem=["islam-oncesi"])
            n += 1
    print(f"  İngilizce Vikisözlük (Eski Türkçe): {n} kayıt")


def aktar_trwikt_otk(y: Yazici, db):
    """Türkçe Vikisözlük'ün Eski Türkçe (Göktürk harfli) maddeleri: İngilizce açıklamalı kayıtların Türkçe anlamı.

    Latin harfli başlık, aynı Göktürk yazılışlı İngilizce Vikisözlük kaydından; yoksa maddenin çeviri yazısından alınır."""
    yol = HAM / "trwiktionary" / "trwiktionary.jsonl.gz"
    latin = {}
    for yazi, baslik in db.execute("SELECT eski_yazi, baslik FROM kayit WHERE kaynak_id='enwikt-otk' AND eski_yazi IS NOT NULL"):
        latin.setdefault(yazi, []).append(baslik)
    n = 0
    with gzip.open(yol, "rt", encoding="utf-8") as f:
        for satir in f:
            if '"otk"' not in satir:
                continue
            d = json.loads(satir)
            yazi, pt = d.get("word", "").strip(), d.get("pos_title") or ""
            if d.get("lang_code") != "otk" or pt in ATLA_TUR | {"Son ek", "Ön ek"}:
                continue
            anlamlar = [("; ".join(g for g in s.get("glosses", []) if g), None) for s in d.get("senses", []) if s.get("glosses")]
            adaylar = latin.get(yazi, [])
            if len({normal(a) for a in adaylar}) == 1:
                baslik = adaylar[0]
            else:
                baslik = next((fm["form"] for fm in d.get("forms", []) if "transliteration" in fm.get("tags", [])
                               and fm.get("form", "").isalpha()), None)
            if not baslik or not anlamlar:
                continue
            y.kayit(baslik=baslik, dil="otk", tur="özel ad" if pt == "Özel ad" else "kelime", kaynak="trwikt", soz_turu=pt,
                    koken="T", eski_yazi=yazi, ceviri=baslik, anlamlar=anlamlar, donem=["islam-oncesi"])
            n += 1
    print(f"  Türkçe Vikisözlük (Eski Türkçe): {n} kayıt")


def aktar_redhouse(y: Yazici, db):
    """Redhouse 1890'dan iki bağımsız okumayla doğrulanmış maddeler (veri/derleme/redhouse1890.json)."""
    yol = KOK / "veri" / "derleme" / "redhouse1890.json"
    if not yol.exists():
        return
    var = {r[0] for r in db.execute("SELECT ascii FROM kayit WHERE dil='ota' OR dil='tr'")}
    n = 0
    for m in json.loads(yol.read_text(encoding="utf-8")):
        if not m.get("anlamlar") or ascii_(m["baslik"]) in var:
            continue
        sayfa = m.get("sayfa")
        ayr = f"Redhouse 1890, s. {sayfa}" if sayfa else "Redhouse 1890"
        y.kayit(baslik=m["baslik"], dil="ota", tur="kelime", kaynak="redhouse1890", soz_turu=m.get("tur"),
                koken=m.get("koken"), koken_ayrinti=ayr, osmanli=m.get("osmanli"), ceviri=m["baslik"],
                aciklama_dili="en", anlamlar=[(a, None) for a in m["anlamlar"]], donem=["islami"])
        n += 1  # aynı yazılışlı farklı kökenli girdiler (eş sesliler) ayrı kayıt olur
    print(f"  Redhouse 1890: {n} madde")


_DURAK = {"bir", "olan", "ile", "veya", "gibi", "her", "icin", "ait", "eden", "etme", "etmek", "olma", "olmak", "edilen",
          "edilmis", "olunan", "anlaminda", "mec"}


def anlam_kokleri(metin):
    """Tanımın anlam taşıyan sözcük kökleri (ilk dört harf, düzeltme işaretsiz); "(bkz …)" göndermesi sayılmaz."""
    metin = re.sub(r"\(\s*bkz[^()]*\)?", " ", metin or "")
    return {s[:4] for s in re.findall(r"[a-z]+", ascii_(metin)) if len(s) > 2 and s not in _DURAK}


# Hak sahipleri izin verirse True yapılır: özgün tanımı olan başlıkların Kanar ve Devellioğlu anlamları da, özgün tanımda bulunmayan
# bir şey söylüyorsa, aynı maddeye ek anlam olarak geri gelir (iki lügatin JSON dosyaları değişmez).
TELIF_IZNI = False


def aktar_ozgun(y: Yazici, db):
    """Özgün tanım havuzu (veri/derleme/ozgun_tanimlar.json, araclar/ozgun_havuz.py). Lügatlerden önce çağrılır: başlığın ilk tanımı
    Bengü'nünki olur. Kuralları: docs/OZGUN_TANIM_KURALLARI.md"""
    islami = {n for n, in db.execute("SELECT k.norm FROM kayit_donem d JOIN kayit k ON k.id=d.kayit_id WHERE d.donem='islami'")}
    n = 0
    for nb, m in ozgun_havuz.yayimlanan().items():
        y.kayit(baslik=m["baslik"], dil="ota", tur="tamlama" if IZAFET.search(m["baslik"]) else "kelime", kaynak="bengu-ozgun",
                koken=m.get("koken"), osmanli=m.get("osmanli"), ceviri=m["baslik"],
                anlamlar=[(a, aktar_ek.BENGU_ACIKLAMA) for a in m["anlamlar"]], donem=[] if nb in islami else ["islami"])
        n += 1
    print(f"  Özgün tanım: {n} madde")


def ozgun_dayanaklari(db):
    """Özgün tanımın hangi açık kaynaklara dayandığı, maddede "aynı anlam … da var" satırında görünür (guven.kur'dan sonra)."""
    havuz = ozgun_havuz.yayimlanan()
    db.executemany("INSERT OR IGNORE INTO dayanak VALUES (?,?)", [
        (kid, ozgun_havuz.DAYANAK[d]) for kid, norm in db.execute("SELECT id, norm FROM kayit WHERE kaynak_id='bengu-ozgun'").fetchall()
        for d in havuz[norm]["dayanak"] if d not in ("metin", "turetme", "belirsiz")])


def aktar_lugat(y: Yazici, db):
    """Kullanıcının sağladığı Osmanlıca lügatlerden (veri/derleme/kanar.json, lugat_devellioglu.json) maddeler.
    Önce Kanar (Arap harfli yazılış ve köken bilgisiyle), sonra Devellioğlu.

    Sözlükte Türkçe anlamı bulunmayan başlığın bütün maddeleri eklenir. Türkçe anlamı zaten olan başlığa lügat maddesi,
    yalnız eldeki tanımlarda bulunmayan bir şey söylüyorsa ikinci kaynak olarak eklenir ("dilhırâş: yürek parçalayan"
    tekrarı atlanır; "hâmî: … sahip çıkan, gözeten" eklenir). Tamamlanmış özgün tanımı olan başlığın lügat maddesi, izin
    alınana kadar (TELIF_IZNI) hiç alınmaz."""
    yerine = set() if TELIF_IZNI else ozgun_havuz.yerini_alan()
    cikan = 0
    # Bu aşamada anlam(kayit_id) dizini henüz yok: ilişkili EXISTS alt sorgusu her kayıt için tabloyu tarar
    # (Windows'taki SQLite'ta yarım saatte bitmedi). Tanımlar bir kez okunur.
    norm_of = {kid: norm for kid, norm in db.execute("SELECT id, norm FROM kayit WHERE aciklama_dili='tr'")}
    mevcut = {}  # Türkçe anlamı olan başlık -> tanımlarındaki sözcük kökleri
    for kid, metin in db.execute("SELECT kayit_id, metin FROM anlam"):
        if kid in norm_of:
            mevcut.setdefault(norm_of[kid], set()).update(anlam_kokleri(metin))
    islami = {norm for norm, in db.execute(
        "SELECT k.norm FROM kayit_donem d JOIN kayit k ON k.id=d.kayit_id WHERE d.donem='islami'")}
    anlamli = set(mevcut)  # lügat eklenmeden önce Türkçe anlamı olanlar
    for dosya, kaynak in (("kanar.json", "kanar"), ("lugat_devellioglu.json", "devellioglu-tanim")):
        yol = DERLEME / dosya
        if not yol.exists():
            continue
        n = ek = 0
        eklenen = set()
        for m in json.loads(yol.read_text(encoding="utf-8")):
            nb = normal(m["baslik"])
            if not nb:
                continue
            if kucuk(m["baslik"]) in yerine:
                cikan += 1
                continue
            kokler = [anlam_kokleri(a) for a in m["anlamlar"]]
            ikinci = nb in anlamli and nb not in eklenen  # başka kaynakta Türkçe anlamı var
            if ikinci and not any(k and not k <= mevcut[nb] for k in kokler):
                continue  # yeni bir şey söylemiyor
            if ikinci:
                ek += 1
            else:
                eklenen.add(nb)  # eş sesli ikinci tanımlar aynı kaynaktan gelebilir
                n += 1
            mevcut.setdefault(nb, set()).update(*kokler)
            y.kayit(baslik=m["baslik"], dil="ota", tur=m.get("tur") or "kelime", kaynak=kaynak, koken=m.get("koken"),
                    koken_ayrinti=m.get("koken_ayrinti"), osmanli=m.get("osmanli"), ceviri=m["baslik"],
                    anlamlar=[(a, None) for a in m["anlamlar"]],
                    # ikinci kaynak kaydı, başlık dönem listesinde zaten varken listeyi çiftlemesin
                    donem=[] if nb in islami else ["islami"])
            islami.add(nb)
        anlamli |= eklenen
        print(f"  {dosya}: {n} madde anlamsız başlıklar için, {ek} madde mevcut tanımlara ek olarak")
    if cikan:
        print(f"  Yerini özgün tanım alan lügat maddesi: {cikan}")


def aktar_devellioglu(y: Yazici, db):
    """Devellioğlu'nun lügatindeki, Bengü'de başka kaynakta bulunmayan kelime / tamlama başlıkları (anlamsız).
    Kaynak: veri/derleme/devellioglu_basliklar.json (araclar/devellioglu_liste.py). Tanım alınmaz."""
    yol = KOK / "veri" / "derleme" / "devellioglu_basliklar.json"
    if not yol.exists():
        return
    var = {re.sub(r"[^a-z]", "", r[0]) for r in db.execute("SELECT ascii FROM kayit")}
    # Lügat maddesi çıkarılan ad (Hotan, Nihavend…) Vikipedi'den tanımıyla gelecek; o daha sonra okunur, burada boş madde açılmasın.
    var |= {re.sub(r"[^a-z]", "", ascii_(b)) for b in ozgun_havuz.acik_tanimli()}
    n = 0
    for m in json.loads(yol.read_text(encoding="utf-8")):
        anahtar = re.sub(r"[^a-z]", "", ascii_(m["baslik"]))
        if not anahtar or anahtar in var:
            continue
        var.add(anahtar)
        y.kayit(baslik=m["baslik"], dil="ota", tur=m["tur"], kaynak="devellioglu", soz_turu=m.get("soz_turu"),
                koken=m.get("koken"), koken_ayrinti="Ferit Devellioğlu'nun Osmanlıca-Türkçe Ansiklopedik Lûgat'ında geçer",
                ceviri=m["baslik"], donem=["islami"])
        n += 1
    print(f"  Devellioğlu kelime listesi: {n} yeni başlık (anlamsız)")


def aktar_karsilik_kayit(y: Yazici, db):
    """karsiliklar.json'daki Osmanlıca kelimelerden sözlükte aynı okunuş + yazılışla bulunmayanları kayıt olarak ekler."""
    var = {(n, arap_normal(o or "")) for n, o in db.execute("SELECT norm, osmanli FROM kayit WHERE COALESCE(koken,'')!='Bt' AND tur!='özel ad'")}
    yeni = {}
    for tr, liste in json.loads((DERLEME / "karsiliklar.json").read_text(encoding="utf-8"))["karsiliklar"].items():
        for o in liste:
            ad, yazi, koken = o.split("|")
            if (normal(ad), arap_normal(yazi)) not in var:
                yeni.setdefault((ad, yazi, koken), []).append(tr)
    for (ad, yazi, koken), tr in yeni.items():
        y.kayit(baslik=ad, dil="ota", tur="söz öbeği" if " " in ad else "kelime", kaynak="bengu", koken=koken, osmanli=yazi,
                anlamlar=[(", ".join(tr), None)], donem=["islami"])
    print(f"  Karşılık derlemesi: {len(yeni)} yeni Osmanlıca kayıt")


# form_of işareti konmadan yazılmış çekim açıklamaları: "third-person singular single-possession possessive of kedi"
CEKIM_ACIKLAMA = re.compile(
    r"^(?:(?:first|second|third)(?:[-/](?:second|third))?[- ]person\b.*"
    r"|(?:(?:definite|nominative|accusative|dative|locative|ablative|genitive|instrumental|plural|singular|possessive)[ /])+"
    r"(?:form )?)\bof ([^,;:()\u201c]+)", re.I)


def cekim_kokleri(anlamlar, var):
    """Açıklamalarının HEPSİ çekim tarifi olan maddenin sözlükte bulunan kök(ler)i; biri bile değilse boş küme."""
    kokler = set()
    for a in anlamlar:
        m = CEKIM_ACIKLAMA.match(a)
        if not m:
            return set()
        sozcuk = m.group(1).rstrip(" .").split()
        kok = next((" ".join(sozcuk[:n]) for n in range(len(sozcuk), 0, -1) if normal(" ".join(sozcuk[:n])) in var), None)
        if not kok:
            return set()  # kökü sözlükte yoksa madde olduğu gibi kalsın: eldeki tek bilgi o
        kokler.add(kok)
    return kokler


def aktar_enwikt_tr(y: Yazici, db, osm_harita, koken_harita):
    """İngilizce Vikisözlük'ün Türkçe maddeleri: köken, Osmanlıca yazılış, çekimler; Türkçe Vikisözlük'te olmayan kelimeler."""
    yol = HAM / "kaikki-tr" / "tr.jsonl"
    var = {r[0] for r in db.execute("SELECT DISTINCT norm FROM kayit")}
    cek = {tuple(r) for r in db.execute("SELECT norm, lemma FROM cekim")}
    yeni_cek, ing, n, bekleyen = set(), [], 0, []
    for satir in open(yol, encoding="utf-8"):
        d = json.loads(satir)
        k, pos = d.get("word", "").strip(), d.get("pos")
        if not k or pos in ("character", "symbol", "suffix", "prefix", "name", "romanization", "abbrev") or ARAP.search(k)                 or "/languages" in k:  # Vikisözlük'ün dizin sayfaları
            continue
        nk, ss = normal(k), d.get("senses", [])
        if ss and all(x.get("form_of") for x in ss):
            if " " not in nk:
                yeni_cek |= {(nk, f["word"]) for x in ss for f in x["form_of"] if f.get("word")} - cek
            continue
        ety = (d.get("etymology_text") or "").split("\n")[-1]
        kk = koken_ing(re.sub(r"(Inherited |Borrowed |Learned borrowing )?[Ff]rom Ottoman Turkish [^,.]*,? ?", "", ety))
        if kk:
            koken_harita.setdefault(nk, kk)
        m = re.search(r"Ottoman Turkish ([؀-ۿ][؀-ۿ ]*)", ety)
        if m:
            osm_harita.setdefault(nk, m.group(1).strip())
        anl = [("; ".join(x["glosses"]), "İngilizce açıklama") for x in ss if x.get("glosses") and not x.get("form_of")]
        if not anl:
            continue
        ilk = re.split(r"[;,]", re.sub(r"\([^)]*\)", "", anl[0][0]))[0].strip().lower()
        if ilk and len(ilk.split()) <= 3:
            ing.append((nk, ilk))
        if nk not in var:
            tur = {"phrase": "deyim", "proverb": "atasözü"}.get(pos) or ("söz öbeği" if " " in k else "kelime")
            kayit = dict(baslik=k, dil="tr", tur=tur, kaynak="enwikt-tr", soz_turu=pos, koken=kk, koken_ayrinti=ety[:300] or None,
                         osmanli=m.group(1).strip() if m else None, aciklama_dili="en", anlamlar=anl[:6],
                         donem=donemler("tr", kk, None))
            if CEKIM_ACIKLAMA.match(anl[0][0]):
                bekleyen.append(kayit)  # kökü dosyanın sonrasında gelebilir
                continue
            y.kayit(**kayit)
            n += 1
    # Çekimli biçimler ("kedisi") madde değil, köke bağlantıdır: arandığında kökün Türkçe anlamı açılır
    kokler_havuzu = {r[0] for r in db.execute("SELECT DISTINCT norm FROM kayit")}
    for kayit in bekleyen:
        kokler = cekim_kokleri([a for a, _ in kayit["anlamlar"]], kokler_havuzu)
        if kokler:
            yeni_cek |= {(normal(kayit["baslik"]), kok) for kok in kokler} - cek
        else:
            y.kayit(**kayit)
            n += 1
    # İki köke gidebilen biçimde (işler: iş / işlemek, onlarda: o / on) çözümleme ilk satırdaki kökü alır: kısa kök önce yazılır.
    # Küme sırası her derlemede değiştiği için sıralanmazsa sonuç rastgele olur
    db.executemany("INSERT INTO cekim VALUES (?,?)", sorted(yeni_cek, key=lambda c: (c[0], len(c[1]), c[1])))
    db.executemany("INSERT INTO ingilizce VALUES (?,?)", ing)
    print(f"  İngilizce Vikisözlük (Türkçe): {n} yeni kayıt, {len(yeni_cek)} yeni çekim, {len(ing)} karşılık")


def zenginlestir(db, osm_harita, koken_harita):
    """Arap harfli yazılışı ya da kökeni olmayan Türkçe kayıtları Osmanlıca kaynaklardan tamamlar."""
    s1 = s2 = 0
    satirlar = db.execute("SELECT id, norm, koken, koken_ayrinti FROM kayit WHERE dil='tr' AND kaynak_id='trwikt' AND tur!='özel ad' AND COALESCE(koken,'') NOT IN ('Bt','Diğer')").fetchall()
    for kid, norm, koken, ayr in satirlar:
        if koken is None and koken_harita.get(norm) == 'Bt':
            continue
        if norm in osm_harita:
            s1 += db.execute("UPDATE kayit SET osmanli=? WHERE id=? AND osmanli IS NULL", (osm_harita[norm], kid)).rowcount
        # Yalnız aracı dil yazılmışsa (hicrân: 'Osmanlı Türkçesi' → T) asıl köken etimolojiden alınır
        araci = koken == 'T' and set((ayr or '').split(', ')) <= {'Osmanlı Türkçesi', 'Türkçe'}
        if (koken is None or (araci and koken_harita.get(norm) in ('Ar', 'Fa'))) and norm in koken_harita:
            kk = koken_harita[norm]
            db.execute("UPDATE kayit SET koken=?, koken_ayrinti=COALESCE(koken_ayrinti,'Wiktionary etimolojisinden') WHERE id=?", (kk, kid))
            if kk in ("Ar", "Fa"):
                db.execute("DELETE FROM kayit_donem WHERE kayit_id=? AND donem='gunumuz'", (kid,))
                db.execute("INSERT INTO kayit_donem VALUES (?, 'islami')", (kid,))
            s2 += 1
    print(f"  Zenginleştirme: {s1} kayda Arap harfli yazılış, {s2} kayda köken eklendi")


def yazilislari_duzelt(db):
    """Türkçe Vikisözlük'ün bazı Türkçe maddelerinde Arap harfli yazılış başka bir kelimeye ait (bir: بئر "kuyu").
    veri/derleme/yazilis_duzeltme.json: [başlık, yanlış, doğru, (gerekliyse) tanımda geçmesi gereken söz]; doğrusu boşsa
    yazılış kaldırılır. Dördüncü alan, aynı yazılışı haklı olarak taşıyan eş sesli maddeyi (ilah: "vesaire" الخ) korur."""
    satirlar = json.loads((DERLEME / "yazilis_duzeltme.json").read_text(encoding="utf-8"))
    # Bu aşamada kayit(norm) ve anlam(kayit_id) dizinleri henüz yok: ilgili kayıtlar tek geçişte toplanır
    aranan = {}
    for baslik, yanlis, dogru, *soz in satirlar:
        aranan.setdefault((baslik, yanlis), []).append((dogru, soz[0] if soz else None))
    bulunan = [(kid, baslik, osmanli) for kid, baslik, osmanli in
               db.execute("SELECT id, baslik, osmanli FROM kayit WHERE osmanli IS NOT NULL AND dil IN ('tr','ota')")
               if (baslik, osmanli) in aranan]
    sartli = {kid for kid, *anahtar in bulunan if any(soz for _, soz in aranan[tuple(anahtar)])}
    tanimlar = {}
    if sartli:
        for kid, metin in db.execute("SELECT kayit_id, metin FROM anlam"):
            if kid in sartli:
                tanimlar[kid] = tanimlar.get(kid, "") + " " + metin
    kullanilan, n = set(), 0
    for kid, *anahtar in bulunan:
        for dogru, soz in aranan[tuple(anahtar)]:
            if not soz or soz in tanimlar.get(kid, ""):
                db.execute("UPDATE kayit SET osmanli=? WHERE id=?", (dogru, kid))
                kullanilan.add(tuple(anahtar))
                n += 1
                break
    # "اندازه cm", "but see حبش", "قيشله, قيشلا": yalnız Arap harfli ilk yazılış kalır
    for kid, osmanli in db.execute("SELECT id, osmanli FROM kayit WHERE osmanli GLOB '*[A-Za-z,/;]*'").fetchall():
        yalin = re.split(r"\s*[,/;]\s*", re.sub(r"(?<!\S)[A-Za-z]+(?!\S)", " ", osmanli).strip())[0].strip()
        db.execute("UPDATE kayit SET osmanli=? WHERE id=?", (yalin or None, kid))
        n += 1
    print(f"  Yazılış düzeltmesi: {n} kayıt")
    for baslik, yanlis in sorted(set(aranan) - kullanilan):
        print(f"  UYARI: yazilis_duzeltme.json'daki '{baslik}' ({yanlis}) kaynaklarda bulunamadı")


def gondermeleri_sona_al(db):
    """Kaydın ilk anlamı başka maddeye gönderiyorsa ("baki: ölümsüz kelimesinin eş anlamlısı") ve kayıtta gerçek bir tanım
    da varsa, gerçek tanımlar öne geçer; örnekler kendi anlamında kalır."""
    kayitlar = {}
    for kid, baslik, sira, metin in db.execute("""SELECT k.id, k.baslik, a.sira, a.metin FROM kayit k JOIN anlam a ON a.kayit_id=k.id
                                                  WHERE k.aciklama_dili='tr' ORDER BY k.id, a.sira"""):
        kayitlar.setdefault(kid, []).append((zayif_anlam(metin, baslik), sira))
    n = 0
    for kid, anlamlar in kayitlar.items():
        if not anlamlar[0][0] or all(z for z, _ in anlamlar):
            continue
        yeni = {eski: i for i, (_, eski) in enumerate(sorted(anlamlar))}
        for tablo, alan in (("anlam", "sira"), ("ornek", "anlam_sira")):
            satirlar = db.execute(f"SELECT rowid, {alan} FROM {tablo} WHERE kayit_id=?", (kid,)).fetchall()
            db.executemany(f"UPDATE {tablo} SET {alan}=? WHERE rowid=?", [(yeni[s], r) for r, s in satirlar if s in yeni])
        n += 1
    print(f"  Gerçek tanımı öne alınan: {n} kayıt")


def ana_anlamlari_sec(db):
    """Sık kullanılan bazı kelimelerde kaynağın sırası seyrek bir anlamı öne koyuyor (ben: tendeki leke, on: açık düğme).
    veri/derleme/ana_anlam.json: {başlık: tanımın başı}. Seçilen tanımın sırası -1 olur: her yerde ilk tanım sayılır ve
    aynı yazılışlı kayıtlar arasında öne geçer. Dizinler kurulduktan sonra çağrılır."""
    n = 0
    for baslik, bas in json.loads((DERLEME / "ana_anlam.json").read_text(encoding="utf-8")).items():
        adaylar = db.execute("""SELECT a.rowid, a.kayit_id, a.sira, a.metin FROM kayit k JOIN anlam a ON a.kayit_id=k.id
                                WHERE k.norm=? AND k.baslik=? AND k.aciklama_dili='tr' AND k.tur NOT IN (?,'kısaltma')
                                ORDER BY k.id, a.sira""", (normal(baslik), baslik, "" if baslik[0].isupper() else "özel ad")).fetchall()
        secilen = next((a for a in adaylar if a[3].startswith(bas)), None)
        if not secilen:
            print(f"  UYARI: ana anlam bulunamadı: {baslik} ({bas})")
            continue
        rowid, kid, sira, _ = secilen
        db.execute("UPDATE anlam SET sira=-1 WHERE rowid=?", (rowid,))
        db.execute("UPDATE ornek SET anlam_sira=-1 WHERE kayit_id=? AND anlam_sira=?", (kid, sira))
        n += 1
    print(f"  Ana anlam: {n} kelime")


def kur_osmanli_dizin(db):
    satirlar = db.execute("SELECT id, osmanli FROM kayit WHERE osmanli IS NOT NULL").fetchall()
    db.executemany("INSERT INTO osmanli_dizin VALUES (?,?)", [(arap_normal(o), i) for i, o in satirlar])
    print(f"  Arap harfi dizini: {len(satirlar)} kayıt")


def kur_karsilik(db):
    """Günümüz Türkçesi kelimesi → Osmanlıca (Osmanlı Türkçesi, Arapça/Farsça kökenli) kayıt eşleştirmesi.

    yol: 'tanım'      — kaydın Türkçe tanımında kelime doğrudan geçiyor ("hasret: özlem")
         'eş anlamlı' — Vikisözlük eş anlamlı bağlantısı
         'İngilizce'  — İngilizce köprü (özlem → longing → iştiyak); en düşük güven
    """
    # Kökeni boş ama Osmanlıca yazılışı belgelenmiş kelimeler de Osmanlıca karşılık sayılır (firâk, firkat …)
    osm_kosul = ("(k.dil='ota' OR k.koken IN ('Ar','Fa') OR (k.koken IS NULL AND k.osmanli IS NOT NULL AND k.dil='tr'))"
                 " AND k.tur NOT IN ('özel ad','kısaltma','ek')")
    POS = {"Ad": "ad", "Ön ad": "sifat", "Eylem": "fiil", "Belirteç": "zarf", "noun": "ad", "adj": "sifat", "verb": "fiil", "adv": "zarf"}
    ARGO = re.compile(r"argo|halk ağzı|kaba|mecaz|köyler|soyad|kız ad|erkek ad", re.I)
    tr_pos, bilgi, norm_id = {}, {}, {}
    siklik = dict(db.execute("SELECT norm, count(*) FROM satir_dizin GROUP BY norm"))
    for kid, norm, dil, pt, koken, osm in db.execute(
            f"SELECT k.id,k.norm,k.dil,k.soz_turu,k.koken,({osm_kosul}) FROM kayit k WHERE k.tur!='özel ad'"):
        p = POS.get(pt)
        bilgi[kid] = (norm, p, koken)
        norm_id.setdefault(norm, []).append((kid, osm))
        if dil == "tr" and p:
            tr_pos.setdefault(norm, set()).add(p)

    def uyar(tr, kid):
        a, b = tr_pos.get(tr), bilgi[kid][1]
        if not a or not b or b in a:
            return True
        return ({b} | a) <= {"ad", "sifat", "zarf"}  # ad / sıfat / zarf birbirine yakın; fiil ayrı

    en_iyi = {}

    def ekle(tr, kid, puan, yol):
        norm, _, koken = bilgi.get(kid, (None, None, None))
        if not tr or norm is None or norm == tr or koken in ("T", "Bt") or not uyar(tr, kid):
            return
        bonus = min(0.5, 0.08 * math.log2(1 + siklik.get(norm, 0)))
        a = (tr, kid, yol)
        if a not in en_iyi or en_iyi[a][0] < puan:
            en_iyi[a] = (puan, bonus)

    # 1) Tanımlar: ilk anlam ve tanımın ilk parçası en güçlü; argo / mecaz / yöresel anlamlar sayılmaz
    for kid, sira, metin, etk in db.execute(f"""SELECT k.id, a.sira, a.metin, a.etiket FROM kayit k JOIN anlam a ON a.kayit_id=k.id
                                         WHERE {osm_kosul} AND k.aciklama_dili='tr'""").fetchall():
        if sira > 3 or (etk and ARGO.search(etk)) or re.search(r"\((argo|mecaz)", metin):
            continue
        parcalar = tanim_parcalari(metin)
        # "pişmanlık, öfke, özlem, beğenme … anlatan söz" gibi uzun sayımlardaki tek tek kelimeler karşılık değildir
        sayim = len(parcalar) >= 4 and len(metin) > 40
        for j, p in enumerate(parcalar):
            puan = (3.1 - 0.2 * min(j, 5) - 0.4 * sira) * (0.55 if sayim else 1)
            # "kitap, mecmua, makale başlığı" ünvân için "kitap" demek değildir: en çok "yakın anlam" sayılır
            ekle(p, kid, puan if karsilik_mi(metin, p) else min(puan, 1.9), "tanım")
    # 2) Eş anlamlılar: iki yönlü bağlantısı olan ya da şiirde geçen kelimeler
    ciftler = {}
    for norm, es in db.execute("SELECT k.norm, i.baslik FROM ilgili i JOIN kayit k ON k.id=i.kayit_id WHERE i.tip='eş anlamlı' AND k.tur!='özel ad'"):
        ciftler.setdefault(norm, set()).add(normal(es))
    for a, hedefler in ciftler.items():
        for b in hedefler:
            karsilikli = a in ciftler.get(b, ())
            for x, h in ((a, b), (b, a)):
                for kid, osm in norm_id.get(h, []):
                    if osm and (karsilikli or siklik.get(h, 0) >= 3):
                        ekle(x, kid, 2.4 if karsilikli else 2.0, "eş anlamlı")
    # 3) İngilizce köprü: yalnız iki tarafta da BİRİNCİL anlam aynıysa
    en_harita = {}
    for kid, metin in db.execute("""SELECT k.id, a.metin FROM kayit k JOIN anlam a ON a.kayit_id=k.id
                                    WHERE k.kaynak_id='enwikt-ota' AND a.sira=0""").fetchall():
        p = re.sub(r"^(to|a|an|the) ", "", re.split(r"[;,]", re.sub(r"\([^)]*\)", "", metin))[0].strip().lower())
        if p and len(p.split()) <= 2:
            en_harita.setdefault(p, set()).add(kid)
    tr_en = {}
    for tr_norm, en in db.execute("SELECT tr_norm, en FROM ingilizce ORDER BY rowid"):
        tr_en.setdefault(tr_norm, re.sub(r"^(to|a|an|the) ", "", en))
    kopru = 0
    for tr_norm, en in tr_en.items():
        ids = en_harita.get(en, ())
        if 0 < len(ids) <= 6:
            for kid in ids:
                ekle(tr_norm, kid, 1.2, "İngilizce")
                kopru += 1
    # 4) Bengü derlemesi: elle seçilmiş yaygın karşılıklar
    der = json.loads((DERLEME / "karsiliklar.json").read_text(encoding="utf-8"))["karsiliklar"]
    for tr, liste in der.items():
        for sira, o in enumerate(liste):
            ad, yazi, _ = o.split("|")
            ids = [k for k, _ in norm_id.get(normal(ad), []) if bilgi[k][2] != "Bt"]
            yazili = [k for k in ids if db.execute("SELECT 1 FROM osmanli_dizin WHERE kayit_id=? AND ar_norm=?", (k, arap_normal(yazi))).fetchone()]
            for kid in yazili:
                en_iyi[(normal(tr), kid, "derleme")] = (4.0 - 0.05 * sira, 0)
    satirlar = [(t, k, p, yol, b) for (t, k, yol), (p, b) in en_iyi.items()]
    db.executemany("INSERT INTO karsilik (tr_norm,kayit_id,puan,yol,bonus) VALUES (?,?,?,?,?)", satirlar)
    print(f"  Karşılık tablosu: {len(satirlar)} eşleşme (İngilizce köprü: {kopru})")


def aktar_vikisoz(y: Yazici, db):
    """Vikisöz 'Türkçe atasözleri/A…Z' listeleri: veritabanında olmayan atasözü ve deyimler eklenir; açıklamaları
    listede yoktur, aktar_aciklamalar ekler."""
    import xml.etree.ElementTree as ET
    import bz2
    var = {r[0] for r in db.execute("SELECT norm FROM kayit WHERE tur IN ('atasözü','deyim','söz öbeği')")}
    n = 0
    for _, el in ET.iterparse(bz2.open(HAM / "vikisoz" / "trwikiquote.xml.bz2"), events=("end",)):
        if not el.tag.endswith("}page"):
            continue
        baslik = el.find("{*}title").text
        txt = el.find("{*}revision/{*}text").text or ""
        el.clear()
        if not re.match(r"Türkçe atasözleri/", baslik):
            continue
        for satir in re.findall(r"^\*\s*(.+)$", txt, flags=re.M):
            s = re.sub(r"\{\{[^}]*\}\}", "", satir)
            s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
            s = metin_onar(re.sub(r"'{2,}|<[^>]+>", "", s)).strip(" -–")
            if not (4 <= len(s) <= 160) or ":" in s or "http" in s or normal(s) in var:
                continue
            var.add(normal(s))
            tur = "atasözü" if s.rstrip()[-1:] in ".?!" else "deyim"
            y.kayit(baslik=s, dil="tr", tur=tur, kaynak="vikisoz", anlamlar=[], donem=["gunumuz"])
            n += 1
    print(f"  Vikisöz: {n} yeni atasözü / deyim")


KELIME = re.compile(r"[A-Za-zÇĞİÖŞÜçğıöşüÂÎÛâîûÊêÔôÑñŊŋ]+")


def aktar_vikikaynak(db):
    """Vikikaynak tanık derlemi + kelime → satır dizini (çekimli biçimler sözlük biçimine bağlanır)."""
    import urllib.parse
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import vikikaynak
    lemma = {}
    for form, lem in db.execute("SELECT norm, lemma FROM cekim"):
        lemma.setdefault(form, set()).add(normal(lem))
    gecerli = {r[0] for r in db.execute("SELECT DISTINCT norm FROM kayit WHERE norm NOT LIKE '% %'")}
    sayfa = satir_say = 0
    dizin = []
    for ad, yid, donem, gelenek, eser, baslik, satirlar, tarih in vikikaynak.metinler():
        eser = metin_onar(eser)
        if not eser or "SAYFAADI" in eser.upper():  # {{SAYFAADI}} sihirli sözcüğü: eser adı sayfa başlığıdır
            eser = baslik.split("/")[0]
        url = "https://tr.wikisource.org/wiki/" + urllib.parse.quote(baslik.replace(" ", "_"))
        mid = db.execute("INSERT INTO metin (yazar_id,eser,sayfa,donem,gelenek,kaynak_id,url,tarih) VALUES (?,?,?,?,?,?,?,?)",
                         (yid, eser, baslik, donem, gelenek, "vikikaynak", url, tarih)).lastrowid
        sayfa += 1
        for i, s in enumerate(satirlar):
            kita, metin = s[0], s[1]
            ceviri = metin_onar(s[2]) if len(s) > 2 else None
            yazi = s[3] if len(s) > 3 else None
            if len(s) > 2:
                metin = metin.lower().replace("i̇", "i")  # Orhun çeviri yazısı büyük harfli
            sid = db.execute("INSERT INTO satir (metin_id,sira,kita,metin,ceviri,eski_yazi) VALUES (?,?,?,?,?,?)",
                             (mid, i, kita, metin, ceviri, yazi)).lastrowid
            satir_say += 1
            normlar = set()
            for k in KELIME.findall(metin):
                n = normal(k)
                if len(n) < 2:
                    continue
                normlar.add(n)
                if "ñ" in k.lower() or "ŋ" in k.lower():  # Eski Türkçe: teñri → tengri
                    normlar.add(normal(k.lower().replace("ñ", "ng").replace("ŋ", "ng")))
                normlar |= lemma.get(n, set())
            dizin += [(n, sid) for n in normlar if n in gecerli]
            db.execute("INSERT INTO satir_fts(rowid, icerik) VALUES (?,?)", (sid, ascii_(metin)))
    db.executemany("INSERT INTO satir_dizin VALUES (?,?)", dizin)
    # Bengü yazar derlemesinde kaydı olmayan Vikikaynak yazarları (ve anonim türler) için kısa tanıtım
    var = {r[0] for r in db.execute("SELECT id FROM yazar")}
    gecen = {r[0] for r in db.execute("SELECT DISTINCT yazar_id FROM metin")}
    yeni = [k for yid, k in vikikaynak.yazar_kayitlari().items() if yid in gecen and yid not in var]
    db.executemany("INSERT INTO yazar (id, ad, yasam, donem, gelenek, tur, biyografi) VALUES (?,?,?,?,?,?,?)", yeni)
    print(f"  Vikikaynak: {len(yeni)} yazar kaydı eklendi")
    print(f"  Vikikaynak: {sayfa} eser sayfası, {satir_say} satır, {len(dizin)} kelime bağlantısı")


def aktar_katalog(db):
    """Telifli eserlerin kataloğu (veri/derleme/eser_katalogu.json): künye ve kısa tanıtım; tam metin pakete girmez.
    Kataloğun kitapları yazar sayfasındaki eser listesine de eklenir; yazar derlemesinde olmayan yazarlar tanıtılır."""
    k = json.loads((DERLEME / "eser_katalogu.json").read_text(encoding="utf-8"))
    var = {r[0] for r in db.execute("SELECT id FROM yazar")}
    for y_ in k["yazarlar"]:
        if y_["id"] not in var:
            db.execute("INSERT INTO yazar VALUES (?,?,?,?,?,?,?,?)", (y_["id"], y_["ad"], y_.get("gorunen"), y_["yasam"],
                       y_["donem"], y_["gelenek"], ",".join(y_["tur"]), y_["biyografi"]))
    eser_var = {(r[0], normal(r[1])) for r in db.execute("SELECT yazar_id, ad FROM eser")}
    sira = dict(db.execute("SELECT yazar_id, max(sira) + 1 FROM eser GROUP BY yazar_id"))
    for e in k["eserler"]:
        db.execute("INSERT INTO katalog (yazar_id, ad, norm, ascii, tur, yil, kitap, notu) VALUES (?,?,?,?,?,?,?,?)",
                   (e["yazar_id"], e["ad"], normal(e["ad"]), ascii_(e["ad"]), e["tur"], e["yil"], e["kitap"], e["not"]))
        if not e["kitap"] and (e["yazar_id"], normal(e["ad"])) not in eser_var:  # kitap düzeyindeki eser
            s = sira.get(e["yazar_id"], 0)
            sira[e["yazar_id"]] = s + 1
            eser_var.add((e["yazar_id"], normal(e["ad"])))
            db.execute("INSERT INTO eser VALUES (?,?,?,?,?,?)", (e["yazar_id"], s, e["ad"], e["yil"], e["tur"], e["not"]))
    print(f"  Eser kataloğu: {len(k['eserler'])} eser, {len(k['yazarlar'])} yeni yazar")


def aktar_tanik_maddeleri(y: Yazici, db):
    """Aşama 3: tanık derleminden onaylanan eksik maddeler ve eski yazım eşleri (veri/derleme/tanik_maddeleri.json)."""
    yol = DERLEME / "tanik_maddeleri.json"
    if not yol.exists():
        return
    veri = json.loads(yol.read_text(encoding="utf-8"))
    eklenen = 0
    for m in veri["maddeler"]:
        if db.execute("SELECT 1 FROM kayit WHERE norm=? LIMIT 1", (normal(m["madde"]),)).fetchone():
            continue  # başka bir kaynaktan gelmiş: tekrar ekleme
        t = m["tanik"]
        y.kayit(baslik=m["madde"], dil=m["dil"], tur=m["tur"], kaynak="bengu-tanik", donem=["islami"],
                ornekler=[(0, t["metin"], None, t.get("url"), t.get("yazar"), t.get("eser"), None, "Vikikaynak tanığı")])
        eklenen += 1
    esler = 0
    for e in veri["yazilis_esleri"]:
        hedef = [r[0] for r in db.execute("SELECT id FROM kayit WHERE norm=?", (normal(e["madde"]),))]
        if not hedef:
            continue
        # aramada eski yazımla bulunsun (bâzirgân → bezirgân), madde sayfasında "eski yazılışı" olarak görünsün
        db.execute("INSERT INTO cekim VALUES (?,?)", (normal(e["yazilis"]), e["madde"]))
        db.executemany("INSERT INTO ilgili VALUES (?,?,?)", [(k, e["yazilis"], "eski yazılışı") for k in hedef])
        esler += 1
    print(f"  Tanık taraması: {eklenen} madde, {esler} eski yazım eşi")


def main():
    t0 = time.time()
    gecici = HEDEF.with_suffix(".db.yeni")
    gecici.unlink(missing_ok=True)
    db = sqlite3.connect(gecici)
    db.executescript("PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;" + SEMA)
    db.executemany("INSERT INTO kaynak VALUES (?,?,?,?,?,?,?)", KAYNAKLAR)
    y = Yazici(db)
    osm_harita, koken_harita, baska_adlar = {}, {}, []
    print("Aktarım başladı…", flush=True)

    def adim(ad, islev, *args):  # CI günlüğünde hangi adımın ne kadar sürdüğü görünsün
        t = time.time()
        print(f"→ {ad}", flush=True)
        islev(*args)
        print(f"  ({time.time() - t:.0f} sn)", flush=True)

    adim("derleme", aktar_derleme, y, db)
    adim("eser kataloğu", aktar_katalog, db)
    adim("trwikt", aktar_trwikt, y, db, osm_harita)
    adim("trwikt ek", aktar_ek.aktar_vikisozluk_ek, y, db, anlam_kokleri, TUR_ESLE, IZAFET)
    adim("enwikt-ota", aktar_enwikt_ota, y, osm_harita, koken_harita)
    adim("enwikt-otk", aktar_enwikt_otk, y)
    adim("trwikt eski türkçe", aktar_trwikt_otk, y, db)
    adim("tarihî türkçe", aktar_ek.aktar_tarihi, y, db)
    adim("enwikt-tr", aktar_enwikt_tr, y, db, osm_harita, koken_harita)
    adim("zenginleştirme", zenginlestir, db, osm_harita, koken_harita)
    adim("redhouse", aktar_redhouse, y, db)
    adim("karşılık kayıtları", aktar_karsilik_kayit, y, db)
    adim("vikisöz", aktar_vikisoz, y, db)
    adim("özgün tanımlar", aktar_ozgun, y, db)
    adim("lügatler", aktar_lugat, y, db)
    adim("osmanlıca karşılıklar", aktar_ek.aktar_osmanli_ceviri, y, db, anlam_kokleri)
    adim("devellioğlu başlıkları", aktar_devellioglu, y, db)
    adim("tanık taraması", aktar_tanik_maddeleri, y, db)
    adim("bengü açıklamaları", aktar_ek.aktar_aciklamalar, db)
    adim("deyim ve terimler", aktar_ek.aktar_deyim_terim, y, db)
    adim("türkçe karşılıklar", aktar_ek.aktar_turkce_ceviri, y, db)
    adim("enwikt-tr adlar", aktar_ek.aktar_enwikt_adlar, y, db, HAM / "kaikki-tr" / "tr.jsonl")
    adim("vikipedi", aktar_ek.aktar_vikipedi, y, db, baska_adlar)
    adim("türk lehçeleri", aktar_ek.aktar_lehceler, y, db, HAM / "trwiktionary" / "trwiktionary.jsonl.gz")
    adim("yazılış düzeltmeleri", yazilislari_duzelt, db)
    adim("osmanlı dizini", kur_osmanli_dizin, db)
    adim("vikikaynak", aktar_vikikaynak, db)
    adim("eser maddeleri", aktar_ek.aktar_eserler, y, db)
    adim("vikipedi başka adlar", aktar_ek.bagla_baska_adlar, db, baska_adlar)
    adim("dizinler", db.executescript, DIZINLER)
    adim("beyit dizini", beyit_dizini.kur, db)
    adim("karşılık tablosu", kur_karsilik, db)
    adim("türkçe açıklamalar", aktar_ek.aktar_turkce_aciklamalar, db)
    adim("gönderme tanımları", gondermeleri_sona_al, db)
    adim("ana anlamlar", ana_anlamlari_sec, db)
    adim("ortak anlamlar", guven.kur, db, anlam_kokleri)
    adim("özgün tanımların dayanakları", ozgun_dayanaklari, db)
    print("→ doğruluk denetimi")
    kusur = dogruluk.denetle(db)
    print("  Dizinler tamamlanıyor…")
    db.execute("INSERT INTO kayit_fts(kayit_fts) VALUES ('optimize')")
    db.execute("INSERT INTO bilgi VALUES ('olusturma', ?)", (time.strftime("%Y-%m-%d %H:%M"),))
    db.commit()
    db.execute("VACUUM")
    db.close()
    HEDEF.unlink(missing_ok=True)
    gecici.rename(HEDEF)
    print(f"Bitti: {y.sayac} kayıt, {HEDEF.stat().st_size / 1e6:.0f} MB, {time.time() - t0:.0f} sn")
    if kusur:
        sys.exit(f"Doğruluk denetiminde {kusur} kural tutmadı (yukarıdaki ✗ satırları). Veritabanı yazıldı ama yayımlanmamalı.")


if __name__ == "__main__":
    main()
