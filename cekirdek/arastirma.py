"""Bengü — Rehber araştırması: sözlükte olmayan ya da anlamı kayıtlı olmayan bir kelimeyi kaynaklı olarak araştırır.

Bütün kaynaklara AYNI ANDA sorulur; her sonuç geldiği anda ekrana gider (akis / dize_akis olay üretir, arastir /
dize_arastir aynı akışı sonuna kadar okuyup tek sonuç döndürür):
  1. Yerel, hemen: sözlükteki kayıtlar, yazılış eşleri, parçalardan çıkarım (cikarim.py), tanık derlemi.
  2. Açık lisanslı çevrimiçi kaynaklar (anahtar gerekmez; dışarıya yalnız kelime gider): Türkçe / İngilizce Vikisözlük ve
     Redhouse 1890 (cevrimici.py), Vikisöz (atasözü, deyim, söz), Vikikaynak (eserlerde geçtiği yerler), Vikipedi, Vikiveri.
  2b. Genel web araması (web.py; Ayarlar'dan kapatılabilir), yalnız açık kaynaklar yetersizse: sonuçlar ayrı "web"
     kaynakları olarak, düşük güven uyarısıyla gösterilir; yalnız web kaynağına dayanan bilgi işaretlenir.
  3. Yapay zekâ sentezi (ayarlardaki sağlayıcı): model YALNIZ bu kaynak pasajlarından yazar; her bilgi [n] numaralı
     kaynağa bağlanır. Kaynaksız madde, geçersiz kaynak numarası ve kaynak metinde birebir geçmeyen alıntı atılır.
     Denetimi geçen her anlam, yanıtın geri kalanı beklenmeden gösterilir.
  4. Hiçbir kaynak anlamı vermiyorsa yapay zekâ tahmini (yalnız ekranda; açıkça "kaynağa dayanmıyor" uyarısıyla).
Yavaş kalan kaynak ötekileri bekletmez: yeterli kaynak gelince özet başlar, geç gelen kaynak listeye sonradan eklenir.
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
from concurrent.futures import ThreadPoolExecutor

from . import ag, arama, cevrimici, cikarim, okul, web, yapay
from .normal import normal

TAZELIK_GUN = 90
TAHMIN_GUN = 7       # kaynaksız yapay zekâ tahmini daha kısa saklanır: kaynaklar yeniden denensin
KAYNAK_GUN, BOS_GUN = 30, 1  # tek kaynağın yanıtı / "bulunamadı" yanıtı kaç gün saklanır
PASAJ = 420          # bir kaynaktan modele giden en uzun metin (karakter)
TOPLAM = 6000        # modele giden bütün kaynak metinlerinin üst sınırı (≈ 1500–2000 belirteç)
EN_COK_KAYNAK = 14
SURUM = 4            # önbellek biçimi değişirse artır
SAYFA_OKU = 3        # genel web aramasında içeriği okunan en çok sayfa
SAYFA_SINIR = 1_500_000  # okunan sayfanın en çok bayt sayısı
SAYFA_ZAMAN = 5      # web sayfası okuma beklemesi (sn)
WEB_BEKLE = 1.5      # açık sözlükler bu sürede yanıt vermezse web araması da başlatılır (sn)

LISANS_WIKI = "CC BY-SA 4.0"
SITELER = {  # ad, api, sayfa kökü, lisans, tür
    "vikisoz": ("Vikisöz", "https://tr.wikiquote.org/w/api.php", "https://tr.wikiquote.org/wiki/", LISANS_WIKI, "söz"),
    "vikikaynak": ("Vikikaynak", "https://tr.wikisource.org/w/api.php", "https://tr.wikisource.org/wiki/",
                   "Kamu malı / CC BY-SA 4.0", "metin"),
    "vikipedi": ("Vikipedi", "https://tr.wikipedia.org/w/api.php", "https://tr.wikipedia.org/wiki/", LISANS_WIKI, "ansiklopedi"),
}
SOZLUKLER = ("Türkçe Vikisözlük", "İngilizce Vikisözlük", "Vikisöz")  # bunlar bitince web'e gerek var mı belli olur
WEB_AD = "Genel web"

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
    db.execute("CREATE TABLE IF NOT EXISTS kaynak (anahtar TEXT PRIMARY KEY, tarih REAL, surum INTEGER, json TEXT)")
    return db


def onbellek_oku(anahtar):
    if okul.acik():  # daha önce internetten derlenmiş yanıtlar da gösterilmez
        return None
    with _kilit:
        try:
            db = _onbellek()
            r = db.execute("SELECT tarih, surum, json FROM sonuc WHERE anahtar=?", (anahtar,)).fetchone()
            db.close()
        except sqlite3.Error:
            return None
    if not r or r[1] != SURUM or time.time() - r[0] > TAZELIK_GUN * 86400:
        return None
    sonuc = json.loads(r[2])
    return None if sonuc.get("tahmin") and time.time() - r[0] > TAHMIN_GUN * 86400 else sonuc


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


def _saklanan(ad, kelime, islev, yenile):
    """Kaynağın bu kelime için son yanıtı saklıysa onu verir; değilse sorar ve saklar (boş yanıt kısa süre). Böylece aynı
    kelimeye yeniden bakınca ağ beklenmez ve sitelere gereksiz istek gitmez. İş parçacığında çalışır."""
    anahtar = ad + ":" + normal(kelime)
    if not yenile:
        with _kilit:
            try:
                db = _onbellek()
                r = db.execute("SELECT tarih, surum, json FROM kaynak WHERE anahtar=?", (anahtar,)).fetchone()
                db.close()
            except sqlite3.Error:
                r = None
        if r and r[1] == SURUM and time.time() - r[0] < (KAYNAK_GUN if r[2] != "[]" else BOS_GUN) * 86400:
            return json.loads(r[2])
    sonuc = islev()
    with _kilit:
        try:
            db = _onbellek()
            db.execute("INSERT OR REPLACE INTO kaynak VALUES (?,?,?,?)",
                       (anahtar, time.time(), SURUM, json.dumps(sonuc, ensure_ascii=False)))
            db.commit()
            db.close()
        except sqlite3.Error:
            pass
    return sonuc


# ---------------- Kaynak toplama ----------------
def _getir(url):
    return ag.getir_json(url)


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


def _tirnakli(kelime):
    return '"' + kelime.replace('"', " ") + '"'


def mw_ara(site, sorgu, n=4, oku=2):
    """MediaWiki tam metin araması; ilk `oku` sayfanın vikimetni de aynı istekte gelir:
    [{baslik, url, metin (eşleşen yerin kısa parçası), vikimetin}]"""
    _, api, kok, _, _ = SITELER[site]
    q = urllib.parse.quote(sorgu)
    u = f"{api}?action=query&format=json&formatversion=2&list=search&srprop=snippet&srlimit={n}&srsearch={q}"
    if oku:
        u += f"&generator=search&gsrlimit={oku}&gsrsearch={q}&prop=revisions&rvprop=content&rvslots=main"
    d = _getir(u).get("query", {})
    sayfa = {s["title"]: cevrimici.vikimetin(s) for s in d.get("pages", [])}
    out = []
    for r in d.get("search", []):
        metin = _sade(r.get("snippet"))
        if metin or sayfa.get(r["title"]):
            out.append({"baslik": r["title"], "url": kok + urllib.parse.quote(r["title"].replace(" ", "_")), "metin": metin,
                        "vikimetin": sayfa.get(r["title"], "")})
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
        ham, basliklar = ag.getir(url, basliklar={"Accept": "text/html,application/xhtml+xml"}, zaman=SAYFA_ZAMAN, azami=SAYFA_SINIR)
        if "html" not in (basliklar.get("Content-Type") or "html"):
            return ""
        return sayfa_metni(ham.decode(basliklar.get_content_charset() or "utf-8", "replace"))
    except Exception:  # noqa: BLE001 — okunamayan sayfa: arama parçasıyla yetinilir
        return ""


def _vikipedi(kelime):
    """Vikipedi: arama ve bulunan sayfaların giriş paragrafı tek istekte. Başlığında kelime geçen iki sayfa; yoksa girişinde
    kelimeyi geçiren ilk sayfa (duyulmamış ad, yer, kavram çoğunlukla başka bir maddenin içinde anlatılır)."""
    ad, api, _, lisans, tur = SITELER["vikipedi"]
    d = _getir(f"{api}?action=query&format=json&formatversion=2&generator=search&gsrlimit=5&gsrsearch="
               + urllib.parse.quote(_tirnakli(kelime))
               + "&prop=extracts%7Cinfo&exintro=1&explaintext=1&exlimit=max&inprop=url").get("query", {})
    sayfalar = [s for s in sorted(d.get("pages", []), key=lambda s: s.get("index", 0)) if (s.get("extract") or "").strip()]
    k = normal(kelime)
    tam = sorted((s for s in sayfalar if k in normal(s["title"])), key=lambda s: normal(s["title"]) != k)
    secilen = tam[:2] or [s for s in sayfalar if _gecer_mi(s["extract"], kelime)][:1]
    return [{"ad": f"{ad}: {s['title']}", "lisans": lisans, "url": s.get("canonicalurl") or s.get("fullurl") or "", "tur": tur,
             "baslik": s["title"], "metin": s["extract"].strip(), "arama": True} for s in secilen]


_VERI_BOS = re.compile(r"anlam ayrım|disambiguation|wikimedia|vikimedya", re.I)


def _vikiveri(kelime):
    """Vikiveri: adı kelimeyle birebir aynı olan kişi, yer, eser, kavram kayıtlarının tek satırlık tanımları."""
    d = _getir("https://www.wikidata.org/w/api.php?action=wbsearchentities&format=json&formatversion=2&type=item&limit=7"
               "&language=tr&uselang=tr&search=" + urllib.parse.quote(kelime))
    out = []
    for r in d.get("search", []):
        tanim = _sade(r.get("description"))
        if tanim and normal((r.get("match") or {}).get("text") or r.get("label")) == normal(kelime) and not _VERI_BOS.search(tanim):
            ad = r.get("label") or kelime
            out.append({"ad": f"Vikiveri: {ad}", "lisans": "CC0", "url": "https://www.wikidata.org/wiki/" + r["id"],
                        "tur": "ansiklopedi", "baslik": ad, "metin": f"{ad}: {tanim}"})
    return out[:3]


def _viki_metinleri(site, kelime):
    """Vikisöz / Vikikaynak: kelimenin geçtiği satırlar (ilk iki sayfada tam satır, ötekilerde arama parçası)."""
    ad, _, _, lisans, tur = SITELER[site]
    return [{"ad": f"{ad}: {r['baslik']}", "lisans": lisans, "url": r["url"], "tur": tur, "arama": True, "baslik": r["baslik"],
             "metin": _sayfa_satirlari(r["vikimetin"], kelime) or r["metin"]} for r in mw_ara(site, _tirnakli(kelime))]


def kaynak_isleri(kelime, mod="tam"):
    """Aynı anda sorulacak çevrimiçi kaynaklar, gösterim sırasıyla: {ad: işlev → kaynak listesi}. İşlevler veritabanına
    dokunmaz. "hafif": anlamı zaten bilinen kelime için yalnız ansiklopedi ve söz kaynakları."""
    if mod == "hafif":
        return {"Vikipedi": lambda: _vikipedi(kelime), "Vikiveri": lambda: _vikiveri(kelime),
                "Vikisöz": lambda: _viki_metinleri("vikisoz", kelime)}
    return {"Türkçe Vikisözlük": lambda: cevrimici.trwikt(kelime), "İngilizce Vikisözlük": lambda: cevrimici.enwikt(kelime),
            "Redhouse 1890": lambda: cevrimici.redhouse(kelime), "Vikisöz": lambda: _viki_metinleri("vikisoz", kelime),
            "Vikikaynak": lambda: _viki_metinleri("vikikaynak", kelime), "Vikipedi": lambda: _vikipedi(kelime),
            "Vikiveri": lambda: _vikiveri(kelime)}


def yerel_kaynaklar(db, kelime):
    out = []
    m = arama.madde(db, kelime)
    if m:
        for k in m["kayitlar"] + m.get("esler", []):
            anl = [a["metin"] if isinstance(a, dict) else a for a in k["anlamlar"]]
            anl += [f"({a['gonderme']['baslik']}: {a['gonderme']['anlamlar'][0]})" for a in k["anlamlar"]
                    if isinstance(a, dict) and a.get("gonderme")]
            ek = f" Köken: {k['koken_ayrinti']}." if k.get("koken_ayrinti") else ""
            if anl:  # yalnız madde başı olan kayıt ("… Lûgat'ında geçer") anlam kaynağı sayılmaz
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


def _vikimetin_satirlari(vikimetin):
    return [re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]|'''?|<[^>]+>|\{\{[^}]*\}\}", r"\1", x).strip(" *:#") for x in vikimetin.splitlines()]


def _sayfa_satirlari(vikimetin, kelime, en_cok=3):
    """Vikisöz / Vikikaynak sayfasında kelimenin geçtiği satırlar (her biri bir sonraki satırla, beyit bütün kalsın) ve
    bulundukları bölümün başlığı. Bulunamazsa None."""
    satirlar = _vikimetin_satirlari(vikimetin)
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
    q = [f'"{kelime}" nedir, ne demek', f'"{kelime}" kelimesinin kökeni']
    if re.search(r"[âîûÂÎÛ]", kelime) or len(kelime.split()) > 1:
        q.append(f'"{kelime}" osmanlıca')
    return q


def web_oku(ayar, sorgular, kelime, hatalar, n=6):
    """Sorguları aynı anda çalıştırır, sonuçları birleştirir (aynı adres bir kez), ilk sayfaların içeriğini okuyup kelimenin
    geçtiği yerlerden pasaj çıkarır (arama servisi sayfa metnini verdiyse yeniden indirilmez). Okunamayan sayfada arama
    parçası kullanılır. Anahtarsız aramada kota IP başına olduğundan yalnız ilk sorgu sorulur."""
    if ayar["web_saglayici"] == "ucretsiz":
        sorgular = sorgular[:1]

    def sor(q):
        try:
            return web.ara(ayar, q, n)
        except Exception as e:  # noqa: BLE001
            return e
    sonuclar, gorulen = [], set()
    with ThreadPoolExecutor(max_workers=SAYFA_OKU) as havuz:
        yanitlar = list(havuz.map(sor, sorgular))
        for y in yanitlar:
            for r in y if isinstance(y, list) else []:
                if r["url"] not in gorulen:
                    gorulen.add(r["url"])
                    sonuclar.append(r)
        hata = next((y for y in yanitlar if isinstance(y, Exception)), None)
        if hata is not None:
            hatalar.append(f"Web araması ({web.ADLAR.get(ayar['web_saglayici'], '')}): {type(hata).__name__}")
        # kelimeyi parçasında geçirenler önce
        sonuclar.sort(key=lambda r: not _gecer_mi(r["baslik"] + " " + r["metin"], kelime))
        sonuclar = sonuclar[:n]
        icerik = list(havuz.map(lambda r: r.get("icerik") or sayfa_oku(r["url"]), sonuclar[:SAYFA_OKU]))
    out = []
    for i, r in enumerate(sonuclar):
        govde = icerik[i] if i < len(icerik) else r.get("icerik") or ""
        metin = _pasaj(govde, kelime, PASAJ) if govde and _gecer_mi(govde, kelime) else r["metin"]
        out.append({"ad": f"Web: {r['alan']}" + (f" — {r['baslik']}" if r["baslik"] else ""), "url": r["url"], "tur": "web",
                    "lisans": "Web sayfası (telif durumu bilinmiyor; kısa alıntı)", "baslik": r["baslik"], "arama": True,
                    "okundu": bool(govde), "metin": metin})
    return out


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
    m = re.search(r"(?s)\{.*\}", re.sub(r"(?s)<think>.*?</think>", "", metin or ""))
    if not m:
        return None
    try:
        return json.loads(m.group(0), strict=False)
    except ValueError:
        return None


_cozucu = json.JSONDecoder(strict=False)


def _kismi_json(metin):
    """Henüz bitmemiş (ya da yarıda kesilmiş) yanıttan TAMAMLANMIŞ parçalar: özet, listelerin biten öğeleri, köken, şair …
    Yarım kalan son öğe alınmaz. Sonuç yine dogrula / dogrula_dize'den geçirilir."""
    metin, out = re.sub(r"(?s)<think>.*?(?:</think>|$)", "", metin or ""), {}
    m = re.search(r'"ozet"\s*:\s*("(?:[^"\\]|\\.)*")', metin)
    if m:
        try:
            out["ozet"] = json.loads(m.group(1), strict=False)
        except ValueError:
            pass
    for alan in ("anlamlar", "gecis", "dizeler"):
        m = re.search(r'"%s"\s*:\s*\[' % alan, metin)
        i = m.end() if m else None
        while i is not None:
            i = re.compile(r"[\s,]*").match(metin, i).end()
            if metin[i:i + 1] != "{":
                break
            try:
                oge, i = _cozucu.raw_decode(metin, i)
            except ValueError:
                break
            out.setdefault(alan, []).append(oge)
    for alan in ("koken", "sair", "siir", "eser"):
        m = re.search(r'"%s"\s*:\s*(?=\{)' % alan, metin)
        if m:
            try:
                out[alan] = _cozucu.raw_decode(metin, m.end())[0]
            except ValueError:
                pass
    return out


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


