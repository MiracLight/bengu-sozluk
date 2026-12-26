// Bengü — arayüz mantığı (veriyi yerel sunucunun /api uçlarından okur)
(function () {
  "use strict";

  const $ = (s, k = document) => k.querySelector(s);
  const icerik = $("#icerik");

  // ---------- Yardımcılar ----------
  const kacis = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const sayi = n => Number(n).toLocaleString("tr-TR");
  const bag = b => "#/madde/" + encodeURIComponent(b);

  // Yerel sunucuya ulaşılamazsa tarayıcı yalnız "Failed to fetch" der. Kısa kesintilerde (sunucu meşgul,
  // bilgisayar uykudan yeni döndü) birkaç kez yeniden dener; olmazsa anlaşılır bir hata verir.
  const BAGLANTI_HATASI = "Bengü'nün bilgisayarınızda çalışan sunucusuna ulaşılamadı.";
  const bekle = ms => new Promise(c => setTimeout(c, ms));
  async function getir(adres, secenek) {
    for (const ara of [0, 700, 2000]) {
      if (ara) await bekle(ara);
      try { return await fetch(adres, secenek); }
      catch (e) { if (e.name === "AbortError") throw e; }
    }
    const e = new Error(BAGLANTI_HATASI);
    e.baglanti = true;
    throw e;
  }

  async function api(yol, p = {}) {
    const qs = new URLSearchParams(Object.entries(p).filter(([, v]) => v !== "" && v != null)).toString();
    const r = await getir(`/api/${yol}${qs ? "?" + qs : ""}`);
    if (r.status === 404) return null;
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).hata || r.statusText);
    return r.json();
  }

  function bildir(metin) {
    const b = $("#bildirim");
    b.textContent = metin;
    b.classList.add("goster");
    clearTimeout(bildir.t);
    bildir.t = setTimeout(() => b.classList.remove("goster"), 3200);
  }

  const depo = {
    al(k, v) { try { return JSON.parse(localStorage.getItem(k)) ?? v; } catch { return v; } },
    koy(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* yoksay */ } }
  };
  const defter = () => depo.al("bengu-defter2", []);

  // Görünüm ayarları: yalnız bu bilgisayarda (tarayıcı deposu) tutulur
  const GORUNUM_VARS = { yazi: "normal", arap: true, gokturk: true, ingilizce: true, yonlendir: true };
  const gorunum = () => ({ ...GORUNUM_VARS, ...depo.al("bengu-gorunum", {}) });
  function gorunumUygula() {
    const g = gorunum(), kok = document.documentElement.classList;
    kok.remove("yazi-buyuk", "yazi-cokbuyuk");
    if (g.yazi !== "normal") kok.add("yazi-" + g.yazi);
    kok.toggle("arap-gizli", !g.arap);
    kok.toggle("gokturk-gizli", !g.gokturk);
    kok.toggle("ing-gizli", !g.ingilizce);
  }
  gorunumUygula();

  const rozetKoken = k => k ? `<span class="rozet ${kacis(k)}">${kacis(KOKENLER[k] || k)}</span>` : "";
  const rozetTur = t => `<span class="rozet tur">${kacis(t)}</span>`;
  const rozetDil = d => d && d !== "tr" ? `<span class="rozet dil">${kacis(DILLER[d])}</span>` : "";
  const rozetDonem = ds => (ds || []).filter(d => DONEMLER[d]).map(d => `<span class="rozet donem">${DONEMLER[d].ad}</span>`).join("");
  const beyitHTML = metin => kacis(metin).split(" / ").map(m => `<span class="misra">${m}</span>`).join("");
  const yazarBag = (ad, id) => id ? `<a class="yazar-bag" href="#/yazar/${kacis(id)}">${kacis(ad)}</a>` : kacis(ad);
  const yukleniyor = () => { icerik.innerHTML = `<p class="bos" style="text-align:center">Yükleniyor…</p>`; };
  const hata = e => {
    const baglanti = e?.baglanti || e instanceof TypeError && /fetch|network|load failed/i.test(e.message);
    icerik.innerHTML = baglanti ? `<div class="bos" style="text-align:center">
        <p>${BAGLANTI_HATASI}</p>
        <p style="font-size:15px">Pencere uzun süre arka planda kaldıysa ya da bilgisayar uykudan döndüyse Bengü kapanmış olabilir.
          Önce yeniden deneyin; olmazsa bu pencereyi kapatıp Bengü'yü yeniden açın.</p>
        <p><button class="tus dolu" type="button" id="hataYeniden">Yeniden dene</button></p></div>`
      : `<p class="bos" style="text-align:center">Bir sorun oluştu: ${kacis(e?.message)}</p>`;
    $("#hataYeniden")?.addEventListener("click", () => yonlendir());
  };

  // Künye: derleme tanıklarında yazar/eser/yüzyıl; Vikisözlük örneklerinde ham "ref"
  function kunye(o, baglantili = true) {
    if (o.yuzyil || o.yazar_id) return `${baglantili ? yazarBag(o.yazar, o.yazar_id) : kacis(o.yazar)}, <i>${kacis(o.eser)}</i>${o.yuzyil ? ", " + kacis(o.yuzyil) : ""}`;
    return kacis(o.ref || o.yazar || "");
  }

  // ---------- Ana sayfa ----------
  async function anaSayfa() {
    yukleniyor();
    const [g, ist] = await Promise.all([api("gunun"), api("istatistik")]);
    const tarih = new Date().toLocaleDateString("tr-TR", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
    const k = g.kelime?.kayitlar.find(x => x.tur !== "özel ad") || g.kelime?.kayitlar[0];
    const kTanik = g.kelime?.kayitlar.flatMap(x => x.ornekler)[0];
    const yazilis = g.kelime ? [...new Set(g.kelime.kayitlar.map(x => x.osmanli).filter(Boolean))][0] : null;

    icerik.innerHTML = `
      <section class="karsilama">
        <svg class="besmele-motif" viewBox="0 0 120 24" aria-hidden="true"><path d="M0 12h44M76 12h44" stroke="#b08a3e"/><path d="M60 2l8 10-8 10-8-10z" fill="#7a2e2a"/><circle cx="48" cy="12" r="3" fill="#b08a3e"/><circle cx="72" cy="12" r="3" fill="#b08a3e"/></svg>
        <div class="tarih">${tarih}</div>
        <div class="sayaclar">${sayi(ist.baslik)} madde başı · ${sayi(ist.deyim)} deyim · ${sayi(ist.atasozu)} atasözü · ${sayi(ist.osmanli)} Arap harfli yazılış · ${sayi(ist.ornek)} örnek cümle · ${sayi(ist.eser)} edebî metinden ${sayi(ist.satir)} tanık satırı</div>
      </section>

      <h2 class="bolum-baslik">Günün Seçkileri</h2>
      <div class="izgara">
        ${k ? `<article class="kart suslu gunun-kelimesi k-8">
          <div class="etiket">Günün Kelimesi</div>
          <h2>${kacis(g.kelime.baslik)}</h2>
          <div class="yazilislar">
            ${yazilis ? `<span class="arap">${kacis(yazilis)}</span>` : ""}
            ${k.ceviri ? `<span class="ceviri">${kacis(k.ceviri)}</span>` : ""}
            ${rozetKoken(k.koken)} ${rozetDonem(k.donem)}
          </div>
          <p>${kacis(k.anlamlar[0]?.metin)}</p>
          ${kTanik ? `<div class="beyit" style="text-align:left;font-size:19px">${beyitHTML(kTanik.metin)}</div>
          <div class="kaynak-satir" style="text-align:left">${kunye(kTanik)}</div>` : ""}
          <a class="devam" href="${bag(g.kelime.baslik)}">Maddenin tamamı →</a>
        </article>` : ""}

        <article class="kart k-4">
          ${g.deyim ? `<div class="etiket">Günün Deyimi</div>
          <h3><a href="${bag(g.deyim.baslik)}">${kacis(g.deyim.baslik)}</a></h3>
          <p>${kacis(g.deyim.anlam)}</p>` : ""}
          <hr style="border:0;border-top:1px dashed var(--cizgi);margin:16px 0">
          ${g.atasozu ? `<div class="etiket">Günün Atasözü</div>
          <h3><a href="${bag(g.atasozu.baslik)}">${kacis(g.atasozu.baslik)}</a></h3>
          <p>${kacis(g.atasozu.anlam)}</p>` : ""}
        </article>

        ${g.beyit ? `<article class="kart suslu k-8">
          <div class="etiket">Günün Beyti</div>
          <div class="beyit">${beyitHTML(g.beyit.metin)}</div>
          <div class="kaynak-satir">${g.beyit.metin_id ? `${yazarBag(g.beyit.yazar, g.beyit.yazar_id)}, <a href="#/metin/${g.beyit.metin_id}"><i>${kacis(g.beyit.eser)}</i></a>` : kunye(g.beyit)}</div>
          ${g.beyit.aciklama ? `<p class="kaynak-satir" style="font-style:italic">${kacis(g.beyit.aciklama)}</p>` : ""}
        </article>` : ""}

        ${g.sanat ? `<article class="kart k-4">
          <div class="etiket">Günün Edebî Sanatı</div>
          <h3><a href="${bag(g.sanat.baslik)}">${kacis(g.sanat.baslik)}</a> <span class="arap" style="font-size:22px">${kacis(g.sanat.osmanli)}</span></h3>
          <p style="font-size:16px">${kacis(g.sanat.anlam)}</p>
        </article>` : ""}
      </div>

      <h2 class="bolum-baslik">Rastgele Bir Osmanlıca Kelime</h2>
      <section class="kart suslu rastgele-osm" id="rastgeleOsm" aria-live="polite">
        <p class="bos" style="text-align:center;margin:0">Yükleniyor…</p>
      </section>

      <section class="kart rehber-cagri">
        <div><div class="etiket">Rehber ✦</div><h3 style="margin:2px 0">Sorunuzu kendi cümlenizle sorun</h3></div>
        <div class="ornek-kelimeler" style="margin:0">${REHBER_ORNEK.slice(0, 5).map(o => `<a href="#/rehber/${encodeURIComponent(o)}">${kacis(o)}</a>`).join("")}</div>
      </section>

      <h2 class="bolum-baslik">Dönemlere Göre Gezin</h2>
      <nav class="donem-seridi">
        ${Object.entries(DONEMLER).map(([k, d]) => `<a href="#/donem/${k}"><b>${d.ad}</b><span>${d.aralik} · ${sayi(ist.donem[k] || 0)} kayıt</span></a>`).join("")}
      </nav>`;
    rastgeleOsmanlica();
    window.BenguEk?.anaSayfa();
  }

  // Rastgele Osmanlıca kelime: Arap harfli yazılışı, kökeni ve anlamıyla; "Yeni kelime" ile sayfa yenilenmeden değişir.
  // Son gösterilenler sunucuya bildirilir ki aynı kelime art arda gelmesin.
  const osmGosterilen = [];
  async function rastgeleOsmanlica() {
    const kutu = $("#rastgeleOsm");
    if (!kutu) return;
    kutu.classList.add("yenileniyor");
    let k;
    try {
      k = await api("rastgele_osmanlica", { haric: osmGosterilen.join(",") });
    } catch (e) {
      kutu.innerHTML = `<p class="bos" style="text-align:center;margin:0">Kelime getirilemedi: ${kacis(e.message)}</p>`;
      return;
    } finally {
      kutu.classList.remove("yenileniyor");
    }
    if (!k || !document.body.contains(kutu)) return;
    osmGosterilen.push(k.baslik);
    if (osmGosterilen.length > 20) osmGosterilen.shift();
    kutu.innerHTML = `
      <div class="osm-levha"><span class="arap" lang="ota-Arab">${kacis(k.osmanli)}</span></div>
      <div class="osm-govde">
        <h2><a href="${bag(k.baslik)}">${kacis(k.baslik)}</a></h2>
        <div class="osm-rozetler">${rozetKoken(k.koken)}</div>
        ${k.anlamlar.length > 1 ? `<ol class="osm-anlamlar">${k.anlamlar.map(a => `<li>${kacis(a)}</li>`).join("")}</ol>`
          : `<p class="osm-anlamlar tek">${kacis(k.anlamlar[0])}</p>`}
        <div class="osm-alt">
          <button type="button" class="tus dolu" id="osmYeni" title="Başka bir kelime göster">↻ Yeni kelime</button>
          <button type="button" class="tus" id="osmKopya" title="Kelimeyi, yazılışını ve anlamını kopyala">Kopyala</button>
          <a class="devam" href="${bag(k.baslik)}">Maddenin tamamı →</a>
          <span class="osm-kaynak">${kacis(k.kaynak)} · ${sayi(k.toplam)} kelimelik seçkiden</span>
        </div>
      </div>`;
    $("#osmYeni").onclick = rastgeleOsmanlica;
    $("#osmKopya").onclick = () => kopyalaMetin(`${k.baslik} (${k.osmanli}): ${k.anlamlar.join("; ")}`);
  }

  // ---------- Arama ----------
  async function sonucSayfasi(sorgu, sec = {}, sayfa = 1, ekle = false) {
    if (!ekle) yukleniyor();
    const p = { q: sorgu, sayfa };
    for (const ad of ["donem", "koken", "tur", "dil", "kaynak"]) p[ad] = (sec[ad] || []).join(",");
    const r = await api("ara", p);

    const kart = g => {
      const k = g.kayitlar[0];
      const osm = g.kayitlar.map(x => x.osmanli).find(Boolean);
      const eski = g.kayitlar.map(x => x.eski_yazi).find(Boolean);
      const kaynakSay = new Set(g.kayitlar.map(x => x.kaynak_id)).size;
      const kn = g.kayitlar.map(x => x.kunye).find(Boolean);
      const [yz, es, yy] = (kn || "||").split("|");
      const ingSonuc = g.kayitlar.every(x => x.aciklama_dili === "en");
      return `<a class="sonuc kart${ingSonuc ? " ing-sonuc" : ""}" href="${bag(g.baslik)}">
        <h3>${kacis(g.baslik)} ${osm ? `<span class="arap">${kacis(osm)}</span>` : ""} ${eski ? `<span class="gokturk">${kacis(eski)}</span>` : ""}
          <span>${rozetTur(k.tur)}${rozetKoken(k.koken)}${rozetDil(k.dil)}</span></h3>
        <p>${kacis(k.anlam)}${k.aciklama_dili === "en" ? ` <span class="ing">(İng.)</span>` : ""}</p>
        <p class="sonuc-alt">${kn ? `${kacis(yz)}${es ? `, <i>${kacis(es)}</i>` : ""}${yy ? ", " + kacis(yy) : ""} · ` : ""}${kaynakSay} kaynak${g.kayitlar.length > 1 ? `, ${g.kayitlar.length} kayıt` : ""}</p>
      </a>`;
    };

    if (ekle) {
      $("#dahaTus")?.remove();
      $("#sonucListe").insertAdjacentHTML("beforeend", r.sonuclar.map(kart).join("") + dahaTus(r));
      return;
    }
    const kutu = (ad, deger, etiket) => `<label><input type="checkbox" name="${ad}" value="${kacis(deger)}" ${(sec[ad] || []).includes(deger) ? "checked" : ""}> ${kacis(etiket)}</label>`;
    icerik.innerHTML = `
      <div class="sonuc-duzen">
        <aside class="suzgec kart" id="suzgec">
          <h4>Dönem</h4>${Object.entries(DONEMLER).map(([k, d]) => kutu("donem", k, d.ad)).join("")}
          <h4>Dil</h4>${Object.entries(DILLER).map(([k, d]) => kutu("dil", k, d)).join("")}
          <h4>Köken</h4>${Object.entries(KOKENLER).map(([k, d]) => kutu("koken", k, d)).join("")}
          <h4>Tür</h4>${TURLER.map(t => kutu("tur", t, t[0].toLocaleUpperCase("tr") + t.slice(1))).join("")}
          <h4>Kaynak</h4>${kutu("kaynak", "bengu", "Bengü derlemesi")}${kutu("kaynak", "trwikt", "Türkçe Vikisözlük")}${kutu("kaynak", "enwikt-ota", "Wiktionary (Osmanlıca)")}${kutu("kaynak", "enwikt-otk", "Wiktionary (Eski Türkçe)")}${kutu("kaynak", "enwikt-tr", "Wiktionary (Türkçe)")}${kutu("kaynak", "vikisoz", "Vikisöz")}${kutu("kaynak", "redhouse1890", "Redhouse 1890")}${kutu("kaynak", "kanar", "Kanar")}${kutu("kaynak", "devellioglu-tanim", "Devellioğlu")}${kutu("kaynak", "devellioglu", "Devellioğlu (yalnız başlık)")}
        </aside>
        <section>
          <p class="sonuc-bilgi">“${kacis(sorgu)}” için ${sayi(r.toplam)} madde başı</p>
          ${r.kok ? `<div class="kok-notu">Aradığınız “<b>${kacis(r.kok.sorgu)}</b>” kelimesinin ${r.kok.yol === "çekim" ? "sözlük biçimi" : "kökü"} <a href="${bag(r.kok.madde)}"><b>${kacis(r.kok.madde)}</b></a> olarak bulundu.</div>` : ""}
          ${eserKartlari(r.eserler)}
          <div id="sonucListe">${r.sonuclar.length ? r.sonuclar.map(kart).join("") + dahaTus(r)
            : `<p class="bos">Bu aramaya uygun madde bulunamadı. <a href="#/rehber/${encodeURIComponent(sorgu)}">Rehber'e sorun</a> — yarım ya da yanlış hatırlanan kelimeleri de bulabilir.</p>`}</div>
        </section>
      </div>`;

    $("#suzgec").addEventListener("change", () => {
      const yeni = {};
      for (const ad of ["donem", "koken", "tur", "dil", "kaynak"]) yeni[ad] = [...document.querySelectorAll(`#suzgec input[name="${ad}"]:checked`)].map(i => i.value);
      sonucSayfasi(sorgu, yeni).catch(hata);
    });
    aramaDurum = { sorgu, sec };
  }
  let aramaDurum = null;
  // Eser adıyla arama: derlemde tam metni olan eserler okunur; telifli eserlerin yalnız künyesi var, metni Rehber kaynağıyla bulur
  function eserKartlari(eserler) {
    if (!eserler?.length) return "";
    return `<div class="eser-kartlari">${eserler.map(e => {
      const kunye = [e.tur, e.kitap ? `<i>${kacis(e.kitap)}</i>` : "", e.yil].filter(Boolean).join(", ");
      const istek = `${e.ad} ${e.yazar || ""}${e.tur === "şiir" ? " şiiri" : ""}`.trim();
      return `<div class="eser-karti kart">
        <h4>${e.metin_id ? `<a href="#/metin/${e.metin_id}">${kacis(e.ad)}</a>` : kacis(e.ad)}
          <span class="eser-yazar">${e.yazar_id ? `<a href="#/yazar/${kacis(e.yazar_id)}">${kacis(e.yazar || e.yazar_id)}</a>` : kacis(e.yazar || "")}</span></h4>
        ${kunye ? `<p class="sonuc-alt">${kunye}</p>` : ""}${e.notu ? `<p>${kacis(e.notu)}</p>` : ""}
        <p class="sonuc-alt">${e.metin_id ? `Tam metni derlemde: <a href="#/metin/${e.metin_id}">oku</a>`
          : `Telifli eser; tam metni pakette yok. <a href="#/rehber/${encodeURIComponent(istek)}">Rehber internette kaynağıyla bulsun</a>`}</p>
      </div>`;
    }).join("")}</div>`;
  }
  icerik.addEventListener("click", e => {
    if (e.target.id !== "dahaTus" || !aramaDurum) return;
    e.target.disabled = true;
    sonucSayfasi(aramaDurum.sorgu, aramaDurum.sec, +e.target.dataset.sayfa, true).catch(hata);
  });
  const dahaTus = r => r.sayfa * r.boyut < r.toplam
    ? `<button class="tus daha-tus" id="dahaTus" data-sayfa="${r.sayfa + 1}">Daha fazla sonuç (${sayi(r.toplam - r.sayfa * r.boyut)} kaldı)</button>` : "";

  // ---------- Madde sayfası ----------
  function atif(baslik, k, o) {
    const tarih = new Date().toLocaleDateString("tr-TR");
    if (o && (o.yuzyil || o.yazar_id)) return `${o.yazar}, ${o.eser} (${o.yuzyil}); “${baslik}”, Bengü: Türkçenin Ebedî Sözlüğü, (Erişim ${tarih}).`;
    if (k.kaynak_id === "bengu") return `“${baslik}”, Bengü: Türkçenin Ebedî Sözlüğü, (Erişim ${tarih}).`;
    return `“${baslik}”, ${k.kaynak_ad} (${k.kaynak_lisans}), ${k.kaynak_url}, Bengü üzerinden, (Erişim ${tarih}).`;
  }

  async function maddeSayfasi(baslik) {
    yukleniyor();
    anlamsizCizildi = false;
    const m = await api("madde", { b: baslik });
    if (!m) {
      icerik.innerHTML = `<article class="kart suslu" style="padding:30px 36px">
        <p class="bos" style="text-align:center">“${kacis(baslik)}” sözlükte kayıtlı değil. <a href="#/ara/${encodeURIComponent(baslik)}">Bu kelimeyi arayın</a>
          ya da Rehber kaynaklarda araştırsın.</p>
        <p style="text-align:center"><button class="tus dolu" id="arastirTus" type="button">✦ Rehber araştırsın</button></p>
        <div id="arastirmaSonuc"></div></article>`;
      $("#arastirTus").onclick = () => rehberArastir(baslik, "#arastirmaSonuc");
      return;
    }
    // Türkçe açıklamalı kayıtlar her zaman önce; İngilizce açıklamalı kayıtlar ikincil. Türkçe tanım yalnız özel ad
    // kaydındaysa (Dersim: "Tunceli ilinin eski adı") o kayıt gizlenmez, en üstte gösterilir.
    const trAnlamli = k => k.aciklama_dili === "tr" && k.anlamlar.length;
    let asil = m.kayitlar.filter(k => k.tur !== "özel ad");
    let ozel = m.kayitlar.filter(k => k.tur === "özel ad");
    if (!asil.some(trAnlamli) && ozel.some(trAnlamli)) {
      asil = [...ozel.filter(trAnlamli), ...asil];
      ozel = ozel.filter(k => !trAnlamli(k));
    }
    asil = [...asil.filter(trAnlamli), ...asil.filter(k => !trAnlamli(k))];
    const ilk = asil[0] || m.kayitlar[0];
    const osm = [...new Set(m.kayitlar.map(k => k.osmanli).filter(Boolean))];
    const eski = [...new Set(m.kayitlar.map(k => k.eski_yazi).filter(Boolean))];
    const cev = [...new Set(m.kayitlar.map(k => k.ceviri).filter(Boolean))];
    const kayitli = defter().includes(m.baslik);
    const tumOrnekler = [];

    const kayitHTML = (k, ki) => {
      const ilgiliGrup = {};
      k.ilgili.forEach(i => (ilgiliGrup[i.tip] ||= []).push(i));
      return `
      <section class="kayit${k.aciklama_dili === "en" && asil.some(trAnlamli) ? " ingilizce" : ""}">
        <div class="kayit-ust">
          <span class="kayit-kaynak" title="${kacis(k.kaynak_lisans)}">${kacis(k.kaynak_ad)}</span>
          <span>${rozetTur(k.tur)}${rozetDil(k.dil)}${rozetKoken(k.koken)}${rozetDonem(k.donem)}</span>
        </div>
        ${k.koken_ayrinti ? `<p class="koken-ayr">${k.kaynak_id === "devellioglu" || k.kaynak_id === "redhouse1890" ? "Not" : "Köken"}: ${kacis(k.koken_ayrinti)}</p>` : ""}
        ${k.aciklama_dili === "en" && k.anlamlar.length ? `<p class="koken-ayr">Bu kaynaktaki açıklamalar İngilizcedir.</p>` : ""}
        ${!k.anlamlar.length ? anlamsizHTML(m) : ""}
        <ol class="anlamlar">${k.anlamlar.map(a => `<li>${a.etiket && a.etiket !== "İngilizce açıklama" ? `<span class="anlam-etiket">${kacis(a.etiket)}</span> ` : ""}${kacis(a.metin)}${a.gonderme ? `<div class="gonderme">→ ${a.gonderme.yol === "yazılış" ? "Aynı Arap harfli yazılışla " : ""}<a href="${bag(a.gonderme.baslik)}"><b>${kacis(a.gonderme.baslik)}</b></a> maddesinde: ${a.gonderme.anlamlar.map(kacis).join("; ")}</div>` : ""}
          ${k.ornekler.filter(o => o.anlam_sira === a.sira).map(o => { tumOrnekler.push([k, o]); const i = tumOrnekler.length - 1; return `
            <div class="tanik">
              <div class="beyit">${beyitHTML(o.metin)}</div>
              ${o.aciklama ? `<div class="aciklama">${kacis(o.aciklama)}</div>` : ""}
              <div class="kaynak-kunye"><span>${kunye(o)} ${o.kaynak_turu ? `<span class="rozet donem">${kacis(o.kaynak_turu)}</span>` : ""}</span>
                <button class="tus kucuk" data-atif="${i}">Atıf</button></div>
            </div>`; }).join("")}
        </li>`).join("")}</ol>
        ${Object.entries(ilgiliGrup).map(([tip, l]) => `<div class="ilgili"><b>${kacis(tip[0].toLocaleUpperCase("tr") + tip.slice(1))}:</b> ${l.map(i => i.var ? `<a href="${bag(i.baslik)}">${kacis(i.baslik)}</a>` : `<span>${kacis(i.baslik)}</span>`).join(", ")}</div>`).join("")}
      </section>`;
    };

    icerik.innerHTML = `
      <article class="kart suslu" style="padding:30px 36px">
        <div class="madde-ust">
          <div>
            <h1>${kacis(m.baslik)}</h1>
            <div style="margin-top:8px">${rozetTur(ilk.tur)}${rozetKoken(ilk.koken)}</div>
          </div>
          <div class="madde-eylemler">
            <button class="tus ${kayitli ? "dolu" : ""}" id="defterTus">${kayitli ? "★ Defterimde" : "☆ Defterime ekle"}</button>
            <button class="tus" id="atifTus">Atıf kopyala (İSNAD)</button>
            <button class="tus" id="arastirTus" title="Anlamını, kökenini ve geçtiği yerleri açık kaynaklarda araştırır">✦ Rehber araştırsın</button>
          </div>
        </div>
        <div class="madde-yazilis">
          ${osm.map(o => `<span class="arap" title="Arap harfli yazılışı">${kacis(o)}</span>`).join("")}
          ${eski.map(o => `<span class="gokturk" title="Göktürk harfleriyle">${kacis(o)}</span>`).join("")}
          ${cev.filter(c => c !== m.baslik).map(c => `<span class="ceviri" title="Çeviri yazı">${kacis(c)}</span>`).join("")}
        </div>
        ${m.yazilis?.length && asil.some(k => k.anlamlar.length) ? `<section class="kayit">${yazilisHTML(m.yazilis)}</section>` : ""}
        ${asil.map(kayitHTML).join("")}
        ${eslerHTML(m.esler)}
        ${benzerHTML(m.benzer)}
        <div id="arastirmaSonuc"></div>
        <section class="kayit tanik-bolum" id="tanikBolum">
          <div class="kayit-ust"><span class="kayit-kaynak">Edebî Metinlerde</span><span class="tanik-say" id="tanikSay"></span></div>
          <div id="tanikIcerik"><p class="bos">Tanıklar aranıyor…</p></div>
        </section>
        ${ozel.length ? `<details class="ozel-ad"><summary>Özel ad olarak kullanımı (${ozel.length})</summary>${ozel.map(kayitHTML).join("")}</details>` : ""}
        <p class="lisans-notu">Kaynaklar: ${[...new Set([...m.kayitlar, ...(m.esler || [])].map(k => `${k.kaynak_ad} (${k.kaynak_lisans})`))].map(kacis).join(" · ")}</p>
      </article>`;

    const kopyala = metin => {
      (navigator.clipboard?.writeText(metin) ?? Promise.reject()).then(
        () => bildir("Atıf panoya kopyalandı."),
        () => { window.prompt("Atıf metni:", metin); });
    };
    const ilkTanik = tumOrnekler.find(([, o]) => o.yuzyil);
    $("#atifTus").onclick = () => kopyala(atif(m.baslik, ilkTanik?.[0] || ilk, ilkTanik?.[1]));
    icerik.querySelectorAll("[data-atif]").forEach(t => t.onclick = () => { const [k, o] = tumOrnekler[+t.dataset.atif]; kopyala(atif(m.baslik, k, o)); });
    $("#defterTus").onclick = () => {
      let d = defter();
      d = d.includes(m.baslik) ? d.filter(x => x !== m.baslik) : [...d, m.baslik];
      depo.koy("bengu-defter2", d);
      bildir(d.includes(m.baslik) ? "Defterinize eklendi." : "Defterinizden çıkarıldı.");
      maddeSayfasi(baslik);
    };
    $("#rehbereSorTus")?.addEventListener("click", () => rehbereSor(m.baslik));
    $("#arastirTus").onclick = () => rehberArastir(m.baslik, "#arastirmaSonuc");
    $("#anlamsizArastirTus")?.addEventListener("click", () => rehberArastir(m.baslik, "#arastirmaSonuc"));
    $("#cevrimiciTus")?.addEventListener("click", () => cevrimiciAra(m.baslik));
    window.BenguEk?.madde(m);
    tanikYukle(m.baslik).catch(e => { $("#tanikIcerik").innerHTML = `<p class="bos">${kacis(e.baglanti ? BAGLANTI_HATASI + " Biraz sonra yeniden deneyin." : e.message)}</p>`; });
  }

  // ---------- Anlamı henüz olmayan maddeler: Rehber'e sor / Çevrimiçi ara ----------
  let anlamsizCizildi = false;
  const yazilisHTML = esler => !esler?.length ? "" : `<div class="cikarim yazilis-esi">
      <p class="yontem-notu">Bugünkü yazılışıyla olası karşılığı (sözlükteki maddesinden):</p>
      <ul class="parca-liste">${esler.map(e => `<li><a href="${bag(e.baslik)}"><b>${kacis(e.baslik)}</b></a>: ${e.anlamlar.map(kacis).join("; ")}</li>`).join("")}</ul>
    </div>`;

  // Aynı kelimenin boşluk / tire / izafet farkıyla yazılmış maddeleri (darbımesel = darb-ı mesel)
  const eslerHTML = esler => !esler?.length ? "" : `<section class="kayit esler">
      <div class="kayit-ust"><span class="kayit-kaynak">Başka yazılışla kayıtlar</span></div>
      <ul class="parca-liste">${esler.map(e => `<li><a href="${bag(e.baslik)}"><b>${kacis(e.baslik)}</b></a> <span class="rozet donem" title="${kacis(e.kaynak_lisans)}">${kacis(e.kaynak_kisa)}</span>${e.anlamlar.length
        ? ": " + e.anlamlar.map(kacis).join("; ") + (e.aciklama_dili === "en" ? ` <span class="ing">(İng.)</span>` : "")
        : ` <span class="yontem-notu">(anlam kaydı yok)</span>`}</li>`).join("")}</ul>
    </section>`;

  // Anlamı olmayan atasözü / deyime yazımı çok yakın olan söyleyiş (kendi anlamı değil, açıkça "benzer" diye gösterilir)
  const benzerHTML = benzer => !benzer?.length ? "" : `<section class="kayit esler">
      <div class="kayit-ust"><span class="kayit-kaynak">Benzer söyleyiş</span></div>
      <ul class="parca-liste">${benzer.map(b => `<li><a href="${bag(b.baslik)}"><b>${kacis(b.baslik)}</b></a>: ${b.anlamlar.map(kacis).join("; ")}</li>`).join("")}</ul>
    </section>`;

  function anlamsizHTML(m) {
    if (anlamsizCizildi) return "";
    anlamsizCizildi = true;
    return `<div class="anlamsiz-kutu">
      ${m.yazilis?.length ? yazilisHTML(m.yazilis) : m.esler?.some(e => e.anlamlar.length)
        ? `<p>Bu yazılışın anlamı ayrıca kayıtlı değil; aynı kelimenin başka yazılışla kayıtları aşağıdadır.</p>`
        : m.benzer?.length ? `<p>Bu söyleyişin anlamı ayrıca kayıtlı değil; benzer söyleyiş aşağıdadır.</p>`
        : `<p><b>Bu kelimenin anlamı henüz eklenmedi.</b> </p>`}
      <div class="anlamsiz-tuslar">
        <button class="tus dolu" id="anlamsizArastirTus" type="button">✦ Rehber araştırsın</button>
        <button class="tus" id="rehbereSorTus" type="button">Sözlükte ipucu ara</button>
        <button class="tus" id="cevrimiciTus" type="button">Çevrimiçi ara ↗</button>
      </div>
      <div id="anlamsizSonuc"></div>
    </div>`;
  }

  const cikarimHTML = c => !c?.aciklamalar?.length ? "" : `
    <div class="cikarim">
      <h4>Kanıta dayalı çıkarım</h4>
      ${c.aciklamalar.map(a => a.tip === "yazilis"
        ? `<p class="yontem-notu">Bugünkü yazılışı:</p><ul class="parca-liste">${a.esler.map(e => `<li><a href="${bag(e.baslik)}"><b>${kacis(e.baslik)}</b></a>: ${e.anlamlar.map(kacis).join("; ")}</li>`).join("")}</ul>`
        : a.tip === "parcalar"
        ? `<p class="yontem-notu">${kacis(a.baslik)}:</p><ul class="parca-liste">${a.parcalar.map(p => `<li>${p.ek ? `<i>${kacis(p.yazilan)}</i>` : `<a href="${bag(p.bicim)}"><b>${kacis(p.bicim)}</b></a>`}: ${kacis(p.anlam || "")}</li>`).join("")}</ul>`
        : a.tip === "ek"
        ? `<p><b>‑${kacis(a.ek)}</b> eki (${kacis(a.ek_aciklama)}) atılınca: <a href="${bag(a.kok.baslik)}"><b>${kacis(a.kok.baslik)}</b></a>: ${kacis(a.kok.anlam)}</p>`
        : `<p><b>${kacis(a.kalip)}</b> kalıbı (${kacis(a.kalip_aciklama)}), olası kök: <b>${kacis(a.kok)}</b>. Sözlükte aynı kökten olabilecek kelimeler:</p>
           <ul class="parca-liste">${a.akraba.map(x => `<li><a href="${bag(x.baslik)}"><b>${kacis(x.baslik)}</b></a>: ${kacis(x.anlam)}</li>`).join("")}</ul>`).join("")}
      <p class="uyari-notu">${kacis(c.not)}</p>
    </div>`;

  const cevrimiciHTML = r => {
    if (!r) return "";
    const kaynak = r.kaynaklar.map(k => `<div class="cevrimici-kaynak"><h5><a href="${kacis(k.url)}" target="_blank" rel="noopener">${kacis(k.ad)} ↗</a> <span class="rozet donem">${kacis(k.lisans)}</span>${k.bicim ? ` <span class="yontem-notu">(“${kacis(k.bicim)}” yazılışıyla)</span>` : ""}</h5>
      <ol class="anlamlar">${k.anlamlar.map(a => `<li>${a.dil ? `<span class="anlam-etiket">${kacis(a.dil)}</span> ` : ""}${kacis(a.anlam)}${k.aciklama_dili === "en" ? ` <span class="ing">(İng.)</span>` : ""}</li>`).join("")}</ol></div>`).join("");
    const rh = r.redhouse.length ? `<div class="cevrimici-kaynak"><h5>Redhouse 1890 (kamu malı), taranmış sayfa</h5>
      ${r.redhouse.map(x => `<p><a class="tus kucuk" href="${kacis(x.url)}" target="_blank" rel="noopener">Sayfa ${kacis(x.sayfa || "?")} ↗</a> <span class="ocr-alinti">${kacis(x.alinti)}</span></p>`).join("")}
      <p class="yontem-notu">Alıntı taranmış sayfanın otomatik okumasıdır; hatalı olabilir. Doğrusu için sayfa resmine bakın.</p></div>` : "";
    return `<div class="cevrimici-sonuc"><h4>Çevrimiçi kaynaklar</h4>
      ${kaynak || rh ? kaynak + rh : `<p class="bos">Açık kaynaklarda bu kelime bulunamadı.</p>`}
      <p class="yontem-notu">Telifli sözlüklerde kendiniz bakabilirsiniz: ${r.baglantilar.map(b => `<a href="${kacis(b.url)}" target="_blank" rel="noopener">${kacis(b.ad)} ↗</a>`).join(" · ")}</p>
      ${r.hatalar?.length ? `<p class="yontem-notu">Bazı kaynaklara ulaşılamadı (internet bağlantınızı denetleyin).</p>` : ""}</div>`;
  };

  async function rehbereSor(baslik) {
    const kutu = $("#anlamsizSonuc");
    kutu.innerHTML = `<p class="bos">Sözlükte ipuçları aranıyor…</p>`;
    const ilk = await api("rehbere_sor", { q: baslik, asama: "cikarim" });
    kutu.innerHTML = cikarimHTML(ilk.cikarim) + `<p class="bos" id="ikinciAsama">${navigator.onLine ? "Devam ediliyor…" : ""}</p>`;
    if (!navigator.onLine) {
      $("#ikinciAsama").textContent = ilk.cikarim.aciklamalar.length ? "" : "Sözlükte ipucu bulunamadı. İnternete bağlanınca çevrimiçi arama ya da yapay zekâ tahmini yapılabilir.";
      return;
    }
    const r = await api("rehbere_sor", { q: baslik });
    const yz = r.yapay;
    const yzHTML = !yz ? "" : yz.hata ? `<p class="bos">Yapay zekâ: ${kacis(yz.hata)} <a href="#/ayarlar">Ayarlar</a></p>`
      : `<div class="yapay-tahmin"><h4>Yapay zekâ tahmini <span class="rozet donem">${kacis(yz.saglayici)}${yz.model ? " · " + kacis(yz.model) : ""}</span></h4>
          <div class="yapay-metin">${kacis(yz.metin).replace(/\n/g, "<br>")}</div>
          <p class="uyari-notu">⚠ ${kacis(yz.uyari)}</p></div>`;
    const ayarYok = !yz && !r.cevrimici ? `<p class="yontem-notu">Çevrimiçi arama ve yapay zekâ ayarlardan kapatılmış. <a href="#/ayarlar">Ayarlar</a></p>` : "";
    kutu.innerHTML = cikarimHTML(r.cikarim) + yzHTML + cevrimiciHTML(r.cevrimici) + ayarYok +
      (!yz && r.cevrimici ? `<p class="yontem-notu">Yapay zekâ tahmini kapalı. <a href="#/ayarlar">Ayarlar</a>'dan anahtarsız ücretsiz servisi ya da kendi anahtarınızı seçebilirsiniz.</p>` : "");
  }

  // ---------- Rehber araştırması: kaynaklı, numaralı atıflı özet (yalnız yerel önbellekte saklanır) ----------
  const webRozet = x => x?.yalniz_web ? ` <span class="rozet web-rozet" title="Yalnız genel web aramasından gelen kaynağa dayanıyor; güvenilirliği düşüktür">yalnız web kaynağı</span>` : "";
  const atifNo = (r, nolar) => (nolar || []).map(n => `<a class="atif-no" href="#" data-kaynak="${n}" title="${kacis(r.kaynaklar[n - 1]?.ad || "")}">[${n}]</a>`).join("");

  const arastirmaHTML = r => {
    if (r.hata) return `<p class="bos">${kacis(r.hata)}</p>`;
    const s = r.sentez;
    const gecis = s?.gecis?.length ? s.gecis : r.gecis_dogrudan;
    const ust = `<div class="kayit-ust"><span class="kayit-kaynak">Rehber araştırması</span>
        <span>${s ? `<span class="rozet donem">${kacis(s.saglayici)}${s.model ? " · " + kacis(s.model) : ""}</span>` : ""}
        <span class="yontem-notu">${kacis(r.tarih)}${r.onbellekten ? " · bu bilgisayarda kayıtlı sonuç" : ""}</span>
        <button class="tus kucuk" id="yenidenArastir" type="button">Yeniden araştır</button></span></div>`;
    const guvenRozet = x => x?.guven ? ` <span class="rozet guven guven-${x.guven === "yüksek" ? "y" : x.guven === "orta" ? "o" : "d"}" title="Kaynaklara göre güven: sözlük ya da iki bağımsız açık kaynak → yüksek; tek açık kaynak → orta; yalnız web → düşük">güven: ${kacis(x.guven)}</span>` : "";
    const ozet = s?.ozet ? `<p class="arastirma-ozet">${kacis(s.ozet)}</p>` : "";
    const anlam = s?.anlamlar?.length ? `${ozet}<h4>Anlamı</h4><ol class="anlamlar">${s.anlamlar.map(a => `<li>${kacis(a.metin)} ${atifNo(r, a.kaynak)}${guvenRozet(a)}${webRozet(a)}${a.not ? `<div class="yontem-notu">${kacis(a.not)}</div>` : ""}</li>`).join("")}</ol>` : "";
    const koken = s?.koken ? `<p class="koken-ayr">Köken: ${kacis(s.koken.metin)} ${atifNo(r, s.koken.kaynak)}${guvenRozet(s.koken)}${webRozet(s.koken)}</p>` : "";
    const gecisH = gecis?.length ? `<h4>Geçtiği yerler</h4>${gecis.map(g => `<div class="tanik">
        <div class="beyit">${beyitHTML(g.metin)}</div>
        <div class="kaynak-kunye"><span>${g.tur ? `<span class="rozet donem">${kacis(g.tur)}</span> ` : ""}${[g.yazar, g.eser].filter(Boolean).map(kacis).join(", ")} ${atifNo(r, [g.kaynak])}${webRozet(g)}</span></div></div>`).join("")}` : "";
    const notlar = [s?.celiski ? "Kaynaklar arasında ayrılık: " + s.celiski : "", s?.not, s?.atilan ? `Kaynaklarda doğrulanamayan ${s.atilan} bilgi ya da alıntı gösterilmedi.` : "",
      r.yapay_hata].filter(Boolean).map(n => `<p class="yontem-notu">${kacis(n)}</p>`).join("");
    const kaynak = r.kaynaklar.length ? `<h4>Kaynaklar</h4><ol class="arastirma-kaynak">${r.kaynaklar.map(k => `<li id="kaynak-${k.no}">
        ${k.url ? `<a href="${kacis(k.url)}" target="_blank" rel="noopener">${kacis(k.ad)} ↗</a>` : kacis(k.ad)}
        ${k.tur === "web" ? `<span class="rozet web-rozet">web</span>` : `<span class="rozet donem">${kacis(k.lisans || "")}</span>`} <span class="yontem-notu">(erişim ${kacis(r.tarih)})</span></li>`).join("")}</ol>
      ${r.kaynaklar.some(k => k.tur === "web") ? `<p class="uyari-notu">⚠ Açık kaynaklar yetersiz kaldığı için ${kacis(r.web?.saglayici || "")} ile genel web araması yapıldı. Web sayfaları sözlük değildir; yalnız onlara dayanan bilgiler işaretlidir, güvenilirliği düşüktür.</p>` : ""}` : "";
    return `<section class="kayit arastirma">${ust}${anlam}${koken}${gecisH}${notlar}${kaynak}
      ${s ? `<p class="uyari-notu">⚠ ${kacis(r.uyari)}</p>` : ""}
      ${!r.cevrimici ? `<p class="yontem-notu">Çevrimiçi arama ayarlardan kapalı; yalnız yerel kaynaklar kullanıldı. <a href="#/ayarlar">Ayarlar</a></p>` : ""}
      ${r.hatalar?.length ? `<p class="yontem-notu">Bazı kaynaklara ulaşılamadı (internet bağlantınızı denetleyin).</p>` : ""}
      <p class="yontem-notu">Telifli sözlüklerde kendiniz bakabilirsiniz: ${r.baglantilar.map(b => `<a href="${kacis(b.url)}" target="_blank" rel="noopener">${kacis(b.ad)} ↗</a>`).join(" · ")}</p></section>`;
  };

  async function rehberArastir(baslik, secici, yenile = false) {
    const kutu = $(secici);
    if (!kutu) return;
    kutu.innerHTML = `<p class="bos">${navigator.onLine ? "Rehber kaynakları tarıyor ve özetliyor…" : "Çevrimdışı: yalnız yerel kaynaklara bakılıyor…"}</p>`;
    kutu.scrollIntoView({ behavior: "smooth", block: "nearest" });
    let r;
    try {
      r = await api("arastir", yenile ? { q: baslik, yenile: "1" } : { q: baslik });
    } catch (e) {  // sunucu hatası ya da bağlantı kopması: sayfa "taranıyor" yazısında takılı kalmasın
      kutu.innerHTML = `<p class="bos">Rehber araştırması tamamlanamadı (${kacis(e.baglanti ? BAGLANTI_HATASI : e.message || "bağlantı hatası")}). Biraz sonra yeniden deneyin.</p>`;
      return;
    }
    if (!r) { kutu.innerHTML = `<p class="bos">Rehber araştırması yanıt vermedi.</p>`; return; }
    kutu.innerHTML = arastirmaHTML(r);
    $("#yenidenArastir")?.addEventListener("click", () => rehberArastir(baslik, secici, true));
    kutu.querySelectorAll("[data-kaynak]").forEach(a => a.onclick = e => {
      e.preventDefault();
      kutu.querySelector(`#kaynak-${a.dataset.kaynak}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
    });
  }

  async function cevrimiciAra(baslik) {
    const kutu = $("#anlamsizSonuc");
    if (!navigator.onLine) { kutu.innerHTML = `<p class="bos">İnternet bağlantısı yok.</p>`; return; }
    kutu.innerHTML = `<p class="bos">Çevrimiçi kaynaklar taranıyor…</p>`;
    kutu.innerHTML = cevrimiciHTML(await api("cevrimici", { q: baslik }));
  }

  // ---------- Ayarlar ----------
  async function ayarlarSayfasi() {
    yukleniyor();
    const a = await api("ayarlar");
    const g = gorunum();
    const secim = (ad, deger, etiket, aciklama, secili) => `<label class="ayar-secim"><input type="radio" name="${ad}" value="${deger}" ${secili ? "checked" : ""}>
        <span><b>${etiket}</b><small>${aciklama}</small></span></label>`;
    icerik.innerHTML = `
      <h2 class="bolum-baslik">Ayarlar</h2>
      <section class="kart suslu ayar-kutu">
        <h3>Performans</h3>
        <div class="ayar-secimler" id="ayarPerformans">
          ${secim("performans", "hizli", "Hızlı", "Eski ya da yavaş bilgisayarlar için. Rehber yalnız sorunun doğrudan yanıtını ve kelime, karşılık, deyim özetlerini arar; uzun sorularda birden çok yolu birlikte denemez.", a.performans === "hizli")}
          ${secim("performans", "dengeli", "Dengeli (önerilen)", "Uzun ve sohbet havasındaki sorularda birden çok yolu birlikte dener; özetler 6 sonuçla gelir.", a.performans === "dengeli")}
          ${secim("performans", "tam", "Tam", "Üç kelimelik sorularda bile bütün yolları dener, özetlerde 10 sonuç gösterir. Daha isabetli, biraz daha yavaş.", a.performans === "tam")}
        </div>
        <label class="ayar-satir">Anlam modelinin kullanacağı işlemci çekirdeği
          <select id="ayarIs">
            <option value="0" ${!a.is_parcacigi ? "selected" : ""}>Otomatik</option>
            ${Array.from({ length: Math.min(a.cekirdek_sayisi || 4, 16) }, (_, i) => i + 1).map(n => `<option value="${n}" ${a.is_parcacigi === n ? "selected" : ""}>${n}</option>`).join("")}
          </select></label>
        <p class="yontem-notu">Bu bilgisayarda ${a.cekirdek_sayisi || "?"} çekirdek var.</p>
      </section>
      <section class="kart suslu ayar-kutu">
        <h3>Görünüm ve arama</h3>
        <label class="ayar-satir">Yazı boyutu
          <select id="gorYazi">
            <option value="normal" ${g.yazi === "normal" ? "selected" : ""}>Normal</option>
            <option value="buyuk" ${g.yazi === "buyuk" ? "selected" : ""}>Büyük</option>
            <option value="cokbuyuk" ${g.yazi === "cokbuyuk" ? "selected" : ""}>Çok büyük</option>
          </select></label>
        <label class="ayar-satir"><input type="checkbox" id="gorArap" ${g.arap ? "checked" : ""}> Arap harfli (Osmanlıca) yazılışı göster</label>
        <label class="ayar-satir"><input type="checkbox" id="gorGokturk" ${g.gokturk ? "checked" : ""}> Göktürk harfli yazılışı göster</label>
        <label class="ayar-satir"><input type="checkbox" id="gorIng" ${g.ingilizce ? "checked" : ""}> Arama sonuçlarında yalnız İngilizce açıklaması olan maddeleri de göster</label>
        <label class="ayar-satir"><input type="checkbox" id="gorYon" ${g.yonlendir ? "checked" : ""}> Arama kutusuna soru gibi yazılınca (ör. “sevgili için eski bir kelime”) Rehber'e gönder</label>
      </section>
      <section class="kart suslu ayar-kutu">
        <h3>Çevrimiçi arama</h3>
        <label class="ayar-satir"><input type="checkbox" id="ayarCevrimici" ${a.cevrimici ? "checked" : ""}>
          Rehber internette arayabilir (araştırma düğmeleri; çözümlemede sözlükte olmayan kelimeler ve derlemde bulunmayan dizeler kendiliğinden aranır)</label>
        <h3>Yapay zekâ tahmini (isteğe bağlı)</h3>
        <p class="yontem-notu">Anlamı olmayan kelimelerde Rehber bir dil modeline sorar: anahtar gerektirmeyen ücretsiz bir servise ya da kendi API anahtarınızla seçtiğiniz sağlayıcıya. “Rehber'e sor” ve araştırmalarda kelime ve sözlükteki ipuçları, Rehber sorunuzu anlayamazsa sorunun metni gönderilir; anahtar yalnız bu bilgisayarda saklanır.</p>
        <label class="ayar-satir">Sağlayıcı
          <select id="ayarSaglayici">
            <option value="" ${!a.saglayici ? "selected" : ""}>Kullanma</option>
            <option value="ucretsiz" ${a.saglayici === "ucretsiz" ? "selected" : ""}>Ücretsiz servis (anahtar gerekmez, önerilen)</option>
            <option value="anthropic" ${a.saglayici === "anthropic" ? "selected" : ""}>Claude (Anthropic)</option>
            <option value="openai" ${a.saglayici === "openai" ? "selected" : ""}>OpenAI uyumlu servis (Gemini, Groq, OpenRouter, kendi sunucunuz…)</option>
          </select></label>
        <label class="ayar-satir" id="anahtarSatir">API anahtarı <input type="password" id="ayarAnahtar" placeholder="${a.anahtar_var ? "Kayıtlı (değiştirmek için yeni anahtar girin)" : "Anahtarınızı yapıştırın"}" autocomplete="off"></label>
        <label class="ayar-satir" id="adresSatir">Servis adresi <input id="ayarAdres" value="${kacis(a.adres)}" placeholder="ör. https://generativelanguage.googleapis.com/v1beta/openai"></label>
        <label class="ayar-satir">Model (boş bırakılabilir) <input id="ayarModel" value="${kacis(a.model)}" placeholder="Claude için varsayılan: claude-opus-5-5"></label>
        <h3>Genel web araması (isteğe bağlı)</h3>
        <p class="yontem-notu">Rehber araştırmasında açık kaynaklar (Vikisözlük, Vikisöz, Vikikaynak) yetersiz kalırsa genel web'de de aranır. Sonuçlar ayrı ve “yalnız web kaynağı” uyarısıyla gösterilir, yalnız bu bilgisayarda saklanır. Dışarıya yalnız aranan kelime gider.</p>
        <label class="ayar-satir">Arama sağlayıcısı
          <select id="ayarWeb">
            <option value="" ${!a.web_saglayici ? "selected" : ""}>Kullanma</option>
            <option value="brave" ${a.web_saglayici === "brave" ? "selected" : ""}>Brave Search API (anahtar)</option>
            <option value="tavily" ${a.web_saglayici === "tavily" ? "selected" : ""}>Tavily (anahtar)</option>
            <option value="searxng" ${a.web_saglayici === "searxng" ? "selected" : ""}>Kendi SearXNG sunucum (adres)</option>
          </select></label>
        <label class="ayar-satir" id="webAnahtarSatir">Arama anahtarı <input type="password" id="ayarWebAnahtar" placeholder="${a.web_anahtar_var ? "Kayıtlı (değiştirmek için yeni anahtar girin)" : "Anahtarınızı yapıştırın"}" autocomplete="off"></label>
        <label class="ayar-satir" id="webAdresSatir">SearXNG adresi <input id="ayarWebAdres" value="${kacis(a.web_adres || "")}" placeholder="ör. https://searx.ornek.org"></label>
        <div class="anlamsiz-tuslar">
          <button class="tus dolu" id="ayarKaydet" type="button">Kaydet</button>
          ${a.web_anahtar_var ? `<button class="tus" id="ayarWebSil" type="button">Arama anahtarını sil</button>` : ""}
          ${a.anahtar_var ? `<button class="tus" id="ayarSil" type="button">Anahtarı sil</button>` : ""}
        </div>
      </section>`;
    const adresGoster = () => {
      const sag = $("#ayarSaglayici").value;
      $("#adresSatir").hidden = sag !== "openai";
      $("#anahtarSatir").hidden = !sag || sag === "ucretsiz";
    };
    adresGoster();
    $("#ayarSaglayici").onchange = adresGoster;
    const webGoster = () => {
      const w = $("#ayarWeb").value;
      $("#webAnahtarSatir").hidden = !["brave", "tavily"].includes(w);
      $("#webAdresSatir").hidden = w !== "searxng";
    };
    webGoster();
    $("#ayarWeb").onchange = webGoster;
    const kaydet = async ek => {
      const govde = { cevrimici: $("#ayarCevrimici").checked, saglayici: $("#ayarSaglayici").value,
        performans: document.querySelector('#ayarPerformans input:checked')?.value || "dengeli", is_parcacigi: +$("#ayarIs").value,
        adres: $("#ayarAdres").value, model: $("#ayarModel").value,
        web_saglayici: $("#ayarWeb").value, web_adres: $("#ayarWebAdres").value, ...ek };
      const anahtar = $("#ayarAnahtar").value.trim();
      if (anahtar) govde.anahtar = anahtar;
      const webAnahtar = $("#ayarWebAnahtar").value.trim();
      if (webAnahtar) govde.web_anahtar = webAnahtar;
      const r = await fetch("/api/ayarlar", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(govde) });
      bildir(r.ok ? "Ayarlar kaydedildi." : "Ayarlar kaydedilemedi.");
      ayarlarSayfasi().catch(hata);
    };
    $("#ayarKaydet").onclick = () => kaydet({});
    // Performans seçimleri anında kaydedilir; görünüm ayarları tarayıcıda tutulur
    const anlikKaydet = async () => {
      const r = await fetch("/api/ayarlar", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ performans: document.querySelector('#ayarPerformans input:checked')?.value || "dengeli", is_parcacigi: +$("#ayarIs").value }) });
      bildir(r.ok ? "Performans ayarı kaydedildi." : "Ayar kaydedilemedi.");
    };
    $("#ayarPerformans").addEventListener("change", () => anlikKaydet().catch(hata));
    $("#ayarIs").addEventListener("change", () => anlikKaydet().catch(hata));
    const gorKaydet = () => {
      depo.koy("bengu-gorunum", { yazi: $("#gorYazi").value, arap: $("#gorArap").checked, gokturk: $("#gorGokturk").checked,
        ingilizce: $("#gorIng").checked, yonlendir: $("#gorYon").checked });
      gorunumUygula();
    };
    ["#gorYazi", "#gorArap", "#gorGokturk", "#gorIng", "#gorYon"].forEach(id => $(id).addEventListener("change", gorKaydet));
    $("#ayarSil")?.addEventListener("click", () => kaydet({ anahtar_sil: true }));
    $("#ayarWebSil")?.addEventListener("click", () => kaydet({ web_anahtar_sil: true }));
  }

  // ---------- Edebî metinlerde tanıklar (Vikikaynak derlemi) ----------
  function vurgula(metin, vurgu) {
    if (!vurgu?.length) return kacis(metin);
    let out = "", i = 0;
    for (const [a, b] of vurgu) { out += kacis(metin.slice(i, a)) + `<mark>${kacis(metin.slice(a, b))}</mark>`; i = b; }
    return out + kacis(metin.slice(i));
  }

  async function tanikYukle(baslik, sec = { yazar: "", donem: "" }, sayfa = 1, ekle = false) {
    const kutu = $("#tanikIcerik");
    if (!kutu) return;
    const r = await api("tanik", { b: baslik, yazar: sec.yazar, donem: sec.donem, sayfa });
    if (!r.genel_toplam) {
      kutu.innerHTML = `<p class="bos">Bu kelime derlemdeki edebî metinlerde geçmiyor (ya da yalnız çekimli, tanınmayan bir biçimde geçiyor).</p>`;
      $("#tanikSay").textContent = "";
      return;
    }
    $("#tanikSay").textContent = `${sayi(r.genel_toplam)} satır · ${r.yazarlar.length} yazar`;
    const satirHTML = s => `
      <div class="tanik derlem">
        <div class="beyit">
          ${s.once ? `<span class="misra ${s.once_vurgu?.length ? "" : "soluk"}">${vurgula(s.once, s.once_vurgu)}</span>` : ""}
          <span class="misra">${vurgula(s.metin, s.vurgu)}</span>
          ${s.sonra ? `<span class="misra ${s.sonra_vurgu?.length ? "" : "soluk"}">${vurgula(s.sonra, s.sonra_vurgu)}</span>` : ""}
        </div>
        ${s.ceviri ? `<div class="aciklama">Türkiye Türkçesi: ${kacis(s.ceviri)}</div>` : ""}
        <div class="kaynak-kunye"><span>${yazarBag(s.yazar, s.yazar_id)}, <i>${kacis(s.eser)}</i> <span class="rozet donem">${kacis(DONEMLER[s.donem]?.ad || "")}</span>${s.bicim ? ` <span class="rozet" title="Kelime bu satırda başka bir yazılışla geçiyor">${kacis(s.bicim)}</span>` : ""}</span>
          <span>${!s.ceviri ? `<a class="tus kucuk" href="${cozumleBag([s.once, s.metin, s.sonra].filter(Boolean).join(" / "))}">Çözümle</a>` : ""}
          <a class="tus kucuk" href="${kacis(s.url)}" target="_blank" rel="noopener" title="Vikikaynak'ta aç (internet gerekir)">Vikikaynak ↗</a></span></div>
      </div>`;
    const daha = r.sayfa * r.boyut < r.toplam ? `<button class="tus daha-tus" id="tanikDaha">Daha fazla tanık (${sayi(r.toplam - r.sayfa * r.boyut)})</button>` : "";
    if (ekle) {
      $("#tanikDaha")?.remove();
      $("#tanikListe").insertAdjacentHTML("beforeend", r.satirlar.map(satirHTML).join("") + daha);
    } else {
      const cip = (tip, deger, etiket, sayi_) => `<button class="tanik-cip ${sec[tip] === deger ? "aktif" : ""}" data-tip="${tip}" data-deger="${kacis(deger)}">${kacis(etiket)}${sayi_ != null ? ` <small>${sayi_}</small>` : ""}</button>`;
      kutu.innerHTML = `
        <div class="tanik-suzgec">
          <span>Dönem:</span>${cip("donem", "", "Tümü")}${Object.entries(r.donemler).sort((a, b) => Object.keys(DONEMLER).indexOf(a[0]) - Object.keys(DONEMLER).indexOf(b[0])).map(([d, n]) => cip("donem", d, DONEMLER[d]?.ad || d, n)).join("")}
        </div>
        <div class="tanik-suzgec">
          <span>Yazar:</span>${cip("yazar", "", "Tümü")}${r.yazarlar.map(y => cip("yazar", y.id, y.ad, y.sayi)).join("")}
        </div>
        <div id="tanikListe">${r.satirlar.map(satirHTML).join("") + daha}</div>`;
      kutu.querySelectorAll(".tanik-cip").forEach(b => b.onclick = () => {
        const yeni = { ...sec, [b.dataset.tip]: b.dataset.deger };
        tanikYukle(baslik, yeni).catch(hata);
      });
    }
    const d = $("#tanikDaha");
    if (d) d.onclick = () => { d.disabled = true; tanikYukle(baslik, sec, sayfa + 1, true).catch(hata); };
  }

  // Ham metni kelimelere bölüp her kelimeyi sözlük bağlantısı yapar (kaçışlama parça parça yapılır)
  function kelimeBagla(metin) {
    return String(metin).split(/([A-Za-zÇĞİÖŞÜçğıöşüÂÎÛâîûñŋ]{3,})/).map((p, i) =>
      i % 2 ? `<a class="okuma-kelime" href="#/ara/${encodeURIComponent(p)}">${kacis(p)}</a>` : kacis(p)).join("");
  }

  // ---------- Eser okuma görünümü ----------
  // yer: "sıra-uzunluk" (Beyit sayfasından gelinen dizeler); o dizeler işaretlenir ve görünür yere kaydırılır
  async function metinSayfasi(id, yer = "") {
    yukleniyor();
    const m = await api("metin", { id });
    if (!m) { icerik.innerHTML = `<p class="bos">Metin bulunamadı.</p>`; return; }
    const kitalar = [];
    m.satirlar.forEach(s => { (kitalar[s.kita] ||= []).push(s); });
    const [ilk, boy] = /^\d+-\d+$/.test(yer) ? yer.split("-").map(Number) : [-1, 0];
    icerik.innerHTML = `
      <p style="margin:0 0 12px"><a href="#/yazar/${kacis(m.yazar_id)}">← ${kacis(m.yazar || "Yazar")}</a></p>
      <article class="kart suslu okuma">
        <div class="etiket">${kacis(DONEMLER[m.donem]?.ad || "")} · ${kacis(GELENEKLER[m.gelenek] || m.gelenek || "")}</div>
        <h1>${kacis(m.sayfa.split("/").pop())}</h1>
        <div class="yazar-yasam" style="font-size:18px">${kacis(m.yazar || "")}${m.eser && m.eser !== m.sayfa ? ` · <i>${kacis(m.eser)}</i>` : ""}</div>
        <div class="okuma-metin">${kitalar.filter(Boolean).map(k => `<div class="kita">${k.map(s => `
          <div class="okuma-satir${s.sira >= ilk && s.sira < ilk + boy ? " bulunan" : ""}">${s.eski_yazi ? `<div class="gokturk">${kacis(s.eski_yazi)}</div>` : ""}
            <span>${kelimeBagla(s.metin)}</span>${!s.ceviri ? ` <a class="okuma-coz" href="${cozumleBag(s.metin)}" title="Bu satırı çözümle">✦</a>` : ""}
            ${s.ceviri ? `<div class="aciklama">${kacis(s.ceviri)}</div>` : ""}</div>`).join("")}</div>`).join("")}</div>
        <p class="lisans-notu">Kaynak: Türkçe Vikikaynak (kamu malı / CC BY-SA) · <a href="${kacis(m.url)}" target="_blank" rel="noopener">Vikikaynak'ta aç ↗</a>
          · Kelimelere tıklayarak sözlükte açabilirsiniz.</p>
      </article>`;
    $(".okuma-satir.bulunan")?.scrollIntoView({ block: "center" });
  }

  // Süzmede büyük/küçük harf, şapka ve Türkçe harf farkı gözetilmez (Fuzûlî = fuzuli)
  const normalAra = t => (t || "").toLocaleLowerCase("tr").normalize("NFD").replace(/[̀-ͯ]/g, "")
    .replace(/ı/g, "i").replace(/[’']/g, "");

  // ---------- Dönem / liste sayfaları ----------
  async function donemSayfasi(donem, tur = "", sayfa = 1, q = "") {
    yukleniyor();
    const r = await api("donem", { d: donem, tur, sayfa, q });
    const donemBag = (t, aranan = q) => `#/donem/${donem}/${encodeURIComponent(t)}${aranan ? "/" + encodeURIComponent(aranan) : ""}`;
    const d = DONEMLER[donem];
    const toplamSayfa = Math.ceil(r.toplam / r.boyut);
    icerik.innerHTML = `
      <h2 class="bolum-baslik">${kacis(d.ad)}</h2>
      <p style="text-align:center;color:var(--murekkep-soluk);font-style:italic">${kacis(d.aralik)} · ${sayi(r.toplam)} kayıt</p>
      <form class="sayfa-ara" id="donemAra" role="search">
        <input type="search" name="q" value="${kacis(q)}" placeholder="${kacis(d.ad)} döneminde ara: kelime ya da anlam…" aria-label="Bu dönemde ara">
        <button class="tus" type="submit">Ara</button>${q ? ` <a class="sayfa-ara-temizle" href="${donemBag(tur, "")}">Temizle</a>` : ""}
      </form>
      <div class="tur-secici">${["", ...TURLER.filter(t => t !== "özel ad")].map(t => `<a class="${t === tur ? "aktif" : ""}" href="${donemBag(t)}">${t ? kacis(t) : "Tümü"}</a>`).join("")}</div>
      ${q && !r.kayitlar.length ? `<p class="bos" style="text-align:center">Bu dönemde “${kacis(q)}” bulunamadı. <a href="#/ara/${encodeURIComponent(q)}">Bütün sözlükte arayın</a>.</p>` : ""}
      <div class="liste-izgara">${r.kayitlar.map(k => `
        <a class="sonuc kart" href="${bag(k.baslik)}">
          <h3>${kacis(k.baslik)} ${k.osmanli ? `<span class="arap">${kacis(k.osmanli)}</span>` : ""}${k.eski_yazi ? `<span class="gokturk">${kacis(k.eski_yazi)}</span>` : ""}
            <span>${rozetTur(k.tur)}${rozetKoken(k.koken)}</span></h3>
          <p>${kacis(k.anlam)}</p></a>`).join("")}</div>
      <div class="sayfalama">
        ${sayfa > 1 ? `<button class="tus" data-git="${sayfa - 1}">← Önceki</button>` : ""}
        <span>Sayfa ${sayfa} / ${sayi(toplamSayfa)}</span>
        ${sayfa < toplamSayfa ? `<button class="tus" data-git="${sayfa + 1}">Sonraki →</button>` : ""}
      </div>`;
    icerik.querySelectorAll("[data-git]").forEach(b => b.onclick = () => donemSayfasi(donem, tur, +b.dataset.git, q).then(() => window.scrollTo(0, 0)).catch(hata));
    $("#donemAra").addEventListener("submit", e => { e.preventDefault(); location.hash = donemBag(tur, e.target.q.value.trim()); });
  }

  async function donemlerSayfasi() {
    yukleniyor();
    const ist = await api("istatistik");
    icerik.innerHTML = `<h2 class="bolum-baslik">Türk Edebiyatının Dönemleri</h2>
      <div class="izgara">${Object.entries(DONEMLER).map(([k, d]) => `
        <a class="kart suslu k-6" style="text-decoration:none;color:inherit" href="#/donem/${k}">
          <div class="etiket">${d.aralik}</div><h3 style="color:var(--bordo)">${d.ad}</h3>
          <p>${sayi(ist.donem[k] || 0)} kayıt</p></a>`).join("")}</div>`;
  }

  async function kaynaklarSayfasi() {
    yukleniyor();
    const [ks, ys] = await Promise.all([api("kaynaklar"), api("yazarlar")]);
    icerik.innerHTML = `<h2 class="bolum-baslik">Sözlük Kaynakları</h2>
      <form class="sayfa-ara" id="kaynakSuz" role="search">
        <input type="search" id="kaynakSuzKutu" placeholder="Kaynak, eser ya da yazar adı yazın…" aria-label="Kaynaklarda ve eserlerde süz">
      </form>
      <div class="izgara">${ks.map(k => `
        <div class="kart k-6 suzulur"><div class="etiket">${kacis(k.lisans)}</div>
          <h3>${kacis(k.ad)}</h3><p>${kacis(k.aciklama)}</p>
          <p class="sonuc-alt">${k.eser_sayisi ? `${sayi(k.eser_sayisi)} eser, ${sayi(k.satir_sayisi)} satır` : `${sayi(k.kayit_sayisi)} kayıt`}${k.url ? ` · ${kacis(k.url)}` : ""}</p>
          ${k.kayit_sayisi ? `<form class="kaynakta-ara" data-kaynak="${kacis(k.id)}"><input type="search" name="q" placeholder="Bu kaynakta ara…" aria-label="${kacis(k.ad)} içinde ara"><button class="tus" type="submit">Ara</button></form>` : ""}</div>`).join("")}</div>
      <details class="eserler-kapak" id="eserKapak"><summary>Tanık eserler (${sayi(ys.reduce((t, y) => t + y.eserler.length, 0))}): açmak için tıklayın</summary>
      <div class="izgara">${ys.flatMap(y => y.eserler.map(e => ({ y, e }))).map(({ y, e }) => `
        <div class="kart k-6 suzulur"><div class="etiket">${kacis(e.tur)} · ${kacis(e.tarih)}</div>
          <h3><i>${kacis(e.ad)}</i></h3><p style="margin:0"><a href="#/yazar/${y.id}">${kacis(y.gorunen || y.ad)}</a></p>
          ${e.notu ? `<p style="font-size:16px">${kacis(e.notu)}</p>` : ""}</div>`).join("")}</div></details>
      <p class="bos" id="kaynakYok" hidden style="text-align:center">Bu adla bir kaynak ya da eser yok. <a id="kaynakYokBag" href="#/">Sözlükte arayın</a>.</p>`;
    const kartlar = [...icerik.querySelectorAll(".suzulur")];
    const katla = t => normalAra(t);
    kartlar.forEach(k => k.dataset.metin = katla(k.textContent));
    $("#kaynakSuz").addEventListener("submit", e => e.preventDefault());
    $("#kaynakSuzKutu").addEventListener("input", e => {
      const q = katla(e.target.value.trim());
      $("#eserKapak").open = !!q;  // süzerken eserler de görünsün
      let gorunen = 0;
      kartlar.forEach(k => { const g = !q || k.dataset.metin.includes(q); k.hidden = !g; gorunen += g; });
      $("#kaynakYok").hidden = gorunen > 0;
      $("#kaynakYokBag").href = "#/ara/" + encodeURIComponent(e.target.value.trim());
    });
    icerik.querySelectorAll(".kaynakta-ara").forEach(f => f.addEventListener("submit", e => {
      e.preventDefault();
      const q = f.q.value.trim();
      if (q) location.hash = `#/ara/${encodeURIComponent(q)}/kaynak=${encodeURIComponent(f.dataset.kaynak)}`;
    }));
  }

  // ---------- Yazarlar ----------
  let yazarOnbellek = null;
  async function yazarlarSayfasi(sec = { donem: [], gelenek: [], tur: [] }, metin = "") {
    if (!yazarOnbellek) { yukleniyor(); yazarOnbellek = await api("yazarlar"); }
    const nrm = s => String(s).toLocaleLowerCase("tr").normalize("NFD").replace(/[̀-ͯ]/g, "");
    const q = nrm(metin);
    const liste = yazarOnbellek.filter(y =>
      (!sec.donem.length || sec.donem.includes(y.donem)) &&
      (!sec.gelenek.length || sec.gelenek.includes(y.gelenek)) &&
      (!sec.tur.length || y.tur.some(t => sec.tur.includes(t))) &&
      (!q || nrm(y.ad + " " + y.biyografi + " " + y.eserler.map(e => e.ad).join(" ")).includes(q)));
    const kutu = (ad, deger, etiket) => `<label><input type="checkbox" name="${ad}" value="${deger}" ${sec[ad].includes(deger) ? "checked" : ""}> ${etiket}</label>`;
    const turler = { "şair": "Şair", "nesir": "Nesir yazarı", "yazıt": "Yazıt", "sözlükçü": "Sözlükçü / dil bilgini" };
    const sira = Object.keys(DONEMLER);
    const sirali = [...liste].sort((a, b) => sira.indexOf(a.donem) - sira.indexOf(b.donem));

    icerik.innerHTML = `
      <h2 class="bolum-baslik">Yazarlar ve Eserleri</h2>
      <div class="sonuc-duzen">
        <aside class="suzgec kart" id="ySuzgec">
          <input type="search" id="yAra" class="kucuk-ara" placeholder="Yazar ya da eser ara…" value="${kacis(metin)}">
          <h4>Dönem</h4>${Object.entries(DONEMLER).filter(([k]) => k !== "gunumuz").map(([k, d]) => kutu("donem", k, d.ad)).join("")}
          <h4>Gelenek</h4>${Object.entries(GELENEKLER).map(([k, d]) => kutu("gelenek", k, d)).join("")}
          <h4>Yazar türü</h4>${Object.entries(turler).map(([k, d]) => kutu("tur", k, d)).join("")}
        </aside>
        <section>
          <p class="sonuc-bilgi">${sirali.length} yazar</p>
          <div class="yazar-izgara">
          ${sirali.length ? sirali.map(y => `
            <a class="kart yazar-kart" href="#/yazar/${y.id}">
              <div class="yazar-harf" aria-hidden="true">${kacis((y.gorunen || y.ad)[0])}</div>
              <div>
                <h3>${kacis(y.gorunen || y.ad)}</h3>
                <div class="yazar-yasam">${kacis(y.yasam)} · ${DONEMLER[y.donem].ad}</div>
                <p>${kacis(y.biyografi.split(". ")[0])}.</p>
                <div class="yazar-eserler">${y.eserler.slice(0, 3).map(e => `<i>${kacis(e.ad)}</i>`).join(" · ")}</div>
                ${y.metin_sayisi ? `<div class="yazar-eserler" style="margin-top:4px">📜 ${sayi(y.metin_sayisi)} metin, ${sayi(y.satir_sayisi)} satır</div>` : ""}
              </div>
            </a>`).join("") : `<p class="bos">Bu süzgeçlere uyan yazar yok.</p>`}
          </div>
        </section>
      </div>`;

    const oku = () => {
      const s = {};
      for (const ad of ["donem", "gelenek", "tur"]) s[ad] = [...document.querySelectorAll(`#ySuzgec input[name="${ad}"]:checked`)].map(i => i.value);
      return s;
    };
    $("#ySuzgec").addEventListener("change", e => { if (e.target.type === "checkbox") yazarlarSayfasi(oku(), $("#yAra").value); });
    const yAra = $("#yAra");
    yAra.addEventListener("input", () => {
      clearTimeout(yAra.t);
      yAra.t = setTimeout(() => { const p = yAra.value; yazarlarSayfasi(oku(), p).then(() => { const k = $("#yAra"); k.focus(); k.setSelectionRange(p.length, p.length); }); }, 250);
    });
  }

  async function yazarSayfasi(id) {
    yukleniyor();
    const y = await api("yazar", { id });
    if (!y) { icerik.innerHTML = `<p class="bos">Yazar bulunamadı.</p>`; return; }
    if (!yazarOnbellek) yazarOnbellek = await api("yazarlar");
    const ayniDonem = yazarOnbellek.filter(x => x.donem === y.donem && x.id !== y.id);
    icerik.innerHTML = `
      <p style="margin:0 0 12px"><a href="#/yazarlar">← Tüm yazarlar</a></p>
      <div class="izgara">
        <article class="kart suslu k-8" style="padding:30px 36px">
          <div class="etiket">${DONEMLER[y.donem].ad} · ${kacis(GELENEKLER[y.gelenek])}</div>
          <h1 style="margin:4px 0 0;font-size:46px;line-height:1.1">${kacis(y.gorunen || y.ad)}</h1>
          <div class="yazar-yasam" style="font-size:18px">${kacis(y.yasam)}</div>
          <div class="madde-bolum"><h3>Hayatı</h3><p>${kacis(y.biyografi)}</p></div>
          <div class="madde-bolum"><h3>Önemli Eserleri</h3>
            ${y.eserler.map(e => `
              <div class="eser">
                <div class="eser-ust"><b><i>${kacis(e.ad)}</i></b><span class="rozet donem">${kacis(e.tur)}</span><span class="eser-tarih">${kacis(e.tarih)}</span></div>
                ${e.notu ? `<p>${kacis(e.notu)}</p>` : ""}
              </div>`).join("")}
          </div>
          <div class="madde-bolum"><h3>Sözlükteki Tanıkları</h3>
            ${y.taniklar.length ? y.taniklar.map(t => `
              <div class="tanik">
                <div class="beyit">${beyitHTML(t.metin)}</div>
                <div class="kaynak-kunye"><span><i>${kacis(t.eser)}</i></span>
                  <a href="${bag(t.baslik)}">madde: ${kacis(t.baslik)} →</a></div>
              </div>`).join("") : `<p class="bos">Bu yazardan henüz elle hazırlanmış tanık yok.</p>`}
          </div>
          ${y.metinler?.length ? `<div class="madde-bolum"><h3>Vikikaynak'taki Metinleri (${y.metinler.length} metin, ${sayi(y.satir_sayisi)} satır)</h3>
            <div class="metin-liste">${y.metinler.map(t => `
              <a class="metin-kart" href="#/metin/${t.id}">
                <b>${kacis(t.sayfa.split("/").pop())}</b>
                <span class="metin-ilk">${t.ilk.map(kacis).join(" / ")}</span>
                <small>${sayi(t.satir)} satır</small>
              </a>`).join("")}</div></div>` : ""}
        </article>
        <aside class="k-4">
          <div class="kart">
            <div class="etiket">Aynı dönemden</div>
            <ul class="liste-noktali" style="margin-top:8px">${ayniDonem.map(x => `<li><a href="#/yazar/${x.id}">${kacis(x.gorunen || x.ad)}</a> <span class="yazar-yasam">${kacis(x.yasam)}</span></li>`).join("")}</ul>
          </div>
        </aside>
      </div>`;
  }

  // ---------- Osmanlıca ⇄ Türkçe çeviri ----------
  const OSM_HARFLER = ["ا", "ب", "پ", "ت", "ث", "ج", "چ", "ح", "خ", "د", "ذ", "ر", "ز", "ژ", "س", "ش", "ص", "ض", "ط", "ظ",
    "ع", "غ", "ف", "ق", "ک", "گ", "ڭ", "ل", "م", "ن", "و", "ه", "ی", "ء", "آ", "ة", "ئ", "ؤ", "لا"];
  const ORNEKLER = { "tr-ota": ["özlem", "savaş", "gizli", "düşünce", "güzel", "ölüm", "sevgi", "gizli bir sevgi"],
                     "ota-tr": ["nihan", "حسرت", "mektûm", "cenk", "merg", "نبرد", "vedâd"] };
  const GUVEN_SINIF = { "tam karşılık": "tam", "eş anlamlı": "es", "yakın anlam": "yakin" };
  const guvenRozet = g => `<span class="guven ${GUVEN_SINIF[g]}">${kacis(g)}</span>`;

  function ceviriSayfasi(yon = "tr-ota", metin = "") {
    if (yon !== "ota-tr") yon = "tr-ota";
    const kaynakDil = yon === "tr-ota" ? "Günümüz Türkçesi" : "Osmanlıca";
    const hedefDil = yon === "tr-ota" ? "Osmanlıca" : "Günümüz Türkçesi";
    icerik.innerHTML = `
      <h2 class="bolum-baslik">Osmanlıca ⇄ Türkçe Karşılıklar</h2>
      <section class="kart suslu ceviri-kutu">
        <div class="ceviri-yon">
          <span class="dil-ad">${kaynakDil}</span>
          <button class="tus degis" id="yonDegis" title="Yönü değiştir">⇄</button>
          <span class="dil-ad">${hedefDil}</span>
        </div>
        <form id="ceviriForm" class="ceviri-form" autocomplete="off">
          <input id="ceviriKutu" dir="auto" value="${kacis(metin)}" placeholder="${yon === "tr-ota" ? "Bir kelime ya da kısa bir söz yazın… (ör. özlem)" : "Latin ya da Arap harfiyle yazın… (ör. nihan, حسرت)"}">
          <button type="button" class="tus" id="osmKlavyeTus" title="Osmanlıca klavye">ع ب</button>
          <button type="submit" class="ara-tus ceviri-tus">Karşılık bul</button>
        </form>
        <div class="osm-klavye" id="osmKlavye" ${yon === "ota-tr" ? "" : "hidden"}>
          ${OSM_HARFLER.map(h => `<button type="button" data-h="${h}">${h}</button>`).join("")}
          <button type="button" data-h=" " class="genis">boşluk</button><button type="button" data-sil="1" class="genis">⌫ sil</button>
        </div>
        <div class="ornek-kelimeler">Örnekler: ${ORNEKLER[yon].map(o => `<a href="#/ceviri/${yon}/${encodeURIComponent(o)}">${kacis(o)}</a>`).join("")}</div>
        <p class="yontem-notu">
          ${guvenRozet("tam karşılık")} kelime, Osmanlıca kaydın tanımında doğrudan geçiyor ·
          ${guvenRozet("eş anlamlı")} eş anlamlı bağlantısı var ·
          ${guvenRozet("yakın anlam")} İngilizce karşılıklar üzerinden bulundu, anlam farkı olabilir.</p>
      </section>
      <div id="ceviriSonuc"></div>`;

    const kutu = $("#ceviriKutu");
    $("#yonDegis").onclick = () => { location.hash = `#/ceviri/${yon === "tr-ota" ? "ota-tr" : "tr-ota"}/${encodeURIComponent(kutu.value.trim())}`; };
    $("#ceviriForm").onsubmit = e => { e.preventDefault(); const v = kutu.value.trim(); if (v) location.hash = `#/ceviri/${yon}/${encodeURIComponent(v)}`; };
    $("#osmKlavyeTus").onclick = () => { $("#osmKlavye").hidden = !$("#osmKlavye").hidden; };
    $("#osmKlavye").onclick = e => {
      const b = e.target.closest("button"); if (!b) return;
      const p = kutu.selectionStart ?? kutu.value.length, s = kutu.selectionEnd ?? p;
      if (b.dataset.sil) { const a = s > p ? p : Math.max(0, p - 1); kutu.value = kutu.value.slice(0, a) + kutu.value.slice(s); kutu.setSelectionRange(a, a); }
      else { kutu.value = kutu.value.slice(0, p) + b.dataset.h + kutu.value.slice(s); kutu.setSelectionRange(p + b.dataset.h.length, p + b.dataset.h.length); }
      kutu.focus();
    };
    if (metin) return ceviriSonuc(yon, metin);
    kutu.focus();
  }

  const kopyalaMetin = metin => (navigator.clipboard?.writeText(metin) ?? Promise.reject()).then(
    () => bildir("Panoya kopyalandı: " + metin), () => window.prompt("Kopyalayın:", metin));

  function osmKart(o) {
    const ad = o.basliklar.join(" / ");
    return `<article class="kart osm-kart">
      <div class="osm-yazi">${o.osmanli ? kacis(o.osmanli) : `<span class="yok">—</span>`}</div>
      <h3><a href="${bag(o.madde || o.basliklar[0])}">${kacis(ad)}</a></h3>
      <div class="osm-rozetler">${guvenRozet(o.guven)}${rozetKoken(o.koken)}${rozetDil(o.dil)}</div>
      ${o.anlam ? `<p>${kacis(o.anlam)}</p>` : ""}
      ${o.anlam_en && !o.anlam ? `<p>${kacis(o.anlam_en)} <span class="ing">(İng.)</span></p>` : ""}
      <div class="osm-alt"><span>${kacis(o.yollar.join(", "))}</span>
        <button class="tus kucuk" data-kopya="${kacis(o.basliklar[0] + (o.osmanli ? " (" + o.osmanli + ")" : ""))}">Kopyala</button></div>
    </article>`;
  }

  function trOtaHTML(r, baslikGoster = true) {
    if (!r.oneriler.length) return `<p class="bos">“${kacis(r.sorgu)}” için Osmanlıca karşılık bulunamadı. Kelimenin sözlük biçimini (ör. “özlemek” yerine “özlem”) deneyin.</p>`;
    return `${baslikGoster ? `<p class="sonuc-bilgi">“${kacis(r.sorgu)}” için ${r.oneriler.length} Osmanlıca karşılık önerisi</p>` : ""}
      ${r.yol ? `<div class="kok-notu">Aradığınız kelime “<b>${kacis(r.aranan)}</b>” biçimine indirgenerek arandı.</div>` : ""}
      ${r.kendisi ? `<div class="kok-notu">“${kacis(r.kendisi.baslik)}” kelimesinin kendisi de ${r.kendisi.koken ? kacis(KOKENLER[r.kendisi.koken] || r.kendisi.koken) + " kökenlidir ve " : ""}Osmanlıcada <span class="arap" style="font-size:24px">${kacis(r.kendisi.osmanli)}</span> biçiminde yazılır.</div>` : ""}
      <div class="osm-izgara">${r.oneriler.map(osmKart).join("")}</div>`;
  }

  function otaTrHTML(r) {
    if (!r.bulunan.length) return `<p class="bos">“${kacis(r.sorgu)}” Osmanlıca kayıtlarda bulunamadı. Yazımı değiştirmeyi deneyin (ör. â/a, harekesiz Arap harfleri).</p>`;
    const osm = [...new Set(r.bulunan.map(b => b.osmanli).filter(Boolean))];
    return `
      <div class="izgara">
        <article class="kart suslu k-7">
          <div class="etiket">Osmanlıca kelime</div>
          <h2 style="margin:4px 0">${kacis(r.bulunan[0].baslik)} ${osm.map(o => `<span class="arap">${kacis(o)}</span>`).join(" ")}</h2>
          ${r.bulunan.map(b => `
            <div class="kayit" style="margin-top:12px;padding-top:10px">
              <div class="kayit-ust"><span class="kayit-kaynak">${kacis(b.kaynak)}</span><span>${rozetKoken(b.koken)}${rozetDil(b.dil)}</span></div>
              <ol class="anlamlar">${b.anlamlar.map(a => `<li>${kacis(a)}${b.ingilizce ? ` <span class="ing">(İng.)</span>` : ""}</li>`).join("")}</ol>
            </div>`).join("")}
          <a class="devam" href="${bag(r.bulunan[0].baslik)}">Maddenin tamamı →</a>
        </article>
        <article class="kart k-5">
          <div class="etiket">Günümüz Türkçesi karşılıkları</div>
          ${r.karsiliklar.length ? `<ul class="karsilik-liste">${r.karsiliklar.map(k => `
            <li><a href="${bag(k.baslik)}">${kacis(k.baslik)}</a>
              ${k.oz_turkce ? `<span class="rozet T">öz Türkçe</span>` : rozetKoken(k.koken)} ${guvenRozet(k.guven)}</li>`).join("")}</ul>`
            : `<p class="bos">Karşılık ilişkisi kayıtlı değil; anlamlar soldadır.</p>`}
        </article>
      </div>`;
  }

  async function ceviriSonuc(yon, metin) {
    const hedef = $("#ceviriSonuc");
    hedef.innerHTML = `<p class="bos" style="text-align:center">Aranıyor…</p>`;
    const r = await api("ceviri", { q: metin, yon });
    const tekHTML = s => yon === "tr-ota" ? trOtaHTML(s) : otaTrHTML(s);
    if (r.tek) hedef.innerHTML = tekHTML(r.sonuc);
    else {
      hedef.innerHTML = `
        ${r.butun ? `<h3 class="alt-baslik">Bütün olarak: “${kacis(metin)}”</h3>${tekHTML(r.butun)}` : ""}
        <h3 class="alt-baslik">Kelime kelime</h3>
        <div class="kelime-tablo">${r.kelimeler.map(s => `
          <div class="kelime-satir">
            <div class="kelime-ad">${kacis(s.sorgu)}</div>
            <div class="kelime-oneriler">${yon === "tr-ota"
              ? (s.oneriler.length ? s.oneriler.map(o => `<a class="oneri-cip" href="${bag(o.madde || o.basliklar[0])}" title="${kacis(o.anlam || "")}">
                    ${o.osmanli ? `<span class="arap">${kacis(o.osmanli)}</span>` : ""} ${kacis(o.basliklar[0])} ${guvenRozet(o.guven)}</a>`).join("") : `<span class="bos">karşılık yok</span>`)
              : (s.karsiliklar.length ? s.karsiliklar.slice(0, 6).map(k => `<a class="oneri-cip" href="${bag(k.baslik)}">${kacis(k.baslik)} ${guvenRozet(k.guven)}</a>`).join("")
                 : (s.bulunan[0] ? `<span>${kacis(s.bulunan[0].anlamlar[0] || "")}</span>` : `<span class="bos">bulunamadı</span>`))}
            </div>
          </div>`).join("")}</div>`;
    }
    hedef.querySelectorAll("[data-kopya]").forEach(b => b.onclick = () => kopyalaMetin(b.dataset.kopya));
  }

  // ---------- Rehber (doğal dilde soru) ----------
  const REHBER_ORNEK = [
    "kibir anlamına gelen kelimeler", "cömertlik anlamında Arapça kelimeler", "sabırla ilgili atasözleri",
    "savaşın Osmanlıcası", "nihan ne demek", "Divan şiirinde ayrılık temalı beyitler",
    "çözümle: Bir safâ bahşedelim gel şu dil-i nâşâde", "gül ile kafiyeli kelimeler", "-dâr ile biten Farsça kelimeler",
    "aşk ile sevda arasındaki fark", "kitabın kökeni nedir", "Fuzûlî kimdir", "Tanzimat yazarları",
    "Orhun yazıtlarında tengri", "güzel kelimesinin zıt anlamlısı"];
  const SORU_GIBI = /\s\S+\s|anlam|osmanlıca|ilgili|hakkında|konulu|temalı|beyit|dize|ne demek|atasöz|deyim|kelimeler|şiir|kökeni|kafiye|kimdir|fark|çözümle|zıt|eş anlam|yazarları|şairleri/i;
  const cozumleBag = metin => `#/rehber/${encodeURIComponent("çözümle: " + metin)}`;

  function satirKart(s) {
    return `
      <div class="tanik derlem">
        ${s.kelime ? `<div class="tema-kelime">${kacis(s.kelime)}</div>` : ""}
        <div class="beyit">
          ${s.once ? `<span class="misra ${s.once_vurgu?.length ? "" : "soluk"}">${vurgula(s.once, s.once_vurgu)}</span>` : ""}
          <span class="misra">${vurgula(s.metin, s.vurgu)}</span>
          ${s.sonra ? `<span class="misra ${s.sonra_vurgu?.length ? "" : "soluk"}">${vurgula(s.sonra, s.sonra_vurgu)}</span>` : ""}
        </div>
        ${s.ceviri ? `<div class="aciklama">Türkiye Türkçesi: ${kacis(s.ceviri)}</div>` : ""}
        <div class="kaynak-kunye"><span>${yazarBag(s.yazar, s.yazar_id)}, <i>${kacis(s.eser)}</i> <span class="rozet donem">${kacis(DONEMLER[s.donem]?.ad || "")}</span></span>
          <span>${!s.ceviri ? `<a class="tus kucuk" href="${cozumleBag([s.once, s.metin, s.sonra].filter(Boolean).join(" / "))}">Çözümle</a>` : ""}
          ${s.url ? `<a class="tus kucuk" href="${kacis(s.url)}" target="_blank" rel="noopener">Vikikaynak ↗</a>` : ""}</span></div>
      </div>`;
  }

  // Rehber'in yeni bölüm görünümleri
  function cozumlemeHTML(v) {
    return `
      <div class="cozumleme-satir">${v.kelimeler.map(k => `
        <span class="coz-kelime ${k.bulundu ? "" : "yok"} ${k.ek ? "ek" : ""} ${k.kalip ? "kalip" : ""}" title="${kacis(k.anlam || "sözlükte bulunamadı")}">
          ${k.osmanli ? `<small class="arap">${kacis(k.osmanli)}</small>` : ""}${kacis(k.yazilan)}</span>`).join("")}</div>
      <table class="coz-tablo">
        <thead><tr><th>Metinde</th><th>Sözlük biçimi</th><th>Anlamı</th><th>Köken</th></tr></thead>
        <tbody>${v.kelimeler.map(k => `
          <tr class="${k.bulundu ? "" : "yok"} ${k.ek ? "ek" : ""}">
            <td>${kacis(k.yazilan)}</td>
            <td>${k.ek ? `<i>${kacis(k.bicim)}</i>` : k.bulundu ? `${k.yol === "eski yazım" && !k.tur ? kacis(k.bicim) : `<a href="${bag(k.bicim)}">${kacis(k.bicim)}</a>`}` : `<span class="bos">—</span>`}
              ${k.osmanli ? `<span class="arap" style="font-size:20px">${kacis(k.osmanli)}</span>` : ""}
              ${k.kalip ? `<span class="rozet tur">kalıp</span>` : ""}</td>
            <td${!k.bulundu && !k.ek ? ` data-coz-arastir="${kacis(k.yazilan)}"` : ""}>${k.anlam ? kacis(k.anlam) : `<span class="bos">sözlükte bulunamadı</span>`}
              ${k.yol === "fiil" ? `<span class="rozet tur" title="Çekimli fiil; mastarına indirildi">fiil</span>` : ""}
              ${k.diger?.length ? `<details class="coz-diger"><summary>Diğer anlamlar (${k.diger.length})</summary><ol>${k.diger.map(a => `<li>${kacis(a)}</li>`).join("")}</ol></details>` : ""}
              ${k.baska ? `<div class="coz-baska">Başka okuma: <a href="${bag(k.baska.bicim)}">${kacis(k.baska.bicim)}</a> ${kacis(k.baska.ek)}${k.baska.anlam ? " — " + kacis(k.baska.anlam) : ""}</div>` : ""}
              ${k.yol === "eski biçim" || k.yol === "eski yazım" ? `<span class="rozet donem">eski / yöresel biçim</span>` : ""}</td>
            <td>${rozetKoken(k.koken)}</td>
          </tr>`).join("")}</tbody>
      </table>
      <p class="yontem-notu">Her satır sözlükteki bir kaydın ilk gerçek tanımıdır; bağlama göre doğru anlam “Diğer anlamlar” arasında olabilir.
        Altı çizili “Başka okuma”, ekli okunuşun da mümkün olduğunu gösterir. Sözlükte bulunamayan kelimeleri Rehber açık kaynaklarda araştırır.</p>`;
  }

  // Çözümlemede sözlükte bulunamayan kelimeler: Rehber araştırması (kaynaklı; yalnız bu bilgisayarda saklanır)
  async function cozumlemeArastir(kok) {
    const hucreler = [...kok.querySelectorAll("[data-coz-arastir]")].slice(0, 8);
    await Promise.all(hucreler.map(async td => {
      const kelime = td.dataset.cozArastir.toLocaleLowerCase("tr");
      td.innerHTML = `<span class="bos">Rehber araştırıyor…</span>`;
      let r;
      try { r = await api("arastir", { q: kelime }); } catch { r = null; }
      const s = r?.sentez;
      const sozluk = r?.kaynaklar?.find(k => k.tur === "sözlük" && !k.ad.startsWith("Bengü"));
      const ayrinti = `<a class="tus kucuk" href="${bag(kelime)}">ayrıntı</a>`;
      if (s?.anlamlar?.length) {
        td.innerHTML = `${kacis(s.anlamlar[0].metin)} <span class="rozet donem" title="${kacis(r.uyari)}">Rehber araştırması</span>
          ${s.anlamlar[0].yalniz_web ? `<span class="rozet web-rozet">yalnız web kaynağı</span>` : ""} ${ayrinti}`;
      } else if (sozluk) {
        td.innerHTML = `${kacis(sozluk.metin.slice(0, 220))} <span class="rozet donem">${kacis(sozluk.ad)}</span> ${ayrinti}`;
      } else if (r && !r.cevrimici) {
        td.innerHTML = `<span class="bos">sözlükte bulunamadı</span> <span class="yontem-notu">(çevrimiçi araştırma <a href="#/ayarlar">Ayarlar</a>'da kapalı)</span>`;
      } else {
        td.innerHTML = `<span class="bos">sözlükte ve açık kaynaklarda bulunamadı</span>${r?.hatalar?.length ? ` <span class="yontem-notu">(bazı kaynaklara ulaşılamadı)</span>` : ""}`;
      }
    }));
  }

  // Şiir dizesi araştırması: hangi şiir, hangi şair (kaynaklı)
  const dizeArastirmaHTML = r => {
    if (r.hata) return `<p class="bos">${kacis(r.hata)}</p>`;
    const s = r.sentez;
    const ust = `<div class="kayit-ust"><span class="kayit-kaynak">Rehber araştırması</span>
        <span>${s ? `<span class="rozet donem">${kacis(s.saglayici)}${s.model ? " · " + kacis(s.model) : ""}</span>` : ""}
        <span class="yontem-notu">${kacis(r.tarih)}${r.onbellekten ? " · bu bilgisayarda kayıtlı sonuç" : ""}</span>
        <button class="tus kucuk" id="dizeYeniden" type="button">Yeniden araştır</button></span></div>`;
    const alan = (ad, x) => x ? `<div><b>${ad}:</b> ${kacis(x.metin)} ${atifNo(r, x.kaynak)}${webRozet(x)}</div>` : "";
    const kat = r.katalog?.[0];
    const katalogH = kat && !(s && (s.sair || s.siir)) ? `<div class="dize-kimlik"><div><b>Bengü eser kataloğu:</b> “${kacis(kat.ad)}”${kat.yazar ? ", " + kacis(kat.yazar) : ""}${kat.yil ? ` (${kacis(String(kat.yil))})` : ""}${kat.kitap ? `, <i>${kacis(kat.kitap)}</i>` : ""}</div>
        ${kat.telifli ? `<p class="yontem-notu">Telifli eser: tam metni pakette yok; Rehber açık kaynaklarda ve (ayarlıysa) webde arar.</p>` : kat.metin_id ? `<a class="tus kucuk" href="#/metin/${kat.metin_id}">Tam metni aç</a>` : ""}</div>` : "";
    const kimlik = s && (s.sair || s.siir || s.eser) ? `<div class="dize-kimlik">${alan("Şair", s.sair)}${alan("Şiir", s.siir)}${alan("Eser", s.eser)}</div>` : katalogH;
    const dizeler = s?.dizeler?.length ? s.dizeler : r.eslesme.map(e => ({ metin: e.metin, kaynak: e.kaynak, baslik: e.baslik, bolum: e.bolum, yazar: e.yazar, yalniz_web: e.web }));
    const dizeH = dizeler.length ? `<h4>Geçtiği yer</h4>${dizeler.map(d => `<div class="tanik">
        <div class="beyit">${beyitHTML(d.metin)}</div>
        <div class="kaynak-kunye"><span>${[d.yazar, d.bolum && d.bolum !== d.baslik ? d.bolum : "", d.baslik].filter(Boolean).map(kacis).join(" · ")} ${atifNo(r, [d.kaynak])}${webRozet(d)}</span></div></div>`).join("")}`
      : `<p class="bos">Bu dize açık kaynaklarda bulunamadı.</p>`;
    const notlar = [s?.not, s?.atilan ? `Kaynaklarda doğrulanamayan ${s.atilan} bilgi gösterilmedi.` : "", r.kaynaklar.length ? r.yapay_hata : ""].filter(Boolean)
      .map(n => `<p class="yontem-notu">${kacis(n)}</p>`).join("");
    const kaynak = r.kaynaklar.length ? `<h4>Kaynaklar</h4><ol class="arastirma-kaynak">${r.kaynaklar.map(k => `<li id="kaynak-${k.no}">
        ${k.url ? `<a href="${kacis(k.url)}" target="_blank" rel="noopener">${kacis(k.ad)} ↗</a>` : kacis(k.ad)}
        ${k.tur === "web" ? `<span class="rozet web-rozet">web</span>` : `<span class="rozet donem">${kacis(k.lisans || "")}</span>`}</li>`).join("")}</ol>` : "";
    return `<section class="kayit arastirma">${ust}${kimlik}${dizeH}${notlar}${kaynak}
      ${s ? `<p class="uyari-notu">⚠ ${kacis(r.uyari)}</p>` : ""}
      ${!r.cevrimici ? `<p class="yontem-notu">Çevrimiçi arama ayarlardan kapalı; yalnız yerel derlem tarandı. <a href="#/ayarlar">Ayarlar</a></p>` : ""}
      ${r.cevrimici && !r.web_ayarli && !dizeler.length ? `<p class="yontem-notu">Yeni (telifli) şiirler çoğunlukla açık kaynaklarda yer almaz. <a href="#/ayarlar">Ayarlar</a>'dan genel web araması (Brave, Tavily ya da SearXNG) açarsanız Rehber webde de arar.</p>` : ""}
      ${r.hatalar?.length ? `<p class="yontem-notu">Bazı kaynaklara ulaşılamadı (internet bağlantınızı denetleyin).</p>` : ""}</section>`;
  };

  async function dizeArastir(metin, ipucu, kutu, yenile = false) {
    kutu.innerHTML = `<p class="bos">${navigator.onLine ? "Rehber dizeyi Vikisöz, Vikikaynak ve öteki kaynaklarda arıyor…" : "Çevrimdışı: yalnız yerel derleme bakılıyor…"}</p>`;
    let r;
    try {
      r = await api("arastir_dize", { q: metin, ipucu, ...(yenile ? { yenile: "1" } : {}) });
    } catch (e) {
      kutu.innerHTML = `<p class="bos">Rehber araştırması tamamlanamadı (${kacis(e.message || "bağlantı hatası")}).</p>`;
      return;
    }
    kutu.innerHTML = dizeArastirmaHTML(r || { hata: "Rehber araştırması yanıt vermedi." });
    kutu.querySelector("#dizeYeniden")?.addEventListener("click", () => dizeArastir(metin, ipucu, kutu, true));
    kutu.querySelectorAll("[data-kaynak]").forEach(a => a.onclick = e => {
      e.preventDefault();
      kutu.querySelector(`#kaynak-${a.dataset.kaynak}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
    });
  }

  function kafiyeHTML(v) {
    if (!v.length) return `<p class="bos">Bu sonla biten kayıt bulunamadı.</p>`;
    return `<div class="kafiye-liste">${v.map(k => `
      <a class="kafiye-cip" href="${bag(k.baslik)}" title="${kacis(k.anlam || "")}">
        ${k.osmanli ? `<span class="arap">${kacis(k.osmanli)}</span>` : ""}<b>${kacis(k.baslik)}</b>
        ${k.siklik ? `<small>${sayi(k.siklik)}</small>` : ""}</a>`).join("")}</div>`;
  }

  function kokenHTML(v) {
    return `<div class="kart koken-kart">
      <h3><a href="${bag(v.baslik)}">${kacis(v.baslik)}</a> ${v.osmanli ? `<span class="arap">${kacis(v.osmanli)}</span>` : ""} ${rozetKoken(v.koken)}</h3>
      ${v.kaynaklar.length ? `<ul class="liste-noktali">${v.kaynaklar.map(k => `<li><b>${kacis(k.kaynak)}:</b> ${kacis(k.ayrinti || KOKENLER[k.koken] || "")}
        ${rozetDil(k.dil)} ${rozetDonem(k.donem)}</li>`).join("")}</ul>` : `<p class="bos">Kaynaklarda köken bilgisi yok.</p>`}
    </div>`;
  }

  function karsilastirHTML(v) {
    const sutun = x => !x.bulundu ? `<div class="kart"><h3>${kacis(x.baslik)}</h3><p class="bos">Sözlükte bulunamadı.</p></div>` : `
      <div class="kart karsi-sutun">
        <h3><a href="${bag(x.baslik)}">${kacis(x.baslik)}</a> ${x.osmanli ? `<span class="arap">${kacis(x.osmanli)}</span>` : ""}</h3>
        <div>${rozetKoken(x.koken)} ${rozetDonem(x.donem)}</div>
        ${x.koken_ayrinti ? `<p class="koken-ayr">Köken: ${kacis(x.koken_ayrinti)}</p>` : ""}
        <ol class="anlamlar">${x.anlamlar.map(a => `<li>${kacis(a)}</li>`).join("")}</ol>
        <p class="sonuc-alt">Tanık derleminde ${sayi(x.tanik_sayisi)} satırda geçiyor.${x.digerinde ? " Tanımında diğer kelime geçiyor." : ""}</p>
        ${x.tanik_ornek ? satirKart(x.tanik_ornek) : ""}
      </div>`;
    return `<div class="karsi-izgara">${sutun(v.a)}${sutun(v.b)}</div>
      ${v.ortak.length ? `<p class="ilgili"><b>Ortak eş anlamlılar:</b> ${v.ortak.map(o => `<a href="${bag(o)}">${kacis(o)}</a>`).join(", ")}</p>` : ""}`;
  }

  function yazarKartHTML(y) {
    return `<div class="kart suslu">
      <div class="etiket">${kacis(DONEMLER[y.donem]?.ad || "")} · ${kacis(GELENEKLER[y.gelenek] || "")}</div>
      <h3 style="font-size:28px;margin:4px 0"><a href="#/yazar/${kacis(y.id)}">${kacis(y.gorunen || y.ad)}</a> <span class="yazar-yasam">${kacis(y.yasam)}</span></h3>
      <p>${kacis(y.biyografi)}</p>
      ${y.eserler.length ? `<p><b>Önemli eserleri:</b> ${y.eserler.map(e => `<i>${kacis(e.ad)}</i> (${kacis(e.tarih)})`).join(", ")}</p>` : ""}
      ${y.metinler?.length ? `<p class="sonuc-alt">Derlemdeki metinleri: ${y.metinler.slice(0, 8).map(t => `<a href="#/metin/${t.id}">${kacis(t.sayfa.split("/").pop())}</a>`).join(" · ")}</p>` : ""}
      <a class="devam" href="#/yazar/${kacis(y.id)}">Yazar sayfası →</a>
    </div>`;
  }

  function kelimeKart(k) {
    return `<a class="sonuc kart rehber-kelime" href="${bag(k.baslik)}">
      <h3>${kacis(k.baslik)} ${k.osmanli ? `<span class="arap">${kacis(k.osmanli)}</span>` : ""}
        <span>${rozetTur(k.tur)}${rozetKoken(k.koken)}${rozetDil(k.dil)}</span></h3>
      <p>${kacis(k.anlam || "")}${k.ingilizce ? ` <span class="ing">(İng.)</span>` : ""}</p>
      ${k.yol ? `<p class="sonuc-alt">${kacis(k.yol)}</p>` : ""}
    </a>`;
  }

  const NIYET_ADI = { karsilik: "Osmanlıca karşılık arıyorsunuz", anlam: "Bir kelimenin anlamını soruyorsunuz",
    kavram: "Anlamı / konusu verilen kelimeleri arıyorsunuz", tanik: "Edebî metinlerde tanık arıyorsunuz", ara: "Sözlük araması",
    cozumle: "Metni kelime kelime çözümlüyorsunuz", kafiye: "Kafiye / uyak arıyorsunuz", koken: "Kelimenin kökenini soruyorsunuz",
    ilgili: "Eş / zıt anlamlı arıyorsunuz", karsilastir: "İki kelimeyi karşılaştırıyorsunuz", yazar: "Bir yazarı soruyorsunuz",
    yazarlar: "Bir dönemin / geleneğin yazarlarını soruyorsunuz", soz_bul: "Konusu anlatılan söz / terim arıyorsunuz",
    yazar_bul: "Anlattığınız yazarı arıyorsunuz", hatirla: "Yarım hatırladığınız bir şeyi arıyorsunuz",
    beyit_tamamla: "Eksik hatırladığınız beyti arıyorsunuz", dize: "Bir şiir dizesinin (mısranın) kaynağını arıyorsunuz" };
  const KAPSAM_ADI = { hepsi: "Hepsi", kelime: "Kelime", karsilik: "Osmanlıca karşılık", deyim: "Deyim / atasözü",
    beyit: "Beyit veya cümle ara", sanat: "Sanat / terim", yazar: "Yazar / eser" };

  // Beyit / cümle sonucu: dizeler (aranan kelimeler işaretli), şiir, eser, tarih, yazar
  const beyitKart = x => `
    <div class="tanik derlem">
      <div class="beyit">${x.dizeler.map(d => `<span class="misra">${vurgula(d.metin, d.vurgu)}</span>`).join("")}</div>
      ${x.dizeler.some(d => d.ceviri) ? `<div class="aciklama">Türkiye Türkçesi: ${kacis(x.dizeler.map(d => d.ceviri).filter(Boolean).join(" / "))}</div>` : ""}
      <div class="kaynak-kunye"><span>${x.yazar ? yazarBag(x.yazar, x.yazar_id) : "<i>Yazarı bilinmiyor</i>"}${x.yasam ? ` (${kacis(x.yasam)})` : ""} ·
          <a href="#/metin/${x.metin_id}"><i>${kacis(x.siir || x.eser || "")}</i></a>${x.eser && x.siir && x.eser !== x.siir ? `, ${kacis(x.eser)}` : ""}${x.tarih ? `, ${kacis(x.tarih)}` : ""}
          ${x.donem ? `<span class="rozet donem">${kacis(DONEMLER[x.donem]?.ad || "")}</span>` : ""}</span>
        <span><a class="tus kucuk" href="${cozumleBag(x.dizeler.map(d => d.metin).join(" / "))}">Çözümle</a>
          ${x.url ? `<a class="tus kucuk" href="${kacis(x.url)}" target="_blank" rel="noopener">Vikikaynak ↗</a>` : ""}</span></div>
    </div>`;
  const gecmis = () => depo.al("bengu-rehber-gecmis", []);

  function rehberSayfasi(soru = "", kapsam = "hepsi") {
    if (!KAPSAM_ADI[kapsam]) kapsam = "hepsi";
    const hedefBag = (s, k) => "#/rehber/" + encodeURIComponent(s) + (k && k !== "hepsi" ? "/" + k : "");
    icerik.innerHTML = `
      <h2 class="bolum-baslik">Rehber ✦</h2>
      <section class="kart suslu rehber-kutu">
        <p class="rehber-giris">Sorunuzu kendi cümlenizle yazın; yarım hatırladığınız bir atasözünü, şairi ya da beyti de sorabilirsiniz.
          Rehber sözlükte ve edebî metinlerde arar; gösterdiği her şey kaynağı belli sözlük kaydı ya da beyittir.</p>
        <form id="rehberForm" class="ceviri-form" autocomplete="off">
          <input id="rehberKutu" value="${kacis(soru)}" placeholder="ör. kararsız biri için uzun bir atasözü · aklımda bir beyit var: …">
          <button type="submit" class="ara-tus ceviri-tus">Sor</button>
        </form>
        <div class="kapsam-secici" role="radiogroup" aria-label="Arama kapsamı">${Object.entries(KAPSAM_ADI).map(([k, ad]) =>
          `<button type="button" class="kapsam-cip ${k === kapsam ? "secili" : ""}" data-kapsam="${k}" aria-pressed="${k === kapsam}">${kacis(ad)}</button>`).join("")}</div>
        <div class="ornek-kelimeler">Örnekler: ${REHBER_ORNEK.map(o => `<a href="#/rehber/${encodeURIComponent(o)}">${kacis(o)}</a>`).join("")}</div>
        ${gecmis().length ? `<div class="ornek-kelimeler gecmis">Son sorularınız: ${gecmis().map(o => `<a href="#/rehber/${encodeURIComponent(o)}">${kacis(o)}</a>`).join("")}
          <button class="tus kucuk" id="gecmisSil" type="button">temizle</button></div>` : ""}
        <p class="yontem-notu" id="rehberDurum"></p>
      </section>
      <div id="rehberSonuc"></div>`;
    const kutu = $("#rehberKutu");
    let secili = kapsam;
    $("#rehberForm").onsubmit = e => { e.preventDefault(); const v = kutu.value.trim(); if (v) location.hash = hedefBag(v, secili); };
    icerik.querySelectorAll(".kapsam-cip").forEach(b => b.onclick = () => {
      secili = b.dataset.kapsam;
      icerik.querySelectorAll(".kapsam-cip").forEach(x => { x.classList.toggle("secili", x === b); x.setAttribute("aria-pressed", x === b); });
      const v = kutu.value.trim();
      if (v) location.hash = hedefBag(v, secili); else kutu.focus();
    });
    $("#gecmisSil")?.addEventListener("click", () => { depo.koy("bengu-rehber-gecmis", []); rehberSayfasi(soru, kapsam); });
    if (soru) depo.koy("bengu-rehber-gecmis", [soru, ...gecmis().filter(g => g !== soru)].slice(0, 8));
    api("durum").then(d => {
      $("#rehberDurum").innerHTML = d.anlamsal
        ? `✦ Anlamsal arama açık: bilgisayarınızda çalışan anlam modeli (${kacis(d.model || "e5")}) anlamca yakın kayıtları da bulur; metin üretmez.`
        : "Anlamsal arama kapalı (model yüklü değil). Rehber kural tabanlı çözümleyiciyle çalışıyor.";
    }).catch(() => {});
    if (soru) return rehberSonuc(soru, kapsam);
    kutu.focus();
  }

  // Kural tabanlı çözümleyici zayıf kaldığında yapay zekâ soruyu Rehber'in anladığı kalıplara çevirir (yanıt üretmez).
  async function rehberYorumla(soru, kapsam, bos) {
    const kutu = $("#rehberYorum");
    if (!kutu) return;
    kutu.innerHTML = `<p class="yontem-notu">✦ Rehber sorunuzu yapay zekâyla yeniden yorumluyor…</p>`;
    let y;
    try { y = await api("rehber_yorumla", { q: soru }); } catch { y = null; }
    if (!y?.sorular?.length) { kutu.innerHTML = ""; return; }
    if (bos) return rehberSonuc(y.sorular[0].soru, kapsam, 1, { asil: soru, yorum: y });
    kutu.innerHTML = `<div class="rehber-oneriler yorum-oneri"><span>✦ Şunu mu demek istediniz?</span>
      ${y.sorular.map(o => `<a class="tanik-cip" href="#/rehber/${encodeURIComponent(o.soru)}">${kacis(o.soru)}</a>`).join("")}
      ${y.aciklama ? `<span class="yontem-notu">${kacis(y.aciklama)} (${kacis(y.saglayici || "yapay zekâ")})</span>` : ""}</div>`;
  }

  async function rehberSonuc(soru, kapsam = "hepsi", sayfa = 1, yorumdan = null) {
    const hedef = $("#rehberSonuc");
    hedef.innerHTML = `<p class="bos" style="text-align:center">Aranıyor…</p>`;
    const r = await api("rehber", { q: soru, kapsam, sayfa });
    const yorumNotu = yorumdan ? `<div class="kok-notu">✦ “${kacis(yorumdan.asil)}” için doğrudan sonuç çıkmadı; Rehber sorunuzu yapay zekâyla
      <a href="#/rehber/${encodeURIComponent(soru)}">“${kacis(soru)}”</a> olarak yorumladı${yorumdan.yorum.aciklama ? ` (${kacis(yorumdan.yorum.aciklama)})` : ""}.
      Gösterilenler yine sözlükten ve kaynaklı metinlerden gelir.</div>` : "";
    const yorumAc = !yorumdan && kapsam === "hepsi" && sayfa === 1;
    const dolu = b => Array.isArray(b.veri) ? b.veri.length : (b.veri?.satirlar?.length ?? b.veri?.oneriler?.length ?? 1);
    if (!r.bolumler.length || r.bolumler.every(b => !dolu(b))) {
      hedef.innerHTML = yorumNotu + `<div id="rehberYorum"></div><div class="kok-notu">Bu soruya uygun sonuç bulunamadı. <a href="#/ara/${encodeURIComponent(r.kavram || soru)}">“${kacis(r.kavram || soru)}” için düz sözlük araması yapın →</a></div>`;
      if (yorumAc) rehberYorumla(soru, kapsam, true);
      return;
    }
    const anlayis = `
      <div class="rehber-anlayis">
        <span class="anlayis-baslik">✦ Anladığım:</span>
        <span class="anlayis-cip niyet">${kacis(kapsam !== "hepsi" ? "Kapsam: " + KAPSAM_ADI[kapsam] : (NIYET_ADI[r.niyet] || "Sözlük araması"))}</span>
        ${r.kavram && !["cozumle", "dize"].includes(r.niyet) ? `<span class="anlayis-cip">Kavram: <b>${kacis(r.kavram)}</b></span>` : ""}
        ${r.anlasilan.map(a => `<span class="anlayis-cip">${kacis(a.etiket)}</span>`).join("")}
        <a class="anlayis-duz" href="#/ara/${encodeURIComponent(r.niyet === "cozumle" ? soru : (r.kavram || soru))}">Yanlış mı anladım? Düz sözlük araması →</a>
      </div>
      ${r.ozet ? `<p class="rehber-ozet">${kacis(r.ozet)}</p>` : ""}`;
    const oneriHTML = r.oneriler?.length ? `<div class="rehber-oneriler"><span>Bunları da sorabilirsiniz:</span>
      ${r.oneriler.map(o => `<a class="tanik-cip" href="#/rehber/${encodeURIComponent(o)}">${kacis(o)}</a>`).join("")}</div>` : "";
    const bolumHTML = b => {
      let govde = "";
      if (b.tip === "karsilik") govde = trOtaHTML(b.veri, false);
      else if (b.tip === "anlam") govde = otaTrHTML(b.veri);
      else if (b.tip === "kelimeler") govde = b.veri.length ? `<div class="liste-izgara">${b.veri.map(kelimeKart).join("")}</div>` : `<p class="bos">Uygun kayıt bulunamadı.</p>`;
      else if (b.tip === "tanik") govde = b.veri.satirlar.map(satirKart).join("");
      else if (b.tip === "tanik_tema" || b.tip === "tanik_anlam") govde = b.veri.map(satirKart).join("");
      else if (b.tip === "beyitler") {
        const v = b.veri;
        govde = v.satirlar.length ? v.satirlar.map(beyitKart).join("") +
          (v.yol === "anlam" ? `<p class="yontem-notu">Birebir eşleşme bulunamadı; anlamca yakın dizeler gösteriliyor.</p>`
            : v.yakin ? `<p class="yontem-notu">Birebir geçmiyor; en yakın söyleyişler gösteriliyor.</p>` : "") +
          `<p class="beyit-sayfasi-bag"><a href="#/beyit/${encodeURIComponent(v.sorgu)}">${v.toplam > v.satirlar.length ? `${sayi(v.toplam)} sonucun tümünü` : "Bu aramayı"} Beyit sayfasında aç →</a> <span class="yontem-notu">şaire, döneme, vezne göre süzme ve kelime açıklamaları</span></p>` +
          (b.kapsam && kapsam !== "hepsi" && v.sayfa * v.boyut < v.toplam ? `<button class="tus daha-tus" id="rehberDaha" data-sayfa="${v.sayfa + 1}">Daha fazla (${sayi(v.toplam - v.sayfa * v.boyut)})</button>` : "")
          : `<p class="bos">Uygun beyit bulunamadı.</p>`;
      }
      else if (b.tip === "cozumleme") govde = cozumlemeHTML(b.veri);
      else if (b.tip === "dize_arastir") govde = `<div id="dizeArastirma" data-metin="${kacis(b.veri.metin)}" data-ipucu="${kacis(b.veri.ipucu || "")}">
          ${b.veri.otomatik ? `<p class="yontem-notu">Bu dize Bengü'nün yerel derleminde (telifsiz, kamu malı metinler) bulunamadı. Rehber açık kaynaklarda arıyor…</p>`
            : `<p style="text-align:center"><button class="tus" id="dizeArastirTus" type="button">✦ Rehber internette de arasın</button></p>`}</div>`;
      else if (b.tip === "kafiye") govde = kafiyeHTML(b.veri);
      else if (b.tip === "koken") govde = kokenHTML(b.veri);
      else if (b.tip === "karsilastir") govde = karsilastirHTML(b.veri);
      else if (b.tip === "yazar") govde = yazarKartHTML(b.veri);
      else if (b.tip === "yazarlar") govde = `<div class="yazar-izgara">${b.veri.map(y => `
        <a class="kart yazar-kart" href="#/yazar/${y.id}"><div class="yazar-harf">${kacis((y.gorunen || y.ad)[0])}</div>
          <div><h3>${kacis(y.gorunen || y.ad)}</h3><div class="yazar-yasam">${kacis(y.yasam)}</div>
          <p>${kacis(y.biyografi.split(". ")[0])}.</p></div></a>`).join("")}</div>`;
      const not = b.tip === "tanik_anlam" ? ""
        : b.tip === "tanik_tema" ? "" : "";
      return `<section class="rehber-bolum"><h3 class="alt-baslik">${kacis(b.baslik)}</h3>${not}${govde}</section>`;
    };
    hedef.innerHTML = yorumNotu + anlayis + `<div id="rehberYorum"></div>` + r.bolumler.map(bolumHTML).join("") + oneriHTML;
    if (yorumAc && r.niyet === "ara" && soru.trim().split(/\s+/).length >= 3) rehberYorumla(soru, kapsam, false);
    const dizeKutu = $("#dizeArastirma");
    if (dizeKutu) {
      const basla = () => dizeArastir(dizeKutu.dataset.metin, dizeKutu.dataset.ipucu, dizeKutu);
      if (r.bolumler.find(b => b.tip === "dize_arastir")?.veri.otomatik) basla();
      else $("#dizeArastirTus")?.addEventListener("click", basla);
    }
    cozumlemeArastir(hedef);
    hedef.querySelectorAll("[data-kopya]").forEach(b => b.onclick = () => kopyalaMetin(b.dataset.kopya));
    $("#rehberDaha")?.addEventListener("click", e => rehberSonuc(soru, kapsam, +e.target.dataset.sayfa).catch(hata));
  }

  // ---------- Yönlendirme ----------
  function yonlendir() {
    const h = location.hash.slice(1) || "/";
    const coz = p => { try { return decodeURIComponent(p); } catch { return p; } };  // bozuk % kodlaması sayfayı durdurmasın
    const [, yol, a1, a2, a3] = h.split("/").map(coz);
    $("#baglantiPanel").hidden = true;
    $("#ozelHarfler").hidden = true;
    document.querySelectorAll(".sekmeler a").forEach(a => a.classList.toggle("aktif",
      a.dataset.sekme === ({ "": "ana", donem: "donemler", madde: "", ara: "", yazar: "yazarlar", metin: "yazarlar" }[yol] ?? yol)));
    let is;
    const ekSayfa = window.BenguEk?.sayfalar[yol];
    if (ekSayfa) is = ekSayfa(a1, a2);
    else if (yol === "ara") {
      $("#aramaKutusu").value = a1 || "";
      const sec = a2?.startsWith("kaynak=") ? { kaynak: a2.slice(7).split(",") } : {};
      is = sonucSayfasi(a1 || "", sec);
    }
    else if (yol === "madde") is = maddeSayfasi(a1);
    else if (yol === "donem" && DONEMLER[a1]) is = donemSayfasi(a1, a2 || "", 1, a3 || "");
    else if (yol === "ceviri") is = ceviriSayfasi(a1 || "tr-ota", a2 || "");
    else if (yol === "metin") is = metinSayfasi(a1, a2);
    else if (yol === "rehber") is = rehberSayfasi(a1 || "", a2 || "hepsi");
    else if (yol === "donemler") is = donemlerSayfasi();
    else if (yol === "yazarlar") is = yazarlarSayfasi();
    else if (yol === "yazar") is = yazarSayfasi(a1);
    else if (yol === "kaynaklar") is = kaynaklarSayfasi();
    else if (yol === "ayarlar") is = ayarlarSayfasi();
    else is = anaSayfa();
    is?.catch(hata);
    window.scrollTo(0, 0);
  }
  window.addEventListener("hashchange", yonlendir);

  $("#aramaFormu").addEventListener("submit", e => {
    e.preventDefault();
    const q = $("#aramaKutusu").value.trim();
    // Soru cümlesi gibi görünüyorsa Rehber'e, tek kelime / kalıpsa doğrudan sözlüğe
    if (q) location.hash = (gorunum().yonlendir && SORU_GIBI.test(q) && q.split(/\s+/).length >= 2 ? "#/rehber/" : "#/ara/") + encodeURIComponent(q);
  });

  // Yazarken öneri (otomatik tamamlama)
  const kutuA = $("#aramaKutusu"), oneriler = $("#oneriler");
  kutuA.addEventListener("input", () => {
    clearTimeout(kutuA.t);
    kutuA.t = setTimeout(async () => {
      const l = await api("oneri", { q: kutuA.value }).catch(() => []);
      oneriler.innerHTML = (l || []).map(b => `<option value="${kacis(b)}">`).join("");
    }, 150);
  });

  // Özel harf klavyesi
  const harfler = ["â", "î", "û", "ā", "ī", "ū", "ḥ", "ḫ", "ḳ", "ṭ", "ṣ", "ẓ", "ż", "ñ", "ŋ", "ʿ"];
  const ozel = $("#ozelHarfler");
  ozel.innerHTML = harfler.map(h => `<button type="button">${h}</button>`).join("");
  $("#osmTus").onclick = () => { ozel.hidden = !ozel.hidden; };
  ozel.addEventListener("click", e => {
    if (e.target.tagName !== "BUTTON") return;
    const p = kutuA.selectionStart ?? kutuA.value.length;
    kutuA.value = kutuA.value.slice(0, p) + e.target.textContent + kutuA.value.slice(kutuA.selectionEnd ?? p);
    kutuA.focus(); kutuA.setSelectionRange(p + 1, p + 1);
  });

  // ---------- Bağlantı durumu (wi-fi) ----------
  const tus = $("#baglantiTus"), panel = $("#baglantiPanel");
  function panelCiz() {
    panel.innerHTML = navigator.onLine ? `
      <h3>İnternet bağlantısı var</h3>
      <p>Sözlük her zaman bilgisayarınızdaki veriyle çalışır. Anlamı olmayan bir maddede “Rehber'e sor” ya da “Çevrimiçi ara” düğmesine bastığınızda
        Vikisözlük ve Redhouse 1890 gibi açık kaynaklar da taranır. <a href="#/ayarlar">Ayarlar</a></p>` : `
      <h3>Çevrimdışı çalışıyorsunuz</h3>
      <p>Bengü bilgisayarınızdaki sözlükle tam olarak çalışmaya devam ediyor. Çevrimiçi arama yalnız internet varken kullanılabilir.</p>`;
  }
  function durumGuncelle(degisti) {
    const acik = navigator.onLine;
    tus.classList.toggle("cevrimici", acik);
    $("#baglantiYazi").textContent = acik ? "Çevrimiçi" : "Çevrimdışı";
    tus.title = acik ? "Çevrimiçi: istenirse açık kaynaklar da taranabilir" : "Çevrimdışı: yerel sözlük";
    panelCiz();
    if (degisti) bildir(acik ? "İnternet bağlantısı bulundu." : "Bağlantı kesildi: yerel sözlükle devam ediliyor.");
  }
  tus.onclick = e => { e.stopPropagation(); panel.hidden = !panel.hidden; };
  document.addEventListener("click", e => {
    if (!panel.hidden && !panel.contains(e.target)) panel.hidden = true;
    if (!ozel.hidden && !ozel.contains(e.target) && e.target.id !== "osmTus") ozel.hidden = true;
  });
  window.addEventListener("online", () => durumGuncelle(true));
  window.addEventListener("offline", () => durumGuncelle(true));

  durumGuncelle(false);

  // Masaüstü uygulaması: pencere açık olduğu sürece sunucuya "buradayım" sinyali (kapanınca sunucu da kapanır).
  // Pencere kapanırken bunu ayrıca bildirir; arka planda yavaşlayan sinyaller kapanma sanılmasın diye.
  const pencereKimlik = Math.random().toString(36).slice(2, 12);
  const nabiz = () => fetch(`/api/nabiz?p=${pencereKimlik}`, { cache: "no-store" }).catch(() => {});
  nabiz();
  setInterval(nabiz, 5000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) nabiz(); });
  window.addEventListener("focus", nabiz);
  window.addEventListener("pageshow", nabiz);
  window.addEventListener("pagehide", () => {
    try { navigator.sendBeacon("/api/kapat", JSON.stringify({ p: pencereKimlik })); } catch { /* yoksay */ }
  });
  api("durum").then(d => {
    const alt = document.querySelector(".alt p");
    if (alt && d?.surum) alt.insertAdjacentHTML("afterbegin", `Sürüm ${kacis(d.surum)} · `);
  }).catch(() => {});

  // Güncelleme denetimi (yalnız internet varken; GitHub'dan yalnız son sürüm numarası sorulur)
  function guncellemeDenetle() {
    if (!navigator.onLine) return;
    api("guncelleme").then(g => {
      if (!g?.yeni_var || depo.al("bengu-gec-surum", "") === g.son) return;
      const s = document.createElement("div");
      s.className = "guncelleme-seridi";
      s.innerHTML = `<span>✦ <b>Bengü ${kacis(g.son)}</b> yayımlandı (kullandığınız: ${kacis(g.mevcut)}).</span>
        <a class="tus dolu" href="${kacis(g.adres)}" target="_blank" rel="noopener">İndir</a>
        <button class="tus" type="button">Sonra</button>`;
      s.querySelector("button").onclick = () => { depo.koy("bengu-gec-surum", g.son); s.remove(); };
      document.querySelector(".ust").insertAdjacentElement("afterend", s);
    }).catch(() => {});
  }
  setTimeout(guncellemeDenetle, 3000);
  window.addEventListener("online", () => setTimeout(guncellemeDenetle, 2000));

  window.BenguEk?.baslat({ icerik, api, kacis, sayi, bag, bildir, depo, defter, yukleniyor, hata, rozetKoken, yonlendir,
    vurgula, yazarBag, cozumlemeArastir, dizeArastir });
  yonlendir();
})();
