// Bengü — internet araştırması: kaynaklara aynı anda sorulur, her yanıt geldiği anda ekrana eklenir.
//   arastir : bir kelimenin tam araştırması (kaynaklar + kaynaklı yapay zekâ özeti; hiç kaynak yoksa uyarılı tahmin)
//   hafif   : anlamı bilinen kelime için ansiklopedi ve söz kaynaklarından kısa bilgi
//   serit   : arama sonuçlarının üstündeki tek satırlık internet bilgisi
//   dize    : şiir dizesinin kaynağı
// Sunucu olayları satır satır JSON olarak gönderir (cekirdek/arastirma.py: akis). Yalnız aranan kelime / dize dışarı gider.
(function () {
  "use strict";

  let U;  // uygulama.js'in yardımcıları (kacis, bag, getir, beyitHTML …)
  const okul = () => window.BenguOkul.acik();
  const surenler = new Set();
  const durdur = () => { surenler.forEach(d => d.abort()); surenler.clear(); };
  window.addEventListener("hashchange", durdur);

  // Olayları okundukça verir. Kutu sayfadan kalktıysa istek iptal edilir: sunucu da araştırmayı bırakır.
  async function akis(yol, p, kutu, olay) {
    const denetim = new AbortController();
    surenler.add(denetim);
    const isle = satir => {
      if (!satir) return;
      if (!kutu.isConnected) { denetim.abort(); return; }
      const o = JSON.parse(satir);
      if (o.t === "hata") throw new Error(o.hata);
      olay(o);
    };
    try {
      const qs = new URLSearchParams(Object.entries(p).filter(([, v]) => v)).toString();
      const r = await U.getir(`/api/${yol}?${qs}`, { signal: denetim.signal, cache: "no-store" });
      if (!r.ok) throw new Error(r.statusText || "yanıt alınamadı");
      const okur = r.body.pipeThrough(new TextDecoderStream()).getReader();
      let artan = "";
      for (;;) {
        const { done, value } = await okur.read();
        if (done) break;
        const satirlar = (artan + value).split("\n");
        artan = satirlar.pop();
        satirlar.forEach(isle);
      }
      isle(artan);
    } finally {
      surenler.delete(denetim);
    }
  }

  // ---------- Ortak parçalar ----------
  const dis = (url, ad) => /^https?:\/\//i.test(url) ? `<a href="${U.kacis(url)}" target="_blank" rel="noopener">${U.kacis(ad)} ↗</a>` : U.kacis(ad);
  const baglantiNotu = l => !l?.length ? "" : `<p class="yontem-notu">Telifli sözlüklerde kendiniz bakabilirsiniz: ${l.map(b => dis(b.url, b.ad)).join(" · ")}</p>`;
  const yardimNotu = `<a href="#/ayarlar">Ayarlar</a>`;

  // Kaynak durumları: soruluyor → buldu / yok / ulaşılamadı
  const DURUM = { bekliyor: "soruluyor", var: "bulundu", yok: "kayıt yok", yogun: "yoğun, sonra denenecek", ulasilamadi: "ulaşılamadı" };
  function durumSeridi(kap) {
    const ogeler = new Map();
    const koy = (ad, durum) => {
      let li = ogeler.get(ad);
      if (!li) {
        li = document.createElement("li");
        ogeler.set(ad, li);
        kap.append(li);
      }
      li.className = "int-" + durum;
      li.title = `${ad}: ${DURUM[durum]}`;
      li.innerHTML = `${U.kacis(ad)}<span class="gizli-metin"> (${DURUM[durum]})</span>`;
    };
    return { koy, kaynak: o => koy(o.ad, o.hata || (o.kaynaklar.length ? "var" : "yok")), sayi: () => ogeler.size };
  }

  // Kaynak kartları: geldikçe eklenir, yerleri değişmez; özet yazılırken numaraları belli olur
  function kartlar(kap) {
    const eldeki = new Map();
    const govde = k => {
      const ing = k.aciklama_dili === "en" ? ` <span class="ing">(İng.)</span>` : "";
      if (k.anlamlar?.length) return `<ol class="anlamlar">${k.anlamlar.map(a => `<li>${a.dil && a.dil !== "Türkçe" ? `<span class="anlam-etiket">${U.kacis(a.dil)}</span> ` : ""}${U.kacis(a.anlam)}${ing}</li>`).join("")}</ol>`;
      if (k.ocr) return `<p class="ocr-alinti">${U.kacis(k.metin.replace("(OCR) ", ""))}</p>
        <p class="yontem-notu">Taranmış sayfanın otomatik okuması; hatalı olabilir. Doğrusu için sayfa resmine bakın.</p>`;
      return `<p>${U.kacis(k.metin).replace(/\n/g, "<br>")}</p>`;
    };
    const ekle = k => {
      let el = eldeki.get(k.id);
      if (!el) {
        el = document.createElement("article");
        el.className = "int-kart" + (k.tur === "web" ? " int-web" : "");
        el.innerHTML = `<h5><span class="int-no"></span>${dis(k.url, k.ad)}
            <span class="rozet ${k.tur === "web" ? "web-rozet" : "donem"}" title="${U.kacis(k.lisans || "")}">${k.tur === "web" ? "web" : U.kacis(k.lisans || "")}</span>
            ${k.bicim ? `<span class="yontem-notu">“${U.kacis(k.bicim)}” yazılışıyla</span>` : ""}</h5>${govde(k)}`;
        eldeki.set(k.id, el);
        kap.append(el);
      }
      if (k.no) {
        el.dataset.no = k.no;
        el.querySelector(".int-no").textContent = `[${k.no}] `;
      }
    };
    return { ekle: l => l.forEach(ekle), bul: no => kap.querySelector(`[data-no="${no}"]`), sayi: () => eldeki.size };
  }

  const guven = x => x?.guven ? ` <span class="rozet guven guven-${{ "yüksek": "y", orta: "o" }[x.guven] || "d"}" title="Kaynaklara göre güven: sözlük ya da iki bağımsız açık kaynak → yüksek; tek açık kaynak → orta; yalnız web → düşük">güven: ${U.kacis(x.guven)}</span>` : "";

  // Kaynaklı özet: yalnız denetimden geçen, kaynak numarası olan bilgiler
  function sentezHTML(s, r, bitti) {
    const at = n => U.atifNo(r, n);
    const gecis = s?.gecis?.length ? s.gecis : bitti ? r.gecis_dogrudan : [];
    return `${s?.ozet ? `<p class="arastirma-ozet">${U.kacis(s.ozet)}</p>` : ""}
      ${s?.anlamlar?.length ? `<h4>Anlamı</h4><ol class="anlamlar">${s.anlamlar.map(a => `<li>${U.kacis(a.metin)} ${at(a.kaynak)}${guven(a)}${U.webRozet(a)}${a.not ? `<div class="yontem-notu">${U.kacis(a.not)}</div>` : ""}</li>`).join("")}</ol>` : ""}
      ${s?.koken ? `<p class="koken-ayr">Köken: ${U.kacis(s.koken.metin)} ${at(s.koken.kaynak)}${guven(s.koken)}${U.webRozet(s.koken)}</p>` : ""}
      ${gecis?.length ? `<h4>Geçtiği yerler</h4>${gecis.map(g => `<div class="tanik"><div class="beyit">${U.beyitHTML(g.metin)}</div>
        <div class="kaynak-kunye"><span>${g.tur ? `<span class="rozet donem">${U.kacis(g.tur)}</span> ` : ""}${[g.yazar, g.eser].filter(Boolean).map(U.kacis).join(", ")} ${at([g.kaynak])}${U.webRozet(g)}</span></div></div>`).join("")}` : ""}
      ${bitti ? [s?.celiski ? "Kaynaklar arasında ayrılık: " + s.celiski : "", s?.not,
        s?.atilan ? `Kaynaklarda doğrulanamayan ${s.atilan} bilgi ya da alıntı gösterilmedi.` : ""].filter(Boolean).map(n => `<p class="yontem-notu">${U.kacis(n)}</p>`).join("") : ""}`;
  }

  const tahminHTML = t => `<div class="yapay-tahmin"><h4>Yapay zekâ tahmini <span class="rozet donem">${U.kacis(t.saglayici)}</span></h4>
      <div class="yapay-metin">${U.kacis(t.metin).replace(/\n/g, "<br>")}</div>
      <p class="uyari-notu yapay-uyari">⚠ ${U.kacis(t.uyari)}</p></div>`;

  const ulasilamadi = e => e?.baglanti ? e.message : "bağlantı kesildi";

  // ---------- Tam araştırma ----------
  // oto: sayfa açılınca kendiliğinden başladı (Ayarlar'da kapatılabilir). cikarim: sözlükten çıkarımın yazılacağı ayrı yer.
  async function arastir(kutu, kelime, { oto = false, yenile = false } = {}) {
    if (!kutu) return;
    kutu.innerHTML = `<section class="internet" aria-busy="true">
        <div class="int-yerel"></div>
        <div class="kayit-ust"><span class="kayit-kaynak">İnternet araştırması</span><span class="int-ust"></span></div>
        <div class="int-sentez" aria-live="polite"><p class="bos">Kaynaklara soruluyor…</p></div>
        <ul class="int-durum" aria-label="Sorulan kaynaklar"></ul>
        <div class="int-kaynaklar"></div>
        <div class="int-alt"></div>
      </section>`;
    const bolum = kutu.firstElementChild, $ = s => bolum.querySelector(s);
    const serit = durumSeridi($(".int-durum")), kart = kartlar($(".int-kaynaklar"));
    const sentezKutu = $(".int-sentez"), alt = $(".int-alt");
    const durum = m => { sentezKutu.innerHTML = `<p class="bos">${m}</p>`; };
    const cevrimdisi = !navigator.onLine && !okul();
    const basla = performance.now();
    let kaynaklar = [], yerel = null, sonuc = null;
    if (!oto) kutu.scrollIntoView({ behavior: "smooth", block: "nearest" });

    // [n] atıfı kaynağın kartına götürür
    bolum.addEventListener("click", e => {
      const a = e.target.closest("[data-kaynak]");
      if (!a) return;
      e.preventDefault();
      const el = kart.bul(a.dataset.kaynak);
      el?.scrollIntoView({ behavior: "smooth", block: "center" });
      el?.classList.add("int-secili");
      setTimeout(() => el?.classList.remove("int-secili"), 1600);
    });

    try {
      await akis("akis", { q: kelime, oto: oto && "1", yenile: yenile && "1", cevrimdisi: cevrimdisi && "1" }, kutu, o => {
        if (o.t === "yerel") {
          yerel = o;
          $(".int-yerel").innerHTML = U.cikarimHTML(o.cikarim);
          o.bekleyen.forEach(ad => serit.koy(ad, "bekliyor"));
        } else if (o.t === "basladi") serit.koy(o.ad, "bekliyor");
        else if (o.t === "kaynak") {
          serit.kaynak(o);
          kart.ekle(o.kaynaklar);
          kaynaklar.push(...o.kaynaklar.filter(k => k.no));
        } else if (o.t === "numarali") {
          kaynaklar = o.kaynaklar;
          kart.ekle(kaynaklar);
          if (kaynaklar.length && yerel?.agda) durum("Rehber kaynakları okuyor…");
        } else if (o.t === "sentez") {
          const h = sentezHTML(o.sentez, { kaynaklar }, false).trim();
          if (h) sentezKutu.innerHTML = h + `<p class="bos int-yaziyor">Yazılıyor…</p>`;
        } else if (o.t === "tahmin") durum("Kaynaklarda anlamı bulunamadı; yapay zekâya soruluyor…");
        else if (o.t === "bitti") sonuc = o.sonuc;
      });
    } catch (e) {
      if (e.name === "AbortError") return;
      durum(`Araştırma tamamlanamadı (${U.kacis(ulasilamadi(e))}). Biraz sonra yeniden deneyin.`);
      alt.innerHTML = `<button class="tus kucuk" type="button">Yeniden dene</button>`;
      alt.firstElementChild.onclick = () => arastir(kutu, kelime, { oto, yenile });
      return;
    } finally {
      bolum.removeAttribute("aria-busy");
    }
    if (!sonuc || !kutu.isConnected) return;
    if (sonuc.hata) { durum(U.kacis(sonuc.hata)); return; }

    // İnternete sorulmadı: çevrimdışı, ayarlardan kapalı ya da kendiliğinden araştırma istenmiyor. Yerel kaynaklar yine görünür.
    if (!yerel?.agda && !sonuc.onbellekten) {
      kart.ekle(sonuc.kaynaklar);
      $(".int-durum").innerHTML = "";
      if (cevrimdisi) {
        durum("İnternet bağlantısı yok. Bağlantı gelince bu kelime kaynaklarda aranacak.");
        window.addEventListener("online", () => { if (kutu.isConnected) arastir(kutu, kelime, { oto }); }, { once: true });
      } else if (!yerel?.cevrimici) durum(okul() ? "Okul kipinde yalnız bu bilgisayardaki sözlüğe bakılır; internette aranmaz." : `İnternette arama ayarlardan kapalı. ${yardimNotu}`);
      else {
        sentezKutu.innerHTML = `<button class="tus dolu" type="button">✦ Rehber internette araştırsın</button>`;
        sentezKutu.firstElementChild.onclick = () => arastir(kutu, kelime);
      }
      return;
    }

    kaynaklar = sonuc.kaynaklar;
    kart.ekle(kaynaklar);
    const s = sonuc.sentez;
    const ozet = sentezHTML(s, sonuc, true).trim();
    const ulasilan = sonuc.onbellekten || bolum.querySelector(".int-durum .int-var, .int-durum .int-yok");
    const sozlukVar = kaynaklar.some(k => k.tur === "sözlük");
    sentezKutu.innerHTML = (ozet || (sonuc.tahmin ? "" : `<p class="bos">${kaynaklar.length
        ? (sozlukVar ? "Bulunan sözlük kayıtları aşağıdadır." : "Kaynaklarda bu kelimenin açık bir tanımı bulunamadı; geçtiği yerler aşağıdadır.")
        : ulasilan ? "Bu kelime, yanıt veren kaynakların hiçbirinde bulunamadı."
        : "Kaynakların hiçbirine ulaşılamadı. Bağlantınız kesik olabilir ya da ağınız bu siteleri engelliyor olabilir."}</p>`)) + (sonuc.tahmin ? tahminHTML(sonuc.tahmin) : "");
    $(".int-ust").innerHTML = `${s ? `<span class="rozet donem" title="Özeti yazan yapay zekâ">${U.kacis(s.saglayici)}</span>` : ""}
      <span class="yontem-notu">${sonuc.onbellekten ? `${U.kacis(sonuc.tarih)} · bu bilgisayarda kayıtlı` : `${serit.sayi()} kaynağa soruldu, ${((performance.now() - basla) / 1000).toLocaleString("tr-TR", { maximumFractionDigits: 1 })} sn`}</span>
      <button class="tus kucuk" type="button">Yeniden araştır</button>`;
    $(".int-ust button").onclick = () => arastir(kutu, kelime, { yenile: true });
    const eksik = (sonuc.hatalar || []).map(h => h.split(":")[0]);
    alt.innerHTML = `${s ? `<p class="uyari-notu yapay-uyari">⚠ ${U.kacis(sonuc.uyari)}</p>` : ""}
      ${kaynaklar.some(k => k.tur === "web") ? `<p class="uyari-notu">⚠ Web sayfaları sözlük değildir; yalnız onlara dayanan bilgiler işaretlidir, güvenilirliği düşüktür.</p>` : ""}
      ${!s && sonuc.yapay_hata && kaynaklar.length ? `<p class="yontem-notu">${U.kacis(sonuc.yapay_hata)} ${yardimNotu}</p>` : ""}
      ${eksik.length ? `<p class="yontem-notu">Şu kaynaklara ulaşılamadı: ${eksik.map(U.kacis).join(", ")}.</p>` : ""}
      ${baglantiNotu(sonuc.baglantilar)}`;
  }

  // ---------- Anlamı bilinen kelime: ansiklopedi ve söz kaynaklarından kısa bilgi ----------
  async function hafif(kutu, kelime) {
    if (!kutu || !navigator.onLine || okul()) return;
    kutu.innerHTML = `<section class="kayit internet int-hafif" hidden>
        <div class="kayit-ust"><span class="kayit-kaynak">İnternetten</span></div><div class="int-kaynaklar"></div></section>`;
    const bolum = kutu.firstElementChild, kart = kartlar(bolum.querySelector(".int-kaynaklar"));
    try {
      await akis("akis", { q: kelime, mod: "hafif", oto: "1" }, kutu, o => {
        if (o.t !== "kaynak" || !o.kaynaklar.length) return;
        bolum.hidden = false;
        kart.ekle(o.kaynaklar);
      });
    } catch { /* ek bilgi: gelmezse sayfa olduğu gibi kalır */ }
  }

  // Arama sonuçlarının üstünde tek satır. Yüksekliği baştan ayrılır: yanıt gelince sonuçlar yerinden oynamaz.
  async function serit(kutu, kelime) {
    if (!kutu || !navigator.onLine || okul()) return;
    kutu.innerHTML = `<p class="int-serit"><b>İnternetten</b> <span class="bos">soruluyor…</span></p>`;
    const yaz = h => { if (kutu.isConnected) kutu.querySelector(".int-serit").innerHTML = `<b>İnternetten</b> <span>${h}</span>`; };
    const ONCELIK = ["Vikipedi", "Vikiveri", "Vikisöz"];
    const yanitsiz = new Set(), bos = [];  // ulaşılamayan kaynak "kayıt yok" sayılmaz
    let sira = ONCELIK.length;
    try {
      await akis("akis", { q: kelime, mod: "hafif", oto: "1" }, kutu, o => {
        if (o.t === "yerel") o.bekleyen.forEach(ad => yanitsiz.add(ad));
        if (o.t === "kaynak" && !o.hata) { yanitsiz.delete(o.ad); if (!o.kaynaklar.length) bos.push(o.ad); }
        const k = o.t === "kaynak" && o.kaynaklar[0], n = ONCELIK.indexOf(o.ad);
        if (!k || n >= sira) return;
        sira = n;  // daha açıklayıcı kaynak gelince satır onunla değişir
        const metin = k.metin.replace(/\s+/g, " ");
        yaz(`${dis(k.url, k.ad)}: ${U.kacis(metin.length > 230 ? metin.slice(0, 230).replace(/\s\S*$/, "") + "…" : metin)}`);
      });
    } catch { /* aşağıda ele alınır */ }
    if (sira < ONCELIK.length || !kutu.isConnected) return;
    const notlar = [];
    if (bos.length) notlar.push(`“${U.kacis(kelime)}” için kayıt bulunamadı: ${bos.map(U.kacis).join(", ")}.`);
    if (yanitsiz.size) notlar.push(`Ulaşılamadı: ${[...yanitsiz].map(U.kacis).join(", ")}.${bos.length ? "" : " Bağlantınız kesik olabilir ya da ağınız bu siteleri engelliyor olabilir."}`);
    if (notlar.length) yaz(`<span class="bos">${notlar.join(" ")}</span>`);
    else kutu.innerHTML = "";
  }

  // ---------- Şiir dizesi ----------
  async function dize(kutu, { metin, ipucu = "", yenile = false, oto = false }, sonucHTML) {
    kutu.innerHTML = `<section class="internet" aria-busy="true"><p class="bos">${navigator.onLine && !okul() ? "Dize kaynaklarda aranıyor…" : okul() ? "Yerel derleme bakılıyor…" : "Çevrimdışı: yalnız yerel derleme bakılıyor…"}</p>
        <ul class="int-durum" aria-label="Sorulan kaynaklar"></ul><div class="int-kaynaklar"></div></section>`;
    const bolum = kutu.firstElementChild, durum = bolum.querySelector(".bos");
    const seritK = durumSeridi(bolum.querySelector(".int-durum")), kart = kartlar(bolum.querySelector(".int-kaynaklar"));
    let sonuc = null;
    try {
      await akis("akis_dize", { q: metin, ipucu, oto: oto && "1", yenile: yenile && "1", cevrimdisi: !navigator.onLine && "1" }, kutu, o => {
        if (o.t === "yerel") { o.bekleyen.forEach(ad => seritK.koy(ad, "bekliyor")); kart.ekle(o.kaynaklar); }
        else if (o.t === "basladi") seritK.koy(o.ad, "bekliyor");
        else if (o.t === "kaynak") { seritK.kaynak(o); kart.ekle(o.kaynaklar); }
        else if (o.t === "numarali" && o.kaynaklar.length) { kart.ekle(o.kaynaklar); durum.textContent = "Rehber kaynaklardan şairi ve şiiri çıkarıyor…"; }
        else if (o.t === "bitti") sonuc = o.sonuc;
      });
    } catch (e) {
      if (e.name === "AbortError") return;
      kutu.innerHTML = `<p class="bos">Rehber araştırması tamamlanamadı (${U.kacis(ulasilamadi(e))}).</p>`;
      return;
    }
    if (kutu.isConnected) sonucHTML(sonuc || { hata: "Rehber araştırması yanıt vermedi." });
  }

  window.BenguInternet = { baslat: y => { U = y; }, arastir, hafif, serit, dize };
})();
