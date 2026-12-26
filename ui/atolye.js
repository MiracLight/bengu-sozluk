// Bengü — Atölye: şiir çözümleme (vezin, kafiye, redif, nazım biçimi), Osmanlı yazısı (yaz ve oku), ebced ve takvim.
(function () {
  "use strict";
  let B;
  const $ = (s, k = document) => k.querySelector(s);
  const $$ = (s, k = document) => [...k.querySelectorAll(s)];
  const e_ = s => B.kacis(s);
  const SEKMELER = { siir: "Şiir çözümle", yazi: "Osmanlıca yaz ve oku", ebced: "Ebced ve takvim" };
  const taslak = {};  // sekme değişince yazılanlar kaybolmasın

  function sayfa(sekme = "siir", metin = "") {
    if (!SEKMELER[sekme]) sekme = "siir";
    B.icerik.innerHTML = `
      <h2 class="bolum-baslik">Atölye</h2>
      <div class="tur-secici" role="navigation" aria-label="Atölye bölümleri">${Object.entries(SEKMELER).map(([k, ad]) =>
        `<a class="${k === sekme ? "aktif" : ""}" ${k === sekme ? `aria-current="page"` : ""} href="#/atolye/${k}">${ad}</a>`).join("")}</div>
      <div id="atolyeGovde"></div>`;
    ({ siir, yazi, ebced })[sekme](metin);
    return Promise.resolve();
  }
  const hataYaz = (kutu, e) => { kutu.innerHTML = `<p class="bos" style="text-align:center">Bir sorun oluştu: ${e_(e.message)}</p>`; };

  // ---------- Şiir çözümleme ----------
  const SIIRLER = [
    ["Fuzûlî, gazel", "Beni candan usandırdı cefâdan yâr usanmaz mı\nFelekler yandı âhımdan murâdım şem’i yanmaz mı\n\nKamu bîmârına cânân devâ-yı derd eder ihsân\nNiçin kılmaz bana dermân beni bîmâr sanmaz mı\n\nŞeb-i hicrân yanar cânım döker kan çeşm-i giryânım\nUyarır halkı efgânım kara bahtım uyanmaz mı"],
    ["Karacaoğlan, koşma", "İncecikten bir kar yağar\nTozar Elif Elif diye\nDeli gönül abdal olmuş\nGezer Elif Elif diye\n\nElif’in uğru nakışlı\nYavru balaban bakışlı\nYayla çiçeği kokuşlu\nKokar Elif Elif diye"],
    ["Mehmet Âkif, İstiklâl Marşı", "Korkma, sönmez bu şafaklarda yüzen al sancak;\nSönmeden yurdumun üstünde tüten en son ocak.\nO benim milletimin yıldızıdır, parlayacak;\nO benimdir, o benim milletimindir ancak."],
    ["Mâni", "Dağlar dağımdır benim\nGam ortağımdır benim\nSöyletmen çok ağlarım\nYaman çağımdır benim"]
  ];
  const guvenAd = g => g >= 0.8 ? "yüksek" : g >= 0.55 ? "orta" : "düşük";
  const isaret = d => ({ "-": "—", ".": "·", "-.": "— ·" }[d] || d);

  function siir(metin) {
    $("#atolyeGovde").innerHTML = `
      <section class="kart suslu at-giris">
        <p class="alt-aciklama">Dizeleri yazın ya da yapıştırın. Bengü vezni, takti‘i, kafiyeyi, redifi ve nazım biçimini kurallarla bulur.</p>
        <textarea id="siirMetin" rows="7" maxlength="6000" placeholder="Her dizeyi ayrı satıra, bentler arasına boş satır…" aria-label="Çözümlenecek şiir">${e_(metin || taslak.siir || "")}</textarea>
        <div class="calisma-tuslar"><button class="tus dolu" id="siirCoz" type="button">Çözümle</button>
          ${SIIRLER.map(([ad], i) => `<button class="tus" type="button" data-ornek="${i}">${ad}</button>`).join("")}</div>
      </section><div id="siirSonuc" aria-live="polite"></div>`;
    const alan = $("#siirMetin"), coz = () => siirCoz(alan.value).catch(e => hataYaz($("#siirSonuc"), e));
    alan.addEventListener("input", () => { taslak.siir = alan.value; });
    alan.addEventListener("keydown", e => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); coz(); } });
    $("#siirCoz").onclick = coz;
    $$("[data-ornek]").forEach(b => b.onclick = () => { alan.value = taslak.siir = SIIRLER[b.dataset.ornek][1]; coz(); });
    if (alan.value.trim()) coz();
  }

  async function siirCoz(metin) {
    const kutu = $("#siirSonuc");
    if (!metin.trim()) { kutu.innerHTML = `<p class="bos" style="text-align:center">Önce birkaç dize yazın.</p>`; return; }
    const r = await B.api("siir", { q: metin });
    if (!document.contains(kutu)) return;
    if (r.hata) { kutu.innerHTML = `<p class="bos" style="text-align:center">${e_(r.hata)}</p>`; return; }
    const v = r.vezin, aruz = v.tur === "aruz";
    const kafiyeRenk = {};
    [...new Set(r.dizeler.map(d => d.kafiye).filter(k => k && k !== "x"))].forEach((k, i) => { kafiyeRenk[k] = i % 6; });
    const kalip = aruz && v.desen ? v.ad.split(" ").map(t => `<span class="at-tefile"><b>${e_(t)}</b></span>`).join("") : "";
    const kusurAd = { "imâle": "imâle (kısa heceyi uzatma)", zihaf: "zihaf (uzun heceyi kısaltma)", ulama: "ulama (ünsüzü sonraki ünlüye bağlama)", med: "med (bir buçuk hece)" };
    kutu.innerHTML = `
      <div class="izgara at-ozet">
        <article class="kart k-6"><div class="etiket">Ölçü</div>
          <h3>${v.tur === "serbest" ? "Düzenli bir ölçü bulunmadı" : aruz ? "Aruz" : e_(v.ad)}</h3>
          ${aruz ? `<div class="at-kalip">${kalip || e_(v.ad)}</div><p class="sonuc-alt">${v.bahir ? `Bahir: ${e_(v.bahir)} · ` : ""}güven: ${guvenAd(v.guven)}</p>` : ""}
          ${v.tur === "hece" ? `<p class="sonuc-alt">${r.hece.durak ? `Durak: ${e_(r.hece.durak.bolum)} · ` : ""}güven: ${guvenAd(v.guven)}</p>` : ""}
          ${v.tur === "serbest" ? `<p class="sonuc-alt">Dizelerin hece sayıları birbirini tutmuyor, bir aruz kalıbı da yeterince uymuyor.</p>` : ""}
          ${aruz && v.digerleri.length ? `<p class="sonuc-alt">Uymayan yakın kalıplar: ${v.digerleri.slice(0, 2).map(d => e_(d.ad)).join("; ")}</p>` : ""}</article>
        <article class="kart k-6"><div class="etiket">Nazım biçimi ve kafiye düzeni</div>
          <h3>${r.bicim ? e_(r.bicim.ad) : "Biçim kesinleşmedi"}</h3>
          <p>${r.bicim ? e_(r.bicim.gerekce) : "Verilen dizeler tek başına bir nazım biçimini göstermeye yetmiyor."}</p>
          <p class="at-duzen">${r.kitalar.map(k => `<span>${k.map(i => r.dizeler[i].kafiye || "–").join(" ")}</span>`).join("")}</p></article>
      </div>
      <section class="kart at-takti"><div class="etiket">${aruz ? "Takti‘" : "Heceler"}</div>
        ${r.kitalar.map(k => `<div class="at-kita">${k.map(i => dizeHTML(r.dizeler[i], aruz, kafiyeRenk, r)).join("")}</div>`).join("")}
        ${aruz ? `<p class="yontem-notu">— uzun ya da kapalı hece, · kısa açık hece. ${Object.entries(r.kusurlar || {}).filter(([, n]) => n).map(([k, n]) => `${n} ${kusurAd[k]}`).join(", ") || "Aruz kusuru yok"}.</p>`
          : v.tur === "hece" ? `<p class="yontem-notu">Dikey çizgi durağı gösterir. Sağdaki sayı dizenin hece sayısıdır.</p>` : ""}</section>
      ${r.kafiyeler.length ? `<section class="kart"><div class="etiket">Kafiye ve redif</div>
        <table class="at-tablo"><thead><tr><th></th><th>Kafiyeli kelimeler</th><th>Kafiye</th><th>Türü</th><th>Redif</th></tr></thead><tbody>
        ${r.kafiyeler.map(k => `<tr><td><span class="at-harf r${kafiyeRenk[k.harf] ?? 0}">${e_(k.harf)}</span></td><td>${k.kelimeler.map(w => `<a href="#/ara/${encodeURIComponent(w)}">${e_(w)}</a>`).join(", ")}</td>
          <td><b>${k.kafiye ? "-" + e_(k.kafiye) : "–"}</b></td><td>${e_(k.tur || "–")}</td><td>${k.redif ? e_(k.redif) : "–"}</td></tr>`).join("")}</tbody></table>
        <p class="yontem-notu">Kafiye ve redif ayrımı kelimelerin sözlükteki köklerine göre yapılır; kökü bilinmeyen kelimede ek ile kök karışabilir.</p></section>` : ""}`;
  }

  function dizeHTML(d, aruz, renk, r) {
    const durak = !aruz && r.hece.durak ? new Set(r.hece.durak.kesim) : new Set();
    let onceki = d.heceler[0]?.tef;
    const parca = d.heceler.map((h, i) => {
      const ayir = aruz ? h.tef !== onceki : durak.has(i);
      onceki = h.tef;
      return `${ayir ? `<i class="at-ayrac"></i>` : ""}<span class="at-hece${h.bas && i ? " bas" : ""}${h.ad ? " kusur" : ""}" ${h.ad ? `title="${e_(h.ad)}"` : ""}>${aruz ? `<small>${isaret(h.d)}</small>` : ""}${e_(h.m)}</span>`;
    }).join("");
    return `<div class="at-dize" title="${e_(d.metin)}"><div class="at-heceler">${parca}</div>
      <span class="at-say">${aruz && d.uyum != null && d.uyum < 0.6 ? `<span title="Bu dize kalıba tam uymuyor">?</span> ` : ""}${d.hece}</span>
      ${d.kafiye && d.kafiye !== "x" ? `<span class="at-harf r${renk[d.kafiye]}">${e_(d.kafiye)}</span>` : `<span class="at-harf bos">–</span>`}</div>`;
  }

  // ---------- Osmanlı yazısı ----------
  const HARFLER = "ا ب پ ت ث ج چ ح خ د ذ ر ز ژ س ش ص ض ط ظ ع غ ف ق ك گ ڭ ل م ن و ه ی ء آ ئ ة".split(" ");
  const YAZI_ORNEK = { yaz: ["Gönül kitabını okudum", "Sevgili dostum, selâm ederim", "İstanbul’un güzel akşamları", "Vatan için çalışmak"],
    oku: ["كوكل كتابنی اوقودم", "استانبولڭ آقشاملری", "سنی سویورم", "كوزلرم یولده قالدی"] };
  const YOL = { "sözlük": "sözlükteki yazılışı", ek: "kökü sözlükte, ekleri kurala göre", kural: "tahmin: sözlükte yazılışı yok" };
  let yon = "yaz", yaziIstek = 0;

  function yazi(metin) {
    if (/[\u0600-\u06ff]/.test(metin)) yon = "oku"; else if (metin) yon = "yaz";
    const yaz = yon === "yaz";
    $("#atolyeGovde").innerHTML = `
      <section class="kart suslu at-giris">
        <div class="al-grup at-ikili" role="group" aria-label="Yön">
          <button type="button" class="al-secenek ${yaz ? "secili" : ""}" data-yon="yaz" aria-pressed="${yaz}"><b>Latin → Osmanlı</b><small>Yazdığınız cümle Osmanlı imlâsıyla</small></button>
          <button type="button" class="al-secenek ${yaz ? "" : "secili"}" data-yon="oku" aria-pressed="${!yaz}"><b>Osmanlı → Latin</b><small>Arap harfli metnin okunuşu ve anlamı</small></button></div>
        <textarea id="yaziMetin" rows="3" maxlength="3000" ${yaz ? "" : `dir="rtl" lang="ota-Arab" class="arap"`} aria-label="${yaz ? "Latin harfli metin" : "Arap harfli metin"}"
          placeholder="${yaz ? "Bir cümle yazın…" : "…متن"}">${e_(metin || taslak[yon] || "")}</textarea>
        ${yaz ? "" : `<div class="at-klavye" aria-label="Arap harfleri">${HARFLER.map(h => `<button type="button" class="arap">${h}</button>`).join("")}<button type="button" data-tus="bosluk">boşluk</button><button type="button" data-tus="sil">⌫ sil</button></div>`}
        <div class="calisma-tuslar">${YAZI_ORNEK[yon].map(o => `<button class="tus${yaz ? "" : " arap at-ornek"}" type="button" data-ornek>${e_(o)}</button>`).join("")}</div>
      </section><div id="yaziSonuc" aria-live="polite"></div>`;
    const alan = $("#yaziMetin");
    let t;
    const cevir = () => { taslak[yon] = alan.value; (yaz ? yazCevir : okuCevir)(alan.value).catch(e => hataYaz($("#yaziSonuc"), e)); };
    alan.addEventListener("input", () => { clearTimeout(t); t = setTimeout(cevir, 220); });
    $$("[data-yon]").forEach(b => b.onclick = () => { yon = b.dataset.yon; yazi(""); });
    $$("[data-ornek]").forEach(b => b.onclick = () => { alan.value = b.textContent; cevir(); });
    $(".at-klavye")?.addEventListener("click", o => {
      const b = o.target.closest("button");
      if (!b) return;
      const [s, f] = [alan.selectionStart, alan.selectionEnd];
      if (b.dataset.tus === "sil") alan.setRangeText("", s === f ? Math.max(0, s - 1) : s, f, "end");
      else alan.setRangeText(b.dataset.tus ? " " : b.textContent, s, f, "end");
      alan.focus();
      cevir();
    });
    if (alan.value.trim()) cevir();
  }

  async function yazCevir(metin) {
    const kutu = $("#yaziSonuc"), bu = ++yaziIstek;
    if (!metin.trim()) { kutu.innerHTML = ""; return; }
    const r = await B.api("osmanlica_yaz", { q: metin });
    if (bu !== yaziIstek || !document.contains(kutu)) return;
    const say = Object.entries(r.ozet).filter(([, n]) => n);
    kutu.innerHTML = `<section class="kart suslu at-levha">
      <div class="at-osmanli arap" lang="ota-Arab" dir="rtl">${r.satirlar.map(s => `<div>${s.map(k => k.ara != null ? e_(k.ara) :
        `<span class="at-kelime ${k.yol === "kural" ? "tahmin" : ""}" tabindex="0" data-k="${e_(JSON.stringify(k))}">${e_(k.osmanli)}</span>`).join("")}</div>`).join("")}</div>
      <div id="yaziAyrinti" class="at-ayrinti yontem-notu">Bir kelimenin üstüne gelin: yazılışın nereden geldiği burada görünür.</div>
      <div class="calisma-tuslar"><button class="tus dolu" id="yaziKopya" type="button">Osmanlıca metni kopyala</button><button class="tus" id="yaziKart" type="button">Kart olarak indir</button></div>
      <p class="yontem-notu">${say.map(([k, n]) => `${n} kelime: ${YOL[k]}`).join(" · ")}. Noktalı çizgili kelimeler tahmindir; önemli bir metinde bir uzmana danışın.</p></section>`;
    const goster = o => {
      const s = o.target.closest(".at-kelime");
      if (!s) return;
      const k = JSON.parse(s.dataset.k);
      $("#yaziAyrinti").innerHTML = `<b>${e_(k.yazilan)}</b> → <span class="arap">${e_(k.osmanli)}</span> · ${YOL[k.yol]}${k.kok ? ` · kök: <a href="${B.bag(k.kok)}">${e_(k.kok)}</a>` : ""}${k.diger?.length ? ` · öteki yazılışlar: ${k.diger.map(d => `<span class="arap">${e_(typeof d === "string" ? d : d.osmanli)}</span>`).join("، ")}` : ""}`;
    };
    $(".at-osmanli").addEventListener("mouseover", goster);
    $(".at-osmanli").addEventListener("focusin", goster);
    $("#yaziKopya").onclick = () => B.kopyala(r.osmanli, "Osmanlıca metin kopyalandı.");
    $("#yaziKart").onclick = () => window.BenguKart.ac({ ust: "", govde: metin.trim().split("\n").slice(0, 4), arap: r.osmanli.split("\n").slice(0, 4).join("\n"), alt: "", ad: "osmanlica" });
  }

  async function okuCevir(metin) {
    const kutu = $("#yaziSonuc"), bu = ++yaziIstek;
    if (!metin.trim()) { kutu.innerHTML = ""; return; }
    const r = await B.api("osmanlica_oku", { q: metin });
    if (bu !== yaziIstek || !document.contains(kutu)) return;
    kutu.innerHTML = `<section class="kart suslu at-levha">
      <div class="at-okunus">${r.satirlar.map(s => `<div>${s.map(k => k.ara != null ? e_(k.ara) : k.okunuslar.length
        ? `<span class="at-kelime">${e_(k.okunuslar[0].okunus)}</span>` : `<span class="arap bilinmez">${e_(k.yazilan)}</span>`).join("")}</div>`).join("")}</div>
      <p class="yontem-notu">${r.kelime} kelimenin ${r.bulunan} tanesi okundu. Kısa ünlüler yazılmadığından bir yazılış birkaç türlü okunabilir; öteki okunuşlar aşağıdadır.</p>
      <div class="at-okuma-liste">${r.satirlar.flat().filter(k => k.okunuslar).map(k => `<div class="at-okuma"><span class="arap">${e_(k.yazilan)}</span>
        <ul>${k.okunuslar.map((o, i) => `<li class="${i ? "" : "ilk"}"><a href="${B.bag(o.kok || o.okunus)}"><b>${e_(o.okunus)}</b></a>${o.kok && o.kok !== o.okunus ? ` <small>(${e_(o.kok)})</small>` : ""}${o.anlam ? `: ${e_(o.anlam)}` : ""}</li>`).join("") || `<li class="bos">Okunuşu bulunamadı. <a href="#/ara/${encodeURIComponent(k.yazilan)}">Sözlükte arayın</a></li>`}</ul></div>`).join("")}</div>
    </section>`;
  }

  // ---------- Ebced ve takvim ----------
  const AY = {
    miladi: ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"],
    hicri: ["Muharrem", "Safer", "Rebîülevvel", "Rebîülâhir", "Cemâziyelevvel", "Cemâziyelâhir", "Receb", "Şâban", "Ramazan", "Şevval", "Zilkade", "Zilhicce"],
    rumi: ["Kânûnisânî", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Teşrînievvel", "Teşrînisânî", "Kânûnievvel"]
  };
  const TAKVIM = { miladi: "Miladî", hicri: "Hicrî", rumi: "Rumî" };

  function ebced(metin) {
    const bugun = new Date();
    $("#atolyeGovde").innerHTML = `
      <section class="kart suslu at-giris"><h3>Ebced hesabı ve tarih düşürme</h3>
        <p class="alt-aciklama">Ebcedde her harfin bir sayı değeri vardır. Şairler bir olayın Hicrî yılını, harflerinin toplamı o yılı veren bir sözle anlatırdı.</p>
        <form id="ebcedForm" class="sayfa-ara"><input type="search" id="ebcedMetin" maxlength="400" value="${e_(metin || taslak.ebced || "بلدة طيبة")}" placeholder="Arap ya da Latin harfleriyle…" aria-label="Ebcedi hesaplanacak söz">
          <button class="tus dolu" type="submit">Hesapla</button></form>
        <div class="calisma-tuslar">${["بلدة طيبة", "بسم الله الرحمن الرحیم", "aşk", "gönül", "Muhammed"].map(o => `<button class="tus" type="button" data-ornek>${e_(o)}</button>`).join("")}</div>
        <div id="ebcedSonuc" aria-live="polite"></div></section>
      <section class="kart suslu at-giris"><h3>Takvim çevirici</h3>
        <form id="takvimForm" class="at-takvim">
          <label>Takvim <select name="takvim">${Object.entries(TAKVIM).map(([k, a]) => `<option value="${k}">${a}</option>`).join("")}</select></label>
          <label>Gün <input name="gun" type="number" min="1" max="31" value="${bugun.getDate()}"></label>
          <label>Ay <select name="ay"></select></label>
          <label>Yıl <input name="yil" type="number" min="1" max="2500" value="${bugun.getFullYear()}" required></label>
        </form>
        <div id="takvimSonuc" aria-live="polite"></div>
        <p class="yontem-notu">Yalnız yıl biliniyorsa günü ve ayı boş bırakın. Hicrî gün hesapla bulunur; hilâlin görülmesine göre bir gün oynayabilir. 1582 öncesi Miladî günler Jülyen takvimiyledir.</p></section>`;
    const alan = $("#ebcedMetin"), hesapla = () => ebcedHesapla(alan.value).catch(e => hataYaz($("#ebcedSonuc"), e));
    $("#ebcedForm").addEventListener("submit", o => { o.preventDefault(); hesapla(); });
    let t;
    alan.addEventListener("input", () => { clearTimeout(t); t = setTimeout(hesapla, 250); });
    $$("[data-ornek]").forEach(b => b.onclick = () => { alan.value = b.textContent; hesapla(); });
    hesapla();
    const f = $("#takvimForm");
    const aylar = () => { const s = f.ay.value; f.ay.innerHTML = `<option value="">—</option>` + AY[f.takvim.value].map((a, i) => `<option value="${i + 1}">${a}</option>`).join(""); f.ay.value = s; };
    const cevir = () => takvimCevir(f).catch(e => hataYaz($("#takvimSonuc"), e));
    aylar();
    f.ay.value = String(bugun.getMonth() + 1);
    f.addEventListener("submit", o => o.preventDefault());
    f.addEventListener("input", o => { if (o.target === f.takvim) aylar(); clearTimeout(f.t); f.t = setTimeout(cevir, 200); });
    cevir();
  }

  async function ebcedHesapla(metin) {
    const kutu = $("#ebcedSonuc");
    taslak.ebced = metin;
    if (!metin.trim()) { kutu.innerHTML = ""; return; }
    const r = await B.api("ebced", { q: metin });
    if (!document.contains(kutu) || taslak.ebced !== metin) return;
    if (!r?.toplam) { kutu.innerHTML = `<p class="bos" style="text-align:center">Hesaplanacak Arap harfi bulunamadı.</p>`; return; }
    kutu.innerHTML = `<div class="at-ebced"><div class="osm-levha"><span class="arap" lang="ota-Arab">${e_(r.yazi)}</span></div>
        <div class="at-toplam"><b>${B.sayi(r.toplam)}</b><span>ebced değeri</span></div></div>
      <div class="at-harfler">${r.kelimeler.map(k => `<div class="at-ebced-kelime">${k.harfler.map(h => `<span title="${e_(h.ad)}${h.noktali ? ", noktalı" : ""}"><i class="arap">${e_(h.h)}</i>${h.deger}</span>`).join("")}<b>= ${k.toplam}</b></div>`).join("")}</div>
      <table class="at-tablo"><thead><tr><th>Okuma</th><th>Hicrî</th><th>Miladî</th></tr></thead><tbody>${r.tarihler.map(t => `<tr><td>${e_(t.tur)}</td><td>${B.sayi(t.toplam)}</td><td>${t.miladi ? e_(t.miladi) : "–"}</td></tr>`).join("")}</tbody></table>
      ${r.esler?.length ? `<p class="at-esler"><b>Aynı değerdeki kelimeler:</b> ${r.esler.map(x => `<a class="tanik-cip" href="${B.bag(x.baslik)}">${e_(x.baslik)} <span class="arap">${e_(x.osmanli)}</span></a>`).join(" ")}</p>` : ""}`;
  }

  async function takvimCevir(f) {
    const kutu = $("#takvimSonuc"), kaynak = f.takvim.value;
    if (!f.yil.value) { kutu.innerHTML = ""; return; }
    const r = await B.api("takvim", { takvim: kaynak, yil: f.yil.value, ay: f.ay.value, gun: f.ay.value ? f.gun.value : "" });
    if (!document.contains(kutu)) return;
    if (r.hata) { kutu.innerHTML = `<p class="bos" style="text-align:center">${e_(r.hata)}</p>`; return; }
    const kart = (ad, t, son) => `<div class="kart"><div class="etiket">${TAKVIM[ad]}</div><b>${t ? e_(t.yazi) + (son && son.yazi !== t.yazi ? ` – ${e_(son.yazi)}` : "") : "Bu tarihte kullanılmıyordu"}</b>${t?.gun_adi && !son ? `<span>${e_(t.gun_adi)}</span>` : ""}</div>`;
    kutu.innerHTML = `<div class="at-takvim-sonuc">${Object.keys(TAKVIM).map(k => r.tam ? kart(k, r[k]) : kart(k, r.ilk?.[k], r.son?.[k])).join("")}</div>`;
  }

  window.BenguEk.ekle({ baslat: b => { B = b; }, sayfalar: { atolye: sayfa },
    // Okuma sayfası: şiirin bütününü çözümlemeye gönderir
    metin: m => {
      const dizeler = m.satirlar.filter(s => !s.ceviri && s.kita > 0);
      if (dizeler.length < 2 || dizeler.slice(0, 20).some(s => s.metin.length > 100)) return;
      const metin = dizeler.slice(0, 40).map((s, i, l) => (i && l[i - 1].kita !== s.kita ? "\n" : "") + s.metin).join("\n");
      $(".okuma .etiket")?.insertAdjacentHTML("beforebegin", `<button class="tus kucuk at-metin-tus" type="button">Vezin ve kafiyeyi çözümle</button>`);
      const b = $(".at-metin-tus");
      if (b) b.onclick = () => { taslak.siir = metin; location.hash = "#/atolye/siir"; };
    } });
})();
