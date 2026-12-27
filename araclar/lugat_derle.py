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
Devellioğlu için veri/derleme/devellioglu_basliklar.json'daki, satırı bozuk ya da başka maddenin içinde kalan başlıkların
tanımları ayrıca aranır (basliklari_kurtar).
Aktarımda (araclar/aktar.py → aktar_lugat) Türkçe anlamı bulunmayan başlıkların bütün maddeleri, anlamı olan başlıklarınsa
yalnız yeni bir şey söyleyen maddeleri eklenir.
Telif notu: VERI_LISANSI.md.

DİKKAT: Depodaki kanar.json ve lugat_devellioglu.json bu ayrıştırıcının çıktısı üzerinde sonradan düzeltildi (tarama
hataları, bölünmüş kelimeler, kaymış simgeler, eski yazımlar). Yeniden üretmek o düzeltmeleri siler; bu yüzden var olan
dosyanın üzerine ancak --uzerine-yaz verilirse yazılır. Tek tek düzeltmeler doğrudan JSON dosyalarında yapılır.

Kullanım:  python araclar/lugat_derle.py --lugat liste.txt --kanar kanar.txt [--uzerine-yaz]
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
# (?<![^\W\d_]): kısaltma ayrı bir sözcük olmalı. Yoksa "(bkz : adâlet, dâd)" içindeki "t, dâd)" etiket sanılıp
# göndermenin yarısı siliniyordu ("doğruluk, (bkz. adâle").
ETIKET = (r"[(<{]?\s*(?<![^\W\d_])(?:[aftbş]|fr|it|yun|ar|ing|alm|lât|rum|bulg|moğ|mac|rus|ibr|süry)\s*[.;,!]\s*"
          r"(?:[a-zçşğıüA-Z]{1,5}\s*[.;,!:]\s*){0,5}(?:[^()]{0,30})\)")
# Gömülü madde işareti: "BAŞLIK <Arap harfli yazılışın tarama çöpü> (a. i.) : açıklama". Taramada nokta ve açılan
# ayraç sıkça bozulur: "(a i. külfet'den c. : …) :", "( a - seyyâh'ın c. ) :", "(f- J-) :", "(b„ î.) :", "^a. i.) :",
# "("ka" uzun okunur, f. i.) :", "Cf. b. s.) :". Bazı maddelerde ":" yerine doğrudan gönderme gelir: "(a. i.), (bkz : …)".
# Bu yüzden işaret kapanan ayraçtan geriye doğru aranır: ayraç içinde köken/tür kısaltması varsa yeni madde başlar.
GOMULU_SON = re.compile(r"\)\s*[•.,;]*\s*(?::|;|(?=\(\s*bkz)|(?=\[\s*aslı))\s*")
GOMULU_KISALTMA = re.compile(r"(?:^|[\s,\"'“(^])(?:[aâftbşiîİ]|fr|it|yun|ar|ing|alm|lât|rum|bulg|moğ|mac|rus|ibr|süry|cü)"
                             r"\s*(?=[.,;:)\-*„'’•^]|\s+[a-zçşğıüîİ]{1,3}\s*[.,)])")


GOMULU_EK = re.compile(r"\bc\s*\.|\bmüen\s*\.|'[nN]?(?:den|dan|ten|tan|[ıiuü]n)\b")  # "(… ağa'nın Arap, c.)"


class _Isaret:
    def __init__(self, bas, son, kesin=True):
        self.bas, self.son, self.kesin = bas, son, kesin

    def start(self):
        return self.bas

    def end(self):
        return self.son


GOMULU_ACIK = re.compile(r"[(<{]\s*(?:[aftbş])\s*[.,]\s*(?:[a-zçşğıüî]{1,3}\s*[.,\-\d]*\s*){0,2}[^()\[\]:]{0,40}?:\s*")


GOMULU_YARIM = re.compile(r"\(\s*[aftb]\s*[.\-]\s*(?:[a-zçşğıüî]{1,3}\s*\.\s*){0,2}")


def _isaretler(metin):
    """Açıklamadaki gömülü madde işaretleri (başlangıç, bitiş). Kapanan ayracı kaybolmuşlar da: "alâmet (a.: alâmât"."""
    hepsi = list(_kapali_isaretler(metin))
    for m in GOMULU_ACIK.finditer(metin):
        if "bkz" not in m.group() and not any(i.bas <= m.start() < i.son or m.start() <= i.bas < m.end() for i in hepsi):
            hepsi.append(_Isaret(m.start(), m.end()))
    for m in GOMULU_YARIM.finditer(metin):  # ayracı da iki noktası da kaybolmuş: "tezâvürât (a. tezâvür'ün c.) …"
        if ")" not in metin[m.end():m.end() + 25] and \
                not any(i.bas <= m.start() < i.son or m.start() <= i.bas < m.end() for i in hepsi):
            hepsi.append(_Isaret(m.start(), m.end(), kesin=False))
    return sorted(hepsi, key=lambda i: i.bas)


