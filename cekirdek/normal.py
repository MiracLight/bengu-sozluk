"""Bengü — Türkçe metin normalleştirme.

Aktarım (araclar/aktar.py) ve arama (cekirdek/arama.py) aynı kuralları kullanır.
  normal(): Türkçe harfleri korur; â/î/û ve çeviri yazı işaretlerini (ā ḥ ḳ ṭ ʿ ŋ …) sadeleştirir.
  ascii_(): ayrıca ş ç ğ ö ü ı → s c g o u i (Türkçe klavyesi olmayan kullanıcı için).
"""
import html
import re
import unicodedata

_TABLO = str.maketrans({
    "â": "a", "ā": "a", "á": "a", "à": "a", "ă": "a",
    "î": "i", "ī": "i", "í": "i",
    "û": "u", "ū": "u", "ú": "u",
    "ê": "e", "ē": "e", "é": "e", "ô": "o", "ō": "o",
    "ḥ": "h", "ḫ": "h", "ḳ": "k", "ķ": "k", "ţ": "t", "ḳ": "k", "ṭ": "t", "ṣ": "s", "ẓ": "z", "ż": "z", "ż": "z",
    "ḏ": "d", "ṯ": "t", "ġ": "g", "ñ": "n", "ŋ": "n", "ẕ": "z",
    "¹": "", "²": "", "³": "", "⁰": "",  # Eski Türkçe çeviri yazısındaki ünlü uyumu işaretleri (t²ŋr²i)
    "ʿ": "", "ʾ": "", "'": "", "’": "", "‘": "", "-": "", "̇": "", "̂": "", "̄": "",
})
_ASCII = str.maketrans({"ş": "s", "ç": "c", "ğ": "g", "ö": "o", "ü": "u", "ı": "i"})
_NOKTA = re.compile(r"[.,;:!?()\[\]\"«»“”…/]+")
_BOSLUK = re.compile(r"\s+")


def kucuk(s: str) -> str:
    """Türkçe kurallarıyla küçük harf (I→ı, İ→i)."""
    return s.replace("I", "ı").replace("İ", "i").lower()


def normal(s: str) -> str:
    s = kucuk(unicodedata.normalize("NFC", s or "")).translate(_TABLO)
    s = _NOKTA.sub(" ", s)
    return _BOSLUK.sub(" ", s).strip()


def ascii_(s: str) -> str:
    return normal(s).translate(_ASCII)


# ---------- Arap harfli (Osmanlıca) yazı ----------
_HAREKE = re.compile(r"[ً-ٰٟـ‌‍]")  # harekeler, tatvil, ZWNJ
_ARAP_TABLO = str.maketrans({"ي": "ی", "ى": "ی", "ك": "ک", "ة": "ه", "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
                             "ۀ": "ه", "ؤ": "و", "ئ": "ی", "ء": ""})
ARAP_HARF = re.compile(r"[؀-ۿ]")


def arap_normal(s: str) -> str:
    """Arap harfli yazıyı karşılaştırma için sadeleştirir (hareke yok, ي/ی ك/ک farkı yok)."""
    s = _HAREKE.sub("", s or "").translate(_ARAP_TABLO)
    return _BOSLUK.sub(" ", s).strip()


def arap_mi(s: str) -> bool:
    return bool(ARAP_HARF.search(s or ""))


_PARANTEZ = re.compile(r"\([^)]*\)")


def tanim_parcalari(metin: str):
    """'pres, basınç, baskı' → ['pres', 'basınç', 'baskı'] ; parantezli etiketler ve uzun açıklamalar atılır."""
    metin = _PARANTEZ.sub(" ", metin or "")
    out = []
    for p in re.split(r"[;,]", metin):
        p = normal(p)
        if p and len(p.split()) <= 3 and len(p) <= 40:
            out.append(p)
    return out


# ---------- Okura bir şey söylemeyen ve kısmen söyleyen tanımlar ----------
_ZAYIF = re.compile(r"(?:kelimesinin|sözcüğünün|sözünün|kavramının) (?:(?:eş|zıt|karşıt) ?anlamlısı\W*$|çekimi|"
                    r"(?:yanlış|hatalı|farklı|başka|eski|diğer|bozuk) (?:bir )?(?:kullanım|yazılış|yazım|söyleniş|biçim|şekl))"
                    r"|^\W*(?:bkzr?|bk|bakınız)\b|^→", re.I)
