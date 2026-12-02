"""Rehber — konusu anlatılan isteklerin sınaması: atasözü / deyim, edebî sanat, yazar, beyit.

Her soru için kabul edilen doğru yanıtlar (sözlükte açıklaması olan atasözü / deyimler) verilmiştir.
Ölçüler: ilk 5'te doğru yanıt (isabet@5), ilk 10'da (isabet@10) ve ortalama ters sıra (MRR).
Kullanım:  python testler/anlam_testi.py [e5-base|e5-small]   (model verilmezse uygulamanın seçtiği)
           python testler/anlam_testi.py --ayrinti                (her sorunun ilk 5 yanıtını da yazar)
           python testler/anlam_testi.py --kor                    (yalnız testler/kor_test.json: Rehber'i görmeden yazılmış sorular)
"""
import sqlite3
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
sys.stdout.reconfigure(encoding="utf-8")

from cekirdek import anlam, rehber  # noqa: E402
from cekirdek.normal import normal  # noqa: E402

SORULAR = [
    ("kararsız bir insanım, uzun ama ilk bakışta anlaşılmayacak bir atasözü istiyorum",
     ["akıllı düşününceye kadar deli oğlunu everir", "iki cami arasında kalmış beynamaz",
      "eşeğin kuyruğunu kalabalıkta kesme; kimi uzun der, kimi kısa"]),
    ("acele eden biri için atasözü", ["acele işe şeytan karışır", "aceleci sinek süte düşer", "acele ile menzil alınmaz",
                                      "acele yürüyen yolda kalır"]),
    ("tembellik ile ilgili atasözleri", ["tembele iş buyur sana akıl öğretsin", "tembele kapını ört demişler, yel eser örter demiş",
                                         "üşenenin oğlu, kızı olmamış", "nasihat isteyen tembele iş bulursun"]),
    ("çabuk sinirlenen birine atasözü", ["öfkeyle kalkan zararla oturur", "öfkede akıl olmaz"]),
    ("yalan söyleyenler hakkında atasözü", ["ardıcın közü olmaz, yalancının sözü olmaz", "yalanın kemiği yok ki boğazına bata",
                                            "yalancı kim? İşittiğini söyleyen"]),
    ("gerçek dostluk üzerine atasözü", ["dost kara günde belli olur", "dost ağlatır, düşman güldürür"]),
    ("parasını boşa harcayan birine atasözü", ["güvenme varlığa, düşersin darlığa", "beş kuruşun varsa beş yere düğümle",
                                                "ışığını akşamdan önce yakan sabaha çırasında yağ bulamaz"]),
    ("iyiliğe kötülükle karşılık veren nankör için atasözü", ["besle kargayı, oysun gözünü",
                                                               "ağaca balta vurmuşlar \"sapı bedenimden\" demiş"]),
    ("az konuşup çok dinlemek hakkında atasözü", ["az söyle, çok dinle", "bir söyle on dinle"]),
    ("komşuluk hakkında atasözü", ["ev alma, komşu al", "yakın dost hayırsız hısımdan yeğdir"]),
    ("sabırlı olmak ile ilgili atasözü", ["sabreden derviş muradına ermiş", "başa gelen çekilir"]),
    ("fırsatı kaçırmamak hakkında atasözü", ["Su akarken testiyi doldurmalı"]),
    ("iyilik yapmak hakkında atasözü", ["iyilik eden iyilik bulur", "ne verirsen elinle, o gelir seninle"]),
    ("miras hakkında kısa bir atasözü", ["ölüm hak, miras helal", "ata dostu oğla mirastır", "babadan mal kalır, kemal kalmaz"]),
    ("yanıla yanıla öğrenmek, deneyim hakkında atasözü", ["adam yanıla yanıla, pehlivan yenile yenile"]),
    ("kibirli insanlara söylenecek atasözü", ["kibirliye kibir göstermek sadakadır"]),
    ("aynı anda iki işi yapmaya çalışan birine atasözü", ["iki karpuz bir koltuğa sığmaz", "bir koltuğa iki karpuz sığmaz"]),
    ("ne yapacağını bilemeyen biri için deyim", ["aklı karışmak", "iki cami arasında kalmış beynamaz"]),
    ("borç para vermek hakkında atasözü", ["ödünç güle güle gelir, ağlaya ağlaya gider"]),
    ("kötü gün için para biriktirmek hakkında atasözü", ["ak akçe kara gün içindir", "beş kuruşun varsa beş yere düğümle"]),
]


