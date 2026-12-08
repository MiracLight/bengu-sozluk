"""Bengü — isteğe bağlı yapay zekâ tahmini.

Uygulamayla hiçbir anahtar gelmez. "Rehber'e sor" kanıta dayalı çıkarımın ardından bir dil modeline kelimenin anlamını sorar:
  * varsayılan olarak anahtar gerektirmeyen ücretsiz, açık servislerden birine (yalnız çevrimiçi arama açıksa ve
    yalnız düğmeye basıldığında; dışarıya yalnız kelime ve sözlükteki ipuçları gider),
  * ya da kullanıcı Ayarlar'dan kendi anahtarını girdiyse onun seçtiği sağlayıcıya. Sonuç her zaman
"Bu anlam yapay zekâ ile oluşturuldu, gerçeği yansıtmayabilir" uyarısıyla gösterilir ve veritabanına KAYDEDİLMEZ.

Sağlayıcılar:
  ucretsiz  : anahtarsız ücretsiz servisler (Kilo Code, LLM7.io, OVHcloud AI Endpoints), sırayla denenir
  anthropic : Claude (resmî Anthropic Python SDK'sı)
  openai    : OpenAI uyumlu herhangi bir servis (Google Gemini, Groq, OpenRouter, yerel FreeLLMAPI …) — adres + anahtar
Ayarlar %LOCALAPPDATA%\\Bengu\\ayarlar.json dosyasında yalnız bu bilgisayarda tutulur; anahtar arayüze geri gönderilmez.
"""
import json
import os
import re
import threading
import urllib.request
from pathlib import Path

AYAR_DOSYA = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Bengu" / "ayarlar.json"
_kilit = threading.Lock()
VARSAYILAN = {"saglayici": "ucretsiz", "anahtar": "", "adres": "", "model": "", "cevrimici": True,
              "performans": "dengeli", "is_parcacigi": 0, "ayar_surumu": 2,
              "web_saglayici": "", "web_anahtar": "", "web_adres": ""}  # isteğe bağlı genel web araması (web.py)
