"""Bengü — çalışma araçları: Defterim özetleri ve Osmanlıca alıştırma soruları.

Alıştırmada yazılış, okunuş ve anlam aynı kayıttan gelmelidir (eş sesli kelimelerin Arap harfli yazılışı karışmasın):
  başlangıç: veri/derleme/alistirma.json — günümüzde de bilinen kelimeler (elle seçilmiş, sözlüklerle karşılaştırılmış)
  ileri:     Kanar lügatinden sözlüğe alınmış maddeler (başlık, yazılış ve anlam aynı lügat maddesinden)
  defter:    kullanıcının Defterim'ine eklediği, Arap harfli yazılışı bilinen maddeler
"""
import json
import random
import re
from pathlib import Path

from . import arama
from .normal import arap_normal, normal

BASLANGIC_DOSYA = Path(__file__).resolve().parent.parent / "veri" / "derleme" / "alistirma.json"
MODLAR = ("yazi", "yazim", "anlam")       # yazıyı oku · nasıl yazılır · anlamını bil
SEVIYELER = ("baslangic", "ileri", "defter")
_ARAP_YAZI = re.compile(r"^[\u0600-\u06FF\u200c ]+$")
_EN_COK_BASLIK = 300
_EN_UZUN_ANLAM = 90
_havuz = {}


def unut():
    _havuz.clear()


def _sik(anlam):
    """Kaynaklar arasındaki biçim farkı (büyük harf, sondaki nokta, uzunluk) doğru seçeneği ele vermesin."""
    anlam = (anlam or "").strip()
    if len(anlam) > _EN_UZUN_ANLAM:
        anlam = anlam[:_EN_UZUN_ANLAM].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"
    anlam = anlam.rstrip(".")
    return {"i": "İ", "ı": "I"}.get(anlam[:1], anlam[:1].upper()) + anlam[1:]


def _liste(basliklar):
    out, gorulen = [], set()
    for b in (basliklar or "").split("|"):
        b = b.strip()[:120]
        if b and b not in gorulen:
            gorulen.add(b)
            out.append(b)
    return out[:_EN_COK_BASLIK]


def ozet(db, basliklar):
    """Defterim listesi: her madde için yazılış ve ilk anlam. basliklar: "|" ile ayrılmış madde başları."""
    out = []
    for b in _liste(basliklar):
        m = arama.madde(db, b)
        if not m:
            out.append({"baslik": b, "yok": True})
            continue
        kayitlar = m["kayitlar"]
        osmanli = next((k["osmanli"] for k in kayitlar if k.get("osmanli")), None)
        anlamli = next((k for k in kayitlar if k["anlamlar"]), None)
        anlam = anlamli["anlamlar"][0]["metin"] if anlamli else None
        if not anlamli or anlamli["aciklama_dili"] != "tr":
            es = next((e for e in (m.get("yazilis") or []) if e.get("anlamlar")), None)
            if es:
                anlam = f"{es['baslik']}: {es['anlamlar'][0]}"
        ilk = anlamli or kayitlar[0]
        out.append({"baslik": b, "osmanli": osmanli, "anlam": anlam, "tur": ilk["tur"], "koken": ilk["koken"],
                    "ingilizce": bool(anlamli and anlamli["aciklama_dili"] == "en" and anlam == anlamli["anlamlar"][0]["metin"])})
    return out


