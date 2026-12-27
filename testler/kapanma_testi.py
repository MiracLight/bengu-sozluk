"""Başlatıcının "pencere kapandı mı?" kararı: arka planda yavaşlayan sinyaller, Edge devri, uyku ve yenileme
durumlarında sunucu erken kapanmamalı (aksi halde arayüz "Failed to fetch" alır). Sahte saatle çalışır; DB/ağ gerekmez.
Çalıştırma:  python testler/kapanma_testi.py"""
import sys, os, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
import bengu_baslat as B, sunucu

def senaryo(olaylar):
    saat = [1000.0]
    B.time.time = lambda: saat[0]
    sunucu.time.time = lambda: saat[0]
    sunucu._pencereler.clear(); sunucu._son_kapanis[0] = 0; sunucu.cik_istendi.clear()
    plan = sorted(olaylar)  # (t, tür)
    def uyu(s):
        hedef = saat[0] + s
        while plan and 1000 + plan[0][0] <= hedef:
            t, tur = plan.pop(0); saat[0] = 1000 + t
            if tur == "nabiz": sunucu.nabiz("w1")
            elif tur == "kapat": sunucu.pencere_kapandi("w1")
            elif tur == "cik": sunucu.cik_istendi.set()
            elif tur.startswith("atla"):
                saat[0] = 1000 + int(tur[4:]); return
        saat[0] = max(saat[0], hedef)
    B.time.sleep = uyu
    B.pencere_ac = lambda a, g, t=False: None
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

# A) Pencere arka planda: dakikada bir sinyal (yavaşlatılmış) 30 dk, sonra kapanır (1800. sn)
ev = [(t, "nabiz") for t in range(0, 1800, 60)] + [(1800, "kapat")]
dogrula("A yavaş sinyal, 1800'de kapat", senaryo(ev), 1800, 1830)
# B) Pencere 600 sn açık, sonra kapanır (beacon 600'de)
dogrula("B 600'de kapanır", senaryo([(t, "nabiz") for t in range(0, 600, 5)] + [(600, "kapat")]), 600, 630)
# B2) Pencere 600'de çöker, beacon yok: sinyal zaman aşımı kadar beklenir
dogrula("B2 600'de çöker (beacon yok)", senaryo([(t, "nabiz") for t in range(0, 600, 5)]), 1495, 1520)
# B3) Açılıştan hemen sonra kapatılır: ilk sinyal süresi beklenmez
dogrula("B3 10'da kapanır", senaryo([(1, "nabiz"), (10, "kapat")]), 10, 30)
# B4) Pencere hiç açılmaz
dogrula("B4 hiç sinyal yok", senaryo([]), 120, 125)
# C) tarayıcı kipi: 0-300 sinyal, 300'de uyku 2 saat (7500'e atlar), 7520'den itibaren sinyal; 9000'de kapat
ev = [(t, "nabiz") for t in range(0, 300, 5)] + [(302, "atla7500")] + [(t, "nabiz") for t in range(7520, 9000, 5)] + [(9000, "kapat")]
dogrula("C uyku sonrası, 9000'de kapat", senaryo(ev), 9000, 9030)
# D) yenileme: 100'de kapat, 103'te yeni sinyal, 500'de kapat
ev = [(t, "nabiz") for t in range(0, 100, 5)] + [(100, "kapat")] + [(t, "nabiz") for t in range(103, 500, 5)] + [(500, "kapat")]
dogrula("D yenileme, 500'de kapat", senaryo(ev), 500, 530)
# E) "Bengu.exe --kapat": pencere açıkken bile hemen kapanır
dogrula("E kapanma istendi", senaryo([(t, "nabiz") for t in range(0, 300, 5)] + [(100, "cik")]), 100, 104)

# F) Kapatma ucu gerçek HTTP ile: anahtarsız istek reddedilir, doğru anahtarla kabul edilir
import http.client, threading, time as _t
sunucu.cik_istendi.clear()
s = sunucu.Sunucu(("127.0.0.1", 0), sunucu.Isleyici)
threading.Thread(target=s.serve_forever, daemon=True).start()
def iste(anahtar):
    c = http.client.HTTPConnection("127.0.0.1", s.server_address[1], timeout=5)
    c.request("POST", "/api/cik", b"", {"X-Bengu-Anahtar": anahtar} if anahtar else {})
    return c.getresponse().status
assert iste("") == iste("yanlis") == 403 and not sunucu.cik_istendi.is_set()
B.KILIT.parent.mkdir(parents=True, exist_ok=True)
B.KILIT.write_text(B.json.dumps({"adres": f"http://127.0.0.1:{s.server_address[1]}", "anahtar": sunucu.CIK_ANAHTARI}), encoding="utf-8")
B.KAPANMA_BEKLEME = 0
B.kapat()
assert sunucu.cik_istendi.is_set()
B.KILIT.unlink(); B.kapat()  # açık Bengü yokken hata vermez
print("✓ F kapatma ucu yalnız doğru anahtarla çalışır")

# G) Edge sıradan bir uygulama penceresi gibi açılır: ayrı profil, özellik kapatma ya da gizli başlatma yok
import importlib
importlib.reload(B)
cagri = []
B.edge_bul = lambda: "msedge.exe"
B.subprocess.Popen = lambda a, **k: cagri.append((a, k))
B.pencere_ac("http://127.0.0.1:1", None)
(arg, ek), = cagri
assert not ek and not any(x.startswith(("--user-data-dir", "--disable-", "--headless")) for x in arg), cagri
print("✓ G pencere yalın açılır")