def _kapali_isaretler(metin):
    onceki = 0
    for m in GOMULU_SON.finditer(metin):
        kapa = m.start()
        pencere_bas = max(onceki, kapa - 90)
        pencere = metin[pencere_bas:kapa]
        ac = pencere.rfind("(")
        if ac < 0:
            ac = max(pencere.rfind("{"), pencere.rfind("<"))
        if pencere.rfind(")") > ac:  # açılan ayraç kaybolmuş, önceki ayraç başka bir şeye ait: "(bkz : x ). y C b. s.) :"
            pencere_bas += pencere.rfind(")") + 1
            pencere = metin[pencere_bas:kapa]
            ac = -1
        ic = pencere[ac + 1:] if ac >= 0 else pencere[-45:]
        if "bkz" in ic or ")" in ic:
            continue
        if ac < 0 and not re.match(r"\s*:", metin[kapa + 1:]):
            continue  # açılan ayracı kaybolmuş işaret yalnız ":" ile kabul edilir
        k = GOMULU_KISALTMA.search(ic) or GOMULU_EK.search(ic)
        kesin = bool(k)
        if not k:
            # "âb-i- güşâde (açılmış su): …" gibi kelimesi kelimesine çeviri ayracı da madde başlatır; ama işaret
            # kesin olmadığından ayrım yalnız başlık okunabilirse yapılır
            if ac < 0 or not re.match(r"\s*:", metin[kapa + 1:]):
                continue
            k = re.search(r"\S", ic) or re.search(r"$", ic)
        if ac >= 0:
            bas = pencere_bas + ac
        else:
            bas = pencere_bas + len(pencere) - len(ic) + k.start()
            if metin[bas].isspace() or metin[bas] in ",\"'“(^":
                bas += 1  # eşleşmenin başındaki ayırıcı başlığın sonu değildir
            while bas > pencere_bas and not metin[bas - 1].isspace():
                bas -= 1  # kısaltmaya yapışık çöp: "Cf.", "^a."
        yield _Isaret(bas, m.end(), kesin)
        onceki = m.end()





KUCUK_KELIME = re.compile(r"^[a-zâîûêôçğışöü'’\-]{2,}$")


