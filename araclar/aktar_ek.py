"""Bengü — ek kaynakların aktarımı (aktar.py çağırır): Vikisözlük'ten kurtarılan maddeler ve Türk lehçeleri, İngilizce Vikisözlük'teki
Türkçe ve Osmanlıca karşılıklar, Eski Türkçe / Eski Anadolu Türkçesi maddeleri, Vikipedi'den kavram, eser, kişi, kurum, yapı ve yer maddeleri,
tanık derlemindeki eserler, kaynakta anlamı olmayan başlıkların Bengü açıklamaları.

Kaynak dosyaları veri/derleme altındadır; nasıl üretildikleri: araclar/vikisozluk_ek.py, ingilizce_ceviri.py, vikipedi.py.
Ortak kural: sözlükte Türkçe anlamı olan başlık yinelenmez; her kaydın anlamı kaynağında yazılı olandır.
"""
import gzip
import json
import re
from collections import Counter
from pathlib import Path

from cekirdek.normal import arap_normal, ascii_, kucuk, normal

DERLEME = Path(__file__).resolve().parent.parent / "veri" / "derleme"
OZEL_SINIF = {"kişi", "eser", "yapı", "yer", "kurum"}  # tur='özel ad': sözlük aramasında kelimelerin arkasında kalır
BENGU_ACIKLAMA = "Bengü açıklaması"  # kaynakta bulunmayan, Bengü'nün yazdığı tanımın etiketi
CANLI_SIFAT = set("""ak akça al ala alaca alev altın açık balıkçı benekli beyaz bodur boğa bordo boyalı boz büyük bıyıklı cüce çalı çam çayır çengel
    çift çilli çizgili dağ deniz dikenli dişli doğu doğulu düz esmer gerçek gök gökçe gökkuşağı göl gri gül gümüş güney güneyli halkalı ince inci iri
    kadife kahverengi kalın kaplan kar kara karaca kaya kestane kesmeli kısa kır kızıl kızılca kömürcü kum kuş kuzey küçük kıvırcık mavi mor oluklu orman
    orta ortanca ova pas pembe puantiyeli saf safran sakallı sarı sarıca saz sedef siyah sivri su sürmeli süslü şeritli tarla tepeli toprak turuncu uzun
    yabani yakalı yalancı yaprak yazılı yer yeşil zeytin zümrüt""".split())


def turkce_anlamli(db, ozel=False):
    """Türkçe anlamı olan başlıklar: norm → tanımlarının metni. ozel=True ise yalnız özel adlar, değilse özel ad dışındakiler."""
    kosul = "=" if ozel else "!="
    norm_of = dict(db.execute(f"SELECT id, norm FROM kayit WHERE aciklama_dili='tr' AND tur{kosul}'özel ad'"))
    out = {}
    for kid, metin in db.execute("SELECT kayit_id, metin FROM anlam"):
        if kid in norm_of:
            out[norm_of[kid]] = out.get(norm_of[kid], "") + " " + metin
    return out


KOY_TANIMI = re.compile(r"\bbağlı (?:bir )?(?:köy|belde|mahalle|bucak)|\b(?:köy|belde|mahalle)(?:sidir|dir|dür|ü|si)?\W*$", re.I)


def yalniz_koy_adlari(db):
    """Özel ad olarak yalnız köy, belde ya da mahalle anlamı bulunan başlıklar: "Tatarlar" köy adı diye kavram maddesi atlanmasın."""
    koy, baska = set(), set()
    for norm, metin in db.execute("""SELECT k.norm, a.metin FROM kayit k JOIN anlam a ON a.kayit_id=k.id
                                     WHERE k.tur='özel ad' AND k.aciklama_dili='tr'"""):
        (koy if KOY_TANIMI.search(metin) else baska).add(norm)
    return koy - baska


def aktar_vikisozluk_ek(y, db, kokler, tur_esle, izafet):
    """Çıkarımda tanımı kaybolan Türkçe Vikisözlük maddeleri ve "Doğru yazım: …" yönlendirmeleri."""
    veri = json.loads((DERLEME / "vikisozluk_ek.json").read_text(encoding="utf-8"))
    var, n = turkce_anlamli(db), 0
    for m in veri["maddeler"]:
        b, nb = m["baslik"], normal(m["baslik"])
        if nb in var and all(kokler(a) <= kokler(var[nb]) for _, a in m["anlamlar"]):
            continue  # aynı sayfanın başka bölümünden gelmiş
        tur = tur_esle.get(m["soz_turu"]) or ("tamlama" if izafet.search(b + " ") else "söz öbeği" if " " in b else "kelime")
        y.kayit(baslik=b, dil="tr", tur=tur, kaynak="trwikt", soz_turu=m["soz_turu"], anlamlar=[(a, e) for e, a in m["anlamlar"]],
                donem=["gunumuz"])
        n += 1
    basliklar = {r[0] for r in db.execute("SELECT DISTINCT norm FROM kayit")}
    yazim = [(normal(k), v) for k, v in veri["yazim"].items() if normal(k) not in basliklar and normal(v) in basliklar]
    db.executemany("INSERT INTO cekim VALUES (?,?)", yazim)
    print(f"  Vikisözlük'ten kurtarılan: {n} madde, {len(yazim)} yanlış yazım doğrusuna bağlandı")


def _ceviri():
    return json.loads((DERLEME / "ingilizce_ceviri.json").read_text(encoding="utf-8"))


