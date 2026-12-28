"""Bengü — veritabanı bağlantı havuzu ve yanıt önbelleği.

Havuz: her istek için yeni SQLite bağlantısı açmak yerine boşta duran bağlantı yeniden kullanılır; böylece SQLite'ın sayfa
önbelleği ve derlenmiş sorguları istekler arasında sıcak kalır.
Önbellek: veritabanı salt okunur olduğundan aynı isteğin yanıtı hiç değişmez; hazır yanıt bellekte tutulur. Aynı anda gelen
eş istekler tek kez hesaplanır, diğerleri ilkinin sonucunu bekler.
"""
import hashlib
import threading
from collections import OrderedDict


class Havuz:
    """Boştaki bağlantıları saklar. al() ile alınan bağlantı iş bitince birak() ile geri verilir."""

    def __init__(self, ac, en_cok=8):
        self._ac, self._en_cok = ac, en_cok
        self._bos, self._kilit = [], threading.Lock()
        self._eski = set()  # bosalt() sırasında kullanımda olan bağlantılar: dönünce kapatılır
        self._disarida = set()

    def al(self):
        with self._kilit:
            db = self._bos.pop() if self._bos else None
            if db is not None:
                self._disarida.add(id(db))
                return db
        db = self._ac()
        with self._kilit:
            self._disarida.add(id(db))
        return db

    def birak(self, db):
        with self._kilit:
            self._disarida.discard(id(db))
            eski = id(db) in self._eski
            self._eski.discard(id(db))
            if not eski and len(self._bos) < self._en_cok:
                self._bos.append(db)
                return
        db.close()

    def bosalt(self):
        """Bağlantıların kuruluşu değişti (okul kipi açıldı ya da kapandı): eskileri bir daha kullanılmaz."""
        with self._kilit:
            bos, self._bos = self._bos, []
            self._eski |= self._disarida
        for db in bos:
            db.close()


class Onbellek:
    """Bayt sınırlı, en eski kullanılanı atan (LRU) yanıt önbelleği."""

    def __init__(self, en_cok_bayt=32 * 1024 * 1024):
        self._sinir, self._boy = en_cok_bayt, 0
        self._d, self._kilit = OrderedDict(), threading.Lock()
        self._isleyen = {}  # anahtar -> hesaplanmakta olan yanıtın olayı
        self.isabet = self.hesap = 0

    def al(self, anahtar, uret):
        """(gövde, etiket) döndürür; yoksa uret() ile hesaplar. uret() None döndürürse ya da hata verirse saklanmaz."""
        while True:
            with self._kilit:
                if anahtar in self._d:
                    self._d.move_to_end(anahtar)
                    self.isabet += 1
                    return self._d[anahtar]
                olay = self._isleyen.get(anahtar)
                if olay is None:
                    olay = self._isleyen[anahtar] = threading.Event()
                    break
            olay.wait()  # başka bir istek aynı yanıtı hesaplıyor; o başarısız olursa döngü yeniden dener
        try:
            govde = uret()
            if govde is None:
                return None
            deger = (govde, '"' + hashlib.blake2b(govde, digest_size=12).hexdigest() + '"')
            with self._kilit:
                self.hesap += 1
                if len(govde) * 4 <= self._sinir:
                    self._d[anahtar] = deger
                    self._boy += len(govde)
                while self._boy > self._sinir:
                    _, (eski, _) = self._d.popitem(last=False)
                    self._boy -= len(eski)
            return deger
        finally:
            with self._kilit:
                self._isleyen.pop(anahtar, None)
            olay.set()

    def bosalt(self):
        with self._kilit:
            self._d.clear()
            self._boy = 0
