"""Bengü — Vikikaynak (tr.wikisource) dökümünden tanık metin derlemi.

Yalnız kamu malı edebî metinler alınır: ölümünün üzerinden 70 yıl geçmiş yazarlar (beyaz liste) ve
anonim klasikler (Orhun Yazıtları, Dede Korkut). Siyasi konuşmalar, resmî belgeler ve çağdaş metinler alınmaz.
Lisans: Vikikaynak metinleri kamu malı / CC BY-SA.
"""
import bz2
import re
import xml.etree.ElementTree as ET
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cekirdek.normal import metin_onar, normal  # noqa: E402

DOKUM = Path(__file__).resolve().parent.parent / "veri" / "ham" / "vikikaynak" / "trwikisource.xml.bz2"

# Vikikaynak'taki yazım biçimi → (Bengü yazar kimliği, dönem, gelenek, ölüm yılı)
YAZARLAR = {
    "Yunus Emre": ("yunus-emre", "islami", "Tekke", 1320), "Bursalı Âşık Yunus": ("yunus-emre", "islami", "Tekke", 1320),
    "Bâkî": ("baki", "islami", "Divan", 1600), "Baki": ("baki", "islami", "Divan", 1600),
    "Fuzûlî": ("fuzuli", "islami", "Divan", 1556), "Fuzuli": ("fuzuli", "islami", "Divan", 1556),
    "Nedîm": ("nedim", "islami", "Divan", 1730), "Nedim": ("nedim", "islami", "Divan", 1730),
    "Şeyh Gâlib": ("seyh-galib", "islami", "Divan", 1799), "Şeyh Galib": ("seyh-galib", "islami", "Divan", 1799),
    "Karacaoğlan": ("karacaoglan", "islami", "Halk", 1700),
    "Namık Kemal": ("namik-kemal", "bati", "Yeni", 1888), "Tevfik Fikret": ("tevfik-fikret", "bati", "Yeni", 1915),
    "Nâbî": ("nabi", "islami", "Divan", 1712), "Nabi": ("nabi", "islami", "Divan", 1712),
    "Nef'î": ("nefi", "islami", "Divan", 1635), "Nefî": ("nefi", "islami", "Divan", 1635), "Nef’î": ("nefi", "islami", "Divan", 1635),
    "Necâtî": ("necati", "islami", "Divan", 1509), "Necati": ("necati", "islami", "Divan", 1509),
    "Ahmed Paşa": ("ahmed-pasa", "islami", "Divan", 1497), "Zâtî": ("zati", "islami", "Divan", 1546),
    "Süleyman Çelebi": ("suleyman-celebi", "islami", "Tekke", 1422),
    "Eşrefoğlu Rumî": ("esrefoglu-rumi", "islami", "Tekke", 1469), "Eşrefoğlu Rûmî": ("esrefoglu-rumi", "islami", "Tekke", 1469),
    "Seyyid Nesimi": ("nesimi", "islami", "Tekke", 1417), "Seyyid Nesîmî": ("nesimi", "islami", "Tekke", 1417), "Nesîmî": ("nesimi", "islami", "Tekke", 1417),
    "Şah Hatayi": ("hatayi", "islami", "Tekke", 1524), "Şah Hatâyî": ("hatayi", "islami", "Tekke", 1524), "Hatayi": ("hatayi", "islami", "Tekke", 1524),
    "Pir Sultan Abdal": ("pir-sultan", "islami", "Halk", 1590), "Kul Himmet": ("kul-himmet", "islami", "Halk", 1600),
    "Kul Nesimi": ("kul-nesimi", "islami", "Tekke", 1700), "Köroğlu": ("koroglu", "islami", "Halk", 1600),
    "Kaygusuz Abdal": ("kaygusuz", "islami", "Tekke", 1444), "Dadaloğlu": ("dadaloglu", "islami", "Halk", 1868),
    "Âşık Ömer": ("asik-omer", "islami", "Halk", 1707), "Erzurumlu Emrah": ("emrah", "islami", "Halk", 1860),
    "Kanuni Sultan Süleyman": ("kanuni", "islami", "Divan", 1566), "II. Mehmed": ("fatih", "islami", "Divan", 1481),
    "Yavuz Sultan Selim": ("yavuz", "islami", "Divan", 1520), "II. Bayezid": ("bayezid2", "islami", "Divan", 1512),
    "Ziya Paşa": ("ziya-pasa", "bati", "Yeni", 1880), "İbrahim Şinâsî": ("sinasi", "bati", "Yeni", 1871), "Şinasi": ("sinasi", "bati", "Yeni", 1871),
    "Abdülhak Hamit Tarhan": ("abdulhak-hamid", "bati", "Yeni", 1937), "Abdülhak Hâmid": ("abdulhak-hamid", "bati", "Yeni", 1937),
    "Recaizade Mahmud Ekrem": ("recaizade", "bati", "Yeni", 1914), "Muallim Naci": ("muallim-naci", "bati", "Yeni", 1893),
    "Cenap Şahabettin": ("cenap", "bati", "Yeni", 1934), "Ahmet Haşim": ("ahmet-hasim", "bati", "Yeni", 1933),
    "Mehmet Âkif Ersoy": ("mehmet-akif", "bati", "Yeni", 1936), "Mehmet Akif Ersoy": ("mehmet-akif", "bati", "Yeni", 1936),
    "Ziya Gökalp": ("ziya-gokalp", "bati", "Yeni", 1924), "Ömer Seyfettin": ("omer-seyfettin", "bati", "Yeni", 1920),
    "Mehmet Emin Yurdakul": ("mehmet-emin", "bati", "Yeni", 1944), "Celâl Sahir Erozan": ("celal-sahir", "bati", "Yeni", 1935),
    "Neyzen Tevfik": ("neyzen-tevfik", "bati", "Yeni", 1953), "Orhan Veli Kanık": ("orhan-veli", "gunumuz", "Yeni", 1950),
    "Cenab Şahabeddin": ("cenap", "bati", "Yeni", 1934), "Recaizade Mahmut Ekrem": ("recaizade", "bati", "Yeni", 1914),
    "Nefi": ("nefi", "islami", "Divan", 1635), "Mihrî Hatun": ("mihri-hatun", "islami", "Divan", 1512),
    "Kadı Burhaneddin": ("kadi-burhaneddin", "islami", "Divan", 1398), "Virani": ("virani", "islami", "Tekke", 1600),
    "Süleyman Nazif": ("suleyman-nazif", "bati", "Yeni", 1927), "Muhyiddin Abdal": ("muhyiddin-abdal", "islami", "Tekke", 1529),
    "Teslim Abdal": ("teslim-abdal", "islami", "Tekke", 1700), "Yemini": ("yemini", "islami", "Tekke", 1533),
    "Kul Mustafa": ("kayikci-kul-mustafa", "islami", "Halk", 1659), "Hayretî": ("hayreti", "islami", "Divan", 1535),
    "Ali Ekrem Bolayır": ("ali-ekrem", "bati", "Yeni", 1937), "Ahmedî": ("ahmedi", "islami", "Divan", 1413),
    "Şeyhî": ("seyhi", "islami", "Divan", 1431), "Ahmet Refik Altınay": ("ahmet-refik", "bati", "Yeni", 1937),
    "Ruhsati": ("ruhsati", "islami", "Halk", 1911), "Bağdadlı Rûhî": ("ruhi-bagdadi", "islami", "Divan", 1605),
    "Harabi": ("harabi", "islami", "Tekke", 1917), "Sabahattin Ali": ("sabahattin-ali", "gunumuz", "Cumhuriyet", 1948),
    "Fıtnat Hanım": ("fitnat-hanim", "islami", "Divan", 1780), "Zekeriyazade Yahya": ("seyhulislam-yahya", "islami", "Divan", 1644),
    "Hayalî": ("hayali", "islami", "Divan", 1557), "Şeref Hanım": ("seref-hanim", "islami", "Divan", 1861),
    "Kâtip Çelebi": ("katib-celebi", "islami", "Nesir", 1657), "Kazak Abdal": ("kazak-abdal", "islami", "Tekke", 1650),
    "Abdal Musa": ("abdal-musa", "islami", "Tekke", 1400), "Said Emre": ("said-emre", "islami", "Tekke", 1350),
    "Balım Sultan": ("balim-sultan", "islami", "Tekke", 1519), "Rüştü Onur": ("rustu-onur", "gunumuz", "Cumhuriyet", 1942),
    "Halit Ziya Uşaklıgil": ("halit-ziya", "bati", "Yeni", 1945), "Ahmet Mithat Efendi": ("ahmet-mithat", "bati", "Yeni", 1912),
}
# 2026-12 genişletmesi: Vikikaynak'ta yazar sayfası olan, ölümünün üzerinden 70 yıl geçmiş (ya da XIX. yüzyıl ve
# öncesinde yaşadığı bilinen) şair ve yazarlar. Siyasetçiler, resmî belgeler ve çeviri metinler bilerek dışarıda.
EK_YAZARLAR = {
    # Var olan yazarların Vikikaynak'taki başka yazılışları
    "Nâbi": ("nabi", "islami", "Divan", 1712), "Şeyh Galip": ("seyh-galib", "islami", "Divan", 1799),
    "Ruhsatî": ("ruhsati", "islami", "Halk", 1911), "Halid Ziya Uşaklıgil": ("halit-ziya", "bati", "Yeni", 1945),
    "Hoca Dehhani": ("hoca-dehhani", "islami", "Divan", 1300), "Niyâzî-i Mısrî": ("niyazi-misri", "islami", "Tekke", 1694),
    "Erzurumlu İbrahim Hakkı": ("erzurumlu-ibrahim-hakki", "islami", "Tekke", 1780),
    "Enderunlu Vâsıf": ("enderunlu-vasif", "islami", "Divan", 1824), "Enderunlu Vasıf": ("enderunlu-vasif", "islami", "Divan", 1824),
    "Leylâ Hanım": ("leyla-saz", "bati", "Yeni", 1936), "Zeyneb Hatun": ("zeynep-hatun", "islami", "Divan", 1474),
    "Aşık Dertli": ("dertli", "islami", "Halk", 1846), "Sümmani": ("summani", "islami", "Halk", 1915),
    "Ahmet Rasim": ("ahmet-rasim", "bati", "Yeni", 1932), "Ahmed Yesevi": ("ahmed-yesevi", "gecis", "Tekke", 1166),
    "Nasreddin Hoca": ("nasreddin-hoca", "islami", "Halk", 1284), "Muhyeddin Abdal": ("muhyiddin-abdal", "islami", "Tekke", 1529),
    # Divan şairleri
    "Sürûrî": ("sururi", "islami", "Tekke", 1591), "Nebîl": ("nebil", "bati", "Divan", 1890),
    "Abdülahad Nûrî": ("abdulahad-nuri", "islami", "Tekke", 1651), "Mezâkî": ("mezaki", "islami", "Divan", 1676),
    "Rahmî": ("rahmi", "islami", "Divan", 1752), "Adni Mahmut Paşa": ("adni-mahmud-pasa", "islami", "Divan", 1474),
    "Üsküdarlı Nûri Mehmed Efendi": ("nuri-mehmed", "islami", "Divan", 1721), "Cevrî": ("cevri", "islami", "Divan", 1654),
    "Kânî": ("kani", "islami", "Divan", 1791), "Abdî": ("abdi", "islami", "Divan", 1769), "Sermed": ("sermed", "islami", "Divan", 1787),
    "Lâmekânî": ("lamekani", "islami", "Tekke", 1625), "Antepli Aynî": ("ayni", "islami", "Divan", 1837),
    "Ahmed Sadık Zîver Paşa": ("ziver-pasa", "islami", "Divan", 1862), "Senih Efendi": ("senih", "bati", "Divan", 1900),
    "Süleyman Senîh Efendi": ("senih", "bati", "Divan", 1900), "Osman Şems": ("osman-sems", "bati", "Divan", 1893),
    "Ani Hatun": ("ani-hatun", "islami", "Divan", 1710), "Âdile Sultan": ("adile-sultan", "bati", "Divan", 1899),
    "Hatice Nakiye Hanım": ("nakiye-hanim", "bati", "Divan", 1899), "Tevhide Hanım": ("tevhide-hanim", "bati", "Divan", 1901),
    "Feride Hanım": ("feride-hanim", "bati", "Divan", 1903), "Şâkir": ("sakir", "islami", "Divan", 1745),
    "Vasıf Osman Bey": ("vasif-osman", "islami", "Divan", 1824), "Agahi": ("agahi", "bati", "Halk", 1921),
    "Abdürrezzâk Nevres": ("nevres", "bati", "Divan", 1876), "Fazıl Paşa": ("fazil-pasa", "bati", "Divan", 1876),
    "Sekkaki": ("sekkaki", "islami", "Divan", 1420), "İzzeddin Hasanoğlu": ("hasanoglu", "islami", "Divan", 1260),
    "Kaytazzade Mehmet Nazım": ("kaytazzade-nazim", "bati", "Yeni", 1924), "Rifat Bey": ("rifat-bey", "bati", "Divan", 1888),
    "II. Osman": ("genc-osman", "islami", "Divan", 1622), "II. Mahmud": ("mahmud2", "islami", "Divan", 1839),
    "II. Murat": ("murad2", "islami", "Divan", 1451), "III. Murad": ("murad3", "islami", "Divan", 1595),
    "III. Selim": ("selim3", "islami", "Divan", 1808), "III. Ahmet": ("ahmed3", "islami", "Divan", 1736),
    "Mehmed Dâniş": ("mehmed-danis", "islami", "Divan", 1837), "Hafız Ahmet Paşa": ("hafiz-ahmed-pasa", "islami", "Divan", 1632),
    # Tekke ve Bektaşî şairleri (çoğu XVI. yüzyıl; Sadettin Nüzhet Ergun'un antolojisinden)
    "Kalender": ("kalender", "islami", "Tekke", 1527), "Seher Abdal": ("seher-abdal", "islami", "Tekke", 1600),
    "Sadık Abdal": ("sadik-abdal", "islami", "Tekke", 1700), "Sersem Ali Baba": ("sersem-ali", "islami", "Tekke", 1569),
    "Abdal": ("abdal", "islami", "Tekke", 1600), "Yetim Ali Çelebi": ("yetim-ali", "islami", "Tekke", 1552),
    "Fâzılî": ("fazili", "islami", "Tekke", 1600), "Fazli": ("fazli", "islami", "Tekke", 1605),
    "Hüseynî": ("huseyni", "islami", "Tekke", 1621), "Husrev": ("husrev", "islami", "Tekke", 1595),
    "Câferî": ("caferi", "islami", "Tekke", 1600), "Kul Hasan": ("kul-hasan", "islami", "Halk", 1736),
    "Şemsî": ("semsi", "islami", "Tekke", 1600), "Kanberî": ("kanberi", "islami", "Tekke", 1600),
    "Yetimî": ("yetimi", "islami", "Tekke", 1600), "Sânî": ("sani", "islami", "Tekke", 1586),
    "Nemayî": ("nemayi", "islami", "Tekke", 1596), "Vahdeti Baba": ("vahdeti", "islami", "Tekke", 1598),
    "Askerî": ("askeri", "islami", "Tekke", 1591), "Kelâmî": ("kelami", "islami", "Tekke", 1600),
    "Şâhî": ("sahi", "islami", "Tekke", 1600), "Haydarî": ("haydari", "islami", "Tekke", 1600),
    "Koyun Abdal": ("koyun-abdal", "islami", "Tekke", 1600), "Tufeylî": ("tufeyli", "islami", "Tekke", 1600),
    "Feyzi Hasan Baba": ("feyzi-hasan", "islami", "Tekke", 1600), "Kul Âdil": ("kul-adil", "islami", "Tekke", 1600),
    "Kul Mazlum": ("kul-mazlum", "islami", "Tekke", 1600), "Azmî": ("azmi", "islami", "Tekke", 1600),
    "Seyyid Ali Sultan": ("seyyid-ali-sultan", "islami", "Tekke", 1450), "Sâfî": ("safi", "islami", "Tekke", 1600),
    "Arşî": ("arsi", "islami", "Tekke", 1562), "Öksüz Dede": ("oksuz-dede", "islami", "Tekke", 1600),
    "Himmeti Baba": ("himmeti", "islami", "Tekke", 1600), "Ballı Baba": ("balli-baba", "islami", "Tekke", 1600),
    "Ahû": ("ahu", "islami", "Tekke", 1600), "Derviş Mehmed": ("dervis-mehmed", "islami", "Tekke", 1600),
    "Kul Bayramlı": ("kul-bayramli", "islami", "Tekke", 1700), "Sıdkı Baba": ("sidki-baba", "bati", "Tekke", 1928),
    "Kul Mehmet": ("kul-mehmed", "islami", "Halk", 1600),
    # Halk şairleri ve âşıklar
    "Âşık Garip": ("asik-garip", "islami", "Halk", 1700), "Aşık Kerem": ("asik-kerem", "islami", "Halk", 1600),
    "Kurbani": ("kurbani", "islami", "Halk", 1550), "Âşık Âhû Karaoğlu": ("ahu-karaoglu", "islami", "Halk", 1700),
    "Âşık Elesker": ("asik-elesker", "bati", "Halk", 1926), "Âşık Şenlik": ("asik-senlik", "bati", "Halk", 1913),
    "Âşık Necef Daşkentli": ("necef-daskentli", "bati", "Halk", 1919), "Âşık Mesleki": ("asik-mesleki", "gunumuz", "Halk", 1939),
    "Erbabi": ("erbabi", "bati", "Halk", 1884), "Ak Aşık": ("ak-asik", "islami", "Halk", 1860),
    # Yeni edebiyat ve Cumhuriyet (ölümü 1955 ve öncesi)
    "Rıza Tevfik Bölükbaşı": ("riza-tevfik", "bati", "Yeni", 1949), "Kemalettin Kamu": ("kemalettin-kamu", "gunumuz", "Cumhuriyet", 1948),
    "Ömer Bedrettin Uşaklı": ("omer-bedrettin", "gunumuz", "Cumhuriyet", 1946),
    "İbrahim Alâeddin Gövsa": ("govsa", "gunumuz", "Cumhuriyet", 1949), "Zati Arca": ("zati-arca", "gunumuz", "Cumhuriyet", 1943),
    "Osman Cemal Kaygılı": ("osman-cemal", "gunumuz", "Cumhuriyet", 1945),
    "Enis Behiç Koryürek": ("enis-behic", "gunumuz", "Cumhuriyet", 1949),
    # Yazar alanında başka yazılışla geçenler ve antolojilerin tek tük şairleri
    "Orhan Veli": ("orhan-veli", "gunumuz", "Yeni", 1950), "Ayıntaplı Aynî": ("ayni", "islami", "Divan", 1837),
    "Leylâ Saz": ("leyla-saz", "bati", "Yeni", 1936), "III. Mustafa": ("mustafa3", "islami", "Divan", 1774),
    "Kul Hüseyin": ("kul-huseyin", "islami", "Tekke", 1700), "Geda Musli": ("geda-musli", "islami", "Halk", 1650),
    "Kemani Serkis Efendi": ("kemani-serkis", "bati", "Yeni", 1944),
}
# Yazarı sayfada belirtilmemiş, bilinen eserler: sayfa başlığı → yazar adı
SAYFA_YAZARI = {"Vesilet'ün Necat": "Süleyman Çelebi", "Kapıldım Gidiyorum Bahtımın Rüzgârına": "Enis Behiç Koryürek"}
# Sadettin Nüzhet Ergun'un XIX. yüzyıla kadarki Bektaşî şairleri antolojisi: içindeki her şair telifsizdir
ERGUN_ANTOLOJISI = re.compile(r"Bekta[şs][iî] Şairleri ve Nefesleri 19 Asıra Kadar", re.I)
DERLEYEN = re.compile(r"(?i)^sadett?in n[uü]zhet ergun$|^sadeddin n[uü]zhet ergun$")
YAZARLAR.update({k: v for k, v in EK_YAZARLAR.items() if k not in YAZARLAR})