def aktar_tarihi(y, db):
    """Eski Uygurca ve Karahanlıca → Eski Türkçe (otk); Eski Anadolu Türkçesi → Osmanlıca (ota); Çağatayca → Türk lehçeleri (lhc)."""
    var = {(r[0], r[1]) for r in db.execute("SELECT norm, dil FROM kayit")}
    n = Counter()
    for m in _ceviri()["tarihi"]:
        dil = {"Eski Anadolu Türkçesi": "ota", "Çağatayca": "lhc"}.get(m["dil"], "otk")
        arap = bool(re.search("[\u0600-\u06ff]", m["yazi"]))
        if (normal(m["baslik"]), dil) in var:
            continue
        y.kayit(baslik=m["baslik"], dil=dil, tur="kelime", kaynak="enwikt-otk" if dil == "otk" else "enwikt-ota", soz_turu=m["soz_turu"],
                koken="T" if dil == "otk" else None, koken_ayrinti=m["dil"], osmanli=m["yazi"] if arap else None, ceviri=m["baslik"],
                eski_yazi=None if arap else m["yazi"], aciklama_dili="en", anlamlar=[(a, "İngilizce açıklama") for a in m["en"]],
                donem=["islam-oncesi"] if dil == "otk" else ["islami"])
        n[m["dil"]] += 1
    print(f"  Tarihî Türkçe maddeler: {dict(n)}")


def aktar_osmanli_ceviri(y, db, kokler):
    """İngilizce maddelerin çeviri kutularındaki Osmanlıca kelimeler: Türkçe anlam aynı anlam satırındaki Türkçe çeviridir.
    Türkçe anlamı olan başlığa kayıt açılmaz; anlamı uyuşan ama Arap harfli yazılışı olmayan kayda yazılış eklenir."""
    var, yazili = turkce_anlamli(db), 0
    yazisiz = {}
    for kid, norm in db.execute("SELECT id, norm FROM kayit WHERE osmanli IS NULL AND dil='ota'"):
        yazisiz.setdefault(norm, []).append(kid)
    hepsi = {(r[0], arap_normal(r[1] or "")) for r in db.execute("SELECT norm, osmanli FROM kayit")}
    n = tr = 0
    for m in _ceviri()["osmanli"]:
        nb = normal(m["baslik"])
        if not nb:
            continue
        # Kelimenin kendisini yineleyen karşılık anlam değildir (inek: "inek, sığır" → "sığır")
        anlamlar = []
        for satir in m["tr"]:
            s = ", ".join(p for p in satir.split(", ") if normal(p) != nb)
            if s and s not in anlamlar:
                anlamlar.append(s)
        if nb in var:
            if nb in yazisiz and anlamlar and kokler(" ".join(anlamlar)) & kokler(var[nb]):
                for kid in yazisiz.pop(nb):
                    yazili += db.execute("UPDATE kayit SET osmanli=? WHERE id=?", (m["osmanli"], kid)).rowcount
            continue
        if not anlamlar and (nb, arap_normal(m["osmanli"])) in hepsi:
            continue  # İngilizce açıklaması zaten var
        tur = "söz öbeği" if " " in m["baslik"] else "kelime"
        y.kayit(baslik=m["baslik"], dil="ota", tur=tur, kaynak="enwikt-ceviri", soz_turu=m["tur"], osmanli=m["osmanli"], ceviri=m["baslik"],
                aciklama_dili="tr" if anlamlar else "en", anlamlar=[(a, None) for a in anlamlar] or [(a, "İngilizce açıklama") for a in m["en"]],
                donem=["islami"])
        n += 1
        tr += bool(anlamlar)
        if anlamlar:
            var[nb] = " ".join(anlamlar)
    print(f"  Osmanlıca karşılıklar: {n} kayıt ({tr} Türkçe anlamlı), {yazili} kayda Arap harfli yazılış")


def _vikipedi():
    with gzip.open(DERLEME / "vikipedi.jsonl.gz", "rt", encoding="utf-8") as f:
        for satir in f:
            yield json.loads(satir)


def aktar_turkce_ceviri(y, db):
    """Çeviri kutularındaki, hiçbir kaynakta maddesi olmayan Türkçe kelime ve söz öbekleri. Aynı kutuda sözlükte bulunan bir
    Türkçe eş anlamlısı varsa anlam odur (serviks kanseri → rahim ağzı kanseri); yoksa İngilizce karşılığı verilir.
    Vikipedi'de Türkçe tanımı olan kavram buradan alınmaz (sonraki adımda gelir)."""
    var = {r[0] for r in db.execute("SELECT DISTINCT norm FROM kayit")} | {r[0] for r in db.execute("SELECT DISTINCT norm FROM cekim")}
    var |= {normal(d["baslik"]) for d in _vikipedi() if d["sinif"] in ("kavram", "canlı")}
    anlamli = turkce_anlamli(db)
    n = tr = 0
    for m in _ceviri()["turkce"]:
        b, nb = m["baslik"], normal(m["baslik"])
        if not nb or nb in var or len(nb) < 2 or not re.search("[aeıioöuü]", nb):
            continue
        var.add(nb)
        es = [e for e in m["es"] if normal(e) in anlamli][:4]
        ozel = m["tur"] == "name"
        tur = "özel ad" if ozel else {"phrase": "deyim", "proverb": "atasözü"}.get(m["tur"]) or ("söz öbeği" if " " in nb else "kelime")
        anlamlar = [(", ".join(es), None)] if es else []
        y.kayit(baslik=b, dil="tr", tur=tur, kaynak="enwikt-ceviri", soz_turu=m["tur"], aciklama_dili="tr" if es else "en",
                anlamlar=anlamlar + [(a, "İngilizce karşılığı" if es else "İngilizce açıklama") for a in m["en"]],
                ilgililer=[(e, "eş anlamlı") for e in es], donem=["gunumuz"])
        n += 1
        tr += bool(es)
    print(f"  Türkçe karşılıklar: {n} kayıt ({tr} Türkçe eş anlamlısıyla)")


