"""Bengü — beyit / tamlama çözümleyici.

Bir mısra, beyit ya da Osmanlıca ifadeyi kelime kelime sözlükte arar:
  - Önce 3 ve 2 kelimelik dizileri bütün olarak dener (serv-i revân, dil-i nâşâd, kîl ü kāl …)
  - Tek kelimede: tam eşleşme → çekim sözlüğü → bilinen ekleri atma (Türkçe ve eski Anadolu Türkçesi ekleri,
    Farsça/Arapça çoğul ekleri)
  - Farsça tamlama (izafet) ekini "-i / -ı / -yi" ve bağlama "ü / u" ayrıca işaretler
  - Çekimli fiiller: fiil eklerini atıp mastarı bulur (yaşatırsak → yaşatmak, yaşar → yaşamak)
  - Hiçbiri tutmazsa eski ve yöresel biçimler (eski_yazim.py): gız → kız, kılğay → kılmak, bolmaz → olmaz, severem → sevmek
Metin üretmez: her satırdaki anlam, sözlükteki bir kaydın tanımıdır. İlk gerçek tanım gösterilir ("o: o" gibi kendini
tekrar eden tanımlar atlanır); öteki tanımlar "Diğer anlamlar"da kalır. Anlam modeliyle bağlama göre seçim denendi: küçük
model sık kelimelerde çoğunlukla seyrek anlamı seçtiği için (ayak: "uyak", göz: "kaynak") kullanılmaz.
"""
import re

from .eski_yazim import SOZLER, Cozucu, eski_fiil, ne_fiili
from .normal import kucuk, normal
from .sik_kelime import CEKIM, SIK, fiil_adaylari, fiil_koku

KELIME = re.compile(r"[A-Za-zÇĞİÖŞÜçğıöşüÂÎÛâîûÊêĀāĪīŪūḤḥḲḳṬṭṢṣẒẓʿʾ’'‘ñŋ]+(?:-[A-Za-zÇĞİÖŞÜçğıöşüÂÎÛâîûĀāĪīŪūʿʾ’'‘]+)*")
IZAFET = {"i", "ı", "u", "ü", "yi", "yı", "yu", "yü"}
BAGLAMA = {"ü", "u", "vü", "vu"}  # Farsça "ve" bağlacı: kîl ü kāl
# En uzundan kısaya: Türkiye Türkçesi ekleri + eski Anadolu Türkçesi + Farsça/Arapça çoğul
EKLER = sorted(set("""
    lar ler ları leri ların lerin larda lerde lardan lerden larına lerine larını lerini
    ım im um üm ın in un ün ı i u ü sı si su sü yı yi yu yü a e ya ye na ne da de ta te dan den tan ten nda nde ndan nden
    ımız imiz umuz ümüz ınız iniz unuz ünüz mız miz muz müz nız niz nuz nüz
    la le yla yle ca ce ça çe ki dır dir dur dür tır tir tur tür
    mak mek mış miş muş müş dı di du dü tı ti tu tü sın sin sun sün
    ub üb ıb ib up üp ıp ip ıcak icek ucak ücek dukça dükçe dıkça dikçe
    uñ üñ ıñ iñ nuñ nüñ nıñ niñ uñuz üñüz ıñız iñiz idi ıdı udu üdü imiş ımış umuş
    an ân hâ ha ât at ın ine ına ünü unu ını ini ısı isi usu üsü sına sine
    uz üz ız iz yuz yüz yız yiz elim alım elüm alum eyim ayım dım dim dum düm sun sün
    ında inde unda ünde ından inden undan ünden sında sinde sunda sünde sından sinden sundan sünden
    """.split()), key=len, reverse=True)
