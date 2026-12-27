"""Bengü — İngilizce Vikisözlük'ün bütün dökümünden Türkçeyle ilgili ama bugüne dek alınmayan bilgiler.

  turkce    İngilizce maddelerin çeviri kutularındaki Türkçe karşılıklar: Türkçe maddesi olmayan kelime ve söz öbekleri
  osmanli   aynı kutulardaki Osmanlıca karşılıklar; Türkçe anlamı AYNI anlam satırındaki Türkçe çeviriden gelir
            (comrade: ota آیاقداش "ayakdaş" = tr "yoldaş, arkadaş") — çeviri ya da tahmin yapılmaz
  tarihi    Eski Uygurca, Karahanlıca (Eski Türkçe), Eski Anadolu Türkçesi ve Çağatayca maddeleri

Döküm 3 GB olduğundan derlemede indirilmez; sonuç veri/derleme/ingilizce_ceviri.json olarak depoda durur.
Kullanım:  python araclar/ingilizce_ceviri.py <raw-wiktextract-data.jsonl.gz ya da süzülmüş .jsonl> [ek .jsonl …]
Kaynak:    https://kaikki.org/dictionary/raw-wiktextract-data.jsonl.gz (CC BY-SA)
"""
import gzip
import json
import re
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
from cekirdek.normal import metin_onar, normal  # noqa: E402

HEDEF = KOK / "veri" / "derleme" / "ingilizce_ceviri.json"
ILGILI = re.compile(rb'"(?:lang_)?code": "(?:tr|ota|oui|xqa|trk-oat|chg)"')
TARIHI = {"oui": "Eski Uygurca", "xqa": "Karahanlıca", "trk-oat": "Eski Anadolu Türkçesi", "chg": "Çağatayca"}
ARAP = re.compile(r"[\u0600-\u06ff]")
LATIN = re.compile(r"^[A-Za-zÇĞİÖŞÜçğıöşüÂÎÛâîûÊêéèāīūēōäöḥḫḳṭṣẓżġñŋšžʿʾ' ’‐()-]+$")
SOZ_TURU = {"noun", "verb", "adj", "adv", "name", "phrase", "proverb", "intj", "pron", "num", "conj", "prep", "prep_phrase", "det"}
BOS_ANLAM = re.compile(r"translation|check|^\s*$", re.I)


def satirlar(yollar):
    for yol in yollar:
        with (gzip.open if yol.endswith(".gz") else open)(yol, "rb") as f:
            for satir in f:
                if ILGILI.search(satir):
                    yield json.loads(satir)


def _anlam(s):
    """Çeviri kutusunun İngilizce anlam başlığı; "Translations", "- translation entry" gibi boş başlıklar sayılmaz."""
    s = re.sub(r"\s*[-–—]\s*translation entry$", "", s or "")
    return "" if BOS_ANLAM.search(s) else metin_onar(s)


def _tekil(liste):
    return list(dict.fromkeys(liste))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    turkce, osmanli, tarihi = {}, {}, []
    for d in satirlar(sys.argv[1:]):
        kod, soz_turu = d.get("lang_code"), d.get("pos")
        if kod in TARIHI:
            m = tarihi_madde(d)
            if m and m not in tarihi:
                tarihi.append(m)
            continue
        if kod != "en" or soz_turu not in SOZ_TURU:
            continue
        kutu = {}  # anlam başlığı → {"tr": [...], "ota": [...]}
        for anlam_metni, t in [(None, t) for t in d.get("translations", [])] + \
                              [((s.get("glosses") or [""])[-1], t) for s in d.get("senses", []) for t in s.get("translations", [])]:
            dil = t.get("code") or t.get("lang_code")
            if dil in ("tr", "ota") and t.get("word"):
                kutu.setdefault(t.get("sense") or anlam_metni or "", {"tr": [], "ota": []})[dil].append(t)
        for baslik, k in kutu.items():
            en = _anlam(baslik)
            trler = _tekil(w for t in k["tr"] for w in [metin_onar(t["word"])]
                           if w and LATIN.match(w) and "(" not in w and len(w.split()) <= 5)
            for w in trler:
                e = turkce.setdefault(w, {"tur": soz_turu, "en": [], "es": []})
                tanim = d["word"] + (f" ({en})" if en else "")
                if tanim not in e["en"] and len(e["en"]) < 4:
                    e["en"].append(tanim)
                e["es"] += [x for x in trler if x != w and x not in e["es"]]
            for t in k["ota"]:
                yazi, okunus = t["word"].strip(), (t.get("roman") or "").split(",")[0].strip()
                if not ARAP.search(yazi) or not okunus or not LATIN.match(okunus):
                    continue
                e = osmanli.setdefault((okunus, yazi), {"tur": soz_turu, "tr": [], "en": []})
                if trler:
                    satir = ", ".join(trler[:4])
                    if satir not in e["tr"]:
                        e["tr"].append(satir)
                tanim = d["word"] + (f" ({en})" if en else "")
                if tanim not in e["en"] and len(e["en"]) < 4:
                    e["en"].append(tanim)
    with open(HEDEF, "w", encoding="utf-8", newline="\n") as f:
        yaz = lambda ogeler: ",\n".join(json.dumps(o, ensure_ascii=False) for o in ogeler)
        f.write('{"turkce": [\n' + yaz({"baslik": b, **e} for b, e in sorted(turkce.items())))
        f.write('\n],\n"osmanli": [\n' + yaz({"baslik": b, "osmanli": y, **e} for (b, y), e in sorted(osmanli.items())))
        f.write('\n],\n"tarihi": [\n' + yaz(sorted(tarihi, key=lambda m: (m["dil"], m["baslik"]))) + "\n]}\n")
    print(f"Türkçe çeviri: {len(turkce)}, Osmanlıca: {len(osmanli)}, tarihî: {len(tarihi)}")


def tarihi_madde(d):
    if d.get("pos") in ("romanization", "character", "symbol", "suffix", "prefix"):
        return None
    yazi = d["word"]
    okunus = [fm["form"] for fm in d.get("forms", []) if "romanization" in fm.get("tags", [])]
    # Uygur / Mani harfli maddelerde iki çevriyazı var: harf karşılığı (yrwq) ve okunuş (yaruk); ünlüsü olan okunuştur
    okunus = [o for o in okunus if LATIN.match(o) and re.search("[aeıioöuüäâāēīōū]", o)]
    if not okunus:
        return None
    anlamlar = [metin_onar("; ".join(s["glosses"])) for s in d.get("senses", [])
                if s.get("glosses") and not s.get("form_of") and not s.get("alt_of") and "form-of" not in s.get("tags", [])]
    anlamlar = [a for a in anlamlar if not re.match(r"alternative (?:spelling|form)", a)]
    if not anlamlar:
        return None
    if d["lang_code"] == "chg" and (d.get("pos") == "name" or not ARAP.search(yazi)):
        return None
    return {"baslik": okunus[-1], "dil": TARIHI[d["lang_code"]], "yazi": yazi, "soz_turu": d.get("pos"), "en": anlamlar[:6]}


if __name__ == "__main__":
    main()