def _baslangic():
    if "baslangic" not in _havuz:
        try:
            veri = json.loads(BASLANGIC_DOSYA.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            veri = []
        _havuz["baslangic"] = [{"baslik": b, "osmanli": o, "anlam": _sik(a)} for b, o, a in veri]
    return _havuz["baslangic"]


def _ileri(db):
    anahtar = ("ileri", db.execute("PRAGMA database_list").fetchone()[2] or id(db))
    if anahtar not in _havuz:
        out, gorulen = [], set()
        for r in db.execute("""SELECT k.baslik, k.osmanli, a.metin FROM kayit k JOIN anlam a ON a.kayit_id=k.id AND a.sira=(
                                   SELECT min(sira) FROM anlam WHERE kayit_id=k.id)
                               WHERE k.kaynak_id IN ('kanar','bengu-ozgun') AND k.tur='kelime' AND k.osmanli IS NOT NULL ORDER BY k.id"""):
            anlam = (r[2] or "").strip().rstrip(".")
            if not _ARAP_YAZI.match(r[1]) or not 2 < len(anlam) <= 70 or normal(r[0]) in gorulen or len(r[0]) > 18:
                continue
            gorulen.add(normal(r[0]))
            out.append({"baslik": r[0], "osmanli": r[1], "anlam": _sik(anlam)})
        _havuz[anahtar] = out
    return _havuz[anahtar]


def _defter(db, basliklar):
    out = []
    for o in ozet(db, basliklar):
        if o.get("osmanli") and o.get("anlam") and _ARAP_YAZI.match(o["osmanli"]) and not o.get("ingilizce"):
            out.append({"baslik": o["baslik"], "osmanli": o["osmanli"], "anlam": _sik(o["anlam"])})
    return out


def _ayni(a, b):
    """İki kayıttan biri ötekinin yerine doğru yanıt sayılabilir mi?"""
    return (arap_normal(a["osmanli"]) == arap_normal(b["osmanli"]) or normal(a["baslik"]) == normal(b["baslik"])
            or normal(a["anlam"]) == normal(b["anlam"]))


def _celdiriciler(soru, havuz, alan, rng, n=3):
    """Yanlış seçenekler, soruya benzeyen başka kayıtlardan: kelimelerde aynı harfle başlayan ve yakın uzunlukta,
    anlamlarda uzunluğu doğru yanıta yakın olanlar."""
    def ilk(x):
        return arap_normal(x["osmanli"])[:1] if alan == "osmanli" else normal(x["baslik"])[:1]
    uygun = [x for x in havuz if not _ayni(x, soru)]
    rng.shuffle(uygun)
    if alan == "anlam":
        uygun.sort(key=lambda x: abs(len(x["anlam"]) - len(soru["anlam"])))
        yakin, uygun = uygun[:25], uygun[25:]
    else:
        yakin = [x for x in uygun if ilk(x) == ilk(soru) and abs(len(x["baslik"]) - len(soru["baslik"])) <= 2]
    rng.shuffle(yakin)
    secilen = []
    for x in yakin + uygun:
        if all(not _ayni(x, y) and x[alan] != y[alan] for y in secilen):
            secilen.append(x)
            if len(secilen) == n:
                break
    return secilen


def alistirma(db, mod="yazi", seviye="baslangic", n=10, kelimeler="", rng=random):
    """n soruluk alıştırma. Her soruda dört seçenek; "dogru" doğru seçeneğin sırasıdır."""
    mod = mod if mod in MODLAR else "yazi"
    seviye = seviye if seviye in SEVIYELER else "baslangic"
    try:
        n = min(max(int(n), 1), 30)
    except (TypeError, ValueError):
        n = 10
    havuz = _defter(db, kelimeler) if seviye == "defter" else _ileri(db) if seviye == "ileri" else _baslangic()
    alan = {"yazi": "baslik", "yazim": "osmanli", "anlam": "anlam"}[mod]
    # Defterde az kelime varsa yanlış seçenekler genel havuzdan tamamlanır; anlam sorusunda uzun tanımlara denk seçenek için lügat de katılır
    secenek_havuzu = havuz
    if seviye == "defter":
        secenek_havuzu = havuz + _baslangic() + (_ileri(db) if mod == "anlam" else [])
    sorular = []
    for s in rng.sample(havuz, min(n, len(havuz))):
        yanlis = _celdiriciler(s, secenek_havuzu, alan, rng)
        if len(yanlis) < 3:
            continue
        secenekler = [s] + yanlis
        rng.shuffle(secenekler)
        sorular.append({"baslik": s["baslik"], "osmanli": s["osmanli"], "anlam": s["anlam"],
                        "secenekler": [x[alan] for x in secenekler], "dogru": secenekler.index(s)})
    return {"mod": mod, "seviye": seviye, "havuz": len(havuz), "sorular": sorular}