ANONIM = [  # (başlık deseni, eser adı, yazar kimliği, dönem, gelenek)
    (re.compile(r"^Orhun Yazıtları"), "Orhun Yazıtları", "yollug-tigin", "islam-oncesi", "Yazıt"),
    (re.compile(r"^(Dede Korkut|Kitâb-ı Dedem Korkut|Hikayet-i Oğuznâme-yi Kazan Beg)"), "Dede Korkut Kitabı", "dede-korkut", "islami", "Halk"),
    (re.compile(r"^Alp Er Tunga Sagusu"), "Alp Er Tunga Sagusu", "anonim-agit", "gecis", "Halk"),
    (re.compile(r"^Marifetname(/|$)"), "Marifetnâme", "erzurumlu-ibrahim-hakki", "islami", "Tekke"),
]
# Yazarı belli olmayan halk ve divan ürünleri: Vikikaynak kategorisine göre. (kategori deseni, yazar kimliği, dönem, gelenek)
# Eser adı sayfa başlığıdır. Yazar alanı boş ya da "Anonim" olmalı; çeviri ve söz yazarı belli olan sayfalar alınmaz.
ANONIM_KATEGORI = [
    (re.compile(r"(?i)türküleri\b|^türküler$|^yöresi belli olmayan türküler$|^türkü hikâyeleri$"), "anonim-turku", "islami", "Halk"),
    (re.compile(r"(?i)manileri$|^maniler$|^türüne göre maniler$|^yörelere göre maniler$"), "anonim-mani", "islami", "Halk"),
    (re.compile(r"(?i)ninniler"), "anonim-ninni", "islami", "Halk"),
    (re.compile(r"(?i)ağıtlar|ağıtları$"), "anonim-agit", "islami", "Halk"),
    (re.compile(r"(?i)^tekerlemeler$|bilmeceler"), "anonim-tekerleme", "islami", "Halk"),
    (re.compile(r"(?i)destanlar$|masallar$|efsaneleri$|efsaneler$|^deyim hikâyeleri$|^atasözü hikâyeleri$"), "anonim-anlati", "islami", "Halk"),
    (re.compile(r"(?i)^nasreddin hoca fıkraları$"), "nasreddin-hoca", "islami", "Halk"),
    (re.compile(r"(?i)^(koşmalar|karşılamalar|nefesler|semailer|varsağılar|deyişler|koçaklamalar|kalenderiler|hoyratlar)$"), "anonim-halk", "islami", "Halk"),
    (re.compile(r"(?i)^islam ilahileri$|^ilahiler$"), "anonim-ilahi", "islami", "Tekke"),
    (re.compile(r"(?i)^(gazeller|kasideler|tâhmis-i kasideler|tarihler \(divan şiiri\)|şarkılar \(divan şiiri\)|tuyuğlar|rubailer|"
                r"osmanlı kitabeleri|osmanlı çeşme kitabeleri)$|kalıbıyla yazılmış divan şiirleri$"), "anonim-divan", "islami", "Divan"),
]
ANONIM_YAZAR = {"", "anonim", "halk", "anonymous", "bilinmiyor"}
KATEGORI = re.compile(r"\[\[\s*(?:Kategori|Category)\s*:\s*([^\]|]+)")
CEVIRI = re.compile(r"\|\s*(?:çevirmen|tercüme|çeviren)\s*=\s*[^\s|}]", re.I)
SOZ_ALAN = re.compile(r"\|\s*(?:söz|söz yazarı|sözler|söz ve müzik|söz-müzik|şair)\s*=\s*([^\n|}]*)", re.I)
SOZ_SATIR = re.compile(r"(?im)^[\s'*]*(?:söz|sözler|söz ve müzik|söz-müzik|söz/müzik)\s*:\s*'*([^\n']+)")
CEVIRI_KAT = re.compile(r"(?i)çevrilmiş|çeviri|sovyet|tıva|tatarca|azerbaycan şarkıları|çocuk şarkıları|yirmi üç nisan|marşlar")

