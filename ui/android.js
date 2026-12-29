// Bengü — Android köprüsü. Öteki betiklerden önce yüklenir; yalnız uygulamada bulunur (sunucu.py, html[data-android]).
// 1) WebView'de olmayan tarayıcı işlerini (yazdırma, dosya indirme, pano, seslendirme, paylaşma) telefonun kendi işlevlerine bağlar.
// 2) Telefon düzenini kurar: alt menü, bütün sayfalar penceresi, sesli arama, açılıp kapanan süzgeç.
// Uygulamanın verdiği nesne: window.BenguTelefon (Kopru.kt). Tarayıcıda (sınamada) yoktur; her çağrı buna dayanıklıdır.
(function () {
  "use strict";
  const T = window.BenguTelefon;
  const $ = (s, k = document) => k.querySelector(s);
  const kok = document.documentElement;

  // ---------- Görünüm: kullanıcı elle seçmedikçe telefonun gece ayarına uyar ----------
  const gece = matchMedia("(prefers-color-scheme: dark)");
  const temaOku = () => { try { return JSON.parse(localStorage.getItem("bengu-tema")); } catch { return null; } };
  const oto = () => localStorage.getItem("bengu-tema-elle") !== "1";
  function sistemTemasi() {
    if (!oto()) return;
    try { localStorage.setItem("bengu-tema", JSON.stringify(gece.matches ? "gece" : "kagit")); } catch { /* yoksay */ }
    kok.classList.toggle("gece", gece.matches);
  }
  sistemTemasi();
  kok.classList.toggle("gece", temaOku() === "gece");
  gece.addEventListener("change", sistemTemasi);
  const cubukRengi = () => T?.tema(kok.classList.contains("gece"));
  new MutationObserver(cubukRengi).observe(kok, { attributes: true, attributeFilter: ["class"] });
  cubukRengi();

  // ---------- Tarayıcı işlevlerinin telefondaki karşılığı ----------
  if (T) {
    window.print = () => T.yazdir(document.title);

    // Dosya indirme: <a download href="blob:…"> tıklanınca dosya İndirilenler'e yazılır
    const bloblar = new Map(), asil = URL.createObjectURL.bind(URL), birak = URL.revokeObjectURL.bind(URL);
    URL.createObjectURL = b => { const u = asil(b); if (b instanceof Blob) bloblar.set(u, b); return u; };
    URL.revokeObjectURL = u => { bloblar.delete(u); birak(u); };
    const kodla = blob => new Promise((c, h) => {
      const o = new FileReader();
      o.onload = () => c(o.result.slice(o.result.indexOf(",") + 1));
      o.onerror = () => h(o.error);
      o.readAsDataURL(blob);
    });
    document.addEventListener("click", e => {
      const a = e.target.closest?.("a[download]"), b = a && bloblar.get(a.href);
      if (!b) return;
      e.preventDefault();
      kodla(b).then(v => T.kaydet(a.download, b.type.split(";")[0] || "application/octet-stream", v));
    }, true);

    const pano = {
      writeText: async m => { T.kopyala(String(m)); },
      // Resim panoya, öteki türler düz metin olarak
      write: async ogeler => {
        for (const o of ogeler) {
          const tur = o.types.find(t => t.startsWith("image/"));
          if (tur) T.resimKopyala(await kodla(await o.getType(tur)));
          else T.kopyala(await (await o.getType("text/plain")).text(), o.types.includes("text/html") ? await (await o.getType("text/html")).text() : "");
        }
      },
      readText: async () => T.panoOku(),
    };
    try { Object.defineProperty(navigator, "clipboard", { value: pano, configurable: true }); } catch { /* yoksay */ }
    if (!window.ClipboardItem) window.ClipboardItem = class {
      constructor(v) { this.v = v; this.types = Object.keys(v); }
      async getType(t) { return this.v[t]; }
    };

    // Seslendirme (kesif.js): WebView'de speechSynthesis yoktur, telefonun kendi sesi kullanılır
    if (!window.speechSynthesis) {
      window.SpeechSynthesisUtterance = function (metin) { this.text = metin; };
      window.speechSynthesis = {
        getVoices: () => T.sesVar() ? [{ lang: "tr-TR", name: "Telefon" }] : [],
        speak: s => T.seslendir(s.text), cancel: () => T.sus(), addEventListener() {}, removeEventListener() {},
      };
    }
  }

  // ---------- Alt menü ----------
  const cizim = d => `<svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true">${d}</svg>`;
  const S = {
    ana: '<path d="M4 11l8-7 8 7v8a1 1 0 0 1-1 1h-5v-6h-4v6H5a1 1 0 0 1-1-1z"/>',
    rehber: '<path d="M12 3l2.2 6.3L21 12l-6.8 2.7L12 21l-2.2-6.3L3 12l6.8-2.7z"/>',
    beyit: '<path d="M20 4c-8 0-13 5-14 13l-2 3M8 14c5 1 9-2 12-10M10 10h5"/>',
    defterim: '<path d="M6 3h12v18l-6-4-6 4z"/>',
    menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
    derlem: '<circle cx="11" cy="11" r="6"/><path d="M15.5 15.5L21 21M8.5 11h5"/>',
    ceviri: '<path d="M4 8h14l-4-4M20 16H6l4 4"/>',
    atolye: '<path d="M4 20l4-1L19 8l-3-3L5 16zM14 7l3 3"/>',
    alistirma: '<path d="M9 6h11M9 12h11M9 18h11M4 6l1 1 2-2M4 12l1 1 2-2M4 18l1 1 2-2"/>',
    ders: '<path d="M3 9l9-4 9 4-9 4zM7 11v5c3 2 7 2 10 0v-5"/>',
    donemler: '<circle cx="12" cy="12" r="8"/><path d="M12 7v5l3 2"/>',
    yazarlar: '<circle cx="12" cy="8" r="4"/><path d="M4 20c1-5 15-5 16 0"/>',
    sanatlar: '<path d="M12 4c4 4 4 7 0 9-4-2-4-5 0-9zM12 13c5-2 8 0 8 4-4 2-7 0-8-4zM12 13c-5-2-8 0-8 4 4 2 7 0 8-4z"/>',
    kaynaklar: '<path d="M4 5h6a2 2 0 0 1 2 2v13a2 2 0 0 0-2-2H4zM20 5h-6a2 2 0 0 0-2 2v13a2 2 0 0 1 2-2h6z"/>',
    ayarlar: '<circle cx="12" cy="12" r="3"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M5.6 18.4l2.1-2.1M16.3 7.7l2.1-2.1"/>',
    yardim: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.3-1 .8-1 1.7M12 17h.01"/>',
    gece: '<path d="M20 14A8 8 0 0 1 10 4a8 8 0 1 0 10 10z"/>',
    ses: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>',
  };
  const ALT = [["ana", "Sözlük", "#/"], ["rehber", "Rehber", "#/rehber"], ["beyit", "Beyit", "#/beyit"], ["defterim", "Defterim", "#/defterim"]];
  const HEPSI = [["ceviri", "Çeviri"], ["atolye", "Atölye"], ["alistirma", "Alıştırma"], ["derlem", "Derlem"], ["ders", "Ders"], ["donemler", "Dönemler"],
    ["yazarlar", "Yazarlar"], ["sanatlar", "Edebî Sanatlar"], ["kaynaklar", "Kaynaklar"], ["ayarlar", "Ayarlar"], ["yardim", "Yardım"]];
  let kagit, perde;
  const kagitAcik = () => kagit?.classList.contains("acik");
  function kagitAyarla(ac) {
    kagit.classList.toggle("acik", ac);
    perde.classList.toggle("acik", ac);
    $("#anMenuTus").setAttribute("aria-expanded", String(ac));
    if (ac) $(".an-durum", kagit).textContent = $("#baglantiYazi")?.textContent === "Okul kipi" ? "Okul kipi açık: Bengü internete bağlanmaz."
      : navigator.onLine ? "İnternet var: çevrimiçi kaynaklar da kullanılabilir." : "İnternet yok: sözlük telefonunuzdaki veriyle çalışıyor.";
  }

  const sayfaAdi = () => (location.hash.split("/")[1] || "").split("?")[0];
  function isaretle() {
    const y = sayfaAdi();
    kok.dataset.anSayfa = y;
    const alt = { "": "ana", madde: "ana", ara: "ana" }[y] ?? y;
    document.querySelectorAll(".an-menu [data-s], .an-izgara [data-s]").forEach(a => a.classList.toggle("aktif", a.dataset.s === alt));
    $("#anMenuTus")?.classList.toggle("aktif", HEPSI.some(([k]) => k === alt) || ["donem", "yazar", "metin"].includes(alt));
  }
  isaretle();

  const yaziMi = o => o?.matches?.("textarea, input:not([type=checkbox], [type=radio], [type=button], [type=file], [type=range])");

  document.addEventListener("DOMContentLoaded", () => {
    document.body.insertAdjacentHTML("beforeend", `
      <nav class="an-menu" aria-label="Ana menü">${ALT.map(([k, ad, h]) => `<a href="${h}" data-s="${k}">${cizim(S[k])}<span>${ad}</span></a>`).join("")}
        <button type="button" id="anMenuTus" aria-expanded="false" aria-controls="anKagit">${cizim(S.menu)}<span>Tümü</span></button></nav>
      <div class="an-perde"></div>
      <div class="an-kagit" id="anKagit" role="dialog" aria-label="Bütün sayfalar"><div class="an-izgara">
        ${HEPSI.map(([k, ad]) => `<a href="#/${k}" data-s="${k}">${cizim(S[k])}${ad}</a>`).join("")}
        <button type="button" id="anTema">${cizim(S.gece)}Gece / gündüz</button></div><p class="an-durum"></p></div>`);
    kagit = $("#anKagit");
    perde = $(".an-perde");
    $("#anMenuTus").onclick = () => kagitAyarla(!kagitAcik());
    perde.onclick = () => kagitAyarla(false);
    kagit.addEventListener("click", e => e.target.closest("a") && kagitAyarla(false));
    $("#anTema").onclick = () => $("#temaTus")?.click();
    // Görünüm elle değiştirildiyse artık telefonun ayarı izlenmez
    document.addEventListener("click", e => { if (e.target.closest?.("#temaTus")) localStorage.setItem("bengu-tema-elle", "1"); }, true);
    const kutu = $("#aramaKutusu");
    kutu.placeholder = "Kelime, deyim, beyit…";
    kutu.setAttribute("enterkeyhint", "search");
    if (T?.sesliAramaVar()) {
      $("#osmTus").insertAdjacentHTML("afterend", `<button type="button" class="an-ses" id="anSes" aria-label="Sesle ara">${cizim(S.ses)}</button>`);
      $("#anSes").onclick = () => T.sesliArama();
    }
    isaretle();
  });
  window.addEventListener("hashchange", () => { isaretle(); if (kagitAcik()) kagitAyarla(false); });
  // Sayfa açılınca yazı kutusuna kendiliğinden odaklanan yerler telefonda klavyeyi açıp ekranı kapatırdı
  let sonGezinti = performance.now(), izinli = false;
  window.addEventListener("hashchange", () => { sonGezinti = performance.now(); }, true);
  const asilOdak = HTMLElement.prototype.focus;
  HTMLElement.prototype.focus = function (s) { if (izinli || !yaziMi(this) || performance.now() - sonGezinti > 1500) asilOdak.call(this, s); };
  // Ekran döndürülünce ya da görünüm değişince WebView de ilk kutuya kendiliğinden odaklanabilir: dokunulmadıysa geri alınır
  let sonDokunus = -1e6;
  addEventListener("pointerdown", () => { sonDokunus = performance.now(); }, true);
  document.addEventListener("focusin", e => {
    const t = performance.now();
    if (yaziMi(e.target) && !izinli && t - sonGezinti < 1500 && t - sonDokunus > 1500) return e.target.blur();
    kok.classList.toggle("an-yaziyor", !!yaziMi(e.target));
  });
  document.addEventListener("focusout", () => kok.classList.remove("an-yaziyor"));

  // Arama sonuçlarındaki süzgeç: her çizimde önüne aç / kapa düğmesi konur; seçim yapılınca açık kalır
  let suzgecAcik = false;
  new MutationObserver(() => {
    const s = $("#suzgec");
    if (!s || s.previousElementSibling?.classList.contains("an-suzgec-tus")) return;
    if (!s.querySelector("input:checked")) suzgecAcik = false;
    const n = s.querySelectorAll("input:checked").length, t = document.createElement("button");
    t.type = "button";
    t.className = "tus an-suzgec-tus";
    const yaz = () => { s.classList.toggle("an-acik", suzgecAcik); t.textContent = (suzgecAcik ? "Süzgeci kapat" : "Süz") + (n ? ` (${n} seçili)` : ""); t.setAttribute("aria-expanded", String(suzgecAcik)); };
    t.onclick = () => { suzgecAcik = !suzgecAcik; yaz(); };
    s.before(t);
    yaz();
  }).observe(document, { childList: true, subtree: true });

  // ---------- Yapay zekânın yazdığı metni bildirme (Google Play koşulu) ----------
  // Metin seçilir seçilmez ekrandan kalkar; geliştiriciye ulaşması için hazır doldurulmuş bildirim sayfası önerilir.
  function bildir(uyari) {
    const metin = uyari.closest(".yapay-tahmin")?.querySelector(".yapay-metin") || uyari.closest(".int-alt")?.parentElement.querySelector(".int-sentez") || uyari.closest(".arastirma, .by-yorum-kart");
    const d = document.createElement("dialog");
    d.className = "an-bildir";
    d.innerHTML = `<h3>Bu metni bildir</h3><p>Yapay zekânın yazdığı metinde ne var?</p>
      ${["Yanlış ya da uydurma bilgi", "Kırıcı ya da uygunsuz içerik", "Başka bir sorun"].map(n => `<button type="button" class="tus" data-neden="${n}">${n}</button>`).join("")}
      <button type="button" class="tus" data-kapat>Vazgeç</button>`;
    d.onclick = e => {
      const neden = e.target.dataset.neden;
      if (neden) {
        const g = new URLSearchParams({ title: "Yapay zekâ metni bildirimi: " + neden,
          body: `Sayfa: ${decodeURIComponent(location.hash).slice(0, 300)}\n\nMetin:\n${(metin?.innerText || "").slice(0, 1500)}\n\nAçıklama:\n` });
        if (metin) metin.innerHTML = `<p class="bos">Bildirdiğiniz metin kaldırıldı.</p>`;
        uyari.remove();
        d.innerHTML = `<h3>Metin kaldırıldı</h3><p>Bengü'yü geliştirenlerin de görmesi için bildirimi gönderebilirsiniz. Bildirim herkese açık bir sayfada yayımlanır.</p>
          <a class="tus" target="_blank" rel="noopener" href="https://github.com/MiracLight/bengu-sozluk/issues/new?${g}">Bildirimi gönder</a>
          <button type="button" class="tus" data-kapat>Kapat</button>`;
      } else if (e.target.closest("[data-kapat], a")) d.close();
    };
    d.onclose = () => d.remove();
    document.body.append(d);
    d.showModal();
  }
  new MutationObserver(() => document.querySelectorAll(".yapay-uyari:not([data-an])").forEach(u => {
    u.dataset.an = "1";
    const t = document.createElement("button");
    t.type = "button";
    t.className = "tus kucuk";
    t.textContent = "Bildir";
    t.onclick = () => bildir(u);
    u.append(" ", t);
  })).observe(document, { childList: true, subtree: true });

  // ---------- Uygulamanın çağırdıkları ----------
  window.BenguAndroid = {
    // Geri tuşu: önce açık pencere ya da liste kapanır. true: iş görüldü, sayfa değişmesin
    geri() {
      const d = [...document.querySelectorAll("dialog[open]")].pop();
      if (d) { d.close(); return true; }
      if (kagitAcik()) { kagitAyarla(false); return true; }
      const oneri = $("#oneriKutu"), panel = $("#baglantiPanel"), harf = $("#ozelHarfler");
      for (const x of [harf, panel]) if (x && !x.hidden) { x.hidden = true; return true; }
      if (oneri && !oneri.hidden) { document.activeElement?.blur(); oneri.hidden = true; return true; }
      return false;
    },
    // Başka uygulamadan gelen ya da sesle söylenen metin: kısa ise sözlükte, dize ya da cümle ise Rehber'de
    ara(metin) {
      const m = String(metin || "").replace(/[ \t]+/g, " ").replace(/\s*\n\s*/g, " / ").trim().slice(0, 300).replace(/^[\s“"'‘(]+|[\s”"'’).,;:!?…]+$/g, "");
      if (!m) return;
      location.hash = m.split(" ").length <= 3 ? "#/ara/" + encodeURIComponent(m) : "#/rehber/" + encodeURIComponent("çözümle: " + m);
    },
    resimPaylas: b => new Promise(c => { const o = new FileReader(); o.onload = () => c(T.resimPaylas(o.result.slice(o.result.indexOf(",") + 1))); o.readAsDataURL(b); }),
    git(h) { location.hash = h; },
    odakla() {
      location.hash = "#/";
      T?.klavye(false);
      setTimeout(() => { izinli = true; const k = $("#aramaKutusu"); k?.focus(); k?.select(); izinli = false; T?.klavye(true); }, 350);
    },
    kaydedildi(ad, adres, tur) {
      $(".an-dosya")?.remove();
      const k = document.createElement("div");
      k.className = "an-dosya";
      k.setAttribute("role", "status");
      k.innerHTML = `<span></span><button type="button" class="tus kucuk" data-i="ac">Aç</button><button type="button" class="tus kucuk" data-i="paylas">Paylaş</button>`;
      $("span", k).textContent = `${ad} kaydedildi`;
      k.onclick = e => { const i = e.target.dataset.i; if (i) { T[i === "ac" ? "dosyaAc" : "dosyaPaylas"](adres, tur); k.remove(); } };
      document.body.append(k);
      setTimeout(() => k.remove(), 9000);
    },
  };
  document.addEventListener("DOMContentLoaded", () => {
    // Madde sayfasında "Paylaş": kelime, yazılışı ve ilk anlamı düz metin olarak öteki uygulamalara gider
    window.BenguEk?.ekle({
      madde(m) {
        const eylem = $(".madde-eylemler");
        if (!eylem || !T) return;
        eylem.insertAdjacentHTML("beforeend", `<button class="tus" id="anPaylas" type="button">Paylaş</button>`);
        $("#anPaylas").onclick = () => {
          const k = m.kayitlar.find(x => x.aciklama_dili !== "en" && x.anlamlar?.length) || m.kayitlar[0];
          const osm = m.kayitlar.map(x => x.osmanli).find(Boolean);
          T.paylas(`${m.baslik}${osm ? ` (${osm})` : ""}\n${(k?.anlamlar || []).slice(0, 3).map((a, i, l) => (l.length > 1 ? `${i + 1}. ` : "") + a.metin).join("\n")}\n\n— Bengü, Türkçenin Ebedî Sözlüğü`);
        };
      },
    });
  });
})();