AD_ACIKLAMA = [(r"^a (?:male|masculine) given name", "erkek adı"), (r"^a (?:female|feminine) given name", "kadın adı"),
               (r"^a unisex given name", "kadın ve erkek adı"), (r"^a surname", "soyadı")]


def aktar_enwikt_adlar(y, db, yol):
    """İngilizce Vikisözlük'ün Türkçe özel ad, ek ve kısaltma maddelerinden sözlükte olmayanlar."""
    var = {r[0] for r in db.execute("SELECT DISTINCT norm FROM kayit")} | {normal(d["baslik"]) for d in _vikipedi() if d["sinif"] in ("kavram", "yer", "yapı")}
    n = Counter()
    turler = {"name": "özel ad", "suffix": "ek", "prefix": "ek", "abbrev": "kısaltma"}
    with open(yol, encoding="utf-8") as f:
        for satir in f:
            if not re.search(r'"pos": "(?:name|suffix|prefix|abbrev)"', satir):
                continue
            d = json.loads(satir)
            b, tur = d.get("word", "").strip(), turler.get(d.get("pos"))
            anlamlar = ["; ".join(s["glosses"]) for s in d.get("senses", []) if s.get("glosses") and not s.get("form_of")]
            if not tur or not anlamlar or "/" in b or normal(b) in var:
                continue
            var.add(normal(b))
            tr = [next((t for desen, t in AD_ACIKLAMA if re.search(desen, a)), None) for a in anlamlar]
            turkce = all(tr)
            y.kayit(baslik=b, dil="tr", tur=tur, kaynak="enwikt-tr", soz_turu=d.get("pos"), aciklama_dili="tr" if turkce else "en",
                    anlamlar=[(a, None) for a in dict.fromkeys(tr)] if turkce else [(a, "İngilizce açıklama") for a in anlamlar[:4]],
                    donem=["gunumuz"])
            n[tur] += 1
    print(f"  İngilizce Vikisözlük adları: {dict(n)}")


# ---- Vikipedi -----------------------------------------------------------------------------------------------------
ESER_ADI = {"Şiir kitabı": "şiir kitabı", "Şiir": "şiiri", "Çocuk kitabı": "çocuk kitabı", "Roman": "romanı", "Öykü kitabı": "öykü kitabı",
            "Tiyatro oyunu": "tiyatro oyunu", "Deneme": "deneme kitabı", "Anı": "anı kitabı", "Gezi yazısı": "gezi kitabı", "Masal": "masal kitabı",
            "Mesnevi": "mesnevisi", "Antoloji": "antolojisi", "Biyografi": "biyografi kitabı", "İnceleme": "inceleme kitabı", "Beste": "bestesi",
            "Resim": "resmi", "Heykel": "heykeli", "Mizah": "mizah kitabı"}


def _kayit_sil(db, kid):
    for tablo in ("anlam", "kayit_donem", "ornek", "ilgili", "osmanli_dizin", "karsilik"):
        db.execute(f"DELETE FROM {tablo} WHERE kayit_id=?", (kid,))
    db.execute("DELETE FROM kayit_fts WHERE rowid=?", (kid,))
    db.execute("DELETE FROM kayit WHERE id=?", (kid,))


def aktar_aciklamalar(db):
    """Anlamı hiçbir açık kaynakta bulunmayan başlıkların kısa açıklamaları (veri/derleme/bengu_aciklamalar.json, uzman denetimi bekliyor).
    Satır: [kaynak, başlık, açıklama, düzeltilmiş başlık, tür]. Açıklaması boş satır, okunuşu ya da anlamı kesinleşmeyen (çoğu tarama
    hatası) başlıktır: anlam uydurulmaz, başlık çıkarılır. Dosya silinirse başlıklar eskisi gibi açıklamasız kalır."""
    yol = DERLEME / "bengu_aciklamalar.json"
    if not yol.exists():
        return
    bos = {}
    for kid, kaynak, baslik in db.execute("""SELECT id, kaynak_id, baslik FROM kayit
                                             WHERE id NOT IN (SELECT kayit_id FROM anlam)""").fetchall():
        bos.setdefault((kaynak, baslik), []).append(kid)
    anlamli, n = turkce_anlamli(db), Counter()

    for kaynak, baslik, aciklama, *duzeltme in json.loads(yol.read_text(encoding="utf-8")):
        yeni, tur = (duzeltme + [None, None])[:2]
        yeni = yeni or baslik
        for kid in bos.pop((kaynak, baslik), ()):
            if not aciklama or normal(yeni) in anlamli:  # düzeltilen başlık (leff ü neşr) sözlükte zaten açıklanmış olabilir
                _kayit_sil(db, kid)
                n["çıkarılan" if not aciklama else "birleşen"] += 1
                continue
            db.execute("UPDATE kayit SET baslik=?, norm=?, ascii=?, tur=coalesce(?, tur) WHERE id=?",
                       (yeni, normal(yeni), ascii_(yeni), tur, kid))
            db.execute("INSERT INTO anlam VALUES (?,0,?,?)", (kid, aciklama, BENGU_ACIKLAMA))
            db.execute("UPDATE kayit_fts SET icerik=? || ' ' || icerik WHERE rowid=?", (ascii_(f"{yeni} {aciklama}"), kid))
            anlamli[normal(yeni)] = aciklama
            n["açıklanan"] += 1
    print(f"  Bengü açıklamaları: {dict(n)}; açıklamasız kalan {sum(map(len, bos.values()))}")


