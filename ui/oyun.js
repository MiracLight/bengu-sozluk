// Bengü — oyunlar: Kelime Avı (günlük ve serbest) ile dört seçenekli edebiyat oyunları.
(function () {
  "use strict";
  let B, av = null, tur = null;
  const $ = (s, k = document) => k.querySelector(s);
  const $$ = (s, k = document) => [...k.querySelectorAll(s)];
  const e_ = s => B.kacis(s);
  const kayit = () => B.depo.al("bengu-oyun", {});
  const yaz = d => B.depo.koy("bengu-oyun", { ...kayit(), ...d });

  const OYUN = {
    eksik: ["Eksik Kelime", "Beyitten düşen kelimeyi bulun.", "Boşluğu doldur"],
    sair: ["Kimin Dizesi?", "Beytin şairini dört ad arasından seçin.", "Şairi tanı"],
    vezin: ["Vezni Bul", "Beytin aruz kalıbını seçin; takti‘i Atölye'de görün.", "Aruz"],
    sanat: ["Sanatı Bul", "Örnekte öne çıkan edebî sanatı bulun.", "Söz sanatları"]
  };

  function sayfa(ad, alt) {
    av = tur = null;
    if (ad === "av") return avSayfasi(alt === "serbest");
    if (OYUN[ad]) return turSayfasi(ad);
    const k = kayit(), g = k.av || {};
    B.icerik.innerHTML = `${ustSerit("oyun")}
      <div class="izgara oyun-izgara">
        <a class="kart suslu k-12 oyun-kart oyun-av" href="#/oyun/av"><div><div class="etiket">Her gün yeni</div><h3>Kelime Avı</h3><p>Beş harfli gizli kelimeyi altı denemede bulun. Bulunca anlamı ve geçtiği bir beyit açılır.</p>
          <p class="sonuc-alt">${g.oynanan ? `${g.oynanan} oyun · ${g.kazanilan || 0} kez bulundu · seri ${g.seri || 0}` : "Günün kelimesi sizi bekliyor."}</p></div>
          <div class="av-ornek" aria-hidden="true">${[["g", "yer"], ["ö", "yok"], ["n", "var"], ["ü", "yok"], ["l", "yer"]].map(([h, r]) => `<span class="av-kare ${r}">${h}</span>`).join("")}</div></a>
        ${Object.entries(OYUN).map(([id, [adi, aciklama, etiket]]) => { const s = k[id]; return `<a class="kart suslu k-6 oyun-kart" href="#/oyun/${id}"><div class="etiket">${etiket}</div><h3>${adi}</h3><p>${aciklama}</p>
          <p class="sonuc-alt">${s?.toplam ? `${B.sayi(s.toplam)} sorunun ${B.sayi(s.dogru)} tanesi doğru (%${Math.round(100 * s.dogru / s.toplam)})` : "5 soruluk turlar"}</p></a>`; }).join("")}
      </div>
      <p class="yontem-notu" style="text-align:center">Sorular sözlükten ve edebî metin derleminden üretilir; her turda yenileri gelir. İnternet gerekmez.</p>`;
    return Promise.resolve();
  }
  const ustSerit = secili => `<h2 class="bolum-baslik">Alıştırma ve Oyun</h2>
    <div class="tur-secici"><a href="#/alistirma" class="${secili === "alistirma" ? "aktif" : ""}">Osmanlıca alıştırma</a><a href="#/oyun" class="${secili === "oyun" ? "aktif" : ""}">Oyunlar</a></div>`;

  // ---------- Kelime Avı ----------
  const KLAVYE = ["ertyuıopğü", "asdfghjklşi", "zcvbnmöç"];
  const SIRA = { yok: 0, var: 1, yer: 2 }, ANLAT = { yer: "doğru yerde", var: "kelimede var, yeri başka", yok: "kelimede yok" };

  async function avSayfasi(serbest) {
    B.yukleniyor();
    const b = await B.api("av");
    if (!b.kelime) { B.icerik.innerHTML = `<p class="bos">Bu oyun için sözlükte yeterli kelime yok.</p>`; return; }
    const g = kayit().av || {};
    const surer = !serbest && g.bugun?.no === b.gun ? g.bugun : null;
    av = { no: serbest ? 100000 + Math.floor(Math.random() * 1e8) : b.gun, serbest, hak: b.hak, n: b.uzunluk, tahmin: surer?.tahmin || [], yazi: "", bitti: surer?.bitti || false, bekliyor: false };
    B.icerik.innerHTML = `${ustSerit("")}
      <section class="kart suslu av-oyun"><div class="calisma-ust"><span class="etiket">${serbest ? "Kelime Avı · serbest" : `Kelime Avı · ${b.gun}. gün`}</span><a href="#/oyun">Bütün oyunlar</a></div>
        <div id="avTahta" class="av-tahta" role="group" aria-label="Tahminler"></div><p id="avIleti" class="av-ileti" role="status" aria-live="polite"></p>
        <div id="avKlavye" class="av-klavye"></div><div id="avSon"></div></section>`;
    $("#avKlavye").addEventListener("click", o => { const t = o.target.closest("button"); if (t) { t.blur(); avTus(t.dataset.t); } });
    avCiz();
    if (av.bitti) avSon();
  }

  function avCiz() {
    const satir = i => {
      const t = av.tahmin[i], canli = i === av.tahmin.length && !av.bitti;
      return `<div class="av-satir ${canli ? "canli" : ""}">${Array.from({ length: av.n }, (_, j) => {
        const h = t ? t.t[j] : canli ? av.yazi[j] || "" : "";
        return `<span class="av-kare ${t ? t.renk[j] : h ? "dolu" : ""}" ${t ? `aria-label="${h}: ${ANLAT[t.renk[j]]}"` : ""}>${e_(h)}</span>`;
      }).join("")}</div>`;
    };
    $("#avTahta").innerHTML = Array.from({ length: av.hak }, (_, i) => satir(i)).join("");
    const renk = {};
    av.tahmin.forEach(t => [...t.t].forEach((h, j) => { if (!(h in renk) || SIRA[t.renk[j]] > SIRA[renk[h]]) renk[h] = t.renk[j]; }));
    $("#avKlavye").innerHTML = KLAVYE.map((s, i) => `<div>${i === 2 ? `<button type="button" data-t="Enter" class="genis">Dene</button>` : ""}${[...s].map(h =>
      `<button type="button" data-t="${h}" class="${renk[h] || ""}" ${renk[h] ? `aria-label="${h}, ${ANLAT[renk[h]]}"` : ""}>${h}</button>`).join("")}${i === 2 ? `<button type="button" data-t="Backspace" class="genis" aria-label="Sil">⌫</button>` : ""}</div>`).join("");
  }

  function avIleti(m) { const k = $("#avIleti"); if (k) k.textContent = m; }

  async function avTus(t) {
    if (!av || av.bitti || av.bekliyor) return;
    if (t === "Backspace") av.yazi = av.yazi.slice(0, -1);
    else if (t !== "Enter") { const h = t.toLocaleLowerCase("tr"); if (KLAVYE.join("").includes(h) && h.length === 1 && av.yazi.length < av.n) av.yazi += h; }
    else {
      if (av.yazi.length < av.n) return avIleti(`${av.n} harfli bir kelime yazın.`);
      const o = av;
      o.bekliyor = true;
      const r = await B.api("av_tahmin", { no: o.no, t: o.yazi }).catch(e => ({ gecerli: false, neden: e.message }));
      o.bekliyor = false;
      if (av !== o || !$("#avTahta")) return;
      if (!r.gecerli) { $(".av-satir.canli")?.classList.add("salla"); return avIleti(r.neden); }
      av.tahmin.push({ t: av.yazi, renk: r.renk });
      av.yazi = "";
      av.bitti = r.dogru || av.tahmin.length >= av.hak;
      if (!av.serbest) avKaydet(r.dogru);
      avIleti("");
      avCiz();
      if (av.bitti) avSon();
      return;
    }
    avIleti("");
    avCiz();
  }

  function avKaydet(dogru) {
    const g = kayit().av || {}, y = { ...g, bugun: { no: av.no, tahmin: av.tahmin, bitti: av.bitti } };
    if (av.bitti) {
      y.oynanan = (g.oynanan || 0) + 1;
      y.kazanilan = (g.kazanilan || 0) + (dogru ? 1 : 0);
      y.seri = dogru ? (g.sonGun === av.no - 1 ? g.seri || 0 : 0) + 1 : 0;
      y.enSeri = Math.max(g.enSeri || 0, y.seri);
      y.sonGun = dogru ? av.no : g.sonGun;
      y.dagilim = [...(g.dagilim || [0, 0, 0, 0, 0, 0])];
      if (dogru) y.dagilim[av.tahmin.length - 1] += 1;
    }
    yaz({ av: y });
  }

  async function avSon() {
    const o = av, son = o.tahmin[o.tahmin.length - 1], buldu = son.renk.every(r => r === "yer");
    const c = await B.api("av_cevap", { no: o.no });
    if (av !== o || !$("#avSon")) return;
    const g = kayit().av || {}, en = Math.max(1, ...(g.dagilim || [1]));
    $("#avKlavye").hidden = true;
    $("#avSon").innerHTML = `<div class="av-son"><h3>${buldu ? ["İlk denemede!", "Müthiş!", "Çok iyi!", "Güzel!", "Bulundu.", "Son anda!"][o.tahmin.length - 1] : "Bu kez olmadı."}</h3>
      <p class="buyuk-kelime"><a href="${B.bag(c.kelime)}">${e_(c.kelime)}</a> ${c.osmanli ? `<span class="arap">${e_(c.osmanli)}</span>` : ""}</p><p>${e_(c.anlam || "")}</p>
      ${c.tanik ? `<div class="tanik"><div class="beyit">${c.tanik.dizeler.map(d => `<span class="misra">${e_(d)}</span>`).join("")}</div><div class="kaynak-kunye"><span>${B.yazarBag(c.tanik.yazar, c.tanik.yazar_id)}, <i>${e_(c.tanik.eser)}</i></span></div></div>` : ""}
      ${!o.serbest && g.oynanan ? `<div class="av-istatistik"><span><b>${g.oynanan}</b> oyun</span><span><b>%${Math.round(100 * (g.kazanilan || 0) / g.oynanan)}</b> başarı</span><span><b>${g.seri || 0}</b> seri</span><span><b>${g.enSeri || 0}</b> en uzun</span></div>
      <div class="sv-vezin av-dagilim">${(g.dagilim || []).map((n, i) => `<span>${i + 1}. deneme</span><div><i style="width:${Math.round(n / en * 100)}%"></i><b>${n}</b></div>`).join("")}</div>` : ""}
      <div class="calisma-tuslar"><a class="tus dolu" href="#/oyun/av/serbest" id="avYeni">Serbest oyun</a>
        <button class="tus" type="button" id="avPaylas">Sonucu kopyala</button><button class="tus" type="button" id="avDefter">☆ Defterime ekle</button></div></div>`;
    $("#avYeni").onclick = e => { if (o.serbest) { e.preventDefault(); avSayfasi(true).catch(B.hata); } };
    $("#avDefter").onclick = e => { B.defterEkle(c.kelime); e.target.disabled = true; B.bildir("Defterinize eklendi."); };
    $("#avPaylas").onclick = () => B.kopyala(`Bengü Kelime Avı${o.serbest ? "" : ` ${o.no}. gün`} ${buldu ? o.tahmin.length : "X"}/${o.hak}\n` +
      o.tahmin.map(t => t.renk.map(r => ({ yer: "🟩", var: "🟨", yok: "⬜" }[r])).join("")).join("\n"), "Sonuç panoya kopyalandı.");
  }

  // ---------- Dört seçenekli oyunlar ----------
  async function turSayfasi(id) {
    B.yukleniyor();
    const r = await B.api("oyun", { tur: id, n: 5 });
    if (!r.sorular.length) { B.icerik.innerHTML = `${ustSerit("")}<p class="bos" style="text-align:center">Bu oyun için yeterli veri bulunamadı.</p>`; return; }
    tur = { id, sorular: r.sorular, i: 0, secilen: null, dogru: 0, yanlis: [] };
    B.icerik.innerHTML = `${ustSerit("")}<div id="oyunSoru" aria-live="polite"></div>`;
    soruCiz();
  }

  function soruCiz() {
    const s = tur.sorular[tur.i], kutu = $("#oyunSoru");
    if (!s) return turSonu();
    const bitti = tur.secilen !== null, k = s.kunye || {};
    const dizeler = bitti && s.tam ? s.tam : s.dizeler;
    kutu.innerHTML = `<section class="kart suslu al-soru oyun-soru"><div class="calisma-ust"><span>${OYUN[tur.id][0]} · ${tur.i + 1} / ${tur.sorular.length}</span><span>Doğru ${tur.dogru}</span></div>
      <div class="beyit">${dizeler.map(d => `<span class="misra">${e_(d).replace(/▁+/, `<span class="oyun-bosluk" aria-label="boşluk"></span>`)}</span>`).join("")}</div>
      <p class="al-istem">${e_(s.soru)}</p>
      <div class="al-yanitlar ${tur.id === "vezin" ? "anlam" : ""}">${s.secenekler.map((x, i) => `<button type="button" data-i="${i}" ${bitti ? "disabled" : ""} class="al-yanit ${bitti && i === s.dogru ? "dogru" : ""} ${bitti && i === tur.secilen && i !== s.dogru ? "yanlis" : ""}"><small>${i + 1}</small><span>${e_(x)}</span></button>`).join("")}</div>
      ${bitti ? `<div class="al-geri ${tur.secilen === s.dogru ? "dogru" : "yanlis"}"><b>${tur.secilen === s.dogru ? "Doğru!" : `Doğrusu: ${e_(s.secenekler[s.dogru])}.`}</b>
          ${s.aciklama ? e_(s.aciklama) : ""} ${k.yazar ? `${B.yazarBag(k.yazar, k.yazar_id)}${k.eser ? `, ${k.metin_id ? `<a href="#/metin/${k.metin_id}"><i>${e_(k.eser)}</i></a>` : `<i>${e_(k.eser)}</i>`}` : ""}` : ""}
          ${s.madde ? `<a href="${B.bag(s.madde)}">Maddeye git →</a>` : ""}${s.atolye ? `<a href="#/atolye/siir/${encodeURIComponent(s.dizeler.join("\n"))}">Takti‘ini gör →</a>` : ""}</div>
        <div class="calisma-tuslar"><button class="tus dolu" id="oyunSonraki" type="button">${tur.i + 1 < tur.sorular.length ? "Sonraki" : "Sonucu gör"} (Enter)</button></div>` : ""}</section>`;
    $$(".al-yanit", kutu).forEach(b => b.onclick = () => yanitla(+b.dataset.i));
    $("#oyunSonraki")?.addEventListener("click", sonraki);
    $("#oyunSonraki")?.focus({ preventScroll: true });
  }

  function yanitla(i) {
    const s = tur.sorular[tur.i];
    if (tur.secilen !== null || !s || i >= s.secenekler.length) return;
    tur.secilen = i;
    const bildi = i === s.dogru, m = kayit()[tur.id] || { toplam: 0, dogru: 0 };
    if (bildi) tur.dogru += 1; else tur.yanlis.push(s);
    yaz({ [tur.id]: { toplam: m.toplam + 1, dogru: m.dogru + (bildi ? 1 : 0) } });
    soruCiz();
  }
  function sonraki() { tur.i += 1; tur.secilen = null; soruCiz(); }

  function turSonu() {
    const n = tur.sorular.length, id = tur.id;
    $("#oyunSoru").innerHTML = `<section class="kart suslu al-soru"><h3>${n} sorunun ${tur.dogru} tanesi doğru</h3>
      ${tur.yanlis.length ? `<ul class="al-yanlislar">${tur.yanlis.map(s => `<li>${e_((s.tam || s.dizeler).join(" / "))} <b>${e_(s.secenekler[s.dogru])}</b></li>`).join("")}</ul>` : "<p>Kusursuz bir tur.</p>"}
      <div class="calisma-tuslar"><button class="tus dolu" type="button" id="oyunYine">Yeni tur</button><a class="tus" href="#/oyun">Bütün oyunlar</a></div></section>`;
    $("#oyunYine").onclick = () => turSayfasi(id).catch(B.hata);
    $("#oyunYine").focus({ preventScroll: true });
  }

  function tuslar(o) {
    if (o.ctrlKey || o.metaKey || o.altKey || /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName) || $("dialog[open]")) return;
    if (av && $("#avTahta")) {
      if (o.key === "Enter" && o.target.closest?.("a, button")) return;  // odaktaki düğme kendi işini yapsın
      if (o.key === "Enter" || o.key === "Backspace" || o.key.length === 1) { if (o.key === "/" || o.key === " ") return; o.preventDefault(); avTus(o.key); }
    } else if (tur && $("#oyunSoru .oyun-soru")) {
      if (/^[1-4]$/.test(o.key)) yanitla(+o.key - 1);
      else if (o.key === "Enter" && tur.secilen !== null && !o.target.closest?.("button, a")) sonraki();
    }
  }

  // Ana sayfa: bugünün oyunu, bekleyen kartlar ve Atölye
  function anaSayfa() {
    const g = kayit().av || {}, once = $("#rastgeleOsm")?.previousElementSibling;
    if (!once) return;
    B.api("av").then(b => {
      if (!document.contains(once)) return;
      const bugun = g.bugun?.no === b.gun ? g.bugun : null, buldu = bugun?.bitti && bugun.tahmin.at(-1).renk.every(r => r === "yer");
      const kart = window.BenguEk.bekleyenKart();
      once.insertAdjacentHTML("beforebegin", `<h2 class="bolum-baslik">Bugün Neler Var?</h2><nav class="bugun-seridi">
        <a class="kart" href="#/oyun/av"><b>Kelime Avı</b><span>${bugun?.bitti ? buldu ? `Bugünün kelimesini ${bugun.tahmin.length}. denemede buldunuz` : "Bugünkü bulunamadı; yarın yeni kelime gelir" : bugun ? `${bugun.tahmin.length} deneme yapıldı, sürüyor` : "Günün beş harfli kelimesi hazır"}</span></a>
        <a class="kart" href="${kart ? "#/defterim/calis" : "#/oyun"}"><b>${kart ? "Kart tekrarı" : "Edebiyat oyunları"}</b><span>${kart ? `${kart} kelime bugün tekrar bekliyor` : "Kimin dizesi, eksik kelime, vezin ve sanat"}</span></a>
        <a class="kart" href="#/atolye"><b>Atölye</b><span>Şiirin veznini bulun, adınızı Osmanlıca yazın, tarih düşürün</span></a></nav>`);
    }).catch(() => {});
  }

  window.BenguEk.ekle({ baslat: b => { B = b; document.addEventListener("keydown", tuslar); }, sayfalar: { oyun: sayfa }, anaSayfa });
  window.BenguOyun = { ustSerit };
})();
