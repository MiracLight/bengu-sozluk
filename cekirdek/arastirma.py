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
from concurrent.futures import ThreadPoolExecutor

from . import arama, cevrimici, web, yapay
from .normal import normal

ZAMAN = 8
TAZELIK_GUN = 90
PASAJ = 420          # bir kaynaktan modele giden en uzun metin (karakter)
TOPLAM = 6000        # modele giden bütün kaynak metinlerinin üst sınırı (≈ 1500–2000 belirteç)
EN_COK_KAYNAK = 14
SURUM = 3            # önbellek biçimi değişirse artır
SAYFA_OKU = 3        # genel web aramasında içeriği okunan en çok sayfa
SAYFA_SINIR = 1_500_000  # okunan sayfanın en çok bayt sayısı

LISANS_WIKI = "CC BY-SA 4.0"
SITELER = {  # ad, api, sayfa kökü, lisans, tür
    "vikisoz": ("Vikisöz", "https://tr.wikiquote.org/w/api.php", "https://tr.wikiquote.org/wiki/", LISANS_WIKI, "söz"),
    "vikikaynak": ("Vikikaynak", "https://tr.wikisource.org/w/api.php", "https://tr.wikisource.org/wiki/",
                   "Kamu malı / CC BY-SA 4.0", "metin"),
    "vikipedi": ("Vikipedi", "https://tr.wikipedia.org/w/api.php", "https://tr.wikipedia.org/wiki/", LISANS_WIKI, "ansiklopedi"),
}

