"""Bengü — internet katmanı: aynı anda birçok kaynağa sorma, hız sınırına uyma, akışlı yanıt okuma.

Yalnız Python standart kitaplığı. Üç işi var:
  * getir / getir_json / akis_satirlari: tek bağlantı noktası (ortak TLS ayarı, tanıtım başlığı, gzip, hız sınırı).
    Wikimedia siteleri birlikte sayılır: aynı anda en çok 3 istek (Wikimedia'nın önerisi). 429 gelirse sunucunun
    istediği kadar beklenir; bekleme uzunsa o süre boyunca o kaynağa hiç sorulmaz.
  * Yaris: işleri aynı anda başlatır, sonuçları BİTTİKÇE verir. İş parçacıkları "daemon"dur: yavaş bir site
    uygulamanın kapanmasını bekletmez.
Buradan dışarıya ne gönderileceğine karar verilmez; onu çağıranlar belirler (yalnız aranan kelime / dize).
"""
import gzip
import json
import queue
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import surum

from . import okul

# Wikimedia kuralı: iletişim adresi içeren tanıtım başlığı (yoksa dakikada 10 istekle sınırlanıyor, varsa 200)
UA = f"Bengu-sozluk/{surum.SURUM} (acik kaynakli egitim sozlugu; https://github.com/MiracLight/bengu-sozluk)"
ZAMAN = 8            # bir isteğin en uzun bağlantı / okuma beklemesi (sn)
KISA_BEKLEME = 4     # 429'da bundan kısa bekleme istenirse beklenip bir kez daha denenir
_WIKIMEDIA = (".wikipedia.org", ".wiktionary.org", ".wikiquote.org", ".wikisource.org", "www.wikidata.org")

_kilit = threading.Lock()
_ara = {"acici": None}
_sinir = {"wikimedia": threading.BoundedSemaphore(3)}
_bekleme = {}        # grup -> bu zamandan önce istek gönderme


class Yogun(Exception):
    """Kaynak hız sınırı koydu; süresi dolana kadar sorulmuyor."""


def _grup(url):
    alan = urllib.parse.urlparse(url).netloc.lower()
    return "wikimedia" if alan.endswith(_WIKIMEDIA) else alan


def _acici():
    """Ortak açıcı: sertifika deposu her istekte yeniden okunmasın. Sistemin vekil sunucu ayarına uyar."""
    with _kilit:
        if _ara["acici"] is None:
            _ara["acici"] = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ssl.create_default_context()))
        return _ara["acici"]


def _bekleme_suresi(hata):
    try:
        return max(1.0, float(hata.headers.get("Retry-After")))
    except (TypeError, ValueError, AttributeError):
        return 5.0


def _ac(istek, zaman):
    """İsteği gönderir; 429 / 503'te kısa bekleme istenirse bir kez daha dener, uzunsa kaynağı dinlendirir."""
    if okul.acik():
        raise okul.Kapali("Okul kipi açık: internet kullanılmıyor.")
    grup = _grup(istek.full_url)
    for deneme in (1, 2):
        kalan = _bekleme.get(grup, 0) - time.monotonic()
        if kalan > KISA_BEKLEME:
            raise Yogun(grup)
        if kalan > 0:
            time.sleep(kalan)
        try:
            return _acici().open(istek, timeout=zaman)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503):
                raise
            sure = _bekleme_suresi(e)
            e.close()
            _bekleme[grup] = time.monotonic() + sure
            if deneme == 2 or sure > KISA_BEKLEME:
                raise Yogun(grup) from None


def _istek(url, veri=None, basliklar=None):
    b = {"User-Agent": UA, "Accept-Encoding": "gzip"}
    if veri is not None:
        veri = json.dumps(veri).encode("utf-8")
        b["Content-Type"] = "application/json"
    b.update(basliklar or {})
    return urllib.request.Request(url, data=veri, headers=b, method="POST" if veri is not None else "GET")


def getir(url, veri=None, basliklar=None, zaman=ZAMAN, azami=12_000_000):
    """(içerik baytları, başlıklar). veri verilirse JSON olarak POST edilir."""
    sinir = _sinir.get(_grup(url))
    if sinir:
        sinir.acquire()
    try:
        with _ac(_istek(url, veri, basliklar), zaman) as r:
            ham = r.read(azami)
            if (r.headers.get("Content-Encoding") or "").lower() == "gzip":
                ham = gzip.decompress(ham)
            return ham, r.headers
    finally:
        if sinir:
            sinir.release()


def getir_json(url, veri=None, basliklar=None, zaman=ZAMAN):
    return json.loads(getir(url, veri, basliklar, zaman)[0].decode("utf-8", "replace"))


def akis_satirlari(url, veri, basliklar=None, zaman=25):
    """Sunucunun parça parça gönderdiği yanıtı (SSE) satır satır verir. Üreteç kapatılınca bağlantı da kapanır."""
    b = {"Accept": "text/event-stream", "Accept-Encoding": "identity", **(basliklar or {})}
    with _ac(_istek(url, veri, b), zaman) as r:
        for satir in r:
            yield satir.decode("utf-8", "replace").rstrip("\r\n")


class Yaris:
    """İşleri aynı anda çalıştırır; al() biten ilk işi (ya da akışın yeni parçasını) verir."""

    def __init__(self):
        self.kuyruk = queue.Queue()
        self.bekleyen = {}
        self.birakilan = set()
        self.iptal = threading.Event()

    def baslat(self, ad, islev):
        """Tek sonuç veren iş: al() → (ad, "tamam", sonuç) ya da (ad, "hata", istisna)."""
        def calis():
            try:
                self.kuyruk.put((ad, "tamam", islev()))
            except Exception as e:  # noqa: BLE001 — bir kaynağın hatası ötekileri durdurmaz
                self.kuyruk.put((ad, "hata", e))
        self._calistir(ad, calis)

    def baslat_akis(self, ad, uretec):
        """Parça parça sonuç veren iş (üreteç döndüren işlev): önce (ad, "parca", x)…, sonunda (ad, "tamam", None)."""
        def calis():
            u = None
            try:
                u = uretec()
                for x in u:
                    if self.iptal.is_set() or ad in self.birakilan:
                        return
                    self.kuyruk.put((ad, "parca", x))
                self.kuyruk.put((ad, "tamam", None))
            except Exception as e:  # noqa: BLE001
                self.kuyruk.put((ad, "hata", e))
            finally:
                if u is not None and hasattr(u, "close"):
                    u.close()  # sayfadan çıkıldıysa bağlantı açık kalmasın
        self._calistir(ad, calis)

    def _calistir(self, ad, calis):
        self.bekleyen[ad] = time.monotonic()
        threading.Thread(target=calis, daemon=True, name=f"ag-{ad}").start()

    def al(self, sure):
        """(ad, durum, değer) ya da süre dolduysa None."""
        try:
            olay = self.kuyruk.get(timeout=max(0.0, sure))
        except queue.Empty:
            return None
        if olay[1] != "parca":
            self.bekleyen.pop(olay[0], None)
        return olay

    def birak(self, *adlar):
        """Artık gerekmeyen akışlar: bir sonraki parçada bağlantıları kapanır, sonuçları beklenmez."""
        for ad in adlar:
            self.birakilan.add(ad)
        for ad in adlar:
            self.bekleyen.pop(ad, None)

    def kapat(self):
        self.iptal.set()
