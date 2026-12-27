"""Bengü — bir beytin bugünkü Türkçeyle söylenişi ve kısa açıklaması (isteğe bağlı yapay zekâ).

Yalnız kullanıcı düğmeye basınca çalışır. Yapay zekâya beyit, künyesi ve sözlükten gelen kelime anlamları verilir; yanıt
sözlük paketine girmez, yalnız bu bilgisayardaki önbellekte durur ve her zaman uyarısıyla birlikte gösterilir.
"""
import json
import re

from . import arastirma, derlem, yapay
from .normal import normal

UYARI = "Bu açıklama yapay zekâ ile oluşturuldu, gerçeği yansıtmayabilir. Kelime anlamları sözlükten gelir."
SISTEM = (
    "Sen klasik Türk şiiri, halk şiiri ve eski Türkçe konusunda uzman bir edebiyat öğretmenisin. Sana bir beyit ya da kıta, "
    "künyesi ve sözlükten alınmış kelime anlamları verilecek. Önce verilen anlamlara dayan; bağlama uymayan anlamı kullanma. "
    "Tanımadığın bir söz varsa uydurma, \"emin\" alanında belirt. Şair, olay ya da kaynak uydurma. "
    "Yalnız şu JSON nesnesini döndür, başka hiçbir metin yazma:\n"
    '{"gunumuz":"beytin bugünkü Türkçeyle düzyazı karşılığı (1-3 cümle)","aciklama":"ne anlatıldığı, geçen mazmun ya da gönderme '
    '(en çok 3 cümle)","sanat":"açıkça görülen söz sanatı ve yeri, yoksa boş","emin":"emin olmadığın yer, yoksa boş"}'
)
ALANLAR = {"gunumuz": 700, "aciklama": 900, "sanat": 400, "emin": 300}


def istem(b):
    """Yapay zekâya giden metin: dizeler, künye, kelime anlamları."""
    dizeler = "\n".join(d["metin"] for d in b["dizeler"])
    kunye = ", ".join(x for x in (b.get("yazar"), b.get("yasam"), b.get("siir")) if x)
    anlamlar = [f"- {k['yazilan']} ({k['bicim']}): {k['anlam'][:160]}" for k in b["cozumleme"]["kelimeler"]
                if k["bulundu"] and not k.get("ek") and k.get("anlam")]
    return f"Beyit:\n{dizeler}\n\nKünye: {kunye or 'bilinmiyor'}\n\nSözlükteki anlamlar:\n" + "\n".join(anlamlar[:40])


def coz(metin):
    """Yanıttaki JSON nesnesi: yalnız beklenen alanlar, uzunluk sınırıyla. Biçim bozuksa None."""
    m = re.search(r"\{.*\}", metin or "", re.S)
    try:
        v = json.loads(m.group(0), strict=False) if m else None
    except ValueError:
        v = None
    if not isinstance(v, dict):
        return None
    out = {a: re.sub(r"\s+", " ", v[a]).strip()[:sinir] for a, sinir in ALANLAR.items() if isinstance(v.get(a), str)}
    return out if out.get("gunumuz") else None


def yorumla(db, bid, yenile=False):
    """{gunumuz, aciklama, sanat, emin, saglayici, model, uyari} ya da {hata}; beyit yoksa None"""
    b = derlem.beyit(db, bid)
    if not b:
        return None
    anahtar = "beyit:" + normal(" / ".join(d["metin"] for d in b["dizeler"]))
    eski = None if yenile else arastirma.onbellek_oku(anahtar)
    if eski:
        return dict(eski, onbellekten=True)
    if not yapay.hazir():
        return {"hata": "Yapay zekâ kapalı. Ayarlar'dan açabilirsiniz."}
    y = yapay.sohbet(SISTEM, istem(b), azami=1200, ozen="medium")
    if y.get("hata"):
        return {"hata": y["hata"]}
    sonuc = coz(y["metin"])
    if not sonuc:
        return {"hata": "Yapay zekâ beklenen biçimde yanıt vermedi; yeniden deneyin."}
    sonuc.update(saglayici=y["saglayici"], model=y.get("model"), uyari=UYARI)
    arastirma.onbellek_yaz(anahtar, sonuc)
    return sonuc