UNLULER = set("aeıioöuü")
YUMUSAMA = {"b": "p", "c": "ç", "d": "t", "ğ": "k", "g": "k"}
# Fiil çekim ekleri (sondan başa atılır): yaşatırsak → yaşat+ır+sak → yaşatmak, yaşar → yaşa+r → yaşamak
FIIL_EKLER = sorted(set("""
    sak sek sam sem san sen sanız seniz salar seler sa se ken
    ar er ır ir ur ür r ıyor iyor uyor üyor yor acak ecek yacak yecek malı meli
    dı di du dü tı tı ti tu tü dım dim dum düm dın din dun dün dık dik duk dük tık tik tuk tük dılar diler dular düler
    mış miş muş müş arak erek yarak yerek ınca ince unca ünce yınca yince madan meden ıp ip up üp yıp yip
    an en yan yen ası esi ası abil ebil yabil yebil alım elim ayım eyim asın esin sın sin sun sün
    mam mem maz mez ma me ım im um üm ız iz uz üz
    t dır dir dur dür tır tir tur tür ıl il ul ül l n ış iş uş üş
    ydı ydi ydu ydü ydım ydim ydum ydüm ydın ydin ydun ydün ydık ydik yduk ydük ydınız ydiniz ydılar ydiler
    ymış ymiş ymuş ymüş ysa yse ysam ysem ysan ysen ysak ysek
    """.split()), key=len, reverse=True)
SIK_DEGIL = {"yare", "halim", "leyli", "kanı", "mail"}  # yâre-m: yara; Halime; kanı-ng: kan. Sık okunuşları yalnız eksiz biçimdedir
TEK_HARF = {"o"}  # tek harfli gerçek kelimeler
# Aynı yazılışlı bir maddesi olsa da metinde hemen her zaman çekimli biçim olan sık kelimeler
# (bakar: "öküz" değil bakmak; adı: "ahmak" değil ad). Öteki okuma "Başka okuma"da gösterilir.
YAYGIN_CEKIM = dict(c.split(":") for c in """
    olur:olmak oldu:olmak olmaz:olmak olacak:olmak eder:etmek etti:etmek etmez:etmek edecek:etmek edilir:edilmek
    ettirir:ettirmek dedi:demek der:demek derler:demek demez:demek gelir:gelmek geldi:gelmek gider:gitmek gitti:gitmek
    kaldı:kalmak ister:istemek istedi:istemek istemez:istemek verdi:vermek verecek:vermek başladı:başlamak
    geçer:geçmek geçmez:geçmek bilir:bilmek bilinmez:bilinmek çıkar:çıkmak çıktı:çıkmak çıkmaz:çıkmak baktı:bakmak
    bakar:bakmak döner:dönmek akar:akmak gör:görmek gördü:görmek görmez:görmek görecek:görmek bulunur:bulunmak
    buldu:bulmak açtı:açmak açar:açmak açmış:açmak açılır:açılmak çeker:çekmek indi:inmek biter:bitmek
    bitirir:bitirmek girmiş:girmek arar:aramak sever:sevmek sevdi:sevmek keser:kesmek gösterdi:göstermek
    kaçar:kaçmak çalar:çalmak alacak:almak alıyor:almak alınır:alınmak duyar:duymak uyur:uyumak artar:artmak
    diler:dilemek konar:konmak batar:batmak biner:binmek içti:içmek kalkar:kalkmak aşar:aşmak kaynar:kaynamak
    kırıldı:kırılmak koymaz:koymak itti:itmek kayboldu:kaybolmak korkar:korkmak yapacak:yapmak basar:basmak
    benzemez:benzemek bükülür:bükülmek tutar:tutmak okur:okumak gele:gelmek olan:olmak çıkan:çıkmak
    adı:ad günü:gün yeri:yer sözü:söz beni:ben ardı:art ardına:art ardında:art ardından:art
    """.split())
YAYGIN_CEKIM.update(CEKIM)
FIIL_BICIMI_TANIMI = re.compile(r"^(\S+m[ae]k) (?:fiilinin|eyleminin|işi\b)")  # "doğmak fiilinin görülen geçmiş zaman …"
# Anlam yerine dil bilgisi notu olan tanımlar: başka kayıtta gerçek anlam varsa o gösterilir
NOT_TANIMI = re.compile(r"(?:sözcüğünün|kavramının|kelimesinin) (?:farklı yazılışı|yanlış (?:kullanımı|yazılışı|yazımı)|belirtme çekimi)|fiilinin emir kipi|"
                        r"^Arapça harf-i târif")
