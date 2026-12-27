"""Bengü — şiirde ve düzyazıda sık geçen kelimelerin çözümlemedeki okunuşu.

Sözlükte aynı yazılışlı birçok kayıt vardır (hem: hemoglobinde bulunan protein; yar: uçurum; ali: perşembe; uyan: at gemi).
Çözümleyici böyle kelimelerde önce buradaki okunuşu gösterir; sözlükteki öteki kayıtlar "Başka okuma" olarak kalır.
  SIK      : biçim → (sözlük biçimi, kısa anlam). Zamir, edat, bağlaç, ünlem ve çok geçen eş sesliler (Bengü derlemesi)
  CEKIM    : biçim → kök. Çekimli biçim, aynı yazılışlı başka bir maddeyle karışmasın (yüzün → yüz, derdime → dert)
  FIIL_KOK : yalnız fiillere gelen ekle bitiyorsa kökü fiil sayılan gövdeler (uyandı → uyanmak, saldı → salmak)
"""
import re

SIK = {}
for satir in """
bir=bir=sayı adı; herhangi bir; tek, aynı
ne=ne=hangi şey, nasıl, ne kadar (soru ve ünlem sözü)
yar yâr yari yâri yarim yârim yare=yâr=sevgili; dost
de da dahi dahı=de=dahi, bile; bağlama sözü
deyu deyü diyu diyü=diye=diyerek, … diye
ile=ile=birliktelik ve araç bildiren edat; ve
birle birlen=ile=birliktelik ve araç bildiren edatın eski biçimi
benim benüm=benim=bana ait
mi mı mu mü misin mısın musun müsün midir mıdır mudur müdür midür miyim=mi=soru eki
baş=baş=vücudun boyundan yukarısı, kafa; başlangıç; önder
ali alinin aliye alidir ali'm=Ali=Hz. Ali; kişi adı
hak hakk hakka hakkâ=Hak=Tanrı; gerçek, doğruluk; pay
dil=dil=gönül (Farsça dil); konuşma organı ve lisan (Türkçe)
oy oyy=oy=acıma, özlem ve seslenme ünlemi
hem=hem=üstelik, ayrıca; hem … hem: ikisi birden
ah âh=âh=acı, özlem ve pişmanlık ünlemi; iç çekiş
değil değüldür degül=değil=olumsuzluk sözü
ya=ya=ey (seslenme); yahut; şaşma ve pekiştirme sözü
yâ=yâ=ey (Arapça seslenme sözü)
hey=hey=seslenme ünlemi
allah allahım=Allah=Tanrı, yaratıcı
muhammed=Muhammed=İslam peygamberi; övülmüş (kişi adı)
mustafa mustafâ=Mustafa=seçilmiş; Hz. Muhammed'in adlarından
hasan=Hasan=Hz. Hasan; kişi adı
hüseyin hüseyn=Hüseyin=Hz. Hüseyin; kişi adı
bektaş bektâş=Bektaş=Hacı Bektaş Veli
biz=biz=birinci çoğul kişi zamiri
aman amman=aman=yalvarma, bıkkınlık ve beğenme ünlemi
le lele=le=türkülerde seslenme ve nakarat sözü
leylim leyli=leylim=türkülerde nakarat sözü
dal=dal=ağacın kolu
anın anun anuñ anıñ=onun=o zamirinin eski ilgi hâli
andan anda=ondan, orada=o zamirinin eski çekimi
cümle=cümle=bütün, hep; söz dizisi
ehl ehil=ehl=sahip; bir şeyin içinde olan, ondan anlayan (ehl-i dil: gönül ehli)
felek=felek=gökyüzü; talih, kader
en=en=üstünlük bildiren söz; genişlik
tâ ta=tâ=-e kadar; uzaklık ve süreklilik bildirir
çün=çün=çünkü; gibi; -ince
deli=deli=aklını yitirmiş; coşkun, taşkın
alem âlem âlemi âleme âlemin=âlem=dünya, evren; herkes
aşık=âşık=seven, tutkun; saz şairi
şah şâh=şah=padişah, hükümdar; tekke şiirinde Hz. Ali
bağ=bağ=üzüm bahçesi, bahçe; ip, düğüm, ilişki
bel=bel=gövdenin kalça ile göğüs arası; dağ geçidi
yana=yana=doğru, tarafına; yanarak
hal=hâl=durum, içinde bulunulan şartlar
idim idin idik idüm idük=idi=ek-fiilin geçmiş zamanı
içün=için=amacıyla; sebebiyle
gönl gönül=gönül=duyguların, sevginin kaynağı sayılan iç dünya
ömr=ömür=yaşam süresi, hayat
beş=beş=dört ile altı arasındaki sayı
koyun=koyun=göğüs, kucak (koynu); küçükbaş hayvan
sırr=sır=gizli tutulan şey, giz
başka=başka=diğer, ayrı
oğul=oğul=erkek evlat
yayla=yayla=yazın çıkılan yüksek, serin yer
has=has=özgü; saf, seçkin
abdal=abdal=gezgin derviş, kendini Hakk'a vermiş kişi
hani kanı=hani=nerede; hatırlatma sözü
niçe nice=nice=nasıl; ne kadar çok
nefes=nefes=soluk; Bektaşî şiiri; hayır dua
sıhhat=sıhhat=sağlık; doğruluk
devlet=devlet=talih, mutluluk, makam (eski); devlet yönetimi
içinde=içinde=iç tarafında; süresince
dost=dost=sevilen, güvenilen arkadaş; sevgili; tekke şiirinde Tanrı
nazlı=nazlı=naz eden, el üstünde tutulan
artık=artık=bundan böyle; arta kalan
üstüne=üstüne=üzerine
sonra=sonra=ardından, daha geç
anne=anne=çocuğu olan kadın
gerek=gerek=lazım, icap eden
eğer ger=eğer=şart bildiren söz
kimi=kimi=bazısı; hangi kişiyi; (doğu ağızlarında) gibi
garip garib=garip=yurdundan uzak, kimsesiz; şaşılacak
gül=gül=dikenli, güzel kokulu çiçek; şiirde sevgilinin yüzü
bülbül=bülbül=güzel öten küçük kuş; şiirde âşık
peri=peri=güzelliğiyle anılan hayalî varlık; şiirde sevgili
mest=mest=sarhoş, kendinden geçmiş
naz=naz=kendini ağırdan satma, işve
kaşı=kaş=gözün üstündeki kıllar
ah-ı=ah=iç çekiş
şam=Şam=Suriye'nin başkenti; (Farsça şâm) akşam
yunus=Yunus=Yunus Emre; kişi adı
pınar=pınar=yerden kaynayan su, kaynak
karaca=karaca=geyiğe benzer küçük av hayvanı; karaya çalan
ela elâ=ela=sarıya çalar kestane renkli (göz)
mail mâil=mâil=eğilimli, gönül veren
sen=sen=ikinci tekil kişi zamiri
siz=siz=ikinci çoğul kişi zamiri
mihriban mihribân mehriban mehribân=mihriban=şefkatli, sevecen; kadın adı
gibi=gibi=benzerlik bildiren edat: ona benzer biçimde
bütün=bütün=hepsi, tamamı
dolu=dolu=dolmuş, boş olmayan; tekke şiirinde içki kadehi
tek=tek=yalnız, bir; eski dilde gibi
yel=yel=rüzgâr
hudâ hüdâ huda hüda=Hüdâ=Tanrı
kadın=kadın=yetişkin dişi insan
burda burdan=burada=bu yerde, bu yerden
kar=kar=gökten beyaz ve hafif taneler hâlinde yağan donmuş su buharı
altında=altında=alt tarafında
halim halimi hâlim hâlimi halin halini halimden=hâl=durum, içinde bulunulan şartlar
biraz=biraz=az miktarda, bir parça
olan olanlar=olan=bulunan, var olan
la=la=türkülerde nakarat sözü; seslenme sözü
nanay ninna ninni nina=nakarat sözü=ninni ve türkülerde ezgiyi tamamlayan söz
önü=ön=bir şeyin karşıya bakan yanı
yüce=yüce=yüksek, ulu
mena=mânâ=anlam
alim=Ali=Ali'm: Hz. Ali; kişi adı
neyler neylersin neylesin=ne eyler=ne yapar, ne yapsın
hacı=hacı=hacca gitmiş kimse; saygı sanı
er=er=erkek, yiğit kişi; (Farsça) eğer
kalb kalp kalbi=kalp=yürek, gönül; bir şeyi çevirme, değiştirme
diyerek=diyerek=söyleyerek, … diye
oğlu=oğul=erkek evlat
kanlı=kanlı=kana bulanmış
vah=vah=acıma ve üzüntü ünlemi
menden=benden=ben zamirinin çıkma hâli (Azerbaycan sahası)
belli=belli=açık, bilinen
aceb acep=acaba=merak ve kuşku sözü; şaşılacak şey
belâ=belâ=sıkıntı, musibet; (Arapça) evet
devr devir=devir=dönüş; zaman, çağ
ondan=ondan=o zamirinin çıkma hâli; o sebeple
be=be=seslenme sözü; (Farsça) -e, ile
osman=Osman=Hz. Osman; kişi adı
min=min=(Arapça) -den; (Çağatay) ben, bin
elma=elma=yuvarlak, kırmızı ya da yeşil meyve
sine sinem sineme sinemi sinemde=sine=göğüs, gönül
gurban gurbanım=kurban=adak; uğruna can verilen
adem âdem=âdem=insan; Hz. Âdem (adem: yokluk)
koca=koca=eş; yaşlı, büyük
gara=kara=siyah
tanrı=Tanrı=evreni yaratan yüce varlık, Allah
rab rabb=Rab=Tanrı, besleyip yetiştiren
keklik=keklik=sesi ve yürüyüşü beğenilen av kuşu; şiirde salınan güzel
gene=gene=yine, tekrar
hân=han=hükümdar; (Farsça) sofra
kat=kat=tabaka; yan, huzur
fâilâtün feilâtün feilün fâilün mefâîlün mefâilün müstef'ilün=tef'ile=aruz vezninin ölçü parçası
m'ola=mi ola=acaba olur mu
diz=diz=bacağın bükülen yeri
ocak=ocak=ateş yanan yer; aile, yuva
gayri gayrı=gayrı=artık, bundan böyle; başka
menzil=menzil=konak yeri, varılacak yer
saf=saf=temiz, katışıksız; sıra
delik=delik=oyuk, açıklık
kande=kande=nerede
kün=kün=(Arapça) "ol" emri
türkmen=Türkmen=Oğuz Türkü
pes=pes=(Farsça) sonra, öyleyse; alçak ses
hu hû=Hû=O: Tanrı; dervişlerin seslenişi
çay=çay=küçük akarsu; çay bitkisi ve içeceği
mülk=mülk=ülke, hükümranlık; taşınmaz mal
saz=saz=telli çalgı, bağlama; kamış
sürme=sürme=göze çekilen siyah boya
""".strip().splitlines():
    bicimler, baslik, anlam = satir.split("=")
    for b in bicimler.split():
        SIK[b] = (baslik, anlam)

