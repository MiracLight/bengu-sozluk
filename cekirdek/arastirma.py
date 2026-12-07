"""Bengü — Rehber araştırması: sözlükte olmayan ya da anlamı kayıtlı olmayan bir kelimeyi kaynaklı olarak araştırır.

Akış (ucuzdan pahalıya; her adım başarısız olsa da diğerleri sürer):
  1. Yerel: sözlükteki kayıtlar ve yazılış eşleri, tanık derlemi (Vikikaynak'tan gelen divan / tekke / halk metinleri).
  2. Açık lisanslı çevrimiçi kaynaklar (anahtar gerekmez; dışarıya yalnız kelime gider): Türkçe / İngilizce Vikisözlük ve
     Redhouse 1890 (cevrimici.py), Vikisöz (atasözü, deyim, söz), Vikikaynak (eserlerde geçtiği yerler), Vikipedi.
  2b. İsteğe bağlı genel web araması (Ayarlar'da sağlayıcı seçildiyse ve açık kaynaklar yetersizse): sonuçlar ayrı
     "web" kaynakları olarak, düşük güven uyarısıyla gösterilir; yalnız web kaynağına dayanan bilgi işaretlenir.
  3. Yapay zekâ sentezi (ayarlardaki sağlayıcı): model YALNIZ bu kaynak pasajlarından yazar; her bilgi [n] numaralı
     kaynağa bağlanır. Kaynaksız madde, geçersiz kaynak numarası ve kaynak metinde birebir geçmeyen alıntı atılır.
Sonuç kullanıcının bilgisayarında önbelleğe alınır (%LOCALAPPDATA%\\Bengu\\arastirma.db); sözlük paketine KAYDEDİLMEZ.
Telifli sözlükler (TDK, Kubbealtı, Nişanyan) taranmaz, yalnız bağlantı verilir.
"""
import datetime
import html
import json
import re
import sqlite3
import threading
import time
import urllib.parse
import urllib.request

from . import arama, cevrimici, web, yapay
from .normal import normal

ZAMAN = 8
TAZELIK_GUN = 90
PASAJ = 420          # bir kaynaktan modele giden en uzun metin (karakter)
TOPLAM = 6000        # modele giden bütün kaynak metinlerinin üst sınırı (≈ 1500–2000 belirteç)
EN_COK_KAYNAK = 14
SURUM = 2            # önbellek biçimi değişirse artır

LISANS_WIKI = "CC BY-SA 4.0"
SITELER = {  # ad, api, sayfa kökü, lisans, tür
    "vikisoz": ("Vikisöz", "https://tr.wikiquote.org/w/api.php", "https://tr.wikiquote.org/wiki/", LISANS_WIKI, "söz"),
    "vikikaynak": ("Vikikaynak", "https://tr.wikisource.org/w/api.php", "https://tr.wikisource.org/wiki/",
                   "Kamu malı / CC BY-SA 4.0", "metin"),
    "vikipedi": ("Vikipedi", "https://tr.wikipedia.org/w/api.php", "https://tr.wikipedia.org/wiki/", LISANS_WIKI, "ansiklopedi"),
}