KISA_EKLER = ["ye", "ya", "e", "a", "yi", "yı", "i", "ı", "de", "da", "den", "dan", "in", "ın", "ım", "im", "um", "üm", "un", "ün"]

# Eski Anadolu / Azerbaycan sahası Türkçesinde sık geçen biçimler (Bengü derlemesi; yaygın bilinen karşılıklar)
ESKI_BICIM = {
    "men": ("ben", "birinci tekil şahıs zamiri"), "menüm": ("benim", "ben zamirinin ilgi hâli"),
    "menim": ("benim", "ben zamirinin ilgi hâli"), "maña": ("bana", "ben zamirinin yönelme hâli"),
    "meni": ("beni", "ben zamirinin belirtme hâli"), "senüñ": ("senin", "sen zamirinin ilgi hâli"),
    "ol": ("o", "üçüncü tekil şahıs zamiri / işaret sıfatı"), "anı": ("onu", "o zamirinin belirtme hâli"),
    "aña": ("ona", "o zamirinin yönelme hâli"), "anuñ": ("onun", "o zamirinin ilgi hâli"), "anlar": ("onlar", "çokluk üçüncü şahıs"),
    "yoh": ("yok", "var olmayan"), "degül": ("değil", "olumsuzluk"), "değül": ("değil", "olumsuzluk"),
    "kamu": ("hep, bütün", "topluluk bildiren söz"), "bile": ("ile, birlikte", "birliktelik edatı"),
    "dahı": ("dahi, da", "pekiştirme / ekleme bağlacı"), "kim": ("ki", "bağlaç (eski metinlerde sıklıkla)"),
    "imdi": ("şimdi, öyleyse", "zaman / sonuç bildiren söz"), "nice": ("nasıl; ne kadar çok", "soru / miktar sözü"),
}


# İngilizce Vikisözlük'ten gelip Türkçe açıklaması sonradan yazılan başlıklar (araclar/aktar_ek.aktar_turkce_aciklamalar). Çoğu
# çekimli biçim (önünde, bırak), söz öbeği ya da eski yazım (oġul) olduğundan çözümlemede kelimenin kökü ve bugünkü biçimi önce gelir.
SONRADAN = """(k.kaynak_id IN ('enwikt-tr','enwikt-ceviri','enwikt-ota','enwikt-otk')
               AND EXISTS(SELECT 1 FROM anlam WHERE kayit_id=k.id AND sira=0 AND etiket='Bengü açıklaması'))"""
# Ek atılarak bulunan köke yeğlenen eski kelimeler (kendü "ken-dü" değildir): çekimli biçim ve ek olmayanlar
ESKI_KELIME = f"""{SONRADAN} AND k.kaynak_id IN ('enwikt-ota','enwikt-otk') AND k.tur!='ek' AND k.baslik NOT LIKE '%-%'
                  AND k.norm NOT LIKE '%dan' AND k.norm NOT LIKE '%den' AND NOT EXISTS(SELECT 1 FROM cekim WHERE norm=k.norm)"""