def ocr_temizle(s):
    s = nfc(s).replace("§", "ğ")
    s = re.sub(r"(?<=[a-zçğışöüâîû])[|J](?=[a-zçğışöüâîû])", "l", s)  # başkan|arı → başkanları, adamJarı → adamları
    s = re.sub(r"\bl(?=s(?:lâm|lam|kender|tanbul))", "İ", s)  # lslâm → İslâm
    s = re.sub(r"(?<=\s)[*■•]+(?=\s)|(?<=\s)[*■•]+(?=\w)|(?<=\w)[*■•]+(?=\s)", "", s)
    s = re.sub(r"(?<=[\s(])‘(?=\w)", "", s)  # ‘belge → belge
    s = re.sub(r"\b(\w+)- (?=[a-zçğışöü])", lambda m: m.group(1) if len(m.group(1)) > 2 else m.group(0), s)  # bayrak- lar
    s = KUYRUK_COP.sub("", s)
    s = re.sub(r"(?:^|\s+)\S*" + OCR_SIMGE.pattern + r"\S*", " ", s)  # kalan tekil çöp sözcükler
    s = re.sub(ETIKET + r"\s*:?", "", s)  # kalmış köken / tür etiketi: "(a. i.)", "(f. b. s.):"
    # göndermedeki anlam numarası ("(bkz : burzag 2 )") numaralı anlam sanılıp tanımı ortadan bölüyordu
    s = re.sub(r"\(\s*bkz[^()]*\)", lambda m: re.sub(r"\s+\d{1,2}\s*(?=[,)])", "", m.group()), s)
    s = re.sub(r"(?:^|(?<=\s))[a-zA-Zîİ]\.?(?=\s)", "", s)  # tek harflik tarama artığı: "î. aklık", "J Lc"
    s = re.sub(r"\s+\d{1,2}\s*$", "", s)  # sondaki yarım numara: "… sebebolan. 3"
    s = re.sub(r"(?<=[.)\],;])\s*[^\W\d_]\s*$", "", s)  # sondaki tek harflik sayfa artığı: "erkek adı. v"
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
    for m in _isaretler(metin):
        if onceki_son == 0 and not any(KUCUK_KELIME.match(t.strip(",.")) for t in metin[:m.start()].split()):
            onceki_son = m.end()  # açıklamanın başındaki kendi etiketi: "(a. i.) : …"
            continue
        if re.search(r"(?:^|\s)\d{1,2}\s*\.\s*$", metin[onceki_son:m.start()]):
            continue  # "3. (sinh'in c.) : diş yuvaları" — aynı maddenin numaralı anlamı
        on = metin[onceki_son:m.start()]
        on = re.sub(r"\S+$", lambda t: " " if not KUCUK_KELIME.match(t.group()) else t.group(), on)  # ayraca yapışık çöp
        tokenler = list(re.finditer(r"\S+", on))
        i = len(tokenler) - 1
        harf = ascii_(baslik)[:1]
        while i >= 0 and len(tokenler) - i <= 8 and not (KUCUK_KELIME.match(tokenler[i].group().rstrip(","))
                                                          and ascii_(tokenler[i].group())[:1] == harf):
            if re.match(r"^(?:[a-zçğışöüâîû]{2,}|\d{1,2})[.;]$", tokenler[i].group()):
                i = -1  # cümle sonu geçilemez: başlık işaretin hemen önünde olmalı
                break
            i -= 1  # Arap harfli yazılışın okunamamış hâli ("ojl", "ıjrj" gibi küçük harfli çöp de olabilir)
        if i >= 0 and len(tokenler) - i > 8:
            i = -1
        son_i = i
        # Başlığın baş harfi tutmayan devamı da başlıktır: "bism-i şâh", "el-cünûnü fünûn", "ve helümme cerrâ".
        # Arap harfli yazılışın tarama çöpü ("ojl", "ıjrj", "jta") Türkçe sözcüğe benzemez: j içerir ya da ünlüsü azdır.
        while i >= 0 and son_i < len(tokenler) - 1 and son_i - i < 3 and _turkce_gibi(tokenler[son_i + 1].group()):
            son_i += 1
        bas_i = i
        # "maktûl, maktule" gibi virgüllü başlık dizisi ya da "şâh-ı aşk" gibi izafetli başlık: önceki sözcük de başlığa
        # katılır. (Eski koşul öncelik hatası yüzünden "* tekellüf" gibi çöpü de katıp başlığı geçersiz kılıyordu.)
        while bas_i > 0 and i - bas_i < 2 and TR_KELIME.match(tokenler[bas_i - 1].group().rstrip(",")) \
                and (re.search(r"(?:,|-[ıiuüy]{1,2})$", tokenler[bas_i - 1].group())
                     or tokenler[bas_i - 1].group() == tokenler[bas_i].group()):  # ikileme: "çâk çâk"
            bas_i -= 1
        b = None
        if i >= 0:
            aday = " ".join(t.group() for t in tokenler[bas_i:son_i + 1]).strip(" ,")
            b = _baslik_duzelt(re.split(r",\s*", aday)[0])
            if not baslik_gecerli(b) or ascii_(b)[:1] != ascii_(baslik)[:1] or b[:1].isupper():
                b = None
        # Başlık okunamasa da etiketten sonrası başka bir maddenin açıklamasıdır: önceki açıklama burada kesilir,
        # sahipsiz kalan parça alınmaz (eskiden önceki maddenin sonuna eklenip "tekehhün … tekellüf İ< (a …):" oluyordu).
        if not m.kesin and (not b or (bas_i > 0 and not tokenler[bas_i - 1].group().endswith((".", ";", ")", "]")))):
            continue  # kesin olmayan işaret: başlık okunamadıysa ya da önceki cümle bitmemişse açıklamanın parçasıdır
        kes = tokenler[bas_i].start() if b else _kesim_yeri(on, tokenler)
        out.append((onceki_baslik, on[:kes]))
        onceki_son, onceki_baslik = m.end(), b
    out.append((onceki_baslik, metin[onceki_son:]))
    return [(b, a) for b, a in out if b]


def _turkce_gibi(t):
    if not KUCUK_KELIME.match(t) or len(t) < 3 or "j" in t:
        return False
    return sum(c in "aeıioöuüâîûê" for c in t) * 3 >= len(re.sub(r"[-'’]", "", t))


