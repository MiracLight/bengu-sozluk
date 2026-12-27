"""Bengü — paket/kilit.txt'yi yeniler: gereksinimlerin güncel sürümleri ve PyPI dosya özetleri.

Kullanım (Windows, Python 3.13 — sürüm derlemesiyle aynı):  python araclar/kilit_yenile.py
"""
import json
import subprocess
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent


def main():
    if sys.platform != "win32" or sys.version_info[:2] != (3, 13):
        sys.exit("Kilit, sürüm derlemesinin ortamı için üretilir: Windows ve Python 3.13 gerekir.")
    r = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--dry-run", "--ignore-installed", "--only-binary=:all:",
                        "--report", "-", "-r", str(KOK / "gereksinimler.txt"), "pyinstaller"],
                       capture_output=True, encoding="utf-8", check=True)
    satirlar = ["# Bengü — sürüm derlemesinin kilitli Python paketleri (Windows, Python 3.13)",
                "# Her paketin sürümü ve PyPI'daki dosya özetleri sabittir: derlemeye başka bir dosya giremez (pip --require-hashes).",
                "# Güncellemek için: python araclar/kilit_yenile.py", ""]
    for p in sorted(json.loads(r.stdout)["install"], key=lambda p: p["metadata"]["name"].lower()):
        satirlar.append(f"{p['metadata']['name'].lower()}=={p['metadata']['version']} \\\n"
                        f"    --hash=sha256:{p['download_info']['archive_info']['hashes']['sha256']}")
    (KOK / "paket" / "kilit.txt").write_text("\n".join(satirlar) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(satirlar) - 4} paket kilitlendi")


if __name__ == "__main__":
    main()