TURKU_HIKAYESI = re.compile(r"(?i)(?:['’]\w+ (?:öyküsü|hik[aâ]yesi)|türküsünün (?:öyküsü|hik[aâ]yesi))$")
# Edebî metin olmayan ya da yazarı yanlış gösterilen sayfalar: çağdaş makale ve tanıtım; Mehmet Âkif'in adına yazılmış, ona ait olmayan metin
ATLA_SAYFA = {"Biga Halk Müziği Kültürü: Kültürel Kaynaşmanın Müzikal Yansıması", "Ey Adem Oğlu", "Ey Adem Oğlu Allah Aşkı",
               "Gölyazı"}
# Şiir geleneğinden olduğu hâlde düzyazı yazılmış metinler: uzun satırları kendi cümleleridir
NESIR_SAYFA = re.compile(r"(?i)mektub|mektup|şikâyetname|kanunn[aâ]me|ferman|marifetname|dede ?m? korkut|oğuznâme|zafer-n[aâ]me|zafern[aâ]me|sened|dilekçe|padişah emri|^fâzıl paşa")
NESIR_YAZAR = {"nasreddin-hoca", "dede-korkut", "anonim-anlati", "anonim-tekerleme"}


def anonim_bul(baslik, txt):
    """Yazarı belli olmayan halk/divan ürünü mü? (yazar_id, dönem, gelenek) ya da None."""
    m = YAZAR_ALAN.search(txt)
    if m and re.sub(r"\[\[|\]\]|Yazar:", "", m.group(1)).strip().lower() not in ANONIM_YAZAR:
        return None
    if CEVIRI.search(txt):
        return None
    kat = [k.strip() for k in KATEGORI.findall(txt)]
    if TURKU_HIKAYESI.search(baslik):
        return None  # türkünün kendisi değil, bugün yazılmış açıklaması
    if any(CEVIRI_KAT.search(k) for k in kat):
        return None
    for m in list(SOZ_ALAN.finditer(txt)) + list(SOZ_SATIR.finditer(txt)):
        deger = re.sub(r"\[\[|\]\]|Yazar:", "", m.group(1)).strip().lower()
        if deger and deger not in ANONIM_YAZAR and "anonim" not in deger and "halk" not in deger:
            return None  # söz yazarı belli (çağdaş bir ozan olabilir): telif riski
    for desen, yid, donem, gelenek in ANONIM_KATEGORI:
        if any(desen.search(k) for k in kat):
            return yid, donem, gelenek
    return None
