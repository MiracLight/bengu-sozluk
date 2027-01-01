"""Bengü — özgün tanım havuzu: Devellioğlu ve Kanar tanımlarının yerini alacak, Bengü'nün kendi tanımları.

Havuz (veri/derleme/ozgun_tanimlar.json) sürekli büyür; aktar.py buradaki tanımı maddenin ilk anlamı yapar.
Tanımı yazan, telifli iki sözlüğün metnini GÖRMEZ: `sec` komutunun hazırladığı dosyada yalnız başlık, telifi dolmuş ya da
açık lisanslı kaynaklardaki karşılıklar ve edebî metinlerden örnek satırlar bulunur.

    python araclar/ozgun_havuz.py indir                        # telifi dolmuş sözlükler ve açık sözlük verisi (~1 GB)
    python araclar/ozgun_havuz.py dizin                        # bunlardan aranabilir dizin (veri/ham/acik/dizin.db)
    python araclar/ozgun_havuz.py say                          # kaç başlığın açık karşılığı var, ne kadarı kaldı
    python araclar/ozgun_havuz.py sec 200 sira.json            # sıradaki 200 başlık, dayanaklarıyla (metinlerde en sık geçen önce)
    python araclar/ozgun_havuz.py ekle yazilan.json 2          # yazılan tanımları 2. parti olarak havuza katar
    python araclar/ozgun_havuz.py benzerlik                    # havuzdaki tanım telifli metne fazla mı benziyor
"""
import html
import json
import re
import sqlite3
import sys
import unicodedata
import urllib.parse
import urllib.request
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(KOK), str(KOK / "araclar")]
from cekirdek.normal import arap_normal, kucuk, normal  # noqa: E402

DERLEME = KOK / "veri" / "derleme"
HAVUZ = DERLEME / "ozgun_tanimlar.json"
ACIK = KOK / "veri" / "ham" / "acik"
DIZIN = ACIK / "dizin.db"
DB = KOK / "veri" / "bengu.db"
TELIFLI = (("lugat_devellioglu.json", "devellioglu-tanim"), ("kanar.json", "kanar"))
GUVEN = {"yüksek", "orta", "düşük", "yok"}  # düşük: yalnız kökten türetildi; denetlenip güveni yükseltilmeden yayımlanmaz
DURUMLAR = {"tamam", "eksik", "incele"}  # tamam: yayımlanır · eksik: kelimenin başka anlamı da var · incele: yayımlanmaz

# Dayanak kaynakları: kısa ad → maddede görünen ad (cekirdek/guven.py ek alırken bu adları kullanır)
DAYANAK = {
    "redhouse1880": "Redhouse 1880", "redhouse1890": "Redhouse 1890", "steingass": "Steingass", "youssouf": "Youssouf",
    "wikt-ar": "Wiktionary", "wikt-fa": "Wiktionary", "wikt-ota": "Wiktionary", "vikisozluk": "Vikisözlük",
    "enwikt-tr": "Wiktionary", "enwikt-otk": "Wiktionary", "metin": "edebî metinlerdeki kullanım", "turetme": "kökünden türetme",
    "belirsiz": "kaynağı belirtilmemiş",  # web taramasıyla yazılmış, yazanın kaynak adı vermediği kısa tanımlar (122. partiden sonra)
}
ARSIV = [  # (dosya, archive.org kimliği, dayanak)
    ("redhouse1880-a.txt", "redhousesturkish00redh", "redhouse1880"),
    ("redhouse1880-b.txt", "b30093168_202604", "redhouse1880"),
    ("steingass-a.txt", "EkdF_persian-english-dictionary-f.-steingass", "steingass"),
    ("steingass-b.txt", "francis-joseph-steingass-a-comprehensive-persian-english-dictionary-including-th", "steingass"),
    ("youssouf.txt", "DictionnairePortatifTurc", "youssouf"),
]
KAIKKI = [("fa.jsonl", "https://kaikki.org/dictionary/Persian/kaikki.org-dictionary-Persian.jsonl", "wikt-fa"),
          ("ar.jsonl", "https://kaikki.org/dictionary/Arabic/kaikki.org-dictionary-Arabic.jsonl", "wikt-ar")]