def _kesim_yeri(on, tokenler):
    """Başlığı okunamayan gömülü maddede önceki açıklamanın bittiği yer: son cümle sonu (". " ya da ")"),
    yoksa sondaki bozuk sözcüklerin başı."""
    son = max((m.end() for m in re.finditer(r"[.;:!?)\]](?=\s)", on)), default=-1)
    if son > 0:
        return son
    i = len(tokenler)
    while i > 0 and not KUCUK_KELIME.match(tokenler[i - 1].group().rstrip(",")):
        i -= 1
    return tokenler[i - 1].end() if i > 0 else 0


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
                anlamlar = _temiz_anlamlar(m)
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


# ---------------------------------------------------------------- 1b) Anlamı kaçan başlıkların kurtarılması
def _anahtar(b):
    return re.sub(r"[^a-z]", "", ascii_(b))


# alan ve dil kısaltmaları: ardındaki nokta tanımın sonu değildir ("fiz. yansıma eğrisi")
ALAN = (r"bkz|fr|ar|a|f|t|b|c|i|s|gr|ed|hek|tas|huk|fık|fiz|kim|psik|anat|bot|zool|coğr|astr|mant|fels|sos|mec|tıb|mat|geo|"
        r"biy|ask|kon|tar|ped|ekon|müz|mim|hz|jeol|meteor|terc|müen|bas|asıl|mol|sosy|man|riy|lıuk|eeğr")
ALAN_SONU = re.compile(rf"""(?:^|[\s(\["'“])(?:{ALAN}|\d+)$""", re.I)


def _tanim_kes(metin):
    """Alt maddenin tanımı: ilk cümle sonuna, "|" ayracına ya da sonraki "başlık :" işaretine kadar."""
    son = len(metin)
    derinlik = 0
    for m in re.finditer(r"[()\[\]|\n]|\.(?=\s|$)|\s\S+\s*:\s", metin):
        t = m.group()
        if t in "([":
            derinlik += 1
        elif t in ")]":
            derinlik = max(0, derinlik - 1)
        elif t in "|\n":
            son = m.start()
            break
        elif t == ".":
            if derinlik or ALAN_SONU.search(metin[:m.start()]):
                continue  # kısaltma ya da numaralı anlam
            son = m.start()
            break
        elif not derinlik:  # sonraki alt madde
            son = m.start()
            break
    return metin[:son]


def _temiz_anlamlar(m):
    temiz = metin_onar(ocr_temizle(m))
    temiz = re.sub(r"\(\s*bkz\s*[:.]\s*", "(bkz. ", temiz or "")
    anlamlar = [re.sub(r"\.\s*\d{1,2}\.?$", "", a) for a in anlamlara_bol(temiz)]  # "… ayırma. 2"
    return [a for a in anlamlar if len(re.sub(r"[^\w]", "", a)) >= 2]


def basliklari_kurtar(yol, basliklar, bulunan):
    """Devellioğlu başlık listesinde olup ayrıştırıcının anlamını alamadığı maddeler. İki yoldan aranır:

      1) kendi satırı var ama başlığı taramada bozulmuş ("âlam-sOz --- cihânı yakan") ya da sıra dışı kalmış;
      2) başka bir maddenin içinde alt madde olarak geçiyor ("… âkil ül-beşer : insan eti yiyen").

    Başlık temiz listeden, tanım lügat metninden gelir; tanım bulunamazsa madde eklenmez."""
    metin = nfc(Path(yol).read_text(encoding="utf-8"))
    aranan = {}
    for b in basliklar:
        k = _anahtar(b)
        if k and k not in bulunan:
            aranan.setdefault(k, b)
    tanim = {}
    for satir in metin.splitlines():
        if " --- " in satir:
            bas, aciklama = satir.split(" --- ", 1)
            for parca in bas.split(","):
                k = _anahtar(parca)
                if k in aranan:
                    # satıra karışmış sonraki maddeler ayrılır: yalnız ilk parça bu başlığındır
                    ilk = _gomuluyu_ayir(aranan[k], aciklama)
                    if ilk and ilk[0][0] == aranan[k]:
                        tanim.setdefault(k, ilk[0][1])
    tam = {nfc(b).casefold(): k for k, b in aranan.items()}
    for m in re.finditer(r"\s*:\s+", metin):
        sol = metin[max(0, m.start() - 60):m.start()].split("\n")[-1].split("|")[-1]
        sozcuk = sol.split()
        for n in range(min(5, len(sozcuk)), 0, -1):
            k = tam.get(" ".join(sozcuk[-n:]).casefold())
            if k:
                tanim.setdefault(k, _tanim_kes(metin[m.end():m.end() + 300]))
                break
    out = []
    for k, m in tanim.items():
        anlamlar = _temiz_anlamlar(m)
        # tarama çöpü kalan tanım alınmaz: çoğu harf, başı okunur olmalı
        anlamlar = [a for a in anlamlar if sum(c.isalpha() or c.isspace() for c in a) >= 0.75 * len(a)
                    and re.match(r"^[\[(\"“']*[^\W\d_]{2}", a) and not re.fullmatch(rf"(?:{ALAN})\.?|\W*\w{{1,3}}\W*", a, re.I)]
        if not anlamlar:
            continue
        b = aranan[k]
        tur = "tamlama" if re.search(r"-[ıiuüy]{1,2}-|-[ıiuü] |\s", b) else "kelime"
        out.append({"baslik": b, "koken": None, "koken_ayrinti": None, "osmanli": None, "anlamlar": anlamlar, "tur": tur})
    return out


