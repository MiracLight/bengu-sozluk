// Bengü — Derlem taraması: bir kelimenin edebî metinlerdeki bütün geçişleri bağlamıyla (bağlamlı dizin), yüzyıl ve yazar
// sıklıkları, yanında en çok geçen kelimeler, tablo olarak indirme. Sayımlar sunucuda (cekirdek/dizin.py) yapılır.
(function () {
  "use strict";
  let B;
  const $ = (s, k = document) => k.querySelector(s);
  const e_ = s => B.kacis(s);
  const ROMA = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX", "XXI"];
  const yy = n => n ? `${ROMA[n]}. yy` : "Tarihi bilinmeyen";
  const oran = n => Number(n).toLocaleString("tr-TR", { maximumFractionDigits: 2 });
  const gelenekAdi = g => GELENEKLER[g] || g || "Belirtilmemiş";
  const SIRALA = { tarih: "Döneme göre", sol: "Soldaki kelimeye göre", sag: "Sağdaki kelimeye göre", bicim: "Kelimenin biçimine göre" };
  const ORNEK = ["gönül", "vatan", "hürriyet", "gurbet", "gonca*", "deli gönül"];
  const bos = () => ({ q: "", tam: "", gelenek: "", yuzyil: "", yazar: "", sirala: "tarih", sayfa: 1 });
  let durum = bos(), istek = 0;

  const parametre = ek => Object.fromEntries(Object.entries({ ...durum, ...ek }).filter(([, v]) => v !== ""));

  function sayfa(q = "") {
    if (q !== durum.q) durum = { ...bos(), q };
    B.icerik.innerHTML = `
      <h2 class="bolum-baslik">Derlem Taraması</h2>
      <p class="alt-aciklama">Bir kelimenin VIII. yüzyıldan bugüne edebî metinlerdeki bütün geçişleri, bağlamı ve sıklığıyla.</p>
      <form class="sayfa-ara" id="kwForm" role="search">
        <input type="search" id="kwKutu" value="${e_(durum.q)}" maxlength="80" placeholder="gönül, gönl*, deli gönül…" aria-label="Derlemde taranacak kelime">
        <button class="tus dolu" type="submit">Tara</button>
        <label class="kw-tam"><input type="checkbox" id="kwTam" ${durum.tam ? "checked" : ""}> Yalnız yazdığım biçim</label>
      </form>
      <div id="kwSonuc" aria-live="polite"></div>`;
    $("#kwForm").addEventListener("submit", o => {
      o.preventDefault();
      const yeni = $("#kwKutu").value.trim();
      if (!yeni) return;
      if (yeni === durum.q) return getir({}).catch(B.hata);
      durum = { ...bos(), q: yeni, tam: durum.tam };
      history.replaceState(history.state, "", "#/derlem/" + encodeURIComponent(yeni));
      getir({}).catch(B.hata);
    });
    $("#kwTam").onchange = o => { durum.tam = o.target.checked ? "1" : ""; if (durum.q) getir({ sayfa: 1 }).catch(B.hata); };
    if (durum.q) return getir({});
    $("#kwSonuc").innerHTML = `<div class="kesif-cipler kw-ornek">${ORNEK.map(o => `<a class="tanik-cip" href="#/derlem/${encodeURIComponent(o)}">${e_(o)}</a>`).join("")}</div>
      <div class="kart kw-anlat"><ul class="liste-noktali">
        <li><b>gönül</b> yazınca çekimli biçimler (gönlüm, gönülden) ve eski yazılışlar da gelir.</li>
        <li><b>gönl*</b> yazınca o harflerle başlayan bütün biçimler gelir.</li>
        <li><b>deli gönül</b> gibi birden çok kelime art arda aranır.</li>
        <li>Sonuçları yüzyıla, geleneğe ve yazara göre süzebilir, tablo olarak indirebilirsiniz.</li></ul></div>`;
    $("#kwKutu").focus();
    return Promise.resolve();
  }

  async function getir(degisen) {
    Object.assign(durum, degisen);
    const bu = ++istek, kutu = $("#kwSonuc");
    kutu.classList.add("kw-bekle");
    const r = await B.api("dizin", parametre());
    if (bu !== istek || !document.contains(kutu)) return;
    kutu.classList.remove("kw-bekle");
    ciz(kutu, r);
  }

  const secim = (ad, etiket, secenekler) => `<label>${etiket}<select data-suz="${ad}">${secenekler.map(([d, m]) =>
    `<option value="${e_(d)}" ${String(d) === String(durum[ad]) ? "selected" : ""}>${e_(m)}</option>`).join("")}</select></label>`;

  function ciz(kutu, r) {
    const suzgecli = durum.gelenek || durum.yuzyil || durum.yazar;
    if (!r.genel.sayi && !suzgecli) {
      kutu.innerHTML = `<p class="bos" style="text-align:center">“${e_(r.sorgu)}” derlemdeki ${B.sayi(r.genel.kelime)} kelimelik edebî metinde geçmiyor.
        ${durum.tam ? "“Yalnız yazdığım biçim” seçeneğini kaldırıp deneyebilirsiniz." : `<a href="#/ara/${encodeURIComponent(r.sorgu)}">Sözlükte arayın</a>.`}</p>`;
      return;
    }
    const yuzyillar = r.yuzyillar.filter(y => y.yy), en = Math.max(...yuzyillar.map(y => y.oran)) || 1;
    const sonSayfa = Math.max(1, Math.ceil(Math.min(r.toplam, r.azami) / r.boyut)), bas = (r.sayfa - 1) * r.boyut;
    kutu.innerHTML = `
      <div class="kw-ozet"><span><b>${B.sayi(r.genel.sayi)}</b> geçiş</span><span><b>${B.sayi(r.genel.yazar)}</b> yazar</span>
        <span>on bin kelimede <b>${oran(r.genel.oran)}</b></span><span class="kw-soluk">${B.sayi(r.genel.kelime)} kelimelik ${durum.gelenek ? e_(gelenekAdi(durum.gelenek)) + " metinlerinde" : "derlemde"}</span></div>
      ${r.eski.length ? `<p class="yontem-notu kw-eski">Eski yazılışlarıyla birlikte: ${r.eski.map(e_).join(", ")}</p>` : ""}
      <div class="tarama-suzgec">
        ${secim("yuzyil", "Yüzyıl", [["", "Hepsi"], ...r.yuzyillar.filter(y => y.sayi).map(y => [y.yy || "yok", `${yy(y.yy)} (${B.sayi(y.sayi)})`])])}
        ${secim("gelenek", "Gelenek", [["", "Hepsi"], ...Object.entries(r.gelenekler).filter(([g]) => g).sort((a, b) => b[1] - a[1]).map(([g, n]) => [g, `${gelenekAdi(g)} (${B.sayi(n)})`])])}
        ${secim("yazar", "Yazar", [["", "Hepsi"], ...[...r.yazarlar].sort((a, b) => a.ad.localeCompare(b.ad, "tr")).map(y => [y.id, `${y.ad} (${B.sayi(y.sayi)})`])])}
        ${secim("sirala", "Sırala", Object.entries(SIRALA))}
        ${suzgecli ? `<button type="button" class="tus kucuk" id="kwTemizle">Süzgeçleri kaldır</button>` : ""}
        <button type="button" class="tus kucuk" id="kwIndir">Tablo indir (CSV)</button>
      </div>
      ${r.satirlar.length ? `<div class="kart kw-liste" role="table" aria-label="Geçişler">${r.satirlar.map((s, i) => `
        <div class="kw-satir" role="row"><span class="kw-no" role="cell">${bas + i + 1}</span>
          <span class="kw-sol" role="cell"><bdi>${e_(s.sol.replace(/ $/, "\u00a0"))}</bdi></span><a class="kw-kelime" role="cell" href="#/metin/${s.metin_id}/${s.sira}-1" title="Metnin bu yerini aç">${e_(s.kelime)}</a><span class="kw-sag" role="cell">${e_(s.sag)}</span>
          <span class="kw-kunye" role="cell" title="${e_([s.yazar, s.siir, s.eser].filter(Boolean).join(", "))}">${B.yazarBag(s.yazar || "Anonim", s.yazar_id)}${s.yy ? ` <small>${ROMA[s.yy]}</small>` : ""}</span></div>`).join("")}</div>`
        : `<p class="bos" style="text-align:center">Bu süzgeçlerle geçiş yok.</p>`}
      <div class="sayfalama">${r.sayfa > 1 ? `<button class="tus" type="button" data-git="${r.sayfa - 1}">← Önceki</button>` : ""}
        <span>${B.sayi(r.toplam)} geçişin ${B.sayi(Math.min(bas + 1, r.toplam))}–${B.sayi(bas + r.satirlar.length)}. satırları</span>
        ${r.sayfa < sonSayfa ? `<button class="tus" type="button" data-git="${r.sayfa + 1}">Sonraki →</button>` : ""}</div>
      ${r.toplam > r.azami ? `<p class="yontem-notu" style="text-align:center">En çok ${B.sayi(r.azami)} geçiş gösterilir ve indirilir; sayılar ve oranlar tamamına aittir.</p>` : ""}
      <div class="izgara">
        <section class="kart kesif k-6"><h3>Yüzyıllara göre sıklık</h3><p class="kesif-aciklama">On bin kelimede kaç kez geçtiği.</p>
          <div class="ys-grafik" role="img" aria-label="${yuzyillar.map(y => `${yy(y.yy)}: on bin kelimede ${oran(y.oran)}`).join("; ")}">${yuzyillar.map(y => `
            <div class="ys-sutun" tabindex="0" data-ipucu="${yy(y.yy)}: ${B.sayi(y.sayi)} geçiş, ${B.sayi(y.yazar)} yazar, ${B.sayi(y.kelime)} kelimelik metin"><span class="ys-deger">${y.oran ? y.oran >= 10 ? Math.round(y.oran) : oran(y.oran.toFixed(1)) : ""}</span>
              <i style="height:${y.oran ? Math.max(2, Math.round(y.oran / en * 110)) : 0}px"></i><small>${ROMA[y.yy]}</small></div>`).join("")}</div>
          <details class="kesif-tablo"><summary>Sayıları tablo olarak göster</summary><table class="at-tablo"><thead><tr><th>Yüzyıl</th><th>Geçiş</th><th>Kelime</th><th>On binde</th><th>Yazar</th></tr></thead><tbody>
            ${r.yuzyillar.map(y => `<tr><td>${yy(y.yy)}</td><td>${B.sayi(y.sayi)}</td><td>${B.sayi(y.kelime)}</td><td>${oran(y.oran)}</td><td>${B.sayi(y.yazar)}</td></tr>`).join("")}</tbody></table></details></section>
        <section class="kart kesif k-6"><h3>Yazarlara göre</h3><table class="at-tablo kw-yazarlar"><thead><tr><th>Yazar</th><th>Geçiş</th><th>On binde</th></tr></thead><tbody>
          ${r.yazarlar.slice(0, 10).map(y => `<tr><td>${B.yazarBag(y.ad, y.id)}${y.yy ? ` <small>${ROMA[y.yy]}</small>` : ""}</td><td>${B.sayi(y.sayi)}</td><td${y.kelime < 1000 ? ` title="Metni az (${B.sayi(y.kelime)} kelime): oran güvenilir değil" class="kw-soluk"` : ""}>${oran(y.oran)}${y.kelime < 1000 ? " *" : ""}</td></tr>`).join("")}</tbody></table>
          ${r.yazarlar.slice(0, 10).some(y => y.kelime < 1000) ? `<p class="yontem-notu">* Derlemdeki metni bin kelimeden az; oranı tesadüfe açıktır.</p>` : ""}</section>
        ${r.esdizim.length ? `<section class="kart kesif k-12"><h3>Yanında en çok geçen kelimeler</h3>
          <p class="kesif-aciklama">Kelimenin dört kelime sağında ve solunda, tesadüften çok geçenler. Sayı, birlikte geçişi gösterir.</p>
          <p class="kesif-cipler">${r.esdizim.map(x => `<a class="tanik-cip" href="${B.bag(x.kelime)}" data-ipucu="${B.sayi(x.sayi)} kez, ${B.sayi(x.yazar)} yazarda; yakınlık (logDice) ${oran(x.yakinlik)}">${e_(x.kelime)} <small>${B.sayi(x.sayi)}</small></a>`).join("")}</p></section>` : ""}
      </div>
      <p class="yontem-notu kw-yontem">Yöntem: derlem, Vikikaynak'taki kamu malı metinlerden oluşur ve dönemlere eşit dağılmaz; karşılaştırmada ham sayıya değil orana bakın. Aynı yazarın yinelenen dizeleri bir kez sayılır.
        Bir yazarın yüzyılı yaşam yıllarından hesaplanır. Eş yazılan ayrı kelimeler (gül: çiçek, gül-) birbirinden ayrılmaz. <button type="button" class="tus kucuk" id="kwKunye">Bu taramayı kaynak göster</button></p>`;
    kutu.querySelectorAll("[data-suz]").forEach(s => { s.onchange = () => getir({ [s.dataset.suz]: s.value, sayfa: 1 }).then(() => $(`[data-suz="${s.dataset.suz}"]`)?.focus()).catch(B.hata); });
    kutu.querySelectorAll("[data-git]").forEach(b => { b.onclick = () => getir({ sayfa: +b.dataset.git }).then(() => $(".kw-ozet").scrollIntoView()).catch(B.hata); });
    if (suzgecli) $("#kwTemizle").onclick = () => getir({ gelenek: "", yuzyil: "", yazar: "", sayfa: 1 }).catch(B.hata);
    $("#kwIndir").onclick = () => indir().catch(B.hata);
    $("#kwKunye").onclick = () => window.BenguKunye.ac({ tur: "derlem", b: r.sorgu });
  }

  async function indir() {
    const r = await B.api("dizin", parametre({ sayfa: 1, hepsi: 1 }));
    const satirlar = [["No", "Sol bağlam", "Kelime", "Sağ bağlam", "Yazar", "Yüzyıl", "Metin", "Eser", "Satır", "Adres"],
      ...r.satirlar.map((s, i) => [i + 1, s.sol, s.kelime, s.sag, s.yazar || "Anonim", s.yy ? ROMA[s.yy] : "", s.siir, s.eser || "", s.sira + 1, s.url])];
    B.indir(`bengu-derlem-${B.sade(r.sorgu).replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "tarama"}.csv`, B.csv(satirlar), "text/csv;charset=utf-8");
  }

  // Madde sayfası: kelimenin bütün geçişlerine geçiş (Edebî Metinlerde bölümünün altında)
  function madde(m) {
    $("#tanikBolum .kayit-ust")?.insertAdjacentHTML("beforeend", `<a class="tus kucuk" href="#/derlem/${encodeURIComponent(m.baslik)}">Derlemde tara</a>`);
  }

  window.BenguEk.ekle({ baslat: b => { B = b; }, sayfalar: { derlem: sayfa }, madde });
})();