GONDERME = re.compile(r"^\W*(?:(?:bkzr?|bk|krş)\b\.?|bakınız\b)[\s:]*|^→\s*", re.I)
ES_ANLAM = re.compile(r"(?:kelimesinin|sözcüğünün|kavramının) eş ?anlamlısı\W*$", re.I)


def aktar_deyim_terim(y, db):
    """Kaynaklarda maddesi bulunmayan yaygın deyim, atasözü, kalıp söz ve terimler: veri/derleme/deyim_terim.json, [başlık, tür, açıklama].
    Açıklamaları Bengü'nündür, etiketiyle görünür. Sözlükte Türkçe anlamı olan başlık atlanır."""
    yol = DERLEME / "deyim_terim.json"
    var, n = {normal(b) for b in turkce_anlamli(db)}, Counter()
    for baslik, tur, aciklama in json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else ():
        if normal(baslik) in var:
            n["zaten var"] += 1
            continue
        var.add(normal(baslik))
        y.kayit(baslik=baslik, dil="tr", tur=tur, kaynak="bengu", anlamlar=[(aciklama, BENGU_ACIKLAMA)])
        n[tur] += 1
    print(f"  Deyim, atasözü ve terimler: {dict(n)}")


def _harf(s):
    return re.sub(r"[^a-z]", "", ascii_(s))


def _gercek_anlamlar(db):
    """Türkçe açıklamalı kayıtların okura bir şey söyleyen tanımları: norm → [(kaynak, metin)]. "(bkz. …)" ve
    "… kelimesinin eş anlamlısı" açıklama sayılmaz."""
    out = {}
    for norm, kaynak, metin in db.execute("""SELECT k.norm, k.kaynak_id, a.metin FROM kayit k JOIN anlam a ON a.kayit_id=k.id
                                             WHERE k.aciklama_dili='tr' AND k.dil!='lhc' ORDER BY k.id, a.sira"""):
        if metin and len(metin) > 2 and not GONDERME.match(metin) and not ES_ANLAM.search(metin):
            out.setdefault(norm, []).append((kaynak, metin))
    return out


def _basa_anlam_ekle(db, kid, metin, etiket):
    """Tanımı kaydın ilk anlamı yapar; örnek cümleler kendi anlamında kalır."""
    db.execute("UPDATE anlam SET sira=sira+1 WHERE kayit_id=?", (kid,))
    db.execute("UPDATE ornek SET anlam_sira=anlam_sira+1 WHERE kayit_id=? AND anlam_sira>=0", (kid,))
    db.execute("INSERT INTO anlam VALUES (?,0,?,?)", (kid, metin, etiket))
    db.execute("UPDATE kayit_fts SET icerik=icerik || ' ' || ? WHERE rowid=?", (ascii_(metin), kid))


def _turkcesini_yaz(db, kid, dili, aciklama):
    """Bengü'nün Türkçe açıklaması ilk anlam olur; kaynağın İngilizce açıklaması karşılık olarak altında kalır."""
    if dili == "en":
        db.execute("UPDATE kayit SET aciklama_dili='tr' WHERE id=?", (kid,))
        db.execute("UPDATE anlam SET etiket='İngilizce karşılığı' WHERE kayit_id=? AND coalesce(etiket, 'İngilizce açıklama')='İngilizce açıklama'", (kid,))
    _basa_anlam_ekle(db, kid, aciklama, BENGU_ACIKLAMA)