# ---------------- Akış: kaynaklara aynı anda sor, geleni hemen ver ----------------
class _Akis:
    """Bir araştırmanın ortak yürütücüsü. Yöntemleri olay (sözlük) üretir; beklerken None üretir ki çağıran, sayfadan
    çıkılıp çıkılmadığını denetleyebilsin."""

    def __init__(self, konu, yenile, ayar):
        self.konu, self.yenile, self.ayar = konu, yenile, ayar
        self.yaris, self.basladi = ag.Yaris(), time.monotonic()
        self.hatalar, self.gelen, self.sira, self.sayac = [], {}, [], 0
        self.web = {"saglayici": web.ADLAR[ayar["web_saglayici"]], "sonuc": 0} if web.hazir(ayar) else None
        self.kaynaklar = []  # numaralı son liste (numarala)

    def baslat(self, isler):
        for ad, islev in isler.items():
            self.sira.append(ad)
            self.yaris.baslat(ad, lambda a=ad, i=islev: _saklanan(a, self.konu, i, self.yenile))

    def web_baslat(self, sorgular):
        self.sira.append(WEB_AD)
        hatalar = self.hatalar  # iş parçacığından yalnız ekleme yapılır
        self.yaris.baslat(WEB_AD, lambda: _web_kaynaklari(self.ayar, sorgular, self.konu, hatalar, self.yenile))

    def ekle(self, ad, kaynaklar):
        """Yerel ya da çevrimiçi kaynakları kaydeder; her birine ekrandaki kartla eşleşen değişmez bir kimlik verir."""
        for k in kaynaklar:
            self.sayac += 1
            k["id"] = self.sayac
        self.gelen[ad] = kaynaklar

    def cevrimici(self):
        return [k for ad in self.sira for k in self.gelen.get(ad, [])]

    def isle(self, olay):
        """Biten kaynağı ekrana gidecek olaya çevirir. Özet başladıktan sonra gelen kaynak listenin sonuna numara alır."""
        ad, durum, deger = olay
        ms = round((time.monotonic() - self.basladi) * 1000)
        if durum == "hata":
            self.hatalar.append(f"{ad}: {type(deger).__name__}")
            return {"t": "kaynak", "ad": ad, "ms": ms, "hata": "yogun" if isinstance(deger, ag.Yogun) else "ulasilamadi", "kaynaklar": []}
        self.ekle(ad, deger)
        if ad == WEB_AD:
            self.web["sonuc"] = len(deger)
        if self.kaynaklar:
            yeni = [k for k in kaynaklari_hazirla(deger, self.konu)
                    if normal(k["metin"])[:120] not in {normal(x["metin"])[:120] for x in self.kaynaklar}]
            for k in yeni:
                k["no"], k["gec"] = len(self.kaynaklar) + 1, True
                self.kaynaklar.append(k)
        else:
            yeni = [{a: b for a, b in k.items() if a != "no"} for k in kaynaklari_hazirla(deger, self.konu)]
        return {"t": "kaynak", "ad": ad, "ms": ms, "kaynaklar": yeni}

    def topla(self, web_sorgu, yeter):
        """Kaynaklar geldikçe olay üretir; yeter(geçen süre) doğru olunca ya da hepsi bitince durur.
        web_sorgu(geçen süre): web araması gerekiyorsa sorgular, gerekmiyorsa boş."""
        while True:
            gecen = time.monotonic() - self.basladi
            if self.web and WEB_AD not in self.sira:
                sorgular = web_sorgu(gecen)
                if sorgular:
                    self.web_baslat(sorgular)
                    yield {"t": "basladi", "ad": WEB_AD}
            if not self.yaris.bekleyen or yeter(gecen):
                break
            olay = self.yaris.al(0.25)
            yield self.isle(olay) if olay else None
        if self.web and WEB_AD not in self.sira:
            self.web["gerekmedi"] = True

    def numarala(self, yerel):
        self.kaynaklar = kaynaklari_hazirla(yerel + self.cevrimici(), self.konu)
        return self.kaynaklar

    def sentezle(self, sistem, istem_, azami, denetle, canli):
        """Kaynakları modele okutur. canli: anlamlar yazıldıkça {"t": "sentez"} olayları. Dönüş: (denetlenmiş sentez, hata)."""
        haric, hata = (), None
        for _ in range(2):  # yanıtı okunamayan ücretsiz servis bir kez başkasıyla değiştirilir
            metin, servis, model = "", None, None
            if canli:
                imza = None
                self.yaris.baslat_akis("yapay", lambda h=haric: yapay.sohbet_akis(sistem, istem_, azami, "medium", h))
                while "yapay" in self.yaris.bekleyen:
                    olay = self.yaris.al(0.25)
                    if not olay:
                        yield None
                    elif olay[0] != "yapay":
                        yield self.isle(olay)
                    elif olay[1] == "hata":
                        hata = yapay.hata_metni(olay[2])
                    elif olay[1] == "parca" and olay[2][0] == "servis":
                        metin, servis, model = "", olay[2][1], olay[2][2]
                        yield {"t": "yapay", "saglayici": servis, "model": model}
                    elif olay[1] == "parca":
                        metin += olay[2][1]
                        if '"' in olay[2][1] or "}" in olay[2][1]:
                            kismi = _kismi_json(metin)
                            yeni = [len(v) if isinstance(v, list) else 1 for v in kismi.values()]
                            if yeni != imza:
                                imza = yeni
                                yield {"t": "sentez", "sentez": dict(denetle(kismi, self.kaynaklar), saglayici=servis, model=model)}
            else:
                y = yapay.sohbet(sistem, istem_, azami=azami, ozen="medium", **({"haric": haric} if haric else {}))
                hata = y.get("hata")
                metin, servis, model = y.get("metin") or "", y.get("saglayici"), y.get("model")
            ham = _json_ayikla(metin) or _kismi_json(metin)  # yarıda kesilen yanıtın biten bölümü yine kullanılır
            if ham:
                return dict(denetle(ham, self.kaynaklar), saglayici=servis, model=model), None
            if hata or self.ayar["saglayici"] != "ucretsiz":
                break
            haric = (servis,)
        return None, hata or "Yapay zekânın yanıtı okunamadı."


