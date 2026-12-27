"""Bengü — genel web araması (Rehber araştırması için).

Açık kaynaklar (Vikisözlük, Vikisöz, Vikikaynak …) yetersiz kaldığında kullanılır. Dışarıya yalnız arama sorgusu (kelime)
gider. Sonuçlar sözlük değildir: Rehber bunları ayrı ve "düşük güven" uyarısıyla gösterir, yalnız bu bilgisayardaki
önbellekte saklar. Ayarlar'dan kapatılabilir.

Sağlayıcılar:
  ucretsiz : anahtarsız (varsayılan). Tavily'nin anahtarsız kullanımı; kotası dolarsa Firecrawl'ın anahtarsız araması.
             İkisi de IP adresi başına sınırlıdır ve sorguyu kayda alabilir.
  brave    : Brave Search API (anahtar)        GET  https://api.search.brave.com/res/v1/web/search
  tavily   : Tavily (anahtar)                  POST https://api.tavily.com/search
  searxng  : kullanıcının kendi SearXNG adresi  GET  <adres>/search?format=json
Telifli sözlüklerin sayfaları (TDK, Kubbealtı, Nişanyan) sonuçlardan çıkarılır; onlara yalnız bağlantı verilir.
"""
import re
import urllib.parse

from . import ag

SAGLAYICILAR = ("", "ucretsiz", "brave", "tavily", "searxng")
ADLAR = {"ucretsiz": "ücretsiz web araması", "brave": "Brave Search", "tavily": "Tavily", "searxng": "SearXNG"}
TELIFLI = ("sozluk.gov.tr", "lugatim.com", "nisanyansozluk.com", "kubbealtilugati", "kubbealti.org.tr")
# Aramada istenmeyen siteler: telifliler ve zaten doğrudan sorulan Viki siteleri
_HARIC = ["sozluk.gov.tr", "lugatim.com", "nisanyansozluk.com", "kubbealti.org.tr", "tr.wikipedia.org", "tr.wiktionary.org"]
ZAMAN = 10


def hazir(ayar):
    s = ayar.get("web_saglayici") or ""
    if s == "searxng":
        return bool(ayar.get("web_adres"))
    return s == "ucretsiz" or (s in ("brave", "tavily") and bool(ayar.get("web_anahtar")))


def alan(url):
    return re.sub(r"^www\.", "", urllib.parse.urlparse(url).netloc.lower())


def _brave(ayar, sorgu, n):
    u = ("https://api.search.brave.com/res/v1/web/search?extra_snippets=true&count=" + str(n)
         + "&q=" + urllib.parse.quote(sorgu))
    d = ag.getir_json(u, basliklar={"Accept": "application/json", "X-Subscription-Token": ayar["web_anahtar"]}, zaman=ZAMAN)
    return [{"baslik": r.get("title") or "", "url": r.get("url") or "",
             "metin": " … ".join([r.get("description") or ""] + (r.get("extra_snippets") or [])[:2])}
            for r in (d.get("web") or {}).get("results", [])]


def _tavily(ayar, sorgu, n):
    # sayfa metni aynı yanıtta gelir (include_raw_content): sayfalar ayrıca indirilmez
    yetki = {"Authorization": "Bearer " + ayar["web_anahtar"]} if ayar.get("web_anahtar") else {"X-Tavily-Access-Mode": "keyless"}
    d = ag.getir_json("https://api.tavily.com/search", basliklar=yetki, zaman=ZAMAN,
                      veri={"query": sorgu, "max_results": n, "search_depth": "basic", "include_raw_content": "text",
                            "exclude_domains": _HARIC})
    return [{"baslik": r.get("title") or "", "url": r.get("url") or "", "metin": r.get("content") or "",
             "icerik": (r.get("raw_content") or "")[:200_000]} for r in d.get("results", [])]


def _firecrawl(ayar, sorgu, n):
    d = ag.getir_json("https://api.firecrawl.dev/v2/search", veri={"query": sorgu, "limit": n}, zaman=ZAMAN)
    return [{"baslik": r.get("title") or "", "url": r.get("url") or "", "metin": r.get("description") or ""}
            for r in (d.get("data") or {}).get("web") or []]


def _ucretsiz(ayar, sorgu, n):
    """Anahtarsız arama: Tavily; kotası dolduysa ya da ulaşılamıyorsa Firecrawl."""
    try:
        return _tavily({}, sorgu, n)
    except Exception:  # noqa: BLE001
        return _firecrawl({}, sorgu, n)


def _searxng(ayar, sorgu, n):
    u = ayar["web_adres"].rstrip("/") + "/search?format=json&q=" + urllib.parse.quote(sorgu)
    d = ag.getir_json(u, basliklar={"Accept": "application/json"}, zaman=ZAMAN)
    return [{"baslik": r.get("title") or "", "url": r.get("url") or "", "metin": r.get("content") or ""}
            for r in d.get("results", [])[:n]]


def _sade(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s or "")).strip()


def ara(ayar, sorgu, n=6):
    """[{baslik, url, alan, metin, icerik?}] (telifli sözlük sayfaları ve boş sonuçlar çıkarılmış). Hata olursa istisna fırlatır."""
    islev = {"ucretsiz": _ucretsiz, "brave": _brave, "tavily": _tavily, "searxng": _searxng}[ayar["web_saglayici"]]
    out = []
    for r in islev(ayar, sorgu, n):
        a = alan(r["url"])
        metin = _sade(r["metin"])
        if not r["url"].startswith("http") or not metin or any(t in a for t in TELIFLI):
            continue
        out.append({"baslik": _sade(r["baslik"]), "url": r["url"], "alan": a, "metin": metin, "icerik": r.get("icerik") or ""})
    return out
