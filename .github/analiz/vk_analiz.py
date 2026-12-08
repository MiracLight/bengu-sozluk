"""Geçici: eski ve yeni vikikaynak.py ile derlem karşılaştırması + eser listesi."""
import json, sys, gzip, subprocess, importlib.util, collections
from pathlib import Path
KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK / "araclar")); sys.path.insert(0, str(KOK))
eski_kod = subprocess.run(["git", "show", "origin/main:araclar/vikikaynak.py"], capture_output=True, text=True, cwd=KOK).stdout
(KOK / "araclar" / "vk_eski.py").write_text(eski_kod, encoding="utf-8")
def yukle(ad):
    sp = importlib.util.spec_from_file_location(ad, KOK / "araclar" / f"{ad}.py"); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
sonuc = {}
for ad in ("vk_eski", "vikikaynak"):
    vk = yukle(ad)
    eserler = []
    for a, yid, donem, gel, eser, bas, s, tar in vk.metinler():
        eserler.append([yid, a, donem, gel, eser, bas, len(s), sum(len(x[1]) for x in s)])
    sonuc[ad] = eserler
    print(ad, "sayfa", len(eserler), "satır", sum(e[6] for e in eserler), "bayt", sum(e[7] for e in eserler), flush=True)
    if ad == "vikikaynak":
        sonuc["yazar_kayit"] = vk.yazar_kayitlari()
with gzip.open(KOK / ".github/analiz/cikti/eserler.json.gz", "wt", encoding="utf-8") as f:
    json.dump(sonuc, f, ensure_ascii=False)
