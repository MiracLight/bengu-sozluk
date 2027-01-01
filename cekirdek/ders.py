"""Bengü — ders araçları: metinden sözlükçe, çalışma kâğıdı (yanıt anahtarıyla) ve Word (.docx) çıktısı.

Kâğıttaki her soru öğretmenin onayladığı kelime listesinden üretilir; anlamlar listede yazdığı gibidir. Boşluk doldurma dizeleri
önce öğretmenin verdiği metinden, orada yoksa edebî metin derleminden gelir ve künyesiyle yazılır. Aynı tohum aynı kâğıdı verir.
"""
import html
import io
import random
import re
import zipfile

from . import bellek, calisma, dizin, okul
from .cozumleme import cozumle
from .kesif import _KELIME
from .normal import arap_mi, ascii_, normal

EN_COK_KELIME = 60  # kâğıda giren kelime
METIN_SINIR = 6000  # harf
JETON_SINIR = 700  # çözümlenen kelime
_BOS = set("bir ile icin gibi olan veya sey kimse mecaz kisi olmak etmek cok daha kadar eski".split())
HARFLER = "abcçdefgğhıijklmnoöprsştuüvyz"
BOLUMLER = {
    "eslestirme": ("Eşleştirme", "Kelimeleri anlamlarıyla eşleştirin; anlamın harfini kelimenin başındaki boşluğa yazın."),
    "test": ("Çoktan seçmeli", "Verilen kelimenin anlamını işaretleyin."),
    "bosluk": ("Boşluk doldurma", "Dizelerdeki boşlukları kutudaki kelimelerle doldurun. Kelimeler ek almış olabilir."),
    "yazilis": ("Osmanlıca okuma", "Arap harfli yazılışı verilen kelimelerin okunuşunu yazın."),
    "cumle": ("Cümle kurma", "Kelimeleri anlamına uygun birer cümlede kullanın."),
}


# ---------- Metinden sözlükçe ----------
def _zorluk(db, basliklar):
    """Bugünkü okurun bilmeyebileceği kelimeler: Osmanlıca lügatlerde geçen, Türkçe kökenli olmayan, günlük dilde az işlenmiş olanlar."""
    out = set()
    for b in basliklar:
        n = normal(b)
        r = db.execute("""SELECT max(k.kaynak_id IN ('kanar','devellioglu-tanim','bengu-ozgun')), max(k.dil='tr'), max(k.dil IN ('ota','otk')), max(k.koken='T'), max(k.koken IN ('Ar','Fa')),
                                 max(EXISTS(SELECT 1 FROM anlam a WHERE a.kayit_id=k.id AND a.etiket LIKE '%eskimiş%'))
                          FROM kayit k WHERE k.norm=? AND k.tur!='özel ad'""", (n,)).fetchone()
        lugat, bugun, eski, turkce, alinti, eskimis = (bool(x) for x in r)
        cekim = db.execute("SELECT count(*) FROM (SELECT 1 FROM cekim WHERE lemma=? LIMIT 12)", (b,)).fetchone()[0]
        if eskimis or eski and not bugun or (lugat and cekim < 12 or alinti and cekim < 3) and not turkce:
            out.add(b)
    return out


def _anlam(s):
    """Sözlükçeye yazılacak kısa karşılık: "mum kelimesinin eş anlamlısı." → "mum"."""
    s = (s or "").strip()
    m = re.match(r"(.+?) (?:kelimesinin|sözcüğünün|sözünün) (?:eş ?anlamlısı|eş anlamlısı)\W*$", s)
    s = m.group(1) if m else re.sub(r"\s*\((?:bkz|bk)\.?[^)]*\)", "", s)
    # Lügat maddesinin içindeki alt madde: "ağlayan göz. çeşm-i horoz: horoz gözü" → "ağlayan göz"
    return re.split(r"\.\s+[^\s:;.]+-[^\s:;.]+[^:;.]{0,30}:", s)[0].rstrip(". ")


