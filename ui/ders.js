// Bengü — Ders araçları: metinden sözlükçe çıkarma, kelime listesini düzenleme ve paylaşma, yanıt anahtarlı çalışma kâğıdı
// (yazdırma ve Word). Kelime çözümü, soru üretimi ve .docx sunucuda (cekirdek/ders.py) yapılır.
(function () {
  "use strict";
  let B;
  const $ = (s, k = document) => k.querySelector(s);
  const $$ = (s, k = document) => [...k.querySelectorAll(s)];
  const e_ = s => B.kacis(s);
  const BOLUM = { eslestirme: "Eşleştirme", test: "Çoktan seçmeli", bosluk: "Boşluk doldurma (beyitlerle)", yazilis: "Osmanlıca okuma", cumle: "Cümle kurma" };
  const EN_COK = 60;
  const ORNEK = "Beni candan usandırdı cefâdan yâr usanmaz mı\nFelekler yandı âhımdan murâdım şem’i yanmaz mı\n\nKamu bîmârına cânân devâ-yı derd eder ihsân\nNiçin kılmaz bana dermân beni bîmâr sanmaz mı\n\nŞeb-i hicrân yanar cânım döker kan çeşm-i giryânım\nUyarır halkı efgânım kara bahtım uyanmaz mı";
  // Sayfadan çıkıp dönünce çalışma kaybolmasın
  const d = { metin: "", kelimeler: [], baslik: "", bolumler: ["eslestirme", "bosluk"], metin_yaz: true, sozlukce: false, anahtar: true, tohum: 1, liste: "" };

  const listeler = () => B.depo.al("bengu-listeler", {});
  const secili = () => d.kelimeler.filter(k => k.sec);

  async function gonder(yol, govde) {
    const y = await fetch("/api/" + yol, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(govde) });
    if (!y.ok) throw new Error((await y.json().catch(() => ({}))).hata || "Bengü yanıt vermedi.");
    return y;
  }

  function sayfa() {
    B.icerik.innerHTML = `
      <h2 class="bolum-baslik ders-gizle">Ders Araçları</h2>
      <p class="alt-aciklama ders-gizle">Metinden sözlükçe çıkarın, kelime listesi hazırlayıp paylaşın, yanıt anahtarlı çalışma kâğıdı yazdırın.</p>
      <section class="kart suslu ders-alan ders-gizle"><h3>1. Metin ya da kelimeler</h3>
        <textarea id="dsMetin" rows="7" maxlength="6000" placeholder="Şiiri ya da metni yapıştırın. Hazır bir listeniz varsa her satıra bir kelime yazın." aria-label="Ders metni ya da kelime listesi">${e_(d.metin)}</textarea>
        <div class="calisma-tuslar"><button type="button" class="tus dolu" id="dsCikar">Metnin sözlükçesini çıkar</button>
          <button type="button" class="tus" id="dsListe" title="Her satırdaki kelimenin anlamını sözlükten getirir">Kelime listesi olarak al</button>
          <button type="button" class="tus" id="dsDefter">Defterimden al</button>
          <label class="tus">Liste dosyası aç<input type="file" id="dsDosya" accept=".json,application/json" hidden></label>
          <button type="button" class="tus" id="dsOrnek">Örnek metin</button></div>
        <div id="dsKayitli"></div></section>
      <section class="kart ders-alan ders-gizle" id="dsKelimeler" aria-live="polite" hidden></section>
      <section class="kart ders-alan ders-gizle" id="dsKagit" hidden></section>
      <section class="kagit" id="dsOnizleme" aria-label="Çalışma kâğıdı"></section>`;
    $("#dsMetin").addEventListener("input", o => { d.metin = o.target.value; });
    $("#dsCikar").onclick = o => mesgul(o.target, cikar);
    $("#dsListe").onclick = o => mesgul(o.target, () => adlardan($("#dsMetin").value.split(/\n|[;,]/), true));
    $("#dsDefter").onclick = o => mesgul(o.target, () => adlardan(B.defter().slice(-EN_COK)));
    $("#dsOrnek").onclick = () => { $("#dsMetin").value = d.metin = ORNEK; d.baslik = "Fuzûlî, Gazel"; $("#dsCikar").click(); };
    $("#dsDosya").onchange = o => dosyaAc(o.target.files[0]);
    kayitliCiz();
    if (d.kelimeler.length) kelimeCiz();
    return Promise.resolve();
  }

  async function mesgul(tus, is) {
    tus.disabled = true;
    try { await is(); } catch (e) { B.bildir("Olmadı: " + e.message); } finally { tus.disabled = false; }
  }

  // ---------- Kelimeler ----------
  async function cikar() {
    if (!d.metin.trim()) return B.bildir("Önce bir metin yapıştırın.");
    const r = await (await gonder("sozlukce", { metin: d.metin })).json();
    d.kelimeler = r.kelimeler;
    d.liste = "";
    d.metin_yaz = true;
    if (!r.kelimeler.length) return B.bildir("Bu metinde sözlükte bulunan kelime yok.");
    kelimeCiz(r);
    $("#dsKelimeler").scrollIntoView({ behavior: "smooth" });
  }

  async function adlardan(l, metinden = false) {
    const adlar = [...new Set(l.map(x => x.trim()).filter(Boolean))].slice(0, EN_COK);
    if (!adlar.length) return B.bildir(metinden ? "Önce her satıra bir kelime yazın." : "Defteriniz boş.");
    if (metinden && adlar.some(a => a.length > 80)) return B.bildir("Bu bir metne benziyor; “Metnin sözlükçesini çıkar” düğmesini kullanın.");
    const r = await B.api("ozet", { b: adlar.join("|") });
    // Sözlükte olmayan kelime de listeye girer; anlamını öğretmen yazar
    d.kelimeler = r.map(o => ({ baslik: o.baslik, anlam: o.yok || o.ingilizce ? "" : o.anlam || "", diger: [], osmanli: o.osmanli || "", sec: true }));
    d.liste = "";
    d.metin_yaz = false;
    if (metinden) { d.metin = ""; $("#dsMetin").value = ""; }
    kelimeCiz();
    $("#dsKelimeler").scrollIntoView({ behavior: "smooth" });
  }

  function kelimeCiz(r) {
    const kutu = $("#dsKelimeler");
    kutu.hidden = false;
    kutu.innerHTML = `<h3>2. Kelimeler <small id="dsSayi"></small></h3>
      <p class="yontem-notu">İşaretli kelimeler sözlükçeye ve kâğıda girer; anlamları düzeltebilirsiniz. Bugünkü dilde az kullanılanlar kendiliğinden işaretlenir: bu bir öneridir, metne göre denetleyin.</p>
      ${r?.kirpildi ? `<p class="kunye-uyari">Metin uzun olduğu için yalnız baştaki bölümü çözümlendi. Kalanı ayrıca yapıştırın.</p>` : ""}
      <div class="calisma-tuslar ds-sol"><button type="button" class="tus kucuk" data-hepsi="1">Hepsini işaretle</button><button type="button" class="tus kucuk" data-hepsi="">İşaretleri kaldır</button></div>
      <div class="ds-kelimeler">${d.kelimeler.map((k, i) => `<div class="ds-kelime ${k.sec ? "" : "kapali"}" data-i="${i}">
        <input type="checkbox" ${k.sec ? "checked" : ""} aria-label="${e_(k.baslik)} listeye girsin">
        <a href="${B.bag(k.baslik)}">${e_(k.baslik)}</a><span class="arap">${e_(k.osmanli || "")}</span>
        <input type="text" value="${e_(k.anlam)}" maxlength="300" placeholder="Anlamını yazın…" aria-label="${e_(k.baslik)} için anlam" ${k.diger?.length ? `list="ds-l${i}"` : ""}>
        ${k.diger?.length ? `<datalist id="ds-l${i}">${k.diger.map(x => `<option value="${e_(x)}">`).join("")}</datalist><button type="button" class="tus kucuk" data-sonraki title="Sözlükteki sonraki anlamı koy">Başka anlam</button>` : "<span></span>"}</div>`).join("")}</div>
      ${r?.bulunamayan?.length ? `<p class="yontem-notu">Sözlükte bulunamayanlar: ${r.bulunamayan.map(e_).join(", ")}</p>` : ""}
      <form class="ds-ekle"><input type="text" maxlength="80" placeholder="Kelime ekle…" aria-label="Eklenecek kelime"><button class="tus kucuk">Ekle</button></form>
      <div class="calisma-tuslar"><button type="button" class="tus" id="dsKaydet">Listeyi kaydet</button>
        <button type="button" class="tus" id="dsPaylas" title="Başka bir Bengü'de açılabilen dosya">Paylaşmak için indir</button>
        <button type="button" class="tus" id="dsCsv">Tablo indir (CSV)</button>
        <button type="button" class="tus" id="dsDeftere">Deftere ekle</button></div>`;
    $$("[data-hepsi]", kutu).forEach(b => { b.onclick = () => { d.kelimeler.forEach(k => { k.sec = !!b.dataset.hepsi; }); kelimeCiz(r); }; });
    $(".ds-kelimeler", kutu).addEventListener("input", o => {
      const satir = o.target.closest("[data-i]"), k = d.kelimeler[satir.dataset.i];
      if (o.target.type === "checkbox") { k.sec = o.target.checked; satir.classList.toggle("kapali", !k.sec); say(); }
      else k.anlam = o.target.value;
    });
    $(".ds-kelimeler", kutu).addEventListener("click", o => {
      if (!("sonraki" in o.target.dataset)) return;
      const satir = o.target.closest("[data-i]"), k = d.kelimeler[satir.dataset.i];
      k.diger.push(k.anlam);
      k.anlam = $("input[type=text]", satir).value = k.diger.shift();
    });
    $(".ds-ekle", kutu).addEventListener("submit", async o => {
      o.preventDefault();
      const b = $("input", o.target).value.trim();
      if (!b) return;
      const [x] = await B.api("ozet", { b }).catch(() => []);
      d.kelimeler.push({ baslik: b, anlam: x && !x.yok && !x.ingilizce ? x.anlam || "" : "", diger: [], osmanli: x?.osmanli || "", sec: true });
      kelimeCiz(r);
      $(".ds-ekle input").focus();
    });
    $("#dsKaydet").onclick = kaydet;
    $("#dsPaylas").onclick = paylas;
    $("#dsDeftere").onclick = () => { secili().forEach(k => B.defterEkle(k.baslik)); B.bildir(`${secili().length} kelime defterinize eklendi.`); };
    $("#dsCsv").onclick = () => B.indir(dosyaAdi("csv"), B.csv([["Kelime", "Osmanlıca", "Anlam"], ...secili().map(k => [k.baslik, k.osmanli || "", k.anlam])]), "text/csv;charset=utf-8");
    say();
    kagitCiz();
  }
  function say() {
    const n = secili().length;
    $("#dsSayi").textContent = `${n} / ${d.kelimeler.length} işaretli${n > EN_COK ? ` (kâğıda ilk ${EN_COK} kelime girer)` : ""}`;
  }
  const dosyaAdi = uzanti => `bengu-${B.sade(d.liste || d.baslik || "kelime listesi").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 50) || "liste"}.${uzanti}`;
  const sadeKelime = k => ({ baslik: k.baslik, anlam: k.anlam, osmanli: k.osmanli || "" });

  // ---------- Kayıtlı listeler ----------
  function kaydet() {
    if (!secili().length) return B.bildir("Önce kelime işaretleyin.");
    pencere("Listeyi kaydet", `<label class="kunye-kaynak">Listenin adı<input type="text" name="ad" maxlength="80" required value="${e_(d.liste || d.baslik || "")}"></label>
      <p class="yontem-notu">Aynı adla kayıtlı bir liste varsa yenisi onun yerine geçer.</p>`, "Kaydet", ad => {
      B.depo.koy("bengu-listeler", { ...listeler(), [ad]: { kelimeler: secili().map(sadeKelime) } });
      d.liste = ad;
      kayitliCiz();
      B.bildir(`“${ad}” kaydedildi.`);
    });
  }
  function paylas() {
    if (!secili().length) return B.bildir("Önce kelime işaretleyin.");
    B.indir(dosyaAdi("json"), JSON.stringify({ uygulama: "bengu", tur: "liste", ad: d.liste || d.baslik || "Kelime listesi", kelimeler: secili().map(sadeKelime) }, null, 1), "application/json");
  }
  function pencere(baslik, govde, onay, is) {
    const p = document.createElement("dialog");
    p.className = "kart-pencere ds-pencere";
    p.innerHTML = `<form method="dialog"><div class="kart-ust"><h3>${baslik}</h3></div>${govde}
      <div class="calisma-tuslar"><button type="submit" class="tus dolu" value="tamam">${onay}</button><button type="submit" class="tus" value="" formnovalidate>Vazgeç</button></div></form>`;
    p.addEventListener("close", () => {
      const ad = $("[name=ad]", p)?.value.trim();
      if (p.returnValue === "tamam") is(ad);
      p.remove();
    });
    document.body.append(p);
    p.showModal();
  }
  function kayitliCiz() {
    const l = Object.entries(listeler());
    $("#dsKayitli").innerHTML = !l.length ? "" : `<h4>Kayıtlı listelerim</h4><ul class="kesif-liste ds-listeler">${l.map(([ad, x]) => `<li data-ad="${e_(ad)}"><b>${e_(ad)}</b>
      <span>${B.sayi(x.kelimeler.length)} kelime</span><span class="ds-tuslar"><button type="button" class="tus kucuk" data-is="ac">Aç</button>
      <a class="tus kucuk" href="#/alistirma/liste/${encodeURIComponent(ad)}">Alıştırma</a><button type="button" class="tus kucuk" data-is="sil">Sil</button></span></li>`).join("")}</ul>`;
    $$("#dsKayitli [data-is]").forEach(b => {
      b.onclick = () => {
        const ad = b.closest("li").dataset.ad;
        if (b.dataset.is === "ac") return listeAc(ad, listeler()[ad].kelimeler);
        pencere("Liste silinsin mi?", `<p>“${e_(ad)}” listesi silinecek.</p>`, "Sil", () => {
          const kalan = listeler();
          delete kalan[ad];
          B.depo.koy("bengu-listeler", kalan);
          kayitliCiz();
        });
      };
    });
  }
  function listeAc(ad, kelimeler) {
    d.kelimeler = kelimeler.map(k => ({ ...sadeKelime(k), diger: [], sec: true }));
    d.liste = ad;
    d.baslik = ad;
    d.metin_yaz = false;
    kelimeCiz();
    $("#dsKelimeler").scrollIntoView({ behavior: "smooth" });
  }
  async function dosyaAc(dosya) {
    if (!dosya) return;
    try {
      if (dosya.size > 1_000_000) throw new Error();
      const v = JSON.parse(await dosya.text());
      const l = (v.tur === "liste" && Array.isArray(v.kelimeler) ? v.kelimeler : []).filter(k => typeof k?.baslik === "string" && k.baslik.trim())
        .slice(0, 300).map(k => ({ baslik: k.baslik.trim().slice(0, 80), anlam: String(k.anlam || "").slice(0, 300), osmanli: String(k.osmanli || "").slice(0, 80) }));
      if (!l.length) throw new Error();
      const ad = String(v.ad || dosya.name.replace(/\.json$/i, "")).slice(0, 80);
      listeAc(ad, l);
      B.bildir(`“${ad}” açıldı: ${l.length} kelime. Saklamak için “Listeyi kaydet”e basın.`);
    } catch { B.bildir("Bu dosya Bengü kelime listesi değil."); }
    $("#dsDosya").value = "";
  }

  // ---------- Çalışma kâğıdı ----------
  const kutucuk = (ad, etiket) => `<label><input type="checkbox" data-secenek="${ad}" ${d[ad] ? "checked" : ""}> ${etiket}</label>`;
  function kagitCiz() {
    const kutu = $("#dsKagit");
    kutu.hidden = false;
    kutu.innerHTML = `<h3>3. Çalışma kâğıdı</h3>
      <label class="kunye-kaynak">Başlık<input type="text" id="dsBaslik" maxlength="120" value="${e_(d.baslik)}" placeholder="Çalışma Kâğıdı"></label>
      <div class="ds-secenekler" role="group" aria-label="Bölümler">${Object.entries(BOLUM).map(([k, ad]) => `<label><input type="checkbox" data-bolum="${k}" ${d.bolumler.includes(k) ? "checked" : ""}> ${ad}</label>`).join("")}</div>
      <div class="ds-secenekler" role="group" aria-label="Kâğıda eklenecekler">${d.metin.trim() ? kutucuk("metin_yaz", "Metni kâğıdın başına yaz") : ""}${kutucuk("sozlukce", "Sözlükçeyi yaz")}${kutucuk("anahtar", "Yanıt anahtarı (ayrı sayfada)")}</div>
      <div class="calisma-tuslar"><button type="button" class="tus dolu" id="dsHazirla">Kâğıdı hazırla</button>
        <button type="button" class="tus" id="dsWord">Word olarak indir</button>
        <button type="button" class="tus" id="dsYazdir" hidden>Yazdır</button>
        <button type="button" class="tus" id="dsKaristir" hidden title="Soruların sırası, seçenekler ve dizeler değişir">Başka sorular</button></div>`;
    $("#dsBaslik").oninput = o => { d.baslik = o.target.value; };
    $$("[data-bolum]", kutu).forEach(k => { k.onchange = () => { d.bolumler = $$("[data-bolum]:checked", kutu).map(x => x.dataset.bolum); }; });
    $$("[data-secenek]", kutu).forEach(k => { k.onchange = () => { d[k.dataset.secenek] = k.checked; }; });
    $("#dsHazirla").onclick = o => mesgul(o.target, hazirla);
    $("#dsKaristir").onclick = o => { d.tohum += 1; mesgul(o.target, hazirla); };
    $("#dsYazdir").onclick = () => window.print();
    $("#dsWord").onclick = o => mesgul(o.target, async () => {
      if (!uygun()) return;
      B.indir(dosyaAdi("docx"), await (await gonder("kagit_docx", istek())).blob(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document");
    });
  }
  const istek = () => ({ baslik: d.baslik, kelimeler: secili().map(k => ({ ...sadeKelime(k), yazilan: k.yazilan || "" })), bolumler: d.bolumler, metin: d.metin,
    metin_yaz: d.metin_yaz && !!d.metin.trim(), sozlukce: d.sozlukce, anahtar: d.anahtar, tohum: d.tohum });
  function uygun() {
    if (!secili().length) B.bildir("Önce kelime işaretleyin.");
    else if (!d.bolumler.length && !d.sozlukce) B.bildir("En az bir bölüm ya da sözlükçe seçin.");
    else return true;
    return false;
  }

  async function hazirla() {
    if (!uygun()) return;
    const k = await (await gonder("kagit", istek())).json();
    const no = i => "ABCDEFGH"[i];
    const nokta = n => `<span class="kg-nokta" style="min-width:${n}ch"></span>`;
    const BICIM = {
      eslestirme: b => b.gruplar.map(g => `<table class="kg-esle"><tbody>${g.sol.map((s, i) => `<tr><td>(${nokta(4)}) ${s.no}. <b>${e_(s.kelime)}</b></td><td>${g.sag[i].harf}) ${e_(g.sag[i].anlam)}</td></tr>`).join("")}</tbody></table>`).join(""),
      test: b => `<div class="kg-test">${b.sorular.map(s => `<div class="kg-soru">${s.no}. <b>${e_(s.kelime)}</b><ul>${s.secenekler.map(x => `<li>${x.harf}) ${e_(x.anlam)}</li>`).join("")}</ul></div>`).join("")}</div>`,
      bosluk: b => `<p class="kg-kutu">${b.kutu.map(x => `<b>${e_(x)}</b>`).join(" ")}</p>${b.sorular.map(s => `<div class="kg-soru kg-dize"><span>${s.no}.</span><div>${s.dizeler.map(x => `<div>${e_(x)}</div>`).join("")}${s.kunye ? `<small>${e_(s.kunye)}</small>` : ""}</div></div>`).join("")}`,
      yazilis: b => `<div class="kg-yazilis">${b.sorular.map(s => `<div>${s.no}. <span class="arap">${e_(s.osmanli)}</span> ${nokta(16)}</div>`).join("")}</div>`,
      cumle: b => b.sorular.map(s => `<div class="kg-soru kg-cumle">${s.no}. <b>${e_(s.kelime)}</b><span></span></div>`).join("")
    };
    $("#dsOnizleme").innerHTML = `${k.uyarilar.length ? `<div class="kunye-uyari ders-gizle">${k.uyarilar.map(e_).join("<br>")}</div>` : ""}
      <article class="kg-sayfa"><h1>${e_(k.baslik)}</h1><p class="kg-ad"><span>Adı Soyadı: ${nokta(30)}</span><span>Sınıfı / No: ${nokta(10)}</span><span>Tarih: ${nokta(12)}</span></p>
        ${k.metin ? `<div class="kg-metin">${e_(k.metin)}</div>` : ""}
        ${k.sozlukce.length ? `<h2>Sözlükçe</h2><table class="kg-sozlukce"><tbody>${k.sozlukce.map(x => `<tr><td><b>${e_(x.baslik)}</b></td><td class="arap">${e_(x.osmanli)}</td><td>${e_(x.anlam)}</td></tr>`).join("")}</tbody></table>` : ""}
        ${k.bolumler.map((b, i) => `<section><h2>${no(i)}. ${e_(b.baslik)}</h2><p class="kg-yonerge">${e_(b.yonerge)}</p>${BICIM[b.tur](b)}</section>`).join("")}
        <p class="kg-imza">Bengü: Türkçenin Ebedî Sözlüğü ile hazırlanmıştır.</p></article>
      ${k.anahtar.length ? `<article class="kg-sayfa kg-anahtar"><h1>Yanıt anahtarı: ${e_(k.baslik)}</h1>${k.anahtar.map(a => `<h2>${e_(a.baslik)}</h2><div class="${a.satirlar.length > 1 ? "kg-satirlar" : ""}">${a.satirlar.map(s => `<p>${e_(s)}</p>`).join("")}</div>`).join("")}</article>` : ""}`;
    $("#dsYazdir").hidden = $("#dsKaristir").hidden = false;
    $("#dsOnizleme").scrollIntoView({ behavior: "smooth" });
  }

  window.BenguEk.ekle({ baslat: b => { B = b; }, sayfalar: { ders: sayfa } });
})();
