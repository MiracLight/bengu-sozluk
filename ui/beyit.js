// Bengü — Beyit sayfası (#/beyit): yazarken arama, süzgeçler, dize sonu, kelime kelime açıklama, benzer beyitler, kaydetme.
// ek.js'ten sonra, uygulama.js'ten önce yüklenir; BenguEk.ekle ile kaydolur.
(function () {
  "use strict";

  let B;  // uygulama.js'in ortak yardımcıları
  const $ = (s, k = document) => k.querySelector(s);
  const $$ = (s, k = document) => [...k.querySelectorAll(s)];
  const e_ = s => B.kacis(s);
  const SUZGEC = { tur: "Tür", donem: "Dönem", gelenek: "Gelenek", vezin: "Vezin", yazar: "Şair / yazar" };
  const SIRA = { alaka: "En uygun", eski: "Eskiden yeniye", yeni: "Yeniden eskiye", sair: "Şaire göre" };
  const ORNEK = ["Halk içinde muteber bir nesne yok", "sevgili", "su kasidesi", "beni candan usandırdı", "gönül* yâr", "\"ne hasta bekler\"", "ayrılık"];
  const KISA = 8;  // süzgeçte ilk gösterilen seçenek sayısı
  let durum, istekNo = 0, yazT, acik = {};

  const bos = () => ({ q: "", kip: "soz", son: "", sirala: "alaka", yazar: [], donem: [], gelenek: [], tur: [], vezin: [] });
  const parametre = d => Object.fromEntries(Object.entries({
    kip: d.kip === "anlam" ? "anlam" : "", son: d.son.trim(), sirala: d.sirala === "alaka" ? "" : d.sirala,
    ...Object.fromEntries(Object.keys(SUZGEC).map(k => [k, d[k].join(",")]))
  }).filter(([, v]) => v));
  function adres(d) {
    const p = new URLSearchParams(parametre(d)).toString();
    return "#/beyit" + (d.q.trim() || p ? "/" + encodeURIComponent(d.q.trim()) : "") + (p ? "/" + encodeURIComponent(p) : "");
  }
  function oku(q = "", p = "") {
    const d = bos(), u = new URLSearchParams(p);
    d.q = q;
    d.kip = u.get("kip") === "anlam" ? "anlam" : "soz";
    d.son = u.get("son") || "";
    d.sirala = SIRA[u.get("sirala")] ? u.get("sirala") : "alaka";
    for (const k in SUZGEC) d[k] = (u.get(k) || "").split(",").filter(Boolean);
    return d;
  }
  const suzgecVar = d => Object.keys(SUZGEC).some(k => d[k].length);
  const aramaVar = d => d.q.trim().length > 1 || d.son.trim() || suzgecVar(d);

  // ---------- Kaydedilen beyitler ----------
  const kayitli = () => B.depo.al("bengu-beyitler", []);
  const beyitMetni = x => x.dizeler.map(d => d.metin).join(" / ");
  function kaydet(x) {
    const m = beyitMetni(x), l = kayitli();
    const vardi = l.some(k => k.metin === m);
    B.depo.koy("bengu-beyitler", vardi ? l.filter(k => k.metin !== m)
      : [{ metin: m, yazar: x.yazar || "", siir: x.siir || x.eser || "", metin_id: x.metin_id, sira: x.sira }, ...l].slice(0, 500));
    return !vardi;
  }
  const alintiMetni = x => `${x.metin.split(" / ").join("\n")}\n— ${[x.yazar || "Anonim", x.siir].filter(Boolean).join(", ")}`;
  function kopyala(metin) {
    navigator.clipboard.writeText(metin).then(() => B.bildir("Beyit künyesiyle birlikte kopyalandı."), () => B.bildir("Kopyalanamadı."));
  }

  // ---------- Kart ----------
  const donemAdi = d => (typeof DONEMLER !== "undefined" && DONEMLER[d]?.ad) || d || "";
  const gelenekAdi = g => (typeof GELENEKLER !== "undefined" && GELENEKLER[g]) || g || "";
  const secenekAdi = (k, o) => k === "tur" ? (o.id === "siir" ? "Şiir" : "Düzyazı") : k === "donem" ? donemAdi(o.id) : k === "gelenek" ? gelenekAdi(o.id) : o.ad || o.id;
  const siirAdres = x => `#/metin/${x.metin_id}/${x.sira}-${x.dizeler?.length || 1}`;
  const kunye = x => `${x.yazar ? B.yazarBag(x.yazar, x.yazar_id) : "<i>Yazarı bilinmiyor</i>"}${x.yasam ? ` <span class="by-soluk">(${e_(x.yasam)})</span>` : ""} ·
    <a href="${siirAdres(x)}"><i>${e_(x.siir || x.eser || "")}</i></a>${x.eser && x.siir && x.eser !== x.siir ? `, <span class="by-soluk">${e_(x.eser)}</span>` : ""}`;

  function kart(x) {
    const kayitliMi = kayitli().some(k => k.metin === beyitMetni(x));
    return `<article class="kart by-kart" data-id="${x.id}">
      <div class="beyit by-dizeler ${x.nazim ? "" : "duzyazi"}">${x.dizeler.map(d => `<span class="misra">${B.vurgula(d.metin, d.vurgu)}</span>`).join("")}</div>
      ${x.dizeler.some(d => d.ceviri) ? `<div class="by-ceviri">Türkiye Türkçesi: ${e_(x.dizeler.map(d => d.ceviri).filter(Boolean).join(" / "))}</div>` : ""}
      <div class="by-kunye">${kunye(x)}
        <span class="by-rozetler">${x.donem ? `<span class="rozet donem">${e_(donemAdi(x.donem))}</span>` : ""}${x.vezin ? `<button type="button" class="rozet by-vezin" data-vezin="${e_(x.vezin)}" title="Bu vezinle yazılmış beyitleri göster">${e_(x.vezin)}</button>` : ""}</span></div>
      <div class="by-tuslar">
        <button type="button" class="tus kucuk by-acikla" data-is="acikla" aria-expanded="false">Kelimeleri açıkla</button>
        <a class="tus kucuk" href="${siirAdres(x)}">Şiirin tamamı</a>
        <button type="button" class="tus kucuk" data-is="kopyala">Kopyala</button>
        <button type="button" class="tus kucuk" data-is="kunye">Kaynak göster</button>
        <button type="button" class="tus kucuk" data-is="kaydet" aria-pressed="${kayitliMi}">${kayitliMi ? "★ Kaydedildi" : "☆ Kaydet"}</button>
        ${x.tekrar ? `<span class="by-soluk">derlemde ${x.tekrar + 1} yerde</span>` : ""}
      </div>
      <div class="by-ayrinti" hidden></div>
    </article>`;
  }

  // ---------- Kelime kelime açıklama ----------
  function kelimeSatiri(k) {
    if (k.ek) return `<div class="by-kelime ek"><dt>${e_(k.yazilan)}</dt><dd>${e_(k.anlam)}</dd></div>`;
    if (!k.bulundu) return `<div class="by-kelime yok"><dt>${e_(k.yazilan)}</dt><dd data-coz-arastir="${e_(k.yazilan)}"><span class="bos">sözlükte bulunamadı</span></dd></div>`;
    const ayni = k.bicim.toLocaleLowerCase("tr") === k.yazilan.toLocaleLowerCase("tr");
    const bicim = k.tur ? `<a href="${B.bag(k.bicim)}">${e_(k.bicim)}</a>` : ayni ? "" : `<b>${e_(k.bicim)}</b>`;
    const anlam = k.anlam && !k.tur && k.anlam.startsWith(k.bicim) ? k.anlam.slice(k.bicim.length).replace(/^\s*[(:]?\s*|\)$/g, "") : k.anlam;
    return `<div class="by-kelime ${k.kalip ? "kalip" : ""}"><dt>${e_(k.yazilan)}${k.osmanli ? ` <span class="arap">${e_(k.osmanli)}</span>` : ""}</dt>
      <dd>${bicim ? bicim + (anlam ? ": " : "") : ""}${e_(anlam || "")}
        ${k.koken ? B.rozetKoken(k.koken) : ""}${k.yol === "eski yazım" || k.yol === "eski biçim" ? `<span class="rozet donem" title="Bugün kullanılmayan ya da yöresel yazılış">eski / yöresel</span>` : ""}
        ${k.baska?.anlam ? `<span class="by-soluk">Başka okuma: <a href="${B.bag(k.baska.bicim)}">${e_(k.baska.bicim)}</a>, ${e_(k.baska.anlam)}</span>` : ""}
        ${k.diger?.length ? `<details class="coz-diger"><summary>Diğer anlamlar (${k.diger.length})</summary><ol>${k.diger.map(a => `<li>${e_(a)}</li>`).join("")}</ol></details>` : ""}</dd></div>`;
  }

  function ayrintiHTML(b) {
    const gorulen = new Set();
    const kelimeler = b.cozumleme.kelimeler.filter(k => {
      const a = k.yazilan.toLocaleLowerCase("tr");
      return gorulen.has(a) ? false : gorulen.add(a);
    });
    const baglam = b.once.length || b.sonra.length ? `<h4>Şiirdeki yeri</h4>
      <div class="by-baglam">${b.once.map(m => `<span class="misra">${e_(m)}</span>`).join("")}
        ${b.dizeler.map(d => `<span class="misra asil">${e_(d.metin)}</span>`).join("")}
        ${b.sonra.map(m => `<span class="misra">${e_(m)}</span>`).join("")}</div>` : "";
    const benzer = b.benzer.length ? `<h4>Benzer söyleyişler</h4>${b.benzer.map(x => `
      <div class="by-benzer"><div class="beyit">${x.dizeler.map(d => `<span class="misra">${e_(d.metin)}</span>`).join("")}</div>
        <div class="by-kunye">${kunye(x)}</div></div>`).join("")}` : "";
    const mazmun = b.mazmunlar?.length ? `<h4>Şiir geleneğinde</h4><dl class="by-mazmun">${b.mazmunlar.map(m =>
      `<div><dt>${e_(m.ad)}</dt><dd>${e_(m.aciklama)}</dd></div>`).join("")}</dl>` : "";
    return `<h4>Kelime kelime</h4><dl class="by-kelimeler">${kelimeler.map(kelimeSatiri).join("")}</dl>${mazmun}
      <div class="by-yorum yalniz-ag"><button type="button" class="tus" data-is="yorum">✦ Bugünkü Türkçeyle açıkla</button>
        <span class="by-soluk">Yapay zekâ kullanır; beyit ve kelime anlamları internetteki servise gönderilir.</span></div>
      ${baglam}${benzer}
      ${b.url ? `<p class="by-soluk">Kaynak: Türkçe Vikikaynak · <a href="${e_(b.url)}" target="_blank" rel="noopener">sayfayı aç ↗</a></p>` : ""}`;
  }

  async function acikla(k, tus) {
    const kutu = $(".by-ayrinti", k);
    const ac = kutu.hidden;
    kutu.hidden = !ac;
    tus.setAttribute("aria-expanded", ac);
    tus.textContent = ac ? "Açıklamayı kapat" : "Kelimeleri açıkla";
    if (!ac || kutu.dataset.dolu) return;
    kutu.innerHTML = `<p class="bos">Yükleniyor…</p>`;
    try {
      const b = await B.api("beyit", { id: k.dataset.id });
      if (!b) throw new Error("beyit bulunamadı");
      kutu.innerHTML = ayrintiHTML(b);
      kutu.dataset.dolu = "1";
      B.cozumlemeArastir(kutu);
    } catch (e) {
      kutu.innerHTML = `<p class="bos">Açıklama getirilemedi (${e_(e.message)}).</p>`;
    }
  }

  async function yorum(k, yenile = false) {
    const kutu = $(".by-yorum", k);
    kutu.innerHTML = `<p class="bos">Yapay zekâ beyti açıklıyor…</p>`;
    let y;
    try { y = await B.api("beyit_yorum", { id: k.dataset.id, yenile: yenile ? "1" : "" }); } catch (e) { y = { hata: e.message }; }
    kutu.innerHTML = !y || y.hata ? `<p class="bos">Açıklama alınamadı: ${e_(y?.hata || "yanıt yok")}</p><button type="button" class="tus kucuk" data-is="yorum">Yeniden dene</button>
        <a class="tus kucuk" href="#/ayarlar">Ayarlar</a>`
      : `<div class="by-yorum-kart"><h4>Bugünkü Türkçeyle</h4><p class="by-gunumuz">${e_(y.gunumuz)}</p>
          ${y.aciklama ? `<p>${e_(y.aciklama)}</p>` : ""}${y.sanat ? `<p><b>Söz sanatı:</b> ${e_(y.sanat)}</p>` : ""}${y.emin ? `<p><b>Emin olunmayan yer:</b> ${e_(y.emin)}</p>` : ""}
          <p class="uyari-notu yapay-uyari">⚠ ${e_(y.uyari)}</p>
          <p class="by-soluk">${e_(y.saglayici)}${y.model ? " · " + e_(y.model) : ""}${y.onbellekten ? " · bu bilgisayarda kayıtlı" : ""} <button type="button" class="tus kucuk" data-is="yorum-yenile">Yeniden açıkla</button></p></div>`;
  }

  // ---------- Süzgeçler ----------
  function suzgecHTML(r) {
    return Object.entries(SUZGEC).map(([k, ad]) => {
      const secenek = r.suzgecler?.[k] || [];
      // Seçili ama artık sonucu olmayan seçenek de görünür: kaldırılabilsin
      const liste = [...durum[k].filter(id => !secenek.some(o => String(o.id) === id)).map(id => ({ id, ad: id, sayi: 0 })), ...secenek];
      if (!liste.length || (liste.length === 1 && !durum[k].length)) return "";
      const goster = acik[k] ? liste : liste.filter((o, i) => i < KISA || durum[k].includes(String(o.id)));
      return `<h4>${ad}</h4>${goster.map(o => `<label class="by-secenek"><input type="checkbox" data-suzgec="${k}" value="${e_(o.id)}" ${durum[k].includes(String(o.id)) ? "checked" : ""}>
          <span>${e_(secenekAdi(k, o))}</span><small>${B.sayi(o.sayi)}</small></label>`).join("")}
        ${liste.length > goster.length || acik[k] && liste.length > KISA ? `<button type="button" class="by-tumu" data-tumu="${k}">${acik[k] ? "daha az göster" : `tümü (${liste.length})`}</button>` : ""}`;
    }).join("");
  }

  // ---------- Sonuçlar ----------
  function ustBilgi(r) {
    const q = durum.q.trim();
    const zayif = q && (!r.toplam || r.yol === "anlam" || r.yakin || Math.max(0, ...r.satirlar.map(s => s.kapsama)) < 0.8);
    const bilgi = !r.toplam ? "" : r.yol === "anlam" ? `Anlamca yakın ${B.sayi(r.toplam)} beyit`
      : `${B.sayi(r.toplam)} ${durum.tur.length === 1 && durum.tur[0] === "duzyazi" ? "parça" : "beyit"}${durum.son.trim() ? ` · “${e_(durum.son.trim())}” ile biten dize` : ""}`;
    const not = !q || durum.kip === "anlam" ? "" : !r.toplam ? "Bu söyleyişe yakın bir beyit derlemde yok."
      : r.yol === "anlam" ? "Söz birebir geçmiyor; anlamca yakın beyitler gösteriliyor."
        : zayif ? "Birebir geçmiyor; en yakın söyleyişler gösteriliyor." : "";
    const siirler = (r.siirler || []).map(s => `<a class="by-siir" href="#/metin/${s.metin_id}"><b>${e_(s.siir)}</b><small>${e_(s.yazar || s.eser || "")} · şiirin tamamı</small></a>`).join("");
    const sairler = (r.sairler || []).map(s => `<button type="button" class="by-siir" data-sair="${e_(s.id)}"><b>${e_(s.ad)}</b><small>${e_(s.yasam || "")} · yalnız bu şairin beyitleri</small></button>`).join("");
    const esler = r.esler?.length ? `<div class="by-esler"><span>Eski şiirdeki karşılıkları:</span>${r.esler.map(x =>
      `<button type="button" class="tanik-cip" data-ara="${e_(x.kelime)}">${e_(x.kelime)} <small>${B.sayi(x.sayi)}</small></button>`).join("")}</div>` : "";
    return `${siirler || sairler ? `<div class="by-eslesen">${sairler}${siirler}</div>` : ""}${esler}
      <div class="by-bilgi"><span>${bilgi}</span>
        ${r.toplam > 1 ? `<label>Sırala <select id="bySirala">${Object.entries(SIRA).map(([k, ad]) => `<option value="${k}" ${durum.sirala === k ? "selected" : ""}>${ad}</option>`).join("")}</select></label>` : ""}</div>
      ${not ? `<div class="kok-notu">${not}${zayif && q.split(/\s+/).length > 1 ? ` <button type="button" class="tus kucuk" id="byInternet">İnternetteki açık kaynaklarda ara</button>` : ""}</div>` : ""}
      <div id="byInternetSonuc"></div>`;
  }
  const dahaHTML = r => r.sayfa * r.boyut < r.toplam ? `<button type="button" class="tus daha-tus" id="byDaha">Daha fazla (${B.sayi(r.toplam - r.sayfa * r.boyut)})</button>` : "";

  async function ara(sayfa = 1) {
    const no = ++istekNo, hedef = $("#bySonuc");
    if (!hedef) return;
    history.replaceState(history.state, "", adres(durum));  // yazdıkça adres güncellenir, geçmiş dolmaz
    if (!aramaVar(durum)) return giris();
    hedef.classList.add("bekliyor");
    let r;
    try { r = await B.api("beyit_ara", { q: durum.q.trim(), sayfa, ...parametre(durum) }); } catch (e) { if (no === istekNo) B.hata(e); return; }
    if (no !== istekNo || !$("#bySonuc")) return;  // bu arada yeni harf yazıldı
    hedef.classList.remove("bekliyor");
    if (sayfa > 1) {
      $("#byDaha")?.remove();
      $("#byListe").insertAdjacentHTML("beforeend", r.satirlar.map(kart).join("") + dahaHTML(r));
    } else {
      const suz = suzgecHTML(r);
      hedef.innerHTML = `<div class="${suz ? "sonuc-duzen" : ""}">${suz ? `<aside class="suzgec kart by-suzgec"><details ${innerWidth > 860 || suzgecVar(durum) ? "open" : ""}><summary>Süzgeçler</summary>
          ${suzgecVar(durum) ? `<button type="button" class="tus kucuk" id="byTemizle">Süzgeçleri kaldır</button>` : ""}${suz}</details></aside>` : ""}
        <section>${ustBilgi(r)}<div id="byListe">${r.satirlar.map(kart).join("")}${dahaHTML(r)}</div></section></div>`;
    }
    hedef.sayfaNo = sayfa;
    hedef.sonuc = r;
  }

  // ---------- Açılış ----------
  async function giris() {
    const no = istekNo, hedef = $("#bySonuc");
    const g = await B.api("beyit_giris");
    if (no !== istekNo || !$("#bySonuc")) return;
    hedef.classList.remove("bekliyor");
    const cip = (k, o) => `<button type="button" class="tanik-cip" data-gez="${k}" data-deger="${e_(o.id)}">${e_(secenekAdi(k, o))} <small>${B.sayi(o.sayi)}</small></button>`;
    const hece = g.vezin.filter(o => /hece/.test(o.id)), aruz = g.vezin.filter(o => !/hece/.test(o.id));
    const l = kayitli();
    hedef.innerHTML = `
      <div class="by-rastgele"><div class="by-bilgi"><span>Derlemden bir beyit</span><button type="button" class="tus kucuk" id="byBaska">Başka beyit</button></div>
        <div id="byRast">${g.beyit ? kart(g.beyit) : ""}</div></div>
      <div class="by-gez">
        ${aruz.length ? `<section class="kart"><h3>Aruz kalıbına göre</h3><p class="by-soluk">Vezni şiirin dizelerinden Bengü belirler; sayı, o kalıptaki şiirleri gösterir.</p><div>${aruz.slice(0, 12).map(o => cip("vezin", o)).join("")}</div></section>` : ""}
        ${hece.length ? `<section class="kart"><h3>Hece ölçüsüne göre</h3><div>${hece.slice(0, 10).map(o => cip("vezin", o)).join("")}</div></section>` : ""}
        <section class="kart"><h3>Geleneğe göre</h3><div>${g.gelenek.map(o => cip("gelenek", o)).join("")}</div>
          <h3>Döneme göre</h3><div>${g.donem.map(o => cip("donem", o)).join("")}</div></section>
      </div>
      ${l.length ? `<section class="kart by-kayitli"><h3>Kaydettiğiniz beyitler (${l.length})</h3>${l.map((x, i) => `
        <div class="by-benzer"><div class="beyit">${x.metin.split(" / ").map(m => `<span class="misra">${e_(m)}</span>`).join("")}</div>
          <div class="by-kunye">${e_(x.yazar || "Anonim")}${x.siir ? `, <i>${e_(x.siir)}</i>` : ""}
            <span class="by-rozetler"><button type="button" class="tus kucuk" data-kayitli="${i}" data-is="kopya">Kopyala</button>
              <button type="button" class="tus kucuk" data-kayitli="${i}" data-is="sil">Kaldır</button></span></div></div>`).join("")}</section>` : ""}`;
    hedef.sonuc = { satirlar: g.beyit ? [g.beyit] : [] };
    $("#byToplam").textContent = `${B.sayi(g.sayi)} beyit ve kıta, ${B.sayi(g.siir)} eser, ${B.sayi(g.sair)} şair ve yazar`;
  }

  // ---------- Sayfa ----------
  function sayfa(q, p) {
    fetch("/api/isit").catch(() => {});  // anlamca arama için model arka planda yüklensin
    durum = oku(q, p);
    acik = {};
    B.icerik.innerHTML = `
      <h2 class="bolum-baslik">Beyit</h2>
      <section class="kart suslu by-kutu">
        <p class="rehber-giris">Aklınızda kalan dizeyi, bir kelimeyi ya da şiirin adını yazın. Kelimeleri eksik, yanlış ya da sırası karışık yazsanız da bulur.</p>
        <form id="byForm" class="ceviri-form" autocomplete="off" role="search">
          <input id="byKutu" type="search" value="${e_(durum.q)}" placeholder="ör. halk içinde muteber bir nesne yok" aria-label="Beyit ara">
          <button type="submit" class="ara-tus ceviri-tus">Ara</button>
        </form>
        <div class="by-secenekler">
          <div class="by-kip" role="group" aria-label="Arama biçimi">
            <button type="button" class="kapsam-cip" data-kip="soz">Geçen söz</button><button type="button" class="kapsam-cip" data-kip="anlam">Anlamca yakın</button></div>
          <label>Dize sonu <input id="bySon" value="${e_(durum.son)}" placeholder="ör. yâre" maxlength="40" title="Kafiye ya da redif: bu sesle biten dizeler"></label>
          <details class="by-ipucu"><summary>İpuçları</summary><ul>
            <li><b>"ne hasta bekler"</b> tırnak içindeki sözü olduğu gibi arar.</li>
            <li><b>gül*</b> gül ile başlayan bütün kelimeleri arar; <b>-bülbül</b> o kelimenin geçtiği beyitleri çıkarır.</li>
            <li><b>Anlamca yakın</b> bugünkü sözün eski şiirdeki karşılıklarını arar: <b>sevgilinin saçı</b> yazınca zülf ve gîsû geçen beyitler gelir.</li>
            <li><b>Dize sonu</b> kafiye ve redif bulur; tek başına ya da aramayla birlikte kullanılır.</li>
            <li>Şair adı da yazabilirsiniz: <b>fuzuli aşk</b>. Osmanlı harfleriyle yazılmış kelime de olur: <b>گل</b>.</li></ul></details>
        </div>
        <div class="ornek-kelimeler">Örnekler: ${ORNEK.map(o => `<a href="${adres({ ...bos(), q: o })}">${e_(o)}</a>`).join("")}</div>
        <p class="yontem-notu" id="byToplam"></p>
      </section>
      <div id="bySonuc" aria-live="polite"></div>`;
    const kutu = $("#byKutu"), son = $("#bySon");
    const kipCiz = () => $$("[data-kip]").forEach(b => { b.classList.toggle("secili", b.dataset.kip === durum.kip); b.setAttribute("aria-pressed", b.dataset.kip === durum.kip); });
    kipCiz();
    const yazildi = () => {
      clearTimeout(yazT);
      yazT = setTimeout(() => {
        if (kutu.value.trim() !== durum.q.trim()) for (const k in SUZGEC) durum[k] = [];  // yeni söz: eski süzgeçler sonucu gizlemesin
        durum.q = kutu.value; durum.son = son.value;
        ara().catch(B.hata);
      }, 180);
    };
    kutu.addEventListener("input", yazildi);
    son.addEventListener("input", yazildi);
    $("#byForm").addEventListener("submit", e => { e.preventDefault(); clearTimeout(yazT); durum.q = kutu.value; durum.son = son.value; ara().catch(B.hata); });
    $$("[data-kip]").forEach(b => b.addEventListener("click", () => { durum.kip = b.dataset.kip; kipCiz(); ara().catch(B.hata); }));
    $("#bySonuc").addEventListener("click", tikla);
    $("#bySonuc").addEventListener("change", degisti);
    kutu.focus({ preventScroll: true });
    return ara();
  }

  function degisti(e) {
    const s = e.target.dataset.suzgec;
    if (s) {
      durum[s] = $$(`input[data-suzgec="${s}"]:checked`).map(i => i.value);
      ara().catch(B.hata);
    } else if (e.target.id === "bySirala") {
      durum.sirala = e.target.value;
      ara().catch(B.hata);
    }
  }

  function tikla(e) {
    const t = e.target.closest("button");
    if (!t) return;
    const hedef = $("#bySonuc"), k = t.closest(".by-kart");
    const x = k && hedef.sonuc?.satirlar.find(s => String(s.id) === k.dataset.id);
    const yeniAra = degisen => { Object.assign(durum, degisen); $("#byKutu").value = durum.q; scrollTo(0, 0); ara().catch(B.hata); };
    const is = t.dataset.is;
    if (t.dataset.kayitli) {
      const l = kayitli(), i = +t.dataset.kayitli;
      if (is === "kopya") return kopyala(alintiMetni(l[i]));
      B.depo.koy("bengu-beyitler", l.filter((_, j) => j !== i));
      return giris().catch(B.hata);
    }
    if (is === "acikla") return acikla(k, t);
    if (is === "yorum" || is === "yorum-yenile") return yorum(k, is === "yorum-yenile");
    if (is === "kopyala" && x) return kopyala(alintiMetni({ metin: beyitMetni(x), yazar: x.yazar, siir: x.siir || x.eser }));
    if (is === "kunye" && x) return window.BenguKunye.ac({ tur: "metin", id: x.metin_id });
    if (is === "kaydet" && x) {
      const kondu = kaydet(x);
      t.textContent = kondu ? "★ Kaydedildi" : "☆ Kaydet";
      t.setAttribute("aria-pressed", kondu);
      return B.bildir(kondu ? "Beyit kaydedildi. Kaydettikleriniz Beyit sayfasının açılışında durur." : "Beyit kayıtlardan çıkarıldı.");
    }
    if (t.dataset.vezin) return yeniAra({ ...bos(), vezin: [t.dataset.vezin] });
    if (t.dataset.gez) return yeniAra({ ...bos(), [t.dataset.gez]: [t.dataset.deger] });
    if (t.dataset.sair) return yeniAra({ ...bos(), yazar: [t.dataset.sair] });
    if (t.dataset.ara) return yeniAra({ ...bos(), q: t.dataset.ara });
    if (t.dataset.tumu) { acik[t.dataset.tumu] = !acik[t.dataset.tumu]; return ara().catch(B.hata); }
    if (t.id === "byTemizle") { for (const s in SUZGEC) durum[s] = []; return ara().catch(B.hata); }
    if (t.id === "byDaha") { t.disabled = true; return dahaGetir(hedef).catch(B.hata); }
    if (t.id === "byInternet") { t.disabled = true; return B.dizeArastir(durum.q.trim(), "", $("#byInternetSonuc")); }
    if (t.id === "byBaska") return B.api("beyit_rastgele").then(b => { if (b) { hedef.sonuc.satirlar = [b]; $("#byRast").innerHTML = kart(b); } }).catch(B.hata);
  }

  async function dahaGetir(hedef) {
    const onceki = hedef.sonuc.satirlar;
    await ara(hedef.sayfaNo + 1);
    if (hedef.sonuc.satirlar !== onceki) hedef.sonuc.satirlar = [...onceki, ...hedef.sonuc.satirlar];  // eski kartların düğmeleri de çalışsın
  }

  window.BenguEk.ekle({ baslat: b => { B = b; }, sayfalar: { beyit: sayfa } });
})();
