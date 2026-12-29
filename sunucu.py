"""Bengü — yerel uygulama sunucusu.

Arayüzü (ui/) ve sözlük API'sini yalnızca bu bilgisayara (127.0.0.1) sunar; dışarıya kapalıdır.
Yalnızca Python standart kitaplığını kullanır.  Çalıştırma:  python sunucu.py [port]

Hız: bağlantılar açık tutulur (HTTP/1.1), SQLite bağlantıları havuzdan gelir, yalnız sözlük verisine bağlı yanıtlar bellekte
saklanır (ONBELLEKLI) ve değişmemişse 304 ile yanıtlanır; ana sayfanın verileri açılışta arka planda hazırlanır.
"""
import datetime
import hashlib
import json
import logging
import os
import mimetypes
import secrets
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")  # ONNX Runtime'ın yeni sürümleri Microsoft'a kullanım verisi gönderir; Bengü göndermez

from cekirdek import (anlam, arama, arastirma, bellek, beyit_yorum, calisma, ceviri, derlem, ders, dizin, ebced, havuz,
                      kaynakca, kesif, okul, oneri, osmanlica, rehber, siir, yapay)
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
# Android uygulaması (android/): arayüze dokunmatik düzen eklenir. Telefonda 127.0.0.1'e öteki uygulamalar da ulaşabildiği
# için her istekte, yalnız Bengü'nün kendi penceresine verilen anahtar çerezi aranır.
ANDROID = os.environ.get("BENGU_PLATFORM") == "android"
ERISIM = os.environ.get("BENGU_ERISIM", "")
CIK_ANAHTARI = secrets.token_hex(16)  # "Bengu.exe --kapat" bunu kilit dosyasından okur; başka site ya da program kapatamaz
cik_istendi = threading.Event()
gunluk = logging.getLogger("bengu")
mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")


_havuz = havuz.Havuz(lambda: arama.baglan())
_onbellek = havuz.Onbellek()
YAVAS = 1.0  # bundan uzun süren istekler günlüğe yazılır (sn)


def db():
    """Bu iş parçacığının veritabanı bağlantısı; istek bitince db_birak() ile havuza döner."""
    if getattr(_yerel, "db", None) is None:
        _yerel.db = _havuz.al()
    return _yerel.db