def sozlukce(db, metin):
    """Metindeki kelimeler, ilk geçiş sırasıyla ve tekrarsız: {kelimeler: [{baslik, yazilan, anlam, diger, osmanli, sec}], bulunamayan, kirpildi}"""
    metin = (metin or "")[:METIN_SINIR]
    r = cozumle(db, metin, JETON_SINIR)
    out, gorulen, yok = [], set(), []
    for k in r["kelimeler"]:
        if k.get("ek"):
            continue
        if not k["bulundu"] or not k.get("anlam"):
            if normal(k["yazilan"]) not in {normal(y) for y in yok}:
                yok.append(k["yazilan"])
            continue
        if k.get("yol") == "eski biçim":  # "kamu: Eski Anadolu Türkçesi biçimi: hep, bütün (…)": başlık metindeki kelimedir
            k = {**k, "bicim": normal(k["yazilan"]), "anlam": k["anlam"].split(" biçimi: ", 1)[-1]}
        a = normal(k["bicim"])
        if a in gorulen or len(a) < 2 or a in bellek.DURAK:
            continue
        gorulen.add(a)
        out.append({"baslik": k["bicim"], "yazilan": k["yazilan"], "anlam": _anlam(k["anlam"]), "diger": [_anlam(x) for x in k.get("diger") or []][:6],
                    "osmanli": k.get("osmanli"), "kalip": bool(k.get("kalip")), "eski": k.get("yol") in ("eski biçim", "eski yazım")})
    zor = _zorluk(db, [k["baslik"] for k in out])
    for k in out:
        k["sec"] = k.pop("kalip") or k.pop("eski") or k["baslik"] in zor
        k.pop("eski", None)
    jeton = len(_KELIME.findall(metin))
    return {"kelimeler": out, "bulunamayan": yok[:60], "jeton": jeton, "kirpildi": jeton > JETON_SINIR}


# ---------- Çalışma kâğıdı ----------
def _temiz(istek):
    """İstekten gelen listeyi sınırlar ve biçimini güvene alır."""
    out, gorulen = [], set()
    for k in istek.get("kelimeler") or []:
        if not isinstance(k, dict):
            continue
        b, a = str(k.get("baslik") or "").strip()[:80], str(k.get("anlam") or "").strip()[:300]
        o = str(k.get("osmanli") or "").strip()[:80]
        if b and normal(b) not in gorulen:
            gorulen.add(normal(b))
            out.append({"baslik": b, "anlam": a, "osmanli": o if arap_mi(o) else ""})
    return out[:EN_COK_KELIME]


def _boslukla(dize, bas, son):
    return dize[:bas] + "…………………" + dize[son:]


def _metinden(kelime, metin):
    """Öğretmenin metninde kelimenin geçtiği dize: (dize, başı, sonu)"""
    aranan = [normal(x) for x in (kelime["yazilan"] or kelime["baslik"]).split()]
    for dize in map(str.strip, metin.splitlines()):
        m = list(_KELIME.finditer(dize))
        for i in range(len(m) - len(aranan) + 1):
            if [normal(x.group(0)) for x in m[i:i + len(aranan)]] == aranan:
                return dize, m[i].start(), m[i + len(aranan) - 1].end()
    return None


# Rakamlı ve bölünmüş satırlar, metne karışmış yayın notları, incitici sözler çalışma kâğıdına alınmaz
_DERSTE_OLMAZ = re.compile(r"(?i)\d|-(?:\s|$)|\bkanunun\b|\bbu eser\b|https?:|www\.|\bkahpe|\bkâfir|\bkaltak|\bfahişe")


