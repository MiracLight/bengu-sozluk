// Bengü — arama kutusunun açılır listesi: yazdıkça maddeler (yazılışı ve anlamıyla), yazarlar, eserler, sayfalar;
// yazım yanlışında "Bunu mu demek istediniz?". Boş kutuda son bakılanlar ve sayfa kısayolları. Klavyeyle kullanılabilir.
(function () {
  "use strict";
  let B, kutu, liste, ogeler = [], secili = -1, istek = 0, zaman;

  const SAYFALAR = [
    ["#/atolye/siir", "Şiir çözümle", "Vezin, kafiye, redif ve nazım biçimi", "siir vezin aruz kafiye redif atolye cozumle"],
    ["#/atolye/yazi", "Osmanlıca yaz ve oku", "Latin harflerinden Osmanlı yazısına ve geri", "osmanlica yazi latin arap harf atolye cevir oku"],
    ["#/atolye/ebced", "Ebced ve takvim", "Tarih düşürme, Hicrî ve Rumî takvim", "ebced takvim hicri rumi tarih atolye"],
    ["#/ders", "Ders araçları", "Metinden sözlükçe, çalışma kâğıdı ve kelime listesi", "ders sozlukce calisma kagidi yaprak word ogretmen sinif liste"],
    ["#/derlem", "Derlem taraması", "Bir kelimenin metinlerdeki bütün geçişleri", "derlem tarama dizin siklik esdizim baglam arastirma"],
    ["#/rehber", "Rehber ✦", "Sorunuzu kendi cümlenizle sorun", "rehber soru sor"],
    ["#/alistirma", "Osmanlıca alıştırma", "Yazıyı okuma, yazım ve anlam soruları", "alistirma osmanlica soru"],
    ["#/defterim", "Defterim", "Kelime listeniz ve çalışma kartları", "defterim kart tekrar liste not"],
    ["#/yazarlar", "Yazarlar", "Biyografiler, eserler ve metinler", "yazarlar sair"],
    ["#/sanatlar", "Edebî Sanatlar", "Sanatlar, nazım biçimleri ve terimler", "sanatlar edebi terim nazim"],
    ["#/ayarlar", "Ayarlar", "Görünüm, internet ve yapay zekâ", "ayarlar gorunum yazi boyu"],
    ["#/yardim", "Yardım", "Kısayollar ve özellikler", "yardim kisayol hakkinda"]
  ];
  const sade = t => (t || "").toLocaleLowerCase("tr").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/ı/g, "i");

  // Yazılan başlangıç kalın gösterilir (gön|ül); harf farkları (â/a, ş/s) önemsenmez
  function vurgula(ad, q) {
    const n = sade(q).length;
    return n && sade(ad).startsWith(sade(q)) && sade(ad).length === ad.length
      ? `<b>${B.kacis(ad.slice(0, n))}</b>${B.kacis(ad.slice(n))}` : B.kacis(ad);
  }

  const oge = (adres, ic, sinif = "") => `<a class="ok-oge ${sinif}" role="option" aria-selected="false" tabindex="-1" id="ok-${ogeler.push(adres) - 1}" href="${B.kacis(adres)}">${ic}</a>`;
  const maddeOge = (m, q) => oge(B.bag(m.baslik), `<span class="ok-ad">${vurgula(m.baslik, q)}</span>
    ${m.osmanli ? `<span class="arap">${B.kacis(m.osmanli)}</span>` : ""}
    <span class="ok-anlam">${B.kacis(m.anlam || m.tur || "")}</span>`);
  const grup = (ad, ic) => ic ? `<div class="ok-grup" role="group" aria-label="${ad}"><div class="ok-baslik">${ad}</div>${ic}</div>` : "";
  const sayfaOge = ([adres, ad, aciklama]) => oge(adres, `<span class="ok-ad">${ad}</span><span class="ok-anlam">${aciklama}</span>`);

  function ciz(ic) {
    secili = -1;
    kutu.removeAttribute("aria-activedescendant");
    liste.innerHTML = ic;
    const acik = !!ic && document.activeElement === kutu;
    liste.hidden = !acik;
    kutu.setAttribute("aria-expanded", String(acik));
  }
  function kapat() { istek += 1; clearTimeout(zaman); liste.hidden = true; secili = -1; kutu.setAttribute("aria-expanded", "false"); kutu.removeAttribute("aria-activedescendant"); }

  function bosListe() {
    ogeler = [];
    const son = B.depo.al("bengu-son", []).slice(0, 6);
    ciz(grup("Son baktıklarınız", son.map(b => oge(B.bag(b), `<span class="ok-ad">${B.kacis(b)}</span>`, "ok-kisa")).join(""))
      + grup("Sayfalar", SAYFALAR.slice(0, 5).map(sayfaOge).join("")));
  }

  async function getir() {
    const q = kutu.value.trim(), bu = ++istek;
    if (!q) return bosListe();
    const r = await B.api("hizli", { q }).catch(() => null);
    if (bu !== istek || !r) return;  // bu sırada başka bir şey yazıldı
    ogeler = [];
    const a = sade(q);
    const sayfa = a.length >= 3 ? SAYFALAR.filter(s => (" " + s[3]).includes(" " + a)).slice(0, 3) : [];
    ciz(grup("Bunu mu demek istediniz?", r.duzeltme.map(m => maddeOge(m, "")).join(""))
      + grup("Maddeler", r.maddeler.map(m => maddeOge(m, q)).join(""))
      + grup("Yazarlar", r.yazarlar.map(y => oge("#/yazar/" + encodeURIComponent(y.id), `<span class="ok-ad">${B.kacis(y.ad)}</span><span class="ok-anlam">${B.kacis(y.yasam || "")}${y.metin ? `${y.yasam ? " · " : ""}${y.metin} metin` : ""}</span>`)).join(""))
      + grup("Eserler", r.eserler.map(x => oge(x.metin_id ? "#/metin/" + x.metin_id : "#/ara/" + encodeURIComponent(x.ad), `<span class="ok-ad"><i>${B.kacis(x.ad)}</i></span><span class="ok-anlam">${B.kacis(x.yazar || "")}</span>`)).join(""))
      + grup("Kişiler, eserler, yerler", (r.ansiklopedi || []).map(x => oge(B.bag(x.baslik), `<span class="ok-ad">${vurgula(x.baslik, q)}</span><span class="ok-anlam">${B.kacis([x.sinif, x.anlam].filter(Boolean).join(" · "))}</span>`)).join(""))
      + grup("Sayfalar", sayfa.map(sayfaOge).join(""))
      + `<div class="ok-alt">${oge("#/ara/" + encodeURIComponent(q), `“${B.kacis(q)}” için bütün sonuçlar`, "ok-dugme")}${oge("#/rehber/" + encodeURIComponent(q), "Rehber'e sor ✦", "ok-dugme")}</div>`);
  }

  function sec(i) {
    const l = [...liste.querySelectorAll(".ok-oge")];
    if (!l.length) return;
    l[secili]?.classList.remove("secili");
    l[secili]?.setAttribute("aria-selected", "false");
    secili = i < -1 ? l.length - 1 : i >= l.length ? -1 : i;  // -1: yeniden yazı kutusu
    const o = l[secili];
    if (!o) return kutu.removeAttribute("aria-activedescendant");
    o.classList.add("secili");
    o.setAttribute("aria-selected", "true");
    o.scrollIntoView({ block: "nearest" });
    kutu.setAttribute("aria-activedescendant", o.id);
  }

  function baslat(b) {
    B = b;
    kutu = document.querySelector("#aramaKutusu");
    const form = document.querySelector("#aramaFormu");
    form.insertAdjacentHTML("beforeend", `<div class="oneri-kutu" id="oneriKutu" role="listbox" aria-label="Öneriler" hidden></div>`);
    liste = document.querySelector("#oneriKutu");
    Object.entries({ role: "combobox", "aria-autocomplete": "list", "aria-expanded": "false", "aria-controls": "oneriKutu" })
      .forEach(([k, v]) => kutu.setAttribute(k, v));
    kutu.addEventListener("input", () => { clearTimeout(zaman); zaman = setTimeout(getir, 70); });
    kutu.addEventListener("focus", () => { if (liste.hidden) getir(); });
    kutu.addEventListener("keydown", e => {
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        if (liste.hidden) getir(); else sec(secili + (e.key === "ArrowDown" ? 1 : -1));
      } else if (e.key === "Escape" && !liste.hidden) { e.stopPropagation(); e.preventDefault(); kapat(); }
      else if (e.key === "Enter" && secili >= 0) { e.preventDefault(); git(ogeler[secili]); }
      else if (e.key === "Tab") kapat();
    });
    function git(adres) { kapat(); kutu.blur(); location.hash = adres; }
    // Fareyle basınca kutu odağı bırakmasın, tıklama kaybolmasın
    liste.addEventListener("mousedown", e => e.preventDefault());
    liste.addEventListener("click", e => {
      const o = e.target.closest(".ok-oge");
      if (o && !e.ctrlKey && !e.metaKey) { e.preventDefault(); git(o.getAttribute("href")); }
    });
    form.addEventListener("submit", () => { kapat(); kutu.blur(); });
    kutu.addEventListener("blur", kapat);
    window.addEventListener("hashchange", kapat);
  }

  window.BenguEk.ekle({ baslat });
})();