UA = {"User-Agent": "BenguSozluk/1.0 (offline Turkish dictionary builder; +https://github.com/MiracLight/bengu-sozluk)"}


def havuz_oku():
    return json.loads(HAVUZ.read_text(encoding="utf-8")) if HAVUZ.exists() else []


def yayimlanan(havuz=None):
    """Sözlükte gösterilecek tanımlar: başlık (norm) → havuz maddesi."""
    return {normal(m["baslik"]): m for m in (havuz_oku() if havuz is None else havuz) if m["durum"] in ("tamam", "eksik") and m["anlamlar"]}


def acik_tanimli():
    """Lügatteki her anlamı başka kaynaklardaki (Vikisözlük, havuz…) tanımlarda zaten bulunan başlıklar: bunlara yeniden tanım
    yazılmaz, lügat maddesi yalnız çıkarılır. Dosyada başlıktan başka bir şey yoktur."""
    yol = HAVUZ.with_name("acik_tanimli.json")
    return json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else []


def yerini_alan(havuz=None):
    """Lügatte bu yazılışla duran maddeye artık gerek yok: tanımı tamamlanmış havuz maddelerinin yazılışları ile acik_tanimli().
    Kesme ve düzeltme işareti ayırt edilir (nây ile na'y ayrı kelimedir); aynı kelimenin öbür yazılışları maddenin "yazilislar"
    alanındadır."""
    tamam = {kucuk(b) for m in yayimlanan(havuz).values() if m["durum"] == "tamam" for b in (m["baslik"], *m.get("yazilislar", ()))}
    return tamam | {kucuk(b) for b in acik_tanimli()}


# ---------- Dayanakların indirilmesi ve dizini ----------
def indir():
    ACIK.mkdir(parents=True, exist_ok=True)

    def al(adres):
        return urllib.request.urlopen(urllib.request.Request(adres, headers=UA), timeout=300)

    for dosya, kimlik, _ in ARSIV:
        hedef = ACIK / dosya
        if hedef.exists():
            continue
        print("↓", dosya, flush=True)
        ad = next(f["name"] for f in json.load(al(f"https://archive.org/metadata/{kimlik}"))["files"] if f["name"].endswith("_djvu.txt"))
        s = al(f"https://archive.org/stream/{kimlik}/{urllib.parse.quote(ad)}").read().decode("utf-8", "replace")
        m = re.search(r"<pre>(.*)</pre>", s, re.S)
        hedef.write_text(html.unescape(m.group(1) if m else s), encoding="utf-8")
    for dosya, adres, _ in KAIKKI:
        hedef = ACIK / dosya
        if hedef.exists():
            continue
        print("↓", dosya, flush=True)
        gecici = hedef.with_suffix(".kismi")
        with al(adres) as r, open(gecici, "wb") as f:
            while parca := r.read(1 << 20):
                f.write(parca)
        gecici.replace(hedef)


_ISARETLI = str.maketrans({"š": "sh", "č": "ch", "ḡ": "gh", "ġ": "gh", "ž": "zh", "x": "kh", "ı": "i"})
_CIFT_HARF = [("tch", "ç"), ("dj", "c"), ("sh", "ş"), ("ch", "ç"), ("kh", "h"), ("gh", "g"), ("zh", "z"), ("dh", "z"), ("th", "s")]
_FRANSIZ = [("tch", "ç"), ("dj", "c"), ("ch", "ş"), ("kh", "h"), ("gh", "g"), ("ou", "u"), ("eu", "o"), ("qu", "k")]
_SINIF = str.maketrans({"e": "a", "ı": "i", "ö": "u", "ü": "u", "o": "u", "ğ": "g", "p": "b", "t": "d", "q": "k", "w": "v", "x": "h", "j": "c"})


def _latin(s):
    """Çeviri yazı işaretlerini atar: muḥabbat → muhabbat, šab → shab."""
    s = unicodedata.normalize("NFC", s.lower()).translate(_ISARETLI)
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))


