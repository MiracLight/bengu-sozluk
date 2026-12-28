"""Bengü — kaynak gösterme: madde, metin ve beyit için İSNAD, APA, MLA, Chicago, BibTeX ve RIS künyesi.

İlke: önce asıl kaynak gösterilir, Bengü ona ulaşılan yer olarak yazılır. Künyede yalnız bilinen bilgi yer alır; basılı
lügatlerin baskı yılı ve sayfa numarası Bengü'de kayıtlı olmadığı için boş bırakılır ve bu, uyarı olarak söylenir.
Biçimlerdeki *yıldızlar* italik yazılacak yeri gösterir (arayüz italik kopyalar, düz metinde atar).
"""
import datetime
import re
import unicodedata
from urllib.parse import quote

from . import arama, bellek, guven
from .normal import normal

BENGU = "Bengü: Türkçenin Ebedî Sözlüğü"
BICIMLER = [("isnad", "İSNAD 2"), ("apa", "APA 7"), ("mla", "MLA 9"), ("chicago", "Chicago 17"), ("bibtex", "BibTeX"), ("ris", "RIS")]
AYLAR = "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split()
SAYFA_UYARI = "Basılı eserin baskı yılı ve sayfa numarası Bengü'de kayıtlı değildir; akademik çalışmada basılı nüshadan doğrulayıp ekleyin."
YAPAY_UYARI = "Bengü derlemesinin kısa açıklamalarının bir bölümü yapay zekâ yardımıyla yazıldı, uzman denetiminden geçmedi."
YAPAY = "Bu kısa açıklama yapay zekâ yardımıyla yazıldı, uzman denetiminden geçmedi. Akademik çalışmada tek başına kaynak göstermeyin."
BASLIK_UYARI = "Başlık {} kaynağından, açıklaması Bengü'dendir. "
KARMA = "Bu maddede “Bengü açıklaması” etiketli anlam yapay zekâ yardımıyla yazıldı ve bu kaynağa ait değildir."

# Kaynak kimliği -> künyede kullanılacak bilgi. "sayfa": maddenin kendi adresi başlığından kurulur
ESERLER = {
    "bengu": {"kap": BENGU, "uyari": YAPAY_UYARI},
    "bengu-tanik": {"kap": BENGU, "uyari": YAPAY_UYARI},
    "bengu-ozgun": {"kap": BENGU, "uyari": YAPAY_UYARI},
    "trwikt": {"kap": "Vikisözlük: Özgür Sözlük", "url": "https://tr.wiktionary.org", "sayfa": True},
    "enwikt-tr": {"kap": "Wiktionary, the Free Dictionary", "url": "https://en.wiktionary.org", "sayfa": True},
    "enwikt-ota": {"kap": "Wiktionary, the Free Dictionary", "url": "https://en.wiktionary.org"},
    "enwikt-otk": {"kap": "Wiktionary, the Free Dictionary", "url": "https://en.wiktionary.org"},
    "enwikt-ceviri": {"kap": "Wiktionary, the Free Dictionary", "url": "https://en.wiktionary.org"},
    "vikipedi": {"kap": "Vikipedi, Özgür Ansiklopedi", "url": "https://tr.wikipedia.org", "sayfa": True},
    "vikisoz": {"kap": "Vikisöz", "url": "https://tr.wikiquote.org", "uyari": "Söz Vikisöz'den, açıklaması Bengü'dendir. " + YAPAY},
    "kanar": {"kap": "Osmanlı Türkçesi Sözlüğü", "yazar": ("Kanar", "Mehmet"), "uyari": SAYFA_UYARI},
    "devellioglu-tanim": {"kap": "Osmanlıca-Türkçe Ansiklopedik Lûgat", "yazar": ("Devellioğlu", "Ferit"), "uyari": SAYFA_UYARI},
    "devellioglu": {"kap": BENGU, "uyari": "Başlık Devellioğlu'nun kelime listesinden, açıklaması Bengü'dendir. " + YAPAY},
    "redhouse1890": {"kap": "A Turkish and English Lexicon", "yazar": ("Redhouse", "James W."), "yil": "1890", "yer": "Constantinople",
                     "yayinci": "American Mission", "url": "https://archive.org/details/redhouse-a-turkish-and-english-lexicon-1890",
                     "uyari": "Madde taranmış sayfadan otomatik aktarıldı; sayfa numarasını ve metni taranmış nüshadan doğrulayın."},
}
SOYADI_YILI = 1934  # Soyadı Kanunu: bundan önce ölenlerin adı "Soyad, Ad" diye çevrilmez (Yunus Emre, Namık Kemal)