def _kayit(db, n, yazilan=None, ozel=False, kosul=f"NOT {SONRADAN}"):
    """Bir biçim için en uygun kayıt: Türkçe açıklamalı; birebir yazılışı tutan, sonra Osmanlıca/Ar/Fa öncelikli.
    Anlamı yalnız kelimenin kendisi olan kayıt ("o: o", "bir: bir") ve böyle tanımlar atlanır: ilk gerçek tanım seçilir."""
    adaylar = db.execute(f"""
        SELECT k.id, k.baslik, k.osmanli, k.koken, k.dil, k.tur
        FROM kayit k WHERE k.norm=? AND k.tur NOT IN ({"'kısaltma'" if ozel else "'özel ad','kısaltma'"}) AND k.aciklama_dili='tr' AND k.dil!='lhc'
          AND EXISTS(SELECT 1 FROM anlam WHERE kayit_id=k.id) AND {kosul}
        ORDER BY k.kaynak_id='bengu' DESC, (lower(k.baslik)=lower(?)) DESC,
                 EXISTS(SELECT 1 FROM anlam WHERE kayit_id=k.id AND sira<0) DESC,  -- seçilmiş ana anlamı olan (ana_anlam.json)
                 (k.baslik NOT LIKE '%’%' AND k.baslik NOT LIKE '%''%') DESC,
                 (k.dil='ota' OR k.koken IN ('Ar','Fa')) DESC, k.tur='kelime' DESC, k.osmanli IS NOT NULL DESC, k.id LIMIT 6""",
                         (n, yazilan or n)).fetchall()
    ilk = None
    for k in adaylar:
        anlamlar = [r[0] for r in db.execute("SELECT metin FROM anlam WHERE kayit_id=? ORDER BY sira", (k["id"],))]
        gercek = [a for a in anlamlar if _gercek_tanim(a, k["baslik"])]
        d = {"baslik": k["baslik"], "osmanli": k["osmanli"], "koken": k["koken"], "dil": k["dil"], "tur": k["tur"],
             "anlam": (gercek or anlamlar or [None])[0], "anlamlar": gercek[:12]}
        if gercek:
            return d
        ilk = ilk or d
    return ilk


def _gercek_tanim(metin, baslik):
    """Tanım kelimenin kendisini tekrar etmiyorsa (o → "o") ve yalnız bir dil bilgisi notu değilse gerçek tanımdır."""
    m = normal(re.sub(r"\(.*?\)|[.:;,!]", " ", metin or "")).strip()
    return bool(m) and m != normal(baslik) and not NOT_TANIMI.search(metin)


def _sik(db, bicim):
    """Sık kelimenin seçilmiş okunuşu (sik_kelime.SIK); sözlükteki aynı yazılışlı kayıtların tanımları "Diğer anlamlar"a kalır."""
    baslik, anlam = SIK[bicim]
    k = _kayit(db, normal(baslik), baslik) or {}
    y = db.execute("SELECT osmanli, koken FROM kayit WHERE norm=? AND baslik=? AND kaynak_id='enwikt-ota' AND osmanli GLOB '*[ء-ی]*' ORDER BY id LIMIT 1",
                   (normal(baslik), baslik)).fetchone()
    return {"baslik": baslik, "osmanli": y and y["osmanli"], "koken": y and y["koken"], "dil": k.get("dil"), "tur": k.get("tur") or "kelime",
            "anlam": anlam, "anlamlar": k.get("anlamlar") or []}


def _bul(db, kelime):
    """Tek kelime → (kayıt, sözlük biçimi, yol)"""
    kk = kucuk(kelime).replace("’", "'").strip("'")
    if kk in SIK:
        return _sik(db, kk), normal(SIK[kk][0]), "tam"
    k, b, yol = _bul_sozluk(db, kelime)
    if k and yol in ("ek", "çekim") and b in SIK and (not re.search("[âîû]", kk) or re.search("[âîû]", SIK[b][0])):  # yarim → yar → yâr
        return _sik(db, b), normal(SIK[b][0]), yol
    return k, b, yol


