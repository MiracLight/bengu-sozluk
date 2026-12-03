"""Bengü — isteğe bağlı çevrimiçi arama ("Çevrimiçi ara" düğmesi).

Yalnız kullanıcı düğmeye bastığında ve yalnız aranan KELİME gönderilerek çalışır; başka hiçbir bilgi gönderilmez.
Sonuçlar ekranda kaynağıyla gösterilir, Bengü'nün veritabanına kaydedilmez.

  1. Açık lisanslı kaynaklar (doğrudan gösterilir): Türkçe Vikisözlük, İngilizce Vikisözlük (Türkçe / Osmanlı Türkçesi).
  2. Redhouse 1890 (kamu malı): kelimenin taranmış sözlükteki sayfası; sayfa resmi Internet Archive'da açılır.
     Sayfa, uygulamayla gelen tarama metninde (veri/redhouse) aranarak bulunur — bunun için internet gerekmez.
  3. Telifli sözlükler (yalnız bağlantı): TDK Güncel Türkçe Sözlük, Kubbealtı Lugatı, Nişanyan Sözlük.
"""
import gzip
import html
import json
import re
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
REDHOUSE_DIZIN = KOK / "veri" / "redhouse"
REDHOUSE_KIMLIK = "redhouse-a-turkish-and-english-lexicon-1890"
UA = {"User-Agent": "Bengu-sozluk/1.1 (acik kaynakli egitim sozlugu; https://github.com/MiracLight/bengu-sozluk)"}
ZAMAN = 8


def _getir(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=ZAMAN) as r:
        return r.read().decode("utf-8", "replace")


def _sade(s):
    return re.sub(r"<[^>]+>", "", html.unescape(s or "")).strip()


def _trwikt(kelime):
    """Türkçe Vikisözlük: Türkçe ve Osmanlıca bölümlerindeki '#' ile başlayan tanım satırları."""
    u = ("https://tr.wiktionary.org/w/api.php?action=parse&prop=wikitext&format=json&formatversion=2&redirects=1&page="
         + urllib.parse.quote(kelime))
    d = json.loads(_getir(u))
    metin = d.get("parse", {}).get("wikitext", "")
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


def _enwikt(kelime):
    u = "https://en.wiktionary.org/api/rest_v1/page/definition/" + urllib.parse.quote(kelime)
    try:
        d = json.loads(_getir(u))
    except Exception:
        return []
    out = []
    for kod, ad in (("ota", "Osmanlı Türkçesi"), ("tr", "Türkçe")):
        for g in d.get(kod, []):
            for t in g.get("definitions", [])[:4]:
                a = _sade(t.get("definition"))
                if a:
                    out.append({"dil": ad, "tur": g.get("partOfSpeech"), "anlam": a})
    return out


# ---------------- Redhouse 1890: yerel tarama metninde sayfa bulma ----------------
_rh = None


def _katla(s):
    s = unicodedata.normalize("NFKD", s.replace("ı", "i").replace("İ", "i"))
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


_HARF = {"ş": "(?:sh|s)", "ç": "(?:ch|c|j)", "c": "(?:j|c)", "ğ": "(?:gh|g|y)", "h": "(?:kh|h)", "k": "(?:k|q)",
         "ü": "u", "ö": "o", "ı": "i", "â": "a", "î": "i", "û": "u", "'": "['’`‘]?", "-": "[\\- ]?", "e": "[ea]", "a": "[ae]"}


def _desen(w):
    return "".join(_HARF.get(c, re.escape(_katla(c))) for c in w.lower().replace("’", "'"))


def _rh_yukle():
    global _rh
    if _rh is None:
        _rh = []
        for p in (1, 2):
            t = REDHOUSE_DIZIN / f"p{p}_search.txt.gz"
            i = REDHOUSE_DIZIN / f"p{p}_pageindex.json.gz"
            n = REDHOUSE_DIZIN / f"p{p}_page_numbers.json"
            if not (t.exists() and i.exists()):
                continue
            metin = gzip.open(t, "rt", encoding="utf-8").read()
            dizin = json.load(gzip.open(i, "rt"))
            numara = {s["leafNum"]: s.get("pageNumber") or "" for s in json.loads(n.read_text(encoding="utf-8"))["pages"]} \
                if n.exists() else {}
            for yaprak, (a, b, *_) in enumerate(dizin):
                _rh.append((p, yaprak, numara.get(yaprak, ""), _katla(metin[a:b]), metin[a:b]))
    return _rh


def redhouse_sayfa(kelime, en_cok=3):
    """Kelimenin Redhouse 1890'daki olası sayfaları: [{bolum, yaprak, sayfa, url, alinti}]"""
    sayfalar = _rh_yukle()
    if not sayfalar or len(kelime) < 2:
        return []
    d = _desen(kelime)
    kesin = re.compile(r"(?:^|\n|\s)(?:a|p|t|f|it|gr|fr)\.\s+(?:\S{1,15}\s+){0,3}?" + d + r"\s*[,.]", re.M)
    gevsek = re.compile(r"(?:^|[\s|!(])" + d + r"\s*,\s*(?:s|a|8|5|adv|v|n|prop|pl|conj|int)\s*[.,]", re.M)
    out = []
    for rx in (kesin, gevsek):
        for p, yaprak, numara, katli, ham in sayfalar:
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


def baglantilar(kelime):
    q = urllib.parse.quote(kelime)
    sade = urllib.parse.quote(_katla(kelime).replace("'", ""))
    return [
        {"ad": "TDK Güncel Türkçe Sözlük", "url": f"https://sozluk.gov.tr/?ara={q}"},
        {"ad": "Kubbealtı Lugatı", "url": f"https://lugatim.com/s/{sade}"},
        {"ad": "Nişanyan Sözlük", "url": f"https://www.nisanyansozluk.com/kelime/{sade}"},
        {"ad": "Vikisözlük", "url": f"https://tr.wiktionary.org/wiki/{q}"},
    ]


def ara(kelime):
    """Düğmeye basıldığında: açık kaynaklar (internet), Redhouse sayfası (yerel dizin + bağlantı), telifli sözlüklere bağlantı."""
    kelime = (kelime or "").strip()[:60]
    sonuc = {"kelime": kelime, "kaynaklar": [], "redhouse": [], "baglantilar": baglantilar(kelime), "hatalar": []}
    if not kelime:
        return sonuc
    from .yazilis import adaylar as yazilis_adaylari
    # garb → garp, kalb → kalp: Vikisözlük kelimeyi bugünkü yazılışıyla tutar
    adaylar = list(dict.fromkeys([kelime, _katla(kelime).replace("'", "")] + [a for a, _ in yazilis_adaylari(kelime)]))
    for ad, islev, url in (("Türkçe Vikisözlük", _trwikt, "https://tr.wiktionary.org/wiki/"),
                           ("İngilizce Vikisözlük", _enwikt, "https://en.wiktionary.org/wiki/")):
        for a in adaylar:
            try:
                anlamlar = islev(a)
            except Exception as e:  # bağlantı yok / zaman aşımı: diğer kaynaklarla devam
                sonuc["hatalar"].append(f"{ad}: {type(e).__name__}")
                break
            if anlamlar:
                sonuc["kaynaklar"].append({"ad": ad, "lisans": "CC BY-SA 4.0", "url": url + urllib.parse.quote(a),
                                           "aciklama_dili": "en" if ad.startswith("İngilizce") else "tr", "anlamlar": anlamlar[:8],
                                           "bicim": a if a != kelime else None})
                break
    sonuc["redhouse"] = redhouse_sayfa(kelime)
    return sonuc