def kisi(ad, yasam=""):
    """(soyad, ad): yalnız soyadı olan kişilerde ayrılır; mahlas ve eski adlar tek parça kalır."""
    ad = re.sub(r"\s*\([^)]*\)", "", ad or "").strip()
    yillar = re.findall(r"\d{4}", (yasam or "").split("–")[-1])
    if " " in ad and yillar and int(yillar[-1]) >= SOYADI_YILI:
        on, soyad = ad.rsplit(" ", 1)
        return soyad, on
    return ad, ""


def _tarih(t):
    return f"{t.day} {AYLAR[t.month - 1]} {t.year}"


def _tirnak(s):
    """Tırnak içine girecek başlık: içteki çift tırnak teke çevrilir."""
    return re.sub(r"[“”\"]", "’", (s or "").strip())


def _bas_harf(ad):
    return " ".join(p[0] + "." for p in re.findall(r"[^\s.]+", ad))


def _anahtar(e):
    s = normal((e["yazar"][0] if e.get("yazar") else "bengu") + " " + e["baslik"]).replace("ı", "i")
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if c.isascii() and (c.isalnum() or c == " "))
    return "_".join(s.split()[:4]) or "bengu"


def bicimle(e, bugun=None):
    """e: {baslik, kap, yazar: (soyad, ad) | None, yil, yer, yayinci, url, bengu: Bengü üzerinden mi, surum, tur}"""
    bugun = bugun or datetime.date.today()
    t, baslik = _tarih(bugun), _tirnak(e["baslik"])
    soyad, ad = e.get("yazar") or (None, "")
    ters = f"{soyad}, {ad}" if ad else soyad
    yil, url, kap = e.get("yil"), e.get("url"), e["kap"]
    # İnternette adresi olmayan (basılı ya da Bengü'nün kendi) kaynağa Bengü üzerinden ulaşılmıştır
    kendi = kap == BENGU
    surum = f"Sürüm {e['surum']}" if e.get("surum") else ""
    aracilik = "" if kendi else f"{BENGU} üzerinden"
    yayin = ": ".join(x for x in (e.get("yer"), e.get("yayinci")) if x)

    def dizi(*p):
        return " ".join(x.rstrip(".") + "." if not x.startswith("http") else x for x in p if x)
    kap_i = (f"“{_tirnak(e['madde'])}” maddesi, " if e.get("madde") else "") + f"*{kap}*" + (f" ({surum})" if kendi and surum else "")
    alt = f"{aracilik} ({surum})" if aracilik and surum else aracilik
    yayin_yil = ", ".join(x for x in (yayin, yil) if x)
    out = {
        "isnad": dizi(ters, f"“{baslik}”", kap_i, yayin_yil, alt, f"Erişim {t}", url),
        "mla": dizi(ters, f"“{baslik}”", ", ".join(x for x in (kap_i, yayin_yil) if x), alt, f"Erişim {t}", url),
        "chicago": dizi(ters, f"“{baslik}”", kap_i, yayin_yil, alt, f"Erişim {t}", url),
    }
    # APA: yazar yoksa eserin adı kurum yazar sayılır; içeriği değişen kaynakta erişim tarihi yazılır
    apa_yazar = f"{soyad}, {_bas_harf(ad)}" if ad else (soyad or kap.split(":")[0].split(",")[0]).rstrip(".") + "."
    son = f"{t} tarihinde {url} adresinden erişildi." if url else f"{t} tarihinde " + (f"{BENGU} ({surum})" if surum else BENGU) + " uygulamasından erişildi."
    out["apa"] = f"{apa_yazar} ({yil or 't.y.'}). {baslik}. *{kap}* içinde. " + (f"{e['yayinci']}. " if e.get("yayinci") else "") + son
    notu = "; ".join(x for x in (alt or surum, f"Erişim {t}") if x)
    if e.get("madde"):
        notu = f"“{e['madde']}” maddesi; {notu}"
    alanlar = [("author", f"{{{ters}}}" if soyad and not ad else ters), ("title", baslik), ("booktitle" if soyad else "howpublished", kap),
               ("publisher", e.get("yayinci")),
               ("address", e.get("yer")), ("year", yil), ("url", url), ("urldate", bugun.isoformat()), ("note", notu)]
    out["bibtex"] = "@" + ("incollection" if soyad else "misc") + "{" + _anahtar(e) + ",\n" + \
        ",\n".join(f"  {k} = {{{_bib(v) if k not in ('url', 'author') else v}}}" for k, v in alanlar if v) + "\n}"
    ris = [("TY", "DICT" if e.get("tur") == "madde" else "CHAP"), ("AU", ters), ("TI", baslik), ("T2", kap), ("PB", e.get("yayinci")), ("CY", e.get("yer")),
           ("PY", yil), ("UR", url), ("Y2", bugun.strftime("%Y/%m/%d")), ("N1", notu), ("LA", "tr")]
    out["ris"] = "\n".join(f"{k}  - {v}" for k, v in ris if v) + "\nER  - "
    # Metin içinde ve dipnotta kullanılacak kısa biçimler
    duz = f"{ad} {soyad}" if ad else soyad
    out["isnad_dipnot"] = ", ".join(x for x in (duz, f"“{baslik}”", f"{kap_i} (Erişim {t})" if not surum or not kendi else kap_i[:-1] + f", Erişim {t})") if x) + "."
    out["apa_metin"] = f"({soyad or kap.split(':')[0].split(',')[0]}, {yil or 't.y.'})"
    return out