def aktar_turkce_aciklamalar(db):
    """Açıklaması yalnız İngilizce olan ya da yalnız başka bir kelimeye gönderen başlıklara Türkçe açıklama.
    1) veri/derleme/turkce_aciklamalar.json: [kaynak, başlık, açıklama]; Bengü'nün yazdığı metindir, etiketiyle görünür. Kaynağın
       İngilizce açıklaması altında kalır. Açıklaması boş satır sözlük maddesi olmayan başlıktır (kaynağın hatası), çıkarılır.
    2) veri/derleme/lehce_aciklamalar.json: [başlık, söz türü, açıklama]; açıklaması İngilizce kalan Çağatayca maddeler. Türkiye
       Türkçesinde aynı yazılışlı kelime olsa da (arpa, bal) yazılır, çünkü lehçe maddesi ondan ayrı gösterilir.
    3) Kalan "(bkz. hacâmet)" maddelerinde gösterilen maddenin kendi tanımı yazılır.
    Karşılık tablosundan sonra çağrılır: açıklama cümlelerindeki kelimeler Osmanlıca karşılık sayılmasın."""
    anlamli, n = _gercek_anlamlar(db), Counter()
    yol = DERLEME / "turkce_aciklamalar.json"
    kayitlar = {}
    for kid, kaynak, baslik, dili in db.execute("SELECT id, kaynak_id, baslik, aciklama_dili FROM kayit ORDER BY id"):
        kayitlar.setdefault((kaynak, baslik), []).append((kid, dili))
    for kaynak, baslik, aciklama in json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else ():
        bulunan = kayitlar.get((kaynak, baslik))
        if not bulunan or normal(baslik) in anlamli:  # başka bir kaynak bu arada açıklamış olabilir
            n["gereksiz"] += 1
            continue
        if not aciklama:
            for kid, _ in bulunan:
                _kayit_sil(db, kid)
            n["çıkarılan"] += 1
            continue
        _turkcesini_yaz(db, *bulunan[0], aciklama)
        n["açıklanan"] += 1
    yol = DERLEME / "lehce_aciklamalar.json"
    lehce = {(b, t): kid for kid, b, t in db.execute("SELECT id, baslik, soz_turu FROM kayit WHERE dil='lhc' AND aciklama_dili='en'")}
    for baslik, soz_turu, aciklama in json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else ():
        kid = lehce.pop((baslik, soz_turu), None)
        if kid:
            _turkcesini_yaz(db, kid, "en", aciklama)
            n["lehçe"] += 1
    if lehce:
        n["İngilizce kalan lehçe"] = len(lehce)

    anlamli = _gercek_anlamlar(db)
    sesli = {}
    for norm in anlamli:
        sesli.setdefault(_harf(norm), []).append(norm)
    gonderen = {}
    for kid, norm, kaynak, metin in db.execute("""SELECT k.id, k.norm, k.kaynak_id, a.metin FROM kayit k JOIN anlam a ON a.kayit_id=k.id
                                                  WHERE k.aciklama_dili='tr' AND k.dil!='lhc' ORDER BY k.id, a.sira""").fetchall():
        if norm not in anlamli and GONDERME.match(metin):
            gonderen.setdefault(kid, (norm, kaynak, metin))
    for kid, (norm, kaynak, metin) in gonderen.items():
        hedefler = re.sub(r"\s*-\s+-?|-$", lambda e: "" if e.group().strip() == "-" else "-", GONDERME.sub("", metin))  # "şi- lâh-dâr"
        for h in re.split(r"[,;.()\[\]]| ve ", hedefler):
            h = h.strip(" \"'“”:→")
            aday = next((x for x in [normal(h), *sesli.get(_harf(h), ())] if x in anlamli and x != norm), None) if _harf(h) else None
            if aday:
                ayni = [m for k, m in anlamli[aday] if k == kaynak] or [m for _, m in anlamli[aday]]
                tanim = "; ".join(dict.fromkeys(re.sub(r"\s*\(bkz\b[^)]*\)?", "", m).strip(" ,;.") for m in ayni[:3]))
                if len(tanim) > 400:
                    tanim = tanim[:400].rsplit(";", 1)[0]
                if tanim:
                    _basa_anlam_ekle(db, kid, f"{h}: {tanim}", None)
                    n["göndermesi açılan"] += 1
                    break
        else:
            n["göndermesi açılamayan"] += 1
    print(f"  Türkçe açıklamalar: {dict(n)}")


def iyelik(ad):
    """Kişi adına ilgi eki: Oğuz Atay → Oğuz Atay'ın, Fuzûlî → Fuzûlî'nin."""
    unluler = [h for h in kucuk(ad) if h in "aâeêıiîoôöuûü"]
    ek = {"a": "ın", "â": "ın", "ı": "ın", "e": "in", "ê": "in", "i": "in", "î": "in", "o": "un", "ô": "un", "u": "un", "û": "un",
          "ö": "ün", "ü": "ün"}[unluler[-1] if unluler else "i"]
    return f"{ad}'{'n' if kucuk(ad[-1]) in 'aâeêıiîoôöuûü' else ''}{ek}"


def _kucult(ad, kelimeler, canli=False):
    """Metinde küçük harfle geçmediği için büyük kalan ad: ilk sözcük sözlükte cins adıysa (Gemi makineleri) ya da soyadı olarak da
    kullanıldığı hâlde bitki ve hayvan adında renk, boy, yer bildiriyorsa (Küçük balaban) küçültülür."""
    s = ad.split()
    if len(s) < 2 or not s[-1][:1].islower() or s[0][1:2].isupper():
        return ad
    if normal(s[0]) not in kelimeler and not (canli and s[1][:1].islower() and kucuk(s[0]) in CANLI_SIFAT):
        return ad
    return kucuk(ad[0]) + ad[1:]


ES_ACIKLAMA = {"başka adı": "“{}” ile aynı anlamda.", "bilimsel adı": "“{}” adlı canlının bilimsel adı.", "kısaltması": "“{}” adının kısaltması."}


def _es_yazimi(ad, asil, iliski, cins):
    """Eş adın baş harfi: asıl madde küçük harfle yazılan bir cins adsa tek sözcüklü eş adı da öyledir (göstergebilim, semiyoloji)."""
    if asil[:1].islower() and " " not in ad and ad[1:].islower() and iliski == "başka adı":
        return kucuk(ad[0]) + ad[1:]
    return _kucult(ad, cins) if iliski == "başka adı" else ad


def _uyarlama(d):
    """Aynı adlı maddelerde kitap önce, ondan uyarlanan film, dizi ve albüm sonra gelir (Çalıkuşu)."""
    return bool(d["sinif"] == "eser" and re.search(r"\b(?:film|dizi|albüm|şarkı|bale|tekli)", f"{d.get('nitelik') or ''} {d['tanim'][-60:]}", re.I))


# Tanım değil, aynı adlı maddelerin listesine giriş: "Bree, şu anlamlara geliyor olabilir;"
AYRIM_SAYFASI = re.compile(r"(?i)\b(?:şu (?:madde|kişi|anlam|yapı|yer|devlet)\w*|anlamlara) (?:\w+ ){0,2}"
                           r"(?:olabilir|edebilir|niteleyebilir|içerebilir|kullanılabilir|gel\w+)\s*[;:.]?$"
                           r"|\bmay refer to\b|\bfarklı anlamlar belirt\w+\.?$|^(?:→|bkz|bakınız)|(?:için|ayrıca) (?:bkz|bakınız)\b"
                           r"|(?<![dt][ıiuü]r)(?<!film)[,;:]$|^(?:ile|ve|olarak) |\b(?:ile|ve|olan)'n?[ıi]n\b")   # yarım cümle, düşmüş formül


