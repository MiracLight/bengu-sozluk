"""Bengü — yerel uygulama sunucusu.

Arayüzü (ui/) ve sözlük API'sini yalnızca bu bilgisayara (127.0.0.1) sunar; dışarıya kapalıdır.
Yalnızca Python standart kitaplığını kullanır.  Çalıştırma:  python sunucu.py [port]
"""
import json
import logging
import os
import mimetypes
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from cekirdek import anlam, arama, arastirma, beyit_yorum, calisma, ceviri, cevrimici, cikarim, derlem, rehber, yapay
import surum

KOK = Path(__file__).resolve().parent
UI = KOK / "ui"
_yerel = threading.local()
_son_nabiz = [time.time()]  # arayüzün son "buradayım" sinyali (pencere kapanınca sunucuyu kapatmak için)
# Açık pencereler: pencere kimliği -> son sinyal zamanı. Pencere kapanırken (pagehide) /api/kapat ile kendini siler;
# böylece başlatıcı, arka planda yavaşlatılmış (simge durumuna küçültülmüş) bir pencereyi kapanmış sanmaz.
_pencereler = {}
_son_kapanis = [0.0]
_pencere_kilit = threading.Lock()
gunluk = logging.getLogger("bengu")
mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")


def db():
    if not hasattr(_yerel, "db"):
        _yerel.db = arama.baglan()
    return _yerel.db


def _int(s, v=1):
    try:
        return min(max(1, int(s)), 10**9)  # üst sınır: çok büyük sayı SQLite'ta taşar
    except (TypeError, ValueError):
        return v


