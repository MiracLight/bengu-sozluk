"""Geçici: Vikikaynak dökümünde yazar/eser kapsamı çözümlemesi."""
import json, re, sys, collections
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "araclar"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import vikikaynak as vk

ana, tarama, yazar_sayfasi = vk._oku()
print("ana", len(ana), "tarama", len(tarama), "yazar", len(yazar_sayfasi), flush=True)
# 1) Yazar sayfaları: şablon alanları
yazarlar = {}
for ad, txt in yazar_sayfasi.items():
    alan = {}
    for k, v in re.findall(r"\|\s*([^=|\n]{1,30}?)\s*=\s*([^\n|]*)", txt[:3000]):
        alan[k.strip()] = v.strip()[:80]
    kat = re.findall(r"\[\[\s*(?:Kategori|Category)\s*:\s*([^\]|]+)", txt)
    linkler = [h.strip() for h in re.findall(r"\[\[([^\]|#]+)", txt)
               if not re.match(r"(?i)(Kategori|Category|Dosya|File|Yazar|w|wikipedia|Vikipedi|:)", h.strip())]
    yazarlar[ad] = {"alan": alan, "kat": kat, "link_say": len(linkler), "linkler": linkler[:400],
                    "beyaz": ad in vk.YAZARLAR}
# 2) ana sayfaların kategori ve yazar alanları
kat_say = collections.Counter(); yazar_alan = collections.Counter(); par = collections.Counter()
basliklar = set()
for b, t in ana:
    basliklar.add(b)
    for k in re.findall(r"\[\[\s*(?:Kategori|Category)\s*:\s*([^\]|]+)", t):
        kat_say[k.strip()] += 1
    m = vk.YAZAR_ALAN.search(t)
    if m: yazar_alan[re.sub(r"\[\[|\]\]|Yazar:", "", m.group(1)).strip()] += 1
    m = vk.PARANTEZ.match(b)
    if m: par[m.group(2).strip()] += 1
for ad, y in yazarlar.items():
    y["var_olan_link"] = sum(1 for l in y["linkler"] if l in basliklar)
    y.pop("linkler")
# 3) mevcut derlem
derlem = collections.Counter(); satir = collections.Counter(); eser = collections.defaultdict(set)
for ad, yid, donem, gel, es, bas, s, tar in vk.metinler():
    derlem[yid] += 1; satir[yid] += len(s); eser[yid].add(es)
json.dump({"yazarlar": yazarlar, "kategori": kat_say.most_common(3000), "yazar_alan": yazar_alan.most_common(),
           "parantez": par.most_common(2000),
           "derlem": {k: {"sayfa": derlem[k], "satir": satir[k], "eser": len(eser[k])} for k in derlem}},
          open("analiz.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("toplam sayfa", sum(derlem.values()), "satır", sum(satir.values()))
# tetik
