"""Bengü — kullanıcının sağladığı Osmanlıca lügat metinlerini temizleyip veri/derleme altına JSON olarak yazar.

İki kaynak okunur (ikisi de isteğe bağlı; verilmeyen atlanır):

  --lugat <osmanlica_lugat_listesi.txt>
      Her satırı "madde başı --- açıklama" olan, Devellioğlu'nun lügatinin taranmış metninden çıkarılmış liste.
      Tarama (OCR) artıkları temizlenir; açıklamanın içine karışmış sonraki maddeler ("âhen-destâne 4 >L~ (b. zf.) :
      demir elli olanlara yakışırcasına") ayrı madde olarak kurtarılır.
      Çıktı: veri/derleme/lugat_devellioglu.json

  --kanar <osmanli_turkcesi_sozlugu.pdf.txt>
      Mehmet Kanar, Osmanlı Türkçesi Sözlüğü'nün PDF'ten çıkarılmış metni:
      "kelime (A.) [ عربی [ 1.anlam. 2.anlam." ve "kelime etmek anlam" satırları; sayfa numaraları ve satır kaymaları
      birleştirilir. Çıktı: veri/derleme/kanar.json

JSON biçimi: [{"baslik", "koken", "koken_ayrinti", "osmanli", "anlamlar": [..], "tur"}]
Bu maddeler aktarımda (araclar/aktar.py → aktar_lugat) YALNIZ sözlükte Türkçe anlamı bulunmayan başlıklar için eklenir.
Telif notu: VERI_LISANSI.md.

Kullanım:  python araclar/lugat_derle.py --lugat liste.txt --kanar kanar.txt
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "araclar"))
sys.stdout.reconfigure(encoding="utf-8")

from cekirdek.normal import ascii_, metin_onar  # noqa: E402

DERLEME = KOK / "veri" / "derleme"
HARF = "a-zâîûêôçğışöüA-ZÂÎÛÇĞİŞÖÜ"
TR_KELIME = re.compile(rf"^[{HARF}'’\-]+$")
ARAP = re.compile(r"[؀-ۿ]")
KOKEN_KISA = {"A": ("Ar", "Arapça"), "F": ("Fa", "Farsça"), "T": ("T", "Türkçe"), "Fr": ("Bt", "Fransızca"),
              "Yun": ("Bt", "Yunanca"), "İt": ("Bt", "İtalyanca"), "a": ("Ar", "Arapça"), "f": ("Fa", "Farsça"),
              "t": ("T", "Türkçe"), "fr": ("Bt", "Fransızca"), "yun": ("Bt", "Yunanca"), "it": ("Bt", "İtalyanca")}
FIIL = r"(?:etmek|eylemek|olmak|olunmak|edilmek|kılmak|kılınmak|bulmak|buyurmak|eylenmek|getirmek|gelmek|vermek|çekmek|düşmek|kalmak|görmek|tutmak|almak|bağlamak)"


# ---------------------------------------------------------------- ortak yardımcılar
def nfc(s):
    return unicodedata.normalize("NFC", s or "")


def baslik_gecerli(b):
    """Madde başı yalnız Türkçe harf, tire, kesme ve boşluktan oluşmalı; tarama çöpü (Sbâb, SmSI) elenir."""
    parcalar = [p for p in re.split(r"[\s\-]+", b) if p]
    if not parcalar or len(b.replace(" ", "").replace("-", "")) < 2:
        return False
    for p in parcalar:
        if not TR_KELIME.match(p) or not re.search(r"[aeıioöuüâîûêô]", p.lower()):
            return False
        if re.search(r"[^aeıioöuüâîûêô'’\-]{4,}", p.lower()) or re.search(r"(.)\1\1", p.lower()):
            return False
        if any(c.isupper() for c in p[1:]):
            return False
    return True


def anlamlara_bol(metin):
    """'1.su. 2.deniz.' / '1. su. 2. deniz' / '1) su; 2) deniz' → ['su', 'deniz']"""
    metin = metin.strip()
    if not metin:
        return []
    parcalar = re.split(r"(?:^|(?<=[\s.;,]))(?:\d{1,2}\s?[.)])\s*(?=[^\d\s])", metin)
    parcalar = [p.strip(" ;,.") for p in parcalar if p and p.strip(" ;,.")]
    out = []
    for p in parcalar or [metin.strip(" ;,.")]:
        p = re.sub(r"\s+", " ", p).strip(" ;,")
        if p and p not in out:
            out.append(p)
    return out[:12]


# ---------------------------------------------------------------- 1) Devellioğlu tarama listesi
OCR_SIMGE = re.compile(r"[•^■£®©$@\\~►♦✓€±°«»_<>{}|#]")
KUYRUK_COP = re.compile(r"(?:\s+\S*" + OCR_SIMGE.pattern + r"\S*)+\s*$")
ETIKET = (r"[(<{]?\s*(?:[aftbş]|fr|it|yun|ar|ing|alm|lât|rum|bulg|moğ|mac|rus|ibr|süry)\s*[.;,!]\s*"
          r"(?:[a-zçşğıüA-Z]{1,5}\s*[.;,!:]\s*){0,5}(?:[^()]{0,30})\)")
GOMULU = re.compile(r"\s" + ETIKET + r"\s*[:;]\s*", re.I)


KUCUK_KELIME = re.compile(r"^[a-zâîûêôçğışöü'’\-]{2,}$")


def ocr_temizle(s):
    s = nfc(s).replace("§", "ğ")
    s = re.sub(r"(?<=[a-zçğışöüâîû])[|J](?=[a-zçğışöüâîû])", "l", s)  # başkan|arı → başkanları, adamJarı → adamları
    s = re.sub(r"\bl(?=s(?:lâm|lam|kender|tanbul))", "İ", s)  # lslâm → İslâm
    s = re.sub(r"(?<=\s)[*■•]+(?=\s)|(?<=\s)[*■•]+(?=\w)|(?<=\w)[*■•]+(?=\s)", "", s)
    s = re.sub(r"(?<=[\s(])‘(?=\w)", "", s)  # ‘belge → belge
    s = re.sub(r"\b(\w+)- (?=[a-zçğışöü])", lambda m: m.group(1) if len(m.group(1)) > 2 else m.group(0), s)  # bayrak- lar
    s = KUYRUK_COP.sub("", s)
    s = re.sub(r"\s+\S*" + OCR_SIMGE.pattern + r"\S*", " ", s)  # kalan tekil çöp sözcükler
    s = re.sub(ETIKET + r"\s*:?", "", s)  # kalmış köken / tür etiketi: "(a. i.)", "(f. b. s.):"
    s = re.sub(r"(?:^|(?<=\s))[a-zA-Zîİ]\.?(?=\s)", "", s)  # tek harflik tarama artığı: "î. aklık", "J Lc"
    s = re.sub(r"\s+\d{1,2}\s*$", "", s)  # sondaki yarım numara: "… sebebolan. 3"
    s = re.sub(r"\(\s*\)|\[\s*\]", "", s)
    s = re.sub(r"\s+([,.;:])", r"\1", s)
    s = re.sub(r"([,.;:])\1+", r"\1", s)
    s = re.sub(r"\s{2,}", " ", s).strip(" ,;-–")
    return s


def _baslik_duzelt(b):
    b = nfc(b).replace("’", "'").strip(" .,;:")
    b = re.sub(r"\s*-\s*", "-", b)
    b = re.sub(r"\s+", " ", b)
    if b[:1].isupper() and (" " in b or "-" in b):  # alt madde (Ber-karâr, Hatteyn-i …) küçük harfle
        b = b[:1].replace("I", "ı").replace("İ", "i").lower() + b[1:]
    return b


def _gomuluyu_ayir(baslik, metin):
    """Açıklamanın içine karışmış sonraki madde(ler)i ayırır: [(başlık, açıklama), …]
    Desen: "… önceki açıklama. YENİ-BAŞLIK <Arap harfli yazılışın tarama çöpü> (a. i.) : yeni açıklama"."""
    out, onceki_son, onceki_baslik = [], 0, baslik
    for m in GOMULU.finditer(metin):
        on = metin[onceki_son:m.start()]
        tokenler = list(re.finditer(r"\S+", on))
        i = len(tokenler) - 1
        while i >= 0 and not KUCUK_KELIME.match(tokenler[i].group().rstrip(",")) and len(tokenler) - i <= 8:
            i -= 1  # Arap harfli yazılışın okunamamış hâli
        bas_i = i
        while bas_i >= 0 and i - bas_i < 3 and TR_KELIME.match(tokenler[bas_i].group().strip(",")) \
                and not tokenler[bas_i - 1].group().endswith((".", ":", ";", "]", ")", "”")) if bas_i > 0 else False:
            bas_i -= 1  # "aşkâr, aşkârâ" gibi çok sözcüklü başlıklar (önceki cümle bitene dek)
        if i < 0:
            continue
        aday = " ".join(t.group() for t in tokenler[bas_i:i + 1]).strip(" ,")
        aday = re.split(r",\s*", aday)[0]
        b = _baslik_duzelt(aday)
        if not baslik_gecerli(b) or ascii_(b)[:1] != ascii_(baslik)[:1] or b[:1].isupper():
            continue
        out.append((onceki_baslik, on[:tokenler[bas_i].start()]))
        onceki_son, onceki_baslik = m.end(), b
    out.append((onceki_baslik, metin[onceki_son:]))
    return out


def lugat_oku(yol):
    from devellioglu_liste import sirada
    gorulen, out = {}, []
    red = {"başlık": 0, "boş": 0, "sıra": 0}
    satirlar = [s.split(" --- ", 1) for s in Path(yol).read_text(encoding="utf-8").splitlines() if " --- " in s]
    # büyük harfli alt maddeler (Ber-karâr, Bî-karâr) ana kelimenin altında durur: sıra denetimine katılmaz
    ana = [no for no, (b, _) in enumerate(satirlar) if not b[:1].isupper()]
    sira = [re.sub(r"[^a-z]", "", ascii_(satirlar[no][0]))[:2] for no in ana]
    sira_disi = {ana[i] for i in range(len(ana)) if not sirada(sira, i)}
    for no, (bas, aciklama) in enumerate(satirlar):
        if no in sira_disi:  # sözlük alfabetiktir: komşularıyla sıra dışı başlık, satırı kaymış tarama hatasıdır
            red["sıra"] += 1
            continue
        bas = re.split(r"\s+(?=\S*[^\w\s'’\-,])", nfc(bas).strip())[0]  # "anık Jİ--£" → "anık"
        for b, m in _gomuluyu_ayir(bas, nfc(aciklama)):
            for tek in re.split(r",\s*", _baslik_duzelt(b)):  # "âferîde-gâr, âferîd-gâr" → iki başlık
                tek = _baslik_duzelt(tek)
                if not baslik_gecerli(tek):
                    red["başlık"] += 1
                    continue
                if tek[:1].isupper() and " " not in tek and "-" not in tek:
                    # büyük harfli tek kelime: özel ad olabilir; tarama çöpüyse (Sbâb, Güneşe) elenir
                    if not re.match(r"^[A-ZÂÇĞİŞÖÜ][a-zâîûçğışöü'’]+$", tek):
                        red["başlık"] += 1
                        continue
                temiz = metin_onar(ocr_temizle(m))
                temiz = re.sub(r"\(\s*bkz\s*[:.]\s*", "(bkz. ", temiz or "")
                anlamlar = [a for a in anlamlara_bol(temiz) if len(re.sub(r"[^\w]", "", a)) >= 2]
                if not anlamlar:
                    red["boş"] += 1
                    continue
                anahtar = (tek, tuple(anlamlar))
                if anahtar in gorulen:
                    continue
                gorulen[anahtar] = True
                tur = "tamlama" if re.search(r"-[ıiuüy]{1,2}-|-[ıiuü] |\s", tek) else "kelime"
                out.append({"baslik": tek, "koken": None, "koken_ayrinti": None, "osmanli": None,
                            "anlamlar": anlamlar, "tur": tur})
    return out, red


# ---------------------------------------------------------------- 2) Mehmet Kanar, Osmanlı Türkçesi Sözlüğü
KANAR_MADDE = re.compile(r"^(?P<b>[^\[\]()]+?)\s*\[?\s*(?:\((?P<k>[A-Za-zİı.\-<>]+)\)?)?\s*\[\s*(?P<a>[^\[]*?)\s*\[\s*(?P<t>.*)$")
KANAR_ETIKETLI = re.compile(rf"^(?P<b>[{HARF}'’\-]+(?: [{HARF}'’\-]+)?)\s*\((?P<k>[A-Za-zİı.\-<>]+)\)\s+(?P<t>[^\[\]]+)$")
KANAR_DEYIM = re.compile(rf"^(?P<b>[{HARF}'’\- ]+? {FIIL}(?:/{FIIL})*|[{HARF}'’]+(?:etmek|eylemek|olmak|edilmek|olunmak))\s+(?P<t>[^\[\]]+)$")


def _koken(k):
    if not k:
        return None, None
    parcalar = [p.strip(".") for p in re.split(r"[.\-<>]+", k) if p.strip(".")]
    adlar = [KOKEN_KISA[p][1] for p in parcalar if p in KOKEN_KISA]
    ilk = KOKEN_KISA.get(parcalar[0]) if parcalar else None
    return (ilk[0] if ilk else None), (", ".join(dict.fromkeys(adlar)) or None)


def kanar_oku(yol):
    satirlar = []
    for s in Path(yol).read_text(encoding="utf-8").splitlines():
        s = nfc(s).strip()
        if not s or re.fullmatch(r"\d{1,4}", s) or "webturkiyeforum" in s or re.fullmatch(r"[A-ZÇĞİÖŞÜ]{1,2}", s) \
                or s.startswith(("OSMANLI TÜRKÇESİ SÖZLÜĞÜ", "Prof. Dr.")):
            continue
        satirlar.append(s)
    maddeler = []  # [baslik, koken, arap, metin]
    for s in satirlar:
        m = KANAR_MADDE.match(s)
        if m and baslik_gecerli(re.sub(r"\s*-\s*", "-", m.group("b").strip())) and \
                (ARAP.search(m.group("a")) or m.group("k")):
            maddeler.append([re.sub(r"\s*-\s*", "-", m.group("b").strip()), m.group("k"), m.group("a"), m.group("t")])
            continue
        e = KANAR_ETIKETLI.match(s)
        if e and baslik_gecerli(e.group("b")):
            maddeler.append([e.group("b"), e.group("k"), "", e.group("t")])
            continue
        d = KANAR_DEYIM.match(s)
        if d:
            maddeler.append([d.group("b").strip(), None, "", d.group("t")])
            continue
        if ARAP.search(s) and re.search(r"\(\.[A-Z]|\]\s*\S*\s*\(\.", s):
            continue  # sağdan sola dönmüş, okunamaz satır: ".zırcahil] اجهل … (.T.-A (echelüminkaragöz"
        if maddeler:  # satır kayması: önceki açıklamanın devamı
            maddeler[-1][3] += " " + s
    out, gorulen = [], set()
    for b, k, a, t in maddeler:
        b = b.split("/")[0].strip()  # "âbâd etmek/eylemek" → "âbâd etmek"
        b = re.sub(r"\s+", " ", b)
        a = a.strip(" ()")
        if a.endswith(")") or t.lstrip().startswith(")") or (")" in t.split("(")[0] and "(" not in t.split(")")[0]):
            t = "(" + t.lstrip(" )") if ")" in t.split("(")[0] else t  # RTL aynalanmış parantez: "meyhane suyu) şarap"
        a = " ".join(reversed(re.sub(r"[()]", "", a).split()))  # PDF metninde sağdan sola sözcük sırası ters
        t = re.sub(r"\s*[\[\]]?\s*[\u0600-\u06ff][\u0600-\u06ff\s]*[\[\]]?\s*", " ", t)  # açıklamaya karışmış Arap harfli artık
        koken, ayr = _koken(k)
        anlamlar = anlamlara_bol(metin_onar(t) or "")
        if not anlamlar:
            continue
        anahtar = (b, tuple(anlamlar))
        if anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        tur = "deyim" if re.search(rf" {FIIL}$", b) else ("tamlama" if re.search(r"-[ıiuüy]{1,2}-|\s", b) else "kelime")
        out.append({"baslik": b, "koken": koken, "koken_ayrinti": ayr, "osmanli": a if ARAP.search(a) else None,
                    "anlamlar": anlamlar, "tur": tur})
    return out


def yaz(ad, liste):
    hedef = DERLEME / ad
    # her madde tek satırda: dosya küçük kalır, git farkları okunur
    hedef.write_text("[\n" + ",\n".join(json.dumps(m, ensure_ascii=False) for m in liste) + "\n]\n", encoding="utf-8")
    print(f"  {hedef.relative_to(KOK)}: {len(liste)} madde")


def main():
    arg = sys.argv[1:]
    if "--lugat" in arg:
        liste, red = lugat_oku(arg[arg.index("--lugat") + 1])
        print(f"Devellioğlu listesi: elenen {red}")
        yaz("lugat_devellioglu.json", liste)
    if "--kanar" in arg:
        yaz("kanar.json", kanar_oku(arg[arg.index("--kanar") + 1]))
    if "--lugat" not in arg and "--kanar" not in arg:
        print(__doc__)


if __name__ == "__main__":
    main()
