"""Bengü — masaüstü başlatıcısı (Bengu.exe'nin giriş noktası).

  Bengu.exe              Sunucuyu başlatır ve Bengü'yü kendi penceresinde açar (Edge uygulama kipi;
                         yoksa varsayılan tarayıcı). Pencere kapanınca sunucu da kapanır.
  Bengu.exe --oztest     Veritabanını, aramayı, çeviriyi, tanıkları, Rehber'i ve modeli sınar; rapor yazar.
  Bengu.exe --tarayici   Pencere yerine varsayılan tarayıcıda açar.
  Bengu.exe --kapat      Açık Bengü'ye kapanmasını söyler ve kapanmasını bekler (kaldırma işlemi kullanır).

Kullanıcıya ait dosyalar: %LOCALAPPDATA%\\Bengu\\ (günlük, defter ve geçmiş, ayarlar, kilit dosyası)
"""
import json
import logging
import logging.handlers
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

KULLANICI = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Bengu"
KILIT = KULLANICI / "calisiyor.json"
SABIT_PORT = 47821              # sabit bağlantı noktası: pencere tercihleri (defter, geçmiş) korunur
# Arayüz her 5 sn'de sinyal gönderir; ama simge durumuna küçültülmüş ya da arka plandaki pencerede tarayıcı
# zamanlayıcıları dakikada bire kadar yavaşlatır, uyuyan sekmeler hiç göndermez. Pencereler kapanırken bunu ayrıca
# bildirdiği için (/api/kapat) sinyal kesintisine uzun bir süre tanınabilir.
NABIZ_ZAMAN_ASIMI = 900         # sn: hiç sinyal gelmeyen pencere kapanmış sayılır
ILK_NABIZ_BEKLEME = 120         # sn: açılışta ve uykudan dönüşte sayfanın sinyal göndermesi için tanınan süre
YENIDEN_YUKLEME_PAYI = 15       # sn: bir pencere kapandığını bildirdikten sonra (yenileme olabilir) beklenen süre
KAPANMA_BEKLEME = 10            # sn: --kapat, açık Bengü'nün kapanmasını en çok bu kadar bekler


def gunluk_kur():
    KULLANICI.mkdir(parents=True, exist_ok=True)
    g = logging.getLogger("bengu")
    g.setLevel(logging.INFO)
    h = logging.handlers.RotatingFileHandler(KULLANICI / "gunluk.txt", maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    g.addHandler(h)
    return g


def uyari(baslik, metin, hata=True):
    """Kullanıcıya Türkçe bir ileti kutusu gösterir (konsol penceresi olmadığı için)."""
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, metin, baslik, 0x10 if hata else 0x40)
    except Exception:
        print(f"{baslik}: {metin}")


def bengu_mu(adres, sure=8):
    """Adreste çalışan bir Bengü sunucusu var mı? (Model yüklenirken yanıt birkaç saniye gecikebilir.)"""
    try:
        with urllib.request.urlopen(f"{adres}/api/durum", timeout=sure) as r:
            return json.loads(r.read()).get("uygulama") == "bengu"
    except Exception:
        return False


def calisan_ornek():
    """Zaten açık bir Bengü varsa adresini döndürür."""
    try:
        adres = json.loads(KILIT.read_text(encoding="utf-8"))["adres"]
    except Exception:
        adres = f"http://127.0.0.1:{SABIT_PORT}"
    return adres if dinleyen_var(adres) and bengu_mu(adres) else None


def dinleyen_var(adres):
    """Noktayı dinleyen var mı? Windows kapalı bir noktaya bağlanmayı 2 sn boyunca yeniden dener; açılış o kadar
    gecikmesin diye kısa süreyle denenir (bu bilgisayarda dinleyen varsa bağlantı hemen kurulur)."""
    try:
        socket.create_connection(("127.0.0.1", int(adres.rsplit(":", 1)[1])), timeout=0.3).close()
        return True
    except (OSError, ValueError):
        return False


ACILIS_SAYFASI = """<!doctype html><html lang="tr" translate="no"><meta charset="utf-8"><meta http-equiv="refresh" content="1">
<title>Bengü — Türkçenin Ebedî Sözlüğü</title>
<style>body{margin:0;height:100vh;display:grid;place-content:center;text-align:center;background:#f3e9d2;color:#4a2a1a;
font-family:Georgia,serif}h1{margin:0;font-size:56px;color:#7a1f1f}p{font-size:20px}</style>
<h1>Bengü</h1><p>Açılıyor…</p></html>""".encode()


