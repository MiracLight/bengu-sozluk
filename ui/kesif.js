// Bengü — keşif bölümleri: madde sayfasında kelimenin yolculuğu, kelime haritası ve seslendirme; yazar sayfasında söz
// varlığı; beyit ve kelimeler için paylaşım kartı (PNG). Hepsi yerel çalışır.
(function () {
  "use strict";
  let B;
  const $ = (s, k = document) => k.querySelector(s);
  const e_ = s => B.kacis(s);
  const ROMA = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX", "XXI"];
  const yy = n => `${ROMA[n]}. yüzyıl`;
  const ondalik = n => Number(n).toLocaleString("tr-TR", { maximumFractionDigits: 1 });

  // ---------- Kelimenin yolculuğu ----------
  function yolculukHTML(y) {
    const l = y.yuzyillar, en = Math.max(...l.map(x => x.oran)) || 1;
    const zirve = l.reduce((a, b) => b.oran > a.oran ? b : a);
    return `<section class="kayit kesif" id="yolculuk">
      <div class="kayit-ust"><span class="kayit-kaynak">Kelimenin Yolculuğu</span><span class="tanik-say">${B.sayi(y.toplam)} dize · ${B.sayi(y.yazar)} şair ve yazar</span></div>
      <p class="kesif-aciklama">On bin kelimede kaç kez geçtiği. En yoğun olduğu dönem: <b>${yy(zirve.yy)}</b>.</p>
      <div class="ys-grafik" role="img" aria-label="${l.map(x => `${yy(x.yy)}: on bin kelimede ${ondalik(x.oran)}`).join("; ")}">
        ${l.map(x => `<div class="ys-sutun" tabindex="0" data-ipucu="${yy(x.yy)}: ${B.sayi(x.sayi)} dizede, on bin kelimede ${ondalik(x.oran)} kez (${B.sayi(x.toplam)} kelimelik metin)">
          <span class="ys-deger">${x === zirve ? ondalik(x.oran) : ""}</span><i style="height:${x.oran ? Math.max(2, Math.round(x.oran / en * 110)) : 0}px"></i><small>${ROMA[x.yy]}</small></div>`).join("")}</div>
      ${y.ilk ? `<div class="tanik kesif-ilk"><div class="etiket">Derlemdeki en eski tanık · ${yy(y.ilk.yuzyil)}</div>
        <div class="beyit">${y.ilk.dizeler.map(d => `<span class="misra">${e_(d)}</span>`).join("")}</div>
        <div class="kaynak-kunye"><span>${B.yazarBag(y.ilk.yazar, y.ilk.yazar_id)}, <a href="#/metin/${y.ilk.metin_id}"><i>${e_(y.ilk.eser)}</i></a></span></div></div>` : ""}
      <div class="kesif-iki">
        ${y.sairler.length ? `<div><h4>En çok kim kullandı?</h4><ul class="kesif-liste">${y.sairler.slice(0, 6).map(s => `<li>${B.yazarBag(s.ad, s.id)} <span>ortalamanın ${ondalik(s.kat)} katı</span></li>`).join("")}</ul></div>` : ""}
        ${y.soyleyisler.length ? `<div><h4>En sık söyleyişler</h4><p class="kesif-cipler">${y.soyleyisler.map(s => `<a class="tanik-cip" href="#/rehber/${encodeURIComponent("“" + s.soz + "” geçen beyitler")}">${e_(s.soz)} <small>${s.sayi}</small></a>`).join("")}</p></div>` : ""}
      </div>
      <details class="kesif-tablo"><summary>Sayıları tablo olarak göster</summary><table class="at-tablo"><thead><tr><th>Yüzyıl</th><th>Geçtiği dize</th><th>Derlemdeki kelime</th><th>On binde</th></tr></thead>
        <tbody>${l.map(x => `<tr><td>${ROMA[x.yy]}</td><td>${B.sayi(x.sayi)}</td><td>${B.sayi(x.toplam)}</td><td>${ondalik(x.oran)}</td></tr>`).join("")}</tbody></table>
        <p class="yontem-notu">Yaşadığı yüzyıl bilinen yazarların metinlerinden sayıldı${y.tarihsiz ? `; tarihi bilinmeyen (anonim) metinlerdeki ${B.sayi(y.tarihsiz)} dize grafikte yok` : ""}.</p></details>
    </section>`;
  }

  // ---------- Kelime haritası ----------
  // Merkeze yakınlık birlikte anılma gücünü, noktanın büyüklüğü ortak beyit sayısını gösterir. Bağlı kelimeler yan yana dizilir.
  function haritaHTML(h) {
    const G = 900, Y = 470, cx = G / 2, cy = Y / 2;
    const birlikte = h.dugumler.map((d, i) => ({ ...d, i })).filter(d => d.tip === "birlikte");
    const sozluk = h.dugumler.map((d, i) => ({ ...d, i })).filter(d => d.tip !== "birlikte");
    const guc = {};
    h.baglar.forEach(([a, b, g]) => { (guc[a] ||= {})[b] = g; (guc[b] ||= {})[a] = g; });
    const sirali = [];
    const kalan = [...birlikte];
    while (kalan.length) {  // her adımda son konana en bağlı kelime
      const son = sirali[sirali.length - 1];
      kalan.sort((a, b) => (guc[son?.i]?.[b.i] || 0) - (guc[son?.i]?.[a.i] || 0) || b.yakinlik - a.yakinlik);
      sirali.push(kalan.shift());
    }
    const yer = {};
    const dizi = (l, bas, son, r) => l.forEach((d, k) => {
      const a = (bas + (son - bas) * (l.length > 1 ? k / (l.length - 1) : 0.5)) * Math.PI / 180, o = r(d, k);
      yer[d.i] = { x: cx + Math.cos(a) * o * 1.75, y: cy + Math.sin(a) * o, sol: Math.cos(a) < 0, dik: Math.abs(Math.cos(a)) < 0.4 ? Math.sign(Math.sin(a)) : 0 };
    });
    const enY = Math.max(...birlikte.map(d => d.yakinlik), 0.2), azY = Math.min(...birlikte.map(d => d.yakinlik), enY);
    const uzak = (d, k) => 118 + (1 - (d.yakinlik - azY) / (enY - azY || 1)) * 62 + (k % 2 ? 16 : 0);
    if (sozluk.length) { dizi(sirali, 80, 280, uzak); dizi(sozluk, -62, 62, (d, k) => 150 + (k % 2 ? 26 : 0)); }
    else dizi(sirali, -90, 270 - 360 / Math.max(1, sirali.length), uzak);
    const ust = Math.min(cy - 90, ...Object.values(yer).map(p => p.y - 40)), alt = Math.max(cy + 90, ...Object.values(yer).map(p => p.y + 42));
    const enS = Math.max(...birlikte.map(d => d.sayi), 1);
    const kisa = (t, n) => t && t.length > n ? t.slice(0, n - 1) + "…" : t || "";
    const isaret = (d, p) => d.tip === "birlikte" ? `<circle cx="${p.x}" cy="${p.y}" r="${(5 + 7 * Math.sqrt(d.sayi / enS)).toFixed(1)}" class="hr-birlikte"/>`
      : d.tip === "eş anlamlı" ? `<circle cx="${p.x}" cy="${p.y}" r="7" class="hr-sozluk"/>`
      : d.tip === "zıt anlamlı" ? `<circle cx="${p.x}" cy="${p.y}" r="6" class="hr-zit"/>`
      : `<rect x="${p.x - 6}" y="${p.y - 6}" width="12" height="12" rx="2" class="hr-sozluk"/>`;
    const dugum = d => {
      const p = yer[d.i], ipucu = [d.tip === "birlikte" ? `${B.sayi(d.sayi)} beyitte birlikte` : d.tip, kisa(d.anlam, 90)].filter(Boolean).join(" · ");
      return `<a href="${B.bag(d.ad)}" class="hr-dugum" data-ipucu="${e_(d.ad)}: ${e_(ipucu)}" aria-label="${e_(d.ad)}, ${e_(ipucu)}">
        <rect x="${p.dik ? p.x - 50 : p.sol ? p.x - 120 : p.x - 14}" y="${p.dik < 0 ? p.y - 34 : p.y - 15}" width="${p.dik ? 100 : 134}" height="${p.dik ? 50 : 30}" fill="transparent"/>${isaret(d, p)}
        <text x="${p.dik ? p.x : p.x + (p.sol ? -16 : 16)}" y="${p.dik ? p.y + (p.dik < 0 ? -17 : 30) : p.y + 6}" text-anchor="${p.dik ? "middle" : p.sol ? "end" : "start"}">${e_(kisa(d.ad, 18))}</text></a>`;
    };
    const tipler = [["birlikte", `<svg width="14" height="14"><circle cx="7" cy="7" r="6" class="hr-birlikte"/></svg> aynı beyitte anılan`],
      ["eş anlamlı", `<svg width="14" height="14"><circle cx="7" cy="7" r="6" class="hr-sozluk"/></svg> eş anlamlı`],
      ["zıt anlamlı", `<svg width="14" height="14"><circle cx="7" cy="7" r="5" class="hr-zit"/></svg> zıt anlamlı`],
      ["türev", `<svg width="14" height="14"><rect x="1" y="1" width="12" height="12" rx="2" class="hr-sozluk"/></svg> türemiş`]].filter(([t]) => h.dugumler.some(d => d.tip === t));
    return `<section class="kayit kesif" id="harita">
      <div class="kayit-ust"><span class="kayit-kaynak">Kelime Haritası</span><span class="tanik-say">${B.sayi(h.beyit)} beyitten</span></div>
      <p class="kesif-aciklama">Şairler bu kelimeyi en çok hangi kelimelerle birlikte andı? Merkeze yakın olan daha sıkı bağlıdır; ince çizgiler kendi aralarında da birlikte geçenleri gösterir.</p>
      <div class="hr-lejant">${tipler.map(([, ic]) => `<span>${ic}</span>`).join("")}</div>
      <svg class="hr-harita" viewBox="0 ${ust} ${G} ${alt - ust}" role="group" aria-label="${e_(h.merkez)} kelimesinin haritası">
        ${h.baglar.filter(([a, b]) => yer[a] && yer[b]).map(([a, b]) => `<line x1="${yer[a].x}" y1="${yer[a].y}" x2="${yer[b].x}" y2="${yer[b].y}" class="hr-ara"/>`).join("")}
        ${h.dugumler.map((d, i) => `<line x1="${cx}" y1="${cy}" x2="${yer[i].x}" y2="${yer[i].y}" class="hr-kol"/>`).join("")}
        <circle cx="${cx}" cy="${cy}" r="${Math.min(74, 34 + h.merkez.length * 3)}" class="hr-merkez"/><text x="${cx}" y="${cy + 8}" text-anchor="middle" class="hr-merkez-ad">${e_(kisa(h.merkez, 14))}</text>
        ${h.dugumler.map((d, i) => dugum({ ...d, i })).join("")}</svg>
      <details class="kesif-tablo"><summary>Liste olarak göster</summary><ul class="kesif-liste">${h.dugumler.map(d => `<li><a href="${B.bag(d.ad)}">${e_(d.ad)}</a> ${d.osmanli ? `<span class="arap">${e_(d.osmanli)}</span>` : ""} <span>${d.tip === "birlikte" ? `${B.sayi(d.sayi)} beyit` : d.tip}</span></li>`).join("")}</ul></details>
    </section>`;
  }

  // Üstüne gelinen ya da odaklanılan öğenin açıklaması
  function ipucuKur() {
    const k = document.createElement("div");
    k.className = "ipucu"; k.hidden = true; k.setAttribute("role", "tooltip");
    document.body.append(k);
    const goster = o => {
      const h = o.target.closest?.("[data-ipucu]");
      if (!h) { k.hidden = true; return; }
      k.textContent = h.dataset.ipucu;
      k.hidden = false;
      const r = h.getBoundingClientRect(), b = k.getBoundingClientRect();
      k.style.left = Math.max(8, Math.min(innerWidth - b.width - 8, r.left + r.width / 2 - b.width / 2)) + "px";
      k.style.top = (r.top - b.height - 8 > 8 ? r.top - b.height - 8 : r.bottom + 8) + "px";
    };
    document.addEventListener("mouseover", goster);
    document.addEventListener("focusin", goster);
    document.addEventListener("scroll", () => { k.hidden = true; }, true);
    window.addEventListener("hashchange", () => { k.hidden = true; });
  }

  // ---------- Seslendirme (Windows'un Türkçe sesiyle; ses yüklü değilse düğme görünmez) ----------
  const turkceSes = () => (window.speechSynthesis?.getVoices() || []).find(v => /^tr\b/i.test(v.lang));
  function sesTusu(metin) {
    const baslik = $(".madde-ust h1");
    if (!baslik || !window.speechSynthesis) return;
    const ekle = () => {
      if (!turkceSes() || !document.contains(baslik) || $("#sesTus")) return;
      baslik.insertAdjacentHTML("beforeend", ` <button type="button" class="yuvarlak" id="sesTus" title="Seslendir" aria-label="${e_(metin)} kelimesini seslendir">
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M4 9v6h4l5 4V5L8 9z" fill="currentColor"/><path d="M16 9a4 4 0 0 1 0 6M18.5 6.5a8 8 0 0 1 0 11"/></svg></button>`);
      $("#sesTus").onclick = () => {
        const s = new SpeechSynthesisUtterance(metin);
        s.voice = turkceSes(); s.lang = "tr-TR"; s.rate = 0.85;
        speechSynthesis.cancel();
        speechSynthesis.speak(s);
      };
    };
    ekle();
    speechSynthesis.addEventListener?.("voiceschanged", ekle, { once: true });
  }

  // ---------- Madde sayfası ----------
  function madde(m) {
    sesTusu(m.baslik);
    const eylem = $(".madde-eylemler"), hedef = $("#tanikBolum");
    const k = m.kayitlar.find(x => x.anlamlar.length && x.aciklama_dili === "tr") || m.kayitlar.find(x => x.anlamlar.length);
    if (eylem && k) {
      eylem.insertAdjacentHTML("beforeend", `<button class="tus" id="kartTus" type="button" title="Kelimeyi paylaşılabilir bir görsele dönüştür">Kart yap</button>`);
      $("#kartTus").onclick = () => kartAc({ ust: m.baslik, govde: [k.anlamlar[0].metin], arap: m.kayitlar.map(x => x.osmanli).find(Boolean) || "", alt: k.kaynak_kisa || k.kaynak_ad, ad: m.baslik });
    }
    if (!hedef || m.baslik.trim().includes(" ")) return;
    hedef.insertAdjacentHTML("beforebegin", `<div id="kesifYeri"></div>`);
    const yeri = $("#kesifYeri");
    Promise.all([B.api("yolculuk", { b: m.baslik }), B.api("harita", { b: m.baslik })]).then(([y, h]) => {
      if (document.contains(yeri)) yeri.innerHTML = (y ? yolculukHTML(y) : "") + (h ? haritaHTML(h) : "");
    }).catch(() => yeri.remove());  // ek bölüm: gelmezse madde eksiksiz görünmeye devam eder
  }

  // ---------- Yazar sayfası: söz varlığı ----------
  const KOKEN = [["T", "Türkçe"], ["Fa", "Farsça"], ["Ar", "Arapça"]];
  function yazar(y) {
    const once = [...document.querySelectorAll(".madde-bolum")][1];
    if (!once || !y.metin_sayisi) return;
    B.api("soz_varligi", { id: y.id }).then(s => {
      if (!s || !document.contains(once)) return;
      const ad = y.gorunen || y.ad;
      const serit = (etiket, k) => `<div class="sv-satir"><span>${etiket}</span><div class="sv-serit">${KOKEN.map(([t, a]) => `<i class="sv-${t}" style="flex:${k[t]}" data-ipucu="${a}: %${ondalik(k[t])}" tabindex="0">${k[t] >= 9 ? `%${Math.round(k[t])}` : ""}</i>`).join("")}</div></div>`;
      const cipler = l => l.map(x => `<a class="tanik-cip" href="${B.bag(x.ad)}" title="${e_(x.anlam || "")}">${e_(x.ad)} <small>${x.sayi}</small></a>`).join("");
      const enV = s.vezinler ? Math.max(...s.vezinler.liste.map(v => v.sayi)) : 1;
      once.insertAdjacentHTML("afterend", `<div class="madde-bolum kesif" id="sozVarligi"><h3>Söz Varlığı</h3>
        <p class="kesif-aciklama">Derlemdeki metinlerinde sözlükle eşleşen ${B.sayi(s.kelime)} kelime sayıldı; ${B.sayi(s.farkli)} ayrı kelime kullanmış.</p>
        ${s.koken && s.koken_genel ? `<h4>Kelimelerinin kökeni</h4>${serit(e_(ad), s.koken)}${serit(`${e_(s.gelenek === "Yeni" ? "Yeni edebiyat" : s.gelenek)} ortalaması`, s.koken_genel)}
          <div class="hr-lejant">${KOKEN.map(([t, a]) => `<span><i class="sv-kare sv-${t}"></i> ${a}</span>`).join("")}</div>` : ""}
        ${s.ayirt.length >= 4 ? `<h4>Ona özgü kelimeler</h4><p class="yontem-notu">Bütün derleme göre belirgin biçimde sık kullandıkları.</p><p class="kesif-cipler">${cipler(s.ayirt)}</p>` : ""}
        ${s.yalniz.length >= 3 ? `<h4>Derlemde yalnız onda geçenler</h4><p class="kesif-cipler">${cipler(s.yalniz)}</p>` : ""}
        ${s.vezinler ? `<h4>Ölçüleri</h4><div class="sv-vezin">${s.vezinler.liste.map(v => `<span>${e_(v.ad)}</span><div><i style="width:${Math.round(v.sayi / enV * 100)}%"></i><b>${v.sayi}</b></div>`).join("")}</div>
          <p class="yontem-notu">${s.vezinler.siir} metnin ilk dizeleri kurallarla ölçüldü; şiir sayısıdır.</p>` : ""}
        ${s.yakin.length ? `<h4>Söz varlığı en yakın şairler</h4><p class="kesif-cipler">${s.yakin.map(x => `<a class="tanik-cip" href="#/yazar/${encodeURIComponent(x.id)}">${e_(x.ad)}${x.yy ? ` <small>${ROMA[x.yy]}. yy</small>` : ""}</a>`).join("")}</p>` : ""}
      </div>`);
    }).catch(() => {});
  }

  // ---------- Paylaşım kartı ----------
  const TEMA = {
    kagit: { ad: "Kâğıt", zemin: ["#fbf4e2", "#efdfb9"], yazi: "#3a2716", soluk: "#6e5638", altin: "#b08a3e", vurgu: "#7a2e2a", arap: "#24365c" },
    lacivert: { ad: "Lacivert", zemin: ["#2b4070", "#17233f"], yazi: "#f6ead0", soluk: "#cdbb93", altin: "#d9b96a", vurgu: "#f0d28c", arap: "#f6ead0" },
    bordo: { ad: "Bordo", zemin: ["#7a2e2a", "#471815"], yazi: "#fbeecd", soluk: "#e0c39a", altin: "#d9b96a", vurgu: "#f4d88f", arap: "#fbeecd" }
  };
  const BOYUT = { kare: ["Kare", 1080, 1080], dikey: ["Hikâye", 1080, 1920], yatay: ["Yatay", 1600, 900] };
  const kartSec = { tema: "kagit", boyut: "kare" };

  function satirlaraBol(c, metin, en) {
    const out = [];
    let s = "";
    for (const k of metin.split(/\s+/)) {
      const d = s ? s + " " + k : k;
      if (c.measureText(d).width > en && s) { out.push(s); s = k; } else s = d;
    }
    return s ? [...out, s] : out;
  }

  // İçeriği sığana dek küçülterek dizer; her parça {yazi, font, renk, ara, rtl}
  function kartYerlestir(c, v, t, en, boy) {
    for (let o = 1.6; o > 0.3; o -= 0.05) {
      const p = [];
      const ekle = (metinler, font, px, renk, aralik, rtl) => {
        c.font = font.replace("PX", Math.round(px * o));
        for (const m of metinler) for (const s of satirlaraBol(c, m, en)) p.push({ yazi: s, font: c.font, renk, boy: px * o * aralik, rtl, en: c.measureText(s).width });
      };
      if (v.ust) { ekle([v.ust], `600 PXpx "EB Garamond"`, 92, t.vurgu, 1.15); }
      if (v.arap) { ekle(v.arap.split("\n"), `PXpx "Amiri"`, v.ust ? 84 : 76, t.arap, 1.75, true); }
      if ((v.ust || v.arap) && v.govde.length) p.push({ boy: 26 * o });
      ekle(v.govde, `${v.ust ? "" : "italic "}400 PXpx "EB Garamond"`, v.ust ? 46 : 58, t.yazi, 1.45);
      if (v.alt) { p.push({ boy: 34 * o }); ekle(["— " + v.alt], `400 PXpx "EB Garamond"`, 36, t.soluk, 1.4); }
      const toplam = p.reduce((a, x) => a + x.boy, 0);
      if (toplam <= boy && p.every(x => !x.en || x.en <= en + 1)) return { p, toplam };
    }
    return { p: [], toplam: 0 };
  }

  async function kartCiz(tuval, v) {
    const t = TEMA[kartSec.tema], [, G, Y] = BOYUT[kartSec.boyut];
    await Promise.all([`600 90px "EB Garamond"`, `400 40px "EB Garamond"`, `italic 400 50px "EB Garamond"`, `700 40px "Cinzel Decorative"`].map(f => document.fonts.load(f, "Aşğıİöüçâîû"))
      .concat(document.fonts.load(`80px "Amiri"`, "ابجد")));
    tuval.width = G; tuval.height = Y;
    const c = tuval.getContext("2d");
    const z = c.createRadialGradient(G / 2, Y / 2, 60, G / 2, Y / 2, Math.hypot(G, Y) / 1.7);
    z.addColorStop(0, t.zemin[0]); z.addColorStop(1, t.zemin[1]);
    c.fillStyle = z; c.fillRect(0, 0, G, Y);
    // Tezhip çerçeve: çift çizgi ve köşe motifleri
    c.strokeStyle = t.altin;
    c.lineWidth = 5; c.strokeRect(42, 42, G - 84, Y - 84);
    c.lineWidth = 1.5; c.strokeRect(58, 58, G - 116, Y - 116);
    const motif = (x, y, r) => {
      c.save(); c.translate(x, y); c.rotate(Math.PI / 4);
      c.fillStyle = t.altin; c.fillRect(-r, -r, 2 * r, 2 * r);
      c.fillStyle = t.vurgu; c.fillRect(-r / 2.4, -r / 2.4, r / 1.2, r / 1.2); c.restore();
    };
    [[50, 50], [G - 50, 50], [50, Y - 50], [G - 50, Y - 50]].forEach(([x, y]) => motif(x, y, 17));
    for (const x of [-1, 0, 1]) { motif(G / 2 + x * 34, 50, x ? 6 : 10); motif(G / 2 + x * 34, Y - 50, x ? 6 : 10); }
    const alan = Y - 330, { p, toplam } = kartYerlestir(c, v, t, G - 230, alan);
    let y = 135 + (alan - toplam) / 2;
    c.textAlign = "center"; c.textBaseline = "alphabetic";
    for (const x of p) {
      y += x.boy;
      if (!x.yazi) continue;
      c.font = x.font; c.fillStyle = x.renk; c.direction = x.rtl ? "rtl" : "ltr";
      c.fillText(x.yazi, G / 2, y - x.boy * (x.rtl ? 0.36 : 0.28));
    }
    c.direction = "ltr"; c.font = `700 40px "Cinzel Decorative"`; c.fillStyle = t.vurgu;
    c.fillText("Bengü", G / 2, Y - 128);
    c.font = `italic 400 24px "EB Garamond"`; c.fillStyle = t.soluk;
    c.fillText("Türkçenin Ebedî Sözlüğü", G / 2, Y - 92);
  }

  function kartAc(v) {
    const d = document.createElement("dialog");
    d.className = "kart-pencere";
    const secim = (ad, l) => `<div class="kart-secim" role="group" aria-label="${ad}">${Object.entries(l).map(([k, x]) => `<button type="button" class="tanik-cip ${kartSec[ad] === k ? "aktif" : ""}" data-ad="${ad}" data-k="${k}">${x.ad || x[0]}</button>`).join("")}</div>`;
    d.innerHTML = `<div class="kart-ust"><h3>Paylaşım kartı</h3><button type="button" class="yuvarlak" data-kapat aria-label="Kapat">×</button></div>
      <canvas aria-label="Kartın önizlemesi"></canvas>
      <div class="kart-ayar">${secim("tema", TEMA)}${secim("boyut", BOYUT)}</div>
      <div class="calisma-tuslar"><button type="button" class="tus dolu" data-indir>PNG olarak indir</button>${window.BenguTelefon ? `<button type="button" class="tus" data-paylas>Paylaş</button>` : ""}<button type="button" class="tus" data-kopya>Panoya kopyala</button></div>`;
    document.body.append(d);
    const tuval = $("canvas", d), ciz = () => kartCiz(tuval, v).catch(e => B.bildir("Kart çizilemedi: " + e.message));
    const blob = () => new Promise(c => tuval.toBlob(c, "image/png"));
    d.addEventListener("click", o => {
      const t = o.target;
      if (t === d || t.closest("[data-kapat]")) return d.close();
      if (t.dataset.ad) {
        kartSec[t.dataset.ad] = t.dataset.k;
        t.parentElement.querySelectorAll("button").forEach(b => b.classList.toggle("aktif", b === t));
        ciz();
      }
      if (t.closest("[data-indir]")) blob().then(b => B.indir(`bengu-${B.sade(v.ad || "kart").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 40) || "kart"}.png`, b, "image/png"));
      if (t.closest("[data-paylas]")) blob().then(window.BenguAndroid.resimPaylas);
      if (t.closest("[data-kopya]")) navigator.clipboard.write([new ClipboardItem({ "image/png": blob() })])
        .then(() => B.bildir("Kart panoya kopyalandı."), () => B.bildir("Panoya kopyalanamadı; indirmeyi deneyin."));
    });
    d.addEventListener("close", () => d.remove());
    window.addEventListener("hashchange", () => d.open && d.close(), { once: true });
    d.showModal();
    ciz();
  }
  window.BenguKart = { ac: kartAc };

  // Tanık satırlarındaki "Kart" düğmesi: beyti ve künyesini sayfadan alır
  function tanikKarti(tus) {
    const k = tus.closest(".tanik, .kart");
    const dizeler = [...k.querySelectorAll(".beyit .misra")].map(x => x.textContent.trim()).filter(Boolean);
    const kunye = (k.querySelector(".kaynak-kunye > span, .kaynak-satir")?.cloneNode(true));
    kunye?.querySelectorAll(".rozet, button").forEach(x => x.remove());
    kartAc({ ust: "", govde: dizeler, arap: "", alt: kunye?.textContent.replace(/\s+/g, " ").trim().replace(/[,\s]+$/, "") || "", ad: dizeler[0] || "beyit" });
  }

  function anaSayfa() {
    const beyit = [...document.querySelectorAll(".kart .beyit")].map(b => b.closest(".kart")).find(k => /Günün Beyti/.test(k.textContent));
    beyit?.insertAdjacentHTML("beforeend", `<p class="kart-tus-satir"><button type="button" class="tus kucuk" data-kart>Kart yap</button></p>`);
  }

  window.BenguEk.ekle({
    baslat(b) {
      B = b;
      ipucuKur();
      window.speechSynthesis?.getVoices();  // ses listesi ilk çağrıdan sonra dolar
      document.addEventListener("click", o => { const t = o.target.closest?.("[data-kart]"); if (t) tanikKarti(t); });
    }, madde, yazar, anaSayfa
  });
})();