def _web_kaynaklari(ayar, sorgular, konu, hatalar, yenile):
    return _saklanan(WEB_AD + "/" + ayar["web_saglayici"], konu, lambda: web_oku(ayar, sorgular, konu, hatalar), yenile)


def _sonuna_kadar(olaylar):
    sonuc = None
    for o in olaylar:
        if o and o["t"] == "bitti":
            sonuc = o["sonuc"]
    return sonuc


def _ipuclari(cikarim_, kaynaklar):
    """Kaynaksız tahmin için modele verilen, sözlükten ve kaynaklardan gelen ipuçları."""
    out = []
    for a in (cikarim_ or {}).get("aciklamalar", []):
        out += [f"{x['baslik']} (bugünkü yazılışı): {'; '.join(x['anlamlar'][:2])}" for x in a.get("esler", [])]
        out += [f"{x['baslik']}: {x['anlam']}" for x in a.get("akraba", [])]
        if isinstance(a.get("kok"), dict):
            out.append(f"{a['kok']['baslik']}: {a['kok']['anlam']}")
        out += [f"{q['bicim']}: {q['anlam']}" for q in a.get("parcalar", []) if not q["ek"] and q.get("anlam")]
    out += [f"{k['ad']}: {k['metin'][:160]}" for k in kaynaklar[:4]]
    return "; ".join(out)[:900]