def _bul_sozluk(db, kelime):
    n = normal(kelime)
    if len(n) < 2 and n not in TEK_HARF:
        return None, n, None
    asil = YAYGIN_CEKIM.get(kucuk(kelime))
    if asil:
        k = _kayit(db, asil)
        if k:
            return k, asil, "fiil" if asil.endswith(("mak", "mek")) else "ek"
    mastar, kesin = fiil_koku(n)  # uyandı → uyanmak ("uyan": at gemi değil)
    if kesin:
        k = _kayit(db, mastar)
        if k:
            return k, mastar, "fiil"
    k = _kayit(db, n, kelime)
    if k:
        m = FIIL_BICIMI_TANIMI.match(k["anlam"] or "")
        fk = m and _kayit(db, normal(m.group(1)))
        if fk:
            return fk, normal(m.group(1)), "fiil"
        return k, n, "tam"
    k = _kayit(db, mastar) if mastar else None
    if k:
        return k, mastar, "fiil"
    for mastar, ad in fiil_adaylari(n) if not re.search("[âîûÂÎÛ]", kelime) else ():  # budanmış → budanmak (bu'dân + -mış değil)
        k = _kayit(db, mastar)
        if k and not (ad and (_kayit(db, ad) or _kayit(db, ad[:-1] + "t"))):
            return k, mastar, "fiil"
    mastar = None if re.search("[âîûÂÎÛ]", kelime) else eski_fiil(n, lambda m: _kayit(db, m), lambda a: (_kayit(db, a) or {}).get("koken") in ("Ar", "Fa"))
    k = _kayit(db, mastar) if mastar else None
    if k:  # boluban → olmak ("bol" değil), sormayasın → sormak
        return k, mastar, "fiil"
    k, b, y = _bul_ekli(db, n)
    if k:
        eski = y == "ek" and _kayit(db, n, kelime, kosul=ESKI_KELIME)
        return (eski, n, "tam") if eski else (k, b, y)
    k = _kayit(db, n, kelime, ozel=True)  # son çare: özel ad (Sa'dâbâd …)
    return (k, n, "özel ad") if k else (None, n, None)


def _fiil(db, aday, kosul=f"NOT {SONRADAN}"):
    """Fiil kökü → mastar kaydı (gid → gitmek, bahşed → bahşetmek). Anlamı yalnız başka bir mastar olan kayıt
    ("gidmek: gitmek") bulunursa yumuşamasız biçim yeğlenir."""
    bulunan = []
    for kok in dict.fromkeys((aday, aday[:-1] + YUMUSAMA.get(aday[-1], aday[-1]))):
        for mastar in (kok + "mek", kok + "mak"):
            k = _kayit(db, mastar, kosul=kosul)
            if k:
                if len((k["anlam"] or "").split()) > 1:
                    return k, mastar
                bulunan.append((k, mastar))
    return bulunan[0] if bulunan else (None, None)


def _bul_ekli(db, n):
    for (lem,) in db.execute("SELECT DISTINCT lemma FROM cekim WHERE norm=? LIMIT 3", (n,)):
        k = _kayit(db, normal(lem))
        if k:
            return k, normal(lem), "çekim"
    # Ekleri sırayla at (iki kata kadar: gönüllerimizde → gönüller+imiz+de)
    adaylar = [n]
    for _ in range(3):
        yeni = []
        for a in adaylar:
            for ek in EKLER:
                if a.endswith(ek) and len(a) - len(ek) >= 2:
                    kok = a[:-len(ek)]
                    if len(ek) >= 4 and ek[0] == "s" and kok[-1] not in UNLULER:
                        continue  # -sından yalnız ünlüyle biten köke gelir (kapı-sından); ders-inden böyle bölünmez
                    govdeler = tuple(dict.fromkeys((kok, kok[:-1] + YUMUSAMA.get(kok[-1], kok[-1]))))
                    # Önce iki gövde de sözlükte aranır (ardından → art), sonra ünlü düşmesi ve fiil denenir
                    for aday in govdeler:
                        k = _kayit(db, aday) if len(aday) >= 2 else None
                        if k and (len(aday) >= 3 or len(n) <= 4):
                            return k, aday, "ek"
                    for aday in govdeler:
                        # ünlü düşmesi: gönlüm → gönül, ağzı → ağız
                        if len(aday) >= 3:
                            for u in "ıiuü":
                                dusme = aday[:-1] + u + aday[-1]
                                k = _kayit(db, dusme)
                                if k:
                                    return k, dusme, "ek"
                            fk, fm = _fiil(db, aday)
                            if fk:
                                return fk, fm, "ek"
                    yeni.append(kok)
        adaylar = [a for a in dict.fromkeys(yeni) if len(a) >= 3][:12]
        if not adaylar:
            break
    k, mastar = _fiil_coz(db, n)
    if k:
        return k, mastar, "fiil"
    return None, n, None


