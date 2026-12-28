// Bengü — "Kaynak göster" penceresi: madde, metin ve örnek beyitler için İSNAD, APA, MLA, Chicago, BibTeX ve RIS künyesi.
(function () {
  "use strict";
  let B;
  const $ = (s, k = document) => k.querySelector(s);
  const EK = { isnad: ["isnad_dipnot", "Dipnotta"], apa: ["apa_metin", "Metin içinde"] };
  const DOSYA = { bibtex: ["bib", "application/x-bibtex"], ris: ["ris", "application/x-research-info-systems"] };

  // Sunucu italik yazılacak yeri *yıldızla* işaretler
  const zengin = s => B.kacis(s).replace(/\*([^*]+)\*/g, "<i>$1</i>");
  const duz = s => s.replace(/\*([^*]+)\*/g, "$1");

  // Word gibi programlara italikleriyle, düz metin alanlarına işaretsiz yapışır
  async function kopyala(metin) {
    try {
      await navigator.clipboard.write([new ClipboardItem({
        "text/html": new Blob([zengin(metin)], { type: "text/html" }), "text/plain": new Blob([duz(metin)], { type: "text/plain" }) })]);
      B.bildir("Künye panoya kopyalandı.");
    } catch { B.kopyala(duz(metin), "Künye panoya kopyalandı."); }
  }

  async function ac(istek) {
    const r = await B.api("kaynakca", istek).catch(() => null);
    if (!r) return B.bildir("Bu madde için künye oluşturulamadı.");
    const d = document.createElement("dialog");
    d.className = "kart-pencere kunye-pencere";
    let oge = 0, bicim = B.depo.al("bengu-kunye", "isnad");
    if (!r.bicimler.some(([k]) => k === bicim)) bicim = "isnad";
    const satir = (ad, metin, kod) => `<div class="kunye-kutu"><span class="etiket">${ad}</span>${kod ? `<pre>${B.kacis(metin)}</pre>` : `<p>${zengin(metin)}</p>`}
      <button type="button" class="tus kucuk" data-kopya="${B.kacis(metin)}" ${kod ? "data-kod" : ""}>Kopyala</button></div>`;
    function ciz() {
      const o = r.ogeler[oge], kod = DOSYA[bicim], ek = EK[bicim];
      d.innerHTML = `<div class="kart-ust"><h3>Kaynak göster: ${B.kacis(r.baslik)}</h3><button type="button" class="yuvarlak" data-kapat aria-label="Kapat">×</button></div>
        ${r.ogeler.length > 1 ? `<label class="kunye-kaynak">Hangi kaynaktan yararlandınız?
          <select>${r.ogeler.map((x, i) => `<option value="${i}" ${i === oge ? "selected" : ""}>${B.kacis(x.etiket)}</option>`).join("")}</select></label>` : ""}
        <div class="kart-secim" role="group" aria-label="Künye biçimi">${r.bicimler.map(([k, ad]) =>
          `<button type="button" class="tanik-cip ${k === bicim ? "aktif" : ""}" data-bicim="${k}" aria-pressed="${k === bicim}">${ad}</button>`).join("")}</div>
        ${satir(kod ? "Kaynak yöneticisi için" : "Kaynakçada", o.bicimler[bicim], !!kod)}
        ${ek && o.bicimler[ek[0]] ? satir(ek[1], o.bicimler[ek[0]]) : ""}
        ${kod ? `<p><button type="button" class="tus" data-indir>.${kod[0]} dosyası olarak indir</button> <span class="yontem-notu">Zotero, Mendeley ve EndNote bu dosyayı açar.</span></p>` : ""}
        ${o.uyari ? `<p class="kunye-uyari">${B.kacis(o.uyari)}</p>` : ""}
        <p class="yontem-notu">Dergi ve üniversitelerin yazım kuralları değişebilir; teslimden önce kendi kılavuzunuzla karşılaştırın.</p>`;
    }
    ciz();
    d.addEventListener("change", e => { if (e.target.tagName === "SELECT") { oge = +e.target.value; ciz(); $("select", d).focus(); } });
    d.addEventListener("click", e => {
      const t = e.target;
      if (t === d || t.closest("[data-kapat]")) return d.close();
      if (t.dataset.bicim) { bicim = t.dataset.bicim; B.depo.koy("bengu-kunye", bicim); ciz(); return $(`[data-bicim="${bicim}"]`, d).focus(); }
      if (t.dataset.kopya) return "kod" in t.dataset ? B.kopyala(t.dataset.kopya, "Künye panoya kopyalandı.") : kopyala(t.dataset.kopya);
      if ("indir" in t.dataset) {
        const [uzanti, tur] = DOSYA[bicim];
        B.indir(`bengu-${B.sade(r.baslik).replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 40) || "kunye"}.${uzanti}`, r.ogeler[oge].bicimler[bicim] + "\n", tur);
      }
    });
    d.addEventListener("close", () => d.remove());
    window.addEventListener("hashchange", () => d.open && d.close(), { once: true });
    document.body.append(d);
    d.showModal();
  }
  window.BenguKunye = { ac };

  function metin(m) {
    const baslik = $(".okuma h1");
    baslik?.insertAdjacentHTML("beforebegin", `<button type="button" class="tus kucuk at-metin-tus" id="metinKunye">Kaynak göster</button>`);
    $("#metinKunye")?.addEventListener("click", () => ac({ tur: "metin", id: m.id }));
  }

  window.BenguEk.ekle({ baslat: b => { B = b; }, metin });
})();
