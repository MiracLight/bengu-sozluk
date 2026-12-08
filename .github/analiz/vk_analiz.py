"""Geçici: Vikikaynak'ta derleme girmeyen sayfaların dökümü."""
import json, re, sys, gzip
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "araclar"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import vikikaynak as vk
alinan = {b for *_, b, s, t in vk.metinler()}
ana, tarama, _ = vk._oku()
out = []
for b, t in ana:
    if b in alinan or t.lstrip().lower().startswith("#yönlendi"):
        continue
    kat = [k.strip() for k in re.findall(r"\[\[\s*(?:Kategori|Category)\s*:\s*([^\]|]+)", t)]
    m = vk.YAZAR_ALAN.search(t)
    yz = re.sub(r"\[\[|\]\]|Yazar:", "", m.group(1)).strip() if m else ""
    m = re.search(r"\|\s*(?:çevirmen|tercüme)\s*=\s*([^\n|}]*)", t)
    cev = m.group(1).strip() if m else ""
    s = vk.satirlar(t)
    out.append([b, yz, cev, kat[:6], len(s), vk.tarih_bul(t), s[0][1][:60] if s else ""])
with gzip.open(".github/analiz/cikti/kalan.json.gz", "wt", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False)
print(len(out))