def aktar_vikipedi(y, db, baska):
    """Kavram ve canlı adları (sözlükte Türkçe anlamı yoksa), kişi, eser, kurum, yapı ve yer maddeleri, yazar sayfalarındaki eserler.
    Tanım, maddenin ilk cümlesidir. Maddenin kendi metninin verdiği eş adlar ("göstergebilim", "semiyoloji") ayrı kayıt olur. Kayıtlar en sonda eklenir: id'leri sözlük kayıtlarından büyüktür (bilgi: ansiklopedi_ilk_id).
    baska listesine Vikipedi yönlendirmeleri (başka ad, başlık) eklenir."""
    ilk = db.execute("SELECT max(id) + 1 FROM kayit").fetchone()[0]
    db.execute("INSERT INTO bilgi VALUES ('ansiklopedi_ilk_id', ?)", (str(ilk),))
    kelime, ozel, koy_adi = turkce_anlamli(db), turkce_anlamli(db, ozel=True), yalniz_koy_adlari(db)
    cins = {r[0] for r in db.execute("SELECT norm FROM kayit WHERE tur!='özel ad'")} - {normal(b) for b in ozel}
    n, eserler, koyler = Counter(), {}, {}

    def ekle(baslik, tur, sinif, anlamlar, fts, **k):
        n[sinif] += 1
        y.kayit(baslik=baslik, dil="tr", tur=tur, kaynak="vikipedi", sinif=sinif, anlamlar=anlamlar, fts_metin=fts, **k)

    adlar, esler = [], []
    for d in sorted(_vikipedi(), key=_uyarlama):
        b, sinif, nitelik = d["baslik"], d["sinif"], d.get("nitelik")
        sayfa, nb = d.get("sayfa") or b, normal(b)
        if not nb or AYRIM_SAYFASI.search(d.get("tanim") or ""):
            continue
        if sinif == "köy":
            koyler.setdefault(normal(b.split(",")[0]), []).append((b.split(",")[0], d["tanim"]))
            continue
        for ad, yil, tur in d.get("eserler", ()):
            eserler.setdefault(normal(ad), []).append((ad, yil, tur, b))
        if sinif in OZEL_SINIF:
            if sinif == "yer" and (nb in ozel and nb not in koy_adi or nb in kelime) and not nitelik:
                continue  # Ankara: Vikisözlük'te tanımı var
            tur = "özel ad"
        else:
            if nb in kelime:
                continue  # sözlükteki tanım yeter
            b = _kucult(b, cins, sinif == "canlı")
            tur = "özel ad" if b[:1].isupper() else "söz öbeği" if " " in b else "kelime"
            if tur == "özel ad" and nb in ozel and nb not in koy_adi:
                continue
        esler += [(ad, iliski, b, sinif, d["tanim"], sayfa) for ad, iliski in d.get("es", ())]
        # Tam metin araması: kavram ve eserde tanım da aranır; kişi, yapı ve yerde yalnız ad
        ekle(b, tur, sinif, [(d["tanim"], nitelik)], b if sinif in ("kişi", "yapı", "yer", "kurum") else f"{b} {d['tanim']}",
             soz_turu=nitelik, kaynak_sayfa=sayfa, ilgililer=[(e[0], "eserleri") for e in d.get("eserler", ())[:40]])
        adlar += [(normal(a), b) for a in d.get("baska", ())]
        if sinif == "eser":
            eserler.setdefault(nb, []).append(d["tanim"])  # aynı adlı liste eserini elemek için
    for nb, liste in eserler.items():
        maddeli = [x for x in liste if isinstance(x, str)]
        anlamlar, kisiler, ad = [], [], None
        for x in liste:
            if isinstance(x, str):
                continue
            baslik, yil, tur, sahip = x
            if any(sahip in t or sahip.split()[-1] in t for t in maddeli) or sahip in kisiler:
                continue  # eserin kendi maddesi var ya da aynı yazar iki kez listelemiş
            ad = ad or baslik
            kisiler.append(sahip)
            anlamlar.append((f"{iyelik(sahip)} {ESER_ADI.get(tur, 'eseri')}{f' ({yil})' if yil else ''}.", tur))
        if anlamlar:  # aynı adlı eserler (Divan, Şiirler) tek kayıtta toplanır
            ekle(ad, "özel ad", "eser", anlamlar[:60], f"{ad} {' '.join(kisiler[:60])}", soz_turu="eser",
                 ilgililer=[(k, "eser sahibi") for k in kisiler[:60]])
            n["eser (yazar listelerinden)"] += 1
    # Köy, mahalle ve belde adlarının çoğu Vikisözlük'ten gelir; burada yalnız eksik adlar, adaşlar tek kayıtta
    var = {r[0] for r in db.execute("SELECT DISTINCT norm FROM kayit")}
    for nb, liste in koyler.items():
        if nb and nb not in var:
            ekle(liste[0][0], "özel ad", "yer", [(t, None) for t in dict.fromkeys(t for _, t in liste)], liste[0][0])
            n["yer (eksik köy ve mahalle adı)"] += 1
    hepsi = {r[0] for r in db.execute("SELECT DISTINCT norm FROM kayit")} | {r[0] for r in db.execute("SELECT DISTINCT norm FROM cekim")}
    for ad, iliski, asil, sinif, tanim, sayfa in esler:
        if normal(ad) in hepsi:
            continue
        hepsi.add(normal(ad))
        if iliski == "başka adı" and re.fullmatch(r"[A-Z][a-z]+ [a-z]+", ad) and re.search(rf"\({ad}\W.*(?:familya|tür|cins|hayvan|bitki)", tanim):
            iliski = "bilimsel adı"
        ad = _es_yazimi(ad, asil, iliski, cins)
        tur = "özel ad" if sinif in OZEL_SINIF or ad[:1].isupper() else "söz öbeği" if " " in ad else "kelime"
        ekle(ad, tur, sinif, [(f"{ES_ACIKLAMA.get(iliski, '“{}” teriminin ' + iliski + '.').format(asil)} {tanim}", None)], ad,
             kaynak_sayfa=sayfa, ilgililer=[(asil, "asıl madde")])
        n["eş ad"] += 1
    baska += [x for x in dict.fromkeys(adlar) if len(x[0]) > 2 and x[0] not in hepsi]
    print(f"  Vikipedi: {dict(n)}; {len(baska)} başka ad")