ROTALAR = {
    "/api/ara": lambda p: arama.ara(db(), p.get("q", ""), p.get("donem", ""), p.get("koken", ""), p.get("tur", ""),
                                    p.get("dil", ""), p.get("kaynak", ""), _int(p.get("sayfa"))),
    "/api/madde": lambda p: arama.madde(db(), p.get("b", "")),
    "/api/gunun": lambda p: arama.gunun_seckisi(db()),
    "/api/rastgele_osmanlica": lambda p: arama.rastgele_osmanlica(db(), p.get("haric", "")),
    "/api/oneri": lambda p: arama.oneri(db(), p.get("q", "")),
    "/api/yazarlar": lambda p: arama.yazarlar(db()),
    "/api/yazar": lambda p: arama.yazar(db(), p.get("id", "")),
    "/api/kaynaklar": lambda p: arama.kaynaklar(db()),
    "/api/istatistik": lambda p: arama.istatistik(db()),
    "/api/rehber": lambda p: rehber.sor(db(), p.get("q", ""), p.get("kapsam", "hepsi"), p.get("yazar", ""), p.get("donem", ""),
                                        p.get("gelenek", ""), _int(p.get("sayfa"))),
    "/api/sanatlar": lambda p: arama.sanatlar(db()),
    # Çalışma araçları: Defterim özetleri ve Osmanlıca alıştırma soruları (yalnız yerel veri)
    "/api/ozet": lambda p: calisma.ozet(db(), p.get("b", "")),
    "/api/alistirma": lambda p: calisma.alistirma(db(), p.get("mod", ""), p.get("seviye", ""), p.get("n", 10), p.get("kelimeler", "")),
    # Yalnız kullanıcı "Çevrimiçi ara" düğmesine bastığında çağrılır; dışarıya yalnız aranan kelime gider
    "/api/cevrimici": lambda p: cevrimici.ara(p.get("q", "")),
    # "Rehber'e sor" (anlamı olmayan madde): 1) kanıta dayalı çıkarım, 2) (izin varsa) çevrimiçi tarama,
    # 3) yapay zekâ tahmini. Yalnız düğmeye basıldığında çağrılır.
    "/api/rehbere_sor": lambda p: rehbere_sor(p.get("q", ""), p.get("asama", "hepsi")),
    # 4) Rehber araştırması: kaynak toplama + kaynaklı yapay zekâ özeti (sonuç yalnız yerel önbellekte). Düğmeyle çağrılır.
    "/api/arastir": lambda p: arastirma.arastir(db(), p.get("q", ""), p.get("yenile") == "1"),
    "/api/rehber_yorumla": lambda p: rehber.yorumla(db(), p.get("q", "")),
    "/api/arastir_dize": lambda p: arastirma.dize_arastir(db(), p.get("q", ""), p.get("ipucu", ""), p.get("yenile") == "1"),
    "/api/ayarlar": lambda p: yapay.ozet(),
    "/api/kullanici": lambda p: kullanici_oku(),
    "/api/durum": lambda p: {"anlamsal": anlam.hazir(), "model": "multilingual-" + (anlam.MODEL_ADI or "e5"), "surum": surum.SURUM, "tarih": surum.SURUM_TARIHI, "uygulama": "bengu"},
    "/api/nabiz": lambda p: nabiz(p.get("p", "")),
    "/api/tanik": lambda p: arama.tanik(db(), p.get("b", ""), p.get("yazar", ""), p.get("donem", ""), _int(p.get("sayfa"))),
    "/api/metin": lambda p: arama.metin(db(), _int(p.get("id"), 0)),
    # Beyit sayfası: anında arama, tek beytin açıklaması, açılış ve (düğmeyle) yapay zekâ yorumu
    "/api/beyit_ara": lambda p: derlem.sayfa_ara(
        db(), p.get("q", "")[:300], _int(p.get("sayfa")), son=p.get("son", "")[:40],
        **{k: p.get(k, "") for k in ("yazar", "donem", "gelenek", "tur", "vezin")},
        sirala=p.get("sirala", "alaka"), kip="anlam" if p.get("kip") == "anlam" else "soz"),
    "/api/beyit": lambda p: derlem.beyit(db(), _int(p.get("id"), 0)),
    "/api/beyit_giris": lambda p: derlem.giris(db()),
    "/api/beyit_rastgele": lambda p: derlem.rastgele(db(), p.get("donem", ""), p.get("gelenek", "")),
    "/api/beyit_yorum": lambda p: beyit_yorum.yorumla(db(), _int(p.get("id"), 0), p.get("yenile") == "1"),
    "/api/katalog": lambda p: arama.katalog_bul(db(), p.get("q", "")),
    "/api/ceviri": lambda p: ceviri.cevir(db(), p.get("q", ""), "ota-tr" if p.get("yon") == "ota-tr" else "tr-ota"),
    "/api/donem": lambda p: arama.donem_listesi(db(), p.get("d", ""), _int(p.get("sayfa")), tur=p.get("tur", ""), q=p.get("q", "")),
}


KULLANICI_DOSYA = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Bengu" / "kullanici.json"
_kullanici_kilit = threading.Lock()
KULLANICI_ANAHTAR = {"bengu-defter2", "bengu-notlar", "bengu-kartlar", "bengu-alistirma", "bengu-beyitler", "bengu-son",
                     "bengu-rehber-gecmis", "bengu-gec-surum", "bengu-zaman"}
