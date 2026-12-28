"""Bengü — yaygın yazım yanlışları: aranan biçimin bugünkü yazımı.

Önce sözlüğün kendi kaydına bakılır (Vikisözlük "… kavramının yanlış kullanımı", Wiktionary "misspelling of …"); kayıt yoksa aşağıdaki
Bengü listesi kullanılır. Liste yalnız tek doğrusu olan, sık yapılan yanlışları ve eski yazımları (tenbel, çenber) içerir.
"""
import re

from .normal import normal

# alt çizgi: ayrı yazılan söz
_LISTE = """
yanlız=yalnız yalnış=yanlış yanlızca=yalnızca yanlızlık=yalnızlık yalnışlık=yanlışlık herkez=herkes orjinal=orijinal orjinallik=orijinallik
deyil=değil şöför=şoför şöfor=şoför insiyatif=inisiyatif süpriz=sürpriz traş=tıraş espiri=espri ünvan=unvan muhattap=muhatap kiprik=kirpik
makina=makine eşşek=eşek klavuz=kılavuz kurdale=kurdele kirbit=kibrit malesef=maalesef laboratuar=laboratuvar
labaratuvar=laboratuvar labaratuar=laboratuvar acenta=acente aferim=aferin ahpap=ahbap antreman=antrenman asvalt=asfalt bilimum=bilumum
bisküvit=bisküvi çünki=çünkü çukolata=çikolata çukulata=çikolata dinazor=dinozor döküman=doküman egsoz=egzoz eksoz=egzoz egzos=egzoz
entellektüel=entelektüel fasülye=fasulye gardolap=gardırop gardrop=gardırop gaste=gazete hastahane=hastane eczahane=eczane pastahane=pastane
postahane=postane inkilap=inkılap jilatin=jelatin kareoke=karaoke kolleksiyon=koleksiyon matba=matbaa menejer=menajer meyva=meyve
mütahit=müteahhit mütahhit=müteahhit müsade=müsaade müracat=müracaat pantalon=pantolon parelel=paralel patatez=patates peçeta=peçete
penbe=pembe pisikoloji=psikoloji poaca=poğaça profösör=profesör profesor=profesör proğram=program raslantı=rastlantı raslamak=rastlamak
sandöviç=sandviç sezeryan=sezaryen stajer=stajyer şarz=şarj şemşiye=şemsiye şevkat=şefkat tenbel=tembel tenbih=tembih tesbit=tespit
tesbih=tespih teşfik=teşvik vejeteryan=vejetaryen zatüre=zatürre zerafet=zarafet silahşör=silahşor aliminyum=alüminyum anfi=amfi
anektod=anekdot çenber=çember çarşanba=çarşamba perşenbe=perşembe canbaz=cambaz dakka=dakika dersane=dershane eylence=eğlence
izalasyon=izolasyon kavonoz=kavanoz kırathane=kıraathane kominist=komünist kominizm=komünizm komidin=komodin koperatif=kooperatif
kordinasyon=koordinasyon kordinat=koordinat lavobo=lavabo mozayik=mozaik müsvette=müsvedde nufus=nüfus rasgele=rastgele restorant=restoran
seyehat=seyahat teleffuz=telaffuz tişort=tişört tiyetro=tiyatro ayle=aile bağyan=bayan arabeks=arabesk vaadetmek=vadetmek
mahfetmek=mahvetmek hoşçakal=hoşça_kal birşey=bir_şey herşey=her_şey hergün=her_gün heryer=her_yer hiçbirşey=hiçbir_şey filim=film
klüp=kulüp kulup=kulüp kıravat=kravat metod=metot ötenazi=ötanazi şohben=şofben ağustoz=ağustos egsersiz=egzersiz eksersiz=egzersiz
sağnak=sağanak sitres=stres ıstanbul=İstanbul müzükal=müzikal yada=ya_da
"""
LISTE = {normal(y): d.replace("_", " ") for y, d in (x.split("=") for x in _LISTE.split())}
_KAYIT = re.compile(r"^(?:misspelling of (?P<a>[^(“,;:]+?)\s*(?:[(“,;:].*)?$|[\"“]?(?P<b>[^\"”]+?)[\"”]? (?:kavramının|sözcüğünün|kelimesinin) yanlış (?:kullanımı|yazılışı|yazımı))")
_ALMA = {normal(x) for x in "cebelleşmek dışişleri bağazı duçar okaliptüs ıstırar içek debağ taammül".split()}  # kaynağın düzeltmesi yerinde değil


def dogrusu(db, sorgu):
    """Aranan söz yaygın bir yazım yanlışıysa bugünkü yazımı, değilse None."""
    n = normal(sorgu or "")
    if not n or len(n) > 40:
        return None
    aday = LISTE.get(n)
    if not aday and n not in _ALMA:
        anlamlar = db.execute("SELECT a.metin FROM kayit k JOIN anlam a ON a.kayit_id=k.id WHERE k.norm=? AND k.dil='tr' AND k.tur<>'özel ad' LIMIT 12", (n,))
        esler = [_KAYIT.match(r[0] or "") for r in anlamlar]
        if esler and all(esler):  # kendi anlamı da olan söz (mütevazi: paralel) yanlış sayılmaz
            aday = (esler[0]["a"] or esler[0]["b"]).strip()
    if not aday or normal(aday) == n or not db.execute("SELECT 1 FROM kayit WHERE norm=? LIMIT 1", (normal(aday),)).fetchone():
        return None
    return aday