def db_birak():
    bag, _yerel.db = getattr(_yerel, "db", None), None
    if bag is not None:
        _havuz.birak(bag)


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
    # Kaynak gösterme: madde, metin ya da Bengü için künyeler (erişim tarihi içerdiğinden önbelleğe alınmaz)
    "/api/kaynakca": lambda p: kaynakca.al(db(), p.get("tur", ""), p.get("b", ""), _int(p.get("id"), 0), surum.SURUM,
                                           (p.get("yazar", ""), p["eser"], p.get("yuzyil", "")) if p.get("eser") else None),
    # Çalışma araçları: Defterim özetleri ve Osmanlıca alıştırma soruları (yalnız yerel veri)
    "/api/ozet": lambda p: calisma.ozet(db(), p.get("b", "")),
    "/api/alistirma": lambda p: calisma.alistirma(db(), p.get("mod", ""), p.get("seviye", ""), p.get("n", 10), p.get("kelimeler", "")),
    # Rehber araştırmasının tek parça sonucu (kaynaklı yapay zekâ özeti; yalnız yerel önbellekte). Adım adım: AKISLAR
    "/api/arastir": lambda p: arastirma.arastir(db(), p.get("q", ""), p.get("yenile") == "1", _baglanti(p)),
    "/api/rehber_yorumla": lambda p: rehber.yorumla(db(), p.get("q", "")),
    "/api/arastir_dize": lambda p: arastirma.dize_arastir(db(), p.get("q", ""), p.get("ipucu", ""), p.get("yenile") == "1"),
    "/api/ayarlar": lambda p: yapay.ozet(),
    "/api/kullanici": lambda p: kullanici_oku(),
    "/api/durum": lambda p: {"anlamsal": anlam.hazir(), "model": "multilingual-" + (anlam.MODEL_ADI or "e5"), "surum": surum.SURUM, "tarih": surum.SURUM_TARIHI, "uygulama": "bengu",
                              "okul": okul.acik(), "ortak": okul.ortak(), "oturum": OTURUM if okul.ortak() else ""},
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
    # Yazarken açılan zengin öneri listesi: maddeler, yazarlar, eserler, yazım düzeltme
    "/api/hizli": lambda p: oneri.hizli(db(), p.get("q", "")),
    # Atölye: şiir çözümleme, Latin ↔ Osmanlı yazısı, ebced ve takvim
    "/api/siir": lambda p: siir.cozumle(p.get("q", ""), db()),
    "/api/osmanlica_yaz": lambda p: osmanlica.yaz(db(), p.get("q", "")),
    "/api/osmanlica_oku": lambda p: osmanlica.oku(db(), p.get("q", "")),
    "/api/ebced": lambda p: ebced.ebced(db(), p.get("q", "")),
    "/api/takvim": lambda p: ebced.cevir(p.get("takvim", "miladi"), p.get("yil", ""), p.get("ay", ""), p.get("gun", "")),
    # Keşif: kelimenin yüzyıllardaki yolculuğu, birlikte anıldığı kelimeler, şairin söz varlığı
    "/api/yolculuk": lambda p: kesif.yolculuk(db(), p.get("b", "")),
    "/api/harita": lambda p: kesif.harita(db(), p.get("b", "")),
    "/api/soz_varligi": lambda p: kesif.soz_varligi(db(), p.get("id", "")),
    # Derlem taraması: kelimenin bütün geçişleri bağlamıyla, yüzyıl ve yazar sıklıkları, eşdizim
    "/api/dizin": lambda p: dizin.tara(db(), p.get("q", ""), p.get("tam") == "1", p.get("yazar", ""), p.get("gelenek", ""), p.get("yuzyil", ""),
                                       p.get("sirala", ""), _int(p.get("sayfa")), hepsi=p.get("hepsi") == "1"),
}
# Yanıtı yalnız salt okunur sözlük verisine bağlı uçlar: aynı istek hep aynı yanıtı verir, bellekte saklanır.
# Rastgele, ayara, internete ya da anlam modeline bağlı olanlar buraya eklenmez.
ONBELLEKLI = {"/api/ara", "/api/madde", "/api/gunun", "/api/oneri", "/api/hizli", "/api/yazarlar", "/api/yazar", "/api/kaynaklar",
              "/api/istatistik", "/api/sanatlar", "/api/ozet", "/api/tanik", "/api/metin", "/api/katalog", "/api/ceviri",
              "/api/donem", "/api/siir", "/api/osmanlica_yaz", "/api/osmanlica_oku", "/api/ebced",
              "/api/yolculuk", "/api/harita", "/api/soz_varligi", "/api/dizin"}
# Kelimeye göre boş kalabilen ek bölümler: bulunamaması hata değildir, 200 ve null döner
BOS_OLABILIR = {"/api/yolculuk", "/api/harita", "/api/soz_varligi"}


def _anahtar(yol, p):
    # Günün seçkisi gün değişince yenilenir
    return (yol, okul.acik(), tuple(sorted(p.items())), datetime.date.today().toordinal() if yol == "/api/gunun" else 0)


def yanit(yol, p):
    """Uç yanıtı: (JSON gövdesi, etiket). Bulunamadıysa None. Etiket yalnız önbellekli uçlarda doludur."""
    def uret():
        veri = ROTALAR[yol](p)
        # JSON'a çevirme de korunur: çevrilemeyen bir değer bağlantıyı yanıtsız koparıp
        # arayüzde "Failed to fetch" gösteriyordu
        return None if veri is None else json.dumps(veri, ensure_ascii=False, default=_json_uyarla).encode("utf-8")
    if yol in ONBELLEKLI:
        return _onbellek.al(_anahtar(yol, p), uret)
    govde = uret()
    return None if govde is None else (govde, None)