SISTEM = (
    "Sen Türkçe, Osmanlı Türkçesi, Arapça ve Farsça kökenli kelimeler konusunda uzman, titiz bir sözlükbilimcisin. "
    "Bir akademik sözlük için, YALNIZ sana verilen numaralı kaynak pasajlarına dayanarak bir madde taslağı hazırla. "
    "Kurallar: (1) Kaynaklarda olmayan hiçbir bilgiyi ekleme; kendi bilginle tamamlama. (2) Her anlamın ve köken bilgisinin "
    "yanına dayandığı kaynak numaralarını yaz. (3) 'gecis' listesine kelimenin geçtiği beyit, mısra, atasözü, deyim ya da "
    "cümleleri kaynak metinden HARFİ HARFİNE kopyala; kısaltma, düzeltme ya da çeviri yapma. (4) Kaynaklar yetersizse ilgili "
    "alanı boş bırak ve 'not' alanında belirt. (5) Türkçe yaz; İngilizce kaynakları Türkçeye çevirerek anlamlandır. "
    "'Web:' ile başlayan kaynaklar sözlük değildir; onları yalnız başka kaynakla uyuşuyorsa ya da başka kaynak yoksa kullan. "
    "Yalnız şu JSON nesnesini döndür, başka hiçbir metin yazma:\n"
    '{"anlamlar":[{"metin":"…","kaynak":[1]}],"koken":{"metin":"…","kaynak":[2]} veya null,'
    '"gecis":[{"tur":"beyit|mısra|atasözü|deyim|örnek|eser","metin":"…","yazar":"…","eser":"…","kaynak":3}],"not":"…"}'
)

_kilit = threading.Lock()


# ---------------- Önbellek (yalnız bu bilgisayarda) ----------------
def _onbellek():
    yol = yapay.AYAR_DOSYA.parent / "arastirma.db"
    yol.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(yol)
    db.execute("CREATE TABLE IF NOT EXISTS sonuc (anahtar TEXT PRIMARY KEY, tarih REAL, surum INTEGER, json TEXT)")
    return db


def onbellek_oku(anahtar):
    with _kilit:
        try:
            db = _onbellek()
            r = db.execute("SELECT tarih, surum, json FROM sonuc WHERE anahtar=?", (anahtar,)).fetchone()
            db.close()
        except sqlite3.Error:
            return None
    if not r or r[1] != SURUM or time.time() - r[0] > TAZELIK_GUN * 86400:
        return None
    return json.loads(r[2])


def onbellek_yaz(anahtar, sonuc):
    with _kilit:
        try:
            db = _onbellek()
            db.execute("INSERT OR REPLACE INTO sonuc VALUES (?,?,?,?)",
                       (anahtar, time.time(), SURUM, json.dumps(sonuc, ensure_ascii=False)))
            db.commit()
            db.close()
        except sqlite3.Error:
            pass


# ---------------- Kaynak toplama ----------------
def _getir(url):
    req = urllib.request.Request(url, headers=cevrimici.UA)
    with urllib.request.urlopen(req, timeout=ZAMAN) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _sade(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html.unescape(s or ""))).strip()