def ses(s, yazi="tr"):
    """Farklı çeviri yazıların buluştuğu yaklaşık ses biçimi: muhabbet, muḥabbat, mouhabbèt → muhabad"""
    s = normal(s) if yazi == "tr" else _latin(s)
    for a, b in {"tr": [], "en": _CIFT_HARF, "fr": _FRANSIZ}[yazi]:
        s = s.replace(a, b)
    s = re.sub(r"[^a-zşç]", "", s.translate(_SINIF))
    return re.sub(r"(.)\1", r"\1", re.sub(r"(?<=.)h$", "", s))


def iskelet(s):
    return re.sub(r"[aiuy]", "", s) or s


_RH = re.compile(r"(?<![\w-])([a-zà-ž][a-zà-ž'’‘`“”\"\-]{1,24})(?:\s*\([^()\n]{1,40}\))?,\s*(?:[sav«§8]|adv|prep|conj|int|pron)\s?\.\s*(?:pl\.?\s*)?(?:[a-z¢]\s?\.)")
_ST = re.compile(r"(?m)^(?:[^\n]{0,14}?[\s—])?([a-zà-ž][a-zà-ž'’‘`\-]{1,24})(?:\s*\([^()\n]{1,40}\))?,\s+(?=[A-ZÀ(])")
_YU = re.compile(r"(?m)^([A-ZÀ-Ž][a-zà-ž0-9'’\-]{1,24})\*?\s[^\n]{0,24}?(?=\b[a-z]{1,3}\.\s*[APT]\.|[APT]\.\s)")