def _fiil_coz(db, n):
    """Çekimli fiil → mastar: fiil eklerini sondan atarak gövdeleri toplar; mastarı sözlükte olan en uzun gövdeyi seçer
    (yaşar: yaşa+r → yaşamak, yaş+ar → yaşmak değil; yaşatırsak → yaşatmak)."""
    govdeler, sira = {}, [n]
    for derinlik in range(5):
        yeni = []
        for a in sira:
            for ek in FIIL_EKLER:
                if a.endswith(ek) and len(a) - len(ek) >= 2:
                    g = a[:-len(ek)]
                    if g not in govdeler:
                        govdeler[g] = derinlik
                        yeni.append(g)
        sira = yeni[:40]
        if not sira:
            break
    for g in sorted(govdeler, key=lambda g: (-len(g), govdeler[g])):
        if len(g) < 2:
            continue
        k, mastar = _fiil(db, g)
        if k:
            return k, mastar
    return None, None


def _baska_okuma(db, n, secilen, yazilan=""):
    """Ekli okunuşu da olası kelimeler: aşkın = 'aşkın' (aşan) ya da aşk + -ın. Derlemde kökü daha sık geçiyorsa gösterilir."""
    for ek in KISA_EKLER:
        if n.endswith(ek) and len(n) - len(ek) >= 3:
            kok = n[:-len(ek)]
            k = _kayit(db, kok)
            if k and normal(k["baslik"]) != normal(secilen):
                f_kok = db.execute("SELECT count(*) FROM satir_dizin WHERE norm=?", (kok,)).fetchone()[0]
                f_tam = db.execute("SELECT count(*) FROM satir_dizin WHERE norm=?", (n,)).fetchone()[0]
                if f_kok >= 3 * max(f_tam, 1) and f_kok >= 10:
                    return {"bicim": k["baslik"], "ek": "-" + ek, "anlam": k["anlam"]}
    # Çekim sözlüğündeki fiil okuması: korkma → korkmak
    for (lem,) in db.execute("SELECT DISTINCT lemma FROM cekim WHERE norm=? LIMIT 3", (n,)):
        mastar = normal(lem)
        k = mastar.endswith(("mak", "mek")) and mastar != normal(secilen) and _kayit(db, mastar)
        if k:
            return {"bicim": k["baslik"], "ek": "(fiil)", "anlam": k["anlam"]}
    # Fiil okuması: yürü (emir) → yürümek. Düzeltme işaretli biçim (yâr) ve ne / tek emir değildir.
    fk, fm = (None, None) if n in ("ne", "tek") or re.search("[âîûÂÎÛ]", yazilan) else _fiil(db, n)
    gonderme = fk and re.fullmatch(r"\w+m[ae]k", fk["anlam"] or "") and not _kayit(db, normal(fk["anlam"]))  # yokmak: "yokamak"
    if fk and normal(fm) != normal(secilen) and not gonderme:
        return {"bicim": fk["baslik"], "ek": "(fiil)", "anlam": fk["anlam"]}
    return None


def _ayri_madde(db, kelime, secilen):
    """Yaygın çekim sayılan biçimin kendi maddesi de varsa (gelir: kazanç) başka okuma olarak gösterilir."""
    k = _kayit(db, normal(kelime), kelime)
    if k and normal(k["baslik"]) != normal(secilen) and not re.search(r"fiilinin|eyleminin|adılının|zamirinin", k["anlam"] or ""):
        return {"bicim": k["baslik"], "ek": "(ayrı kelime)", "anlam": k["anlam"]}
    return None