def akis(db, kelime, yenile=False, mod="tam", canli=True, baglanti=True):
    """Bir kelimenin araştırması, olay olay (her biri {"t": tür, …}; beklerken None):
      yerel     : hemen — sözlükten çıkarım, telifli sözlük bağlantıları, sorulan kaynaklar; agda: internete soruluyor mu
      kaynak    : bir kaynak yanıt verdi (ad, ms, kaynaklar ya da hata) ; basladi: sonradan eklenen kaynak
      numarali  : özete girecek kaynakların numaralı listesi
      yapay     : yanıt yazan servis ; sentez: o ana kadar denetimi geçen anlamlar
      tahmin    : kaynaklarda anlam yok, yapay zekâ tahmini isteniyor
      bitti     : bütün sonuç
    mod "hafif": anlamı bilinen kelime için yalnız ansiklopedi / söz kaynakları; yapay zekâ yok.
    baglanti: False ise (çevrimdışı ya da kendiliğinden araştırma kapalı) yalnız yerel bilgi."""
    kelime = re.sub(r"\s+", " ", kelime or "").strip()[:80]
    if not kelime:
        yield {"t": "bitti", "sonuc": {"hata": "Kelime boş."}}
        return
    tam = mod == "tam"
    ayar = yapay.oku()
    acik = bool(ayar["cevrimici"] and baglanti)
    anahtar = normal(kelime)
    eski = onbellek_oku(anahtar) if tam and not yenile else None
    a = _Akis(kelime, yenile, ayar)
    try:
        if not eski:  # önce ağ: yerel işler sürerken yanıtlar yola çıksın. Redhouse'un metni pakettedir, bağlantı istemez.
            a.baslat({ad: i for ad, i in kaynak_isleri(kelime, mod).items() if acik or ad == "Redhouse 1890"})
        cikarim_ = cikarim.cikar(db, kelime) if canli and tam else None
        yield {"t": "yerel", "kelime": kelime, "cikarim": cikarim_, "baglantilar": cevrimici.baglantilar(kelime),
               "cevrimici": bool(ayar["cevrimici"]), "agda": acik, "bekleyen": list(a.sira)}
        if eski:
            yield {"t": "bitti", "sonuc": dict(eski, onbellekten=True)}
            return
        yerel = yerel_kaynaklar(db, kelime) if tam else []
        a.ekle("yerel", yerel)

        def sozluk():
            return sum(1 for k in a.cevrimici() if k["tur"] in ("sözlük", "söz") and not k["ad"].startswith("Redhouse"))

        def web_sorgu(gecen):
            hazir = gecen >= WEB_BEKLE or not any(s in a.yaris.bekleyen for s in SOZLUKLER)
            return web_sorgulari(kelime) if tam and acik and hazir and sozluk() < 2 else []

        def yeter(gecen):
            if not tam:
                return gecen > 12
            return (gecen > 3.5 and sozluk() >= 2) or (gecen > 7 and bool(a.cevrimici())) or gecen > 14
        yield from a.topla(web_sorgu, yeter)
        kaynaklar = a.numarala(yerel)
        sonuc = {"kelime": kelime, "tarih": datetime.date.today().isoformat(), "kaynaklar": kaynaklar,
                 "baglantilar": cevrimici.baglantilar(kelime), "hatalar": a.hatalar, "cevrimici": bool(ayar["cevrimici"]), "agda": acik,
                 "web": a.web if tam and acik else None, "sentez": None, "tahmin": None,
                 "gecis_dogrudan": _dogrudan_gecisler(kaynaklar, kelime), "yapay_hata": None,
                 "uyari": "Bu özet yapay zekâ ile, yalnız listelenen kaynaklardan derlendi; kaynaklara bakarak doğrulayın. "
                          "Sözlüğe kaydedilmez, yalnız bu bilgisayarda saklanır."}
        if not tam:
            yield {"t": "bitti", "sonuc": sonuc}
            return
        yield {"t": "numarali", "kaynaklar": list(kaynaklar)}
        yz = yapay.hazir() and baglanti
        if not kaynaklar:
            sonuc["yapay_hata"] = "Hiçbir kaynakta bu kelimeye ait bilgi bulunamadı."
        elif not yz:
            sonuc["yapay_hata"] = "Yapay zekâ ayarlanmamış; yalnız kaynaklar gösteriliyor." if baglanti else None
        else:
            sonuc["sentez"], sonuc["yapay_hata"] = yield from a.sentezle(SISTEM, istem(kelime, kaynaklar), 3000, dogrula, canli)
        s = sonuc["sentez"]
        if canli and yz and not (s and s["anlamlar"]) and not any(k["tur"] == "sözlük" and not k.get("ocr") for k in kaynaklar):
            yield {"t": "tahmin"}
            a.yaris.baslat("tahmin", lambda: yapay.tahmin(kelime, _ipuclari(cikarim_, kaynaklar)))
            while "tahmin" in a.yaris.bekleyen:
                olay = a.yaris.al(0.25)
                if olay and olay[0] == "tahmin":
                    t = olay[2] if olay[1] == "tamam" else {"hata": yapay.hata_metni(olay[2])}
                    sonuc["tahmin"] = t if t.get("metin") else None
                    sonuc["yapay_hata"] = t.get("hata") or sonuc["yapay_hata"]
                else:
                    yield a.isle(olay) if olay else None
        if (s and (s["anlamlar"] or s["gecis"])) or (sonuc["tahmin"] and not a.hatalar):
            onbellek_yaz(anahtar, sonuc)
        yield {"t": "bitti", "sonuc": sonuc}
    finally:
        a.yaris.kapat()