ANTOLOJI = re.compile(r"^(Bektaşî Şairleri ve Nefesleri|Bektaşi Şairleri ve Nefesleri|Halk Edebiyatı Antolojisi)/(.+)$")
PARANTEZ = re.compile(r"^(.*?)\s*\(([^()]+)\)\s*$")
YAZAR_ALAN = re.compile(r"\|\s*(?:yazar|eser sahibi|müellif)\s*=\s*([^\n|}]+)", re.I)
BASLIK_ALAN = re.compile(r"\|\s*başlık\s*=\s*([^\n|}]+)", re.I)


def kimlik(ad):
    """Yazar adından Bengü yazar kimliği: "Âşık Şenlik" → "asik-senlik"."""
    t = ad.replace("İ", "I").lower().translate(str.maketrans("çğıöşüâîûêô’'", "cgiosuaiueo  "))
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


ANONIM_KAYIT = {  # yazarı belli olmayan ürünlerin derlemde görünen adı
    "anonim-turku": ("Anonim türküler", "Yöresine göre derlenmiş, söz yazarı bilinmeyen halk türküleri."),
    "anonim-mani": ("Anonim maniler", "Halk arasında söylenen, söyleyeni bilinmeyen maniler."),
    "anonim-ninni": ("Anonim ninniler", "Halk ağzından derlenmiş ninniler."),
    "anonim-agit": ("Anonim ağıtlar", "Ölüm, ayrılık ve felaket üzerine yakılmış, yakanı bilinmeyen ağıtlar."),
    "anonim-tekerleme": ("Tekerlemeler ve bilmeceler", "Halk arasında söylenen tekerleme ve bilmeceler."),
    "anonim-anlati": ("Destan, masal ve efsaneler", "Halk anlatıları: destanlar, masallar, efsaneler ve deyim/atasözü hikâyeleri."),
    "anonim-halk": ("Anonim halk şiiri", "Söyleyeni bilinmeyen koşma, karşılama, nefes ve deyişler."),
    "anonim-ilahi": ("Anonim ilahiler", "Söyleyeni bilinmeyen dinî ve tasavvufi ilahiler."),
    "anonim-divan": ("Divan şiiri (şairi belirsiz)", "Vikikaynak'ta şairi belirtilmemiş gazel, kaside, şarkı, tarih ve kitabe manzumeleri."),
    "nasreddin-hoca": ("Nasreddin Hoca", "XIII. yüzyılda Akşehir'de yaşadığı kabul edilen, adına anlatılan fıkralarla tanınan halk bilgesi. Fıkralar anonimdir."),
}
YAZAR_SAYFASI = {}  # metinler() doldurur: Vikikaynak "Yazar:" sayfaları