def cozumle(db, metin, sinir=60):
    yerler = list(KELIME.finditer(metin or ""))[:sinir]
    jetonlar = [m.group(0) for m in yerler]
    # Kalıp dize sonunu aşmaz: "… devlet gibi / Olmaya devlet …" → "gibi olmak" değildir
    dize_basi = {i for i in range(1, len(yerler)) if re.search(r"[/\n]", metin[yerler[i - 1].end():yerler[i].start()])}
    out, i = [], 0
    while i < len(jetonlar):
        # 1) Çok kelimeli kalıp: 3 ve 2 kelimelik diziler (son kelime ekli olabilir)
        bulundu = False
        for uzunluk in (3, 2):
            if i + uzunluk > len(jetonlar) or any(x in dize_basi for x in range(i + 1, i + uzunluk)):
                continue
            dizi = jetonlar[i:i + uzunluk]
            aday_metinler = [" ".join(dizi)]
            son = normal(dizi[-1])
            # son kelimenin kısa durum/iyelik ekini atarak dene: dil-i nâşâde → dil-i nâşâd
            aday_metinler += [" ".join(dizi[:-1] + [son[:-len(e)]]) for e in KISA_EKLER if son.endswith(e) and len(son) - len(e) >= 3]
            son_k, son_b, _ = _bul(db, dizi[-1])
            if son_k:
                aday_metinler.append(" ".join(dizi[:-1] + [son_k["baslik"]]))
            for a in aday_metinler:
                k = _kayit(db, normal(a))
                if k and k["tur"] != "kelime" or (k and len(normal(a).split()) > 1):
                    out.append({"yazilan": " ".join(dizi), "bicim": k["baslik"], "anlam": k["anlam"], "osmanli": k["osmanli"],
                                "koken": k["koken"], "dil": k["dil"], "tur": k["tur"], "bulundu": True, "kalip": True})
                    i += uzunluk
                    bulundu = True
                    break
            if bulundu:
                break
        if bulundu:
            continue
        # 2) Tek kelime (izafetli yazım: dil-i, serv-i)
        j = jetonlar[i]
        parcalar = j.split("-")
        govde, izafet = parcalar[0], None
        if len(parcalar) > 1 and normal(parcalar[-1]) in IZAFET:
            izafet = parcalar[-1]
            govde = "-".join(parcalar[:-1])
        elif len(parcalar) > 1:  # bileşik: pây-bend, dil-âşûb → önce bütün, sonra parçalar
            k = _kayit(db, normal(j))
            if k:
                out.append(_satir(j, k["baslik"], k, "tam"))
                i += 1
                continue
        if normal(j) in BAGLAMA and 0 < i < len(jetonlar) - 1:
            out.append({"yazilan": j, "bicim": "ü / u", "anlam": "Farsça bağlaç: ve (kîl ü kāl: dedikodu ve söz)", "bulundu": True, "ek": True})
            i += 1
            continue
        eski = ESKI_BICIM.get(kucuk(govde)) or _ne_fiili(db, govde)
        if eski:
            out.append({"yazilan": govde, "bicim": eski[0], "anlam": f"Eski Anadolu Türkçesi biçimi: {eski[0]} ({eski[1]})",
                        "bulundu": True, "yol": "eski biçim", "koken": "T"})
            i += 1
            continue
        k, bicim, yol = _bul(db, govde)
        if not k and "-" in govde:  # sözlükte bütünü olmayan bileşik: parçaları ayrı ayrı
            out.extend(_tek(db, p) for p in govde.split("-") if p)
            i += 1
            continue
        satir = _satir(govde, k["baslik"], k, yol) if k else _eski(db, govde, bicim)
        if k and yol == "tam" and not izafet:
            satir["baska"] = _baska_okuma(db, normal(govde), k["baslik"], govde)
        elif k and yol == "fiil" and not izafet or k and kucuk(govde) in YAYGIN_CEKIM and not izafet:
            satir["baska"] = _ayri_madde(db, govde, k["baslik"])
        out.append(satir)
        if izafet:
            out.append({"yazilan": "-" + izafet, "bicim": "izafet", "bulundu": True, "ek": True,
                        "anlam": "Farsça tamlama eki: önceki kelimeyi sonrakine bağlar (dil-i nâşâd = neşesiz gönül; sıra Türkçenin tersidir)"})
        i += 1
    _digerleri_ayir(out)
    bulunan = sum(1 for o in out if o["bulundu"] and not o.get("ek"))
    toplam = sum(1 for o in out if not o.get("ek"))
    return {"metin": metin, "kelimeler": out, "bulunan": bulunan, "toplam": toplam,
            "kalip": sum(1 for o in out if o.get("kalip"))}