def _arsiv_maddeleri(dosya, dayanak):
    metin = (ACIK / dosya).read_text(encoding="utf-8")
    if dayanak == "redhouse1880":  # yalnız Türkçe–İngilizce bölümü: ilk yarı İngilizce–Türkçedir
        metin = metin[len(metin) // 2 - 100000:]
    desen, yazi = {"redhouse1880": (_RH, "en"), "steingass": (_ST, "en"), "youssouf": (_YU, "fr")}[dayanak]
    bulunan = list(desen.finditer(metin))
    for m, sonraki in zip(bulunan, bulunan[1:] + [None]):
        tanim = metin[m.end():min(sonraki.start() if sonraki else len(metin), m.end() + 900)]
        tanim = re.sub(r"\s+", " ", re.sub(r"-\s*\n\s*", "", tanim)).strip()
        if len(re.findall(r"[a-zA-Z]{3,}", tanim)) >= 1:
            yield ses(m.group(1), yazi), "", m.group(1), tanim[:360]


def _kaikki_maddeleri(dosya):
    with open(ACIK / dosya, encoding="utf-8") as f:
        for satir in f:
            d = json.loads(satir)
            if d.get("pos") in ("name", "character", "symbol", "suffix", "prefix", "root"):
                continue
            anlam = [s["glosses"][-1] for s in d.get("senses", ()) if s.get("glosses") and "form_of" not in s and "alt_of" not in s
                     and "form-of" not in s.get("tags", ())]
            okunus = [x["form"] for x in d.get("forms", ()) if "romanization" in x.get("tags", ())][:2]
            if anlam and okunus:
                yield ses(okunus[0], "en"), arap_normal(d["word"]), okunus[0], f"({d.get('pos')}) " + "; ".join(anlam[:6])[:360]


def dizin():
    DIZIN.unlink(missing_ok=True)
    db = sqlite3.connect(DIZIN)
    db.execute("CREATE TABLE madde (iskelet TEXT, ses TEXT, arap TEXT, yazilis TEXT, kaynak TEXT, metin TEXT)")
    for liste, uret in (([(a, c) for a, _, c in ARSIV], _arsiv_maddeleri), ([(a, c) for a, _, c in KAIKKI], lambda d, _: _kaikki_maddeleri(d))):
        for dosya, dayanak in liste:
            satirlar = [(iskelet(s), s, ar, y, dayanak, t) for s, ar, y, t in uret(dosya, dayanak) if s]
            db.executemany("INSERT INTO madde VALUES (?,?,?,?,?,?)", satirlar)
            print(f"  {dosya}: {len(satirlar)} madde", flush=True)
    db.executescript("CREATE INDEX i1 ON madde(iskelet); CREATE INDEX i2 ON madde(arap);")
    db.commit()


def dayanaklar(ddb, baslik, osmanli=None, en_cok=2):
    """Başlığa ses ya da Arap harfli yazılışça uyan dayanaklar: [(kaynak, oradaki yazılış, metin), …], her kaynaktan en çok `en_cok`."""
    s = ses(baslik)
    ar = arap_normal(osmanli) if osmanli else None
    aday = {}
    for ses2, arap, yaz, kaynak, metin in ddb.execute("SELECT ses, arap, yazilis, kaynak, metin FROM madde WHERE iskelet=?", (iskelet(s),)):
        puan = SequenceMatcher(None, s, ses2).ratio()
        if ar and arap:  # yazılış biliniyorsa kaikki maddesi ona uymalı
            puan = 1.0 if arap == ar else 0
        if puan >= (0.8 if len(s) > 3 else 0.99):
            aday.setdefault(kaynak, []).append((puan, yaz, metin))
    out = []
    for kaynak in DAYANAK:
        gorulen = []
        for puan, yaz, metin in sorted(aday.get(kaynak, ()), key=lambda x: (-x[0], -len(x[2]))):
            if len(gorulen) < en_cok and all(SequenceMatcher(None, metin[:80], g[:80]).ratio() < 0.6 for g in gorulen):
                gorulen.append(metin)
                out.append((kaynak, yaz, metin))
    return out


# ---------- Sayım ve sıradaki başlıklar ----------
def telifli_basliklar():
    """norm → {baslik, yazilislar, osmanli, koken, tur, kaynaklar}. Tanım metni bilerek alınmaz."""
    out = {}
    for dosya, kaynak in TELIFLI:
        yol = DERLEME / dosya
        for m in json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else ():
            nb = normal(m["baslik"])
            if not nb:
                continue
            k = out.setdefault(nb, {"baslik": m["baslik"], "yazilislar": [], "osmanli": None, "koken": None, "tur": m["tur"], "kaynaklar": []})
            if m["baslik"] not in k["yazilislar"]:
                k["yazilislar"].append(m["baslik"])
            k["osmanli"], k["koken"] = k["osmanli"] or m.get("osmanli"), k["koken"] or m.get("koken")
            if kaynak not in k["kaynaklar"]:
                k["kaynaklar"].append(kaynak)
    return out


def acik_tanimlar(db):
    """norm → [(kaynak, dil, metin)]: sözlükteki, telifli olmayan ve yapay zekâ yardımıyla yazılmamış tanımlar.
    Özel ad maddesi (Süleyman) yalnız lügatte de büyük harfle yazılan başlık için sayılır: "ahmed" (en çok övülen) ad değildir."""
    out, ozel = {}, {nb for nb, k in telifli_basliklar().items() if k["baslik"][0].isupper()}
    for norm, kaynak, dil, metin, etiket, tur in db.execute("""SELECT k.norm, k.kaynak_id, k.aciklama_dili, a.metin, a.etiket, k.tur FROM kayit k
            JOIN anlam a ON a.kayit_id=k.id WHERE k.kaynak_id NOT IN ('kanar','devellioglu-tanim','bengu-ozgun') AND k.dil!='lhc'"""):
        if "Bengü açıklaması" not in (etiket or "") and (tur != "özel ad" or norm in ozel):
            out.setdefault(norm, []).append((kaynak, "en" if etiket == "İngilizce karşılığı" else dil, metin))
    return out


def es_yazimlar(nb):
    """Osmanlıca yazılışın bugünkü eşi olabilecek biçimler: sebeb → sebep, hatt → hat, nutk → nutuk"""
    if len(nb) < 3 or " " in nb:
        return []
    out = [nb[:-1] + {"b": "p", "d": "t", "c": "ç", "g": "k"}[nb[-1]]] if nb[-1] in "bdcg" else []
    if nb[-1] == nb[-2]:
        out.append(nb[:-1])
    elif not set(nb[-2:]) & set("aeıioöuü"):
        unlu = re.findall("[aeıioöuü]", nb)
        if unlu:
            ek = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}[unlu[-1]]
            out += [nb[:-1] + ek + x for x in {nb[-1], {"b": "p", "d": "t", "c": "ç"}.get(nb[-1], nb[-1])}]
    return sorted(out)