_AD_TANIMI = re.compile(r"^bir (?:erkek|kadın|kız|kız ve erkek|erkek ve kız) (?:adı|ismi)|\bsoyad[ıi]\b|\bköy(?:ü|lerinden)?\b|\bbağlı\b", re.I)


def zayif_anlam(metin, baslik=""):
    """Tanım başka bir maddeye gönderiyor ("uçurum kelimesinin eş anlamlısı", "hayal sözcüğünün çekimi") ya da başlığı
    yineliyorsa True. Böyle bir tanım kaydın ve aramanın ilk anlamı olmasın."""
    return not metin or bool(_ZAYIF.search(metin)) or (bool(baslik) and normal(metin) == normal(baslik))


def ad_tanimi(metin):
    """Yalnız kişi, soyadı ya da köy adı olduğunu söyleyen tanım ("Bir erkek adı.")."""
    return bool(_AD_TANIMI.search(metin or ""))


def karsilik_mi(metin, kelime):
    """Kelime, tanımda kendi başına bir karşılık mı ("öğretici, öğretmen") yoksa bir sayımın ya da tamlamanın parçası mı
    ("kitap, mecmua, makale başlığı"; "at, araba gibi taşıtlar")?"""
    for bolum in _PARANTEZ.sub(" ", metin or "").split(";"):
        parcalar = [p for p in (normal(x) for x in bolum.split(",")) if p]
        if kelime not in parcalar:
            continue
        son = parcalar[-1].split()
        if len(parcalar) > 5 or len(son) > 3 or re.search(r"\b(?:gibi|vb|vs|ve|veya|ya|ile|vesaire)\b", parcalar[-1]):
            continue
        if any(" " in p and p[-1] in "ıiuü" for p in parcalar[parcalar.index(kelime) + 1:]):
            continue  # "… makale başlığı": önceki parçalar da tamlamaya bağlıdır
        if len(parcalar) > 3 and len(parcalar[0].split()) > 2:
            continue  # "dört unsur ateş, hava, su, toprak"
        return True
    return False


# ---------- Kaynak metinlerdeki yazım / kodlama artıkları ----------
_DUZELTME = {"a": "â", "i": "î", "u": "û", "e": "ê", "o": "ô", "A": "Â", "I": "Î", "U": "Û", "E": "Ê", "O": "Ô"}
_BOZUK_CIRC = re.compile(r"&([aeiouAEIOU])[a-z]{0,3}?(?:circ|irc|rc);")  # tell&arirc;la → tellâla (yazım hatalı varlık adı)
# yumuşak tire, sıfır genişlikli boşluk, yön işaretleri (LRM, RLM, PDF …), BOM, bozuk karakter. Farsça yazılışlarda gerekli
# olan sıfır genişlikli birleştirmeme işareti (U+200C, قره‌غول) korunur.
_GORUNMEZ = re.compile("[\u00ad\u200b\u200e\u200f\u202a-\u202e\u2060\u2066-\u2069\ufeff\ufffd]")
# Windows-1252 tırnakları yanlış çözülüp C1 denetim karakteri olarak kalmış (\x93Gözümüz\x94 → “Gözümüz”)
_CP1252 = str.maketrans({"\x82": "‚", "\x84": "„", "\x85": "…", "\x8b": "‹", "\x91": "‘", "\x92": "’", "\x93": "“",
                         "\x94": "”", "\x96": "–", "\x97": "—", "\x9b": "›"})
