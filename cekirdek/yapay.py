"""Bengü — isteğe bağlı yapay zekâ tahmini.

Uygulamayla hiçbir anahtar gelmez. Rehber araştırması kaynakları bir dil modeline okutur (sohbet_akis); hiçbir kaynakta
karşılığı olmayan kelimede, son çare olarak, modelin tahmini istenir (tahmin). Kullanılan servis:
  * varsayılan olarak anahtar gerektirmeyen ücretsiz, açık servislerden biri (yalnız çevrimiçi arama açıksa;
    dışarıya yalnız kelime, sözlükteki ipuçları ve açık kaynak pasajları gider),
  * ya da kullanıcı Ayarlar'dan kendi anahtarını girdiyse onun seçtiği sağlayıcı. Tahmin her zaman
"Bu anlam yapay zekâ ile oluşturuldu, gerçeği yansıtmayabilir" uyarısıyla gösterilir ve sözlüğe KAYDEDİLMEZ.

Yanıt yazıldıkça okunur. Ücretsiz servislerden biri birkaç saniye içinde yazmaya başlamazsa öteki de başlatılır;
ilk yazan kullanılır, ötekiler bırakılır.

Sağlayıcılar:
  ucretsiz  : anahtarsız ücretsiz servisler (Kilo Code, LLM7.io, OVHcloud AI Endpoints)
  anthropic : Claude (resmî Anthropic Python SDK'sı)
  openai    : OpenAI uyumlu herhangi bir servis (Google Gemini, Groq, OpenRouter, yerel FreeLLMAPI …) — adres + anahtar
Ayarlar %LOCALAPPDATA%\\Bengu\\ayarlar.json dosyasında yalnız bu bilgisayarda tutulur; anahtar arayüze geri gönderilmez.
"""
import json
import os
import re
import threading
import time
from pathlib import Path

from . import ag, okul

AYAR_DOSYA = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Bengu" / "ayarlar.json"
_kilit = threading.Lock()
VARSAYILAN = {"saglayici": "ucretsiz", "anahtar": "", "adres": "", "model": "", "cevrimici": True,
              "performans": "dengeli", "is_parcacigi": 0, "ayar_surumu": 3,
              "otomatik_arastir": True,  # anlamı olmayan / bulunamayan kelime internette kendiliğinden araştırılır
              "web_saglayici": "ucretsiz", "web_anahtar": "", "web_adres": "",  # genel web araması (web.py)
              "okul_kipi": False, "ortak_bilgisayar": False}  # okul.py
OKULDA = {"cevrimici": False, "otomatik_arastir": False, "saglayici": "", "web_saglayici": ""}  # okul kipi açıkken geçerli değerler
SAGLAYICILAR = ("", "ucretsiz", "anthropic", "openai")
# Anahtar istemeyen, OpenAI uyumlu ücretsiz servisler (bu sırayla başlatılır; ilk yanıt yazmaya başlayan kullanılır).
# (ad, adres, model, Authorization başlığı ya da None)
UCRETSIZ = [
    ("Kilo Code (ücretsiz)", "https://api.kilo.ai/api/gateway/chat/completions", "kilo-auto/free", "Bearer anonymous"),
    ("LLM7.io (ücretsiz)", "https://api.llm7.io/v1/chat/completions", "default", "Bearer unused"),
    ("OVHcloud AI Endpoints (ücretsiz)", "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1/chat/completions", "gpt-oss-120b", None),
]
SABIR = 5            # servis bu süre içinde hiç yanıt vermezse öteki de başlatılır (sn)
SABIR_DUSUNEN = 12   # servis "düşünüyor" ama yazmaya başlamadıysa beklenecek süre (sn)
YANIT_SURE = 75      # bir yanıtın en uzun toplam süresi (sn)
PERFORMANS = ("hizli", "dengeli", "tam")
CLAUDE_MODEL = "claude-opus-5-5"