def arastir(db, kelime, yenile=False, baglanti=True):
    """Araştırmanın tek parça sonucu (çözümleme gibi ara adımları göstermeyen yerler için). Yapay zekâ tahmini içermez."""
    return _sonuna_kadar(akis(db, kelime, yenile, canli=False, baglanti=baglanti))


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


def _sayfa_baglami(vikimetin, dize, satir=3):
    """Vikisöz / Vikikaynak sayfasının vikimetninde dizenin geçtiği yer: öncesi-sonrası birkaç satır ve en yakın başlık
    (çoğunlukla şiirin adı)."""
    satirlar = _vikimetin_satirlari(vikimetin)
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


def _dize_viki(site, dize, ipucu):
    """Vikisöz / Vikikaynak'ta dizeyi (önce tırnaklı tam ifade, bulunamazsa kelimelerle) arar."""
    ad, _, _, lisans, tur = SITELER[site]
    sorgu = " ".join(re.findall(r"[^\W_]+", dize))
    out = []
    for r in mw_ara(site, _tirnakli(sorgu)) or mw_ara(site, sorgu + (" " + ipucu if ipucu else "")):
        baglam = _sayfa_baglami(r["vikimetin"], dize)
        metin = (f"{baglam['bolum']}: " if baglam and baglam["bolum"] else "") + (baglam["metin"] if baglam else r["metin"])
        out.append({"ad": f"{ad}: {r['baslik']}", "lisans": lisans, "url": r["url"], "tur": tur, "arama": True,
                    "baslik": r["baslik"], "bolum": baglam["bolum"] if baglam else "", "metin": metin})
    return out