def _bib(v):
    return re.sub(r"([&%#_$])", r"\\\1", v)


def _oge(e, etiket, surum, uyari=""):
    e = dict(e, surum=surum)
    return {"etiket": etiket, "uyari": uyari, "bicimler": bicimle(e)}


def _madde_url(k, kid, ad, sayfa, osmanli):
    """Maddenin kaynaktaki adresi. İngilizce Vikisözlük'ün Osmanlıca maddeleri Arap harfli yazılışla açılır."""
    url, hedef = k.get("url"), None
    if k.get("sayfa"):
        hedef = sayfa or ad
    elif kid == "enwikt-ota" and osmanli and " " not in osmanli:
        hedef = osmanli
    return url + "/wiki/" + quote(hedef.replace(" ", "_")) if hedef else url


def madde(db, baslik, surum="", tanik=None):
    """Maddenin her kaynağı için ayrı künye. tanik: (yazar, eser, yüzyıl) verilirse maddedeki örnek beyit de eklenir."""
    m = arama.madde(db, baslik)
    if not m:
        return None
    ogeler, gorulen = [], set()
    # Aynı türdeki kayıtlarda birleştirilen ikinci lügat da kendi künyesiyle gösterilir
    satirlar = db.execute("""SELECT k.kaynak_id, k.baslik, k.kaynak_sayfa, k.osmanli, s.kisa, k.id FROM kayit k JOIN kaynak s ON s.id=k.kaynak_id
                             WHERE k.norm=? ORDER BY s.sira, k.id""", (normal(baslik),)).fetchall()
    sira = [k["kaynak_id"] for k in m["kayitlar"]]
    satirlar.sort(key=lambda r: sira.index(r[0]) if r[0] in sira else 99)
    if tanik and tanik[1]:
        yazar, eser, yuzyil = tanik
        yasam = db.execute("SELECT yasam FROM yazar WHERE ad=? OR gorunen=?", (yazar, yazar)).fetchone()
        e = {"baslik": f"{eser} ({yuzyil})" if yuzyil else eser, "kap": BENGU, "madde": m["baslik"], "tur": "metin",
             "yazar": kisi(yazar, yasam[0] if yasam else "") if yazar else None}
        ogeler.append(_oge(e, "Örnek metin", surum, "Dizeler Bengü'nün örneğinden aktarılmıştır; akademik çalışmada eserin neşrinden doğrulayın."))
    for kid, ad, sayfa, osmanli, kisa, no in satirlar:
        k = ESERLER.get(kid)
        yazan = guven.duzey(kid, [r[0] for r in db.execute("SELECT etiket FROM anlam WHERE kayit_id=?", (no,))])
        if kid in ("bengu", "bengu-ozgun") and yazan == "yapay":
            k = {**k, "uyari": YAPAY}
        elif k and yazan == "yapay" and kid not in ("vikisoz", "devellioglu"):
            # başlık kaynaktan, açıklama Bengü'den: açıklama o kaynağa mal edilmez
            k, kisa = {"kap": BENGU, "uyari": BASLIK_UYARI.format(kisa) + YAPAY}, f"Bengü açıklaması ({kisa})"
        elif k and yazan == "karma":  # ikisi ayrı künye: hangi anlamdan yararlanıldıysa o seçilir
            if (BENGU, None) not in gorulen:
                gorulen.add((BENGU, None))
                ogeler.append(_oge({"kap": BENGU, "baslik": ad, "tur": "madde"}, f"Bengü açıklaması ({kisa})", surum, BASLIK_UYARI.format(kisa) + YAPAY))
            k = {**k, "uyari": " ".join(x for x in (KARMA, k.get("uyari")) if x)}
        anahtar = (k["kap"], sayfa) if k else None
        if not k or anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        url = _madde_url(k, kid, ad, sayfa, osmanli)
        ogeler.append(_oge({**k, "baslik": sayfa or ad, "url": url, "tur": "madde"}, kisa, surum, k.get("uyari", "")))
        if kid == "vikipedi":  # aynı adlı ansiklopedi maddeleri birbirinden adıyla ayrılır
            ogeler[-1]["etiket"] += f": {sayfa or ad}"
    return {"baslik": m["baslik"], "bicimler": BICIMLER, "ogeler": ogeler} if ogeler else None