CEKIM = dict(c.split(":") for c in """
    bak:bakmak bâk:bakmak ver:vermek kıl:kılmak al:almak uyan:uyanmak sal:salmak bil:bilmek tut:tutmak gör:görmek gel:gelmek git:gitmek dur:durmak
    dön:dönmek düş:düşmek kal:kalmak çık:çıkmak sor:sormak vur:vurmak ağla:ağlamak söyle:söylemek eyle:eylemek yürü:yürümek oyna:oynamak
    gir:girmek koy:koymak et:etmek id:etmek iste:istemek geç:geçmek otur:oturmak olmuş:olmak bilmez:bilmek
    aşkın:aşk aşkına:aşk aşkı:aşk aşkından:aşk aşkınla:aşk derdim:dert derdime:dert derdimi:dert derde:dert derdin:dert derdi:dert derdine:dert
    yüzün:yüz yüzüne:yüz yüzünün:yüz yüzünden:yüz yüzünde:yüz yoluna:yol yolunda:yol kanım:kan kanına:kan gözler:göz gözün:göz
    ahım:ah âhım:ah ahımdan:ah âhımdan:ah ahından:ah âhından:ah ahı:ah âhı:ah şem'i:şem şem’i:şem
    bağa:bağ bağı:bağ bağın:bağ bağım:bağ bağda:bağ bağdan:bağ
    canı:can canım:can kulun:kul kulum:kul gülün:gül güle:gül balı:bal dalı:dal teni:ten eli:el elin:el elim:el
    bah:bakmak yaşı:yaş özün:öz dile:dil içi:iç içine:iç yanına:yan olmaya:olmak sar:sarmak aşka:aşk elde:el elden:el elimden:el elime:el
    gözlüm:gözlü karşımda:karşı karşımdan:karşı yerine:yer gülü:gül bul:bulmak ucu:uç yatan:yatmak bulamadım:bulmak esmerim:esmer boylum:boylu
    doya:doymak akan:akmak ede:etmek hayatı:hayat çek:çekmek evin:ev ayın:ay sözün:söz sözüne:söz sözünü:söz başını:baş salan:salmak anan:ana
    kapusu:kapı kapusun:kapı kapusunda:kapı kapısı:kapı kendini:kendi kendine:kendi kana:kan
    elidir:el herkesin:herkes sevmeye:sevmek nesin:ne dügün:düğün dügüne:düğün dilim:dil dünyada:dünya sürmelim:sürmeli yarin:yar yârin:yâr
    """.split())

