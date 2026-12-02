"""Bengü — klasik yazar kayıtlarına TDV İslâm Ansiklopedisi'ne dayalı düzeltmeleri uygular (bir kez çalıştırılır).

Kaynak: araştırma ajanının TDV maddeleriyle karşılaştırması (2026-11). Her düzeltmede kaynak bağlantısı vardır.
"eski" değer birebir bulunmazsa düzeltme uygulanmaz ve raporlanır (yanlış alanı ezmemek için).
Kullanım:  python araclar/yazar_duzelt.py
"""
import json
import re
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8")
DOSYA = KOK / "veri" / "derleme" / "yazarlar_klasik.json"
T = "https://islamansiklopedisi.org.tr/"

# (id, alan, eski, yeni, kaynak)
D = [
    ("asik-pasa", "yasam", "1272 – 1333", "1272 – 1332", "asik-pasa"),
    ("asik-pasa", "eserler[1].tarih", "1330?", "XIV. yy", "asik-pasa"),
    ("gulsehri", "yasam", "1260? – ?", "? – 1317'den sonra", "gulsehri"),
    ("gulsehri", "eserler[1].tarih", "XIV. yy", "1301", "gulsehri"),
    ("hoca-dehhani", "yasam", "XIII. yy – XIV. yy başı?", "XIII–XIV. yy (tartışmalı)", "hoca-dehhani"),
    ("haci-bektas", "yasam", "XIII. yy", "? – 1271?", "haci-bektas-i-veli"),
    ("haci-bektas", "eserler[1].tarih", "XV. yy?", "XV. yy sonu", "haci-bektas-vilayetnamesi"),
    ("ummi-sinan", "yasam", "XVI. yy", "? – 1657", "ummi-sinan"),
    ("ummi-sinan", "eserler[0].tarih", "XVI. yy", "XVII. yy", "ummi-sinan"),
    ("ummi-sinan", "biyografi", "Anadolu'da yetişmiş Halvetî-Bayramî çevresinden bir mutasavvıf şairdir. İlahilerini sade bir dille ve hece vezniyle yazmıştır.",
     "Elmalı'da doğmuş, Halvetiyye'nin Ahmediyye koluna bağlı bir mutasavvıf şairdir. Divanındaki yaklaşık 200 şiirin çoğu aruzladır.", "ummi-sinan"),
    ("zeynep-hatun", "biyografi", "Birkaç şiiri tezkirelerle günümüze ulaşmıştır.",
     "Fatih'e bir divan sunduğu söylenir, ancak nüshası bulunamamıştır; tezkirelerde geçen şiirleriyle tanınır.", "zeyneb-hatun"),
    ("nesati", "yasam", "? – XVII. yy", "? – 1674", "nesati"),
    ("nesati", "biyografi", "Kesin doğum ve ölüm tarihleri kaynaklarda farklı verilir.", "Doğum yılı bilinmez; Edirne Mevlevîhânesi şeyhiyken ölmüştür.", "nesati"),
    ("nesati", "eserler[1].tarih", "XVII. yy?", "1662-63", "nesati"),
    ("leyla-hanim", "yasam", "1847? – 1936?", "? – 1847", "leyla-hanim--sair"),
    ("leyla-hanim", "biyografi", "Bu yılları hakkındaki bilgiler kaynaklara göre değişebilmektedir.",
     "Doğum yılı bilinmez; Galata Mevlevîhânesi'nin kabristanına gömülmüştür.", "leyla-hanim--sair"),
    ("kayikci-kul-mustafa", "yasam", "XVIII–XIX. yy", "XVII. yy (ö. 1658'den sonra?)", "kayikci-kul-mustafa"),
    ("kayikci-kul-mustafa", "eserler[0].tarih", "XVIII–XIX. yy", "XVII. yy", "kayikci-kul-mustafa"),
    ("kayikci-kul-mustafa", "eserler[1].tarih", "XVIII–XIX. yy", "XVII. yy", "kayikci-kul-mustafa"),
    ("kayikci-kul-mustafa", "biyografi", "Koşmalarında ve destanlarında Rumeli ağzıyla yazılmış, yurt sevgisi ve gurbet temasını işlemiştir.",
     "Savaşları ve döneminin tarihî olaylarını konu alan şiirler yazmıştır; en tanınmış eseri Genç Osman Destanı'dır.", "kayikci-kul-mustafa"),
    ("gevheri", "yasam", "XVII. yy", "XVII. yy – XVIII. yy ilk yarısı", "gevheri"),
    ("dertli", "biyografi", "Saz şairi olarak Anadolu'da dolaşmış, Ankara'da yaşamış âşıktır.",
     "Bolu'nun Reşadiye (Çağa) yöresindeki Şahnalar köyünde doğmuş, Ankara'da ölmüş âşıktır.", "dertli"),
    ("seyrani", "yasam", "1800? – 1866?", "1800? – 1866", "seyrani"),
    ("seyrani", "biyografi", "Anadolu'da yaşamış, Erzurum çevresiyle anılan halk şairidir.", "Kayseri'nin Develi (Everek) ilçesinde doğup orada ölmüş halk şairidir.", "seyrani"),
    ("bayburtlu-zihni", "yasam", "XIX. yy", "1797 – 1859", "bayburtlu-zihni"),
    ("bayburtlu-zihni", "eserler[0].tarih", "XIX. yy", "1839 (gözden geçirme 1854)", "bayburtlu-zihni"),
    ("ruhsati", "yasam", "XIX. yy", "1835? – 1911?", "ruhsati"),
    ("ruhsati", "biyografi", "Hayatı hakkında kesin ve ayrıntılı bilgi bulunmamaktadır.",
     "Sivas'ın Kangal ilçesine bağlı Deliktaş köyünde doğmuştur; doğum ve ölüm yılları kesin değildir.", "ruhsati"),
    ("summani", "yasam", "1860? – ?", "1860? – 1915?", "summani"),
    ("ercisli-emrah", "yasam", "XIX–XX. yy?", "XVII. yy", "ercisli-emrah"),
    ("ercisli-emrah", "eserler[0].tarih", "XIX–XX. yy", "XVII. yy", "ercisli-emrah"),
    ("nergisi", "yasam", "1580? – 1634", "1580? – 1635", "nergisi"),
    ("mevlana", "eserler[0].tarih", "1258? – 1273", "1258-61? – 1268?", "mesnevi--mevlana"),
    ("hudayi", "yasam", "1543 – 1628", "1541 – 1628", "aziz-mahmud-hudayi"),
    ("hudayi", "biyografi", "II. Mahmud'dan III. Mehmed ve I. Ahmed devrine kadar Osmanlı sarayında saygı gördü.",
     "III. Murad, I. Ahmed, II. Osman ve IV. Murad'a mektuplar yazdı; IV. Murad'a saltanat kılıcını kuşattı.", "aziz-mahmud-hudayi"),
    ("erzurumlu-ibrahim-hakki", "eserler[1].tarih", "XVIII. yy", "1755", "ibrahim-hakki-erzurumi"),
    ("erzurumlu-ibrahim-hakki", "biyografi", "Halvetî-Cemâlî yolundan bir mutasavvıf ve çok yönlü bir âlimdir.",
     "Tarikatı tartışmalı (Nakşî, Kādirî veya Üveysî) bir mutasavvıf ve çok yönlü bir âlimdir; Tillo'da öldü.", "ibrahim-hakki-erzurumi"),
    ("seyh-bedreddin", "yasam", "1358? – 1420", "1359? – 1420", "bedreddin-simavi"),
    ("yazicioglu-mehmed", "biyografi", "Gelibolu'da yaşamış Halvetî mutasavvıfıdır.", "Gelibolu'da yaşamış, Hacı Bayram-ı Velî'ye intisap etmiş mutasavvıftır.", "yazicioglu-mehmed-efendi"),
    ("ahmed-bican", "yasam", "? – 1466?", "? – 1466'dan sonra", "ahmed-bican"),
    ("ahmed-bican", "eserler[1].tarih", "XV. yy", "1451", "ahmed-bican"),
    ("ahmedi", "eserler[0].tarih", "1390?", "1390 (eklemeler 1410'a kadar)", "ahmedi"),
    ("ahmedi", "eserler[1].tarih", "XIV. yy sonu", "1403", "ahmedi"),
    ("kadi-burhaneddin", "biyografi", "Aksu Savaşı'nda öldü", "Akkoyunlu Karayülük Osman Bey'e esir düşüp Sivas önünde öldürüldü", "kadi-burhaneddin"),
    ("sheyhoglu-mustafa", "yasam", "XIV. yy", "1340? – 1414?", "seyhoglu"),
    ("sheyhoglu-mustafa", "eserler[0].tarih", "1387?", "1387", "seyhoglu"),
    ("sheyhoglu-mustafa", "eserler[1].tarih", "XIV. yy", "1401", "seyhoglu"),
    ("kutb", "eserler[0].tarih", "1341", "1327 – 1340 arası", "husrev-u-sirin--kutb"),
    ("seyyad-hamza", "yasam", "XIV. yy", "XIII. yy sonu – 1348'den sonra", "seyyad-hamza"),
    ("hamdullah-hamdi", "yasam", "1449? – 1509", "1449 – 1503", "hamdullah-hamdi"),
    ("hamdullah-hamdi", "biyografi", "Şeyh Hamdullah'ın oğlu", "Akşemseddin'in en küçük oğlu", "hamdullah-hamdi"),
    ("hamdullah-hamdi", "eserler[0].tarih", "1490?", "1492", "hamdullah-hamdi"),
    ("mihri-hatun", "yasam", "? – 1506", "? – 1512'den sonra", "mihri-hatun"),
    ("mesihi", "yasam", "? – 1512", "? – 1512'den sonra", "mesihi"),
    ("mesihi", "eserler[0].tarih", "XV. yy sonu", "1512?", "mesihi"),
    ("lami-celebi", "yasam", "1472 – 1532", "1473 – 1532", "lamii-celebi"),
    ("lami-celebi", "biyografi", "Celvetî-Halvetî çevresiyle ilişkili", "Nakşibendî tarikatına bağlı", "lamii-celebi"),
    ("lami-celebi", "eserler[1].tarih", "XVI. yy", "1521", "lamii-celebi"),
    ("hayali", "yasam", "1500? – 1557", "1497-1499? – 1557", "hayali-bey"),
    ("taslicali-yahya", "yasam", "1494? – 1582", "? – 1582", "taslicali-yahya"),
    ("taslicali-yahya", "eserler[0].tarih", "1540?", "1537?", "taslicali-yahya"),
    ("ruhi-bagdadi", "yasam", "? – 1605?", "? – 1605", "ruhi-i-bagdadi"),
    ("ruhi-bagdadi", "biyografi", "Bağdat'ta yetişip Osmanlı sarayı çevresine giren şairdir.", "Bağdat'ta doğmuş, gezgin bir hayat sürüp Şam'da ölmüş şairdir.", "ruhi-i-bagdadi"),
    ("seyhulislam-yahya", "yasam", "1553 – 1644", "1561? – 1644", "yahya-efendi-zekeriyyazade"),
    ("seyhulislam-yahya", "biyografi", "Rumeli'de doğdu", "İstanbul'da doğdu", "yahya-efendi-zekeriyyazade"),
    ("nailii-kadim", "yasam", "? – 1666?", "? – 1666", "naili"),
    ("sabit", "biyografi", "Uyvar kökenli olup İstanbul'da şair ve divan kâtibi olarak yaşamıştır.",
     "Bosna'nın Uziçe kasabasında doğmuş; müderrislik, müftülük ve kadılık yapmıştır.", "sabit--divan-sairi"),
    ("nev-izade-atayi", "biyografi", "Rumeli'de doğmuş", "İstanbul'da doğmuş", "atai-nevizade"),
    ("nev-izade-atayi", "eserler[0].tarih", "1630", "1634", "atai-nevizade"),
    ("nev-izade-atayi", "eserler[1].tarih", "XVII. yy", "1617 – 1627", "atai-nevizade"),
    ("sunbulzade-vehbi", "yasam", "1718? – 1809", "1719'dan önce – 1809", "sunbulzade-vehbi"),
    ("sunbulzade-vehbi", "eserler[0].tarih", "1782?", "1783", "sunbulzade-vehbi"),
    ("sunbulzade-vehbi", "eserler[1].tarih", "1774?", "1791", "sunbulzade-vehbi"),
    ("sunbulzade-vehbi", "eserler[2].tarih", "XVIII. yy", "1789 – 1791", "sunbulzade-vehbi"),
    ("koca-ragip-pasa", "yasam", "1698 – 1763", "1694-1699? – 1763", "ragib-pasa"),
    ("koca-ragip-pasa", "eserler[0].tarih", "XVIII. yy", "1756 öncesi – 1763", "ragib-pasa"),
    ("fitnat-hanim", "biyografi", "Şeyhülislam Mirzazâde'nin torunudur",
     "Şeyhülislam Mehmed Esad Efendi'nin kızı, anne tarafından Şeyhülislam Mirzazâde Şeyh Mehmed Efendi'nin torunudur", "fitnat-hanim"),
    ("enderunlu-fazil", "yasam", "1757 – 1810", "1757? – 1810", "enderunlu-fazil"),
    ("enderunlu-vasif", "yasam", "1736? – 1824", "1771? – 1824", "enderunlu-vasif"),
    ("keceecizade-izzet-molla", "biyografi", "Sonradan devletle arası bozulup Keşan'a sürülmüş ve orada ölmüştür.",
     "Önce Keşan'a, sonra Sivas'a sürülmüş ve Sivas'ta ölmüştür.", "izzet-molla-kececizade"),
    ("keceecizade-izzet-molla", "eserler[0].tarih", "1823?", "1824-25", "izzet-molla-kececizade"),
    ("edirneli-nazmi", "yasam", "? – 1550?", "? – 1559'dan sonra", "edirneli-nazmi"),
    ("edirneli-nazmi", "eserler[0].tarih", "1550?", "XVI. yy ilk yarısı", "mecmaun-nezair"),
    ("sinan-pasa", "yasam", "1440? – 1486?", "1440? – 1486", "sinan-pasa"),
    ("sinan-pasa", "eserler[0].tarih", "1480?", "1481'den sonra", "sinan-pasa"),
    ("sinan-pasa", "eserler[1].tarih", "XV. yy", "1481'den sonra", "sinan-pasa"),
    ("asikpasazade", "yasam", "1400? – 1484?", "1400? – 1484'ten sonra", "asikpasazade"),
    ("asikpasazade", "eserler[0].tarih", "XV. yy sonu", "1484", "asikpasazade"),
    ("nesri", "yasam", "1450? – 1520?", "? – 1520?", "nesri"),
    ("nesri", "eserler[0].tarih", "XV. yy sonu", "1485 – 1493?", "nesri"),
    ("kemalpasazade", "yasam", "1468 – 1534", "1469 – 1534", "kemalpasazade"),
    ("lutfi-pasa", "yasam", "1488? – 1564", "1488? – 1563", "lutfi-pasa"),
    ("ebussuud", "eserler[0].tarih", "XVI. yy", "1546? – 1566", "ebussuud-efendi"),
    ("latifi", "yasam", "1491 – 1582", "1490-1491? – 1582", "latifi"),
    ("latifi", "eserler[1].tarih", "XVI. yy", "1524 (yeni mukaddimeyle 1574)", "latifi"),
    ("gelibolulu-ali", "eserler[0].tarih", "1599", "1591 – 1599", "ali-mustafa-efendi"),
    ("gelibolulu-ali", "eserler[1].tarih", "1587", "1600", "ali-mustafa-efendi"),
    ("veysi", "eserler[0].tarih", "1612?", "1608", "veysi"),
    ("katib-celebi", "eserler[0].tarih", "1655", "1633'ten itibaren yaklaşık yirmi yılda", "kesfuz-zunun"),
    ("katib-celebi", "eserler[2].tarih", "1648", "1656", "mizanul-hak"),
    ("evliya-celebi", "yasam", "1611 – 1682?", "1611 – 1684?", "evliya-celebi"),
    ("naima", "eserler[0].tarih", "1704", "1702 (ilk düzenleme)", "naima"),
    ("pecevi", "yasam", "1574 – 1650?", "1574 – 1645? (bazı araştırmacılara göre 1651)", "pecuylu-ibrahim"),
    ("pecevi", "eserler[0].tarih", "1642?", "1640 – 1641 (ilk hâli)", "pecuylu-ibrahim"),
    ("koci-bey", "biyografi", "Gümülcineli olup", "Çoğu nüshaya göre Göriceli (bir nüshaya göre Gümülcineli) olup", "koci-bey"),
    ("koci-bey", "eserler[0].tarih", "1631", "1631-32", "koci-bey"),
    ("defterdar-sari-mehmed", "yasam", "1660? – 1717", "? – 1717", "defterdar-sari-mehmed-pasa"),
    ("defterdar-sari-mehmed", "eserler[0].tarih", "XVIII. yy", "1714 – 1716", "defterdar-sari-mehmed-pasa"),
    ("mutercim-asim", "biyografi", "İstanbul'da yetişmiş, çevirileriyle", "Antep'te doğmuş, İstanbul'da ölmüş, çevirileriyle", "mutercim-asim-efendi"),
    ("mutercim-asim", "eserler[1].tarih", "1799", "1797", "mutercim-asim-efendi"),
    ("ahmed-i-dai", "yasam", "1335? – 1421", "? – 1421'den sonra", "ahmed-i-dai"),
    ("ahmed-i-dai", "eserler[0].tarih", "XIV–XV. yy", "1406", "ahmed-i-dai"),
    ("bursali-ismail-hakki", "yasam", "1652 – 1725", "1653 – 1725", "ismail-hakki-bursevi"),
    ("bursali-ismail-hakki", "eserler[0].tarih", "XVIII. yy", "1685 – 1705", "ismail-hakki-bursevi"),
    ("bursali-ismail-hakki", "eserler[1].tarih", "XVIII. yy", "1723 – 1724", "ismail-hakki-bursevi"),
    ("ahmed-resmi", "biyografi", "elçilik yapmış ve vakanüvislik de yürütmüş devlet adamıdır",
     "Viyana ve Berlin'de elçilik yapmış, tarih eserleri de yazmış devlet adamıdır", "ahmed-resmi"),
    ("yirmisekiz-mehmed", "yasam", "? – 1732", "1670? – 1731", "yirmisekiz-celebi-mehmed-efendi"),
]
# Eser silmeleri: TDV'ye göre bu eser o yazara ait değil / mevcut değil (eser adıyla doğrulanır)
SIL = [("cem-sultan", 1, "Vâkıât-ı Sultan Cem"), ("nergisi", 1, "Dîvân"), ("haci-bayram", 1, "Dîvân"),
       ("yazicioglu-mehmed", 1, "Mağribî Tercümesi")]