def _derlemden(db, kelime, rng):
    """Kelimenin geçtiği, kısa ve yazarı bilinen bir dize ile eşi. Seçim tohuma bağlıdır."""
    d = bellek.derlem(db)
    uygun = [g for g in dizin._gecisler(db, kelime, False)[0] if 18 <= len(g["metin"]) <= 90 and (d.yazar.get(g["yazar_id"]) or {}).get("ad")
             and sum(1 for k in g["norm"] if k == g["norm"][g["i"]]) == 1 and not _DERSTE_OLMAZ.search(g["metin"]) and not okul.kaba_mi(g["metin"])]
    if not uygun:
        return None
    # Derste okunabilsin: önce eşi olan (beyit), Batı Türkçesiyle yazılmış dizeler
    uygun = [g for g in uygun if d.satir_es[g["sid"]] and (d.yazar[g["yazar_id"]]["yy"] or 20) >= 13] or uygun
    g = rng.choice(uygun)
    es = d.satir_es[g["sid"]]
    esi = db.execute("SELECT metin FROM satir WHERE id=?", (es,)).fetchone() if es else None
    bos, yanit = _boslukla(g["metin"], g["bas"], g["son"]), g["metin"][g["bas"]:g["son"]]
    dizeler = [bos] if not esi or len(esi[0]) > 110 or _DERSTE_OLMAZ.search(esi[0]) or okul.kaba_mi(esi[0]) else [bos, esi[0]] if es > g["sid"] else [esi[0], bos]
    eser = bellek.metin_adi(*db.execute("SELECT sayfa, eser FROM metin WHERE id=?", (g["metin_id"],)).fetchone())
    return {"dizeler": dizeler, "yanit": yanit, "kunye": f"{d.yazar[g['yazar_id']]['ad']}, {eser}"}


def _iz(k):
    return {p for p in re.findall(r"\w{3,}", ascii_(k["baslik"] + " " + k["anlam"])) if p not in _BOS}