def _dize_vikipedi(dize):
    sorgu = " ".join(re.findall(r"[^\W_]+", dize))
    return [{"ad": f"Vikipedi: {r['baslik']}", "lisans": LISANS_WIKI, "url": r["url"], "tur": "ansiklopedi", "baslik": r["baslik"],
             "bolum": "", "metin": r["metin"], "arama": True} for r in mw_ara("vikipedi", _tirnakli(sorgu), 2, 0)]


def dize_isleri(dize, ipucu, eser=None):
    """Dize için aynı anda sorulacak kaynaklar. eser (katalogdan): tam metni pakette olmayan telifli şiir; adı ve şairiyle de aranır."""
    isler = {"Vikisöz": lambda: _dize_viki("vikisoz", dize, ipucu), "Vikikaynak": lambda: _dize_viki("vikikaynak", dize, ipucu),
             "Vikipedi": lambda: _dize_vikipedi(dize)}
    if eser:
        ad = eser["ad"]
        adla = f"{ad} {eser.get('yazar') or ''}".strip()

        def ilgili(kaynaklar):  # şiirin adını geçiren sayfa ilgilidir, dizeyi içermese de
            return [dict(k, arama=not _gecer_mi(k["metin"] + " " + k["baslik"], ad)) for k in kaynaklar]
        isler[f"Vikisöz ({ad})"] = lambda: ilgili(_dize_viki("vikisoz", adla, ""))
        isler[f"Vikipedi ({ad})"] = lambda: ilgili(_dize_vikipedi(adla))
    return isler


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


