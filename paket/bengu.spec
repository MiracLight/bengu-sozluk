# PyInstaller tarifi — Bengu.exe (klasör kipi: hızlı açılış, kararlı)
# Derleme:  pyinstaller paket/bengu.spec --distpath <çıktı> --workpath <geçici>
import os
from pathlib import Path

KOK = Path(SPECPATH).resolve().parent  # bengu/

# Anlam modeli: e5-base (daha isabetli) varsa o, yoksa e5-small paketlenir; yalnız biri ve onun vektör dizini
MODEL = "e5-base" if (KOK / "modeller" / "e5-base" / "model_quantized.onnx").exists() and     (KOK / "veri" / "vektor-e5-base.npz").exists() else "e5-small"
veriler = [
    (str(KOK / "ui"), "ui"),
    (str(KOK / "veri" / "bengu.db"), "veri"),
    (str(KOK / "veri" / "redhouse"), "veri/redhouse"),
    (str(KOK / "veri" / "derleme" / "alistirma.json"), "veri/derleme"),  # başlangıç alıştırması
    (str(KOK / "veri" / "derleme" / "ad_yazilis.json"), "veri/derleme"),  # kişi adlarının Osmanlıca yazılışı
]
for ad in ("model_quantized.onnx", "tokenizer.json", "config.json", "LISANS.md"):
    if (KOK / "modeller" / MODEL / ad).exists():
        veriler.append((str(KOK / "modeller" / MODEL / ad), f"modeller/{MODEL}"))
vektor = KOK / "veri" / f"vektor-{MODEL}.npz"
if vektor.exists():
    veriler.append((str(vektor), "veri"))

a = Analysis(
    [str(KOK / "bengu_baslat.py")],
    pathex=[str(KOK)],
    datas=veriler,
    hiddenimports=["sunucu", "surum", "cekirdek.ag", "cekirdek.anlam", "cekirdek.arama", "cekirdek.arastirma",
                   "cekirdek.bellek", "cekirdek.beyit_yorum", "cekirdek.calisma", "cekirdek.ceviri", "cekirdek.cevrimici", "cekirdek.cikarim",
                   "cekirdek.cozumleme", "cekirdek.derlem", "cekirdek.ders", "cekirdek.ders_sorusu", "cekirdek.dizin", "cekirdek.ebced", "cekirdek.guven", "cekirdek.havuz", "cekirdek.kaynakca", "cekirdek.kesif",
                   "cekirdek.normal", "cekirdek.okul", "cekirdek.oneri", "cekirdek.osmanlica", "cekirdek.rehber",
                   "cekirdek.siir", "cekirdek.web", "cekirdek.yapay", "cekirdek.yazilis", "cekirdek.yazim", "anthropic"],
    excludes=["tkinter", "PIL", "PyInstaller", "pip", "setuptools", "unittest", "pydoc", "test"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="Bengu",
    icon=str(KOK / "paket" / "bengu.ico"),
    version=str(KOK / "paket" / "surum_bilgisi.txt"),
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Bengu", upx=False)
