"""Bengü Android — pakete girecek dosyaları hazırlar (android/app/src/main/assets/bengu/).

  uygulama.zip  sunucu, çekirdek, arayüz, küçük veriler ve metin bölücünün parça listesi (telefonda klasöre açılır)
  sozluk.xz     bengu.db, sıkıştırılmış (ilk açılışta çözülür: ~100 MB → ~400 MB)
  model.onnx    anlam modeli (multilingual-e5-small, int8); paketin içinden okunur, kopyalanmaz
  vektor.bin    anlam dizini ve yazar vektörleri; paketin içinden belleğe eşlenir
  bilgi.json    sürüm, dosya özetleri ve vektor.bin'deki dizilerin yeri

Önce:      python araclar/indir.py && python araclar/aktar.py && python araclar/vektor.py e5-small
Kullanım:  python android/araclar/hazirla.py          (Python sürümü app/build.gradle.kts'tekiyle aynı olmalı: 3.13)
"""
import hashlib
import importlib.util
import json
import lzma
import os
import py_compile
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
CIKTI = KOK / "android" / "app" / "src" / "main" / "assets" / "bengu"
sys.path.insert(0, str(KOK))
sys.stdout.reconfigure(encoding="utf-8")

MODEL = "e5-small"
PAKET = ["sunucu.py", "surum.py", "bengu_baslat.py", *sorted(f"cekirdek/{p.name}" for p in (KOK / "cekirdek").glob("*.py")),
         *sorted(str(p.relative_to(KOK)).replace(os.sep, "/") for d in ("ui", "veri/redhouse") for p in (KOK / d).rglob("*") if p.is_file()),
         "veri/derleme/alistirma.json", "veri/derleme/ad_yazilis.json"]


def cihaz_dili(metin):
    """Arayüzdeki "bilgisayar" telefonda "cihaz", "tıklayın" "dokunun" olur (ekler aynı kalır: bilgisayarınızda → cihazınızda).
    Ayar adlarına (ortak_bilgisayar) ve "bilgisayarla bulundu" sözüne dokunulmaz."""
    metin = re.sub(r"(?<![_\w])([Bb])ilgisayar(?!la\b|_)", lambda m: ("C" if m[1] == "B" else "c") + "ihaz", metin)
    for a, b in (("tıklayarak", "dokunarak"), ("tıklayın", "dokunun"), ("düğmesine basın", "düğmesine dokunun")):
        metin = metin.replace(a, b)
    return metin


def uygulama_zip(hedef, parca):
    with zipfile.ZipFile(hedef, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z, tempfile.TemporaryDirectory() as g:
        def ekle(ad, veri):
            z.writestr(zipfile.ZipInfo(ad, (2020, 1, 1, 0, 0, 0)), veri, zipfile.ZIP_DEFLATED)  # sabit tarih: aynı girdi, aynı dosya
        for ad in PAKET:
            veri = (KOK / ad).read_bytes()
            if ad.endswith((".py", ".js", ".html")):
                veri = cihaz_dili(veri.decode("utf-8")).encode("utf-8")
            ekle(ad, veri)
            if ad.endswith(".py"):  # telefonda derleme beklenmesin
                kaynak = Path(g) / "k.py"
                kaynak.write_bytes(veri)
                pyc = py_compile.compile(str(kaynak), cfile=str(kaynak) + "c", dfile=ad, doraise=True,
                                         invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
                bas, _, son = ad.rpartition("/")
                ekle((bas + "/" if bas else "") + "__pycache__/" + Path(importlib.util.cache_from_source(son)).name, Path(pyc).read_bytes())
        ekle("veri/parca.db", parca.read_bytes())


def parca_db(hedef):
    """tokenizer.json'daki parça listesi → bengu_bolucu.py'nin sorguladığı küçük veritabanı."""
    m = json.loads((KOK / "modeller" / MODEL / "tokenizer.json").read_text(encoding="utf-8"))["model"]
    assert m["type"] == "Unigram" and m["unk_id"] == 3
    d = sqlite3.connect(hedef)
    d.execute("CREATE TABLE parca (parca TEXT PRIMARY KEY, id INTEGER, puan REAL) WITHOUT ROWID")
    ozel = {"<s>", "<pad>", "</s>", "<unk>", "<mask>"}
    d.executemany("INSERT OR IGNORE INTO parca VALUES (?, ?, ?)", sorted((p, i, s) for i, (p, s) in enumerate(m["vocab"]) if p not in ozel))
    d.execute("CREATE TABLE bilgi (en_uzun INTEGER, en_az REAL)")
    d.execute("INSERT INTO bilgi VALUES (?, ?)", (max(len(p) for p, _ in m["vocab"] if p not in ozel), min(s for _, s in m["vocab"])))
    d.commit()
    d.execute("VACUUM")
    d.close()


def vektor_bin(hedef):
    """Anlam dizini + önceden hesaplanmış yazar vektörleri. Diziler 16 KB sınırında başlar (belleğe eşleme)."""
    import numpy as np
    from cekirdek import anlam, arama, rehber
    anlam.sec(MODEL)
    d = np.load(KOK / "veri" / f"vektor-{MODEL}.npz")
    kimlik, yazar_v = rehber.yazar_vektorleri(arama.baglan())
    diziler, alanlar = {**{a: d[a] for a in d.files}, "yazar_v": yazar_v}, {}
    with open(hedef, "wb") as f:
        for ad, x in diziler.items():
            f.write(b"\0" * (-f.tell() % 16384))
            alanlar[ad] = [x.dtype.str, list(x.shape), f.tell()]
            f.write(np.ascontiguousarray(x).tobytes())
    return {"model": MODEL, "alanlar": alanlar, "yazarlar": kimlik}


def ozet(yol):
    h = hashlib.blake2b(digest_size=8)
    with open(yol, "rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


def sikistir(kaynak, hedef):
    if shutil.which("xz"):
        with open(hedef, "wb") as f:
            subprocess.run(["xz", "-6", "-T0", "-C", "crc64", "-c", str(kaynak)], stdout=f, check=True)
        return
    with open(kaynak, "rb") as k, lzma.open(hedef, "wb", preset=6) as f:
        shutil.copyfileobj(k, f, 1 << 20)


def main():
    import surum
    vt = KOK / "veri" / "bengu.db"
    CIKTI.mkdir(parents=True, exist_ok=True)
    vektor = vektor_bin(CIKTI / "vektor.bin")
    with tempfile.TemporaryDirectory() as g:
        parca_db(Path(g) / "parca.db")
        uygulama_zip(CIKTI / "uygulama.zip", Path(g) / "parca.db")
    shutil.copyfile(KOK / "modeller" / MODEL / "model_quantized.onnx", CIKTI / "model.onnx")
    vt_ozet, eski = ozet(vt), {}
    if (CIKTI / "bilgi.json").exists() and (CIKTI / "sozluk.xz").exists():
        eski = json.loads((CIKTI / "bilgi.json").read_text(encoding="utf-8"))
    if eski.get("sozluk") != vt_ozet:
        sikistir(vt, CIKTI / "sozluk.xz")
    bilgi = {"surum": surum.SURUM, "uygulama": ozet(CIKTI / "uygulama.zip"), "sozluk": vt_ozet, "sozluk_boy": vt.stat().st_size, "vektor": vektor}
    (CIKTI / "bilgi.json").write_text(json.dumps(bilgi, ensure_ascii=False), encoding="utf-8")
    for p in sorted(CIKTI.iterdir()):
        print(f"{p.name:14} {p.stat().st_size / 1e6:7.1f} MB")


if __name__ == "__main__":
    main()