def dize_akis(db, dize, ipucu="", yenile=False, canli=True, baglanti=True):
    """Bir şiir dizesinin hangi şiirden / şairden olduğunu açık kaynaklarda (ve gerekirse genel webde) arar; olaylar akis() ile
    aynıdır. Yapay zekâ yalnız bu kaynaklardan şair / şiir adını çıkarır; her bilgi kaynakla doğrulanır."""
    dize = re.sub(r"\s+", " ", (dize or "")).strip(" ;,.…\"“”'")[:200]
    ipucu = (ipucu or "").strip()[:60]
    if len(_dize_jetonlari(dize)) < (1 if ipucu else 2):
        yield {"t": "bitti", "sonuc": {"hata": "Aranacak dize çok kısa."}}
        return
    anahtar = "dize:" + normal(dize) + ("|" + normal(ipucu) if ipucu else "")
    eski = None if yenile else onbellek_oku(anahtar)
    if eski:
        yield {"t": "bitti", "sonuc": dict(eski, onbellekten=True)}
        return
    from . import derlem
    ayar = yapay.oku()
    acik = bool(ayar["cevrimici"] and baglanti)
    yerel = []
    try:
        for s in derlem.ara(db, dize, boyut=3, anlamsal=False)["satirlar"]:
            if s["kapsama"] >= 0.8:
                yerel.append({"ad": "Bengü tanık derlemi", "lisans": "Kamu malı / CC BY-SA 4.0", "url": s.get("url") or "",
                              "tur": "metin", "baslik": s.get("siir") or s.get("eser") or "", "yazar": s.get("yazar"),
                              "bolum": s.get("siir") or "", "metin": " / ".join(d["metin"] for d in s["dizeler"])})
    except Exception:  # noqa: BLE001
        pass
    katalog = katalog_eslesme(db, dize, ipucu)
    yerel += [_katalog_kaynagi(k) for k in katalog]
    if katalog and not ipucu and katalog[0].get("yazar"):
        ipucu = katalog[0]["yazar"]  # katalog şairi biliyor: çevrimiçi arama onunla daraltılır
    a = _Akis(dize, yenile, ayar)
    try:
        if acik:
            a.baslat(dize_isleri(dize, ipucu, katalog[0] if katalog and katalog[0].get("telifli", True) else None))
        a.ekle("yerel", yerel)
        yield {"t": "yerel", "dize": dize, "cevrimici": bool(ayar["cevrimici"]), "bekleyen": list(a.sira),
               "kaynaklar": [{x: y for x, y in k.items() if x != "no"} for k in kaynaklari_hazirla(yerel, dize)]}

        def bulundu():
            return any(_kapsama(dize, k["metin"]) >= 0.7 for k in yerel + a.cevrimici())

        def web_sorgu(gecen):
            if not acik or bulundu() or (a.yaris.bekleyen and gecen < WEB_BEKLE):
                return []
            return [f'"{dize}" ' + (ipucu + " " if ipucu else "") + "şiir", f'"{dize}"']
        yield from a.topla(web_sorgu, lambda gecen: (gecen > 3.5 and bulundu()) or gecen > 14)
        for k in a.gelen.get(WEB_AD, []):
            k["bolum"] = ""
        kaynaklar = a.numarala(yerel)
        eslesme = sorted(({"kaynak": k["no"], "baslik": k.get("baslik") or "", "bolum": k.get("bolum") or "", "yazar": k.get("yazar"),
                           "metin": k["metin"], "kapsama": round(_kapsama(dize, k["metin"]), 2), "web": k["tur"] == "web"}
                          for k in kaynaklar if _kapsama(dize, k["metin"]) >= 0.6), key=lambda e: (e["web"], -e["kapsama"]))
        sonuc = {"dize": dize, "ipucu": ipucu, "tarih": datetime.date.today().isoformat(), "kaynaklar": kaynaklar,
                 "katalog": katalog, "eslesme": eslesme[:6], "hatalar": a.hatalar, "cevrimici": bool(ayar["cevrimici"]), "agda": acik,
                 "web": a.web if WEB_AD in a.sira else None, "web_ayarli": web.hazir(ayar), "sentez": None, "yapay_hata": None,
                 "uyari": "Şair ve şiir bilgisi yapay zekâ ile, yalnız listelenen kaynaklardan çıkarıldı; kaynaklara bakarak doğrulayın. "
                          "Sözlüğe kaydedilmez, yalnız bu bilgisayarda saklanır."}
        yield {"t": "numarali", "kaynaklar": list(kaynaklar)}
        if not kaynaklar:
            sonuc["yapay_hata"] = "Hiçbir kaynakta bu dize bulunamadı."
        elif not (yapay.hazir() and baglanti):
            sonuc["yapay_hata"] = "Yapay zekâ ayarlanmamış; yalnız kaynaklar gösteriliyor." if baglanti else None
        else:
            sonuc["sentez"], sonuc["yapay_hata"] = yield from a.sentezle(
                DIZE_SISTEM, f"Dize: {dize}" + (f"\nKullanıcının ipucu: {ipucu}" if ipucu else "") + "\n\n"
                + istem(dize, kaynaklar).split("\n", 1)[1], 2000, dogrula_dize, canli)
        s = sonuc["sentez"]
        if acik and (eslesme or (s and (s["sair"] or s["siir"]))):  # yalnız yerel bakılmışsa bağlantı gelince yeniden aranır
            onbellek_yaz(anahtar, sonuc)
        yield {"t": "bitti", "sonuc": sonuc}
    finally:
        a.yaris.kapat()


def dize_arastir(db, dize, ipucu="", yenile=False):
    """dize_akis'ın tek parça sonucu."""
    return _sonuna_kadar(dize_akis(db, dize, ipucu, yenile, canli=False))