SISTEM = (
    "Sen Türkçe, Osmanlı Türkçesi, Arapça ve Farsça kökenli kelimeler konusunda uzman, titiz bir sözlükbilimcisin. "
    "Bir akademik sözlük için, YALNIZ sana verilen numaralı kaynak pasajlarına dayanarak bir madde taslağı hazırla.\n"
    "Çalışma yolu (yanıtına yazma, yalnız uygula): önce her kaynağın gerçekten bu kelimeden mi, yoksa yazılışı benzeyen "
    "başka bir kelimeden ya da özel addan mı söz ettiğini ayır; ilgisiz kaynağı kullanma. Sonra kaynakların ortak söylediğini "
    "bul; aynı anlamı farklı sözlerle veren kaynakları tek anlamda birleştir. Anlamları en yaygın olandan başlayarak sırala; "
    "eş yazılışlı ayrı kelimeleri (ör. Arapça ve Türkçe kökenli iki ayrı kelime) ayrı anlamlar olarak ver ve 'not' alanında belirt. "
    "Kaynaklar çelişiyorsa bunu 'celiski' alanında kısaca yaz.\n"
    "Kurallar: (1) Kaynaklarda olmayan hiçbir bilgiyi ekleme; kendi bilginle tamamlama. (2) Her anlamın ve köken bilgisinin "
    "yanına dayandığı TÜM kaynak numaralarını yaz. (3) Anlamları sade, bugünkü Türkçeyle, sözlük tanımı üslubunda yaz "
    "(tam cümle değil, 'şu anlamda kullanılan' gibi dolgu sözsüz). (4) 'gecis' listesine kelimenin geçtiği beyit, mısra, atasözü, "
    "deyim ya da cümleleri kaynak metinden HARFİ HARFİNE kopyala; kısaltma, düzeltme ya da çeviri yapma. (5) Kaynaklar yetersizse "
    "ilgili alanı boş bırak ve 'not' alanında belirt. (6) Türkçe yaz; İngilizce kaynakları Türkçeye çevirerek anlamlandır. "
    "'Web:' ile başlayan kaynaklar sözlük değildir; onları yalnız başka kaynakla uyuşuyorsa ya da başka kaynak yoksa kullan. "
    "(7) 'ozet' alanına kelimeyi bir okura tek cümlede tanıtan kısa bir açıklama yaz (yine yalnız kaynaklardan).\n"
    "Yalnız şu JSON nesnesini döndür, başka hiçbir metin yazma:\n"
    '{"ozet":"…","anlamlar":[{"metin":"…","kaynak":[1,3],"not":"…"}],"koken":{"metin":"…","kaynak":[2]} veya null,'
    '"gecis":[{"tur":"beyit|mısra|atasözü|deyim|örnek|eser","metin":"…","yazar":"…","eser":"…","kaynak":3}],"celiski":"…","not":"…"}'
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


IPUCU_SOZ = re.compile(r"\b(anlam\w*|demek\w*|manas\w*|k[oö]ken\w*|arap[cç]a|fars[cç]a|t[uü]rk[cç]e|osmanl\w*|kelime\w*|"
                       r"s[oö]zc[uü]k\w*|i̇?sim|s[ıi]fat|fiil|mecaz\w*|eskimi[sş]|beyit|m[ıi]sra\w*|[sş]iir\w*)\b", re.I)


def _terimler(kelime):
    """Aranan ifadenin anlamlı kelimeleri (normal biçim)."""
    return [t for t in re.findall(r"\w+", normal(kelime)) if len(t) > 1]


def _gecer_mi(metin, kelime):
    """Kelime (ya da çok kelimeli ifadenin kelimelerinin çoğu) metinde kelime başı olarak geçiyor mu? Ekli biçim sayılır."""
    terim, n = _terimler(kelime), normal(metin or "")
    if not terim:
        return False
    say = sum(bool(re.search(r"(?<!\w)" + re.escape(t if len(t) < 5 else t[:-1]), n)) for t in terim)
    return say / len(terim) >= (1 if len(terim) == 1 else 0.6)


def _cumleler(metin):
    return [c for c in re.split(r"(?<=[.!?;…])\s+|\s+/\s+|\n+", metin) if c.strip()]


def _pasaj(metin, kelime, uzunluk=PASAJ):
    """Metnin aranan kelimeye en çok değinen parçası: cümlelere bölünür, kelimenin geçtiği ve tanım ipucu taşıyan
    ("anlamı", "Arapça", "beyit" …) cümleler puanlanır; en iyi cümle çevresinden, sınırı aşmadan bitişik cümleler eklenir.
    Böylece modele sayfanın başı değil, kelimeyi gerçekten açıklayan yer gider."""
    metin = re.sub(r"[ \t]+", " ", metin or "").strip()
    if len(metin) <= uzunluk:
        return metin
    cum = _cumleler(metin)
    terim = _terimler(kelime)
    def puan(c):
        n = normal(c)
        p = sum(3 for t in terim if re.search(r"(?<!\w)" + re.escape(t if len(t) < 5 else t[:-1]), n))
        return p + (2 if p and IPUCU_SOZ.search(c) else 0)
    puanlar = [puan(c) for c in cum]
    if not cum or max(puanlar) == 0:
        return metin[:uzunluk].rsplit(" ", 1)[0] + "…"
    i = max(range(len(cum)), key=lambda j: (puanlar[j], -j))
    bas = son = i
    toplam = len(cum[i])
    while True:  # çevresindeki cümleleri, puanı yüksek olan önce gelmek üzere ekle
        aday = [j for j in (bas - 1, son + 1) if 0 <= j < len(cum) and toplam + len(cum[j]) + 1 <= uzunluk]
        if not aday:
            break
        j = max(aday, key=lambda j: (puanlar[j], j < bas))
        toplam += len(cum[j]) + 1
        bas, son = min(bas, j), max(son, j)
    parca = " ".join(cum[bas:son + 1])
    if len(parca) > uzunluk:  # tek cümle sınırdan uzun: kelimenin çevresinden kes
        k = normal(parca).find(terim[0]) if terim else 0
        k = max(0, k - uzunluk // 3)
        parca = parca[k:k + uzunluk - 2]
    return ("…" if bas > 0 else "") + parca.strip() + ("…" if son < len(cum) - 1 else "")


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


_ATILAN_ETIKET = re.compile(r"(?is)<(script|style|noscript|nav|header|footer|aside|form|svg|iframe|button|select)\b.*?</\1>")


def sayfa_metni(html_metin):
    """HTML → okunur ana metin: betik, menü, alt bilgi gibi bölümler atılır; varsa <article>/<main> içeriği alınır;
    paragraf, liste, alıntı ve şiir satırları korunur."""
    h = _ATILAN_ETIKET.sub(" ", html_metin or "")
    h = re.sub(r"(?s)<!--.*?-->", " ", h)
    m = re.search(r"(?is)<(article|main)\b[^>]*>(.*)</\1>", h)
    if m and len(m.group(2)) > 500:
        h = m.group(2)
    h = re.sub(r"(?i)<br\s*/?>", "\n", h)
    h = re.sub(r"(?i)</(p|li|blockquote|h[1-6]|tr|div|pre|dd|dt)>", "\n", h)
    metin = html.unescape(re.sub(r"<[^>]+>", " ", h))
    satirlar = [re.sub(r"\s+", " ", x).strip() for x in metin.split("\n")]
    # menü kalıntısı gibi çok kısa satırları ve tekrarları at; şiir satırları (3+ kelime) kalır
    out, gorulen = [], set()
    for x in satirlar:
        if len(x.split()) < 3 or x in gorulen:
            continue
        gorulen.add(x)
        out.append(x)
    return "\n".join(out)


def sayfa_oku(url):
    """Bir web sayfasının okunur metni (yalnız HTML; boyut ve süre sınırlı). Hata olursa boş döner."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": web.UA, "Accept": "text/html,application/xhtml+xml"})
        with urllib.request.urlopen(req, timeout=ZAMAN) as r:
            if "html" not in (r.headers.get("Content-Type") or "html"):
                return ""
            ham = r.read(SAYFA_SINIR)
            kod = r.headers.get_content_charset() or "utf-8"
        return sayfa_metni(ham.decode(kod, "replace"))
    except Exception:  # noqa: BLE001 — okunamayan sayfa: arama parçasıyla yetinilir
        return ""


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
            for i, r in enumerate(mw_ara(site, kelime, n)):
                # ilk iki sayfanın kendisi okunur: arama parçası (≈150 harf, kesik) yerine kelimenin geçtiği tam satırlar
                metin = (_sayfa_satirlari(site, r["baslik"], kelime) if i < 2 else None) or r["metin"]
                out.append({"ad": f"{ad}: {r['baslik']}", "lisans": lisans, "url": r["url"], "tur": tur, "arama": True,
                            "baslik": r["baslik"], "metin": metin})
        except Exception as e:
            hatalar.append(f"{ad}: {type(e).__name__}")
    try:
        bul = mw_ara("vikipedi", kelime, 2)
        uygun = [r for r in bul if normal(kelime) in normal(r["baslik"])]
        if uygun:
            ozet = vikipedi_ozet(uygun[0]["baslik"])
            if ozet:
                out.append({"ad": f"Vikipedi: {uygun[0]['baslik']}", "lisans": LISANS_WIKI, "url": uygun[0]["url"],
                            "tur": "ansiklopedi", "baslik": uygun[0]["baslik"], "metin": ozet, "arama": True})
    except Exception as e:
        hatalar.append(f"Vikipedi: {type(e).__name__}")
    return out


def _vikimetin_satirlari(site, baslik):
    _, api, _, _, _ = SITELER[site]
    u = api + "?action=parse&prop=wikitext&format=json&formatversion=2&redirects=1&page=" + urllib.parse.quote(baslik)
    vm = _getir(u).get("parse", {}).get("wikitext") or ""
    return [re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]|'''?|<[^>]+>|\{\{[^}]*\}\}", r"\1", x).strip(" *:#") for x in vm.splitlines()]


def _sayfa_satirlari(site, baslik, kelime, en_cok=3):
    """Vikisöz / Vikikaynak sayfasında kelimenin geçtiği satırlar (her biri bir sonraki satırla, beyit bütün kalsın) ve
    bulundukları bölümün başlığı. Bulunamazsa None."""
    try:
        satirlar = _vikimetin_satirlari(site, baslik)
    except Exception:  # noqa: BLE001
        return None
    out, bolum = [], ""
    for i, x in enumerate(satirlar):
        if re.match(r"^=+.*=+$", x):
            bolum = re.sub(r"=+", "", x).strip()
            continue
        if x and _gecer_mi(x, kelime):
            sonraki = satirlar[i + 1] if i + 1 < len(satirlar) and satirlar[i + 1] and not satirlar[i + 1].startswith("=") else ""
            out.append((f"[{bolum}] " if bolum else "") + x + (" / " + sonraki if sonraki and len(x) < 120 else ""))
            if len(out) >= en_cok:
                break
    return "\n".join(out) or None


def web_sorgulari(kelime):
    """Kelime için birkaç farklı açıdan web sorgusu: anlam, köken ve (eski yazılışlıysa) Osmanlıca kullanım."""
    q = [f'"{kelime}" ne demek anlamı', f'"{kelime}" kelimesinin kökeni']
    if re.search(r"[âîûÂÎÛ]", kelime) or len(kelime.split()) > 1:
        q.append(f'"{kelime}" osmanlıca')
    return q


def web_oku(ayar, sorgular, kelime, hatalar, n=6):
    """Sorguları çalıştırır, sonuçları birleştirir (aynı adres bir kez), ilk sayfaların içeriğini okuyup kelimenin geçtiği
    yerlerden pasaj çıkarır. Okunamayan sayfada arama parçası kullanılır."""
    sonuclar, gorulen = [], set()
    for q in sorgular:
        try:
            for r in web.ara(ayar, q, n):
                if r["url"] not in gorulen:
                    gorulen.add(r["url"])
                    sonuclar.append(r)
        except Exception as e:  # noqa: BLE001
            hatalar.append(f"Web araması ({web.ADLAR.get(ayar['web_saglayici'], '')}): {type(e).__name__}")
            break
    # kelimeyi parçasında geçirenler önce
    sonuclar.sort(key=lambda r: not _gecer_mi(r["baslik"] + " " + r["metin"], kelime))
    sonuclar = sonuclar[:n]
    with ThreadPoolExecutor(max_workers=SAYFA_OKU) as havuz:
        icerik = list(havuz.map(sayfa_oku, [r["url"] for r in sonuclar[:SAYFA_OKU]]))
    out = []
    for i, r in enumerate(sonuclar):
        govde = icerik[i] if i < len(icerik) else ""
        metin = _pasaj(govde, kelime, PASAJ) if govde and _gecer_mi(govde, kelime) else r["metin"]
        out.append({"ad": f"Web: {r['alan']}" + (f" — {r['baslik']}" if r["baslik"] else ""), "url": r["url"], "tur": "web",
                    "lisans": "Web sayfası (telif durumu bilinmiyor; kısa alıntı)", "baslik": r["baslik"], "arama": True,
                    "okundu": bool(govde), "metin": metin})
    return out


def web_kaynaklari(ayar, kelime, hatalar):
    return web_oku(ayar, web_sorgulari(kelime), kelime, hatalar)


GUVEN_TUR = {"sözlük": 5, "katalog": 5, "söz": 4, "metin": 4, "ansiklopedi": 2, "web": 1}


def kaynaklari_hazirla(kaynaklar, kelime):
    """Kaynakları ilgiye göre sıralar, ilgisizleri atar, pasajları kısaltır, tekrarları atar, numara verir ve toplam uzunluğu
    sınırlar. Çevrimiçi aramadan gelen ama kelimeyi hiç geçirmeyen sonuç (arama motorunun yanlış eşleşmesi) atılır;
    kalanlar önce kaynak türüne (sözlük > söz / metin > ansiklopedi > web), sonra kelimeye değinme derecesine göre dizilir."""
    adaylar = []
    for sira, k in enumerate(kaynaklar):
        gecer = _gecer_mi(k["metin"] + " " + (k.get("baslik") or ""), kelime)
        if k.get("arama") and not gecer:
            continue
        metin = _pasaj(k["metin"], kelime)
        ipucu = 1 if IPUCU_SOZ.search(metin) else 0
        adaylar.append(((-GUVEN_TUR.get(k["tur"], 1), -int(gecer), -ipucu, sira), k, metin))
    adaylar.sort(key=lambda x: x[0])
    out, gorulen, toplam = [], set(), 0
    for _, k, metin in adaylar:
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
    anlamlar, gorulen = [], set()
    for a in (ham.get("anlamlar") or [])[:8]:
        if not isinstance(a, dict) or not str(a.get("metin") or "").strip():
            continue
        n = _numaralar(a.get("kaynak"), no)
        metin = str(a["metin"]).strip()[:400]
        if n and normal(metin) not in gorulen:
            gorulen.add(normal(metin))
            anlamlar.append({"metin": metin, "kaynak": n, "yalniz_web": yalniz_web(n), "guven": _guven(n, no),
                             "not": str(a.get("not") or "").strip()[:160] or None})
        else:
            atilan += 1
    koken = None
    k = ham.get("koken")
    if isinstance(k, dict) and str(k.get("metin") or "").strip():
        n = _numaralar(k.get("kaynak"), no)
        if n:
            koken = {"metin": str(k["metin"]).strip()[:400], "kaynak": n, "yalniz_web": yalniz_web(n), "guven": _guven(n, no)}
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
    return {"ozet": str(ham.get("ozet") or "").strip()[:300] if anlamlar else "", "anlamlar": anlamlar, "koken": koken,
            "gecis": gecis, "celiski": str(ham.get("celiski") or "").strip()[:300], "not": str(ham.get("not") or "").strip()[:300],
            "atilan": atilan}


def _guven(nolar, kaynak):
    """Modelin değil, kaynakların belirlediği güven: sözlük ya da iki bağımsız açık kaynak → yüksek; tek açık kaynak → orta;
    yalnız web → düşük."""
    turler = [kaynak[n]["tur"] for n in nolar]
    acik = [t for t in turler if t != "web"]
    if "sözlük" in acik or len({kaynak[n]["ad"] for n in nolar if kaynak[n]["tur"] != "web"}) >= 2:
        return "yüksek"
    return "orta" if acik else "düşük"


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
    y = yapay.sohbet(SISTEM, istem(kelime, kaynaklar), azami=3000, ozen="medium")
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


# ---------------- Şiir dizesi / mısra araştırması ----------------
DIZE_SISTEM = (
    "Sen Türk edebiyatı konusunda titiz bir araştırmacısın. Kullanıcı bir şiir dizesi (mısra) verdi. YALNIZ sana verilen "
    "numaralı kaynak pasajlarına dayanarak dizenin hangi şiirden, hangi şairden ve (varsa) hangi kitaptan olduğunu belirle. "
    "Önce her kaynağın dizeyi gerçekten içerip içermediğini denetle; yalnız benzer kelimeler geçen kaynağı kullanma. "
    "Kaynaklar farklı şair ya da şiir adı veriyorsa, dizeyi en tam ve en güvenilir biçimde (ansiklopedi, Vikisöz) verenlere "
    "dayan ve çelişkiyi 'not' alanında yaz. "
    "Kurallar: (1) Kaynaklarda açıkça olmayan hiçbir bilgiyi ekleme; kendi bilginle tamamlama. (2) Şair, şiir ve eser adlarını "
    "kaynakta geçtiği gibi yaz ve dayandığın kaynak numaralarını ver. (3) 'dizeler' listesine dizenin geçtiği yeri (öncesi ve "
    "sonrasıyla birkaç mısra) kaynak metinden HARFİ HARFİNE kopyala; düzeltme ya da çeviri yapma. (4) Kaynaklar yetersizse "
    "alanı null bırak ve 'not' alanında belirt. 'Web:' ile başlayan kaynaklar ansiklopedi değildir; dikkatli kullan. "
    "Yalnız şu JSON nesnesini döndür, başka hiçbir metin yazma:\n"
    '{"sair":{"metin":"…","kaynak":[1]} veya null,"siir":{"metin":"…","kaynak":[1]} veya null,'
    '"eser":{"metin":"…","kaynak":[2]} veya null,"dizeler":[{"metin":"…","kaynak":1}],"not":"…"}'
)


def _dize_jetonlari(metin):
    return [j for j in re.findall(r"\w+", normal(metin)) if len(j) > 1]


def _kapsama(dize, metin):
    """Dizenin kelimelerinin metinde geçme oranı (ekli biçimler kelime başıyla sayılır)."""
    jet, govde = _dize_jetonlari(dize), _dize_jetonlari(metin)
    if not jet:
        return 0.0
    return sum(any(k == j or (len(j) >= 5 and k.startswith(j[:-1])) for k in govde) for j in jet) / len(jet)


def _sayfa_baglami(site, baslik, dize, satir=3):
    """Vikisöz / Vikikaynak sayfasının vikimetninde dizenin geçtiği yer: öncesi-sonrası birkaç satır ve en yakın başlık
    (çoğunlukla şiirin adı)."""
    satirlar = _vikimetin_satirlari(site, baslik)
    en_iyi, puan = -1, 0.0
    for i, x in enumerate(satirlar):
        p = _kapsama(dize, x + " " + (satirlar[i + 1] if i + 1 < len(satirlar) else ""))
        if p > puan:
            en_iyi, puan = i, p
    if en_iyi < 0 or puan < 0.6:
        return None
    bolum = next((re.sub(r"=+", "", satirlar[j]).strip() for j in range(en_iyi, -1, -1) if re.match(r"^=+.*=+$", satirlar[j])), "")
    parca = [x for x in satirlar[max(0, en_iyi - 1):en_iyi + satir] if x and not x.startswith("=")]
    return {"bolum": bolum, "metin": " / ".join(parca)}


def katalog_eslesme(db, dize, ipucu=""):
    """Bengü eser kataloğunda (telifli eserler: ad, yazar, yıl, kitap; tam metin yok) dizenin ait olabileceği şiir.
    Şiirler çoğunlukla ilk kelimeleriyle adlanır: dizenin ilk 1-3 kelimesi (varsa şair ipucuyla) tam ad olarak aranır.
    Katalog yoksa (eski veritabanı) boş döner."""
    bul = getattr(arama, "katalog_bul", None)
    if not bul:
        return []
    kelimeler = re.findall(r"[^\W\d_]+", dize)
    out = []
    for n in (3, 2, 1):
        if len(kelimeler) < n:
            continue
        aday = " ".join(kelimeler[:n])
        try:
            sonuc = bul(db, (ipucu + " " + aday).strip()) or (bul(db, aday) if ipucu else [])
        except Exception:  # noqa: BLE001 — katalog tablosu yok
            return []
        out += [k for k in sonuc if k.get("puan", 0) >= 95 and normal(k["ad"] or "") == normal(aday)]
        if out:
            break
    return out[:3]


def _katalog_kaynagi(k):
    parca = [k["ad"], k.get("yazar") or "", k.get("tur") or "", str(k.get("yil") or ""), ("Kitap: " + k["kitap"]) if k.get("kitap") else ""]
    return {"ad": "Bengü eser kataloğu", "lisans": "Künye bilgisi", "url": k.get("url") or "", "tur": "katalog",
            "baslik": k["ad"], "yazar": k.get("yazar"), "bolum": k["ad"],
            "metin": " — ".join(x for x in parca if x) + (". " + k["notu"] if k.get("notu") else "")}


def dize_kaynaklari(dize, ipucu, hatalar):
    """Vikisöz ve Vikikaynak'ta dizeyi (önce tırnaklı tam ifade, bulunamazsa kelimelerle) arar."""
    sorgu = " ".join(re.findall(r"[^\W_]+", dize))
    out = []
    for site in ("vikisoz", "vikikaynak"):
        ad, api, kok, lisans, tur = SITELER[site]
        try:
            bul = mw_ara(site, sorgu, 4)
            if not bul:
                u = (api + "?action=query&list=search&format=json&formatversion=2&srprop=snippet&srlimit=4&srsearch="
                     + urllib.parse.quote(sorgu + (" " + ipucu if ipucu else "")))
                bul = [{"baslik": r["title"], "url": kok + urllib.parse.quote(r["title"].replace(" ", "_")),
                        "metin": _sade(r.get("snippet"))} for r in _getir(u).get("query", {}).get("search", [])]
            for i, r in enumerate(bul):
                baglam = None
                if i < 2:
                    try:
                        baglam = _sayfa_baglami(site, r["baslik"], dize)
                    except Exception:  # noqa: BLE001 — bağlam alınamazsa arama parçası yeter
                        baglam = None
                metin = (f"{baglam['bolum']}: " if baglam and baglam["bolum"] else "") + (baglam["metin"] if baglam else r["metin"])
                out.append({"ad": f"{ad}: {r['baslik']}", "lisans": lisans, "url": r["url"], "tur": tur, "arama": True,
                            "baslik": r["baslik"], "bolum": baglam["bolum"] if baglam else "", "metin": metin})
        except Exception as e:  # noqa: BLE001
            hatalar.append(f"{ad}: {type(e).__name__}")
    try:
        for r in mw_ara("vikipedi", sorgu, 2):
            out.append({"ad": f"Vikipedi: {r['baslik']}", "lisans": LISANS_WIKI, "url": r["url"], "tur": "ansiklopedi",
                        "baslik": r["baslik"], "bolum": "", "metin": r["metin"], "arama": True})
    except Exception as e:  # noqa: BLE001
        hatalar.append(f"Vikipedi: {type(e).__name__}")
    return out


def dogrula_dize(ham, kaynaklar):
    """Şair / şiir / eser adı, dayandığı kaynakta gerçekten geçmeli; dizeler kaynakta harfi harfine bulunmalı."""
    no = {k["no"]: k for k in kaynaklar}
    webde = {k["no"] for k in kaynaklar if k["tur"] == "web"}
    out, atilan = {"dizeler": []}, 0
    for alan in ("sair", "siir", "eser"):
        x = ham.get(alan)
        out[alan] = None
        if not isinstance(x, dict) or not str(x.get("metin") or "").strip():
            continue
        metin = str(x["metin"]).strip()[:120]
        desen = r"(?<!\w)" + re.escape(normal(metin)) + r"(?!\w)"  # "Çile" adı "çilekeş" içinde sayılmaz
        n = [i for i in _numaralar(x.get("kaynak"), no)
             if re.search(desen, normal(no[i]["metin"] + " " + no[i]["ad"] + " " + no[i].get("bolum", "")))]
        if n:
            out[alan] = {"metin": metin, "kaynak": n, "yalniz_web": all(i in webde for i in n)}
        else:
            atilan += 1
    for d in (ham.get("dizeler") or [])[:8]:
        if not isinstance(d, dict):
            continue
        n = _numaralar(d.get("kaynak"), no)
        metin = str(d.get("metin") or "").strip()
        if n and metin and all(_harfi_harfine(p, no[n[0]]["metin"]) or len(normal(p).strip()) < 6
                                for p in re.split(r"\s*/\s*", metin)):
            out["dizeler"].append({"metin": metin[:400], "kaynak": n[0], "yalniz_web": n[0] in webde})
        else:
            atilan += 1
    out["not"] = str(ham.get("not") or "").strip()[:300]
    out["atilan"] = atilan
    return out


def dize_arastir(db, dize, ipucu="", yenile=False):
    """Bir şiir dizesinin hangi şiirden / şairden olduğunu açık kaynaklarda (ve ayarlıysa genel webde) arar.
    Yapay zekâ ayarlıysa yalnız bu kaynaklardan şair / şiir adını çıkarır; her bilgi kaynakla doğrulanır."""
    dize = re.sub(r"\s+", " ", (dize or "")).strip(" ;,.…\"“”'")[:200]
    ipucu = (ipucu or "").strip()[:60]
    if len(_dize_jetonlari(dize)) < (1 if ipucu else 2):
        return {"hata": "Aranacak dize çok kısa."}
    anahtar = "dize:" + normal(dize) + ("|" + normal(ipucu) if ipucu else "")
    if not yenile:
        eski = onbellek_oku(anahtar)
        if eski:
            return dict(eski, onbellekten=True)
    from . import derlem
    ayar = yapay.oku()
    hatalar, toplanan, web_durum = [], [], None
    try:
        for s in derlem.ara(db, dize, boyut=3, anlamsal=False)["satirlar"]:
            if s["kapsama"] >= 0.8:
                toplanan.append({"ad": "Bengü tanık derlemi", "lisans": "Kamu malı / CC BY-SA 4.0", "url": s.get("url") or "",
                                 "tur": "metin", "baslik": s.get("siir") or s.get("eser") or "", "yazar": s.get("yazar"),
                                 "bolum": s.get("siir") or "", "metin": " / ".join(d["metin"] for d in s["dizeler"])})
    except Exception:  # noqa: BLE001
        pass
    katalog = katalog_eslesme(db, dize, ipucu)
    toplanan += [_katalog_kaynagi(k) for k in katalog]
    if katalog and not ipucu and katalog[0].get("yazar"):
        ipucu = katalog[0]["yazar"]  # katalog şairi biliyor: çevrimiçi arama onunla daraltılır
    if ayar["cevrimici"]:
        toplanan += dize_kaynaklari(dize, ipucu, hatalar)
        if katalog and katalog[0].get("telifli", True):
            # tam metin pakette yok: şiir adı + şairle de ara (Vikisöz'de şairin sayfası, şiirin Vikipedi maddesi)
            ek = dize_kaynaklari(katalog[0]["ad"] + " " + (katalog[0].get("yazar") or ""), "", hatalar)
            for k in ek:  # şiirin adını geçiren sayfa ilgilidir, dizeyi içermese de
                if _gecer_mi(k["metin"] + " " + k["baslik"], katalog[0]["ad"]):
                    k["arama"] = False
            toplanan += ek
        if web.hazir(ayar) and not any(_kapsama(dize, k["metin"]) >= 0.7 for k in toplanan):
            sorgular = [f'"{dize}" ' + (ipucu + " " if ipucu else "") + "şiir", f'"{dize}"']
            sonuclar = web_oku(ayar, sorgular, dize, hatalar)
            for r in sonuclar:
                r["bolum"] = ""
            toplanan += sonuclar
            web_durum = {"saglayici": web.ADLAR[ayar["web_saglayici"]], "sonuc": len(sonuclar)}
    kaynaklar = kaynaklari_hazirla(toplanan, dize)
    eslesme = sorted(({"kaynak": k["no"], "baslik": k.get("baslik") or "", "bolum": k.get("bolum") or "", "yazar": k.get("yazar"),
                       "metin": k["metin"], "kapsama": round(_kapsama(dize, k["metin"]), 2), "web": k["tur"] == "web"}
                      for k in kaynaklar if _kapsama(dize, k["metin"]) >= 0.6), key=lambda e: (e["web"], -e["kapsama"]))
    sonuc = {"dize": dize, "ipucu": ipucu, "tarih": datetime.date.today().isoformat(), "kaynaklar": kaynaklar, "katalog": katalog,
             "eslesme": eslesme[:6], "hatalar": hatalar, "cevrimici": bool(ayar["cevrimici"]), "web": web_durum,
             "web_ayarli": web.hazir(ayar), "sentez": None, "yapay_hata": None,
             "uyari": "Şair ve şiir bilgisi yapay zekâ ile, yalnız listelenen kaynaklardan çıkarıldı; kaynaklara bakarak doğrulayın. "
                      "Sözlüğe kaydedilmez, yalnız bu bilgisayarda saklanır."}
    if not kaynaklar:
        sonuc["yapay_hata"] = "Hiçbir kaynakta bu dize bulunamadı."
        return sonuc
    if not yapay.hazir():
        sonuc["yapay_hata"] = "Yapay zekâ ayarlanmamış; yalnız kaynaklar gösteriliyor."
        if eslesme:
            onbellek_yaz(anahtar, sonuc)
        return sonuc
    y = yapay.sohbet(DIZE_SISTEM, f"Dize: {dize}" + (f"\nKullanıcının ipucu: {ipucu}" if ipucu else "") + "\n\n"
                     + istem(dize, kaynaklar).split("\n", 1)[1], azami=2000, ozen="medium")
    if y.get("hata"):
        sonuc["yapay_hata"] = y["hata"]
        return sonuc
    ham = _json_ayikla(y["metin"])
    if ham is None:
        sonuc["yapay_hata"] = "Yapay zekânın yanıtı okunamadı."
        return sonuc
    sonuc["sentez"] = dict(dogrula_dize(ham, kaynaklar), saglayici=y["saglayici"], model=y["model"])
    if sonuc["sentez"]["sair"] or sonuc["sentez"]["siir"] or eslesme:
        onbellek_yaz(anahtar, sonuc)
    return sonuc
