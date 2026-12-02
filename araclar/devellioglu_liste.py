"""Bengü — Ferit Devellioğlu'nun Osmanlıca-Türkçe Ansiklopedik Lûgat'ından YALNIZ madde başı listesi.

Telif nedeniyle sözlüğün tanımları alınmaz. Bu betik, taranmış metinden çıkarılmış madde başlarını (kelime,
köken ve sözcük türü etiketi) tarama hatalarından ayıklayıp veri/derleme/devellioglu_basliklar.json dosyasına yazar.
Bengü bu kelimeleri "Devellioğlu'nun lügatinde geçer" notuyla, anlamı açık kaynaklarda bulunana kadar anlamsız gösterir.

Kullanım:  python araclar/devellioglu_liste.py <ham_basliklar.json>
  ham_basliklar.json: {"kelime": {"koken": "Arapça"|..., "tur": "i"|"b. s"|"tamlama"|...}, ...}  (taramadaki sırayla)
           python araclar/devellioglu_liste.py --lugat <liste.txt>
  liste.txt: her satırı "madde başı --- açıklama" olan lügat listesi. Yalnız "---" öncesi (madde başı) okunur; açıklama
  hiçbir yere yazılmaz. Yeni başlıklar var olan listeye eklenir.
"""
import json
import re
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.stdout.reconfigure(encoding="utf-8")

from cekirdek.normal import ascii_  # noqa: E402

KOKEN = {"Arapça": "Ar", "Farsça": "Fa", "Türkçe": "T", "Fransızca": "Bt", "İtalyanca": "Bt", "Yunanca": "Bt", "Rumca": "Bt",
         "Latince": "Bt", "İngilizce": "Bt", "Almanca": "Bt", "İspanyolca": "Bt", "Macarca": "Bt", "Rusça": "Bt"}
TUR = {"i": "isim", "i. c": "isim (çoğul)", "s": "sıfat", "s. c": "sıfat (çoğul)", "zf": "zarf", "b. i": "birleşik isim",
       "b. s": "birleşik sıfat", "b. zf": "birleşik zarf", "s. ve i": "sıfat ve isim", "b. s. ve i": "birleşik sıfat ve isim",
       "h. i": "özel ad", "e": "edat", "c": "çoğul"}
HARF = re.compile(r"^[a-zâîûêôçğışöü']+$")
YASAK = re.compile(r"ii|ıı|uu|üü|öö|oo|[^aeıioöuüâîûêô'\-]{4,}|^[^aeıioöuüâîûêô']{3}|'{2}|^'|'$")


def tur_adi(ham):
    t = re.sub(r"^(?:[af]\s*\.\s*)+", "", ham.replace(" .", ".")).strip(" .-")
    return TUR.get(t)


def gecerli(baslik):
    parcalar = re.split(r"[-\s]+", baslik)
    if not parcalar or any(not p or not HARF.match(p) or YASAK.search(p) for p in parcalar):
        return False
    if any(len(p) == 1 and p not in ("ı", "i", "u", "ü", "e", "a") for p in parcalar):
        return False
    return len(baslik.replace("-", "").replace(" ", "")) >= 2


def sirada(anahtarlar, i, pencere=12):
    """Sözlük alfabetik sıralıdır: ilk harfleri tarama hatasıyla bozulan başlık komşularıyla sıra dışı kalır."""
    k = anahtarlar[i]
    once = sorted(anahtarlar[max(0, i - pencere):i])
    sonra = sorted(anahtarlar[i + 1:i + 1 + pencere])
    if len(once) >= 4 and k < once[len(once) // 4]:
        return False
    if len(sonra) >= 4 and k > sonra[-(len(sonra) // 4) - 1]:
        return False
    return True


def lugat_ekle(yol):
    hedef = KOK / "veri" / "derleme" / "devellioglu_basliklar.json"
    mevcut = json.loads(hedef.read_text(encoding="utf-8"))
    anahtar_f = lambda w: re.sub(r"[^a-z]", "", ascii_(w))
    var = {anahtar_f(m["baslik"]) for m in mevcut}
    kelimeler = []
    for satir in Path(yol).read_text(encoding="utf-8").splitlines():
        if " --- " in satir:
            kelimeler.append(re.sub(r"\s+", " ", satir.split(" --- ", 1)[0].strip().replace("’", "'")))
    sira = [anahtar_f(w)[:2] for w in kelimeler]
    yeni, red = [], {"harf": 0, "sıra": 0, "var": 0}
    for i, b in enumerate(kelimeler):
        if not gecerli(b):
            red["harf"] += 1
            continue
        if not sirada(sira, i):
            red["sıra"] += 1
            continue
        k = anahtar_f(b)
        if k in var:
            red["var"] += 1
            continue
        var.add(k)
        tamlama = " " in b or re.search(r"-[ıiuüy]{1,2}-|-[ıiuü] ", b)
        yeni.append({"baslik": b, "tur": "tamlama" if tamlama else "kelime", "koken": None, "soz_turu": None})
    hedef.write_text(json.dumps(mevcut + yeni, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(kelimeler)} satır → {len(yeni)} yeni başlık eklendi "
          f"({sum(o['tur'] == 'kelime' for o in yeni)} kelime, {sum(o['tur'] == 'tamlama' for o in yeni)} tamlama); "
          f"elenen/var olan: {red}; toplam {len(mevcut) + len(yeni)}")


def main():
    if sys.argv[1] == "--lugat":
        return lugat_ekle(sys.argv[2])
    ham = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    kelimeler = list(ham)
    anahtar = [re.sub(r"[^a-z]", "", ascii_(w))[:2] for w in kelimeler]
    out, red = [], {"harf": 0, "sıra": 0}
    for i, w in enumerate(kelimeler):
        b = re.sub(r"\s+", " ", w.strip().replace("’", "'"))
        if not gecerli(b):
            red["harf"] += 1
            continue
        if not sirada(anahtar, i):
            red["sıra"] += 1
            continue
        v = ham[w]
        tamlama = v["tur"] == "tamlama" or " " in b or re.search(r"-[ıiuüy]{1,2}-|-[ıiuü] ", b)
        out.append({"baslik": b, "tur": "tamlama" if tamlama else "kelime",
                    "koken": KOKEN.get(v.get("koken")), "soz_turu": None if tamlama else tur_adi(v["tur"])})
    hedef = KOK / "veri" / "derleme" / "devellioglu_basliklar.json"
    hedef.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(kelimeler)} ham başlık → {len(out)} temiz ({sum(o['tur'] == 'kelime' for o in out)} kelime, "
          f"{sum(o['tur'] == 'tamlama' for o in out)} tamlama); elenen: {red}")


if __name__ == "__main__":
    main()
