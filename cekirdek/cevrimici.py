"""Bengü — açık lisanslı çevrimiçi sözlükler ve Redhouse 1890 (Rehber araştırmasının sözlük kaynakları).

Dışarıya yalnız aranan KELİME gider; sonuçlar kaynağıyla gösterilir, Bengü'nün veritabanına kaydedilmez.

  1. Açık lisanslı kaynaklar: Türkçe Vikisözlük, İngilizce Vikisözlük (Türkçe / Osmanlı Türkçesi bölümleri).
     Kelimenin yazılış eşleri (garb / garp, büyük / küçük harf …) tek istekte birlikte sorulur.
  2. Redhouse 1890 (kamu malı): kelimenin taranmış sözlükteki sayfası; sayfa resmi Internet Archive'da açılır.
     Sayfa, uygulamayla gelen tarama metninde (veri/redhouse) aranarak bulunur — bunun için internet gerekmez.
  3. Telifli sözlükler (yalnız bağlantı): TDK Güncel Türkçe Sözlük, Kubbealtı Lugatı, Nişanyan Sözlük.
"""
import gzip
import html
import json
import re
import threading
import unicodedata
import urllib.error
import urllib.parse
from pathlib import Path

from . import ag
from .yazilis import adaylar as yazilis_adaylari

KOK = Path(__file__).resolve().parent.parent
REDHOUSE_DIZIN = KOK / "veri" / "redhouse"
REDHOUSE_KIMLIK = "redhouse-a-turkish-and-english-lexicon-1890"
LISANS = "CC BY-SA 4.0"
TRWIKT = "https://tr.wiktionary.org/"
ENWIKT = "https://en.wiktionary.org/"


def _sade(s):
    return re.sub(r"<[^>]+>", "", html.unescape(s or "")).strip()


def _kucuk(s):
    return s.replace("I", "ı").replace("İ", "i").lower()


# Çeviri yazı işaretleri kaldırılır; Türkçenin kendi harfleri (ş, ç, ğ, ı, ö, ü) DEĞİŞMEZ: "şık" başka bir kelimeye dönüşmesin
_YALIN = str.maketrans({**dict(zip("âîûêôāīūēōḥḫḳṭṣẓżẕñŋ", "aiueoaiueohhktszzznn")), "ʿ": "", "ʾ": "", "'": "", "’": "", "‘": ""})


def bicimler(kelime):
    """Kelimenin sorulacak yazılışları, en olasıdan başlayarak (müsâvî → müsavi; garb → garp: Vikisözlük bugünkü yazılışla tutar)."""
    k = _kucuk(kelime)
    return list(dict.fromkeys([kelime, k, k.translate(_YALIN)] + [a for a, _ in yazilis_adaylari(kelime)]))[:20]


def _sayfalar(kok, basliklar, ozellik):
    """MediaWiki'den birden çok sayfayı tek istekte ister: [(istenen başlık, sayfa)] istenen sırayla (yönlendirmeler izlenir)."""
    d = ag.getir_json(kok + "w/api.php?action=query&redirects=1&format=json&formatversion=2&" + ozellik
                      + "&titles=" + urllib.parse.quote("|".join(basliklar))).get("query", {})
    hedef = {x["from"]: x["to"] for x in d.get("normalized", []) + d.get("redirects", [])}
    sayfa = {s["title"]: s for s in d.get("pages", []) if not s.get("missing") and not s.get("invalid")}
    out = []
    for b in basliklar:
        t = b
        for _ in range(3):
            t = hedef.get(t, t)
        if t in sayfa:
            out.append((b, sayfa.pop(t)))
    return out


def vikimetin(sayfa):
    """prop=revisions yanıtındaki sayfanın vikimetni."""
    s = (sayfa.get("revisions") or [{}])[0]
    return s.get("slots", {}).get("main", {}).get("content") or s.get("content") or ""


