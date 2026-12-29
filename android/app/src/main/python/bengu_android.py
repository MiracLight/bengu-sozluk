"""Bengü Android — sözlük motorunu telefonda kurar ve başlatır (Motor.kt çağırır).

Masaüstündeki `sunucu.py` olduğu gibi çalışır: arayüzü ve sözlüğü yalnız 127.0.0.1'e sunar, WebView onu açar.
Telefonda 127.0.0.1'e öteki uygulamalar da ulaşabildiği için her istekte bu açılışa özgü bir anahtar çerezi aranır.
"""
import datetime
import json
import logging
import logging.handlers
import lzma
import os
import secrets
import shutil
import sys
import threading
import zipfile
from pathlib import Path

SABIT_PORT = 47821  # arayüzün tarayıcı deposu adrese bağlıdır: değişmesin
PAY = 60_000_000    # kurulumdan sonra telefonda kalması gereken boş yer (bayt)
gunluk = logging.getLogger("bengu")


class YerYok(OSError):
    pass


def _ac(paket, ad):
    """Paketin içindeki sıkıştırılmamış dosya: (açık dosya, başlangıç, boy)."""
    fd, bas, boy = paket.ac(ad)
    return os.fdopen(int(fd), "rb"), int(bas), int(boy)


def _oku(paket, ad):
    f, bas, boy = _ac(paket, ad)
    with f:
        f.seek(bas)
        return f.read(boy)


def kur(paket, kok, ilerle):
    """Uygulama dosyalarını ve sözlüğü (yalnız değiştiyse) telefona açar. Yarım kalan kurulum bir sonraki açılışta baştan yapılır."""
    bilgi = json.loads(_oku(paket, "bilgi.json"))
    kok = Path(kok)
    kok.mkdir(parents=True, exist_ok=True)
    uygulama, sozluk = kok / f"uygulama-{bilgi['uygulama']}", kok / f"sozluk-{bilgi['sozluk']}.db"
    if not sozluk.exists():
        for p in kok.glob("*.yeni"):
            p.unlink()
        if shutil.disk_usage(kok).free < bilgi["sozluk_boy"] + PAY:
            for p in kok.glob("sozluk-*.db"):  # yer darsa eski sözlük önce silinir
                p.unlink()
        bos = shutil.disk_usage(kok).free
        if bos < bilgi["sozluk_boy"] + PAY:
            raise YerYok(f"{(bilgi['sozluk_boy'] + PAY - bos) // 1_000_000 + 1}")
        f, bas, boy = _ac(paket, "sozluk.xz")
        coz, gecici, kalan = lzma.LZMADecompressor(), sozluk.with_suffix(".yeni"), boy
        with f, open(gecici, "wb") as h:
            f.seek(bas)
            while kalan and (parca := f.read(min(1 << 20, kalan))):
                kalan -= len(parca)
                h.write(coz.decompress(parca))
                ilerle.ilerle(int(100 * (boy - kalan) / boy))
            h.flush()
            os.fsync(h.fileno())
        if not coz.eof or gecici.stat().st_size != bilgi["sozluk_boy"]:
            gecici.unlink()
            raise OSError("Sözlük dosyası eksik ya da bozuk")
        gecici.replace(sozluk)
    if not uygulama.exists():
        gecici = kok / "uygulama.gecici"
        shutil.rmtree(gecici, ignore_errors=True)
        f, bas, boy = _ac(paket, "uygulama.zip")
        with f:
            f.seek(bas)
            (kok / "uygulama.zip.yeni").write_bytes(f.read(boy))
        with zipfile.ZipFile(kok / "uygulama.zip.yeni") as z:
            z.extractall(gecici)
        (kok / "uygulama.zip.yeni").unlink()
        gecici.replace(uygulama)
    for p in kok.iterdir():
        if p not in (uygulama, sozluk):
            shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink()
    return bilgi, uygulama, sozluk


class _Kod:
    def __init__(self, ids, boy):
        self.ids = ids + [1] * (boy - len(ids))
        self.attention_mask = [1] * len(ids) + [0] * (boy - len(ids))


class _Bolucu:
    """anlam.kodla'nın beklediği bölücü (tokenizers.Tokenizer yerine)."""

    def __init__(self, dosya):
        import bengu_bolucu
        self._b = bengu_bolucu.Bolucu(dosya)

    def encode_batch(self, metinler):
        l = [self._b.bol(m) for m in metinler]
        boy = max(map(len, l))
        return [_Kod(x, boy) for x in l]