def _secenekler(k, liste, rng):
    """Üç yanlış anlam: doğru yanıtla ortak kelimesi olmayan (dermân: ilaç ↔ deva: çare, derman), uzunluğu yakın olanlardan;
    listede yetmezse bilinen kelimelerden tamamlanır."""
    out, iz = [], _iz(k)
    for havuz in (liste, calisma._baslangic()):
        aday = [x for x in rng.sample(havuz, len(havuz)) if x["anlam"] and not iz & _iz(x)]
        for x in sorted(aday, key=lambda x: abs(len(x["anlam"]) - len(k["anlam"])) // 12):
            if len(out) < 3 and x["anlam"] not in out:
                out.append(x["anlam"])
    return out


def _parcala(l, n):
    """Listeyi en çok n ögelik, birbirine yakın büyüklükte parçalara böler."""
    adet = max(1, -(-len(l) // n))
    boy, artan = divmod(len(l), adet)
    out, i = [], 0
    for p in range(adet):
        son = i + boy + (p < artan)
        out.append(l[i:son])
        i = son
    return out


def kagit(db, istek):
    """{baslik, ogrenci, metin, bolumler: [{tur, baslik, yonerge, …}], anahtar: [{baslik, satirlar}], uyarilar}"""
    kelimeler, metin = _temiz(istek), str(istek.get("metin") or "")[:METIN_SINIR].strip()
    yazilan = {normal(str(k.get("baslik") or "")): str(k.get("yazilan") or "") for k in istek.get("kelimeler") or [] if isinstance(k, dict)}
    rng = random.Random(str(istek.get("tohum") or 1))
    secilen = [b for b in BOLUMLER if b in (istek.get("bolumler") or [])]
    anlamli = [k for k in kelimeler if k["anlam"]]
    bolumler, anahtar, uyarilar = [], [], []

    def ekle(tur, satirlar, **alan):
        baslik, yonerge = BOLUMLER[tur]
        bolumler.append({"tur": tur, "baslik": baslik, "yonerge": yonerge, **alan})
        anahtar.append({"baslik": baslik, "satirlar": satirlar})
    for tur in secilen:
        ad = BOLUMLER[tur][0]
        if tur == "eslestirme":
            if len(anlamli) < 3:
                uyarilar.append(f"“{ad}” için anlamı yazılı en az üç kelime gerekir.")
                continue
            gruplar, yanit, no = [], [], 0
            for g in _parcala(rng.sample(anlamli, len(anlamli)), 10):
                sag = rng.sample(g, len(g))
                gruplar.append({"sol": [{"no": no + i + 1, "kelime": k["baslik"]} for i, k in enumerate(g)],
                                "sag": [{"harf": HARFLER[i], "anlam": k["anlam"]} for i, k in enumerate(sag)]})
                yanit += [f"{no + i + 1}-{HARFLER[sag.index(k)]}" for i, k in enumerate(g)]
                no += len(g)
            ekle(tur, ["   ".join(yanit)], gruplar=gruplar)
        elif tur == "test":
            if not anlamli:
                uyarilar.append(f"“{ad}” için anlamı yazılı kelime gerekir.")
                continue
            sorular, yanit = [], []
            for i, k in enumerate(rng.sample(anlamli, len(anlamli))):
                secenek = [k["anlam"]] + _secenekler(k, anlamli, rng)
                rng.shuffle(secenek)
                sorular.append({"no": i + 1, "kelime": k["baslik"], "secenekler": [{"harf": "ABCD"[j], "anlam": s} for j, s in enumerate(secenek)]})
                yanit.append(f"{i + 1}-{'ABCD'[secenek.index(k['anlam'])]}")
            ekle(tur, ["   ".join(yanit)], sorular=sorular)
        elif tur == "bosluk":
            sorular, yok = [], []
            for k in rng.sample(kelimeler, len(kelimeler)):
                m = _metinden({**k, "yazilan": yazilan.get(normal(k["baslik"]))}, metin)
                kendi = {"dizeler": [_boslukla(*m)], "yanit": m[0][m[1]:m[2]], "kunye": ""} if m and len(m[0]) <= 200 else None
                # Metin kâğıdın başında duruyorsa yanıt oradan okunurdu: önce derleme bakılır
                s = (_derlemden(db, k["baslik"], rng) or kendi) if istek.get("metin_yaz") else (kendi or _derlemden(db, k["baslik"], rng))
                sorular.append({"no": len(sorular) + 1, "kelime": k["baslik"], **s}) if s else yok.append(k["baslik"])
            if yok:
                uyarilar.append(f"“{ad}” bölümüne uygun dize bulunamayan kelimeler: {', '.join(yok)}.")
            if sorular:
                ekle(tur, [f"{s['no']}. {s['yanit']}" for s in sorular], sorular=[{k: v for k, v in s.items() if k not in ("yanit", "kelime")} for s in sorular],
                     kutu=sorted((s["kelime"] for s in sorular), key=normal))
        elif tur == "yazilis":
            l = [k for k in kelimeler if k["osmanli"]]
            if not l:
                uyarilar.append(f"“{ad}” için Arap harfli yazılışı bilinen kelime yok.")
                continue
            l = rng.sample(l, len(l))
            ekle(tur, [f"{i + 1}. {k['baslik']}" for i, k in enumerate(l)], sorular=[{"no": i + 1, "osmanli": k["osmanli"]} for i, k in enumerate(l)])
        elif kelimeler:
            bolumler.append({"tur": tur, "baslik": ad, "yonerge": BOLUMLER[tur][1], "sorular": [{"no": i + 1, "kelime": k["baslik"]} for i, k in enumerate(kelimeler)]})
    return {"baslik": str(istek.get("baslik") or "").strip()[:120] or "Çalışma Kâğıdı", "metin": metin if istek.get("metin_yaz") else "",
            "sozlukce": kelimeler if istek.get("sozlukce") else [], "bolumler": bolumler, "anahtar": anahtar if istek.get("anahtar", True) else [], "uyarilar": uyarilar}


# ---------- Word (.docx) ----------
_WORD = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _kacis(s):
    # XML 1.0'da yeri olmayan denetim karakterleri belgeyi bozar
    return html.escape(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", str(s)), quote=False)


def _yazi(s, kalin=False, italik=False, boy=None):
    """Metin parçası; Arap harfli parçalar sağdan sola ve daha büyük yazılır."""
    out = []
    for p in re.split(r"([\u0600-\u06ff\ufb50-\ufdff\ufe70-\ufeff\u200c]+(?:\s+[\u0600-\u06ff\ufb50-\ufdff\ufe70-\ufeff\u200c]+)*)", s):
        if not p:
            continue
        arap = arap_mi(p)
        ozellik = ("<w:b/><w:bCs/>" if kalin else "") + ("<w:i/>" if italik and not arap else "") + \
            (f'<w:sz w:val="{boy}"/>' if boy and not arap else "") + (f'<w:szCs w:val="{max(boy or 0, 34)}"/><w:rtl/>' if arap else "")
        out.append(f"<w:r>{f'<w:rPr>{ozellik}</w:rPr>' if ozellik else ''}<w:t xml:space=\"preserve\">{_kacis(p)}</w:t></w:r>")
    return "".join(out)


def _par(ic, stil="", once=0, sonra=80, girinti=0, yeni_sayfa=False, bagli=False, hiza=""):
    return ("<w:p><w:pPr>" + (f'<w:pStyle w:val="{stil}"/>' if stil else "") + ("<w:keepNext/>" if bagli else "") + ("<w:pageBreakBefore/>" if yeni_sayfa else "")
            + f'<w:spacing w:before="{once}" w:after="{sonra}"/>' + (f'<w:ind w:left="{girinti}"/>' if girinti else "") + (f'<w:jc w:val="{hiza}"/>' if hiza else "")
            + f"</w:pPr>{ic}</w:p>")


def _tablo(satirlar, enler, cizgi=True):
    kenar = "".join(f'<w:{k} w:val="single" w:sz="4" w:space="0" w:color="999999"/>' for k in ("top", "left", "bottom", "right", "insideH", "insideV")) if cizgi else ""
    return ('<w:tbl><w:tblPr><w:tblW w:w="' + str(sum(enler)) + '" w:type="dxa"/>' + (f"<w:tblBorders>{kenar}</w:tblBorders>" if cizgi else "")
            + '<w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="90" w:type="dxa"/><w:right w:w="90" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>'
            + "".join(f'<w:gridCol w:w="{e}"/>' for e in enler) + "</w:tblGrid>"
            + "".join('<w:tr><w:trPr><w:cantSplit/></w:trPr>' + "".join(f'<w:tc><w:tcPr><w:tcW w:w="{e}" w:type="dxa"/></w:tcPr>{_par(h, sonra=40, once=40)}</w:tc>'
                                                                        for h, e in zip(s, enler)) + "</w:tr>" for s in satirlar)
            + "</w:tbl>" + _par("", sonra=60))


def docx(k):
    """kagit() sonucunu A4 Word belgesine çevirir (yalnız standart kitaplıkla)."""
    en = 9638  # A4, 2 cm kenar boşluğu (twip)
    g = [_par(_yazi(k["baslik"]), "Baslik", sonra=120),
         _par(_yazi("Adı Soyadı: …………………………………………   Sınıfı / No: …………   Tarih: … / … / ……"), sonra=200)]
    if k["metin"]:
        g += [_par(_yazi(d), "Metin", sonra=0 if d.strip() else 80) for d in k["metin"].splitlines()] + [_par("", sonra=60)]
    if k["sozlukce"]:
        g += [_par(_yazi("Sözlükçe"), "Bolum", bagli=True)]
        yaz = any(x["osmanli"] for x in k["sozlukce"])
        g.append(_tablo([[_yazi(x["baslik"], kalin=True)] + ([_yazi(x["osmanli"])] if yaz else []) + [_yazi(x["anlam"])] for x in k["sozlukce"]],
                        [2300, 1700, en - 4000] if yaz else [2600, en - 2600]))
    for i, b in enumerate(k["bolumler"]):
        g += [_par(_yazi(f"{'ABCDEFGH'[i]}. {b['baslik']}"), "Bolum", bagli=True), _par(_yazi(b["yonerge"], italik=True), sonra=120, bagli=True)]
        if b["tur"] == "eslestirme":
            for gr in b["gruplar"]:
                g.append(_tablo([[_yazi(f"(……) {s['no']}. ") + _yazi(s["kelime"], kalin=True), _yazi(f"{a['harf']}) {a['anlam']}")]
                                 for s, a in zip(gr["sol"], gr["sag"])], [3200, en - 3200], cizgi=False))
        elif b["tur"] == "test":
            for s in b["sorular"]:
                g.append(_par(_yazi(f"{s['no']}. ") + _yazi(s["kelime"], kalin=True), sonra=20, once=80, bagli=True))
                g += [_par(_yazi(f"{x['harf']}) {x['anlam']}"), sonra=0 if j < 3 else 80, girinti=400, bagli=j < 3) for j, x in enumerate(s["secenekler"])]
        elif b["tur"] == "bosluk":
            g.append(_tablo([[_yazi("     ".join(b["kutu"]), kalin=True)]], [en]))
            for s in b["sorular"]:
                for j, dize in enumerate(s["dizeler"]):
                    g.append(_par(_yazi((f"{s['no']}. " if not j else "") + dize), sonra=0 if j < len(s["dizeler"]) - 1 or s["kunye"] else 100, girinti=400 if j else 0, bagli=True))
                if s["kunye"]:
                    g.append(_par(_yazi(s["kunye"], italik=True, boy=18), sonra=120, girinti=400))
        elif b["tur"] == "yazilis":
            for s in _parcala(b["sorular"], 2):
                g.append(_tablo([[x for q in s for x in (_yazi(f"{q['no']}. {q['osmanli']}"), _yazi("………………………"))] + ([""] * 2 if len(s) < 2 else [])],
                                [2200, 2619, 2200, 2619], cizgi=False))
        else:
            for s in b["sorular"]:
                g += [_par(_yazi(f"{s['no']}. ") + _yazi(s["kelime"], kalin=True), sonra=40, bagli=True), _par(_yazi("…" * 48), sonra=140, girinti=400)]
    if k["anahtar"]:
        g.append(_par(_yazi(f"Yanıt anahtarı: {k['baslik']}"), "Baslik", yeni_sayfa=True))
        for a in k["anahtar"]:
            g += [_par(_yazi(a["baslik"]), "Bolum", bagli=True)] + [_par(_yazi(s), sonra=30) for s in a["satirlar"]]
    g.append(_par(_yazi("Bengü: Türkçenin Ebedî Sözlüğü ile hazırlanmıştır.", italik=True, boy=16), once=240, hiza="right"))
    govde = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="{_WORD}"><w:body>{"".join(g)}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
             '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="567" w:footer="567" w:gutter="0"/></w:sectPr></w:body></w:document>')

    def stil(kimlik, ad, par, yazi):
        return f'<w:style w:type="paragraph" w:styleId="{kimlik}"><w:name w:val="{ad}"/><w:basedOn w:val="Normal"/><w:pPr>{par}</w:pPr><w:rPr>{yazi}</w:rPr></w:style>'
    stiller = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles xmlns:w="{_WORD}"><w:docDefaults><w:rPrDefault><w:rPr>'
               '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="Times New Roman" w:cs="Times New Roman"/><w:sz w:val="23"/><w:szCs w:val="30"/>'
               '<w:lang w:val="tr-TR" w:bidi="ar-SA"/></w:rPr></w:rPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
               + stil("Baslik", "Title", '<w:jc w:val="center"/>', '<w:b/><w:sz w:val="32"/>')
               + stil("Bolum", "heading 1", '<w:spacing w:before="200" w:after="60"/><w:outlineLvl w:val="0"/>', '<w:b/><w:sz w:val="26"/>')
               + stil("Metin", "Metin", '<w:ind w:left="567" w:right="567"/>', '<w:i/>') + "</w:styles>")
    kap = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    tur = "application/vnd.openxmlformats-officedocument.wordprocessingml"
    bag = "http://schemas.openxmlformats.org"
    dosyalar = {
        "[Content_Types].xml": f'{kap}<Types xmlns="{bag}/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                               f'<Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="{tur}.document.main+xml"/>'
                               f'<Override PartName="/word/styles.xml" ContentType="{tur}.styles+xml"/></Types>',
        "_rels/.rels": f'{kap}<Relationships xmlns="{bag}/package/2006/relationships"><Relationship Id="rId1" Type="{bag}/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
        "word/document.xml": govde, "word/styles.xml": stiller,
        "word/_rels/document.xml.rels": f'{kap}<Relationships xmlns="{bag}/package/2006/relationships"><Relationship Id="rId1" Type="{bag}/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>',
    }
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:
        for ad, ic in dosyalar.items():
            z.writestr(ad, ic)
    return tampon.getvalue()