def _trwikt_anlamlari(metin):
    """Türkçe Vikisözlük vikimetni: Türkçe ve Osmanlıca bölümlerindeki '#' ile başlayan tanım satırları."""
    out = []
    parcalar = re.split(r"(?m)^==([^=][^\n]*?)==\s*$", metin)
    for i in range(1, len(parcalar) - 1, 2):
        # başlık "Türkçe", "{{Dil|Türkçe}}" ya da "{{dil|tr}}" biçiminde olabilir
        dil = re.sub(r"\{\{\s*(?:[^|{}]*\|)?\s*([^|{}]*?)\s*\}\}", r"\1", parcalar[i]).strip()
        dil = {"tr": "Türkçe", "ota": "Osmanlı Türkçesi"}.get(dil, dil)
        if dil not in ("Türkçe", "Osmanlı Türkçesi", "Osmanlıca"):
            continue
        for satir in re.findall(r"(?m)^#\s*([^:*#].*)$", parcalar[i + 1]):
            t = re.sub(r"\{\{[^{}]*\}\}", "", satir)
            t = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", t)
            t = re.sub(r"'''?|<[^>]+>", "", t).strip(" .;")
            if t:
                out.append({"dil": dil, "anlam": t})
    return out


def _kaynak(ad, kok, kelime, bicim, anlamlar, dil):
    return [{"ad": ad, "lisans": LISANS, "url": kok + "wiki/" + urllib.parse.quote(bicim.replace(" ", "_")), "tur": "sözlük",
             "baslik": bicim, "bicim": bicim if bicim != kelime else None, "aciklama_dili": dil, "anlamlar": anlamlar[:8],
             "metin": "; ".join(a["anlam"] for a in anlamlar[:6])}]


def trwikt(kelime):
    """Türkçe Vikisözlük: kelime ve yazılış eşleri tek istekte; anlamı olan ilk yazılış."""
    for _, s in _sayfalar(TRWIKT, bicimler(kelime), "prop=revisions&rvprop=content&rvslots=main"):
        anlamlar = _trwikt_anlamlari(vikimetin(s))
        if anlamlar:
            return _kaynak("Türkçe Vikisözlük", TRWIKT, kelime, s["title"], anlamlar, "tr")
    return []


def _enwikt_anlamlari(bicim):
    try:
        d = ag.getir_json(ENWIKT + "api/rest_v1/page/definition/" + urllib.parse.quote(bicim.replace(" ", "_"), safe=""))
    except urllib.error.HTTPError as e:
        if e.code == 404:  # sayfa yok: hata değil, boş sonuç
            return []
        raise
    out = []
    for kod, ad in (("ota", "Osmanlı Türkçesi"), ("tr", "Türkçe")):
        for g in d.get(kod, []):
            for t in g.get("definitions", [])[:4]:
                a = _sade(t.get("definition"))
                if a:
                    out.append({"dil": ad, "tur": g.get("partOfSpeech"), "anlam": a})
    return out


def enwikt(kelime):
    """İngilizce Vikisözlük: önce kelimenin kendisi; yoksa yazılış eşlerinden sayfası olanlar."""
    anlamlar = _enwikt_anlamlari(kelime)
    if anlamlar:
        return _kaynak("İngilizce Vikisözlük", ENWIKT, kelime, kelime, anlamlar, "en")
    digerleri = [b for b in bicimler(kelime) if b != kelime]
    if digerleri:
        for _, s in _sayfalar(ENWIKT, digerleri, "prop=info")[:2]:
            anlamlar = _enwikt_anlamlari(s["title"])
            if anlamlar:
                return _kaynak("İngilizce Vikisözlük", ENWIKT, kelime, s["title"], anlamlar, "en")
    return []


# ---------------- Redhouse 1890: yerel tarama metninde sayfa bulma ----------------
_rh = None
_rh_kilit = threading.Lock()


def _katla(s):
    s = unicodedata.normalize("NFKD", s.replace("ı", "i").replace("İ", "i"))
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


_HARF = {"ş": "(?:sh|s)", "ç": "(?:ch|c|j)", "c": "(?:j|c)", "ğ": "(?:gh|g|y)", "h": "(?:kh|h)", "k": "(?:k|q)",
         "ü": "u", "ö": "o", "ı": "i", "â": "a", "î": "i", "û": "u", "'": "['’`‘]?", "-": "[\\- ]?", "e": "[ea]", "a": "[ae]"}


