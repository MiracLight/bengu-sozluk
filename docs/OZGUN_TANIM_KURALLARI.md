# Özgün tanım yazım kuralları

Bengü'nün kendi tanım havuzuna (`veri/derleme/ozgun_tanimlar.json`) yazılan her tanım bu kurallara uyar.
Havuzun amacı, telif koruması altındaki Devellioğlu ve Kanar tanımlarının yerini özgün tanımlarla doldurmaktır.

## Kaynak ayrımı
- Yazan, Devellioğlu'nun ve Kanar'ın tanımlarını **görmez** ve hatırladığı bir cümleyi de yazmaz.
- Yalnız kendisine verilen dayanaklara (Redhouse 1880 ve 1890, Steingass 1892, Youssouf 1890, Vikisözlük, Wiktionary, edebî metin
  satırları) ve genel dil bilgisine dayanır. Dayanaklar taranmış metindir: harf hatası, yanlış eşleşme ve başka kelimenin maddesi
  bulunabilir. Başlıkla ilgisiz dayanak kullanılmaz.
- Anlam, en az bir dayanakla uyuşmalıdır. Uyuşan dayanak yoksa ya da kelimenin ne olduğu kesin değilse tanım **yazılmaz**.

## Tanım
- Kısa, bugünkü Türkçeyle, kendi cümlesiyle. Yabancı dildeki dayanak sözcük sözcük çevrilmez; anlamı söylenir.
- Biçim: küçük harfle başlar, sonunda nokta yoktur. Eş anlamlılar virgülle, ayrı anlamlar ayrı öğe olarak yazılır. En çok 4 anlam,
  her biri en çok 12-15 sözcük. En yaygın anlam başta.
- Ad için ad, sıfat için sıfat, zarf için zarf karşılığı verilir; fiil karşılığı -mak / -me ile yazılır.
- Yalnız Osmanlı Türkçesinde kullanılan anlamlar yazılır; Arapça ya da Farsçada kalmış anlamlar alınmaz.
- Düzeltme işaretli yazılış okunuşu belirler: "âlemî" (dünyalık) ile "âlemi" (âlem + -i) ayrıdır. Aynı yazılıp farklı okunan
  kelimelerin anlamları karıştırılmaz.
- "bkz.", kısaltma, köken bilgisi, örnek cümle ve başlığın kendisi tanıma yazılmaz.

## Güven
- `yüksek`: anlam açık, dayanak uyuşuyor. `orta`: anlam büyük olasılıkla doğru, dayanak zayıf ya da dolaylı.
- `düşük`: dayanak uymuyor, anlam yalnız kökten türetmeye, dişil/çoğul biçime ya da yazım farkına dayanıyor (dayanak: `turetme`).
  Denetlenip güveni yükseltilene kadar `incele` durumunda kalır, yayımlanmaz.
- `yok`: emin değilim; `anlamlar` boş bırakılır. Uydurma tanım, boş tanımdan kötüdür.

## Bir partinin yolu
1. `python araclar/ozgun_havuz.py indir` ve `dizin` (bir kez; veritabanı da kurulmuş olmalı), sonra `sec 200 sira.json`.
2. Yazan yalnız bu dosyayı ve `sira.json`'u okur; `baslik`, `anlamlar`, `dayanak`, `guven` alanlarını yazar. Aynı kelimenin öbür
   yazılışlarını (gülşen, gül-şen) `yazilislar`'a koyar; ayrı kelimeyi (nây ile na'y) koymaz.
3. Denetleyen basılı sözlükle karşılaştırır ama yazana ve havuza o metinden hiçbir şey aktarmaz, yalnız `durum` verir:
   - `tamam`: doğru ve başlıca anlamları var. Lügat maddesi artık veritabanına alınmaz.
   - `eksik`: doğru, ama yaygın bir anlamı yok. Özgün tanım başa geçer, lügatin fazladan söylediği de kalır.
   - `incele`: boş, yanlış ya da kuşkulu; yayımlanmaz, lügat maddesi olduğu gibi kalır.
   Büyük partilerde (2–216) her anlamındaki içerik sözcüklerinin en az yarısı lügatte de geçen tanım betikle geçirildi (örneklemde
   127'de 3'ü yanlıştı), kalanı tek tek okundu. Lügatin ayrı bir anlamı tanımda hiç yoksa madde `eksik` sayıldı. Doğru bulunan
   `düşük` güvenli tanımın güveni `orta` yapıldı.
   Kısa karşılık (bir iki sözcük) lügattekiyle aynı olabilir, bu kusur sayılmaz. 122. partiden sonra, lügatle en az üç sözcüğü aynı ya da
   çok yakın olan tanım havuza alınmadı, baştan yazıldı (217–222. partiler). Kaynak adı verilmemiş tanımın dayanağı `belirsiz`dir; maddede kaynak gösterilmez.
   217–227. partiler, şüpheli ya da yanlış bulunan 1.927 tanımın yeniden yazımıdır: 678'i geçti, 1.249'u geçmedi (havuza alınmadı ya da
   `incele`de kaldı).
4. `ekle yazilan.json <parti no>` ve `benzerlik` (telifli metinle art arda beş ortak sözcük olmamalı), sonra `aktar.py`.

## Yeniden yazılmayan başlıklar
`veri/derleme/acik_tanimli.json` yalnız başlık listesidir: lügatteki anlamları Vikisözlük gibi açık kaynaklarda ya da havuzda zaten
bulunan 11.060 yazılış. Bunlara tanım yazılmaz, lügat maddesi veritabanına alınmaz. Liste lügat anlamları eldeki tanımlarla karşılaştırılarak
çıkarıldı: yaklaşık 7.250 başlık yalnız betikle, kalanı okunarak. Betikle geçenlerden okunan 260 anlamda 3 eksik karşılık bulundu; yani
listede karşılığı tam olmayan başlıklar kalmış olabilir.

228. parti bu iş sırasında Redhouse 1880, Steingass ve Wiktionary'ye dayanılarak yazıldı. Burada yukarıdaki kaynak ayrımı tam
uygulanamadı: karşılaştırmayı yapan yapay zekâ ile tanımı yazan aynıydı, yani basılı sözlüğün metnini görmüştü. Cümleler açık kaynaktan
kuruldu, benzerlik denetiminden geçti.

## Dayanakların sınırı
Dayanaklar taranmış metinden ses benzerliğiyle bulunur, bu yüzden aralarında ilgisiz kelimeler vardır; `sec` çıktısındaki eşleşme kanıt sayılmaz,
okunup elenir. Metinlerde aynı yazılan çekimli biçimler (âlemi: âlem + -i) sayımı şişirir; böyle başlıklar sıranın sonuna bırakılır.
