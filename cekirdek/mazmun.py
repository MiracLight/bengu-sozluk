"""Bengü — eski şiirin kelime dünyası (Bengü derlemesi).

  KARSILIK : bugünkü kelime → eski şiirde aynı anlamda kullanılan kelimeler. Beyit sayfasında "Eski şiirdeki karşılıkları"
             ve anlamca arama bunu kullanır; listede olmayan kelimede sözlüğün tanımlarından çıkarılan karşılıklara dönülür.
  MAZMUN   : klasik şiirde kalıplaşmış benzetme ve göndermeler. Beytin kelimeleri uyuyorsa açıklaması gösterilir.
             Kural: her küme ("gül/gonca" gibi) beyitte en az bir kelimeyle bulunmalıdır. ~ ile başlayan kelime yalnız Divan ve
             Tekke şiirinde sayılır (dağ: Divan şiirinde yanık yarası, türküde dağ).
"""
import re

from .normal import ascii_

_K = """
sevgili, sevgilim=yâr,cânân,dilber,nigâr,dildâr,mâşuk,habîb,dost,şûh,mahbûb
aşk, sevda, sevgi=ışk,sevdâ,muhabbet,mihr,meyl,garâm
âşık, seven=âşık,üftâde,şeydâ,bülbül,pervâne
ayrılık, hasret, özlem=firâk,hicrân,firkat,hicr,cüdâ,hasret,iştiyâk
kavuşma, buluşma=vuslat,vasl,visâl,mülâkat
şarap, içki=mey,bâde,şarâb,sahbâ,dolu,mül
kadeh=câm,sâgar,piyâle,peymâne,kadeh
meyhane=meykede,meyhâne,harâbât,humhâne
göz=çeşm,dîde
gözyaşı=eşk,sirişk,giryân,yaş
bakış=nigâh,nazar,gamze
kirpik=müjgân,müje
kaş=ebrû,kaş
saç=zülf,gîsû,kâkül,perçem,mûy,turre
yüz, yanak=ruh,ruhsâr,rûy,cemâl,didâr,ârız,izâr,vech,yanağ
dudak=leb,la'l
ağız=dehân,dehen,fem,ağz
boy=kad,kâmet,bâlâ,boy
gönül, kalp, yürek=dil,gönül,kalb,hâtır,derûn,fuâd
göğüs, bağır=sîne,bağr
ciğer=ciğer,bağır
el=dest,yed,el
ayak=pây,pâ,kadem
baş=ser,re's
kan=hûn,dem
can, ruh=cân,rûh,revân
güzel=hûb,zîbâ,hasen,dilber,cemîl,ra'nâ,güzel
güzellik=hüsn,cemâl,letâfet,ân,behcet
gece=şeb,leyl,şâm
gündüz, gün=rûz,nehâr,gün
sabah=seher,subh,şafak,bâmdâd
güneş=mihr,hurşîd,âfitâb,şems,gün
ay=mâh,meh,kamer,bedr,hilâl
yıldız=kevkeb,ahter,necm,sitâre,encüm
gök, gökyüzü=felek,âsumân,semâ,çarh,gerdûn,sipihr
dünya, evren=âlem,cihân,dehr,kevn,dünyâ,gerdûn
yer, toprak=zemîn,hâk,türâb,arz
su=âb,mâ'
deniz=deryâ,bahr,ummân,yem
yağmur=bârân,nîsân,rahmet
rüzgâr, rüzgar, yel=sabâ,bâd,nesîm,yel
ateş=âteş,nâr,od,âzer
duman=dûd
bulut=ebr,sehâb
bahar, ilkbahar=bahâr,nevbahâr,rebî'
sonbahar, güz=hazân,güz
bahçe, gül bahçesi=bâğ,gülşen,gülistân,gülzâr,bostân,ravza,çemen
gül=gül,verd,gonca
bülbül=andelîb,hezâr
ağaç, dal=şecer,dıraht,şâh
selvi, servi=serv,selvi
çimen=çemen,sebze
yol=râh,reh,tarîk,yol
yolcu=müsâfir,rehrev,yolcu
ev=hâne,beyt,dâr
kapı=der,bâb,dergâh,âsitân
sultan, padişah, hükümdar=şâh,şeh,hân,hünkâr,sultân,pâdişâh,hüsrev,dâver
kul, köle=bende,abd,kul,gulâm
asker, ordu=leşker,sipâh,cünd,asker
savaş=ceng,gazâ,rezm,harb,cidâl
kılıç=tîğ,seyf,şemşîr,kılınc
ok=tîr,hadeng,nâvek,ok
yay=kemân,yay
yiğit, kahraman=merd,dilîr,şecî',er,koçak
düşman=adû,a'dâ,hasm,düşmen
rakip=ağyâr,rakîb,rakib,gayr
Tanrı, Allah=Hak,Hudâ,Yezdân,Mevlâ,Çalab,Rab,İlâh,Hâlık,Yaradan
peygamber=resûl,nebî,Ahmed,Mustafâ,Muhammed
melek=melek,ferişte,hûrî
cennet=cennet,firdevs,behişt,cinân,uçmak
cehennem=dûzah,cehennem,nâr,tamu
ölüm=ecel,mevt,merg,ölüm,fenâ
mezar=kabr,mezâr,makber,türbe,sin
ömür, hayat=ömr,hayât,zindegî
zaman=zamân,dem,devr,eyyâm,rûzgâr,vakt
gençlik=şebâb,civân,yiğitlik
yaşlılık, ihtiyar=pîr,pîrî,kocalık,koca
hasta=bîmâr,hasta,alîl,sayru
hekim, doktor=tabîb,hekîm
ilaç, çare=devâ,dermân,çâre,şifâ,ilâc
yara=zahm,yâre,ceriha,yara
dert, keder, üzüntü, hüzün, acı=gam,derd,elem,hüzn,mihnet,gussa,keder,kasâvet
sevinç, mutluluk, neşe=şâd,sürûr,neş'e,tarab,handân,safâ
ağlamak, ağlama=giryân,girye,feryâd,zâr,figân,nâle
gülmek=handân,hande,tebessüm
feryat, çığlık, inilti=figân,feryâd,nâle,âh,efgân,zâr
sabır=sabr,tahammül,şekîb
umut, ümit=ümîd,ümmîd,recâ
korku=bîm,havf,haşyet
utanç=hicâb,âr,hayâ,şerm
zulüm, eziyet=cefâ,cevr,sitem,zulm
vefa, sadakat=vefâ,sıdk,sadâkat
cömertlik, iyilik=kerem,ihsân,lutf,cûd,sehâ,atâ
akıl=akl,hıred,ukûl,hûş
deli, çılgın=mecnûn,dîvâne,şeydâ,deli
bilgi, ilim=ilm,irfân,ma'rifet
bilge, bilgin=ârif,âlim,dânâ
söz, şiir=sühan,söz,kelâm,güftâr,şi'r,eş'âr
kalem=hâme,kilk,kalem
kitap, mektup=nâme,kitâb,mektûb,dîvân
sır=râz,sır,esrâr
haber=haber,peyâm
rüya, uyku=hâb,rü'yâ,düş
hayal=hayâl,hülyâ
ayna=âyîne,mir'ât,gözgü
mum=şem',çerâğ,mûm
altın=zer,altun,sîm ü zer
gümüş=sîm,gümiş
inci=dür,güher,inci,lü'lü',sadef
mücevher=gevher,güher,cevher,la'l,yâkût
zengin=ganî,bây,tüvânger
yoksul, fakir=gedâ,fakîr,miskîn,yohsul,dervîş
ikiyüzlülük, riya=riyâ,mürâî,zerk,sâlûs
şeyh, mürşit=pîr,mürşid,şeyh,şeyhî
derviş=dervîş,abdâl,sûfî,kalender
sarhoş=mest,mestâne,sermest,esrük,sekrân
kırmızı=al,surh,la'l,kızıl,gülgûn
siyah, kara=siyâh,siyeh,kara
beyaz, ak=sefîd,beyâz,ağ
yeşil=sebz,yeşil,hadrâ
taze, yeni=ter,tâze,nev
eski=köhne,kadîm,kühen
yüksek, yüce=âlî,bülend,ulu,a'lâ
sonsuz, sonsuzluk=ebed,bâkî,câvidân,lâyezâl
geçici=fânî,fâni,zevâl,fenâ
vatan, yurt, memleket=vatan,diyâr,yurd,mülk,il
gurbet=gurbet,garîb
anne=mâder,ana
baba=peder,ata
kardeş=birâder,kardaş
çocuk, bebek=tıfl,evlâd,bala
bayram=ıyd,bayram
düğün=sûr,toy,düğün
konuşmak=güftâr,tekellüm
dağ=kûh,cebel,dağ
çöl=sahrâ,beyâbân,deşt,bâdiye
yılan=mâr,ejder
at=esb,semend,rahş,at
aslan=şîr,arslan,haydar,gazanfer
kuş=mürg,tayr,murg
kader, yazgı, talih, baht=baht,tâli',kader,takdîr,kazâ
günah=günâh,cürm,isyân,hatâ
af, bağışlama=afv,mağfiret,gufrân
dua=duâ,niyâz,münâcât
"""
KARSILIK = {}
for _s in _K.strip().splitlines():
    _g, _e = _s.split("=")
    for _x in _g.split(","):
        KARSILIK.setdefault(ascii_(_x.strip()), []).extend(e.strip() for e in _e.split(","))