FIIL_KOK = {k: k for k in """
    ol et ed gel gid git al ver gör bil bul kal dur dön düş yan çık bak ağla sev söyle geç iste de di vur öl yap aç çek gir koy kıl eyle sor uyan
    sal tut yaz oku iç kaç koş yürü in bin sar sat yak yık yat kalk otur gül oyna gez ara at ak dol doğ bat kes kır es sön sol aldan inan uç
    çağır ayrıl yetiş yet dök giy göster götür getir bırak unut utan duy dinle kork kurtul kurtar yarat kavuş sus sür soy sök çöz diz dik
    işit anla açıl dolaş dolan dokun çal kon göç yalvar üz uyu uy bekle besle söylen gizle sakla özle dile inle yağ aş taş sız büyü
    """.split()}
FIIL_KOK.update({"ed": "et", "gid": "git", "bol": "ol", "id": "et", "kör": "gör", "vir": "ver", "agla": "ağla", "yüri": "yürü", "it": "et", "kel": "gel",
                 "ket": "git", "keç": "geç", "kir": "gir", "ber": "ver", "bar": "var", "tüş": "düş", "yığla": "ağla", "dut": "tut", "ur": "vur"})
_U, _A = "[ıiuü]", "[ae]"
_KISI = rf"(?:{_U}m|{_A}m|s{_U}n(?:{_U}z)?|{_U}z|l{_A}r)?"
_EKLI = re.compile(
    rf"(?:m{_A})?(?:"
    rf"[dt]{_U}(?:m|n|k|n{_U}z|l{_A}r)?|{_U}[pb]|y{_U}[pb]|y?{_A}l{_U}m|y?{_A}y{_U}[mn]|m{_U}ş{_KISI}(?:t{_U}r)?|s{_A}(?:m|n|k|n{_U}z|l{_A}r)?|"
    rf"{_A}r{_KISI}|{_U}r{_KISI}|(?<=[aeıioöuü])r{_KISI}|(?<=m{_A})z{_KISI}|{_U}yor{_KISI}|y?{_A}c{_A}[kğ]{_KISI}|s{_U}n(?:l{_A}r)?|"
    rf"y?{_A}r{_A}k|y?{_U}nc{_A}|[dt]{_U}k[çc]{_A}|(?<=m{_A})d{_A}n|(?<=m{_A})m|(?<=m{_A}))$")