# (soru, alan, doğru yanıtlar). alan: sanat → sanat/terim başlığı, yazar → yazar kimliği,
# beyit → ilk satırlarda geçmesi beklenen tema kelimelerinden biri (Osmanlıca eş anlamlılar dahil)
GENEL = [
    ("bir şeyi olduğundan çok büyük ya da küçük gösterme sanatı", "sanat", ["mübalağa"]),
    ("insan dışındaki varlıklara insan özelliği verme sanatı nedir", "sanat", ["teşhis", "intak"]),
    ("zıt kavramları bir arada kullanma sanatı", "sanat", ["tezat"]),
    ("bildiği halde bilmezden gelme sanatı", "sanat", ["tecahül-i arif"]),
    ("bir olayı gerçek sebebi dışında güzel bir sebebe bağlama sanatı", "sanat", ["hüsn-i talil"]),
    ("bilinen bir olaya ya da kişiye gönderme yapma sanatı", "sanat", ["telmih"]),
    ("aynı ünsüzün tekrarıyla ahenk sağlama sanatı", "sanat", ["aliterasyon"]),
    ("dört dizelik divan şiiri nazım biçimi", "sanat", ["rubai", "tuyuğ"]),
    ("gurbeti anlatan halk ozanı", "yazar", ["karacaoglan", "kayikci-kul-mustafa"]),
    ("hicivleriyle tanınan divan şairi", "yazar", ["nefi", "ruhi-bagdadi", "seyhi"]),
    ("mizahi hikâyeler yazan yazar", "yazar", ["aziz-nesin", "rifat-ilgaz", "huseyin-rahmi", "refik-halit", "yusuf-ziya"]),
    ("köy hayatını anlatan romancı", "yazar", ["fakir-baykurt", "yasar-kemal", "yakup-kadri", "nabizade-nazim"]),
    ("tezkire yazan şair biyografi yazarı", "yazar", ["latifi", "sehi", "asik-celebi", "kinalizade-hasan", "lami-celebi", "nev-izade-atayi"]),
    ("seyahat eden ve gezdiği yerleri anlatan yazar", "yazar", ["evliya-celebi", "yirmisekiz-mehmed"]),
    ("sürgüne gönderilmiş şair", "yazar", ["namik-kemal", "keceecizade-izzet-molla", "niyazi-misri", "cem-sultan", "refik-halit"]),
    ("ayrılık acısını anlatan beyitler", "beyit", ["ayrılık", "hicr", "hicran", "firak", "firkat", "cüda", "ayrı"]),
    ("sevgilinin yüzünü aya benzeten beyit", "beyit", ["ay", "mah", "kamer", "bedr", "hilal"]),
    ("ölüm üzerine beyitler", "beyit", ["ölüm", "ecel", "mevt", "ölmek", "öl", "fena"]),
    ("şarabı ve meyhaneyi anlatan beyitler", "beyit", ["şarap", "mey", "bade", "meyhane", "sâki", "saki", "câm", "cam"]),
    # Sohbet havasında, yarım ya da yanlış hatırlanan istekler (parçadan bütüne)
    ("damlaya damlaya bir şey oluyordu ya, neydi o atasözü", "soz", ["damlaya damlaya göl olur"]),
    ("ağaç yaşken bir şey diyorlar ya tam hatırlamıyorum", "soz", ["ağaç yaşken eğilir", "ağaç yaş iken eğilir"]),
    ("ne şiş yansın diye bir söz vardı neydi", "soz", ["ne şiş yansın ne kebap"]),
    ("sakla samanı bir şey diyorlar ya", "soz", ["sakla samanı, gelir zamanı"]),
    ("gülü seven bişey diyordu ya", "soz", ["gülü seven dikenine katlanır"]),
    ("üzüm üzüme bakarak bir şey oluyordu neydi", "soz", ["üzüm üzüme baka baka kararır"]),
    ("iki cami arasında bir şey deyimi vardı neydi", "soz", ["iki cami arasında kalmış beynamaz"]),
    ("hani şu Kürk Mantolu bir kitap vardı kimindi", "yazar", ["sabahattin-ali"]),
    ("sergüzeşt diye bir roman vardı kim yazmıştı", "yazar", ["samipasazade-sezai"]),
    ("fuzili miydi neydi o şair", "yazar", ["fuzuli"]),
    ("müstakrak gibi bir kelime vardı anlamı neydi", "kelime", ["müstağrak"]),
    ("teşbihi belig gibi bir sanat vardı neydi", "sanat", ["teşbih-i beliğ"]),
]


def yanitlar(db, soru, alan="soz"):
    y = rehber.sor(db, soru)
    out = []
    for b in y["bolumler"]:
        v = b["veri"]
        if alan in ("soz", "sanat", "kelime") and b["tip"] == "kelimeler" and isinstance(v, list):
            istenen = {"soz": ("atasözü", "deyim"), "sanat": ("sanat", "terim"), "kelime": ("kelime", "tamlama")}[alan]
            out += [x["baslik"] for x in v if x.get("tur") in istenen]
        elif alan == "yazar" and b["tip"] == "yazarlar":
            out += [x["id"] for x in v]
        elif alan == "tamamla" and b["tip"] == "beyitler":
            out += [" / ".join(d["metin"] for d in x["dizeler"]) for x in v["satirlar"]]
        elif alan == "beyit" and b["tip"] in ("tanik", "tanik_tema", "tanik_anlam", "beyitler"):
            satirlar = v["satirlar"] if isinstance(v, dict) else v
            for x in satirlar:
                out.append(" ".join(d["metin"] for d in x["dizeler"]) if "dizeler" in x else x.get("metin", ""))
    return y, list(dict.fromkeys(out))