_LIK = re.compile(r"l[iu][kgğ]")


def karsilik(kelime, ekli_mi):
    """Çekimli olabilecek bugünkü kelimenin eski karşılıkları: saçı → zülf, gîsû …; geçiciliği → fânî …"""
    a = ascii_(kelime)
    uyan = [k for k in KARSILIK if " " not in k and a.startswith(k) and (a == k or len(k) >= 2 and (ekli_mi(a, k) or _LIK.match(a[len(k):])))]
    return KARSILIK[max(uyan, key=len)] if uyan else []


# ad | kümeler (boşlukla ayrılır; küme içindeki seçenekler /) | açıklama. İkili ilişkiler tek kelimelilerden önce gelir.
_M = """
Gül ile bülbül|gul/verd/gonca/goncayi bulbul/andelib/hezar|Bülbül âşığı, gül sevgiliyi simgeler. Gülün dikeni ve ilgisizliği sevgilinin nazıdır; bülbülün ötüşü âşığın feryadıdır.
Mum ile pervane|sem/mum/cerag pervane|Pervane mumun ışığına koşup yanan kelebektir. Kendini sevgili uğruna yok eden âşığı, tasavvufta Tanrı'nın varlığında eriyen dervişi simgeler.
Leylâ ile Mecnun|leyla/leyli mecnun/kays|Leylâ'nın aşkıyla aklını yitirip çöle düşen Mecnun, gerçek âşığın örneğidir. Tasavvufta beşerî aşktan ilahî aşka geçişi anlatır.
Ferhat ile Şirin|sirin ferhad/ferhat/kuhken/husrev|Ferhat, Şirin'e kavuşmak için Bîsütun dağını deler. Aşk uğrunda çekilen emeği ve sonuçsuz kalan fedakârlığı anlatır.
Yusuf ile Züleyha|yusuf zuleyha/zeliha/zuleyhayi|Hz. Yusuf güzelliğin, Züleyha tutkulu aşkın simgesidir. Kıssa Kur'an'daki Yusuf suresine dayanır.
Yusuf ile Yakup|yusuf yakub/yakup|Oğlu Yusuf'tan ayrı düşen Hz. Yakup'un ağlamaktan gözleri görmez olur. Ayrılığın ve sabırla beklemenin örneğidir.
Hz. Yusuf|yusuf kenan/cah/kuyu/kuyuya/zindan/misir/misira/pirehen|Kardeşleri Hz. Yusuf'u kuyuya atar; köle olarak satıldığı Mısır'da önce zindana düşer, sonra yönetici olur. Güzelliğin ve sıkıntıdan sonra gelen yüceliğin simgesidir.
Hızır ve ölümsüzlük suyu|hizir/hizr/hizra hayat/hayvan/abihayat/hayati/zulmet/zulumat|Hızır, karanlıklar ülkesinde ölümsüzlük suyunu (âb-ı hayat) bulup içmiştir. Şiirde sevgilinin dudağı ya da mürşidin sözü bu suya benzetilir.
İskender ve ölümsüzlük suyu|iskender/sikender hayat/hayvan/zulmet/zulumat/hizir/hizr|İskender, ölümsüzlük suyunu aramış ama bulamamıştır. Dünya gücünün ölüme çare olmadığını anlatır.
İskender'in aynası|iskender/sikender ayine/mirat/ayna|İskender'in, düşman gemilerini uzaktan gösteren bir aynası olduğu anlatılır. Şiirde kadeh ya da gönül bu aynaya benzetilir.
Cem'in kadehi|cem/cemsid cam/kadeh/sagar/mey/bade/piyale|İran'ın efsanevi hükümdarı Cemşid'in, bakınca dünyayı gösteren bir kadehi olduğuna ve şarabı onun bulduğuna inanılır. Neşeyi, geçici saltanatı ya da ârifin gönlünü simgeler.
Mansur ve "Enelhak"|mansur dar/dara/enel/enelhak/hak/hakk/ber|Hallâc-ı Mansur "Enelhak" (Ben Hakk'ım) dediği için idam edilmiştir. İlahî aşkın sırrını açığa vuranı ve bu uğurda can vereni simgeler.
Musa ve Tur Dağı|musa tur/tecelli/kelim/asa/sina/sinâ|Hz. Musa, Tur Dağı'nda Tanrı'nın tecellisi karşısında kendinden geçmiştir. Şiirde sevgilinin yüzünü görmenin etkisi buna benzetilir.
Hz. İsa'nın nefesi|isa/mesih/mesiha dem/nefes/enfas/leb/olu/can/ihya|Hz. İsa'nın nefesiyle ölüleri dirilttiğine inanılır. Sevgilinin dudağı ve sözü, can verdiği için onun nefesine benzetilir.
Hz. Süleyman ve karınca|suleyman mur/karinca/karincaya|Hz. Süleyman bütün canlılara hükmeder, karınca ona çekirge budu sunar. Büyük ile küçüğü, gücün geçiciliğini ve alçak gönüllülüğü anlatır.
Hz. Süleyman ve mührü|suleyman hatem/muhr/muhur/taht|Hz. Süleyman rüzgâra ve cinlere yüzüğündeki mühürle hükmeder. Eşsiz saltanatı ve onun bile kalıcı olmadığını anlatır.
Hz. Nuh ve tufan|nuh tufan/gemi/kesti/omr/omur|Tufan, âşığın gözyaşının ya da belanın büyüklüğünü; Nuh'un gemisi kurtuluşu, ömrü ise uzun yaşamayı anlatır.
Hz. İbrahim ve ateş|ibrahim/~halil/halilullah nar/ates/od/gulistan/gulzar/nemrud|Nemrut'un Hz. İbrahim'i attığı ateş gül bahçesine dönmüştür. İnanan ya da seven için ateşin yakıcılığını yitirmesini anlatır.
Hz. Eyyub'un sabrı|eyyub/eyub/eyyubun sabr/sabir/derd/dert/bela|Hz. Eyyub ağır hastalığına sabretmesiyle anılır. Dert karşısında dayanmanın örneğidir.
Zülfikar|zulfikar/zulfekar|Hz. Ali'nin çatal ağızlı kılıcıdır. Yiğitliği ve adaleti simgeler; sevgilinin iki kaşı da ona benzetilir.
Düldül|duldul|Hz. Ali'nin bindiği, Hz. Muhammed'in armağanı olan katırın adıdır. Hızı ve yiğitliği anlatır.
Kerbelâ|kerbela/kerbelada|Hz. Hüseyin'in 680'de susuz bırakılarak şehit edildiği yerdir. Yası, susuzluğu ve haksızlığı anlatır.
Elest meclisi|elest/kalu/bela ezel/kalu/bezm/bezmi|"Elestü bi-Rabbiküm" (Ben sizin Rabbiniz değil miyim?) sorusuna ruhların "belâ" (evet) dediği ezel meclisidir. Aşkın dünyadan önce başladığını anlatır.
Kâbe kavseyn|kabe/kab kavseyn|"İki yay aralığı" demektir. Miraçta Hz. Muhammed'in Tanrı'ya yakınlığını anlatır; şiirde sevgilinin iki kaşına da benzetilir.
Levlâke|levlak/levlake|"Levlâke levlâk lemâ halaktü'l-eflâk" (Sen olmasaydın felekleri yaratmazdım) sözüne göndermedir; Hz. Muhammed'i över.
Kaf Dağı ve Anka|anka/simurg/simurga kaf/kafa/kanaat|Anka (Simurg), Kaf Dağı'nda yaşayan, adı var kendi yok bir kuştur. Ulaşılmazlığı, tasavvufta mutlak varlığı ve tek başına yetinmeyi anlatır.
Hüma kuşu|huma|Gölgesi kimin başına düşerse onun padişah olacağına inanılan kuştur. Talihi ve saltanatı simgeler.
Zülüf ve yılan|zulf/zulfun/zulfi/gisu/kakul mar/yilan/ejder/ejderha|Sevgilinin kıvrımlı siyah saçı yılana, yüzü ya da güzelliği onun beklediği hazineye benzetilir.
Zülüf ve tuzak|zulf/zulfun/zulfi/gisu/kakul/perce ~dam/dane/zincir/bend/kemend|Sevgilinin saçı tuzak ya da zincir, yüzündeki ben tuzağa konan tanedir. Âşığın gönül kuşu bu tuzağa yakalanır.
Zülüf ve gece|zulf/zulfun/zulfi/gisu/kakul seb/gece/yelda|Sevgilinin siyah ve uzun saçı geceye, yüzü ise geceyi aydınlatan aya benzetilir.
Kaş ve mihrap|kas/kasin/kaslarin/ebru/ebrun/kasi mihrab/secde/kible|Sevgilinin kavisli kaşı mihraba benzetilir; âşığın ona yönelmesi secdeye durmaktır.
Kaş yay, kirpik ok|kas/kaslar/ebru/kasi/kasin/mujgan/kirpik/gamze keman/yay/ok/tir/hadeng/navek/peykan|Sevgilinin kaşı yaya, kirpiği ve yan bakışı oka benzetilir. Bu oklar âşığın gönlünü yaralar.
Dudak ve lâl taşı|leb/lebi/lebin/dudak la'l/lal/lali/yakut/mercan|Sevgilinin kırmızı dudağı lâl ve yakut taşına benzetilir; değerini ve rengini anlatır.
Diş ve inci|dis/disi/disler/dendan/~leb/dehan/dehen durr/inci/guher/lulu/sadef|Sevgilinin dişleri inciye, ağzı onu saklayan sedefe benzetilir. Şairin güzel sözü de inciye benzetilir.
Boy ve servi|serv/servi/selvi/simsad/tuba boy/boyu/boyun/kad/kamet/kaddi/hiram/salin/revan/naz|Sevgilinin uzun, düzgün boyu ve salınarak yürüyüşü serviye, cennetteki Tûbâ ağacına benzetilir.
Ağız ve hiçlik|dehan/dehen/agiz/agzi/dehani ~adem/zerre/nokta/gonca|Sevgilinin ağzı küçüklüğüyle övülür: bir noktaya, goncaya, hatta yokluğa benzetilir.
Saba rüzgârı ve sevgili|saba/nesim/sabaya zulf/zulfun/ku/kuy/kuyi/haber/bu/yar/selam|Saba, tan vakti esen hafif rüzgârdır. Sevgilinin saçının kokusunu ve haberini âşığa getiren habercidir.
Feleğin zulmü|felek/carh/gerdun/sipihr cefa/cevr/zulm/sitem/devr/donek/gaddar/bivefa/elinden|Felek, kaderi belirlediğine inanılan dönen göktür. Şair, başına gelenlerin ve ayrılığın sorumlusu olarak ona sitem eder.
Rakip (ağyar)|agyar/rakib/rakip|Âşık ile sevgilinin arasına giren kişidir. Klasik şiirde âşığın değişmez düşmanı olarak kötülenir.
Zahit ile rint|zahid/zahida/sufi/vaiz/hoca/molla rind/mey/mescid/meyhane/riya/harabat/bade/ask|Zahit dini yalnız kurallarıyla ve cennet umuduyla yaşayan kişi, rint ise gönül ehlidir. Şair, zahidin gösterişini eleştirir.
Meyhane ve pir|meyhane/meykede/harabat pir/mugan/saki/mey|Tasavvuf şiirinde meyhane tekkeyi, pîr-i mugan mürşidi, şarap ilahî aşkı simgeler. Dünyevi anlamıyla da okunabilir.
Vahdet şarabı|vahdet/ask/hakikat mey/sarab/sarap/bade/cam/dolu/mest|Tasavvufta şarap ilahî aşk, sarhoşluk ise benliğinden geçme hâlidir.
Damla ile deniz|katre/damla derya/bahr/umman/deniz|Damla tek tek varlıkları, deniz mutlak varlığı (vahdeti) simgeler. Damlanın denize karışması Tanrı'da yok olmaktır.
Zerre ile güneş|zerre gunes/hursid/mihr/afitab/sems|Zerre ancak güneş ışığında görünür. Kulun Tanrı, âşığın sevgili karşısındaki yerini anlatır.
Ayna ve gönül|ayine/ayna/mirat/aynasi gonul/dil/kalb/pas/jeng/cila|Gönül, Tanrı'nın güzelliğini yansıtan bir aynadır. Dünya hırsı onu paslandırır, aşk ve zikir parlatır.
Can kuşu|murg/kusu can/ten/kafes/ruh/cani/kuds|Ruh kuşa, beden kafese benzetilir. Kuşun uçması ölümü ve asıl yurda dönüşü anlatır.
Nisan yağmuru ve inci|nisan/baran/katre sadef/inci/durr/guher/lulu|Nisan yağmurunun damlası istiridyenin (sedefin) içine düşerse inci olduğuna inanılır.
Kimya (iksir)|kimya/iksir/kimyayi|Değersiz madeni altına çevirdiğine inanılan maddedir. Mürşidin bakışını ya da aşkın insanı olgunlaştırmasını anlatır.
Hüdhüd|hudhud|Hz. Süleyman ile Belkıs arasında haber götüren kuştur; haberciyi ve yol göstericiyi simgeler.
Kevser|kevser/kevseri|Cennette olduğuna inanılan ırmak ya da havuzdur. Sevgilinin dudağı ve şarap ona benzetilir.
Turna|turna/turnam/turnalar/turnalarim|Halk şiirinde gurbetteki âşığın sılaya ve sevgiliye haber gönderdiği kuştur. Alevî-Bektaşî geleneğinde sesi Hz. Ali'nin sesine benzetilir.
Gurbet|gurbet|Yurdundan ve sevdiklerinden ayrı kalmaktır. Halk şiirinin temel konusudur; tasavvufta ruhun asıl yurdundan uzakta geçirdiği dünya hayatı da gurbet sayılır.
Lâle ve bağrı yanık âşık|lale/laleler ~dag/bagri/yanik/ciger/yara|Lâlenin kırmızısı kanı, içindeki siyah leke âşığın bağrındaki yanık yarasını (dağ) hatırlatır.
Nergis ve göz|nergis goz/cesm/dide/mest/bimar/hasta|Nergis, biçimiyle göze; eğik duruşuyla baygın, mahmur bakışa benzetilir.
Sümbül ve saç|sunbul/sumbul zulf/sac/gisu/kakul/perisan|Sümbül, kıvrımları ve kokusuyla sevgilinin dağınık saçına benzetilir.
"""
MAZMUN = []
for _s in _M.strip().splitlines():
    _ad, _kume, _ac = _s.split("|")
    MAZMUN.append((_ad, [[ascii_(x) for x in k.split("/")] for k in _kume.split()], _ac))
_BENZER = re.compile(r"(?:humayun|saban|isan|turnuva)")  # kökü andıran başka kelimeler: hümâyun, saban, îşân


def bul(jetonlar, ekli_mi, gelenek="", sinir=3):
    """Beytin sade kelimeleri içinde bulunan mazmunlar. Bir kelime tek başına iki kümeyi karşılamaz."""
    eski = gelenek in ("Divan", "Tekke")
    uygun = [(i, j) for i, j in enumerate(jetonlar) if not _BENZER.match(j)]
    out = []
    for ad, kumeler, aciklama in MAZMUN:
        yerler = []
        for kume in kumeler:
            kokler = [k.lstrip("~") for k in kume if eski or k[0] != "~"]
            yerler.append({i for i, j in uygun if any(j == k or len(k) >= 3 and ekli_mi(j, k) for k in kokler)})
            if not yerler[-1]:
                break
        else:
            if len(set().union(*yerler)) >= len(kumeler):
                out.append({"ad": ad, "aciklama": aciklama, "kelimeler": sorted({jetonlar[i] for y in yerler for i in y})})
                if len(out) >= sinir:
                    break
    return out