# Aynı yazılışlı bir ad varsa da şiirde hemen her zaman fiil olan geniş zaman biçimleri (yanar, öter); ötekilerde ad öne geçer (eser, yazar)
_GENIS = set("yanar gezer tutar solar yeter öter içer dolar güler alır kalır sarar benzer durur ağlar uçar bekler özler gider düşer görünür bulunur yağar".split())
_KESIN = re.compile(rf"(?:[dt]{_U}(?:m|n|k|n{_U}z|l{_A}r)?|{_U}[pb]|m{_U}ş{_KISI}|{_U}yor{_KISI}|y?{_A}l{_U}m|y?{_A}y{_U}m|m{_A}z{_KISI})$")


_FIIL_EKI = re.compile(rf"(?:m{_U}ş{_KISI}|y?{_U}[pb]|{_U}yor{_KISI}|[dt]{_U}(?:m|n|k|n{_U}z|l{_A}r)?|m{_A}z{_KISI})$")


_FIIL_DEGIL = set("damak yamak elmek yokmak umumak çimek ekmek çalarmak gedmek".split())  # -mak ile biten ad ya da bu biçimlerin aslı olmayan mastar


def fiil_adaylari(n):
    """Fiile özgü ekle biten biçimin olası (mastar, ad kökü) çiftleri, uzun kökten kısaya: budanmış → budanmak. Ad kökü yalnız
    -dı/-tı ünlüden sonra geldiğinde doludur ve sözlükte varsa biçim ada aittir: kanadın → kanat, taradım → taramak."""
    for i in range(len(n) - 1, 1, -1):
        unlu = [h for h in n[:i] if h in "aeıioöuü"]
        if unlu and _FIIL_EKI.match(n, i):
            mastar = n[:i] + ("mak" if unlu[-1] in "aıou" else "mek")
            if mastar not in _FIIL_DEGIL:
                yield mastar, n[:i + 1] if n[i] in "dt" and (n[i - 1] in "aeıioöuürln") else None


def fiil_koku(n):
    """Yalnız fiillere gelen bir ekle bitiyorsa (mastarı, kesin mi): uyandı → uyanmak, tutup → tutmak, ağlarım → ağlamak.
    Kesin değilse (insan, eser, koşma) aynı yazılışlı maddeye öncelik verilir. Yoksa (None, False)."""
    for i in range(len(n) - 1, 1, -1):
        kok = FIIL_KOK.get(n[:i])
        if kok and _EKLI.match(n, i):
            return kok + ("mak" if [h for h in kok if h in "aeıioöuü"][-1] in "aıou" else "mek"), n in _GENIS or bool(_KESIN.match(n, i))
    return None, False
