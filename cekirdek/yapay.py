"""Bengü — isteğe bağlı yapay zekâ tahmini (kullanıcının KENDİ API anahtarıyla).

Uygulamayla hiçbir anahtar gelmez. Kullanıcı Ayarlar'dan bir sağlayıcı seçip kendi anahtarını girerse, "Rehber'e sor"
kanıta dayalı çıkarımın ardından modele kelimenin anlamını sorar. Sonuç her zaman
"Bu anlam yapay zekâ ile oluşturuldu, gerçeği yansıtmayabilir" uyarısıyla gösterilir ve veritabanına KAYDEDİLMEZ.

Sağlayıcılar:
  anthropic : Claude (resmî Anthropic Python SDK'sı)
  openai    : OpenAI uyumlu herhangi bir servis (Google Gemini, Groq, OpenRouter, yerel FreeLLMAPI …) — adres + anahtar
Ayarlar %LOCALAPPDATA%\\Bengu\\ayarlar.json dosyasında yalnız bu bilgisayarda tutulur; anahtar arayüze geri gönderilmez.
"""
import json
import os
import threading
import urllib.request
from pathlib import Path

AYAR_DOSYA = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Bengu" / "ayarlar.json"
_kilit = threading.Lock()
VARSAYILAN = {"saglayici": "", "anahtar": "", "adres": "", "model": "", "cevrimici": True,
              "performans": "dengeli", "is_parcacigi": 0}
PERFORMANS = ("hizli", "dengeli", "tam")
CLAUDE_MODEL = "claude-opus-5-5"

SISTEM = (
    "Sen Osmanlı Türkçesi ve Türkçe sözlükbilimi konusunda uzman bir yardımcısın. Kullanıcı bir Türkçe sözlük uygulamasında "
    "anlamı kayıtlı olmayan bir Osmanlıca kelime ya da tamlama soruyor. Kelimenin bugünkü Türkçe ile kısa anlamını ver. "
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
    return {**VARSAYILAN, **{k: v for k, v in d.items() if k in VARSAYILAN}}


def ozet():
    """Arayüze gönderilen ayarlar: anahtarın kendisi ASLA gönderilmez."""
    a = oku()
    return {"saglayici": a["saglayici"], "anahtar_var": bool(a["anahtar"]), "adres": a["adres"], "model": a["model"],
            "cevrimici": a["cevrimici"], "performans": a["performans"], "is_parcacigi": a["is_parcacigi"],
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
                a[k] = v if v in ("", "anthropic", "openai") else ""
            elif isinstance(v, str):
                a[k] = v.strip()[:500]
    if degisiklik.get("anahtar_sil"):
        a["anahtar"] = ""
    with _kilit:
        AYAR_DOSYA.parent.mkdir(parents=True, exist_ok=True)
        AYAR_DOSYA.write_text(json.dumps(a, ensure_ascii=False), encoding="utf-8")
    return ozet()


def hazir():
    a = oku()
    return bool(a["saglayici"] and a["anahtar"] and (a["saglayici"] != "openai" or a["adres"]))


def _istem(kelime, ipucu):
    s = f"Kelime: {kelime}"
    if ipucu:
        s += f"\nSözlükteki ipuçları (doğrulanmış): {ipucu}"
    return s


def _claude(a, kelime, ipucu):
    import anthropic
    istemci = anthropic.Anthropic(api_key=a["anahtar"], timeout=60.0, max_retries=1)
    yanit = istemci.beta.messages.create(
        model=a["model"] or CLAUDE_MODEL,
        max_tokens=4000,
        system=SISTEM,
        output_config={"effort": "low"},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        messages=[{"role": "user", "content": _istem(kelime, ipucu)}],
    )
    if yanit.stop_reason == "refusal":
        return None, "Model bu isteği yanıtlamadı."
    metin = "".join(b.text for b in yanit.content if b.type == "text").strip()
    return metin, None


def _openai_uyumlu(a, kelime, ipucu):
    adres = a["adres"].rstrip("/")
    if not adres.endswith("/chat/completions"):
        adres += "/chat/completions"
    govde = {"model": a["model"] or "default", "max_tokens": 400,
             "messages": [{"role": "system", "content": SISTEM}, {"role": "user", "content": _istem(kelime, ipucu)}]}
    req = urllib.request.Request(adres, data=json.dumps(govde).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {a['anahtar']}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        d = json.loads(r.read().decode("utf-8"))
    return (d.get("choices") or [{}])[0].get("message", {}).get("content", "").strip(), None


def tahmin(kelime, ipucu=""):
    """{metin, saglayici, model, uyari} ya da {hata}"""
    a = oku()
    if not hazir():
        return {"hata": "Yapay zekâ ayarlanmamış."}
    try:
        if a["saglayici"] == "anthropic":
            metin, hata = _claude(a, kelime, ipucu)
        else:
            metin, hata = _openai_uyumlu(a, kelime, ipucu)
    except Exception as e:  # ağ / anahtar / kota hatası: kullanıcıya kısa ve Türkçe söyle, anahtarı asla yazma
        ad = type(e).__name__
        hata = {"AuthenticationError": "API anahtarı geçersiz.", "RateLimitError": "Sağlayıcının kullanım sınırı doldu.",
                "APIConnectionError": "Sağlayıcıya bağlanılamadı.", "HTTPError": "Sağlayıcı isteği reddetti.",
                "URLError": "Sağlayıcıya bağlanılamadı.", "TimeoutError": "Sağlayıcı zamanında yanıt vermedi."}.get(ad, "Yapay zekâya ulaşılamadı.")
        return {"hata": hata}
    if hata or not metin:
        return {"hata": hata or "Boş yanıt geldi."}
    return {"metin": metin, "saglayici": "Claude (Anthropic)" if a["saglayici"] == "anthropic" else "OpenAI uyumlu servis",
            "model": a["model"] or (CLAUDE_MODEL if a["saglayici"] == "anthropic" else ""),
            "uyari": "Bu anlam yapay zekâ ile oluşturuldu, gerçeği yansıtmayabilir. Sözlüğe kaydedilmez."}
