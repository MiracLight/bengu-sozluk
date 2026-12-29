"""Bengü — anlamsal (vektör) arama.

Model: intfloat/multilingual-e5-base (MIT lisansı), int8 ONNX sürümü (Xenova dönüşümü), ~280 MB.
Yoksa daha küçük multilingual-e5-small (~118 MB) kullanılır. BENGU_MODEL ortam değişkeniyle seçilebilir.
Model yalnızca metinleri anlamlarına göre vektöre çevirir; metin ÜRETMEZ. Sonuçlar daima sözlükteki
kayıtlı tanımlar ve beyitlerdir.

Kullanım isteğe bağlıdır: numpy / onnxruntime / tokenizers ya da model dosyası yoksa `hazir()` False döner
ve uygulama anlamsal arama olmadan çalışmaya devam eder.
"""
import os
import threading
from pathlib import Path

_kilit = threading.RLock()

KOK = Path(__file__).resolve().parent.parent
MODELLER = ("e5-base", "e5-small")  # tercih sırası
MODEL_ADI = MODEL_DIZINI = VEKTOR_DOSYASI = None


def sec(ad=None):
    """Kullanılacak modeli seçer: verilen ad, BENGU_MODEL ya da dosyası bulunan ilk model."""
    global MODEL_ADI, MODEL_DIZINI, VEKTOR_DOSYASI, _model, _vektor
    with _kilit:
        if not ad:
            ad = os.environ.get("BENGU_MODEL") or next(
                (m for m in MODELLER if (KOK / "modeller" / m / "model_quantized.onnx").exists()
                 and _vektor_yolu(m).exists()), MODELLER[-1])
        MODEL_ADI, MODEL_DIZINI, VEKTOR_DOSYASI = ad, KOK / "modeller" / ad, _vektor_yolu(ad)
        _model = _vektor = None
    return ad


def _vektor_yolu(ad):
    yol = KOK / "veri" / f"vektor-{ad}.npz"
    if ad == "e5-small" and not yol.exists():
        return KOK / "veri" / "vektor.npz"  # 1.0 sürümünün dosya adı
    return yol

_model = None
_vektor = None
_dis = None  # Android: (model yükleyici, vektör yükleyici); dosyalar uygulama paketinin içinden okunur


def disaridan(ad, model, vektor):
    """Modeli ve dizini `modeller/` ve `veri/` yerine verilen işlevler yükler (android/…/bengu_android.py).
    model(): (bölücü, oturum, girdi adları); vektor(): _yukle_vektor'ün sözlüğü."""
    global _dis, MODEL_ADI, _model, _vektor
    with _kilit:
        _dis, MODEL_ADI, _model, _vektor = (model, vektor), ad, None, None


def _yukle_model():
    global _model
    with _kilit:
     if _model is None and _dis:
        _model = _dis[0]()
     if _model is None:
        import numpy as np  # noqa: F401
        import onnxruntime as ort
        from tokenizers import Tokenizer
        tok = Tokenizer.from_file(str(MODEL_DIZINI / "tokenizer.json"))
        tok.enable_truncation(max_length=128)
        tok.enable_padding(pad_id=1, pad_token="<pad>")
        secenek = ort.SessionOptions()
        secenek.intra_op_num_threads = is_parcacigi()
        # Bellek havuzu kapalı: uzun metinlerden sonra ayrılan bellek geri verilir
        secenek.enable_cpu_mem_arena = False
        dosya, saglayici = MODEL_DIZINI / "model_quantized.onnx", ["CPUExecutionProvider"]
        try:  # dosyadan okununca modelin ikinci bir kopyası (~270 MB) bellekte kalmaz
            oturum = ort.InferenceSession(str(dosya), secenek, providers=saglayici)
        except Exception:  # noqa: BLE001 - açılamayan yol (ör. çok uzun Windows yolu): model bayt olarak verilir
            oturum = ort.InferenceSession(dosya.read_bytes(), secenek, providers=saglayici)
        _model = (tok, oturum, {i.name for i in oturum.get_inputs()})
    return _model