class Karsilama(BaseHTTPRequestHandler):
    """Sözlük yüklenirken yanıt verir: pencere boş beklemez, kendini saniyede bir yeniler."""
    timeout = 5

    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path == "/api/durum":  # bu sırada bir daha çift tıklanırsa ikinci sunucu kurulmasın
            tur, govde = "application/json", b'{"uygulama": "bengu"}'
        else:
            tur, govde = "text/html; charset=utf-8", ACILIS_SAYFASI
        self.send_response(200 if self.path in ("/", "/api/durum") else 503)
        self.send_header("Content-Type", tur)
        self.send_header("Content-Length", str(len(govde)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(govde)


def nokta_al(port):
    """Bağlantı noktasını dinlemeye başlar; doluysa OSError. Windows'ta nokta özel alınır (sunucu.Sunucu ile aynı neden)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("127.0.0.1", port))
        s.listen(64)
    except OSError:
        s.close()
        raise
    return s


def edge_bul():
    adaylar = [Path(os.environ.get(v, "")) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
               for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
    try:
        import winreg
        for kok in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(kok, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe") as a:
                    adaylar.insert(0, Path(winreg.QueryValue(a, None)))
            except OSError:
                pass
    except ImportError:
        pass
    return next((str(a) for a in adaylar if a and a.is_file()), None)


def pencere_ac(adres, g, tarayici=False):
    """Edge uygulama kipinde ayrı pencere; olmazsa varsayılan tarayıcı.

    Edge kullanıcının kendi profiliyle, sıradan bir uygulama penceresi gibi açılır. Ayrı bir profil klasörü, Edge
    özelliklerini kapatan anahtarlar ya da gizli başlatma KULLANILMAZ: imzasız bir programın tarayıcıyı böyle açması
    zararlı yazılım davranışına benziyor (Kaspersky Sistem İzleyici 1.5.0'ı bu yüzden durdurmuş olabilir)."""
    edge = None if tarayici else edge_bul()
    if edge:
        try:
            subprocess.Popen([edge, f"--app={adres}/", "--window-size=1320,900", "--no-first-run"])
            return
        except OSError:
            g.exception("Edge başlatılamadı; varsayılan tarayıcı kullanılacak")
    webbrowser.open(f"{adres}/")


def kapat():
    """Açık Bengü'ye kapanmasını söyler. Anahtar yalnız bu kullanıcının okuyabildiği kilit dosyasındadır."""
    try:
        k = json.loads(KILIT.read_text(encoding="utf-8"))
        istek = urllib.request.Request(f"{k['adres']}/api/cik", data=b"", headers={"X-Bengu-Anahtar": k["anahtar"]})
        urllib.request.urlopen(istek, timeout=5).close()
    except (OSError, ValueError, KeyError):
        return  # açık Bengü yok
    son = time.time() + KAPANMA_BEKLEME
    while KILIT.exists() and time.time() < son:
        time.sleep(0.2)


def oztest(g):
    """Kurulumun sağlamlığını sınar. Rapor: %LOCALAPPDATA%\\Bengu\\oztest.txt; çıkış kodu 0 = başarılı."""
    sonuclar, basarili = [], True

    def dene(ad, f, beklenen=lambda r: bool(r)):
        nonlocal basarili
        t = time.time()
        try:
            r = f()
            ok = beklenen(r)
            sonuclar.append(f"{'✓' if ok else '✗'} {ad} ({(time.time() - t) * 1000:.0f} ms)")
            basarili &= ok
        except Exception as e:
            sonuclar.append(f"✗ {ad}: {e!r}")
            basarili = False

    import surum
    from cekirdek import anlam, arama, ceviri, rehber, cozumleme
    sonuclar.append(f"Bengü {surum.SURUM} öz testi — {time.strftime('%Y-%m-%d %H:%M')}")
    db = None
    dene("Veritabanı açılıyor", lambda: arama.baglan())
    db = arama.baglan()
    dene("Kayıt sayısı > 200.000", lambda: arama.istatistik(db)["kayit"] > 200000)
    dene("Arama: gönüllerimizde → gönül", lambda: arama.ara(db, "gönüllerimizde")["sonuclar"][0]["baslik"] == "gönül")
    dene("Arap harfiyle arama: عشق", lambda: any(g_["baslik"] == "aşk" for g_ in arama.ara(db, "عشق")["sonuclar"]))
    dene("Madde: aşk", lambda: len(arama.madde(db, "aşk")["kayitlar"]) >= 2)
    dene("Çeviri: savaş → harp/cenk", lambda: {"harp", "cenk", "harb"} & {b for o in ceviri.turkceden_osmanlicaya(db, "savaş")["oneriler"] for b in o["basliklar"]})
    dene("Tanık: tengri (Orhun)", lambda: arama.tanik(db, "tengri")["genel_toplam"] > 10)
    dene("Çözümleme: dil-i nâşâde", lambda: any(k["bicim"] == "dil-i nâşâd" for k in cozumleme.cozumle(db, "şu dil-i nâşâde")["kelimeler"]))
    dene("Rehber: savaşın Osmanlıcası", lambda: rehber.sor(db, "savaşın Osmanlıcası")["niyet"] == "karsilik")
    dene("Rehber: Divan şiirinde ayrılık temalı beyitler", lambda: rehber.sor(db, "Divan şiirinde ayrılık temalı beyitler")["bolumler"])
    dene("Rehber: eksik beyit (Ezelden şâh-ı aşkın)", lambda: any(
        "Muhabbet" in " ".join(d["metin"] for d in x["dizeler"]) for b in rehber.sor(db, "aklımda bir beyit var ama eksik: ezelden şah aşkın ... muhabbet mülkünün")["bolumler"]
        if b["tip"] == "beyitler" for x in b["veri"]["satirlar"][:3]))
    dene("Rehber: yarım hatırlanan atasözü", lambda: any(
        "göl olur" in x["baslik"] for b in rehber.sor(db, "damlaya damlaya bir şey oluyordu ya neydi")["bolumler"]
        if b["tip"] == "kelimeler" for x in b["veri"][:3]))
    from cekirdek import cikarim
    dene("Kanıta dayalı çıkarım: kavâfil → kafile", lambda: any(
        x["baslik"] == "kafile" for a in cikarim.cikar(db, "kavâfil")["aciklamalar"] for x in a.get("akraba", [])))
    from cekirdek import ebced, kesif, oneri, osmanlica, siir
    dene("Yazım düzeltme: muhabet → muhabbet", lambda: oneri.duzelt(db, "muhabet")[0]["baslik"] == "muhabbet")
    dene("Vezin: mefâîlün ×4", lambda: siir.cozumle(
        "Beni candan usandırdı cefâdan yâr usanmaz mı\nFelekler yandı âhımdan murâdım şem’i yanmaz mı", db)["vezin"]["ad"] == "mefâîlün mefâîlün mefâîlün mefâîlün")
    dene("Osmanlıca yaz ve oku: gönül", lambda: osmanlica.oku(db, osmanlica.yaz(db, "gönül")["osmanli"])["okunus"] == "gönül")
    dene("Ebced: Besmele = 786", lambda: ebced.ebced(db, "بسم الله الرحمن الرحیم")["toplam"] == 786)
    dene("Kelimenin yolculuğu ve haritası: gül", lambda: kesif.yolculuk(db, "gül")["toplam"] > 100 and
         "bülbül" in [x["ad"] for x in kesif.harita(db, "gül")["dugumler"]])
    from cekirdek import calisma
    dene("Alıştırma: başlangıç soruları", lambda: len(calisma.alistirma(db, "yazi", "baslangic", 10)["sorular"]) == 10)
    dene("Alıştırma: lügatten anlam soruları", lambda: len(calisma.alistirma(db, "anlam", "ileri", 10)["sorular"]) == 10)
    from cekirdek import ders, dizin, kaynakca, okul
    dene("Dosya bütünlüğü (sayfa denetimi)", lambda: db.execute("PRAGMA quick_check(1)").fetchone()[0] == "ok")
    dene("Kaynak gösterme: gönül (İSNAD)", lambda: "Bengü" in json.dumps(kaynakca.al(db, "madde", "gönül", surum=surum.SURUM), ensure_ascii=False))
    dene("Derlem taraması: gönül", lambda: dizin.tara(db, "gönül")["toplam"] > 500)
    dene("Ders araçları: çalışma kâğıdı (Word)", lambda: ders.docx(ders.kagit(db, {
        "baslik": "Öz test", "kelimeler": [{"baslik": b} for b in ("gönül", "hicran", "firkat", "vuslat", "şeb")]}))[:2] == b"PK")
    dene("Okul kipi süzgeci", lambda: len(okul.gizlenecekler(db)[0]) > 100)
    if okul.politika() is not None:
        sonuclar.append(f"• okul.json: {okul.durum()}")
    model = anlam.hazir()
    sonuclar.append(f"• Anlamsal model dosyaları: {'var' if model else 'yok (Rehber kural tabanlı çalışır)'}")
    if model:
        dene(f"Anlamsal model çalışıyor ({anlam.MODEL_ADI})", lambda: anlam.kodla(["deneme"]).shape[0] == 1)
        dene("Anlamsal arama: kibir → gurur", lambda: any(k["baslik"] == "gurur" for k in rehber.sor(db, "kibir anlamına gelen kelimeler")["bolumler"][0]["veri"]))
    sonuclar.append("SONUÇ: " + ("BAŞARILI" if basarili else "SORUN VAR — ayrıntılar yukarıda"))
    rapor = "\n".join(sonuclar)
    (KULLANICI / "oztest.txt").write_text(rapor, encoding="utf-8")
    g.info("Öz test:\n%s", rapor)
    try:
        print(rapor)
    except Exception:
        pass
    return basarili


def main():
    g = gunluk_kur()
    args = set(sys.argv[1:])
    if "--kapat" in args:
        kapat()
        return
    import surum
    g.info("Bengü %s başlıyor (%s)", surum.SURUM, sys.executable)

    if "--oztest" in args:
        ok = oztest(g)
        if "--sessiz" not in args:
            uyari("Bengü öz testi", (KULLANICI / "oztest.txt").read_text(encoding="utf-8"), hata=not ok)
        sys.exit(0 if ok else 1)

    adres = calisan_ornek()
    if adres:  # zaten açık: yeni sunucu başlatma, pencereyi aç ve çık
        g.info("Açık bir Bengü bulundu (%s); yeni pencere açılıyor", adres)
        pencere_ac(adres, g, "--tarayici" in args)
        return

    # Önce pencere açılır, sözlük o sırada yüklenir: Edge'in açılması ile yükleme birbirini beklemez
    try:
        try:
            soket = nokta_al(SABIT_PORT)
        except OSError:
            # Nokta dolu: büyük olasılıkla açılmakta olan başka bir Bengü. Ona bağlan, ikinci sunucu kurma.
            adres = f"http://127.0.0.1:{SABIT_PORT}"
            if bengu_mu(adres, 15):
                g.info("Bağlantı noktasında açık bir Bengü bulundu; yeni pencere açılıyor")
                pencere_ac(adres, g, "--tarayici" in args)
                return
            soket = nokta_al(0)
        adres = f"http://127.0.0.1:{soket.getsockname()[1]}"
        karsilama = ThreadingHTTPServer(soket.getsockname(), Karsilama, bind_and_activate=False)
        karsilama.socket.close()
        karsilama.socket = soket
        threading.Thread(target=karsilama.serve_forever, args=(0.05,), daemon=True).start()
        pencere_ac(adres, g, "--tarayici" in args)
        g.info("Pencere istendi")
        import sunucu
        srv = sunucu.olustur(soket=soket)
        karsilama.shutdown()  # yalnız karşılama döngüsü durur; nokta açık kalır ve sunucuya geçer
    except Exception as e:
        g.exception("Sunucu başlatılamadı")
        uyari("Bengü başlatılamadı", f"Uygulama başlatılırken bir sorun oluştu:\n\n{e}\n\nAyrıntılar: {KULLANICI / 'gunluk.txt'}")
        sys.exit(1)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    KILIT.write_text(json.dumps({"adres": adres, "pid": os.getpid(), "anahtar": sunucu.CIK_ANAHTARI}), encoding="utf-8")
    g.info("Sunucu hazır: %s", adres)

    try:
        onceki = muhlet = time.time()
        # Açık bir pencereden sinyal geldiği sürece bekle. Edge sürecine bakılmaz: pencereyi açık bir Edge'e devredebilir
        # ya da pencere kapandıktan sonra arka planda yaşayabilir
        while True:
            time.sleep(2)
            if sunucu.cik_istendi.is_set():
                g.info("Kapanma istendi")
                break
            simdi = time.time()
            if simdi - onceki > 30:  # bilgisayar uyku/hazırda bekletmeden döndü: sayfalara yeniden süre tanı
                g.info("Uykudan dönüldü (%.0f sn); pencerelere yeniden süre tanınıyor", simdi - onceki)
                muhlet = simdi
            onceki = simdi
            if sunucu.acik_pencere(simdi - NABIZ_ZAMAN_ASIMI):
                continue
            if simdi - muhlet < ILK_NABIZ_BEKLEME and sunucu.son_kapanis() < muhlet:  # kapandığını bildirdiyse bekleme
                continue
            if simdi - sunucu.son_kapanis() < YENIDEN_YUKLEME_PAYI:
                continue
            g.info("Açık pencere kalmadı")
            break
    except KeyboardInterrupt:
        pass
    finally:
        g.info("Pencere kapandı; Bengü kapanıyor")
        try:
            srv.shutdown()
        except Exception:
            pass
        try:
            if json.loads(KILIT.read_text(encoding="utf-8")).get("pid") == os.getpid():
                KILIT.unlink()
        except Exception:
            pass


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:  # son güvenlik ağı: her hatayı günlüğe yaz ve kullanıcıya göster
        logging.getLogger("bengu").exception("Beklenmeyen hata")
        uyari("Bengü", f"Beklenmeyen bir hata oluştu:\n\n{e}\n\nAyrıntılar: {KULLANICI / 'gunluk.txt'}")
        sys.exit(1)
