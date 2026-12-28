"""Bengü — viki metnini düz metne çevirme ve madde girişinden tanım cümlesi çıkarma.

Vikipedi ve Vikisözlük dökümlerini işleyen araçlar (vikipedi.py, vikisozluk_ek.py) ortak kullanır; veritabanı gerektirmez.
"""
import bz2
import html
import re
import shutil
import subprocess

_YORUM = re.compile(r"<!--.*?-->", re.S)
_REF = re.compile(r"<ref\b[^>]*/>|<ref\b[^>]*>.*?</ref\s*>", re.S | re.I)
_BLOK = re.compile(r"<(gallery|math|timeline|imagemap|score|syntaxhighlight|source|table|chem|hiero|poem)\b[^>]*>.*?</\1\s*>", re.S | re.I)
_ETIKET = re.compile(r"</?[a-zA-Z][^<>]*>")
_SABLON = re.compile(r"\{\{([^{}]*)\}\}")
_TABLO = re.compile(r"\{\|(?:(?!\{\||\|\}).)*\|\}", re.S)
_DOSYA = re.compile(r"\[\[\s*(?:Dosya|File|Image|Resim|Kategori|Category|Media|Ortam)\s*:(?:[^\[\]]|\[\[[^\[\]]*\]\]|\[[^\[\]]*\])*\]\]", re.I)
_BAG = re.compile(r"\[\[(?:[^\[\]|]*\|)?([^\[\]]*)\]\]")
_DIS = re.compile(r"\[(?:https?:)?//[^\s\]]+\s*([^\]]*)\]")
# İçindeki metin cümlenin parçası olan şablonlar: son adsız değer alınır; ötekiler bütünüyle atılır
_METIN_SABLON = {"nowrap", "lang", "dil", "yabancı dil", "yd", "tl", "transl", "çeviriyazı", "büyük", "küçük", "small", "abbr",
                 "kısaltma", "italik", "lang-tr", "script", "unicode", "bağlantı", "link", "ill", "dil bağlantısı", "illm",
                 "harf çevirisi", "bibel", "sub", "sup", "convert", "dönüştür", "birim dönüştür", "dil2"}
_CIZGI = {"snd", "ndash", "spaced ndash", "mdash", "spaced mdash"}   # 1835{{Spaced ndash}}27 Mart 1910


def _sablon_coz(m):
    parca = [p.strip() for p in m.group(1).split("|")]
    ad = parca[0].lower().replace("_", " ")
    degerler = [p for p in parca[1:] if p and not re.match(r"^[\w\- ]{1,20}=", p)]
    if ad in ("convert", "dönüştür", "birim dönüştür") and len(degerler) >= 2:
        return f"{degerler[0]} {degerler[1]}"
    if ad == "ses" and len(degerler) > 1:
        return "" if degerler[1] in ("dinle", "listen", "file") else degerler[1]  # {{ses|Es-Antofagasta.ogg|Antofagasta}}
    if ad in _CIZGI:
        return " - "
    if ad in ("ill", "illm", "diller arası bağlantı", "dil bağlantısı", "bağlantı", "link", "nihongo") and degerler:
        return degerler[0]  # ilk değer görünen ad, ötekiler dil kodu ve hedef ya da Japonca yazılış
    if ad.startswith("eskiusultarih") and degerler:
        return degerler[0]  # {{EskiUsulTarihYU|16 Haziran|5 Haziran}}: bugünkü takvim
    if ad in _METIN_SABLON and degerler:
        return degerler[-1]
    return ""


def duz_metin(x):
    """Viki metni → düz metin (paragraf sonları korunur)."""
    if "&" in x:
        x = html.unescape(x)
        if "&" in x:
            x = html.unescape(x)  # &amp;nbsp;
    x = re.sub(r"<nowiki\s*/>", "", re.sub(r"<!--.*", "", _YORUM.sub("", x)))
    x = re.sub(r"(\]\]|\w'{2,3})[ \u00a0]+['’](?=(?:n?[ıiuü]n|[dt][ae]n?|y?[ıiuü]|y?l?[ae]|n[ae])\b)", r"\1’", x)  # ''Devlet'' 'nin → Devlet'nin
    x = _REF.sub("", x)
    x = _BLOK.sub("", x)
    for _ in range(12):  # iç içe şablonlar içten dışa
        y = _SABLON.sub(_sablon_coz, x)
        if y == x:
            break
        x = y
    for _ in range(4):
        y = _TABLO.sub("", x)
        if y == x:
            break
        x = y
    x = _DOSYA.sub("", x)
    x = re.sub(r"\[(?!\[)([^\[\]]*)\](?=\]\])", r"(\1)", x)  # [[Türkistan (şehir)|Türkistan [Yesi]]]
    x = _BAG.sub(r"\1", x)
    x = _DIS.sub(r"\1", x)
    x = re.sub(r"(?<=\w)'{2,3}(?![dt][ıiuü]r\b)(?=[a-zçğıöşü]{1,6}\b)", "’", x)  # ''Git''ten → Git’ten
    x = re.sub(r"'{2,}", "", x).replace("’", "'")
    x = re.sub(r"(?<=[^\W_]) '(?=(?:n?[ıiuü]n|[dt][ae](?:ki|n)?|n[dt][ae]n?|[dt][ıiuü]r|y?l[ae])\b(?![^'\n]*'(?:\W|$)))", "'", x)  # {{küçük|Cumhuriyeti}} 'nde
    x = _ETIKET.sub(" ", x)
    x = x.replace("\u00a0", " ").replace("\u200e", "").replace("\u200f", "").replace("\u00ad", "")
    return x