def is_parcacigi():
    """Ayarlar'daki değer (0 = otomatik: çekirdek sayısına göre en çok 4)."""
    try:
        from . import yapay
        n = int(yapay.oku().get("is_parcacigi") or 0)
    except Exception:  # noqa: BLE001 - ayar okunamazsa varsayılan
        n = 0
    return n if n > 0 else max(1, min(4, os.cpu_count() or 1))


def model_sifirla():
    """İş parçacığı ayarı değişince model bir sonraki kullanımda yeni ayarla yüklenir."""
    global _model
    with _kilit:
        _model = None


def kodla(metinler, tur="passage", parti=64):
    """Metinleri birim uzunluklu vektörlere çevirir. e5 modeli 'query: ' / 'passage: ' önekleri ister."""
    import numpy as np
    tok, oturum, girdiler = _yukle_model()
    # Benzer uzunluktaki metinler aynı partiye girsin: her parti en uzun metne göre doldurulduğu için
    # karışık sırada boşa dolgu (pad) hesaplanıyordu. Sonuç sırası en sonda geri çevrilir; vektörler aynıdır.
    sira = sorted(range(len(metinler)), key=lambda j: len(metinler[j]))
    metinler = [metinler[j] for j in sira]
    out = []
    for i in range(0, len(metinler), parti):
        kodlar = tok.encode_batch([f"{tur}: {m}" for m in metinler[i:i + parti]])
        ids = np.array([k.ids for k in kodlar], dtype=np.int64)
        maske = np.array([k.attention_mask for k in kodlar], dtype=np.int64)
        besle = {"input_ids": ids, "attention_mask": maske}
        if "token_type_ids" in girdiler:
            besle["token_type_ids"] = np.zeros_like(ids)
        gizli = oturum.run(None, besle)[0]  # (n, uzunluk, boyut)
        m = maske[..., None].astype(np.float32)
        v = (gizli * m).sum(1) / np.clip(m.sum(1), 1e-9, None)  # ortalama havuzlama
        v /= np.linalg.norm(v, axis=1, keepdims=True)
        out.append(v.astype(np.float32))
    if not out:
        return np.zeros((0, 768 if MODEL_ADI == "e5-base" else 384), dtype=np.float32)
    sonuc = np.empty((len(sira), out[0].shape[1]), dtype=np.float32)
    sonuc[np.array(sira)] = np.vstack(out)
    return sonuc


_kapali = [False]


def devre_disi():
    """Model yüklenemezse çağrılır: uygulama anlamsal arama olmadan devam eder."""
    _kapali[0] = True


def hazir():
    if _kapali[0]:
        return False
    if _dis:
        return True
    try:
        import numpy  # noqa: F401
        import onnxruntime  # noqa: F401
        import tokenizers  # noqa: F401
    except ImportError:
        return False
    return (MODEL_DIZINI / "model_quantized.onnx").exists() and VEKTOR_DOSYASI.exists()


def nicele(v):
    """Birim vektörleri dizinde saklanan int8 biçimine çevirir: (vektörler, satır ölçekleri). Bellek ve disk float16'nın yarısıdır."""
    import numpy as np
    olcek = np.abs(v).max(1).astype(np.float32) / 127
    olcek[olcek == 0] = 1
    return np.rint(v / olcek[:, None]).astype(np.int8), olcek