def _metin_ogesi(m, surum):
    ad = bellek.metin_adi(m["sayfa"], m["eser"])
    anonim = not m["yazar"] or str(m["yazar_id"]).startswith("anonim")
    kitap = m["eser"] if m["eser"] and normal(m["eser"]) not in normal(ad) else None
    e = {"baslik": f"{ad} ({kitap})" if kitap else ad, "kap": "Vikikaynak, Özgür Kütüphane", "url": m["url"], "tur": "metin",
         "yazar": None if anonim else kisi(m["yazar"], m["yasam"])}
    return _oge(e, "Vikikaynak", surum, "Metin Vikikaynak'tan alınmıştır. Edisyon kritik gereken çalışmada tenkitli neşirle karşılaştırın.")


def metin(db, mid, surum=""):
    m = db.execute("""SELECT m.*, COALESCE(y.gorunen, y.ad) AS yazar, y.yasam FROM metin m LEFT JOIN yazar y ON y.id=m.yazar_id
                      WHERE m.id=?""", (mid,)).fetchone()
    return {"baslik": bellek.metin_adi(m["sayfa"], m["eser"]), "bicimler": BICIMLER, "ogeler": [_metin_ogesi(m, surum)]} if m else None


def uygulama(surum=""):
    """Bengü'nün kendisi (yöntem bölümünde anılacaksa)."""
    e = {"baslik": BENGU, "kap": BENGU, "tur": "uygulama"}
    b = bicimle(dict(e, surum=surum, url="https://github.com/MiracLight/bengu-sozluk"))
    t = _tarih(datetime.date.today())
    b.update({k: f"*{BENGU}*. Sürüm {surum}. Bilgisayar yazılımı. Erişim {t}. https://github.com/MiracLight/bengu-sozluk" for k in ("isnad", "mla", "chicago")})
    b["apa"] = f"*{BENGU}* (Sürüm {surum}). ({datetime.date.today().year}). [Bilgisayar yazılımı]. https://github.com/MiracLight/bengu-sozluk"
    b["isnad_dipnot"], b["apa_metin"] = f"*{BENGU}* (Sürüm {surum}, Erişim {t}).", f"(Bengü, {datetime.date.today().year})"
    b["bibtex"] = re.sub(r"  howpublished = .*\n", "", b["bibtex"])
    b["ris"] = b["ris"].replace("TY  - CHAP", "TY  - COMP")
    return {"baslik": BENGU, "bicimler": BICIMLER, "ogeler": [{"etiket": "Bengü", "uyari": "", "bicimler": b}]}


def tarama(sorgu, surum=""):
    """Derlem taramasının sonucu: sayılar Bengü'nün kendi hesabıdır."""
    return {"baslik": f"“{sorgu}” derlem taraması", "bicimler": BICIMLER, "ogeler": [
        _oge({"baslik": f"{sorgu} (derlem taraması)", "kap": BENGU, "tur": "tarama"}, "Bengü", surum,
             "Sayılar Bengü'nün bu sürümündeki derleme aittir; çalışmanızda sürümü ve tarama tarihini belirtin. Alıntıladığınız dizeyi ayrıca kendi metniyle kaynak gösterin.")]}


def al(db, tur, b="", kimlik=0, surum="", tanik=None):
    return madde(db, b, surum, tanik) if tur == "madde" else metin(db, kimlik, surum) if tur == "metin" else tarama(b, surum) if tur == "derlem" and b else uygulama(surum)