def _pasaj(metin, kelime, uzunluk=PASAJ):
    """Metnin kelimenin geçtiği yer çevresindeki parçası (modele gereksiz metin gitmesin)."""
    metin = re.sub(r"\s+", " ", metin or "").strip()
    if len(metin) <= uzunluk:
        return metin
    i = normal(metin).find(normal(kelime))  # normal() uzunluğu çoğunlukla korur; yaklaşık konum yeter
    i = max(0, i - uzunluk // 3) if i >= 0 else 0
    return ("…" if i else "") + metin[i:i + uzunluk].strip() + "…"


def mw_ara(site, kelime, n=4):
    """MediaWiki tam metin araması: [{baslik, url, metin}] (metin: eşleşen yerin kısa parçası)."""
    _, api, kok, _, _ = SITELER[site]
    u = (api + "?action=query&list=search&format=json&formatversion=2&srprop=snippet&srlimit=" + str(n)
         + "&srsearch=" + urllib.parse.quote(f'"{kelime}"'))
    out = []
    for r in _getir(u).get("query", {}).get("search", []):
        metin = _sade(r.get("snippet"))
        if metin:
            out.append({"baslik": r["title"], "url": kok + urllib.parse.quote(r["title"].replace(" ", "_")), "metin": metin})
    return out


def vikipedi_ozet(baslik):
    u = ("https://tr.wikipedia.org/w/api.php?action=query&prop=extracts&exintro=1&explaintext=1&redirects=1"
         "&format=json&formatversion=2&titles=" + urllib.parse.quote(baslik))
    sayfalar = _getir(u).get("query", {}).get("pages", [])
    return (sayfalar[0].get("extract") or "").strip() if sayfalar else ""


def yerel_kaynaklar(db, kelime):
    out = []
    m = arama.madde(db, kelime)
    if m:
        for k in m["kayitlar"] + m.get("esler", []):
            anl = [a["metin"] if isinstance(a, dict) else a for a in k["anlamlar"]]
            anl += [f"({a['gonderme']['baslik']}: {a['gonderme']['anlamlar'][0]})" for a in k["anlamlar"]
                    if isinstance(a, dict) and a.get("gonderme")]
            ek = f" Köken: {k['koken_ayrinti']}." if k.get("koken_ayrinti") else ""
            if anl or ek:
                out.append({"ad": f"Bengü sözlüğü: {k['kaynak_ad']}", "lisans": k["kaynak_lisans"], "url": "",
                            "tur": "sözlük", "baslik": k["baslik"], "metin": f"{k['baslik']}: " + "; ".join(anl[:4]) + ek})
    try:
        t = arama.tanik(db, kelime, "", "", 1)
    except Exception:
        t = {"satirlar": []}
    for s in t.get("satirlar", [])[:4]:
        metin = s["metin"] + (" / " + s["sonra"] if s.get("sonra") else "")
        out.append({"ad": "Bengü tanık derlemi (Vikikaynak)", "lisans": "Kamu malı / CC BY-SA 4.0", "url": s.get("url") or "",
                    "tur": "metin", "baslik": s.get("eser") or "", "yazar": s.get("yazar"), "metin": metin})
    return out


def cevrimici_kaynaklar(kelime, hatalar):
    out = []
    try:
        c = cevrimici.ara(kelime)
        hatalar += c.get("hatalar", [])
        for k in c["kaynaklar"]:
            out.append({"ad": k["ad"], "lisans": k["lisans"], "url": k["url"], "tur": "sözlük", "baslik": k.get("bicim") or kelime,
                        "metin": "; ".join(a["anlam"] for a in k["anlamlar"][:6])})
        for r in c["redhouse"][:1]:
            out.append({"ad": "Redhouse, A Turkish and English Lexicon (1890), s. " + (r["sayfa"] or "?"), "lisans": "Kamu malı",
                        "url": r["url"], "tur": "sözlük", "baslik": kelime, "metin": "(OCR) " + r["alinti"]})
    except Exception as e:
        hatalar.append(f"Vikisözlük: {type(e).__name__}")
    for site, n in (("vikisoz", 4), ("vikikaynak", 4)):
        ad, _, _, lisans, tur = SITELER[site]
        try:
            for r in mw_ara(site, kelime, n):
                out.append({"ad": f"{ad}: {r['baslik']}", "lisans": lisans, "url": r["url"], "tur": tur,
                            "baslik": r["baslik"], "metin": r["metin"]})
        except Exception as e:
            hatalar.append(f"{ad}: {type(e).__name__}")
    try:
        bul = mw_ara("vikipedi", kelime, 2)
        uygun = [r for r in bul if normal(kelime) in normal(r["baslik"])]
        if uygun:
            ozet = vikipedi_ozet(uygun[0]["baslik"])
            if ozet:
                out.append({"ad": f"Vikipedi: {uygun[0]['baslik']}", "lisans": LISANS_WIKI, "url": uygun[0]["url"],
                            "tur": "ansiklopedi", "baslik": uygun[0]["baslik"], "metin": ozet})
    except Exception as e:
        hatalar.append(f"Vikipedi: {type(e).__name__}")
    return out


def web_kaynaklari(ayar, kelime, hatalar):
    try:
        sonuclar = web.ara(ayar, f'"{kelime}" anlamı', 6)
    except Exception as e:
        hatalar.append(f"Web araması ({web.ADLAR.get(ayar['web_saglayici'], '')}): {type(e).__name__}")
        return []
    return [{"ad": f"Web: {r['alan']}" + (f" — {r['baslik']}" if r["baslik"] else ""), "url": r["url"], "tur": "web",
             "lisans": "Web sayfası (telif durumu bilinmiyor; kısa alıntı)", "baslik": r["baslik"], "metin": r["metin"]}
            for r in sonuclar]


def kaynaklari_hazirla(kaynaklar, kelime):
    """Tekrarları atar, pasajları kısaltır, numara verir, toplam uzunluğu sınırlar."""
    out, gorulen, toplam = [], set(), 0
    # web kaynakları her zaman sona: bütçe önce sözlük ve açık lisanslı kaynaklara harcansın
    for k in sorted(kaynaklar, key=lambda k: k["tur"] == "web"):
        metin = _pasaj(k["metin"], kelime)
        imza = normal(metin)[:120]
        if not metin or imza in gorulen:
            continue
        if toplam + len(metin) > TOPLAM or len(out) >= EN_COK_KAYNAK:
            continue
        gorulen.add(imza)
        toplam += len(metin)
        out.append(dict(k, metin=metin, no=len(out) + 1))
    return out


# ---------------- Yapay zekâ sentezi ve doğrulama ----------------
def istem(kelime, kaynaklar):
    satirlar = [f"Kelime: {kelime}", "", "Kaynaklar:"]
    for k in kaynaklar:
        satirlar.append(f"[{k['no']}] {k['ad']}" + (f" ({k['yazar']})" if k.get("yazar") else "") + f"\n{k['metin']}")
    return "\n".join(satirlar)


def _json_ayikla(metin):
    metin = re.sub(r"(?s)<think>.*?</think>", "", metin or "")
    m = re.search(r"(?s)\{.*\}", metin)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except ValueError:
        return None


def _numaralar(x, gecerli):
    x = x if isinstance(x, list) else [x]
    out = []
    for n in x:
        try:
            n = int(n)
        except (TypeError, ValueError):
            continue
        if n in gecerli and n not in out:
            out.append(n)
    return out


def _harfi_harfine(alinti, kaynak_metni):
    a = normal(alinti).strip(" .…")
    return len(a) >= 6 and a in normal(kaynak_metni)


def dogrula(ham, kaynaklar):
    """Model çıktısını kaynaklara karşı denetler: {anlamlar, koken, gecis, not, atilan}"""
    no = {k["no"]: k for k in kaynaklar}
    webde = {k["no"] for k in kaynaklar if k["tur"] == "web"}
    yalniz_web = lambda n: bool(n) and all(x in webde for x in n)  # noqa: E731
    atilan = 0
    anlamlar = []
    for a in (ham.get("anlamlar") or [])[:8]:
        if not isinstance(a, dict) or not str(a.get("metin") or "").strip():
            continue
        n = _numaralar(a.get("kaynak"), no)
        if n:
            anlamlar.append({"metin": str(a["metin"]).strip()[:400], "kaynak": n, "yalniz_web": yalniz_web(n)})
        else:
            atilan += 1
    koken = None
    k = ham.get("koken")
    if isinstance(k, dict) and str(k.get("metin") or "").strip():
        n = _numaralar(k.get("kaynak"), no)
        if n:
            koken = {"metin": str(k["metin"]).strip()[:400], "kaynak": n, "yalniz_web": yalniz_web(n)}
        else:
            atilan += 1
    gecis = []
    for g in (ham.get("gecis") or [])[:12]:
        if not isinstance(g, dict):
            continue
        n = _numaralar(g.get("kaynak"), no)
        metin = str(g.get("metin") or "").strip()
        if n and metin and _harfi_harfine(metin, no[n[0]]["metin"]):
            gecis.append({"tur": str(g.get("tur") or "")[:20], "metin": metin[:300], "yazar": (g.get("yazar") or None),
                          "eser": (g.get("eser") or None), "kaynak": n[0], "yalniz_web": n[0] in webde})
        else:
            atilan += 1
    return {"anlamlar": anlamlar, "koken": koken, "gecis": gecis, "not": str(ham.get("not") or "").strip()[:300],
            "atilan": atilan}


def _dogrudan_gecisler(kaynaklar, kelime):
    """Yapay zekâ olmadan da gösterilebilen geçişler: tanık derlemi ve Vikisöz / Vikikaynak eşleşmeleri."""
    out = []
    for k in kaynaklar:
        # kelime başında eşleşme: ekli biçim (meselde) sayılır, birleşik kelimenin içi (darbımesel) sayılmaz
        if k["tur"] in ("metin", "söz") and re.search(r"(?<!\w)" + re.escape(normal(kelime)), normal(k["metin"])):
            out.append({"tur": "beyit" if k["tur"] == "metin" else "söz", "metin": k["metin"], "yazar": k.get("yazar"),
                        "eser": k.get("baslik"), "kaynak": k["no"]})
    return out[:8]


def arastir(db, kelime, yenile=False):
    kelime = (kelime or "").strip()[:80]
    if not kelime:
        return {"hata": "Kelime boş."}
    anahtar = normal(kelime)
    if not yenile:
        eski = onbellek_oku(anahtar)
        if eski:
            return dict(eski, onbellekten=True)
    ayar = yapay.oku()
    hatalar = []
    toplanan = yerel_kaynaklar(db, kelime)
    web_durum = None
    if ayar["cevrimici"]:
        acik = cevrimici_kaynaklar(kelime, hatalar)
        toplanan += acik
        if web.hazir(ayar):
            # açık kaynaklarda ikiden az sözlük / söz kaydı varsa genel web araması
            if sum(1 for k in acik if k["tur"] in ("sözlük", "söz") and not k["ad"].startswith("Redhouse")) < 2:
                w = web_kaynaklari(ayar, kelime, hatalar)
                toplanan += w
                web_durum = {"saglayici": web.ADLAR[ayar["web_saglayici"]], "sonuc": len(w)}
            else:
                web_durum = {"saglayici": web.ADLAR[ayar["web_saglayici"]], "sonuc": 0, "gerekmedi": True}
    kaynaklar = kaynaklari_hazirla(toplanan, kelime)
    sonuc = {"kelime": kelime, "tarih": datetime.date.today().isoformat(), "kaynaklar": kaynaklar,
             "baglantilar": cevrimici.baglantilar(kelime), "hatalar": hatalar, "cevrimici": bool(ayar["cevrimici"]),
             "web": web_durum, "sentez": None, "gecis_dogrudan": _dogrudan_gecisler(kaynaklar, kelime), "yapay_hata": None,
             "uyari": "Bu özet yapay zekâ ile, yalnız listelenen kaynaklardan derlendi; kaynaklara bakarak doğrulayın. "
                      "Sözlüğe kaydedilmez, yalnız bu bilgisayarda saklanır."}
    if not kaynaklar:
        sonuc["yapay_hata"] = "Hiçbir kaynakta bu kelimeye ait bilgi bulunamadı."
        return sonuc
    if not yapay.hazir():
        sonuc["yapay_hata"] = "Yapay zekâ ayarlanmamış; yalnız kaynaklar gösteriliyor."
        return sonuc
    y = yapay.sohbet(SISTEM, istem(kelime, kaynaklar), azami=2500)
    if y.get("hata"):
        sonuc["yapay_hata"] = y["hata"]
        return sonuc
    ham = _json_ayikla(y["metin"])
    if ham is None:
        sonuc["yapay_hata"] = "Yapay zekânın yanıtı okunamadı."
        return sonuc
    sonuc["sentez"] = dict(dogrula(ham, kaynaklar), saglayici=y["saglayici"], model=y["model"])
    if sonuc["sentez"]["anlamlar"] or sonuc["sentez"]["gecis"]:
        onbellek_yaz(anahtar, sonuc)
    return sonuc