def yazar_kayitlari():
    """metinler()'den sonra çağrılır: derlemde geçen yazar kimlikleri için (id, ad, yaşam, dönem, gelenek, tür, biyografi).
    Bengü'nün kendi yazar derlemesinde kaydı olmayan yazarlar Vikikaynak yazar sayfasından tanıtılır."""
    out = {}
    for yid, (ad, bio) in ANONIM_KAYIT.items():
        out[yid] = (yid, ad, "", "islami", "Halk" if yid != "anonim-divan" else "Divan", "anonim", bio)
    for ad, (yid, donem, gelenek, olum) in YAZARLAR.items():
        if yid in out:
            continue
        txt = YAZAR_SAYFASI.get(ad, "")
        alan = dict((k.strip(), v.strip()) for k, v in re.findall(r"\|\s*([^=|\n]{1,30}?)\s*=\s*([^\n|]*)", txt[:4000]))
        dog, ol = alan.get("doğumyılı", "").strip("? "), alan.get("ölümyılı", "").strip("? ")
        yasam = f"{dog or '?'} – {ol or '?'}" if (dog or ol) else ""  # tahmini ölüm yılları (1600 vb.) gösterilmez
        bio = metin_onar(re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]|'{2,}", r"\1", alan.get("açıklamalar", ""))).strip(" .")
        bio = (bio + ". " if bio else "") + "Metinleri Türkçe Vikikaynak'tan alınmıştır."
        out[yid] = (yid, ad, yasam, donem, gelenek, "şair", bio)
    return out


# İçindeki metni koruyan biçim şablonları ({{orta|<poem>…</poem>}}, {{söz|…}}); öteki şablonlar (künye, kaynak, uyarı) atılır
KAPSAYICI = {"söz", "center", "centre", "orta", "ortala", "ortalı ve hizalı", "ortalı", "sağ", "sol", "sola hizala", "sağa hizala", "şiir",
             "poem", "block center", "kenar boşluğu", "metin girintisi", "blok", "larger", "smaller", "x-larger", "xx-larger", "xxx-larger",
             "x-smaller", "büyük", "küçük", "kısa-büyük harfler", "sc", "italik", "kalın", "nowrap", "font", "renk", "color", "gap metin"}