SAGLAYICILAR = ("", "ucretsiz", "anthropic", "openai")
# Anahtar istemeyen, OpenAI uyumlu ücretsiz servisler (sırayla denenir; biri kapanırsa sonraki kullanılır).
# (ad, adres, model, Authorization başlığı ya da None)
UCRETSIZ = [
    ("Kilo Code (ücretsiz)", "https://api.kilo.ai/api/gateway/chat/completions", "kilo-auto/free", "Bearer anonymous"),
    ("LLM7.io (ücretsiz)", "https://api.llm7.io/v1/chat/completions", "default", None),
    ("OVHcloud AI Endpoints (ücretsiz)", "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1/chat/completions", "gpt-oss-120b", None),
]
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
    with _kilit:
        try:
            d = json.loads(AYAR_DOSYA.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            d = {}
    a = {**VARSAYILAN, **{k: v for k, v in d.items() if k in VARSAYILAN}}
    if d and d.get("ayar_surumu", 1) < 2 and not d.get("saglayici"):
        a["saglayici"] = "ucretsiz"  # 1.1 öncesi "Kullanma" varsayılandı: anahtarsız servis yeni varsayılan
    a["ayar_surumu"] = 2
    return a


def ozet():
    """Arayüze gönderilen ayarlar: anahtarın kendisi ASLA gönderilmez."""
    a = oku()
    return {"saglayici": a["saglayici"], "anahtar_var": bool(a["anahtar"]), "adres": a["adres"], "model": a["model"],
            "cevrimici": a["cevrimici"], "performans": a["performans"], "is_parcacigi": a["is_parcacigi"],
            "web_saglayici": a["web_saglayici"], "web_anahtar_var": bool(a["web_anahtar"]), "web_adres": a["web_adres"],
            "cekirdek_sayisi": os.cpu_count() or 1}


def yaz(degisiklik):
    a = oku()
    for k in VARSAYILAN:
        if k in degisiklik:
            v = degisiklik[k]
            if k == "cevrimici":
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
                a[k] = v if v in ("", "brave", "tavily", "searxng") else ""
            elif isinstance(v, str):
                a[k] = v.strip()[:500]
    if degisiklik.get("anahtar_sil"):
        a["anahtar"] = ""
    if degisiklik.get("web_anahtar_sil"):
        a["web_anahtar"] = ""
    with _kilit:
        AYAR_DOSYA.parent.mkdir(parents=True, exist_ok=True)
        AYAR_DOSYA.write_text(json.dumps(a, ensure_ascii=False), encoding="utf-8")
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


def _claude(a, kelime, ipucu, sistem=SISTEM, istem=None, azami=4000, ozen="low"):
    import anthropic
    istemci = anthropic.Anthropic(api_key=a["anahtar"], timeout=60.0, max_retries=1)
    yanit = istemci.beta.messages.create(
        model=a["model"] or CLAUDE_MODEL,
        max_tokens=azami,
        system=sistem,
        output_config={"effort": ozen},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        messages=[{"role": "user", "content": istem or _istem(kelime, ipucu)}],
    )
    if yanit.stop_reason == "refusal":
        return None, "Model bu isteği yanıtlamadı."
    metin = "".join(b.text for b in yanit.content if b.type == "text").strip()
    return metin, None


def _sohbet(adres, model, yetki, kelime, ipucu, zaman=60, sistem=SISTEM, istem=None, azami=600, ozen="low"):
    # ozen: yalnız Claude için anlamlı; burada ayrıntılı işte sıcaklık düşürülür (kaynağa daha sadık, daha az uydurma)
    govde = {"model": model, "max_tokens": azami, "temperature": 0.2 if ozen == "low" else 0.1,
             "messages": [{"role": "system", "content": sistem}, {"role": "user", "content": istem or _istem(kelime, ipucu)}]}
    basliklar = {"Content-Type": "application/json", "User-Agent": "Bengu-sozluk/1.1"}
    if yetki:
        basliklar["Authorization"] = yetki
    req = urllib.request.Request(adres, data=json.dumps(govde).encode("utf-8"), method="POST", headers=basliklar)
    with urllib.request.urlopen(req, timeout=zaman) as r:
        d = json.loads(r.read().decode("utf-8"))
    mesaj = (d.get("choices") or [{}])[0].get("message", {})
    metin = (mesaj.get("content") or "").strip()
    return re.sub(r"(?s)<think>.*?</think>", "", metin).strip(), None  # akıl yürütme bloğu yanıta sızmasın


def _openai_uyumlu(a, kelime, ipucu, **ek):
    adres = a["adres"].rstrip("/")
    if not adres.endswith("/chat/completions"):
        adres += "/chat/completions"
    return _sohbet(adres, a["model"] or "default", f"Bearer {a['anahtar']}", kelime, ipucu, **ek)


def _ucretsiz(kelime, ipucu, **ek):
    """Anahtarsız servisleri sırayla dener: (metin, hata, servis adı, model)"""
    son_hata = None
    for ad, adres, model, yetki in UCRETSIZ:
        try:
            metin, _ = _sohbet(adres, model, yetki, kelime, ipucu, zaman=45 if ek else 30, **ek)
        except Exception as e:  # servis kapalı / kota doldu: sıradakini dene
            son_hata = e
            continue
        if metin:
            return metin, None, ad, model
    raise son_hata or RuntimeError("Ücretsiz servisler yanıt vermedi.")


def _hata_metni(e):
    return {"AuthenticationError": "API anahtarı geçersiz.", "RateLimitError": "Sağlayıcının kullanım sınırı doldu.",
            "APIConnectionError": "Sağlayıcıya bağlanılamadı.", "HTTPError": "Sağlayıcı isteği reddetti.",
            "URLError": "Sağlayıcıya bağlanılamadı.", "TimeoutError": "Sağlayıcı zamanında yanıt vermedi.",
            "ModuleNotFoundError": "Claude kitaplığı (anthropic) kurulu değil."}.get(type(e).__name__, "Yapay zekâya ulaşılamadı.")


def sohbet(sistem, istem, azami=1500, ozen="low"):
    """Genel amaçlı tek çağrı (Rehber araştırması için): {metin, saglayici, model} ya da {hata}. Ayarlardaki sağlayıcıyı kullanır.
    ozen: "low" | "medium" | "high" — kaynak okuyup özetleyen işlerde "medium" (Claude daha dikkatli düşünür)."""
    a = oku()
    if not hazir():
        return {"hata": "Yapay zekâ ayarlanmamış."}
    ek = {"sistem": sistem, "istem": istem, "azami": azami, "ozen": ozen}
    try:
        if a["saglayici"] == "ucretsiz":
            metin, hata, servis, model = _ucretsiz(None, None, **ek)
        elif a["saglayici"] == "anthropic":
            (metin, hata), servis, model = _claude(a, None, None, **ek), "Claude (Anthropic)", a["model"] or CLAUDE_MODEL
        else:
            (metin, hata), servis, model = _openai_uyumlu(a, None, None, **ek), "OpenAI uyumlu servis", a["model"]
    except Exception as e:
        return {"hata": _hata_metni(e)}
    if hata or not metin:
        return {"hata": hata or "Boş yanıt geldi."}
    return {"metin": metin, "saglayici": servis, "model": model}


def tahmin(kelime, ipucu=""):
    """{metin, saglayici, model, uyari} ya da {hata}"""
    a = oku()
    if not hazir():
        return {"hata": "Yapay zekâ ayarlanmamış."}
    servis, model = None, None
    try:
        if a["saglayici"] == "ucretsiz":
            metin, hata, servis, model = _ucretsiz(kelime, ipucu)
        elif a["saglayici"] == "anthropic":
            metin, hata = _claude(a, kelime, ipucu)
        else:
            metin, hata = _openai_uyumlu(a, kelime, ipucu)
    except Exception as e:  # ağ / anahtar / kota hatası: kullanıcıya kısa ve Türkçe söyle, anahtarı asla yazma
        return {"hata": _hata_metni(e)}
    if hata or not metin:
        return {"hata": hata or "Boş yanıt geldi."}
    if re.fullmatch(r"\W*bilmiyorum\W*", metin, re.I):
        return {"hata": "Yapay zekâ bu kelimeyi bilmediğini söyledi."}
    if servis:
        return {"metin": metin, "saglayici": servis, "model": model,
                "uyari": "Bu anlam anahtarsız ücretsiz bir yapay zekâ servisiyle oluşturuldu, gerçeği yansıtmayabilir. "
                         "Sözlüğe kaydedilmez."}
    return {"metin": metin, "saglayici": "Claude (Anthropic)" if a["saglayici"] == "anthropic" else "OpenAI uyumlu servis",
            "model": a["model"] or (CLAUDE_MODEL if a["saglayici"] == "anthropic" else ""),
            "uyari": "Bu anlam yapay zekâ ile oluşturuldu, gerçeği yansıtmayabilir. Sözlüğe kaydedilmez."}