# Nokta içeren ama cümle bitirmeyen kısaltmalar
_KISALTMA = {"d", "ö", "dr", "prof", "doç", "yrd", "hz", "vb", "vs", "bkz", "yy", "mö", "ms", "m.ö", "m.s", "st", "sn", "av", "ord", "gen",
             "alb", "org", "korg", "tümg", "tuğg", "bnb", "yzb", "çev", "ing", "fr", "alm", "ar", "far", "osm", "lat", "yun", "rus", "it",
             "isp", "jr", "sr", "mr", "mrs", "no", "yak", "yk", "nr", "ing.", "eski", "vd", "mim", "müh", "op", "uzm", "ört", "ing", "cm",
             "km", "tl", "p", "s", "c", "a", "b", "e", "f", "g", "h", "i", "j", "k", "l", "m", "n", "o", "r", "t", "u", "v", "w", "x", "y", "z", "ş", "ç", "ı", "ü"}
_SON = re.compile(r"[.!?…]+(?=[\s\"”»)]|$)")


def _kapanmayan(p):
    """Eşi olmayan açık parantezlerin yerleri: "Gazze Şeridi (Arapça: قطاع غزة, Filistin'in …"."""
    acik = []
    for i, c in enumerate(p):
        if c in "([":
            acik.append(i)
        elif c in ")]" and acik:
            acik.pop()
    return set(acik)


def ilk_cumle(p, en_az=25):
    """Paragrafın ilk cümlesi: kısaltma, sıra sayısı ve parantez içindeki noktada bölünmez. Kapanmamış parantez sayılmaz."""
    derinlik, i = 0, 0
    kapanmayan = _kapanmayan(p)
    sinirlar = {m.start(): m for m in _SON.finditer(p)}
    while i < len(p):
        c = p[i]
        if c in "([":
            derinlik += i not in kapanmayan
        elif c in ")]":
            derinlik = max(0, derinlik - 1)
        elif i in sinirlar and derinlik == 0:
            m = sinirlar[i]
            once = re.search(r"([\w.]+)$", p[:i])
            soz = (once.group(1) if once else "").lower()
            sonra = p[m.end():].lstrip()
            sayi = (soz.isdigit() and sonra[:1] and not (sonra[:1].isupper() and len(soz) == 4)
                    or re.search(r"(?:^|\s)[IVXL]{2,}$", p[:i]))  # II. Murad
            if not (m.group().startswith(".") and (soz in _KISALTMA or sayi or (sonra[:1].islower()))) and m.end() >= en_az:
                return p[:m.end()].strip()
            i = m.end()
            continue
        i += 1
    return p.strip()


_BOS_PARANTEZ = re.compile(r"\(\s*[,;:/·–-]*\s*(?:(?:okunuşu|telaffuzu|söylenişi|telâffuzu)\s*:?\s*)?[,;:/·\s–-]*\)")


def parantez_duzelt(s):
    """Şablonlar atılınca kalan boş ve yarım parantez içlerini onarır: "( ; d. 1920)" → "(d. 1920)"."""
    s = _BOS_PARANTEZ.sub("", s)
    s = re.sub(r"\(\s*(?:[,;:·]\s*)+", "(", s)
    s = re.sub(r"(?:\s*[,;:·])+\s*\)", ")", s)
    s = re.sub(r"([,;:])(?:\s*[,;:])+", r"\1", s)
    s = re.sub(r"\(\s+", "(", s)
    s = re.sub(r"\s+\)", ")", s)
    s = re.sub(r"\(\s*\)", "", s)
    if s.count("(") > s.count(")"):
        s = re.sub(r"\((?:lang)?\s*\((?=[^()]*\))", "(", s, count=1)   # "Eugène Sue ((20 Ocak 1804 - …)"
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\s+([,;:.!?])", r"\1", s)
    return s.strip()


def giris_paragrafi(metin):
    """Düz metnin ilk gerçek paragrafı: başlık, liste, şablon ve tablo artığı satırlar atlanır.
    Tek satır sonu paragrafı bitirmez: cümle bitmediyse ya da parantez açıksa sonraki satır eklenir."""
    satirlar = [s.strip() for s in metin.split("\n")]
    for i, s in enumerate(satirlar):
        if len(s) < 20 or s[0] in "*#:;|{}!=<_" or s.startswith("__") or "|" in s[:40]:
            continue
        for ek in satirlar[i + 1:i + 6]:
            if not ek or ek[0] in "*#:;|{}!=<_" or "|" in ek[:40] or re.search(r"[.!?:;…]\W*$", s) and s.count("(") <= s.count(")"):
                break
            s += " " + ek
        return s
    return ""


def dokum_ac(yol):
    """Wikimedia .bz2 dökümünü ikili akış olarak açar; kuruluysa çok çekirdekli lbzip2 kullanılır (4–5 kat hızlı)."""
    if shutil.which("lbzip2"):
        return subprocess.Popen(["lbzip2", "-dc", str(yol)], stdout=subprocess.PIPE).stdout
    return bz2.open(yol, "rb")
