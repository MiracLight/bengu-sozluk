"""Bengü — Türkçe Vikisözlük'te olup kaikki.org çıkarımında tanımı kaybolan maddeler.

Çıkarım, "# {{t|elementler|dil=tr}} Atom numarası 7 …" gibi şablonla başlayan ya da numarasız yazılmış tanımları atlıyor;
pazartesi, azot, su aygırı, göze girmek gibi temel maddeler bu yüzden sözlüğe girmiyordu. Bu araç o sayfaları ham dökümden
yeniden okur:
  maddeler       tanımı kurtarılan sayfalar  → aktar.py yeni kayıt olarak ekler
  yazim          "Doğru yazım: [[…]]" sayfaları (eksoz → egzoz) → aramada doğru maddeye götürür, madde sayılmaz

Kullanım:  python araclar/vikisozluk_ek.py <trwiktionary-latest-pages-articles.xml.bz2>
Girdi:     veri/ham/trwiktionary/trwiktionary.jsonl.gz (araclar/indir.py)
Çıktı:     veri/derleme/vikisozluk_ek.json
"""
import gzip
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "araclar"))
from cekirdek.normal import metin_onar, normal  # noqa: E402
from vikimetin import dokum_ac, duz_metin  # noqa: E402

CIKARIM = KOK / "veri" / "ham" / "trwiktionary" / "trwiktionary.jsonl.gz"
HEDEF = KOK / "veri" / "derleme" / "vikisozluk_ek.json"
TURLER = {"Ad": "Ad", "Özel ad": "Özel ad", "Eylem": "Eylem", "Ön ad": "Ön ad", "Belirteç": "Belirteç", "Deyim": "Deyim",
          "Atasözü": "Atasözü", "Zamir": "Adıl", "Adıl": "Adıl", "Ünlem": "Ünlem", "Bağlaç": "Bağlaç", "İlgeç": "İlgeç", "Sayı": "Sayı"}
_ETIKET = re.compile(r"^\{\{\s*(?:t|terim|e|etiket)\s*\|([^{}]*)\}\}")
_BASLIK = re.compile(r"^(={2,6})\s*(.+?)\s*\1\s*$")
_DOGRU = re.compile(r"Doğru yazım\w*\s*:?\s*'*\s*#?\s*\[\[([^\]|]+)")


def tanimsiz_sayfalar():
    out = set()
    with gzip.open(CIKARIM, "rt", encoding="utf-8") as f:
        for satir in f:
            if '"lang_code": "tr"' not in satir:
                continue
            d = json.loads(satir)
            if d.get("lang_code") == "tr" and not any(s.get("glosses") for s in d.get("senses", [])):
                out.add(d["word"])
    return out


def _tanim(ham):
    """Tek tanım satırı → (etiket, metin). Baştaki {{t|…}} terim şablonu etikete çevrilir."""
    ham, etiketler = ham.strip(), []
    while m := _ETIKET.match(ham):
        etiketler += [p.strip() for p in m.group(1).split("|") if p.strip() and "=" not in p]
        ham = ham[m.end():].strip()
    metin = metin_onar(duz_metin(ham))
    metin = re.sub(r"^[\s:;,.–-]+|[\s:;,]+$", "", metin or "")
    if re.search(r"\bs\. ?\d|İstanbul: ", metin) and re.search(r"\d{4}", metin):
        metin = ""  # tanım değil, kaynakça künyesi
    return (", ".join(dict.fromkeys(etiketler)) or None), metin


def cozumle(metin):
    """Sayfanın Türkçe bölümü → ([(sözcük türü, [(etiket, tanım)])], doğru yazım ya da None)."""
    bolum, tur, gruplar, dogru = None, None, [], None
    for satir in metin.split("\n"):
        b = _BASLIK.match(satir.strip())
        if b:
            if len(b.group(1)) == 2:
                bolum = b.group(2)
                tur = None
            else:
                tur = TURLER.get(b.group(2).strip())
                if tur and bolum and bolum.startswith("Türkçe"):
                    gruplar.append((tur, [], []))
            continue
        if not (bolum or "").startswith("Türkçe") or not tur:
            continue
        d = _DOGRU.search(satir)
        if d:
            dogru = d.group(1).strip()
            continue
        s = satir.strip()
        if re.match(r"^#+\s*[^#*:\s]", s):
            gruplar[-1][1].append(_tanim(s.lstrip("# ")))
        elif s and s[0] not in "*#:;{|}!=<\"“'‘[-–" or re.match(r"^\[\[(?!Dosya|File|Resim|Kategori)", s) or re.match(r"^\{\{\s*(?:t|terim)\s*\|[^{}]*\}\}\s*\S", s):
            gruplar[-1][2].append(_tanim(s))  # numarasız yazılmış tanım
    sonuc = []
    for t, numarali, duz in gruplar:
        # Numarasız düz satırlarda yalnız ilk paragraf alınır: sonrakiler çoğunlukla örnek cümle ya da nottur
        secilen = [x for x in numarali if len(x[1]) >= 3] or [x for x in duz if 8 <= len(x[1]) <= 400][:1]
        if secilen:
            sonuc.append((t, secilen))
    return sonuc, dogru


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    aranan = tanimsiz_sayfalar()
    maddeler, yazim = [], {}
    for _, el in ET.iterparse(dokum_ac(sys.argv[1]), events=("end",)):
        if not el.tag.endswith("}page"):
            continue
        baslik = el.find("{*}title").text
        metin = el.find("{*}revision/{*}text").text or "" if baslik in aranan else ""
        el.clear()
        if not metin:
            continue
        gruplar, dogru = cozumle(metin)
        if dogru:
            if normal(dogru) != normal(baslik):
                yazim[baslik] = dogru
            continue
        for tur, anlamlar in gruplar:
            anlamlar = [(e, a) for e, a in anlamlar if normal(a) != normal(baslik)]  # tanım yerine başlık yinelenmiş
            if not anlamlar:
                continue
            maddeler.append({"baslik": baslik, "soz_turu": tur, "anlamlar": [[e, a] for e, a in anlamlar]})
    maddeler.sort(key=lambda m: (m["baslik"], m["soz_turu"]))
    with open(HEDEF, "w", encoding="utf-8", newline="\n") as f:  # satır başına bir madde: farklar okunabilir kalsın
        f.write('{"yazim": ' + json.dumps(dict(sorted(yazim.items())), ensure_ascii=False) + ',\n"maddeler": [\n')
        f.write(",\n".join(json.dumps(m, ensure_ascii=False) for m in maddeler) + "\n]}\n")
    print(f"{len(aranan)} tanımsız sayfa: {len(maddeler)} madde kurtarıldı, {len(yazim)} yanlış yazım yönlendirmesi")


if __name__ == "__main__":
    main()