def bagla_baska_adlar(db, baska):
    """Vikipedi yönlendirmeleri ("Halide Edip" → "Halide Edib Adıvar") çekim sözlüğüne: aramada doğru maddeye götürür.
    Tanık derlemi dizini kurulduktan sonra çağrılır; yoksa metin satırları bu adlara da bağlanır."""
    db.executemany("INSERT INTO cekim VALUES (?,?)", baska)


# ---- Türk lehçeleri -----------------------------------------------------------------------------------------------
LEHCELER = {"Azerice": "Azerbaycan Türkçesi", "Tatarca": "Tatarca", "Özbekçe": "Özbekçe", "Kırım Tatarcası": "Kırım Tatarcası", "Kırım Tatarca": "Kırım Tatarcası",
            "Kırımtatarca": "Kırım Tatarcası", "Türkmence": "Türkmence", "Kumanca": "Kumanca", "Kazakça": "Kazakça", "Kırgızca": "Kırgızca", "Yakutça": "Yakutça",
            "Başkurtça": "Başkurtça", "Uygurca": "Uygurca", "Şorca": "Şorca", "Tuvaca": "Tuvaca", "Kumukça": "Kumukça", "Çuvaşça": "Çuvaşça", "Altayca": "Altayca",
            "Karaçay Balkarca": "Karaçay-Balkarca", "Karaçay-Balkarca": "Karaçay-Balkarca", "Karaçay-Malkarca": "Karaçay-Balkarca", "Karakalpakça": "Karakalpakça",
            "Gagavuzca": "Gagavuzca", "Karayca": "Karayca", "Hakasça": "Hakasça", "Nogayca": "Nogayca", "Salarca": "Salarca", "Çağatayca": "Çağatayca",
            "Halaçça": "Halaçça", "Kırımçakça": "Kırımçakça"}
_LEHCE_ATLA = {"Özel ad", "Harf", "Rakam", "Son ek", "Ön ek", "Kısaltma"}


def aktar_lehceler(y, db, yol):
    """Türkçe Vikisözlük'ün Türk lehçeleri maddeleri (dil='lhc', sinif='lehçe'); lehçenin adı tanımın etiketindedir.
    Türkiye Türkçesiyle hem yazılışı hem anlamı aynı olan kelime (domuz: domuz) alınmaz. Kayıtlar ansiklopedik maddelerden de
    sonra gelir; Türkçe kelimelerin anlamı aranırken kullanılmaz (cozumleme, cikarim, ceviri dil!='lhc' koşulu taşır)."""
    var = {r[0] for r in db.execute("SELECT DISTINCT norm FROM kayit")} | {r[0] for r in db.execute("SELECT DISTINCT norm FROM cekim")}
    n, latin = Counter(), []
    with gzip.open(yol, "rt", encoding="utf-8") as f:
        for satir in f:
            if '"lang_code": "tr"' in satir:
                continue
            d = json.loads(satir)
            lehce, b, soz_turu = LEHCELER.get(d.get("lang")), d.get("word", "").strip(), d.get("pos_title")
            if not lehce or not b or soz_turu in _LEHCE_ATLA:
                continue
            anlamlar = [(s["glosses"][-1].strip(), ", ".join([lehce] + [e for e in s.get("raw_tags", []) if "error" not in e][:1]))
                        for s in d.get("senses", []) if s.get("glosses") and not s.get("form_of")]
            anlamlar = [(a, e) for a, e in anlamlar if a and not re.search(r"gerekiyor|^\W+$|Lua", a)]
            nb = normal(b)
            if not anlamlar or not nb or all(normal(a.strip(" .")) == nb for a, _ in anlamlar):
                continue
            okunus = next((x["form"] for x in d.get("forms", []) if "transliteration" in x.get("tags", []) and "gerekiyor" not in x["form"]), None)
            y.kayit(baslik=b, dil="lhc", tur="söz öbeği" if " " in b else "kelime", kaynak="trwikt", sinif="lehçe", soz_turu=soz_turu,
                    koken_ayrinti=lehce, ceviri=okunus, anlamlar=anlamlar)
            n[lehce] += 1
            # Türkiye klavyesiyle yazılınca da bulunsun: səhər → seher, qızıl → kızıl, өмір (ömĭr) → ömir
            sade = normal((okunus or b).translate(str.maketrans("əäqxŋñğýwĭĕăϑ", "eekhnnğyviaas")).replace("ʻ", "").replace("ʼ", ""))
            if sade != nb and re.fullmatch(r"[a-zçğıöşüâîû' -]{2,}", sade) and sade not in var:
                latin.append((sade, b))
    db.executemany("INSERT INTO cekim VALUES (?,?)", dict.fromkeys(latin))
    print(f"  Türk lehçeleri: {sum(n.values())} kayıt ({dict(n)}), {len(set(latin))} sade yazılış")