def _desen(w):
    return "".join(_HARF.get(c, re.escape(_katla(c))) for c in w.lower().replace("’", "'"))


def _rh_yukle():
    """[(bölüm, yaprak, sayfa no, aranan sade metin, ham metin)] — ilk kullanımda bir kez okunur."""
    global _rh
    with _rh_kilit:
        if _rh is None:
            sayfalar = []
            for p in (1, 2):
                t = REDHOUSE_DIZIN / f"p{p}_search.txt.gz"
                i = REDHOUSE_DIZIN / f"p{p}_pageindex.json.gz"
                n = REDHOUSE_DIZIN / f"p{p}_page_numbers.json"
                if not (t.exists() and i.exists()):
                    continue
                with gzip.open(t, "rt", encoding="utf-8") as f:
                    metin = f.read()
                with gzip.open(i, "rt") as f:
                    dizin = json.load(f)
                numara = {s["leafNum"]: s.get("pageNumber") or "" for s in json.loads(n.read_text(encoding="utf-8"))["pages"]} \
                    if n.exists() else {}
                for yaprak, (a, b, *_) in enumerate(dizin):
                    sayfalar.append((p, yaprak, numara.get(yaprak, ""), _katla(metin[a:b]), metin[a:b]))
            _rh = sayfalar
        return _rh


def redhouse_sayfa(kelime, en_cok=3):
    """Kelimenin Redhouse 1890'daki olası sayfaları: [{bolum, yaprak, sayfa, url, alinti}]"""
    sayfalar = _rh_yukle()
    if not sayfalar or len(kelime) < 2:
        return []
    d = _desen(kelime)
    # önce kelimenin virgül / nokta ile geçtiği sayfalar elenir; pahalı madde başı desenleri yalnız onlarda aranır (≈500 → 10 ms)
    on_eleme = re.compile(d + r"\s*[,.]")
    aday = [s for s in sayfalar if on_eleme.search(s[3])]
    kesin = re.compile(r"(?:^|\n|\s)(?:a|p|t|f|it|gr|fr)\.\s+(?:\S{1,15}\s+){0,3}?" + d + r"\s*[,.]", re.M)
    gevsek = re.compile(r"(?:^|[\s|!(])" + d + r"\s*,\s*(?:s|a|8|5|adv|v|n|prop|pl|conj|int)\s*[.,]", re.M)
    out = []
    for rx in (kesin, gevsek):
        for p, yaprak, numara, katli, ham in aday:
            m = rx.search(katli)
            if m:
                dosya = urllib.parse.quote(f"Redhouse, A Turkish and English Lexicon (1890) - Part {p}")
                out.append({"bolum": p, "yaprak": yaprak, "sayfa": numara,
                            "url": f"https://archive.org/details/{REDHOUSE_KIMLIK}/{dosya}/page/n{yaprak}/mode/1up",
                            "alinti": re.sub(r"\s+", " ", ham[max(0, m.start() - 20):m.end() + 160]).strip()})
                if len(out) >= en_cok:
                    return out
        if out:
            break
    return out


def redhouse(kelime):
    return [{"ad": "Redhouse, A Turkish and English Lexicon (1890), s. " + (r["sayfa"] or "?"), "lisans": "Kamu malı",
             "url": r["url"], "tur": "sözlük", "baslik": kelime, "aciklama_dili": "en", "ocr": True,
             "metin": "(OCR) " + r["alinti"]} for r in redhouse_sayfa(kelime, 1)]


def baglantilar(kelime):
    q = urllib.parse.quote(kelime)
    sade = urllib.parse.quote(_katla(kelime).replace("'", ""))
    return [
        {"ad": "TDK Güncel Türkçe Sözlük", "url": f"https://sozluk.gov.tr/?ara={q}"},
        {"ad": "Kubbealtı Lugatı", "url": f"https://lugatim.com/s/{sade}"},
        {"ad": "Nişanyan Sözlük", "url": f"https://www.nisanyansozluk.com/kelime/{sade}"},
        {"ad": "Vikisözlük", "url": f"https://tr.wiktionary.org/wiki/{q}"},
    ]