# ---------------------------------------------------------------- 2) Mehmet Kanar, Osmanlı Türkçesi Sözlüğü
KANAR_MADDE = re.compile(r"^(?P<b>[^\[\]()]+?)\s*\[?\s*(?:\((?P<k>[A-Za-zİı.\-<>]+)\)?)?\s*\[\s*(?P<a>[^\[]*?)\s*\[\s*(?P<t>.*)$")
KANAR_ETIKETLI = re.compile(rf"^(?P<b>[{HARF}'’\-]+(?: [{HARF}'’\-]+)?)\s*\((?P<k>[A-Za-zİı.\-<>]+)\)\s+(?P<t>[^\[\]]+)$")
KANAR_DEYIM = re.compile(rf"^(?P<b>[{HARF}'’\- ]+? {FIIL}(?:/{FIIL})*|[{HARF}'’]+(?:etmek|eylemek|olmak|edilmek|olunmak))\s+(?P<t>[^\[\]]+)$")


KANAR_ICINDE = re.compile(rf"(?<=[.;])\s+([{HARF}'’‘\-]+(?: [{HARF}'’‘\-]+){{0,2}}(?:\([{HARF}]\))?)(?:\s+/\S{{0,3}})?\s*"
                          r"\(((?:A|F|T|Fr|Yun|İt|Rum|Ar|Fa)(?:[.\-<>]+[A-Za-zİı]*)*\.?)\)+\s*(?:\[[^\[\]]{0,8}\]|\[[\s\u0600-\u06ff]*)?\s*")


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
    # Aynı satırda ya da satır kaymasıyla açıklamaya karışmış sonraki madde: "gelecek. âtîdeki (A.-T.) [ ] ilerideki"
    ayrik = []
    for b, k, a, t in maddeler:
        parcalar = KANAR_ICINDE.split(t)
        ayrik.append([b, k, a, parcalar[0]])
        for j in range(1, len(parcalar) - 2, 3):
            yb, yk, yt = parcalar[j].strip(), parcalar[j + 1], parcalar[j + 2]
            if baslik_gecerli(yb) and ascii_(yb)[:1] == ascii_(b)[:1]:
                ayrik.append([yb, yk, "", yt])
            # başlık okunamazsa parça atılır: önceki maddenin tanımına eklenmez
    out, gorulen = [], set()
    for b, k, a, t in ayrik:
        t = re.sub(r"^\s*[\[\]]+\s*", "", t)  # "[ testi": Arap harfli yazılışın boş kalmış ayracı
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
    if "--uzerine-yaz" not in arg:
        korunan = [ad for secenek, ad in (("--lugat", "lugat_devellioglu.json"), ("--kanar", "kanar.json"))
                   if secenek in arg and (DERLEME / ad).exists()]
        if korunan:
            sys.exit(f"{', '.join(korunan)} elle düzeltilmiş hâlde duruyor; üzerine yazılırsa düzeltmeler silinir. "
                     "Yine de yeniden üretmek için --uzerine-yaz ekleyin.")
    if "--lugat" in arg:
        yol = arg[arg.index("--lugat") + 1]
        liste, red = lugat_oku(yol)
        print(f"Devellioğlu listesi: elenen {red}")
        basliklar = json.loads((DERLEME / "devellioglu_basliklar.json").read_text(encoding="utf-8"))
        kurtulan = basliklari_kurtar(yol, [m["baslik"] for m in basliklar], {_anahtar(m["baslik"]) for m in liste})
        print(f"  başlık listesinden anlamı kurtarılan: {len(kurtulan)}")
        liste += kurtulan
        yaz("lugat_devellioglu.json", liste)
    if "--kanar" in arg:
        yaz("kanar.json", kanar_oku(arg[arg.index("--kanar") + 1]))
    if "--lugat" not in arg and "--kanar" not in arg:
        print(__doc__)


if __name__ == "__main__":
    main()