# ---- Bengü'nün kendi eser verisi ----------------------------------------------------------------------------------
_ANONIM = {"anonim-turku": "Anonim türkü", "anonim-mani": "Anonim mani", "anonim-ninni": "Anonim ninni", "anonim-agit": "Anonim ağıt",
           "anonim-tekerleme": "Tekerleme ya da bilmece", "anonim-anlati": "Anonim halk anlatısı (destan, masal, efsane)",
           "anonim-halk": "Anonim halk şiiri", "anonim-ilahi": "Anonim ilahi", "anonim-divan": "Şairi belirsiz divan şiiri",
           "nasreddin-hoca": "Nasreddin Hoca fıkrası", "dede-korkut": "Dede Korkut Kitabı'ndan bir boy"}
# Adı olmayan parçalar: "Hikmet-110", "Beşinci Gazel", "Marifetname/16", "Kafiye-i Nûn"
_ADSIZ = re.compile(r"\d|^(?:gazel|kaside|bölüm|kısım|giriş|önsöz|mukaddime|dîbâce|bâb|bab|fasıl|kıt'?a|rubâ[iî]|beyit|müfred|tarih|münâcât|na't|kafiye|ez-kafiye)\b|"
                    r"(?:birinci|ikinci|üçüncü|dördüncü|beşinci|altıncı|yedinci|sekizinci|dokuzuncu|onuncu|ıncı|inci|uncu|üncü|dizin|içindekiler)\b", re.I)


def aktar_eserler(y, db):
    """Tanık derlemindeki adlı metinler (türkü, şiir, hikâye …), eser kataloğu ve yazar sayfalarındaki eserler madde olur.
    Aynı adlı eserler tek kayıttadır; Vikipedi'den aynı yazarın eseri olarak gelmiş ad yinelenmez."""
    yazar = {i: g or a for i, a, g in db.execute("SELECT id, ad, gorunen FROM yazar")}
    var = {}
    for norm, metin in db.execute("SELECT k.norm, a.metin FROM kayit k JOIN anlam a ON a.kayit_id=k.id WHERE k.sinif='eser'"):
        var[norm] = var.get(norm, "") + " " + normal(metin)
    ilk = dict(db.execute("SELECT metin_id, metin FROM satir WHERE sira=0"))
    # Şiirde dizeler kısadır; ortalama satır uzunluğu düzyazıyı ayırır
    kisa = {m for m, u in db.execute("SELECT metin_id, avg(length(metin)) FROM satir GROUP BY metin_id") if u < 60}
    eserler = {}

    def topla(ad, yid, tanim, etiket):
        ad = re.sub(r"\s*\((?:şiir|türkü|hikâye|öykü|fıkra|roman)\)$", "", ad).strip()
        nb, kisi = normal(ad), yazar.get(yid)
        if len(nb) < 3 or not kisi or _ADSIZ.search(ad) or (yid not in _ANONIM and normal(kisi.split()[-1]) in var.get(nb, "")):
            return
        kayit = eserler.setdefault(nb, (ad, {}))
        kayit[1].setdefault(yid, (tanim, etiket, kisi))

    for mid, yid, eser, sayfa in db.execute("SELECT id, yazar_id, eser, sayfa FROM metin ORDER BY id").fetchall():
        ust, _, alt = sayfa.partition("/")
        dize = f" {'İlk dizesi' if mid in kisa else 'Başlangıcı'}: “{ilk[mid][:110].rstrip(' ,;')}{'…' if len(ilk[mid]) > 110 else ''}”" if ilk.get(mid) else ""
        ad = alt.split("/")[-1] if alt else eser if "/" not in eser else ust
        tanim = _ANONIM.get(yid) or f"{iyelik(yazar.get(yid) or '')} {'şiiri' if mid in kisa else 'yazısı'}"
        topla(ad, yid, f"{tanim}{f' ({ust})' if alt else ''}; tam metni tanık derlemindedir.{dize}", "tanık derlemi")
        if alt and yid not in _ANONIM:
            topla(ust, yid, f"{iyelik(yazar.get(yid) or '')} eseri; metni tanık derlemindedir.", "tanık derlemi")
    for yid, ad, tur, yil, kitap, notu in db.execute("SELECT yazar_id, ad, tur, yil, kitap, notu FROM katalog").fetchall() + \
            db.execute("SELECT yazar_id, ad, tur, tarih, NULL, notu FROM eser").fetchall():
        ek = ", ".join(x for x in (yil, f"{kitap} adlı kitabında" if kitap else None) if x)
        topla(ad, yid, f"{iyelik(yazar.get(yid) or '')} eseri ({', '.join(x for x in (tur, ek) if x) or 'tür belirtilmemiş'}).{' ' + notu if notu else ''}", "eser kataloğu")
    for ad, kisiler in eserler.values():
        kaynak = "vikikaynak" if any(e == "tanık derlemi" for _, e, _ in kisiler.values()) else "bengu"
        y.kayit(baslik=ad, dil="tr", tur="özel ad", kaynak=kaynak, sinif="eser", soz_turu="eser", anlamlar=[(t, None) for t, _, _ in kisiler.values()],
                ilgililer=[(k, "eser sahibi") for i, (_, _, k) in kisiler.items() if i not in _ANONIM],
                fts_metin=f"{ad} {' '.join(k for _, _, k in kisiler.values())}")
    print(f"  Bengü'nün eser verisi: {len(eserler)} yeni eser maddesi")