SISTEM = (
    "Sen Osmanlı Türkçesi ve Türkçe sözlükbilimi konusunda uzman bir yardımcısın. Kullanıcı bir Türkçe sözlük uygulamasında "
    "anlamı kayıtlı olmayan bir Osmanlıca kelime ya da tamlama soruyor. Kelimenin bugünkü Türkçe ile kısa anlamını ver. "
    "Sözlükteki ipuçları ve çevrimiçi sözlük kayıtları verilirse önce onlara dayan. "
    "Biçim: en çok 3 kısa anlam, her biri ayrı satırda ve '- ' ile başlasın; ardından istersen bir satır 'Köken: …' "
    "(Arapça/Farsça kök ya da yapı). Emin değilsen bunu açıkça 'Emin değilim' diye belirt; bilmiyorsan yalnızca "
    "'Bilmiyorum' yaz. Uydurma örnek, kaynak ya da şair adı verme. Toplam 80 kelimeyi geçme."
)


def oku():
    """Geçerli ayarlar. Okul kipi açıkken internet kullanan her şey kapalıdır; kullanıcının kendi seçimi dosyada saklı kalır."""
    return {**ham(), **OKULDA} if okul.acik() else ham()


def ham():
    """Dosyadaki ayarlar, eksikleri varsayılanla tamamlanmış."""
    with _kilit:
        try:
            d = json.loads(AYAR_DOSYA.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            d = {}
    d = d if isinstance(d, dict) else {}
    a = {**VARSAYILAN, **{k: v for k, v in d.items() if k in VARSAYILAN}}
    if d and d.get("ayar_surumu", 1) < 2 and not d.get("saglayici"):
        a["saglayici"] = "ucretsiz"  # 1.1 öncesi "Kullanma" varsayılandı: anahtarsız servis yeni varsayılan
    if d and d.get("ayar_surumu", 1) < 3 and not d.get("web_saglayici"):
        a["web_saglayici"] = "ucretsiz"  # 1.4 ve öncesinde web araması anahtar istiyordu, varsayılan "Kullanma" idi
    a["ayar_surumu"] = 3
    return a


def ozet():
    """Arayüze gönderilen ayarlar: anahtarın kendisi ASLA gönderilmez."""
    a = oku()
    return {"saglayici": a["saglayici"], "anahtar_var": bool(a["anahtar"]), "adres": a["adres"], "model": a["model"],
            "cevrimici": a["cevrimici"], "otomatik_arastir": a["otomatik_arastir"], "performans": a["performans"], "is_parcacigi": a["is_parcacigi"],
            "web_saglayici": a["web_saglayici"], "web_anahtar_var": bool(a["web_anahtar"]), "web_adres": a["web_adres"],
            "cekirdek_sayisi": os.cpu_count() or 1, "okul": okul.durum()}


def yaz(degisiklik):
    a = ham()
    for k in VARSAYILAN:
        if k in degisiklik:
            v = degisiklik[k]
            if okul.acik() and k in OKULDA:
                continue  # okul kipindeyken gösterilen kapalı değerler kullanıcının seçiminin yerine geçmesin
            if k in ("cevrimici", "otomatik_arastir", "okul_kipi", "ortak_bilgisayar"):
                a[k] = bool(v)
            elif k == "performans":
                a[k] = v if v in PERFORMANS else "dengeli"
            elif k == "is_parcacigi":
                try:
                    a[k] = max(0, min(int(v), os.cpu_count() or 1))
                except (TypeError, ValueError):
                    a[k] = 0
            elif k == "saglayici":
                a[k] = v if v in SAGLAYICILAR else ""
            elif k == "web_saglayici":
                a[k] = v if v in ("", "ucretsiz", "brave", "tavily", "searxng") else ""
            elif isinstance(v, str):
                a[k] = v.strip()[:500]
    if degisiklik.get("anahtar_sil"):
        a["anahtar"] = ""
    if degisiklik.get("web_anahtar_sil"):
        a["web_anahtar"] = ""
    with _kilit:
        AYAR_DOSYA.parent.mkdir(parents=True, exist_ok=True)
        gecici = AYAR_DOSYA.with_suffix(".yeni")
        gecici.write_text(json.dumps(a, ensure_ascii=False), encoding="utf-8")
        gecici.replace(AYAR_DOSYA)
    okul.yenile()
    return ozet()


def hazir():
    a = oku()
    if a["saglayici"] == "ucretsiz":
        return bool(a["cevrimici"])  # anahtarsız servis yalnız çevrimiçi arama izni varken
    return bool(a["saglayici"] and a["anahtar"] and (a["saglayici"] != "openai" or a["adres"]))


def _istem(kelime, ipucu):
    s = f"Kelime: {kelime}"
    if ipucu:
        s += f"\nSözlükteki ipuçları (doğrulanmış): {ipucu}"
    return s


class Reddetti(Exception):
    """Model isteği yanıtlamayı reddetti."""


def _claude_akis(a, sistem, istem, azami, ozen):
    """Claude (resmî SDK): yanıt metnini yazıldıkça verir."""
    import anthropic
    istemci = anthropic.Anthropic(api_key=a["anahtar"], timeout=60.0, max_retries=1)
    with istemci.beta.messages.stream(
        model=a["model"] or CLAUDE_MODEL,
        max_tokens=max(azami, 4000),
        system=sistem,
        output_config={"effort": ozen},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        messages=[{"role": "user", "content": istem}],
    ) as akis:
        for parca in akis.text_stream:
            yield parca
        if akis.get_final_message().stop_reason == "refusal":
            raise Reddetti


def _sse(adres, model, yetki, sistem, istem, azami, ozen):
    """OpenAI uyumlu servis: yanıt metnini yazıldıkça verir. Model düşünürken (metin yokken) boş dize verir: servis canlı."""
    # ozen: yalnız Claude için anlamlı; burada ayrıntılı işte sıcaklık düşürülür (kaynağa daha sadık, daha az uydurma)
    govde = {"model": model, "max_tokens": azami, "temperature": 0.2 if ozen == "low" else 0.1, "stream": True,
             "messages": [{"role": "system", "content": sistem}, {"role": "user", "content": istem}]}
    duz = []  # akışı desteklemeyen servis: yanıt tek JSON olarak gelir
    for satir in ag.akis_satirlari(adres, govde, {"Authorization": yetki} if yetki else {}):
        if not satir.startswith("data:"):
            if duz or satir.startswith("{"):
                duz.append(satir)
            continue
        veri = satir[5:].strip()
        if veri == "[DONE]":
            return
        d = json.loads(veri)
        if d.get("error"):
            raise RuntimeError("Servis hatası")
        delta = (d.get("choices") or [{}])[0].get("delta") or {}
        yield delta.get("content") or ""
    if duz:
        mesaj = (json.loads("\n".join(duz)).get("choices") or [{}])[0].get("message") or {}
        yield mesaj.get("content") or ""


def _ucretsiz_akis(haric, **ek):
    """Anahtarsız servisler: ("servis", ad, model), ("metin", parça)… Servis SABIR saniyede yazmaya başlamazsa sıradaki de
    başlatılır; yazmaya ilk başlayan kazanır. Kazanan yarıda koparsa sıradakiyle baştan başlanır (yeni "servis" olayı)."""
    sira = [s for s in UCRETSIZ if s[0] not in haric]
    modeller = {s[0]: s[2] for s in sira}
    yaris, kazanan, son_hata = ag.Yaris(), None, None
    basladi = time.monotonic()
    siradaki = basladi  # yeni servisin başlatılacağı zaman
    try:
        while True:
            simdi = time.monotonic()
            if simdi - basladi > YANIT_SURE:
                raise TimeoutError
            if kazanan is None and sira and (simdi >= siradaki or not yaris.bekleyen):
                ad, adres, model, yetki = sira.pop(0)
                yaris.baslat_akis(ad, lambda a=adres, m=model, y=yetki: _sse(a, m, y, **ek))
                siradaki = simdi + SABIR
            if not yaris.bekleyen and not sira:
                raise son_hata or RuntimeError("Ücretsiz servisler yanıt vermedi.")
            olay = yaris.al(0.5)
            if olay is None:
                continue
            ad, durum, x = olay
            if ad in yaris.birakilan:
                continue
            if durum == "parca":
                if not x:
                    siradaki = max(siradaki, basladi + SABIR_DUSUNEN)
                    continue
                if kazanan is None:
                    kazanan = ad
                    yaris.birak(*(b for b in yaris.bekleyen if b != ad))
                    yield "servis", ad, modeller[ad]
                yield "metin", x
            elif durum == "tamam" and kazanan == ad:
                return
            else:  # hata verdi ya da hiçbir şey yazmadan bitti
                son_hata = x if durum == "hata" else son_hata
                kazanan = None
    finally:
        yaris.kapat()


def _dusuncesiz(metin):
    """Akıl yürütme bloğu yanıta sızmasın (henüz kapanmamış olan da)."""
    return re.sub(r"(?s)<think>.*?(?:</think>|$)", "", metin).strip()


def sohbet_akis(sistem, istem, azami=1500, ozen="low", haric=()):
    """Ayarlardaki sağlayıcıdan yanıtı yazıldıkça verir: ("servis", ad, model) — metin baştan başlıyor — ve
    ("metin", parça). Hata olursa istisna fırlatır (hata_metni ile Türkçeleştirilir).
    ozen: "low" | "medium" | "high" — kaynak okuyup özetleyen işlerde "medium" (Claude daha dikkatli düşünür).
    haric: yanıtı işe yaramayan ücretsiz servisler."""
    a = oku()
    ek = {"sistem": sistem, "istem": istem, "azami": azami, "ozen": ozen}
    if a["saglayici"] == "ucretsiz":
        yield from _ucretsiz_akis(haric, **ek)
        return
    if a["saglayici"] == "anthropic":
        yield "servis", "Claude (Anthropic)", a["model"] or CLAUDE_MODEL
        parcalar = _claude_akis(a, **ek)
    else:
        adres = a["adres"].rstrip("/")
        if not adres.endswith("/chat/completions"):
            adres += "/chat/completions"
        yield "servis", "OpenAI uyumlu servis", a["model"]
        parcalar = _sse(adres, a["model"] or "default", f"Bearer {a['anahtar']}", **ek)
    for p in parcalar:
        yield "metin", p


def hata_metni(e):
    return {"AuthenticationError": "API anahtarı geçersiz.", "RateLimitError": "Sağlayıcının kullanım sınırı doldu.",
            "APIConnectionError": "Sağlayıcıya bağlanılamadı.", "HTTPError": "Sağlayıcı isteği reddetti.",
            "URLError": "Sağlayıcıya bağlanılamadı.", "TimeoutError": "Sağlayıcı zamanında yanıt vermedi.",
            "Yogun": "Sağlayıcının kullanım sınırı doldu.", "Reddetti": "Model bu isteği yanıtlamadı.",
            "ModuleNotFoundError": "Claude kitaplığı (anthropic) kurulu değil."}.get(type(e).__name__, "Yapay zekâya ulaşılamadı.")


def sohbet(sistem, istem, azami=1500, ozen="low", haric=()):
    """Tek parça yanıt: {metin, saglayici, model} ya da {hata}. Ayarlardaki sağlayıcıyı kullanır (bkz. sohbet_akis)."""
    if not hazir():
        return {"hata": "Yapay zekâ ayarlanmamış."}
    metin, servis, model = "", None, None
    try:
        for olay in sohbet_akis(sistem, istem, azami, ozen, haric):
            if olay[0] == "servis":
                metin, servis, model = "", olay[1], olay[2]
            else:
                metin += olay[1]
    except Exception as e:  # noqa: BLE001 — ağ / anahtar / kota hatası: kısa ve Türkçe söyle, anahtarı asla yazma
        return {"hata": hata_metni(e)}
    metin = _dusuncesiz(metin)
    return {"metin": metin, "saglayici": servis, "model": model} if metin else {"hata": "Boş yanıt geldi."}


def tahmin(kelime, ipucu=""):
    """Kaynaksız son çare: {metin, saglayici, model, uyari} ya da {hata}"""
    y = sohbet(SISTEM, _istem(kelime, ipucu), azami=2000)
    if y.get("hata"):
        return y
    if re.fullmatch(r"\W*bilmiyorum\W*", y["metin"], re.I):
        return {"hata": "Yapay zekâ bu kelimeyi bilmediğini söyledi."}
    return dict(y, uyari="Bu anlam bir kaynağa dayanmıyor; yapay zekâ ile oluşturuldu, gerçeği yansıtmayabilir. Sözlüğe kaydedilmez.")