def siklik(db, basliklar):
    """Başlığın tanık derleminde kaç satırda geçtiği (ve ilk satırlar). Başlıkla aynı yazılan biçim sayılır, çekimli biçim sayılmaz."""
    sayi, ornek = Counter(), {}
    for sid, metin in db.execute("SELECT id, metin FROM satir"):
        k = normal(metin).split()
        for h in {" ".join(k[i:i + n]) for n in (1, 2, 3, 4) for i in range(len(k) - n + 1)}:
            if h in basliklar:
                sayi[h] += 1
                if len(ornek.setdefault(h, [])) < 40:
                    ornek[h].append(sid)
    return sayi, ornek


_EK = re.compile(r"(?<=..)(?:[ıiuüae]|[yns][ıiuüae]|[ıiuü]?[nm]|[ıiuü]?n[dt]?[ae]n?|d[ae]n?|l[ae]r[ıi]?|[sd][ae]m)$")


def cekimle_karisan(db, basliklar, acik):
    """Bugünkü bir kelimenin çekimiyle aynı yazılan başlıklar: "âlemî" (dünyalık) ile "âlemi" (âlem + -i). Metindeki sayıları güvenilmez."""
    cekim = {n for n, in db.execute("SELECT norm FROM cekim")}
    kok = set(acik) | set(basliklar)
    return {nb for nb in basliklar if " " not in nb and (nb in cekim or ((m := _EK.search(nb)) and nb[:m.start()] in kok))}


def _baglan():
    return sqlite3.connect(f"file:{DB}?mode=ro", uri=True), sqlite3.connect(f"file:{DIZIN}?mode=ro", uri=True)


def siniflandir(db, ddb, basliklar):
    """norm → sınıf. Ayrım: açık Türkçe tanım aynı anlamı veriyor mu (guven.ortak: sözcük köklerinin en az yarısı ortak mı)."""
    from aktar import anlam_kokleri
    from guven import ortak
    acik = acik_tanimlar(db)
    telifli = {}
    for dosya, _ in TELIFLI:
        for m in json.loads((DERLEME / dosya).read_text(encoding="utf-8")):
            telifli.setdefault(normal(m["baslik"]), []).extend(p for a in m["anlamlar"] for p in re.split(r"\s*;\s*", a))
    out = {}
    for nb, k in basliklar.items():
        tr = [m for _, dil, m in acik.get(nb, ()) if dil == "tr"]
        kb = anlam_kokleri(k["baslik"])
        a = [anlam_kokleri(p) - kb for m in tr for p in re.split(r"\s*;\s*", m)]
        b = [anlam_kokleri(p) - kb for p in telifli[nb]]
        if any(ortak(x, y) for x in a for y in b if x and y):
            out[nb] = "acik-ayni"
        elif tr:
            out[nb] = "acik-farkli"
        elif any(d == "tr" for e in es_yazimlar(nb) for _, d, _ in acik.get(e, ())):
            out[nb] = "yazim-esi"
        elif acik.get(nb) or dayanaklar(ddb, k["baslik"], k["osmanli"], 1):
            out[nb] = "dayanakli"
        elif " " in nb and all(acik.get(p) or acik.get(p[:-1]) or dayanaklar(ddb, p, None, 1) for p in nb.split() if len(p) > 2):
            out[nb] = "parcali"
        else:
            out[nb] = "dayanaksiz"
    return out