ORTALI = {"center", "centre", "orta", "ortala", "ortalı"}
SATIR_KIRAN = {"girinti", "sütun-3", "sütun-2", "sütun-başla", "sütun-son", "nop", "dhr", "rule"}  # {{girinti|2}}: yarım dizeleri ayırır
SABLON = re.compile(r"\{\{([^{}]*)\}\}")
SON_BOLUM = re.compile(r"(?im)^=+[ \t]*(?:dış bağlantı|dış link|kaynakça|kaynaklar?\b|dipnot|notlar?\b|ayrıca bak|sözlük|kelimeler|"
                       r"açıklama|bilgi\b|hikâyesi|hikayesi|referans|bağlantılar)[^=\n]*=+[ \t]*$")


def _sablon_ac(m):
    ic = m.group(1)
    ad, _, govde = ic.partition("|")
    ad = ad.strip().lower().replace("i̇", "i")
    if ad == "'":
        return "'"
    if ad in SATIR_KIRAN:
        return "\n"
    if re.search(r"(?i)<poem", govde) and not ad.startswith(("eser", "anonim eser")):
        return govde[re.search(r"(?i)<poem", govde).start():]
    if ad in KAPSAYICI:
        ic = re.sub(r"^\s*(?:1|metin|text)\s*=", "", govde.rsplit("|", 1)[-1])
        return f"\n\n{ic}\n\n" if ad in ORTALI and "\n" not in ic.strip() else ic  # ortalanmış başlık dizeye yapışmasın
    return ""


def temizle(txt):
    """Viki işaretlemesini atıp düz şiir/metin satırları bırakır."""
    t = re.sub(r"<ref[^>]*?/>|<ref.*?</ref>", "", txt, flags=re.S)
    t = re.sub(r"<!--.*?-->", "", t, flags=re.S)
    t = re.sub(r"\[\[(?:Kategori|Category|Dosya|File|Resim|Image):[^\]]*\]\]", "", t, flags=re.I)
    son = SON_BOLUM.search(t)
    if son and son.start() > len(t) // 4:  # metnin ardındaki "Kaynakça", "Dış bağlantılar", "Sözlük" bölümleri şiir değildir
        t = t[:son.start()]
    t = re.sub(r"(?m)^[:*#]+[ \t]*\[\[[^\]]*\]\][ \t]*$", "", t)  # yalnız bağlantıdan oluşan satır: içindekiler listesi
    t = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", t)
    t = re.sub(r"\[https?://\S+\s*([^\]]*)\]", r"\1", t)
    for _ in range(6):  # iç içe şablonlar içten dışa açılır
        y = SABLON.sub(_sablon_ac, t)
        if y == t:
            break
        t = y
    # "dize<br>\n" tek satır sonudur; iki satır sonu sayılırsa her dize ayrı kıtaya düşer
    t = re.sub(r"<br[^>]*>[ \t]*\n?", "\n", t, flags=re.I)
    t = re.sub(r"</center\s*>", "\n\n", t, flags=re.I)
    t = re.sub(r"</?(?:poem|center|div|p|table|tr|td)\b[^>]*>", "\n", t, flags=re.I)
    t = re.sub(r"</?(?:section|noinclude|onlyinclude|includeonly|pages|nowiki|references|span|abbr|u|s|em|strong|blockquote|hr|"
               r"big|small|i|b|sup|sub|font)\b[^>]*>", "", t, flags=re.I)  # satır içi biçim ve <section begin="A1"/> etiketleri
    t = re.sub(r"'{2,}", "", t)
    t = re.sub(r"(?m)^:+[ \t]*", "", t)  # girinti işareti: Vikikaynak'ta pek çok şiirin her dizesi ":" ile başlar
    t = re.sub(r"^[=*#;|!{}].*$", "", t, flags=re.M)  # başlık, tablo, liste işaretleri
    return t


CUMLE_SONU = re.compile(r"(?<=[.!?…;:])\s+(?=[\"'«“‘(\-–—]?[A-ZÇĞİÖŞÜÂÎÛ0-9])")


def parcala(s, sinir=220):
    """Düzyazı paragraflarını (220 karakterden uzun satırlar) cümle cümle, sınırı aşmayan parçalara böler."""
    if len(s) <= sinir:
        return [s]
    out, cur = [], ""
    for c in CUMLE_SONU.split(s):
        if cur and len(cur) + 1 + len(c) > sinir:
            out.append(cur)
            cur = c
        else:
            cur = f"{cur} {c}" if cur else c
    if cur:
        out.append(cur)
    return [p for p in out if len(p) <= sinir * 1.5]  # bölünemeyen çok uzun parçalar (tablo, liste) atılır


# Eserin kendisi olmayan satırlar: derleme künyesi, kaynakça, internet adresi, yayın ve telif notu, dipnot
METIN_DISI = re.compile(
    r"(?i)^\W*(?:derleyen|derlenen yer|derleme tarihi|notaya alan|notalayan|kaynak kişi|repertuar no)\s*:"
    r"|https?:|\bwww\.|\bISBN\b|vikikaynak|\bkamu malıdır|fikir ve sanat eserleri kanunu|transkripsiyon(?:u|lar)"
    r"|\(\d{4}\).*(?:üniversite|yayın|basım|enstitü)|\bC\. ?\d+, ?S\. ?\d+|\(\w+, \d{4}, s\. ?\d+(?:[-–]\d+)?\)\W*$"
    r"|^bu eser .*çevrilmi|yeni türk harfleriyle yap|^metnin son bölümlerinde|^[¹²³]\s*bu mısra|^bu türkü[, ].*derlenmiştir|hikayelerini anlatan bir türkü")
SUNUS = re.compile(r"(?:dercediyorum|naklediyorum)\W*$|mecmua\w* .*tesadüf edil")  # derleyenin şiiri sunan cümlesi
NESIR = 110  # şiir sayfasında bundan uzun satır dize değildir: şairin hayatı, açıklama, sözlükçe


