"""Bengü Android — anlam modelinin metin bölücüsü (XLM-R / Unigram), yalnız standart kitaplıkla.

Masaüstünde bu işi Hugging Face `tokenizers` paketi yapar; Android için derlenmişi yok. Parça listesi (250.002 parça)
belleğe alınmaz, küçük bir SQLite dosyasından sorulur (android/araclar/hazirla.py üretir): bir soru için birkaç yüz
sorgu yeter. Sonuçlar android/testler/bolucu_testi.py ile asıl bölücüyle karşılaştırılır.
"""
import re
import sqlite3
import unicodedata

BAS, SON, BILINMEYEN = 0, 2, 3
_ALT_CIZGI = "\u2581"
_BOSLUK = re.compile(r"\s+")
_ATILAN = re.compile("[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f-\u009f\u00ad\u200b\u200e\u200f\ufeff]")


def duzle(metin):
    """Modelin eğitildiği harf düzeni: NFKC, tek boşluk, görünmez denetim karakterleri yok."""
    return _BOSLUK.sub(" ", unicodedata.normalize("NFKC", _ATILAN.sub("", metin)))


class Bolucu:
    def __init__(self, dosya):
        # Aynı nesne farklı iş parçacıklarından sırayla kullanılır (anlam._kilit yükler, çağrılar kilitlenir)
        self._db = sqlite3.connect(f"file:{dosya}?mode=ro&immutable=1", uri=True, check_same_thread=False)
        self._en_uzun, self._en_az = self._db.execute("SELECT en_uzun, en_az FROM bilgi").fetchone()

    def _parcalar(self, metin):
        adaylar = {metin[i:j] for i in range(len(metin)) for j in range(i + 1, min(len(metin), i + self._en_uzun) + 1)}
        adaylar, bulunan = list(adaylar), {}
        for i in range(0, len(adaylar), 500):
            dilim = adaylar[i:i + 500]
            for p, no, puan in self._db.execute(f"SELECT parca, id, puan FROM parca WHERE parca IN ({','.join('?' * len(dilim))})", dilim):
                bulunan[p] = (no, puan)
        return bulunan

    def bol(self, metin, en_cok=128):
        """Metnin parça numaraları (baş ve son işaretiyle, en çok `en_cok` tane)."""
        metin = _ALT_CIZGI + duzle(metin).replace(" ", _ALT_CIZGI)
        metin = metin[:en_cok * self._en_uzun]
        sozluk, n = self._parcalar(metin), len(metin)
        bilinmeyen = self._en_az - 10
        puan, geri = [0.0] + [float("-inf")] * n, [None] * (n + 1)
        for i in range(n):  # en yüksek puanlı bölünüş (Viterbi)
            tek = False
            for j in range(i + 1, min(n, i + self._en_uzun) + 1):
                k = sozluk.get(metin[i:j])
                if k:
                    tek |= j == i + 1
                    if puan[i] + k[1] > puan[j]:
                        puan[j], geri[j] = puan[i] + k[1], (i, k[0])
            if not tek and puan[i] + bilinmeyen > puan[i + 1]:
                puan[i + 1], geri[i + 1] = puan[i] + bilinmeyen, (i, BILINMEYEN)
        nolar, j = [], n
        while j:
            i, no = geri[j]
            if not (no == BILINMEYEN and nolar and nolar[-1] == BILINMEYEN):  # yan yana bilinmeyenler tek parça sayılır
                nolar.append(no)
            j = i
        return [BAS, *nolar[::-1][:en_cok - 2], SON]