# Arayüz yalnız kendi dosyalarını yükler: dışarıdan betik, çerçeve ya da bağlantı yok
GUVENLIK_BASLIKLARI = {
    "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                               "img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; "
                               "base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


def nabiz(pencere=""):
    """Arayüzün "buradayım" sinyali (pencere başına)."""
    simdi = time.time()
    with _pencere_kilit:
        _son_nabiz[0] = simdi
        _pencereler[(pencere or "-")[:40]] = simdi
    return {"tamam": True}


def pencere_kapandi(pencere=""):
    with _pencere_kilit:
        _pencereler.pop((pencere or "-")[:40], None)
        _son_kapanis[0] = time.time()


def acik_pencere(esik):
    """`esik` zamanından sonra sinyal göndermiş (ve kapandığını bildirmemiş) pencere sayısı."""
    with _pencere_kilit:
        return sum(1 for t in _pencereler.values() if t > esik)


def son_kapanis():
    return _son_kapanis[0]


def kullanici_oku():
    """Defterim ve Rehber geçmişi: bağlantı noktası değişse de kaybolmasın diye kullanıcı klasöründeki dosyada durur."""
    try:
        return json.loads(KULLANICI_DOSYA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def rehbere_sor(kelime, asama="hepsi"):
    """Anlamı olmayan madde için: 1) kanıta dayalı çıkarım (bugünkü yazılış, parçalar, ek, kök),
    2) çevrimiçi açık kaynaklar (izin varsa), 3) yapay zekâ tahmini (anahtarsız ücretsiz servis ya da kullanıcının anahtarı).
    Çevrimiçi kaynaklardan ve sözlükten bulunanlar yapay zekâya ipucu olarak verilir; biri başarısız olsa da diğerleri gösterilir."""
    kelime = (kelime or "").strip()[:80]
    sonuc = {"kelime": kelime, "cikarim": cikarim.cikar(db(), kelime), "yapay": None, "cevrimici": None}
    if asama == "cikarim" or not kelime:
        return sonuc
    ayar = yapay.oku()
    if ayar["cevrimici"]:
        try:
            sonuc["cevrimici"] = cevrimici.ara(kelime)
        except Exception:  # ağ hatası: yapay zekâ adımı yine denensin
            gunluk.exception("Çevrimiçi arama başarısız: %s", kelime)
    if yapay.hazir():
        ipuclari = []
        for a in sonuc["cikarim"]["aciklamalar"]:
            ipuclari += [f"{x['baslik']} (bugünkü yazılışı): {'; '.join(x['anlamlar'][:2])}" for x in a.get("esler", [])]
            ipuclari += [f"{x['baslik']}: {x['anlam']}" for x in a.get("akraba", [])]
            if isinstance(a.get("kok"), dict):
                ipuclari.append(f"{a['kok']['baslik']}: {a['kok']['anlam']}")
            ipuclari += [f"{q['bicim']}: {q['anlam']}" for q in a.get("parcalar", []) if not q["ek"] and q.get("anlam")]
        for k in (sonuc["cevrimici"] or {}).get("kaynaklar", []):
            ipuclari += [f"{k['ad']}: {x['anlam']}" for x in k["anlamlar"][:3]]
        sonuc["yapay"] = yapay.tahmin(kelime, "; ".join(ipuclari)[:900])
    return sonuc


def kullanici_yaz(degisen):
    with _kullanici_kilit:
        veri = kullanici_oku()
        veri.update({k: v for k, v in degisen.items() if k in KULLANICI_ANAHTAR})
        KULLANICI_DOSYA.parent.mkdir(parents=True, exist_ok=True)
        gecici = KULLANICI_DOSYA.with_suffix(".yeni")
        gecici.write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")
        gecici.replace(KULLANICI_DOSYA)


class Isleyici(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _gonder(self, kod, govde: bytes, tur):
        self.send_response(kod)
        self.send_header("Content-Type", tur)
        self.send_header("Content-Length", str(len(govde)))
        self.send_header("Cache-Control", "no-cache")
        for ad, deger in GUVENLIK_BASLIKLARI.items():
            self.send_header(ad, deger)
        self.end_headers()
        self.wfile.write(govde)

    def _host_uygun(self):
        """Başka sitelerin yerel sunucuya erişmesini (DNS rebinding) engeller."""
        port = self.server.server_address[1]
        izin = {f"127.0.0.1:{port}", f"localhost:{port}"}
        kaynak = self.headers.get("Origin")
        return self.headers.get("Host") in izin and (not kaynak or kaynak.removeprefix("http://") in izin)

    def _baska_siteden(self):
        """Başka bir web sayfasının <img>, form ya da bağlantıyla API'yi tetiklemesini engeller (Origin göndermeyen
        istekler de dahil); aksi halde yabancı bir sayfa, kullanıcının anahtarıyla yapay zekâ çağrısı yaptırabilirdi."""
        return self.headers.get("Sec-Fetch-Site") not in (None, "same-origin", "none")

    def do_POST(self):
        yol_ = urlparse(self.path).path
        if yol_ == "/api/kapat" and self._host_uygun():  # pencere kapanıyor (navigator.sendBeacon)
            boy = int(self.headers.get("Content-Length") or 0)
            try:
                veri = json.loads(self.rfile.read(boy)) if 0 < boy < 1000 else {}
            except ValueError:
                veri = {}
            pencere_kapandi(str(veri.get("p", "")) if isinstance(veri, dict) else "")
            return self._gonder(200, b'{"tamam":true}', "application/json")
        if not self._host_uygun() or yol_ not in ("/api/kullanici", "/api/ayarlar") or \
                not (self.headers.get("Content-Type") or "").startswith("application/json"):
            return self._gonder(403, b"{}", "application/json")
        try:
            boy = int(self.headers.get("Content-Length") or 0)
            veri = json.loads(self.rfile.read(boy)) if 0 < boy < 1_000_000 else None
            if not isinstance(veri, dict):
                raise ValueError
            if yol_ == "/api/ayarlar":
                eski = yapay.oku().get("is_parcacigi")
                yeni = yapay.yaz(veri)
                if yeni["is_parcacigi"] != eski:
                    anlam.model_sifirla()
                return self._gonder(200, json.dumps(yeni, ensure_ascii=False).encode("utf-8"),
                                    "application/json; charset=utf-8")
            kullanici_yaz(veri)
            self._gonder(200, b'{"tamam":true}', "application/json")
        except (ValueError, OSError):
            gunluk.exception("Kullanıcı verisi yazılamadı")
            self._gonder(400, b"{}", "application/json")

    def do_GET(self):
        if not self._host_uygun():
            return self._gonder(403, b"", "text/plain")
        u = urlparse(self.path)
        if u.path.startswith("/api/"):
            if self._baska_siteden():
                return self._gonder(403, b"{}", "application/json")
            f = ROTALAR.get(u.path)
            if not f:
                return self._gonder(404, b'{"hata":"yok"}', "application/json")
            p = {k: v[0] for k, v in parse_qs(u.query).items()}
            try:
                veri = f(p)
                kod = 200 if veri is not None else 404
                # JSON'a çevirme de korunur: çevrilemeyen bir değer bağlantıyı yanıtsız koparıp
                # arayüzde "Failed to fetch" gösteriyordu
                govde = json.dumps(veri, ensure_ascii=False, default=_json_uyarla).encode("utf-8")
            except Exception as e:  # hatayı arayüze ilet ve günlüğe yaz, sunucu çökmesin
                gunluk.exception("API hatası: %s", self.path)
                kod, govde = 500, json.dumps({"hata": str(e)}, ensure_ascii=False).encode("utf-8")
            return self._gonder(kod, govde, "application/json; charset=utf-8")
        yol = (UI / (u.path.lstrip("/") or "index.html")).resolve()
        if not yol.is_relative_to(UI) or not yol.is_file():
            return self._gonder(404, "Bulunamadı".encode(), "text/plain; charset=utf-8")
        tur = mimetypes.guess_type(yol.name)[0] or "application/octet-stream"
        if tur.startswith("text/") or tur.endswith("javascript"):
            tur += "; charset=utf-8"
        self._gonder(200, yol.read_bytes(), tur)

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
            pass  # pencere kapanırken yarım kalan istekler
        except Exception:  # beklenmeyen hata: sessizce kaybolmasın, günlüğe yazılsın
            gunluk.exception("İstek işlenemedi: %s", getattr(self, "path", "?"))
            raise


def _json_uyarla(o):
    """numpy sayıları, kümeler vb. JSON'a çevrilebilsin."""
    if hasattr(o, "item") and callable(o.item):
        try:
            return o.item()
        except (TypeError, ValueError):
            pass
    if hasattr(o, "tolist"):
        return o.tolist()
    if isinstance(o, (set, frozenset, tuple)):
        return list(o)
    if isinstance(o, Path):
        return str(o)
    raise TypeError(f"{type(o).__name__} JSON'a çevrilemez")


class Sunucu(ThreadingHTTPServer):
    """Windows'ta SO_REUSEADDR, bağlantı noktası başka bir Bengü tarafından dinlenirken bile ikinci bir sunucunun
    aynı noktaya bağlanmasına izin veriyor; istekler iki süreç arasında rastgele bölünüyor ve biri kapanınca
    arayüz "Failed to fetch" alıyordu. Bu yüzden Windows'ta noktayı özel (SO_EXCLUSIVEADDRUSE) olarak alıyoruz:
    nokta doluysa OSError verilir ve başlatıcı açık olan Bengü'ye bağlanır."""
    daemon_threads = True
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


_guncelleme = {"zaman": 0, "sonuc": None}


def _surum_demeti(s):
    try:
        return tuple(int(x) for x in str(s).lstrip("vV").split(".")[:3])
    except ValueError:
        return (0,)


def guncelleme_denetle(p=None):
    """GitHub'daki en son sürümü sorar (6 saatte bir; internet yoksa sessizce 'bilinmiyor' döner).
    Yalnız sürüm bilgisi istenir; GitHub'a kullanıcıya dair hiçbir veri gönderilmez."""
    if not surum.GITHUB_DEPO:
        return {"durum": "kapali"}
    if _guncelleme["sonuc"] and time.time() - _guncelleme["zaman"] < 6 * 3600:
        return _guncelleme["sonuc"]
    import urllib.request
    try:
        istek = urllib.request.Request(f"https://api.github.com/repos/{surum.GITHUB_DEPO}/releases/latest",
                                       headers={"User-Agent": f"Bengu/{surum.SURUM}", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(istek, timeout=6) as r:
            d = json.loads(r.read())
        son = d.get("tag_name", "")
        sonuc = {"durum": "tamam", "mevcut": surum.SURUM, "son": son.lstrip("vV"),
                 "yeni_var": _surum_demeti(son) > _surum_demeti(surum.SURUM),
                 "adres": d.get("html_url") or f"https://github.com/{surum.GITHUB_DEPO}/releases/latest",
                 "notlar": (d.get("body") or "")[:600]}
    except Exception as e:
        gunluk.info("Güncelleme denetlenemedi: %s", e)
        return {"durum": "bilinmiyor", "mevcut": surum.SURUM}
    _guncelleme.update(zaman=time.time(), sonuc=sonuc)
    return sonuc


ROTALAR["/api/guncelleme"] = guncelleme_denetle


def _isit():
    try:
        anlam.kodla(["ısınma"])
        anlam._yukle_vektor()
        gunluk.info("Anlamsal model yüklendi")
    except Exception:
        gunluk.exception("Anlamsal model yüklenemedi; Rehber kural tabanlı çalışacak")
        anlam.devre_disi()


def olustur(port=0):
    """Sunucuyu oluşturur (port=0: boş bir bağlantı noktası seçilir). serve_forever() çağıran tarafa kalır."""
    sunucu = Sunucu(("127.0.0.1", port), Isleyici)
    if anlam.hazir():  # modeli arka planda ısıt: ilk Rehber sorusu beklemesin
        threading.Thread(target=_isit, daemon=True).start()
    else:
        gunluk.info("Anlamsal arama kapalı (model ya da vektör dizini yok); Rehber kural tabanlı çalışır.")
    return sunucu


def son_nabiz():
    return _son_nabiz[0]


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5173
    sunucu = olustur(port)
    print(f"Bengü çalışıyor: http://127.0.0.1:{port}", flush=True)
    sunucu.serve_forever()


if __name__ == "__main__":
    main()
