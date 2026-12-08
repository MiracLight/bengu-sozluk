"""Başlatıcının "pencere kapandı mı?" kararı: arka planda yavaşlayan sinyaller, Edge devri, uyku ve yenileme
durumlarında sunucu erken kapanmamalı (aksi halde arayüz "Failed to fetch" alır). Sahte saatle çalışır; DB/ağ gerekmez.
Çalıştırma:  python testler/kapanma_testi.py"""
import sys, os, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
import bengu_baslat as B, sunucu

def senaryo(ad, edge_olum, olaylar, tarayici=False):
    saat = [1000.0]
    B.time.time = lambda: saat[0]
    sunucu.time.time = lambda: saat[0]
    sunucu._pencereler.clear(); sunucu._son_kapanis[0] = 0
    plan = sorted(olaylar)  # (t, tür)
    def uyu(s):
        hedef = saat[0] + s
        while plan and 1000 + plan[0][0] <= hedef:
            t, tur = plan.pop(0); saat[0] = 1000 + t
            if tur == "nabiz": sunucu.nabiz("w1")
            elif tur == "kapat": sunucu.pencere_kapandi("w1")
            elif tur.startswith("atla"):
                saat[0] = 1000 + int(tur[4:]); return
        saat[0] = max(saat[0], hedef)
    B.time.sleep = uyu
    class Surec:
        def poll(self): return None if edge_olum is None or saat[0] - 1000 < edge_olum else 0
    B.pencere_ac = lambda a, g, t=False: None if tarayici else Surec()
    B.calisan_ornek = lambda: None
    class Srv:
        server_address = ("127.0.0.1", 1)
        def serve_forever(self): pass
        def shutdown(self): pass
    sunucu.olustur = lambda p: Srv()
    sys.argv = ["x"]
    B.main()
    return saat[0] - 1000


def dogrula(ad, sonuc, alt, ust):
    assert alt <= sonuc <= ust, f"{ad}: sunucu t={sonuc:.0f} sn'de kapandı (beklenen {alt}-{ust})"
    print(f"✓ {ad} (t={sonuc:.0f} sn)")

# A) Edge devri (1. sn'de çıkar); pencere dakikada bir sinyal (yavaşlatılmış) 30 dk, sonra kapanır (1800. sn)
ev = [(t, "nabiz") for t in range(0, 1800, 60)] + [(1800, "kapat")]
dogrula("A devir+yavaş sinyal, 1800'de kapat", senaryo("A", 1, ev), 1800, 1830)
# B) Edge 600 sn açık, sonra kapanır (beacon 600'de)
dogrula("B edge 600'de kapanır", senaryo("B", 600, [(t, "nabiz") for t in range(0, 600, 5)] + [(600, "kapat")]), 600, 630)
# B2) Edge 600'de çöker, beacon yok
dogrula("B2 edge 600'de çöker (beacon yok)", senaryo("B2", 600, [(t, "nabiz") for t in range(0, 600, 5)]), 600, 700)
# C) tarayıcı kipi: 0-300 sinyal, 300'de uyku 2 saat (7500'e atlar), 7520'den itibaren sinyal; 9000'de kapat
ev = [(t, "nabiz") for t in range(0, 300, 5)] + [(302, "atla7500")] + [(t, "nabiz") for t in range(7520, 9000, 5)] + [(9000, "kapat")]
dogrula("C uyku sonrası, 9000'de kapat", senaryo("C", None, ev, tarayici=True), 9000, 9030)
# D) yenileme: 100'de kapat, 103'te yeni sinyal, 500'de kapat
ev = [(t, "nabiz") for t in range(0, 100, 5)] + [(100, "kapat")] + [(t, "nabiz") for t in range(103, 500, 5)] + [(500, "kapat")]
dogrula("D yenileme, 500'de kapat", senaryo("D", None, ev, tarayici=True), 500, 530)