def _baglanti(p):
    """İnternet kullanılabilir mi: arayüz çevrimiçi ve (araştırma kendiliğinden başladıysa) buna Ayarlar'da izin var."""
    return p.get("cevrimdisi") != "1" and not okul.acik() and (p.get("oto") != "1" or yapay.oku()["otomatik_arastir"])


# Akan yanıtlar (satır satır JSON): her kaynak yanıt verdikçe ekrana gider. Dışarıya yalnız aranan kelime / dize gider.
AKISLAR = {
    "/api/akis": lambda p: arastirma.akis(db(), p.get("q", ""), p.get("yenile") == "1",
                                          "hafif" if p.get("mod") == "hafif" else "tam", baglanti=_baglanti(p)),
    "/api/akis_dize": lambda p: arastirma.dize_akis(db(), p.get("q", ""), p.get("ipucu", ""), p.get("yenile") == "1",
                                                    baglanti=_baglanti(p)),
}
# Uzun metin alan uçlar (POST, JSON gövde): sözlük (JSON) ya da dosya (bayt) döndürür
GONDERILEN = {
    "/api/sozlukce": lambda v: ders.sozlukce(db(), str(v.get("metin") or "")),
    "/api/kagit": lambda v: ders.kagit(db(), v),
    "/api/kagit_docx": lambda v: ders.docx(ders.kagit(db(), v)),
}
KULLANICI_DOSYA = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Bengu" / "kullanici.json"
_kullanici_kilit = threading.Lock()
KULLANICI_ANAHTAR = {"bengu-defter2", "bengu-notlar", "bengu-kartlar", "bengu-alistirma", "bengu-son",
                     "bengu-rehber-gecmis", "bengu-gec-surum", "bengu-zaman", "bengu-beyitler", "bengu-tekrar", "bengu-listeler"}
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


# Ortak bilgisayarda (okul.py) Defterim yalnız bellektedir; oturum değişince arayüz tarayıcıdaki kopyayı da siler
OTURUM = secrets.token_hex(8)
_ortak_veri = {}
YEDEK_ARALIK = 3600  # yedek en çok saatte bir yenilenir: art arda kaydetmeler sağlam kopyayı hemen ezmesin (sn)


def _oku(dosya):
    """Dosyadaki sözlük; yoksa {}, okunamıyorsa ya da bozuksa None."""
    try:
        veri = json.loads(dosya.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        return None
    return veri if isinstance(veri, dict) else None


def kullanici_oku():
    """Defterim ve Rehber geçmişi: bağlantı noktası değişse de kaybolmasın diye kullanıcı klasöründeki dosyada durur.
    Dosya bozulmuşsa (elektrik kesintisi, disk hatası) son yedek kullanılır, bozuk dosya da incelenebilsin diye saklanır."""
    if okul.ortak():
        return dict(_ortak_veri)
    veri = _oku(KULLANICI_DOSYA)
    if not veri:  # bozuk ya da hiç yok
        yedek = _oku(KULLANICI_DOSYA.with_suffix(".yedek")) or {}
        if veri is None:
            gunluk.warning("Kullanıcı dosyası okunamadı; %s", "son yedek kullanılıyor" if yedek else "yedek de yok")
            try:
                KULLANICI_DOSYA.replace(KULLANICI_DOSYA.with_suffix(".bozuk"))
            except OSError:
                pass
        veri = yedek
    return {k: v for k, v in veri.items() if k in KULLANICI_ANAHTAR}


def kullanici_yaz(degisen):
    degisen = {k: v for k, v in degisen.items() if k in KULLANICI_ANAHTAR}
    with _kullanici_kilit:
        if okul.ortak():
            _ortak_veri.update(degisen)
            return
        veri = kullanici_oku()
        veri.update(degisen)
        KULLANICI_DOSYA.parent.mkdir(parents=True, exist_ok=True)
        gecici, yedek = KULLANICI_DOSYA.with_suffix(".yeni"), KULLANICI_DOSYA.with_suffix(".yedek")
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())  # elektrik kesilirse dosya boş kalmasın
        if _oku(KULLANICI_DOSYA) and (not yedek.exists() or time.time() - yedek.stat().st_mtime > YEDEK_ARALIK):
            KULLANICI_DOSYA.replace(yedek)
            os.utime(yedek)
        gecici.replace(KULLANICI_DOSYA)