def satirlar(txt, siir=False):
    """Kıtalara (boş satırla ayrılan bloklar) bölünmüş satır listesi: [(kita_no, satir), …]
    siir: antolojilerde şiirin önünde ya da ardında duran düzyazı (şairin hayatı, açıklama) tanık sayılmaz. Uzun satırlar,
    sayfanın çoğu dizeyse atılır; düzyazı eserin (mektup, fıkra) cümleleri kalır. "antoloji": ölçmeye gerek yok."""
    bloklar = [[metin_onar(ham).strip(" \t ") for ham in blok.split("\n")] for blok in re.split(r"\n\s*\n", temizle(txt))]
    boylar = sorted(len(s) for b in bloklar for s in b if len(s) > 2)
    siir = siir == "antoloji" or siir and bool(boylar) and boylar[len(boylar) // 2] < 60
    out, kita = [], 0
    for blok in bloklar:
        dolu = False
        if siir and any(len(s) > NESIR for s in blok):  # aynı paragrafın kısa kalan cümleleri de düzyazıdır
            blok = [s for s in blok if len(s) < 60 and not s.endswith(".")]
        if siir:
            blok = [s for s in blok if not SUNUS.search(s)]
        for s in (p for ham in blok if not METIN_DISI.search(ham) for p in parcala(ham)):  # &acirc; → â, yumuşak tire, kalmış etiketler
            if 3 <= len(s) <= 330 and re.search(r"[A-Za-zÇĞİÖŞÜçğıöşüâîû]{2,}", s) and not s.startswith(("http", "Kaynak", "Not:")) \
                    and not re.fullmatch(r"[—–\-*]\s*[\w. ]{1,30}\s*[—–\-*]", s):  # "— Murabba —" gibi ara başlıklar
                out.append((kita, s))
                dolu = True
        if dolu:
            kita += 1
    return out


BEYIT_NO = re.compile(r"^\(?(\d{1,4})(?:\s*[.)\-–]\s*|\s+)(?=[^\d\s])")


def numara_at(satirlar_):
    """Mesnevi yayınlarındaki beyit numaralarını atar ("105 Hâkdan her zerre…"). Yalnız sayfadaki numaralar düzenli
    artıyorsa: düzyazıdaki "1. madde" gibi satırlara dokunulmaz."""
    no = [int(m.group(1)) for _, s in satirlar_ if (m := BEYIT_NO.match(s))]
    artan = sum(b == a + 1 or b == a + 5 for a, b in zip(no, no[1:]))
    if len(no) < 4 or artan < 0.7 * (len(no) - 1):
        return satirlar_
    return [(k, BEYIT_NO.sub("", s)) for k, s in satirlar_]


def _hece(s):
    return len(re.findall(r"[aeıioöuüâîûêô]", s.lower().replace("i̇", "i")))


def baslik_at(satirlar_, adlar):
    """Metnin başında kendi başına duran başlık satırını atar. Pek çok şiirin adı ilk dizesidir ("Halk içinde mu'teber bir
    nesne yok devlet gibi"): hece sayısı öteki dizelerle aynıysa ya da kıtanın parçasıysa başlık değil dizedir, kalır."""
    if len(satirlar_) < 3:
        return satirlar_
    (k, ilk), sonraki = satirlar_[0], satirlar_[1:]
    heceler = sorted(_hece(m) for _, m in sonraki)
    orta = heceler[len(heceler) // 2]
    if normal(ilk) in {normal(a) for a in adlar if a} and sonraki[0][0] != k and abs(_hece(ilk) - orta) > 1:
        return sonraki
    return satirlar_


def orhun_satirlari(txt):
    """Orhun Yazıtları tablosu: | no | kod | Göktürk harfli | harf çevirisi | çeviri yazı | Türkiye Türkçesi |
    → [(kita, çeviri_yazı, türkçe_çeviri, göktürk), …]"""
    out = []
    kita = 0
    for bolum in re.split(r"\n==+[^=\n]+==+\n", txt):
        for satir in re.split(r"\n\|-", bolum):
            hucreler = []
            for s in satir.split("\n"):
                if s.startswith("|") and not s.startswith(("|+", "|}", "|-")):
                    h = s[1:]
                    if re.match(r"\s*style\s*=", h) and "|" in h:
                        h = h.split("|", 1)[1]
                    hucreler.append(h.strip())
            if len(hucreler) >= 6:
                yazi, cev, tr = hucreler[2], hucreler[4] or hucreler[3], hucreler[5]
                cev = re.sub(r"\s*:\s*", " ", cev).strip()
                if cev and tr:
                    out.append((kita, cev, re.sub(r"'{2,}", "", tr), re.sub(r"\s*:\s*", " ", yazi).strip()))
        kita += 1
    return out


KATEGORI_YAZAR = re.compile(r"\[\[\s*(?:Kategori|Category)\s*:")


def yazar_bul(baslik, txt):
    m = YAZAR_ALAN.search(txt)
    if m:
        ad = re.sub(r"\[\[|\]\]|Yazar:", "", m.group(1)).strip()
        if ad and ad not in YAZARLAR and ERGUN_ANTOLOJISI.search(txt) and not DERLEYEN.match(ad) and ad.lower() not in ANONIM_YAZAR:
            YAZARLAR[ad] = (kimlik(ad), "islami", "Tekke", None)
        if ad in YAZARLAR:
            return ad, (BASLIK_ALAN.search(txt).group(1).strip() if BASLIK_ALAN.search(txt) else baslik.split("/")[0])
    m = PARANTEZ.match(baslik)
    if m and m.group(2).strip() in YAZARLAR:
        return m.group(2).strip(), m.group(1).strip()
    m = ANTOLOJI.match(baslik)
    if m:
        ad = m.group(2).strip()
        if ad not in YAZARLAR:  # antolojideki (XVI–XIX. yy) Bektaşî ve halk şairleri
            YAZARLAR[ad] = (kimlik(ad), "islami", "Tekke", None)
        return ad, m.group(1)
    if baslik in SAYFA_YAZARI:
        return SAYFA_YAZARI[baslik], baslik
    if m_ := KATEGORI_YAZAR.search(txt):  # "Kul Himmet'in deyişleri", "Fuzûlî gazelleri"
        for ad in YAZARLAR:
            if re.search(r"\[\[\s*(?:Kategori|Category)\s*:\s*" + re.escape(ad) + r"(?:['’]\w+)?(?:\s|\]|\|)", txt[m_.start():]):
                return ad, baslik.split("/")[-1]
    return None, None


TARIH_ALAN = re.compile(r"\|\s*(?:yıl|tarih|yayın tarihi|yayım tarihi)\s*=\s*[^\n|]{0,20}?\b(1[0-9]{3})\b", re.I)


def tarih_bul(txt):
    m = TARIH_ALAN.search(txt)
    return m.group(1) if m else None


SAYFALAR = re.compile(r"<pages\b([^>]*)>|\{\{\s*#tag:pages\s*\|([^{}]*)\}\}", re.I)
OZNITELIK = re.compile(r"(\w+)\s*=\s*(?:\"([^\"]*)\"|([^\s\"/|>]+(?:[^\"|>=]*?(?=\s+\w+\s*=|\s*/?$|\|))?))")


def _bolum(txt, ad):
    """Taranmış sayfanın <section begin="ad"/> … <section end="ad"/> arasındaki metni; bölüm yoksa None."""
    m = re.search(r"<section\s+begin\s*=\s*\"?" + re.escape(ad) + r"\"?\s*/?>(.*?)(?:<section\s+end\s*=\s*\"?" + re.escape(ad)
                  + r"\"?\s*/?>|$)", txt, flags=re.S | re.I)
    return m.group(1) if m else None


def tarama_metni(txt, tarama):
    """Sayfaya <pages index=… from=… to=… onlysection=…/> ile aktarılan taranmış kitap sayfalarının metni.
    Bölüm (section) sınırlarına uyulur: aynı sayfadaki komşu şiirler (başka şairlerin dizeleri) karışmaz."""
    out = []
    for m in SAYFALAR.finditer(txt):
        o = {k.lower(): (a or b).strip() for k, a, b in OZNITELIK.findall(m.group(1) or m.group(2) or "")}
        dosya, bas, son = o.get("index", ""), o.get("from", ""), o.get("to", o.get("from", ""))
        if not dosya:
            continue
        if not (bas.isdigit() and son.isdigit()):  # tek görsellik belge: index=X.png from=X.png
            out.append(tarama.get(bas or dosya, ""))
            continue
        bas, son = int(bas), int(son)
        if not 0 <= son - bas <= 400:
            continue
        for i in range(bas, son + 1):
            t = tarama.get(f"{dosya}/{i}", "")
            if o.get("onlysection"):
                t = _bolum(t, o["onlysection"]) or ""
            else:
                if i == bas and o.get("fromsection"):
                    b = re.search(r"<section\s+begin\s*=\s*\"?" + re.escape(o["fromsection"]) + r"\"?\s*/?>", t, re.I)
                    t = t[b.end():] if b else t
                if i == son and o.get("tosection"):
                    b = re.search(r"<section\s+end\s*=\s*\"?" + re.escape(o["tosection"]) + r"\"?\s*/?>", t, re.I)
                    t = t[:b.start()] if b else t
            out.append(t)
    return "\n".join(out)


def _oku():
    """Dökümü bir kez okuyup ad alanlarına ayırır: metin sayfaları, taranmış sayfalar (Sayfa:), yazar sayfaları."""
    ana, tarama, yazar_sayfasi = [], {}, {}
    for _, el in ET.iterparse(bz2.open(DOKUM), events=("end",)):
        if not el.tag.endswith("}page"):
            continue
        ns = el.find("{*}ns").text
        baslik = el.find("{*}title").text
        txt = el.find("{*}revision/{*}text").text or ""
        yonlendirme = el.find("{*}redirect") is not None
        el.clear()
        if yonlendirme:
            continue
        if ns == "0":
            ana.append((baslik, txt))
        elif ns == "250":  # Sayfa: (taranmış kitap sayfalarının metni)
            # <noinclude> başlık/altlık kısımlarını at
            tarama[baslik.split(":", 1)[1]] = re.sub(r"<noinclude>.*?</noinclude>", "", txt, flags=re.S)
        elif ns == "100":  # Yazar:
            yazar_sayfasi[baslik.split(":", 1)[1]] = txt
    return ana, tarama, yazar_sayfasi


def metinler():
    """(yazar_adı, yazar_id, dönem, gelenek, eser, sayfa_başlığı, satırlar, tarih) üretir."""
    ana, tarama, yazar_sayfasi = _oku()
    YAZAR_SAYFASI.update(yazar_sayfasi)
    # Yazar sayfalarındaki eser bağlantıları → sayfa başlığı: yazar adı
    yazar_eseri = {}
    for ad, txt in yazar_sayfasi.items():
        if ad not in YAZARLAR:
            continue
        for hedef in re.findall(r"\[\[([^\]|#]+)", txt):
            hedef = hedef.strip()
            if not re.match(r"(?i)(Kategori|Category|Dosya|File|Yazar|w|wikipedia|Vikipedi):", hedef):
                yazar_eseri.setdefault(hedef, ad)
    # Ana sayfaların başlık → yazar eşlemesini alt sayfalara da yay (Eser/Bölüm)
    for baslik, txt in ana:
        if txt.lstrip().lower().startswith("#yönlendi") or "{{anlam ayrımı" in txt.lower():
            continue
        if baslik in ATLA_SAYFA or re.search(r"Yönetmeli[kğ]|Yönerge|Genelge", baslik):
            continue  # mevzuat edebî metin değildir
        if baslik.startswith("Orhun Yazıtları ("):
            s = orhun_satirlari(txt)
            if s:
                eser = baslik[baslik.index("(") + 1:-1] + " Yazıtı"
                yield None, "yollug-tigin" if "Tonyukuk" not in baslik else "tonyukuk", "islam-oncesi", "Yazıt", eser, baslik, s, "732" if "Kül" in eser else "735" if "Bilge" in eser else "720–725?"
            continue
        # Taranmış sayfalardan aktarılan metni ekle
        ek = tarama_metni(txt, tarama)
        if ek:
            txt += "\n\n" + ek
        ad, eser = yazar_bul(baslik, txt)
        if not ad:
            kok = baslik.split("/")[0]
            ad = yazar_eseri.get(baslik) or yazar_eseri.get(kok)
            eser = kok if ad else None
        if ad:
            yid, donem, gelenek, _ = YAZARLAR[ad]
        else:
            an = next((a for a in ANONIM if a[0].search(baslik)), None)
            if an:
                ad, eser, yid, donem, gelenek = None, an[1], an[2], an[3], an[4]
            else:
                ak = anonim_bul(baslik, txt)
                if not ak:
                    continue
                ad, eser, (yid, donem, gelenek) = None, baslik.split("/")[0], ak
        eser = re.sub(r"\s*:\s*$", "", eser or "")
        siir = gelenek in ("Halk", "Tekke", "Divan") and yid not in NESIR_YAZAR and not NESIR_SAYFA.search(baslik)
        if ANTOLOJI.match(baslik):
            siir = "antoloji"
        s = baslik_at(numara_at(satirlar(txt, siir)), (eser, baslik, baslik.split("/")[-1], PARANTEZ.sub(r"\1", baslik)))
        if len(s) >= 2:
            yield ad, yid, donem, gelenek, eser, baslik, s, tarih_bul(txt)