SINIF_ADI = {"acik-ayni": "Açık kaynakta Türkçe tanımı var, anlam aynı", "acik-farkli": "Açık kaynakta Türkçe tanımı var, sözcükleri farklı",
             "yazim-esi": "Bugünkü yazılışının açık kaynakta Türkçe tanımı var (sebeb: sebep)",
             "dayanakli": "Eski ya da açık sözlükte yabancı dilde karşılığı var", "parcali": "Tamlama: parçalarının açık karşılığı var",
             "dayanaksiz": "Açık karşılığı bulunamadı"}


def say():
    db, ddb = _baglan()
    basliklar = telifli_basliklar()
    sinif = siniflandir(db, ddb, basliklar)
    sayi, _ = siklik(db, basliklar)
    havuz = yayimlanan()
    print(f"Telifli tanımı olan ayrı başlık: {len(basliklar)}; havuzda özgün tanımı olan: {sum(nb in havuz for nb in basliklar)}")
    for s, ad in SINIF_ADI.items():
        liste = [nb for nb in basliklar if sinif[nb] == s]
        print(f"  {ad}: {len(liste)} (metinlerde geçen {sum(sayi[nb] > 0 for nb in liste)})")
    return basliklar, sinif, sayi


def sec(adet, cikti):
    """Sıradaki başlıklar: açık Türkçe tanımı olmayan, havuzda bulunmayan; edebî metinlerde en sık geçen önce,
    bir çekimle karışanlar en sonda."""
    db, ddb = _baglan()
    havuz = {normal(m["baslik"]) for m in havuz_oku()}
    basliklar = {nb: k for nb, k in telifli_basliklar().items() if nb not in havuz}
    acik = acik_tanimlar(db)
    aday = {nb: k for nb, k in basliklar.items() if not any(d == "tr" for _, d, _ in acik.get(nb, ()))}
    sayi, ornek = siklik(db, aday)
    karisan = cekimle_karisan(db, aday, acik)
    out = []
    for nb in sorted(aday, key=lambda n: (n in karisan, -sayi[n], n))[:adet]:
        k = aday[nb]
        d = [("wikt-ota" if kay == "enwikt-ota" else "vikisozluk" if kay == "trwikt" else kay, m) for kay, _, m in acik.get(nb, ())]
        d += [("vikisozluk", f"{e}: {m[:200]}") for e in es_yazimlar(nb) for kay, dil, m in acik.get(e, ())[:4] if kay == "trwikt" and dil == "tr"]
        madde = {"baslik": k["baslik"], "osmanli": k["osmanli"], "koken": k["koken"], "siklik": sayi[nb],
                 "dayanak": [f"[{kay}] {m}" for kay, m in d] + [f"[{kay}] {y}: {m[:240]}" for kay, y, m in dayanaklar(ddb, k["baslik"], k["osmanli"])]}
        if len(k["yazilislar"]) > 1:
            madde["yazilislar"] = k["yazilislar"]
        if " " in nb:
            madde["parcalar"] = {p: [m for _, _, m in acik.get(p, ()) or acik.get(p[:-1], ())][:3] or
                                 [f"[{x}] {y}: {m[:160]}" for x, y, m in dayanaklar(ddb, p, None, 1)[:2]] for p in nb.split() if len(p) > 2}
        satirlar, eserler = [], set()
        for sid in ornek.get(nb, ()):  # farklı eserlerden en çok üç satır
            eser, sayfa, metin = db.execute("SELECT m.eser, m.sayfa, s.metin FROM satir s JOIN metin m ON m.id=s.metin_id WHERE s.id=?", (sid,)).fetchone()
            if sayfa not in eserler and len(satirlar) < 3:
                eserler.add(sayfa)
                satirlar.append(f"{metin[:160]} ({eser})")
        madde["metin"] = satirlar
        out.append(madde)
    Path(cikti).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(out)} başlık → {cikti}")