def _ne_fiili(db, kelime):
    """n'eylesin, neylemişem: "ney" değil, ne + eylemek. Kendi maddesi ya da özel karşılığı olan biçime dokunmaz."""
    kk, n = kucuk(kelime).replace("’", "'"), normal(kelime)
    if kk[:1] != "n" or kk in SIK or _kayit(db, n):
        return None
    r = ne_fiili(kelime)
    return r and (SOZLER.get(kk) or SOZLER.get(n) or r)


def _tek(db, kelime):
    eski = ESKI_BICIM.get(kucuk(kelime)) or _ne_fiili(db, kelime)
    if eski:
        return {"yazilan": kelime, "bicim": eski[0], "anlam": f"{eski[0]} ({eski[1]})", "bulundu": True, "yol": "eski biçim", "koken": "T"}
    k, bicim, yol = _bul(db, kelime)
    return _satir(kelime, k["baslik"], k, yol) if k else _eski(db, kelime, bicim)


def _eski(db, kelime, bicim):
    """Bugünkü yazılışıyla bulunamayan kelimenin eski / yöresel biçim çözümü (yol: "eski yazım")."""
    def cozucu(kosul):
        bellek = {}

        def kayit(n, ozel=False):
            if (n, ozel) not in bellek:
                bellek[n, ozel] = _kayit(db, n, n, ozel, kosul)
            return bellek[n, ozel]
        return Cozucu(kayit, lambda g: _fiil(db, g, kosul))
    c, n = cozucu(f"NOT {SONRADAN}"), normal(kelime)
    # Yalnız eski metinlerde yaşayan fiillerin çekimi, ses değişmesi aranmadan önce: döyer → döymek (tüymek değil)
    r = None if c.yalin(n) or n in SOZLER else cozucu(SONRADAN).eski_mastar(n)
    r = (*r, None) if r else c.coz(kelime)
    if not r:
        k = _kayit(db, n, kelime, ozel=True, kosul=SONRADAN)
        if k:
            return _satir(kelime, k["baslik"], k, "tam")
        r = len(n) > 2 and cozucu(SONRADAN).yalin(n)
        r = (*r, None) if r else c.son_care(kelime)
    if not r:
        return _satir(kelime, bicim, None, None)
    if r[0] and r[1] in SIK and r[1] not in SIK_DEGIL:  # Hakk'dın → Hak, başıyçin → baş (kırağı değil)
        r = (_sik(db, r[1]), *r[1:])
    k, b, aciklama = r
    if k:
        return _satir(kelime, k["baslik"], k, "eski yazım")
    return {"yazilan": kelime, "bicim": b, "anlam": aciklama, "bulundu": True, "yol": "eski yazım"}


def _satir(yazilan, bicim, k, yol):
    if not k:
        return {"yazilan": yazilan, "bicim": bicim, "anlam": None, "bulundu": False}
    return {"yazilan": yazilan, "bicim": bicim, "anlam": k["anlam"], "osmanli": k["osmanli"], "koken": k["koken"],
            "dil": k["dil"], "tur": k["tur"], "bulundu": True, "yol": yol, "_anlamlar": k.get("anlamlar") or []}


def _digerleri_ayir(out):
    """Gösterilen tanımın dışında kalanlar "diger" alanına ayrılır."""
    for o in out:
        diger = [a for a in o.pop("_anlamlar", None) or [] if a != o.get("anlam")]
        if diger:
            o["diger"] = diger[:10]