def _okul_uygula(eski):
    """Okul kipi değiştiyse süzülmemiş (ya da süzülmüş) veriyle kurulmuş bağlantı ve listeler bırakılır."""
    if okul.acik() != eski:
        _havuz.bosalt()
        _onbellek.bosalt()
        for modul in (arama, calisma, ebced, oneri):
            modul.unut()


class Isleyici(BaseHTTPRequestHandler):
    """Uzunluğu önceden bilinmeyen (akışlı) yanıt veren uçlar "Connection: close" başlığı göndermelidir."""
    protocol_version = "HTTP/1.1"  # bağlantı istekler arasında açık kalır
    disable_nagle_algorithm = True  # başlık ve gövde ayrı pakette gidince Windows'ta 40-200 ms gecikme olmasın
    timeout = 60  # bu kadar süre istek gelmeyen bağlantı kapatılır

    def log_message(self, *a):
        pass

    def _gonder(self, kod, govde: bytes, tur, etiket=None):
        if etiket and kod == 200 and self.headers.get("If-None-Match") == etiket:
            kod, govde = 304, b""  # tarayıcıdaki kopya güncel
        self.send_response(kod)
        if kod != 304:
            self.send_header("Content-Type", tur)
            self.send_header("Content-Length", str(len(govde)))
        if etiket:
            self.send_header("ETag", etiket)
        if self.command == "POST" and kod >= 400:  # gövdesi okunmamış olabilir: bağlantı sürdürülemez
            self.send_header("Connection", "close")
        self.send_header("Cache-Control", "no-cache")
        for ad, deger in GUVENLIK_BASLIKLARI.items():
            self.send_header(ad, deger)
        self.end_headers()
        self.wfile.write(govde)

    def _akis_gonder(self, islev, p):
        """Olayları oluştukça satır satır JSON olarak gönderir; boy bilinmediği için yanıtın sonunu bağlantının kapanması
        bildirir. Olay yokken boş satır gider: sayfadan çıkıldıysa yazma hata verir ve araştırma durur."""
        self.close_connection = True
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        for ad, deger in GUVENLIK_BASLIKLARI.items():
            self.send_header(ad, deger)
        self.end_headers()
        olaylar = islev(p)
        try:
            for olay in olaylar:
                satir = json.dumps(olay, ensure_ascii=False, default=_json_uyarla) if olay else ""
                self.wfile.write(satir.encode("utf-8") + b"\n")
                self.wfile.flush()
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
            pass  # sayfadan çıkıldı
        except Exception as e:
            gunluk.exception("Araştırma yarıda kaldı: %s", self.path)
            self.wfile.write(json.dumps({"t": "hata", "hata": str(e)}, ensure_ascii=False).encode("utf-8") + b"\n")
        finally:
            olaylar.close()

    def _host_uygun(self):
        """Başka sitelerin yerel sunucuya erişmesini (DNS rebinding) engeller."""
        port = self.server.server_address[1]
        izin = {f"127.0.0.1:{port}", f"localhost:{port}"}
        kaynak = self.headers.get("Origin")
        if ERISIM and not any(secrets.compare_digest(c.strip().encode(), f"bengu={ERISIM}".encode())
                              for c in (self.headers.get("Cookie") or "").split(";")):
            return False
        return self.headers.get("Host") in izin and (not kaynak or kaynak.removeprefix("http://") in izin)

    def _baska_siteden(self):
        """Başka bir web sayfasının <img>, form ya da bağlantıyla API'yi tetiklemesini engeller (Origin göndermeyen
        istekler de dahil); aksi halde yabancı bir sayfa, kullanıcının anahtarıyla yapay zekâ çağrısı yaptırabilirdi."""
        return self.headers.get("Sec-Fetch-Site") not in (None, "same-origin", "none")

    def do_POST(self):
        yol_ = urlparse(self.path).path
        if yol_ == "/api/kapat" and self._host_uygun():  # pencere kapanıyor (navigator.sendBeacon)
            try:
                boy = int(self.headers.get("Content-Length") or 0)
                if boy >= 1000:  # okunmayan gövde sonraki isteğe karışmasın
                    self.close_connection = True
                veri = json.loads(self.rfile.read(boy)) if 0 < boy < 1000 else {}
            except ValueError:
                veri = {}
            pencere_kapandi(str(veri.get("p", "")) if isinstance(veri, dict) else "")
            return self._gonder(200, b'{"tamam":true}', "application/json")
        if yol_ == "/api/cik" and self._host_uygun() and \
                secrets.compare_digest(self.headers.get("X-Bengu-Anahtar", "").encode(), CIK_ANAHTARI.encode()):
            cik_istendi.set()
            return self._gonder(200, b'{"tamam":true}', "application/json")
        if not self._host_uygun() or yol_ not in ("/api/kullanici", "/api/ayarlar", *GONDERILEN) or \
                not (self.headers.get("Content-Type") or "").startswith("application/json"):
            return self._gonder(403, b"{}", "application/json")
        try:
            boy = int(self.headers.get("Content-Length") or 0)
            veri = json.loads(self.rfile.read(boy)) if 0 < boy < 1_000_000 else None
            if not isinstance(veri, dict):
                raise ValueError
            if yol_ in GONDERILEN:
                return self._islem(yol_, veri)
            if yol_ == "/api/ayarlar":
                eski, eski_okul = yapay.oku().get("is_parcacigi"), okul.acik()
                yeni = yapay.yaz(veri)
                _okul_uygula(eski_okul)
                if yeni["is_parcacigi"] != eski:
                    anlam.model_sifirla()
                return self._gonder(200, json.dumps(yeni, ensure_ascii=False).encode("utf-8"),
                                    "application/json; charset=utf-8")
            kullanici_yaz(veri)
            self._gonder(200, b'{"tamam":true}', "application/json")
        except (ValueError, OSError):
            gunluk.exception("Kullanıcı verisi yazılamadı")
            self._gonder(400, b"{}", "application/json")

    def _islem(self, yol, veri):
        try:
            sonuc = GONDERILEN[yol](veri)
        except Exception as e:  # hatayı arayüze ilet ve günlüğe yaz, sunucu çökmesin
            gunluk.exception("API hatası: %s", yol)
            return self._gonder(500, json.dumps({"hata": str(e)}, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
        if isinstance(sonuc, bytes):
            return self._gonder(200, sonuc, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        self._gonder(200, json.dumps(sonuc, ensure_ascii=False, default=_json_uyarla).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self):
        if not self._host_uygun():
            return self._gonder(403, b"", "text/plain")
        u = urlparse(self.path)
        if u.path.startswith("/api/"):
            if self._baska_siteden():
                return self._gonder(403, b"{}", "application/json")
            if u.path in AKISLAR:
                return self._akis_gonder(AKISLAR[u.path], {k: v[0] for k, v in parse_qs(u.query).items()})
            if u.path not in ROTALAR:
                return self._gonder(404, b'{"hata":"yok"}', "application/json")
            p = {k: v[0] for k, v in parse_qs(u.query).items()}
            basla, etiket = time.perf_counter(), None
            try:
                sonuc = yanit(u.path, p)
                kod = 200 if sonuc or u.path in BOS_OLABILIR else 404
                govde, etiket = sonuc or (b"null", None)
            except Exception as e:  # hatayı arayüze ilet ve günlüğe yaz, sunucu çökmesin
                gunluk.exception("API hatası: %s", self.path)
                kod, govde = 500, json.dumps({"hata": str(e)}, ensure_ascii=False).encode("utf-8")
            sure = time.perf_counter() - basla
            if sure > YAVAS:
                gunluk.info("Yavaş istek: %s %.1f sn", u.path, sure)
            return self._gonder(kod, govde, "application/json; charset=utf-8", etiket)
        yol = (UI / (u.path.lstrip("/") or "index.html")).resolve()
        if not yol.is_relative_to(UI) or not yol.is_file():
            return self._gonder(404, "Bulunamadı".encode(), "text/plain; charset=utf-8")
        tur = mimetypes.guess_type(yol.name)[0] or "application/octet-stream"
        if tur.startswith("text/") or tur.endswith("javascript"):
            tur += "; charset=utf-8"
        govde = yol.read_bytes()
        if yol.name == "index.html" and okul.acik():  # arayüz ilk çizimden önce bilsin
            govde = govde.replace(b"<html ", b'<html data-okul="1" ', 1)
        if yol.name == "index.html" and ANDROID:
            govde = govde.replace(b"<html ", b'<html data-android="1" ', 1).replace(b"width=device-width", b"viewport-fit=cover, width=device-width", 1)
            govde = govde.replace(b"</head>", b'<link rel="stylesheet" href="android.css">\n<script src="android.js"></script>\n</head>', 1)
        self._gonder(200, govde, tur, '"' + hashlib.blake2b(govde, digest_size=12).hexdigest() + '"')

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
            self.close_connection = True  # pencere kapanırken yarım kalan istekler
        except Exception:  # beklenmeyen hata: sessizce kaybolmasın, günlüğe yazılsın
            self.close_connection = True
            gunluk.exception("İstek işlenemedi: %s", getattr(self, "path", "?"))
            raise
        finally:
            db_birak()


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
    if not surum.GITHUB_DEPO or okul.acik() or ANDROID:  # telefonda güncellemeyi mağaza yapar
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


_isindi = [False]


def isit():
    """Anlam modelini arka planda yükler. Rehber ya da Beyit sayfası açılınca çağrılır; yalnız sözlük kullanan biri için
    model (~600 MB) hiç yüklenmez."""
    if not _isindi[0] and anlam.hazir():
        _isindi[0] = True
        threading.Thread(target=_isit, daemon=True).start()
    return {"anlamsal": anlam.hazir()}


ROTALAR["/api/isit"] = lambda p: isit()


def _isit():
    try:
        anlam.kodla(["ısınma"])
        anlam._yukle_vektor()
        gunluk.info("Anlamsal model yüklendi")
    except Exception:
        gunluk.exception("Anlamsal model yüklenemedi; Rehber kural tabanlı çalışacak")
        anlam.devre_disi()


def _hazirla():
    """Ana sayfanın, arama kutusunun ve sık açılan sayfaların verisini arka planda hazırlar (yaklaşık 1 sn)."""
    try:
        for yol in ("/api/gunun", "/api/istatistik"):
            yanit(yol, {})
        arama._osm_havuz(db())
        oneri.isit(db())
        for yol in ("/api/yazarlar", "/api/sanatlar", "/api/kaynaklar"):
            yanit(yol, {})
        bellek.derlem(db()).yazar_sayimlari()
    except Exception:  # veritabanı yoksa ya da eski sürümse uçlar hatayı kendileri bildirir
        gunluk.exception("Açılış hazırlığı tamamlanamadı")
    finally:
        db_birak()


def olustur(port=0, soket=None):
    """Sunucuyu oluşturur (port=0: boş bir bağlantı noktası seçilir; soket: zaten dinleyen bağlantı noktası kullanılır).
    serve_forever() çağıran tarafa kalır."""
    if soket is None:
        sunucu = Sunucu(("127.0.0.1", port), Isleyici)
    else:
        sunucu = Sunucu(soket.getsockname(), Isleyici, bind_and_activate=False)
        sunucu.socket.close()
        sunucu.socket = soket
        sunucu.server_name, sunucu.server_port = soket.getsockname()
    threading.Thread(target=_hazirla, daemon=True).start()
    if not anlam.hazir():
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
