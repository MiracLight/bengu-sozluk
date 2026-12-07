"""Bengü — isteğe bağlı genel web araması (Rehber araştırması için).

Yalnız kullanıcı Ayarlar'dan bir arama sağlayıcısı seçtiyse ve açık kaynaklar (Vikisözlük, Vikisöz, Vikikaynak …) yetersiz
kaldığında kullanılır. Dışarıya yalnız arama sorgusu (kelime) gider. Sonuçlar sözlük değildir: Rehber bunları ayrı ve
"düşük güven" uyarısıyla gösterir, yalnız bu bilgisayardaki önbellekte saklar.

Sağlayıcılar:
  brave   : Brave Search API (anahtar)        GET  https://api.search.brave.com/res/v1/web/search
  tavily  : Tavily (anahtar)                  POST https://api.tavily.com/search
  searxng : kullanıcının kendi SearXNG adresi  GET  <adres>/search?format=json
Telifli sözlüklerin sayfaları (TDK, Kubbealtı, Nişanyan) sonuçlardan çıkarılır; onlara yalnız bağlantı verilir.
"""
import json
import re
import urllib.parse
import urllib.request

SAGLAYICILAR = ("", "brave", "tavily", "searxng")
ADLAR = {"brave": "Brave Search", "tavily": "Tavily", "searxng": "SearXNG"}
TELIFLI = ("sozluk.gov.tr", "lugatim.com", "nisanyansozluk.com", "kubbealtilugati", "kubbealti.org.tr")
ZAMAN = 10
UA = "Bengu-sozluk/1.2"


def hazir(ayar):
    s = ayar.get("web_saglayici") or ""
    if s == "searxng":
        return bool(ayar.get("web_adres"))
    return s in ("brave", "tavily") and bool(ayar.get("web_anahtar"))


def alan(url):
    return re.sub(r"^www\.", "", urllib.parse.urlparse(url).netloc.lower())


def _json(req):
    with urllib.request.urlopen(req, timeout=ZAMAN) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _brave(ayar, sorgu, n):
    u = ("https://api.search.brave.com/res/v1/web/search?extra_snippets=true&count=" + str(n)
         + "&q=" + urllib.parse.quote(sorgu))
    d = _json(urllib.request.Request(u, headers={"Accept": "application/json", "User-Agent": UA,
                                                 "X-Subscription-Token": ayar["web_anahtar"]}))
    return [{"baslik": r.get("title") or "", "url": r.get("url") or "",
             "metin": " … ".join([r.get("description") or ""] + (r.get("extra_snippets") or [])[:2])}
            for r in (d.get("web") or {}).get("results", [])]


def _tavily(ayar, sorgu, n):
    govde = json.dumps({"query": sorgu, "max_results": n, "search_depth": "basic"}).encode("utf-8")
    d = _json(urllib.request.Request("https://api.tavily.com/search", data=govde, method="POST",
                                     headers={"Content-Type": "application/json", "User-Agent": UA,
                                              "Authorization": "Bearer " + ayar["web_anahtar"]}))
    return [{"baslik": r.get("title") or "", "url": r.get("url") or "", "metin": r.get("content") or ""}
            for r in d.get("results", [])]


def _searxng(ayar, sorgu, n):
    u = ayar["web_adres"].rstrip("/") + "/search?format=json&q=" + urllib.parse.quote(sorgu)
    d = _json(urllib.request.Request(u, headers={"Accept": "application/json", "User-Agent": UA}))
    return [{"baslik": r.get("title") or "", "url": r.get("url") or "", "metin": r.get("content") or ""}
            for r in d.get("results", [])[:n]]


def _sade(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s or "")).strip()


def ara(ayar, sorgu, n=6):
    """[{baslik, url, alan, metin}] (telifli sözlük sayfaları ve boş sonuçlar çıkarılmış). Hata olursa istisna fırlatır."""
    islev = {"brave": _brave, "tavily": _tavily, "searxng": _searxng}[ayar["web_saglayici"]]
    out = []
    for r in islev(ayar, sorgu, n):
        a = alan(r["url"])
        metin = _sade(r["metin"])
        if not r["url"].startswith("http") or not metin or any(t in a for t in TELIFLI):
            continue
        out.append({"baslik": _sade(r["baslik"]), "url": r["url"], "alan": a, "metin": metin})
    return out