_DENETIM = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
_NOWIKI = re.compile(r"<nowiki\s*>(.*?)</nowiki\s*>|<nowiki\s*/>", re.I | re.S)
_DIPNOT = re.compile(r"<ref\b[^>]*/>|<ref\b[^>]*>.*?(?:</ref\s*>|$)", re.I | re.S)  # dipnot metni satıra karışmasın
# Yazı tiplerinde bulunmayan ya da kaymış görünen simgelerin düzgün karşılığı
_SIMGE = str.maketrans({"\u201f": "’", "\u201b": "‘", "\u2010": "-", "\u2015": "—", "\ufb01": "fi", "\ufb02": "fl"})
_CIFT_NOKTA = re.compile("(?<=[iİ])\u0307")  # "İ".lower() artığı: i̇çin → için
_BOS_ETIKET = re.compile(r"</?(?:section|noinclude|onlyinclude|includeonly|pages|references|nowiki)\b[^>]*>", re.I)
_VIKI_BAG = re.compile(r"\[\[(?:[^\[\]|{}]*\|)?([^\[\]|{}]*)\]\]")
_VIKI_BOZUK = re.compile(r"\[\[?([^\[\]|{}]*)(?:\||\]|\}\})([^\[\]{}]*?)(?:\]\]|\}\})")
_SABLON = re.compile(r"\{\{([^{}|]*)((?:\|[^{}]*)?)\}\}")
# Yalnız biçim veren şablonlar: içindeki metin korunur ({{büyük|Gazel}} → Gazel); diğer şablonlar bütünüyle atılır
_BICIM_SABLON = re.compile(r"(?i)^\s*(?:x*-?(?:larger|smaller|large|small)|büyük|küçük|sc|smallcaps|nowrap|center|ortala|"
                           r"span|font|color|renk|lang|dil|sup|sub|kalın|italik|bold|italic|uc|lc|em|ç|r)\s*$")
_ETIKET = re.compile(r"</?[a-zA-Z][a-zA-Z0-9]*(?:\s[^<>]*)?/?>")
_NOKTALAMA_ONCE = re.compile(r"(?<=[^\s.…])[ \t\u00a0]+([,;:!?])(?=\s|$|[\"'”»)])")
_NOKTA_ONCE = re.compile(r"(?<=[^\s.…])[ \t\u00a0]+\.(?=\s*$|\s+[^.\s])")


def metin_onar(s, tek_satir=True):
    """Kaynaklardan gelen metindeki kodlama ve işaretleme artıklarını giderir (anlamı değiştirmeden):
    çözülmemiş HTML varlıkları (sem&acirc;ya → semâya, &mdash; → —), görünmez yumuşak tire ve sıfır genişlikli boşluk
    (hik­met → hikmet), Windows-1252 tırnak artıkları (\x93 → “), kalmış viki bağlantıları / şablon parantezleri ve etiketler, noktalamadan önceki boşluk."""
    if not s:
        return s
    for _ in range(3):  # çift kodlanmış varlıklar (&amp;acirc;)
        if "&" not in s:
            break
        s = _BOZUK_CIRC.sub(lambda m: _DUZELTME[m.group(1)], s)
        y = html.unescape(s)
        if y == s:
            break
        s = y
    s = _DENETIM.sub(" ", _GORUNMEZ.sub("", s.translate(_CP1252)))
    s = _CIFT_NOKTA.sub("", unicodedata.normalize("NFC", s).translate(_SIMGE))
    if "<" in s:
        s = _NOWIKI.sub(lambda m: m.group(1) or "", s)  # Pir Sultan<nowiki>'</nowiki>ım → Pir Sultan'ım
        s = _DIPNOT.sub("", s)
        s = _BOS_ETIKET.sub("", s)
    if any(c in s for c in "[]{}<"):
        s = _VIKI_BAG.sub(r"\1", s)
        for _ in range(3):  # iç içe şablonlar içten dışa
            y = _SABLON.sub(lambda m: m.group(2).rsplit("|", 1)[-1].strip() if _BICIM_SABLON.match(m.group(1)) else "", s)
            if y == s:
                break
            s = y
        s = re.sub(r"^\s*\{\{[^{}]*\}(?!\})\s*", "", s)  # tek kapanışlı bozuk şablon: "{{t|dil=tr|din} Bir inanışa"
        s = _VIKI_BOZUK.sub(lambda m: m.group(2).strip() or m.group(1), s)
        if "{{" in s and "}}" not in s and not s.lstrip().startswith("{{"):
            s = s[:s.index("{{")]  # kapanmamış şablon: "…çeker.{{VS|…" → "…çeker."
        s = re.sub(r"\[\[|\]\]|\{\{|\}\}", "", s)
        s = _ETIKET.sub(" ", s)
    if "''" in s:  # viki italik / kalın işaretleri; kelime içinde kalmışsa kesme işaretidir (Hatâyî''yem → Hatâyî'yem)
        s = re.sub(r"'{3,}", "", s)
        s = re.sub(r"(?<=\w)''(?=\w)", "'", s)
        s = s.replace("''", "")
    if tek_satir:
        s = re.sub(r"\s+", " ", s)
    else:
        s = re.sub(r"[ \t\u00a0]+", " ", s)
    s = _NOKTALAMA_ONCE.sub(r"\1", s)
    s = _NOKTA_ONCE.sub(".", s)
    return s.strip()