def tamamlama_ornekleri(db, n=10):
    """Derlemden belirli (rastgele olmayan) beyitler seçip yarım ve hatalı hatırlanmış parçalar üretir:
    birinci dizeden 2, ikinci dizeden 2 kelime; bir kelimenin şapkası düşer, bir kelimede harf eksik."""
    import re as _re
    out = []
    satirlar = db.execute("""SELECT s.metin_id, s.kita, s.sira, s.metin FROM satir s JOIN metin m ON m.id=s.metin_id
                             WHERE m.gelenek IN ('Divan','Halk','Tekke') AND length(s.metin) > 30 ORDER BY s.id""").fetchall()
    adim = max(1, len(satirlar) // (n * 3))
    from cekirdek import derlem
    for i in range(0, len(satirlar), adim):
        r = satirlar[i]
        ikili = derlem.beyit_satirlari(db, r["metin_id"], r["kita"], r["sira"])
        if len(ikili) != 2:
            continue
        k1 = _re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", ikili[0]["metin"])
        k2 = _re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", ikili[1]["metin"])
        if len(k1) < 4 or len(k2) < 4:
            continue
        parca = [k1[1], k1[2], k2[0], k2[-1]]
        parca = [w.replace("â", "a").replace("î", "i").replace("û", "u") for w in parca]
        uzun = max(range(4), key=lambda j: len(parca[j]))
        w = parca[uzun]
        parca[uzun] = w[:len(w) // 2] + w[len(w) // 2 + 1:] if len(w) >= 6 else w  # bir harf eksik
        soru = f"şey aklımda şöyle bir beyit var ama eksik gibi: {parca[0]} {parca[1]} ... {parca[2]} ... {parca[3]}, kalanını söyle"
        out.append((soru, (ikili[0]["metin"], ikili[1]["metin"])))
        if len(out) >= n:
            break
    return out


def _beyit_uyar(metin, dogru):
    kelimeler = {normal(k) for k in metin.replace("’", " ").replace("'", " ").split()}
    return any(any(k == normal(d) or (len(d) >= 4 and k.startswith(normal(d))) for k in kelimeler) for d in dogru)


def main():
    arg = [a for a in sys.argv[1:] if not a.startswith("--")]
    if arg:
        anlam.sec(arg[0])
    db = sqlite3.connect(KOK / "veri" / "bengu.db", check_same_thread=False)
    db.row_factory = sqlite3.Row
    eksik = [] if "--kor" in sys.argv else [g for _, gs in SORULAR for g in gs
             if not db.execute("SELECT 1 FROM kayit WHERE norm=? AND tur IN ('atasözü','deyim')", (normal(g),)).fetchone()]
    if eksik:
        print("Uyarı — sözlükte bulunmayan doğru yanıtlar:", eksik)
    print(f"Model: {anlam.MODEL_ADI if anlam.hazir() else 'yok (yalnız sözcük araması)'}")
    i5 = i10 = mrr = 0.0
    if "--kor" in sys.argv:
        import json
        tum = [(o["soru"], o["alan"], o["dogru"] if o["alan"] != "tamamla" else tuple(o["dogru"]))
               for o in json.loads((KOK / "testler" / "kor_test.json").read_text(encoding="utf-8"))]
    else:
        tum = [(s_, "soz", d) for s_, d in SORULAR] + GENEL + [(s_, "tamamla", d) for s_, d in tamamlama_ornekleri(db)]
    alan_say = {}
    for soru, alan, dogru in tum:
        y, liste = yanitlar(db, soru, alan)
        dn = {normal(d) for d in dogru}
        if alan == "beyit":
            sira = next((i + 1 for i, b in enumerate(liste) if _beyit_uyar(b, dogru)), None)
        elif alan == "tamamla":
            sira = next((i + 1 for i, b in enumerate(liste) if dogru[0] in b and dogru[1] in b), None)
        else:
            sira = next((i + 1 for i, b in enumerate(liste) if normal(b) in dn), None)
        a = alan_say.setdefault(alan, [0, 0])
        a[0] += bool(sira and sira <= 5)
        a[1] += 1
        i5 += bool(sira and sira <= 5)
        i10 += bool(sira and sira <= 10)
        mrr += 1 / sira if sira else 0
        print(f"{'✓' if sira and sira <= 5 else ('~' if sira else '✗')} {sira or '-':>3}  {soru}  [{y['niyet']}]")
        if "--ayrinti" in sys.argv:
            for b in liste[:5]:
                print("        ·", b)
    n = len(tum)
    print(f"\nisabet@5: {i5 / n:.0%}   isabet@10: {i10 / n:.0%}   MRR: {mrr / n:.2f}   ({n} soru)")
    print("Türlere göre isabet@5: " + ", ".join(f"{k} {v[0]}/{v[1]}" for k, v in alan_say.items()))


if __name__ == "__main__":
    main()