class _Oturum:
    """anlam.kodla'nın beklediği model oturumu (onnxruntime.InferenceSession yerine): ONNX Runtime'ın Android kitaplığı (Model.kt)."""

    def __init__(self, model):
        self._m = model

    def run(self, _, besle):
        import numpy as np
        ids = besle["input_ids"]
        cikti = bytes(self._m.calistir(ids.astype("<i8").tobytes(), besle["attention_mask"].astype("<i8").tobytes(), ids.shape[0], ids.shape[1]))
        return [np.frombuffer(cikti, dtype="<f4").reshape(ids.shape[0], ids.shape[1], -1)]


def _anlam_kur(paket, uygulama, bilgi):
    from cekirdek import anlam, rehber
    v = bilgi["vektor"]

    def model():
        return _Bolucu(uygulama / "veri" / "parca.db"), _Oturum(paket.model(anlam.is_parcacigi())), {"input_ids", "attention_mask"}

    def dizin():
        import numpy as np
        f, bas, _ = _ac(paket, "vektor.bin")
        with f:  # np.memmap dosyanın kendi kopyasını tutar
            d = {ad: np.memmap(f, dtype=tur, mode="r", offset=bas + yer, shape=tuple(sekil)) for ad, (tur, sekil, yer) in v["alanlar"].items()}
        d = {ad: x if ad in ("kayit_v", "satir_v") else np.array(x) for ad, x in d.items()}
        rehber._yazar_vektor[(anlam.MODEL_ADI, len(v["yazarlar"]))] = (v["yazarlar"], d.pop("yazar_v"))
        return d

    anlam.disaridan(v["model"], model, dizin)


def _gunluk_kur(klasor):
    klasor.mkdir(parents=True, exist_ok=True)
    gunluk.setLevel(logging.INFO)
    dosya = logging.handlers.RotatingFileHandler(klasor / "gunluk.txt", maxBytes=500_000, backupCount=1, encoding="utf-8")
    dosya.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    gunluk.addHandler(dosya)
    ekran = logging.StreamHandler(sys.stdout)  # logcat
    ekran.setFormatter(logging.Formatter("bengu: %(message)s"))
    gunluk.addHandler(ekran)


def baslat(paket, kok, kullanici, ilerle, anlamli):
    """Kurar ve sunucuyu başlatır. Döner: JSON {"adres", "anahtar"}. anlamli: telefonun belleği anlam modeline yetiyor mu."""
    anahtar = secrets.token_urlsafe(24)
    os.environ.update(LOCALAPPDATA=kullanici, BENGU_PLATFORM="android", BENGU_ERISIM=anahtar)
    _gunluk_kur(Path(kullanici) / "Bengu")
    try:
        bilgi, uygulama, sozluk = kur(paket, kok, ilerle)
        ilerle.ilerle(100)
        sys.path.insert(0, str(uygulama))
        threading.stack_size(4 << 20)  # Android'de iş parçacığı yığını 1 MB'tır; derin düzenli ifadeler için az
        import sunucu
        from cekirdek import anlam, arama
        arama.VERITABANI = sozluk
        if anlamli:
            _anlam_kur(paket, uygulama, bilgi)
        else:
            anlam.devre_disi()
        try:
            srv = sunucu.olustur(SABIT_PORT)
        except OSError:  # nokta dolu (çok seyrek): boş bir nokta
            srv = sunucu.olustur(0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
    except Exception:
        gunluk.exception("Sözlük başlatılamadı")
        raise
    gunluk.info("Sunucu hazır (%s)", bilgi["surum"])
    return json.dumps({"adres": f"http://127.0.0.1:{srv.server_address[1]}", "anahtar": anahtar})


def gunun_kelimeleri(gun_sayisi=21):
    """Ana ekran aracı için gelecek günlerin kelimeleri: {gün: {baslik, osmanli, anlam}} (JSON). Uygulama açılmadan da yenilensin diye."""
    from cekirdek import arama
    db, bugun, cikti = arama.baglan(), datetime.date.today(), {}
    try:
        for i in range(gun_sayisi):
            gun = bugun + datetime.timedelta(days=i)
            k = arama.gunun_kelimesi(db, gun)
            if not k:
                continue
            kayit = next((x for x in k["kayitlar"] if x["tur"] != "özel ad" and x["anlamlar"]), k["kayitlar"][0])
            cikti[gun.isoformat()] = {"baslik": k["baslik"], "osmanli": next((x["osmanli"] for x in k["kayitlar"] if x["osmanli"]), "") or "",
                                      "anlam": kayit["anlamlar"][0]["metin"] if kayit["anlamlar"] else ""}
    finally:
        db.close()
    return json.dumps(cikti, ensure_ascii=False)


def oztest():
    """Masaüstündeki öz testin aynısı, telefonda (yalnız sınama derlemesi; android/testler/sanal_telefon.py okur)."""
    import bengu_baslat
    return bool(bengu_baslat.oztest(gunluk))