# Kaynaktaki yazım artıkları: madde imi, viki bağlantı kalıntısı, eksik parantez, yinelenen sözcük
_ADRES = re.compile(r"\s*\(?\s*(?:https?://|www\.)[^\s()]+\s*\)?")
_BAG_KALINTISI = re.compile(r"\w+ ?\|(\w+)\]*")
_CIFT = re.compile(
    r"\b(yaprağında|elde(?= elde edil)|şahıs|deniz(?= deniz (?:taşıtı|sularının))|kabul|bestelenmiş|eserin|oluşan|yüzyıl|ve(?= ve\b)|en(?= en hızlı)|yapılan|durumu|eden|konulan|"
    r"inandıkları|zorunda|ile|doğada|eğitim|sularının|dinlemek|cihaz|yaptığı|sanal|geçiren|cinsel|olan|yapımı|dönüşlü|gibi|nesilden(?= nesilden nesile)|"
    r"verilen|tarafından|alan|bulunan|arasında|yılında|konuşulan|kullanılan|varlığını|süren|adlı|komedi|yazılan|oynadığı|kasabasında|"
    r"yüzyıllarda|bulgularını|grupları|sistemleri|tarihli|kafatasının|osmanlı|bakanı) \1\b", re.I)


def tanim_onar(m, ansiklopedi=False):
    """Tanımın yazım artıklarını giderir; sözcüklere dokunmaz. Harf içermeyen tanım (".", "<") boş döner.

    ansiklopedi: Vikipedi cümlesinde eksik parantezin yeri kestirilemez, olduğu gibi bırakılır."""
    if not m:
        return m
    m = _ADRES.sub(" ", m)
    m = re.sub(r"^(?!\.\.\.-)[#*:;,.)\]/\s]+", "", m) if re.search(r"[^\W_]", m) else ""
    m = _BAG_KALINTISI.sub(r"\1", m)
    m = re.sub(r"(?<![\w*])\*(?=[A-ZÇĞİÖŞÜ])|(?<=\w)\*$", "", m)      # Derleme Sözlüğü'nün ilçe imi: *Yalvaç
    m = _CIFT.sub(r"\1", m)
    m = re.sub(r"\(\s+", "(", re.sub(r"\s+\)", ")", m))
    m = re.sub(r"\s+([,;])(?=\s|[^\W\d])\s*", r"\1 ", m)     # "maddesi ,simgesi" → "maddesi, simgesi"
    m = re.sub(r",(?:\s*,)+", ",", m)
    m = re.sub(r"\(([^()\[\]]*)\]", r"(\1)", m)               # (halk dili]
    if not ansiklopedi:
        ac, kapa = m.count("("), m.count(")")
        if kapa == ac + 1 and ":)" not in m and re.match(r"[^()]*[^\W\d_][^()]\)|[^()]*\w{2}\)", m):
            m = "(" + re.sub(r"\)(?=\w)", ") ", m, count=1)    # "Deve) Çöktürülerek" → "(Deve) Çöktürülerek"
        elif ac == kapa + 1 and re.search(r"\([^()]{2,40}$", m) and not m.startswith("("):
            m += ")"                                          # "kokulu bir bitki (Geranium"
        elif ac == kapa + 1 and m.startswith("("):
            m = m[1:].lstrip() if re.search(r"\w{2}\. ", m) else m + ")" if len(m) < 60 else m
    m = re.sub(r"(?:\s*[,;:(]|\s+[-–])+$", "", m)
    m = re.sub(r"(?<!\.)\.\.$|\.{4,}$|\.,$", ".", m)
    m = re.sub(r"^(?=d[ea]n (?:dolayı|ve -d))", "-", m)
    return re.sub(r"[ \t]{2,}", " ", m).strip()