def _esle(yol, ad):
    """npz içindeki sıkıştırılmamış diziyi okumadan belleğe eşler: yalnız kullanılan sayfalar yüklenir, bellek daralınca
    işletim sistemi onları geri alabilir."""
    import struct
    import zipfile
    import numpy as np
    with zipfile.ZipFile(yol) as z:
        bilgi = z.getinfo(ad + ".npy")
        if bilgi.compress_type != zipfile.ZIP_STORED:
            return np.load(yol)[ad]
    with open(yol, "rb") as f:
        f.seek(bilgi.header_offset)
        ad_boyu, ek_boyu = struct.unpack("<HH", f.read(30)[26:30])
        f.seek(bilgi.header_offset + 30 + ad_boyu + ek_boyu)
        surum = np.lib.format.read_magic(f)
        oku = np.lib.format.read_array_header_1_0 if surum == (1, 0) else np.lib.format.read_array_header_2_0
        sekil, fortran, tur = oku(f)
        return np.memmap(yol, dtype=tur, mode="r", offset=f.tell(), shape=sekil, order="F" if fortran else "C")


def _yukle_vektor():
    global _vektor
    with _kilit:
     if _vektor is None and _dis:
        _vektor = _dis[1]()
     if _vektor is None:
        import numpy as np
        d = np.load(VEKTOR_DOSYASI)
        _vektor = {a: d[a] for a in ("kayit_id", "satir_id", "kayit_olcek", "satir_olcek") if a in d}
        for a in ("kayit_v", "satir_v"):
            _vektor[a] = _esle(VEKTOR_DOSYASI, a)
    return _vektor


_DILIM = 8192  # çarpım dilim dilim yapılır: bütün dizinin float32 kopyası (709 MB) bellekte tutulmaz


def _puanla(v, hedef, q, yer=None):
    """Dizindeki vektörlerin q ile benzerliği. yer: yalnız bu satırlar (artan sırada)."""
    import numpy as np
    mat, olcek = v[f"{hedef}_v"], v.get(f"{hedef}_olcek")
    n = len(mat) if yer is None else len(yer)
    puan = np.empty(n, dtype=np.float32)
    for i in range(0, n, _DILIM):
        dilim = slice(i, i + _DILIM) if yer is None else yer[i:i + _DILIM]
        puan[i:i + _DILIM] = mat[dilim].astype(np.float32) @ q
    if olcek is not None:
        puan *= olcek if yer is None else olcek[yer]
    return puan


def benzer(sorgu, hedef="kayit", n=40, aday=None):
    """Sorguya anlamca en yakın kayıt / satır kimlikleri ve benzerlik puanları.
    aday: yalnız bu kimlikler arasında ara (ör. süzgeçten geçmiş kayıtlar)."""
    import numpy as np
    v = _yukle_vektor()
    ids, yer = v[f"{hedef}_id"], None
    q = kodla([sorgu], "query")[0]
    if aday is not None:
        yer = np.flatnonzero(np.isin(ids, np.fromiter(aday, dtype=ids.dtype)))
        ids = ids[yer]
        if not len(ids):
            return []
    puan = _puanla(v, hedef, q, yer)
    k = min(n, len(puan))
    en = np.argpartition(-puan, k - 1)[:k]
    en = en[np.argsort(-puan[en])]
    return [(int(ids[i]), float(puan[i])) for i in en]


def benzer_kimlik(kimlikler, hedef="satir", n=40):
    """Dizindeki kayıt / satırlara (kimlikleriyle) en yakın öteki kayıtlar. Model gerekmez: vektörler dizindedir."""
    import numpy as np
    v = _yukle_vektor()
    ids, olcek = v[f"{hedef}_id"], v.get(f"{hedef}_olcek")
    yer = np.flatnonzero(np.isin(ids, np.fromiter(kimlikler, dtype=ids.dtype)))
    if not len(yer):
        return []
    secili = v[f"{hedef}_v"][yer].astype(np.float32)
    q = (secili if olcek is None else secili * olcek[yer][:, None]).mean(0)
    puan = _puanla(v, hedef, q / (np.linalg.norm(q) or 1))
    puan[yer] = -1
    k = min(n, len(puan))
    en = np.argpartition(-puan, k - 1)[:k]
    return [(int(ids[i]), float(puan[i])) for i in en[np.argsort(-puan[en])]]


sec()