# Eser notlarındaki hatalar (TDV): (id, eser sırası, eski parça, yeni parça) — eski parça birebir bulunmazsa uygulanmaz
NOT = [
    ("asik-pasa", 0, "yaklaşık on bin beyit", "yaklaşık 12.000 beyit"),
    ("hoca-dehhani", 0, "kasideler ve birkaç gazel", "bir kaside ve altı gazel"),
    ("zeynep-hatun", 0, "bağımsız divanı yoktur", "divanı olduğu söylenir, ancak nüshası bulunamamıştır"),
]


def uygula():
    d = json.loads(DOSYA.read_text(encoding="utf-8"))
    y = {x["id"]: x for x in d}
    tamam, olmadi = 0, []
    for yid, alan, eski, yeni, kaynak in D:
        x = y.get(yid)
        if not x:
            olmadi.append((yid, alan, "yazar yok")); continue
        m = re.match(r"eserler\[(\d+)\]\.tarih", alan)
        if alan == "yasam":
            if x.get("yasam") != eski:
                olmadi.append((yid, alan, x.get("yasam"))); continue
            x["yasam"] = yeni
        elif m:
            i = int(m.group(1))
            if i >= len(x["eserler"]) or x["eserler"][i].get("tarih") != eski:
                olmadi.append((yid, alan, x["eserler"][i].get("tarih") if i < len(x["eserler"]) else "yok")); continue
            x["eserler"][i]["tarih"] = yeni
        elif alan == "biyografi":
            if eski not in x.get("biyografi", ""):
                olmadi.append((yid, alan, "parça bulunamadı")); continue
            x["biyografi"] = x["biyografi"].replace(eski, yeni)
        x.setdefault("kaynaklar", [])
        if T + kaynak not in x["kaynaklar"]:
            x["kaynaklar"].append(T + kaynak)
        tamam += 1
    for yid, i, eski, yeni in NOT:
        x = y.get(yid)
        e = x["eserler"][i] if x and i < len(x["eserler"]) else None
        if e and eski in (e.get("not") or ""):
            e["not"] = e["not"].replace(eski, yeni); tamam += 1
        else:
            olmadi.append((yid, f"eserler[{i}].not", "parça bulunamadı"))
    for yid, i, ad in SIL:
        x = y.get(yid)
        if x and i < len(x["eserler"]) and x["eserler"][i]["ad"] == ad:
            del x["eserler"][i]; tamam += 1
        else:
            olmadi.append((yid, f"eserler[{i}] sil", "ad uyuşmadı"))
    for x in d:
        x["denetim"] = "TDV İslâm Ansiklopedisi ile karşılaştırıldı (2026-11); uzman denetimi bekliyor"
    DOSYA.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Uygulanan: {tamam}; uygulanamayan: {len(olmadi)}")
    for o in olmadi:
        print("  ", o)


if __name__ == "__main__":
    uygula()
