"""Bengü — derlenmiş uygulamanın denetimi: paketteki her çalıştırılabilir dosyanın nereden geldiğini kanıtlar.

Kullanım (Windows, derlemenin yapıldığı Python ile):  python araclar/paket_denetimi.py dist/Bengu

Her .exe / .dll / .pyd şunlardan biri olmalıdır:
  * PyPI'dan kurulan bir paketin değiştirilmemiş dosyası (özeti paketin RECORD listesiyle aynı),
  * Python kurulumunun ya da Windows'un geçerli imzalı dosyası,
  * Bengu.exe: PyInstaller başlatıcısıyla aynı kod bölümü.
Bengu.exe'nin içindeki Python kodu da kaynaklardan yeniden derlenip tek tek karşılaştırılır. Uzantısı çalıştırılabilir
olmadığı halde program içeren dosya aranır. Açıklanamayan tek dosya bile varsa çıkış kodu 1'dir.
"""
import base64
import csv
import hashlib
import importlib.metadata
import io
import json
import marshal
import subprocess
import sys
import types
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
PROGRAM = {".exe", ".dll", ".pyd"}


def ozet(yol):
    with open(yol, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def paket_ozetleri():
    """RECORD'lardaki özetler: {sha256: "paket sürüm"}."""
    out = {}
    for d in importlib.metadata.distributions():
        for satir in csv.reader(io.StringIO(d.read_text("RECORD") or "")):
            if len(satir) > 1 and satir[1].startswith("sha256="):
                h = base64.urlsafe_b64decode(satir[1][7:] + "==").hex()
                out[h] = f"{d.metadata['Name']} {d.version}"
    return out


def imzalar(yollar):
    """Authenticode imzası: {yol: (durum, imzalayan)}."""
    if not yollar:
        return {}
    komut = ("$OutputEncoding=[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
             "$y=[Console]::In.ReadToEnd() | ConvertFrom-Json;"
             "@($y | ForEach-Object { $s=Get-AuthenticodeSignature -LiteralPath $_;"
             "@{yol=$_;durum=\"$($s.Status)\";kim=\"$($s.SignerCertificate.Subject)\"} }) | ConvertTo-Json -AsArray")
    r = subprocess.run(["pwsh", "-NoProfile", "-Command", komut], input=json.dumps([str(y) for y in yollar]),
                       capture_output=True, encoding="utf-8", check=True)
    return {x["yol"]: (x["durum"], x["kim"]) for x in json.loads(r.stdout)}


def kod_ayni(a, b):
    """İki kod nesnesi (dosya yolu dışında) aynı mı?"""
    if type(a) is not type(b):
        return False
    if isinstance(a, types.CodeType):
        return (a.co_code == b.co_code and a.co_names == b.co_names and a.co_varnames == b.co_varnames
                and len(a.co_consts) == len(b.co_consts) and all(map(kod_ayni, a.co_consts, b.co_consts)))
    if isinstance(a, tuple):
        return len(a) == len(b) and all(map(kod_ayni, a, b))
    return repr(a) == repr(b) if not isinstance(a, frozenset) else a == b


def kaynak_bul(ad):
    """Modülün kaynak dosyası: önce depo, sonra Python ve kurulu paketler. Hiçbir modül içe aktarılmaz."""
    yol = ad.replace(".", "/")
    return next((y for kok in [KOK, *map(Path, sys.path[1:])] for y in (kok / yol / "__init__.py", kok / f"{yol}.py")
                 if y.is_file()), None)


def python_kodu(exe):
    """Bengu.exe içindeki modülleri kaynaklarıyla karşılaştırır: (aynı sayısı, sorunlular)."""
    from PyInstaller.archive.readers import CArchiveReader
    ayni, sorun = 0, []
    ark = CArchiveReader(str(exe))
    betikler = [ad for ad, k in ark.toc.items() if k[4] == "s"]
    baslat = KOK / "bengu_baslat.py"
    if not kod_ayni(marshal.loads(ark.extract("bengu_baslat")), compile(baslat.read_bytes(), str(baslat), "exec", dont_inherit=True, optimize=0)):
        sorun.append("bengu_baslat: depodaki koddan farklı")
    pyz = ark.open_embedded_archive(next(ad for ad in ark.toc if ad.lower().endswith(".pyz")))
    for ad, giris in pyz.toc.items():
        if giris[0] == 3:  # ad alanı paketi: kod yok
            continue
        kaynak = kaynak_bul(ad)
        kod = pyz.extract(ad)
        if kaynak is None:
            sorun.append(f"{ad}: kaynağı bulunamadı")
        elif kod_ayni(kod, compile(kaynak.read_bytes(), str(kaynak), "exec", dont_inherit=True, optimize=0)):
            ayni += 1
        else:
            sorun.append(f"{ad}: koddan farklı ({kaynak})")
    return ayni, sorun, betikler


def bolum(yol, ad=b".text"):
    import pefile
    pe = pefile.PE(str(yol), fast_load=True)
    return next(s.get_data()[:s.Misc_VirtualSize] for s in pe.sections if s.Name.rstrip(b"\0") == ad)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    kok = Path(sys.argv[1]).resolve()
    bilinen = paket_ozetleri()
    hepsi = [y for y in kok.rglob("*") if y.is_file()]
    sorun, aciklanan, bakilacak = [], {}, []
    for y in hepsi:
        with open(y, "rb") as f:
            program = f.read(2) == b"MZ"
        if program and y.suffix.lower() not in PROGRAM:
            sorun.append(f"{y.relative_to(kok)}: uzantısı masum, içeriği program")
        if y.suffix.lower() not in PROGRAM or y.name == "Bengu.exe" or y.name.startswith("unins"):
            continue
        k = bilinen.get(ozet(y))
        if k:
            aciklanan[k] = aciklanan.get(k, 0) + 1
        else:
            bakilacak.append(y)
    for yol, (durum, kim) in imzalar(bakilacak).items():
        kisa = kim.split(",")[0]
        if durum == "Valid" and ("O=Microsoft Corporation" in kim or "O=Python Software Foundation" in kim):
            aciklanan[f"imzalı: {kisa}"] = aciklanan.get(f"imzalı: {kisa}", 0) + 1
        else:
            # Python'la gelen imzasız dosyalar (ör. OpenSSL, sqlite3): kurulumdaki asılla aynı mı?
            ad = Path(yol).name
            asil = next((a for kl in ("DLLs", ".") if (a := Path(sys.base_prefix) / kl / ad).is_file()), None)
            if asil and ozet(asil) == ozet(yol):
                aciklanan["Python kurulumu"] = aciklanan.get("Python kurulumu", 0) + 1
            else:
                sorun.append(f"{Path(yol).relative_to(kok)}: kaynağı bilinmiyor (imza: {durum} {kisa})")

    import PyInstaller
    exe = kok / "Bengu.exe"
    ic = Path(PyInstaller.__file__).parent / "bootloader" / "Windows-64bit-intel" / "runw.exe"
    if bolum(exe) == bolum(ic):
        aciklanan["Bengu.exe = PyInstaller başlatıcısı"] = 1
    else:
        sorun.append("Bengu.exe: kod bölümü PyInstaller başlatıcısından farklı")
    ayni, kod_sorun, betikler = python_kodu(exe)
    sorun += kod_sorun

    for y in (kok / "_internal" / "ui").rglob("*"):  # arayüz betikleri depodakiyle aynı mı?
        if y.is_file():
            asil = KOK / "ui" / y.relative_to(kok / "_internal" / "ui")
            if not asil.is_file() or ozet(asil) != ozet(y):
                sorun.append(f"{y.relative_to(kok)}: depodakinden farklı")

    print(f"{len(hepsi)} dosya denetlendi")
    for k, n in sorted(aciklanan.items()):
        print(f"  ✓ {k}: {n}")
    print(f"  ✓ Kaynağıyla aynı Python modülü: {ayni}; başlangıç betikleri: {', '.join(betikler)}")
    for s in sorun:
        print(f"  ✗ {s}")
    print("SONUÇ: " + (f"{len(sorun)} AÇIKLANAMAYAN DOSYA" if sorun else "TEMİZ — açıklanamayan dosya yok"))
    sys.exit(1 if sorun else 0)


if __name__ == "__main__":
    main()