# ---------- Havuza katma ve denetim ----------
def madde_denetle(m):
    """Havuz maddesinin biçim kusurları (boş liste: kusursuz)"""
    kusur = []
    if m.get("durum") not in DURUMLAR:
        kusur.append("durum")
    if m.get("guven") not in GUVEN:
        kusur.append("güven")
    if m.get("guven") == "düşük" and m.get("durum") != "incele":
        kusur.append("düşük güvenli tanım denetlenmeden yayımlanamaz")
    if m.get("durum") != "incele" and not m.get("anlamlar"):
        kusur.append("anlamsız")
    if not set(m.get("dayanak", ())) <= set(DAYANAK) or (m.get("durum") != "incele" and not m.get("dayanak")):
        kusur.append("dayanak")
    for a in m.get("anlamlar", ()):
        if len(a) < 2 or len(a) > 240 or not re.match(r"[-0-9a-zçğıöşüâîûA-ZÇĞİÖŞÜÂÎÛ(“]", a) or re.search(r"\bbkz|[{}<>]|\s$", a):
            kusur.append(f"anlam: {a[:40]}")
    return kusur


def ekle(dosya, parti):
    """dosya: [{baslik, anlamlar, dayanak, guven, durum, (yazilislar), (osmanli), (koken)}, …]. Arap harfli yazılış ve köken
    verilmemişse lügatteki madde başından alınır; bunlar olgudur, tanım metni değildir.
    Havuzda "incele" durumunda bekleyen başlığın yeni tanımı denetimden geçmişse eskisinin yerini alır."""
    havuz, lugat = havuz_oku(), telifli_basliklar()
    var = {normal(m["baslik"]): i for i, m in enumerate(havuz)}
    n = Counter()
    for g in json.loads(Path(dosya).read_text(encoding="utf-8")):
        bas = lugat.get(normal(g["baslik"]), {})
        m = {"baslik": g["baslik"], "yazilislar": g.get("yazilislar"), "osmanli": g.get("osmanli") or bas.get("osmanli"),
             "koken": g.get("koken") or bas.get("koken"), "anlamlar": g["anlamlar"], "dayanak": list(dict.fromkeys(g["dayanak"])),
             "guven": g["guven"], "durum": g["durum"], "parti": int(parti)}
        m = {a: d for a, d in m.items() if d is not None}
        kusur = madde_denetle(m)
        if kusur:
            sys.exit(f"{m['baslik']}: {kusur}")
        nb = normal(m["baslik"])
        if nb in var:
            eski = havuz[var[nb]]
            if eski["baslik"] != m["baslik"] or eski["durum"] != "incele" or m["durum"] == "incele":
                n["zaten havuzda"] += 1
                continue
            havuz[var[nb]] = m
            n["yenilenen"] += 1
        else:
            var[nb] = len(havuz)
            havuz.append(m)
        n[m["durum"]] += 1
    HAVUZ.write_text("[\n" + ",\n".join(json.dumps(m, ensure_ascii=False) for m in havuz) + "\n]\n", encoding="utf-8")
    print(f"Havuz: {len(havuz)} başlık; bu partide {dict(n)}")


def benzerlik(maddeler=None, esik=5):
    """Telifli tanımla art arda en az `esik` sözcüğü ortak olan havuz tanımları. Metnin kendisi yazdırılmaz."""
    telifli = {}
    for dosya, _ in TELIFLI:
        for m in json.loads((DERLEME / dosya).read_text(encoding="utf-8")):
            telifli.setdefault(normal(m["baslik"]), []).extend(normal(a).split() for a in m["anlamlar"])
    kusur = []
    for m in havuz_oku() if maddeler is None else maddeler:
        for a in m["anlamlar"]:
            s = normal(a).split()
            parca = {tuple(s[i:i + esik]) for i in range(len(s) - esik + 1)}
            if any(tuple(t[i:i + esik]) in parca for t in telifli.get(normal(m["baslik"]), ()) for i in range(len(t) - esik + 1)):
                kusur.append((m["baslik"], a))
    return kusur


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    komut, *arg = sys.argv[1:] or ["yardim"]
    if komut == "benzerlik":
        kusur = benzerlik()
        print(f"Telifli metinle art arda beş sözcüğü ortak olan tanım: {len(kusur)}", *(f"  {b}: {a}" for b, a in kusur), sep="\n")
    elif komut == "sec":
        sec(int(arg[0]), arg[1])
    elif komut in ("indir", "dizin", "say", "ekle"):
        globals()[komut](*arg)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
