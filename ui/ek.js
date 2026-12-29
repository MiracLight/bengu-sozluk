// Bengü — çalışma sayfaları ve masaüstü kolaylıkları:
// Alıştırma, Defterim, Edebî Sanatlar, Yardım; geri / ileri, kısayollar, son bakılanlar, yazdırma, gece görünümü,
// Defterim'in kullanıcı klasörüne yedeklenmesi. uygulama.js'ten önce yüklenir; o hazır olunca baslat(B) çağrılır.
window.BenguEk = (function () {
  "use strict";

  let B;  // uygulama.js'in ortak yardımcıları
  // Sonradan yüklenen bölümler (kutu.js, atolye.js, kesif.js) kendilerini ekle() ile bildirir:
  // { baslat(B), sayfalar: { ad: işlev }, madde(m), yazar(y), metin(m), anaSayfa() }
  const eklentiler = [];
  const duyur = (olay, veri) => eklentiler.forEach(x => {
    try { x[olay]?.(veri); } catch (e) { console.error(e); }  // bir bölümün hatası sayfanın kalanını bozmasın
  });
  const $ = (s, k = document) => k.querySelector(s);
  const $$ = (s, k = document) => [...k.querySelectorAll(s)];
  const e_ = s => B.kacis(s);
  const karistir = l => {
    for (let i = l.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [l[i], l[j]] = [l[j], l[i]]; }
    return l;
  };
  const girdiMi = el => el && (el.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName));

  // ---------- Kullanıcı verisinin yedeklenmesi ----------
  // Tarayıcı deposu bağlantı noktasına bağlıdır (nokta doluysa Defterim boş görünürdü); bu yüzden veriler
  // sunucu aracılığıyla %LOCALAPPDATA%\Bengu\kullanici.json dosyasına da yazılır. Yeni olan taraf kazanır.
  const ESLENEN = ["bengu-defter2", "bengu-notlar", "bengu-kartlar", "bengu-alistirma", "bengu-son",
    "bengu-rehber-gecmis", "bengu-gec-surum", "bengu-beyitler", "bengu-tekrar", "bengu-listeler"];
  let hamKoy, gonderT;

  function gonder() {
    clearTimeout(gonderT);
    gonderT = setTimeout(() => {
      const govde = { "bengu-zaman": B.depo.al("bengu-zaman", Date.now()) };
      ESLENEN.forEach(k => { const v = B.depo.al(k, undefined); if (v !== undefined) govde[k] = v; });
      fetch("/api/kullanici", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(govde), keepalive: true })
        .catch(() => {});
    }, 400);
  }

  // Ortak bilgisayarda (Ayarlar, okul.json) önceki öğrencinin Defterim'i tarayıcıda kalmasın; seçenek kapatılınca da
  // o oturumdaki kelimeler bilgisayar sahibinin dosyasına yazılmasın: oturum değiştiyse tarayıcıdaki kopya silinir
  let ortak = false;
  async function oturumDenetle() {
    let d;
    try { d = await B.api("durum"); } catch { return false; }
    ortak = !!d?.ortak;
    if (!d || B.depo.al("bengu-oturum", "") === d.oturum) return false;
    [...ESLENEN, "bengu-zaman"].forEach(k => localStorage.removeItem(k));
    hamKoy("bengu-oturum", d.oturum);
    return true;
  }

  async function esitle() {
    const silindi = await oturumDenetle();
    return await dosyadanAl() || silindi;
  }

  async function dosyadanAl() {
    const yerel = B.depo.al("bengu-zaman", 0);
    let s;
    try { s = await B.api("kullanici"); } catch { return false; }
    const uzak = s?.["bengu-zaman"] || 0;
    // Bu sırada kullanıcı bir şey değiştirdiyse sunucudaki eski kopya onu ezmesin
    if (uzak > yerel && B.depo.al("bengu-zaman", 0) === yerel) {
      ESLENEN.forEach(k => { if (k in s) hamKoy(k, s[k]); });
      hamKoy("bengu-zaman", uzak);
      return true;
    }
    if (yerel > uzak || (!uzak && ESLENEN.some(k => B.depo.al(k, undefined) !== undefined))) {
      if (!yerel) hamKoy("bengu-zaman", Date.now());
      gonder();
    }
    return false;
  }

  const notlar = () => B.depo.al("bengu-notlar", {});
  function notKaydet(baslik, metin) {
    const n = notlar();
    if (metin.trim()) n[baslik] = metin.slice(0, 2000); else delete n[baslik];
    B.depo.koy("bengu-notlar", n);
  }
  function defterEkle(baslik) {
    const d = B.defter();
    if (!d.includes(baslik)) B.depo.koy("bengu-defter2", [...d, baslik]);
  }

  // ---------- Masaüstü kolaylıkları ----------
  function temaUygula() {
    const gece = B.depo.al("bengu-tema", "kagit") === "gece";
    document.documentElement.classList.toggle("gece", gece);
    const t = $("#temaTus");
    if (t) {
      t.textContent = gece ? "☀" : "☾";
      t.title = gece ? "Kâğıt görünümüne geç" : "Gece görünümüne geç";
      t.setAttribute("aria-label", t.title);
    }
  }

  // Uygulama penceresinde tarayıcının geri düğmesi yoktur: geçmişteki sıra history.state ile izlenir
  let sira = 0, enSon = 0;
  function damgala() {
    if (history.state?.bengu == null) { sira += 1; enSon = sira; history.replaceState({ bengu: sira }, ""); }
    else { sira = history.state.bengu; enSon = Math.max(enSon, sira); }
    $("#geriTus").disabled = sira <= 1;
    $("#ileriTus").disabled = sira >= enSon;
  }

  function cubukKur() {
    const form = $("#aramaFormu"), baglanti = $("#baglantiTus");
    form.insertAdjacentHTML("beforebegin", `<div class="gezinti">
      <button type="button" class="yuvarlak" id="geriTus" title="Geri (Alt + ←)" aria-label="Geri">‹</button>
      <button type="button" class="yuvarlak" id="ileriTus" title="İleri (Alt + →)" aria-label="İleri">›</button></div>`);
    baglanti.insertAdjacentHTML("beforebegin", `<button type="button" class="yuvarlak" id="temaTus"></button>`);
    $("#geriTus").onclick = () => history.back();
    $("#ileriTus").onclick = () => history.forward();
    $("#temaTus").onclick = () => {
      B.depo.koy("bengu-tema", B.depo.al("bengu-tema", "kagit") === "gece" ? "kagit" : "gece");
      temaUygula();
    };
    const alt = $(".alt p");
    if (alt) alt.insertAdjacentHTML("beforeend", ` · <a href="#/yardim">Yardım ve hakkında</a>`);
    window.addEventListener("hashchange", damgala);
    damgala();
    const kutu = $("#aramaKutusu");
    kutu.title = "Aramaya atlamak için / tuşuna basın";
    kutu.addEventListener("focus", () => kutu.select());
  }

  function kisayollar(olay) {
    const k = olay.key;
    if ((k === "/" && !girdiMi(document.activeElement)) || ((olay.ctrlKey || olay.metaKey) && k.toLowerCase() === "k")) {
      olay.preventDefault();
      $("#aramaKutusu").focus();
      return;
    }
    if (k === "Escape" && girdiMi(document.activeElement)) { document.activeElement.blur(); return; }
    if (girdiMi(document.activeElement) || olay.ctrlKey || olay.metaKey || olay.altKey) return;
    if (kartDurum && $("#kartCalisma")) return kartTusu(olay);
    if (oturum && $("#alSoru .al-soru")) return alistirmaTusu(olay);
  }

  // Madde sayfası açılınca: son bakılanlar, yazdırma düğmesi, Defterim'deki maddeye kişisel not
  function madde(m) {
    B.depo.koy("bengu-son", [m.baslik, ...B.depo.al("bengu-son", []).filter(x => x !== m.baslik)].slice(0, 12));
    const eylem = $(".madde-eylemler");
    if (!eylem) return;
    eylem.insertAdjacentHTML("beforeend", `<button class="tus" id="yazdirTus" type="button" title="Maddeyi yazdır ya da PDF olarak kaydet">Yazdır</button>`);
    $("#yazdirTus").onclick = () => window.print();
    duyur("madde", m);
    if (!B.defter().includes(m.baslik)) return;
    $(".madde-yazilis")?.insertAdjacentHTML("afterend", `<label class="madde-not"><span>Notunuz</span>
      <textarea id="maddeNot" rows="2" placeholder="Bu kelimeyle ilgili kendi notunuz… (yalnız sizde saklanır)">${e_(notlar()[m.baslik] || "")}</textarea></label>`);
    $("#maddeNot")?.addEventListener("input", o => notKaydet(m.baslik, o.target.value));
  }

  function anaSayfa() {
    duyur("anaSayfa");
    const son = B.depo.al("bengu-son", []);
    if (!son.length) return;
    $(".karsilama")?.insertAdjacentHTML("afterend", `<div class="son-bakilan"><span>Son baktıklarınız:</span>
      ${son.map(b => `<a class="tanik-cip" href="${B.bag(b)}">${e_(b)}</a>`).join("")}</div>`);
  }

  // ---------- Defterim ----------
  let kartDurum = null;

  // Aralıklı tekrar: bilinen kart giderek seyrekleşen aralıklarla (1, 3, 7 … 120 gün) yeniden sorulur.
  // Kutu numarası "bengu-kartlar"da, bir sonraki tekrar günü ve günlük sayım "bengu-tekrar"da durur.
  const ARALIK = [0, 1, 3, 7, 14, 30, 60, 120];
  const gunYaz = (fark = 0) => { const t = new Date(); t.setDate(t.getDate() + fark); return `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, "0")}-${String(t.getDate()).padStart(2, "0")}`; };
  const tekrarlar = () => ({ tarih: {}, gun: {}, ...B.depo.al("bengu-tekrar", {}) });
  const bekliyor = (b, t = tekrarlar()) => (t.tarih[b] || "") <= gunYaz();
  const bekleyenKart = () => { const t = tekrarlar(); return B.defter().filter(b => bekliyor(b, t)).length; };
  function tekrarYaz(baslik, kutuNo) {
    const t = tekrarlar();
    t.tarih[baslik] = gunYaz(ARALIK[kutuNo]);
    t.gun[gunYaz()] = (t.gun[gunYaz()] || 0) + 1;
    const gunler = Object.keys(t.gun).sort().slice(-400);  // bir yıldan eski sayımlar tutulmaz
    B.depo.koy("bengu-tekrar", { ...t, gun: Object.fromEntries(gunler.map(g => [g, t.gun[g]])) });
  }
  async function defterim(eylem) {
    B.yukleniyor();
    kartDurum = null;
    const basliklar = B.defter();
    const ozet = basliklar.length ? await B.api("ozet", { b: basliklar.slice(-300).join("|") }) : [];
    const n = notlar();
    const bos = !basliklar.length;
    B.icerik.innerHTML = `
      <h2 class="bolum-baslik">Defterim</h2>
      <p class="alt-aciklama" id="defterOzeti">${bos ? "Kendi kelime listenizi oluşturun, kartlarla çalışın, çıktı alın." : defterOzeti(basliklar.length)}</p>
      <div class="defter-arac">
        ${bos ? "" : `<button class="tus dolu" id="kartBasla" type="button">Kartlarla çalış</button>
        <a class="tus" href="#/alistirma/defter">Defterden alıştırma</a>
        <button class="tus" id="defterYazdir" type="button">Yazdır</button>
        <button class="tus" id="defterKopya" type="button">Listeyi kopyala</button>
        <button class="tus" id="defterCsv" type="button" title="Excel'de açılabilen tablo">Tablo indir (CSV)</button>
        <button class="tus" id="defterYedek" type="button">Yedek al</button>`}
        <label class="tus">Yedekten yükle<input type="file" id="defterYukle" accept=".json,application/json" hidden></label>
      </div>
      ${bos ? `<p class="bos" style="text-align:center">Henüz bir şey yok. Bir maddeyi açıp “☆ Defterime ekle” düğmesine basın
          ya da <a href="#/alistirma">alıştırmada</a> takıldığınız kelimeleri buraya alın.</p>`
        : `<form class="sayfa-ara" role="search"><input type="search" id="defterAra" placeholder="Defterde ara: kelime, anlam ya da not…" aria-label="Defterde ara"></form>
      <div class="defter-liste">${[...ozet].reverse().map(o => `
        <article class="kart defter-kart" data-baslik="${e_(o.baslik)}">
          <div class="defter-ust">
            <h3><a href="${B.bag(o.baslik)}">${e_(o.baslik)}</a> ${o.osmanli ? `<span class="arap">${e_(o.osmanli)}</span>` : ""}
              ${o.koken ? B.rozetKoken(o.koken) : ""}</h3>
            <button class="tus kucuk cikar" type="button" title="Defterden çıkar" aria-label="${e_(o.baslik)} maddesini defterden çıkar">✕</button>
          </div>
          <p>${o.yok ? `<span class="bos">Bu madde artık sözlükte yok.</span>` : o.anlam ? e_(o.anlam) + (o.ingilizce ? ` <span class="ing">(İng.)</span>` : "")
            : `<span class="bos">Anlamı henüz eklenmemiş.</span>`}</p>
          <textarea class="defter-not" rows="1" placeholder="Not ekleyin…" aria-label="${e_(o.baslik)} için not">${e_(n[o.baslik] || "")}</textarea>
        </article>`).join("")}</div>`}`;

    $("#defterYukle").onchange = o => yedekYukle(o.target.files[0]);
    if (bos) return;
    const liste = $(".defter-liste");
    liste.addEventListener("input", o => {
      if (!o.target.classList.contains("defter-not")) return;
      notKaydet(o.target.closest(".defter-kart").dataset.baslik, o.target.value);
    });
    liste.addEventListener("click", o => {
      const t = o.target.closest(".cikar");
      if (!t) return;
      const b = t.closest(".defter-kart").dataset.baslik;
      B.depo.koy("bengu-defter2", B.defter().filter(x => x !== b));
      B.bildir(`“${b}” defterden çıkarıldı.`);
      defterim().catch(B.hata);
    });
    $("#defterAra").closest("form").addEventListener("submit", o => o.preventDefault());
    $("#defterAra").addEventListener("input", o => {
      const q = sade(o.target.value);
      $$(".defter-kart").forEach(k => { k.hidden = !!q && !sade(k.textContent + " " + $(".defter-not", k).value).includes(q); });
    });
    const satirlar = () => {
      const g = notlar();
      return ozet.filter(o => !o.yok).map(o => [o.baslik, o.osmanli || "", o.anlam || "", g[o.baslik] || ""]);
    };
    $("#kartBasla").onclick = () => kartBaslat(ozet.filter(o => !o.yok && o.anlam));
    if (eylem === "calis") $("#kartBasla").click();
    $("#defterYazdir").onclick = () => window.print();
    $("#defterKopya").onclick = () => panoya(satirlar().map(([b, os, a, not]) => `${b}${os ? ` (${os})` : ""}: ${a}${not ? ` — ${not}` : ""}`).join("\n"),
      "Liste panoya kopyalandı.");
    $("#defterCsv").onclick = () => indir("bengu-defterim.csv", csv([["Kelime", "Osmanlıca", "Anlam", "Not"], ...satirlar()]), "text/csv;charset=utf-8");
    $("#defterYedek").onclick = () => indir("bengu-defter-yedegi.json", JSON.stringify({ uygulama: "bengu", defter: B.defter(), notlar: notlar(),
      kartlar: B.depo.al("bengu-kartlar", {}), tekrar: tekrarlar().tarih }, null, 1), "application/json");
  }

  const sade = t => (t || "").toLocaleLowerCase("tr").normalize("NFD").replace(/[̀-ͯ'’]/g, "").replace(/ı/g, "i").trim();
  // = + - @ ile başlayan hücre tablo programında formül sayılmasın
  const csvHucre = v => { const s = String(v).replace(/\r?\n/g, " "); return `"${(/^[=+\-@]/.test(s) ? "'" + s : s).replace(/"/g, '""')}"`; };
  // Excel'in Türkçe harfleri tanıması için baştaki BOM, sütunları ayırması için noktalı virgül gerekir
  const csv = satirlar => "\ufeff" + satirlar.map(r => r.map(csvHucre).join(";")).join("\r\n");

  function panoya(metin, ileti) {
    (navigator.clipboard?.writeText(metin) ?? Promise.reject()).then(() => B.bildir(ileti), () => window.prompt("Kopyalayın:", metin));
  }
  function indir(ad, icerik, tur) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([icerik], { type: tur }));
    a.download = ad;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    B.bildir(`${ad} indirildi (İndirilenler klasörü).`);
  }
  async function yedekYukle(dosya) {
    if (!dosya) return;
    let y = null;
    try { y = JSON.parse(await dosya.text()); } catch { /* aşağıda bildirilir */ }
    if (y?.uygulama !== "bengu" || !Array.isArray(y.defter)) return B.bildir("Bu dosya bir Bengü defter yedeği değil.");
    const gelen = y.defter.filter(x => typeof x === "string" && x.length <= 120);
    const onceki = B.defter();
    B.depo.koy("bengu-defter2", [...new Set([...onceki, ...gelen])]);
    // Bozuk ya da elle değiştirilmiş yedekteki beklenmeyen değerler alınmaz
    const yalniz = (x, tip) => Object.fromEntries(Object.entries(x && typeof x === "object" ? x : {}).filter(([, v]) => typeof v === tip));
    B.depo.koy("bengu-notlar", { ...yalniz(y.notlar, "string"), ...notlar() });
    B.depo.koy("bengu-kartlar", { ...yalniz(y.kartlar, "number"), ...B.depo.al("bengu-kartlar", {}) });
    const t = tekrarlar();
    B.depo.koy("bengu-tekrar", { ...t, tarih: { ...yalniz(y.tekrar, "string"), ...t.tarih } });
    B.bildir(`${B.defter().length - onceki.length} yeni madde eklendi.`);
    defterim().catch(B.hata);
  }

  // Kartlarla çalışma: günü gelen kartlar, az bilinenler önce (en çok 30); "Tekrar" denen kart tur sonunda yine sorulur.
  // Günü gelen kart yoksa bütün defter çalışılabilir.
  function kartBaslat(ozet) {
    if (!ozet.length) return B.bildir("Çalışılacak anlamlı bir madde yok.");
    const k = B.depo.al("bengu-kartlar", {}), t = tekrarlar(), gelen = ozet.filter(o => bekliyor(o.baslik, t));
    if (!gelen.length) B.bildir("Bugün günü gelen kart yok; bütün defteri çalışıyorsunuz.");
    const sirali = karistir([...(gelen.length ? gelen : ozet)]).sort((a, b) => (k[a.baslik] || 0) - (k[b.baslik] || 0)).slice(0, 30);
    kartDurum = { kuyruk: sirali, i: 0, ilk: sirali.length, bilinen: 0, tekrar: 0, acik: false, arapOn: B.depo.al("bengu-kart-on", false) };
    kartCiz();
  }

  const defterOzeti = n => `${B.sayi(n)} madde · ${bekleyenKart() ? `${B.sayi(bekleyenKart())} kart bugün tekrar bekliyor` : "bugünlük tekrar bitti"} · ${ortak ? "ortak bilgisayar: Bengü kapanınca silinir, saklamak için dışa aktarın" : "yalnız bu bilgisayarda saklanır"}`;

  function kartCiz() {
    const d = kartDurum;
    $("#defterOzeti").textContent = defterOzeti(B.defter().length);
    let kutu = $("#kartCalisma");
    if (!kutu) {
      $(".defter-liste").hidden = true;
      $(".defter-arac").hidden = true;
      $("#defterAra").closest("form").hidden = true;
      $(".defter-arac").insertAdjacentHTML("afterend", `<section class="kart suslu calisma-karti" id="kartCalisma" aria-live="polite"></section>`);
      kutu = $("#kartCalisma");
    }
    const o = d.kuyruk[d.i];
    if (!o) {
      const kalan = bekleyenKart();
      kutu.innerHTML = `<h3>Tur bitti</h3><p>${d.ilk} karttan ${d.bilinen} tanesini ilk seferde bildiniz${d.tekrar ? `, ${d.tekrar} kez tekrar ettiniz` : ""}.</p>
        <p class="yontem-notu">${kalan ? `${kalan} kart daha bugün tekrar bekliyor.` : "Bugünlük tekrar tamam. Bildiğiniz kartlar giderek seyrekleşen aralıklarla yeniden sorulacak."}</p>
        <div class="calisma-tuslar"><button class="tus dolu" id="kartYine" type="button">Yeniden çalış</button>
        <button class="tus" id="kartKapat" type="button">Deftere dön</button></div>`;
      $("#kartYine").onclick = () => defterim().then(() => $("#kartBasla")?.click()).catch(B.hata);
      $("#kartKapat").onclick = () => defterim().catch(B.hata);
      return;
    }
    const arapOn = d.arapOn && o.osmanli;
    const not = notlar()[o.baslik];
    kutu.innerHTML = `
      <div class="calisma-ust"><span>${d.i + 1} / ${d.kuyruk.length}</span>
        <label><input type="checkbox" id="kartArap" ${d.arapOn ? "checked" : ""}> Ön yüzde Arap harfleri</label>
        <button class="tus kucuk" id="kartKapat" type="button">Bitir</button></div>
      <div class="calisma-on">${arapOn ? `<div class="arap buyuk-yazi">${e_(o.osmanli)}</div>` : `<div class="buyuk-kelime">${e_(o.baslik)}</div>`}</div>
      ${d.acik ? `<div class="calisma-arka">
          ${arapOn ? `<div class="buyuk-kelime">${e_(o.baslik)}</div>` : o.osmanli ? `<div class="arap">${e_(o.osmanli)}</div>` : ""}
          <p>${e_(o.anlam)}</p>${not ? `<p class="yontem-notu">Notunuz: ${e_(not)}</p>` : ""}
          <a class="devam" href="${B.bag(o.baslik)}">Maddeye git →</a></div>
        <div class="calisma-tuslar"><button class="tus" id="kartTekrar" type="button">↻ Tekrar (1)</button>
          <button class="tus dolu" id="kartBildim" type="button">✓ Bildim (2)</button>
          <button class="tus" id="kartKolay" type="button" title="Daha uzun ara verilir">Çok kolay (3)</button></div>`
        : `<div class="calisma-tuslar"><button class="tus dolu" id="kartGoster" type="button">Göster (boşluk)</button></div>`}`;
    $("#kartKapat").onclick = () => defterim().catch(B.hata);
    $("#kartArap").onchange = olay => { d.arapOn = olay.target.checked; B.depo.koy("bengu-kart-on", d.arapOn); kartCiz(); };
    $("#kartGoster")?.addEventListener("click", () => { d.acik = true; kartCiz(); });
    $("#kartBildim")?.addEventListener("click", () => kartYanit(true));
    $("#kartKolay")?.addEventListener("click", () => kartYanit(true, 2));
    $("#kartTekrar")?.addEventListener("click", () => kartYanit(false));
  }

  function kartYanit(bildi, adim = 1) {
    const d = kartDurum, o = d.kuyruk[d.i], k = B.depo.al("bengu-kartlar", {});
    const ilkKez = d.i < d.ilk;
    if (bildi) {
      if (ilkKez) d.bilinen += 1;
      // Bu turda bilinemeyen kart en başa döner; sonradan bilinse de yarın yeniden sorulur
      k[o.baslik] = ilkKez ? Math.min((k[o.baslik] || 0) + adim, ARALIK.length - 1) : 1;
    } else {
      k[o.baslik] = 0;
      d.tekrar += 1;
      d.kuyruk.push(o);
    }
    B.depo.koy("bengu-kartlar", k);
    tekrarYaz(o.baslik, k[o.baslik]);
    d.i += 1;
    d.acik = false;
    kartCiz();
  }

  function kartTusu(olay) {
    const d = kartDurum;
    if (!d.kuyruk[d.i]) return;
    if (olay.key === " " || olay.key === "Enter") {
      if (olay.target.closest?.("button, a")) return;  // odaktaki düğme kendi işini yapsın
      olay.preventDefault();
      if (!d.acik) { d.acik = true; kartCiz(); }
    } else if (d.acik && /^[123]$/.test(olay.key)) kartYanit(olay.key !== "1", olay.key === "3" ? 2 : 1);
  }

  // ---------- Alıştırma ----------
  const MODLAR = {
    yazi: { ad: "Yazıyı oku", soru: "Bu kelime nasıl okunur?", aciklama: "Arap harfli yazılışı görüp okunuşunu seçin." },
    yazim: { ad: "Nasıl yazılır?", soru: "Osmanlıca yazılışı hangisi?", aciklama: "Kelimenin Arap harfli doğru yazılışını seçin." },
    anlam: { ad: "Anlamını bil", soru: "Anlamı nedir?", aciklama: "Kelimenin anlamını seçin." }
  };
  const SEVIYELER = {
    baslangic: { ad: "Başlangıç", aciklama: "Günümüzde de bildiğiniz kelimeler" },
    ileri: { ad: "İleri", aciklama: "Kanar lügatinden eski kelimeler" },
    defter: { ad: "Defterim", aciklama: "Kendi kelimeleriniz" }
  };
  // Ders sayfasında kaydedilen listeler: { ad: { kelimeler: [{ baslik, anlam, osmanli }], aciklama } }
  const listeler = () => B.depo.al("bengu-listeler", {});
  // Osmanlı elifbası: harf, adı, okunuşu, sonraki harfe bitişir mi
  const ELIFBA = [["ا", "elif", "a, e", 0], ["ب", "be", "b", 1], ["پ", "pe", "p", 1], ["ت", "te", "t", 1], ["ث", "se", "s", 1],
    ["ج", "cim", "c", 1], ["چ", "çim", "ç", 1], ["ح", "ha", "h", 1], ["خ", "hı", "h", 1], ["د", "dal", "d", 0], ["ذ", "zel", "z", 0],
    ["ر", "rı", "r", 0], ["ز", "ze", "z", 0], ["ژ", "je", "j", 0], ["س", "sin", "s", 1], ["ش", "şın", "ş", 1], ["ص", "sad", "s", 1],
    ["ض", "dad", "d, z", 1], ["ط", "tı", "t, d", 1], ["ظ", "zı", "z", 1], ["ع", "ayın", "’, a, ı", 1], ["غ", "gayın", "g, ğ", 1],
    ["ف", "fe", "f", 1], ["ق", "kaf", "k", 1], ["ک", "kef", "k, g, ğ, n", 1], ["گ", "gef", "g", 1], ["ڭ", "nef (sağır kef)", "n", 1],
    ["ل", "lâm", "l", 1], ["م", "mim", "m", 1], ["ن", "nun", "n", 1], ["و", "vav", "v, o, ö, u, ü", 0], ["ه", "he", "h, e, a", 1],
    ["ی", "ye", "y, ı, i", 1]];
  let oturum = null, secim = null;

  const elifbaHTML = () => {
    const Z = "‍";  // bitiştirme işareti: harfin başta, ortada ve sondaki biçimini gösterir
    return `<details class="kart elifba"><summary>Osmanlı elifbası: harfler ve bitişik biçimleri</summary>
      <table><thead><tr><th>Harf</th><th>Adı</th><th>Okunuşu</th><th>Başta</th><th>Ortada</th><th>Sonda</th></tr></thead>
      <tbody>${ELIFBA.map(([h, ad, ses, bitisir]) => `<tr><td class="arap">${h}</td><td>${ad}</td><td>${ses}</td>
        <td class="arap">${bitisir ? h + Z : h}</td><td class="arap">${bitisir ? Z + h + Z : Z + h}</td><td class="arap">${Z + h}</td></tr>`).join("")}</tbody></table>
      <p class="yontem-notu">ا د ذ ر ز ژ و harfleri kendilerinden sonraki harfe bitişmez. Kısa ünlüler çoğunlukla yazılmaz.</p></details>`;
  };

  function alistirma(seviye, liste) {
    secim = secim || B.depo.al("bengu-alistirma", {}).secim || { mod: "yazi", seviye: "baslangic" };
    if (seviye === "liste" && listeler()[liste]) {
      oturum = null;
      secim = { ...secim, seviye, liste };
    } else if (seviye && SEVIYELER[seviye]) {
      if (oturum && oturum.seviye !== seviye) oturum = null;
      secim.seviye = seviye;
    }
    alistirmaCiz();
  }

  function alistirmaCiz() {
    const ist = B.depo.al("bengu-alistirma", {});
    const m = ist[secim.mod];
    const adlar = Object.keys(listeler());
    if (secim.seviye === "liste" && !adlar.includes(secim.liste)) secim = { mod: secim.mod, seviye: "baslangic" };
    const cip = (tip, deger, x) => `<button type="button" class="al-secenek ${secim[tip] === deger ? "secili" : ""}" data-tip="${tip}" data-deger="${deger}"
        aria-pressed="${secim[tip] === deger}"><b>${x.ad}</b><small>${x.aciklama}</small></button>`;
    B.icerik.innerHTML = `
      <h2 class="bolum-baslik">Osmanlıca Alıştırma</h2>
      <section class="kart suslu al-ayar">
        <div class="al-grup" role="group" aria-label="Alıştırma türü">${Object.entries(MODLAR).map(([k, x]) => cip("mod", k, x)).join("")}</div>
        <div class="al-grup" role="group" aria-label="Kelime düzeyi">${Object.entries(SEVIYELER).map(([k, x]) => cip("seviye", k, x)).join("")}</div>
        ${adlar.length ? `<label class="al-liste">Ders listesi
          <select id="alListe"><option value="">Seçin…</option>${adlar.map(a => `<option ${secim.seviye === "liste" && a === secim.liste ? "selected" : ""}>${e_(a)}</option>`).join("")}</select></label>` : ""}
        <div class="calisma-tuslar"><button class="tus dolu" id="alBasla" type="button">${oturum ? "Yeni tur" : "Başla"} (10 soru)</button></div>
        <p class="yontem-notu al-istatistik">${m?.toplam ? `“${MODLAR[secim.mod].ad}” alıştırmasında şimdiye dek ${B.sayi(m.toplam)} sorunun ${B.sayi(m.dogru)} tanesi doğru (%${Math.round(100 * m.dogru / m.toplam)})` : ""}</p>
      </section>
      <div id="alSoru" aria-live="polite"></div>
      ${elifbaHTML()}`;
    $$(".al-secenek").forEach(b => b.onclick = () => {
      secim[b.dataset.tip] = b.dataset.deger;
      oturum = null;
      B.depo.koy("bengu-alistirma", { ...B.depo.al("bengu-alistirma", {}), secim });
      alistirmaCiz();
    });
    $("#alListe")?.addEventListener("change", o => alistirma(o.target.value ? "liste" : "baslangic", o.target.value));
    $("#alBasla").onclick = () => turBaslat().catch(B.hata);
    if (oturum) soruCiz();  // bir maddeye bakıp dönünce tur kaldığı yerden sürer
  }

  async function turBaslat() {
    const p = { mod: secim.mod, seviye: secim.seviye, n: 10 };
    if (secim.seviye === "defter") {
      const d = B.defter();
      if (!d.length) { $("#alSoru").innerHTML = `<p class="bos" style="text-align:center">Defteriniz boş. Madde sayfalarından kelime ekleyin.</p>`; return; }
      p.kelimeler = karistir([...d]).slice(0, 40).join("|");
    }
    if (secim.seviye === "liste") {
      p.seviye = "defter";
      p.kelimeler = karistir(listeler()[secim.liste].kelimeler.map(k => k.baslik)).slice(0, 40).join("|");
    }
    const r = await B.api("alistirma", p);
    if (!r.sorular.length) {
      $("#alSoru").innerHTML = `<p class="bos" style="text-align:center">${p.kelimeler
        ? "Bu listede Arap harfli yazılışı ve Türkçe anlamı bilinen kelime yok." : "Soru hazırlanamadı."}</p>`;
      return;
    }
    oturum = { ...r, i: 0, dogruSayi: 0, secilen: null, yanlislar: [] };
    soruCiz();
    $("#alSoru").scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  function soruCiz() {
    const o = oturum, kutu = $("#alSoru");
    const s = o.sorular[o.i];
    if (!s) return sonucCiz();
    const bitti = o.secilen !== null;
    const arapSecenek = o.mod === "yazim";
    const soruGovde = o.mod === "yazi" ? `<div class="arap buyuk-yazi">${e_(s.osmanli)}</div>`
      : `<div class="buyuk-kelime">${e_(s.baslik)}</div>${o.mod === "anlam" ? `<div class="arap">${e_(s.osmanli)}</div>` : `<div class="yontem-notu">${e_(s.anlam)}</div>`}`;
    kutu.innerHTML = `<section class="kart suslu al-soru">
      <div class="calisma-ust"><span>Soru ${o.i + 1} / ${o.sorular.length}</span><span>Doğru ${o.dogruSayi}</span></div>
      <p class="al-istem">${MODLAR[o.mod].soru}</p>
      ${soruGovde}
      <div class="al-yanitlar ${o.mod}">${s.secenekler.map((x, i) => `<button type="button" data-i="${i}" ${bitti ? "disabled" : ""}
          class="al-yanit ${bitti && i === s.dogru ? "dogru" : ""} ${bitti && i === o.secilen && i !== s.dogru ? "yanlis" : ""}">
          <small>${i + 1}</small><span class="${arapSecenek ? "arap" : ""}">${e_(x)}</span></button>`).join("")}</div>
      ${bitti ? `<div class="al-geri ${o.secilen === s.dogru ? "dogru" : "yanlis"}">
          <b>${o.secilen === s.dogru ? "Doğru!" : "Doğrusu:"}</b> ${e_(s.baslik)} <span class="arap">${e_(s.osmanli)}</span> ${e_(s.anlam)}
          <a href="${B.bag(s.baslik)}">Maddeye git →</a></div>
        <div class="calisma-tuslar"><button class="tus dolu" id="alSonraki" type="button">${o.i + 1 < o.sorular.length ? "Sonraki soru" : "Sonucu gör"} (Enter)</button></div>` : ""}
    </section>`;
    $$(".al-yanit", kutu).forEach(b => b.onclick = () => yanitla(+b.dataset.i));
    $("#alSonraki")?.addEventListener("click", sonraki);
  }

  function yanitla(i) {
    const o = oturum, s = o.sorular[o.i];
    if (o.secilen !== null || i >= s.secenekler.length) return;
    o.secilen = i;
    const bildi = i === s.dogru;
    o.dogruSayi += bildi;
    if (!bildi) o.yanlislar.push(s);
    const ist = B.depo.al("bengu-alistirma", {});
    const m = ist[o.mod] || { toplam: 0, dogru: 0 };
    ist[o.mod] = { toplam: m.toplam + 1, dogru: m.dogru + (bildi ? 1 : 0) };
    B.depo.koy("bengu-alistirma", ist);
    soruCiz();
    $("#alSonraki")?.focus({ preventScroll: true });
  }

  function sonraki() {
    oturum.i += 1;
    oturum.secilen = null;
    soruCiz();
  }

  function sonucCiz() {
    const o = oturum, n = o.sorular.length;
    $("#alSoru").innerHTML = `<section class="kart suslu al-soru">
      <h3>${n} sorunun ${o.dogruSayi} tanesi doğru</h3>
      <p>${o.dogruSayi === n ? "Kusursuz bir tur." : o.dogruSayi >= n * 0.7 ? "Güzel gidiyor; kaçanlara bir daha bakın." : "Kaçan kelimeleri defterinize alıp kartlarla çalışabilirsiniz."}</p>
      ${o.yanlislar.length ? `<ul class="al-yanlislar">${o.yanlislar.map(s => `<li><a href="${B.bag(s.baslik)}">${e_(s.baslik)}</a> <span class="arap">${e_(s.osmanli)}</span> ${e_(s.anlam)}</li>`).join("")}</ul>` : ""}
      <div class="calisma-tuslar"><button class="tus dolu" id="alYine" type="button">Yeni tur</button>
        ${o.yanlislar.length ? `<button class="tus" id="alDeftere" type="button">☆ Kaçanları deftere ekle</button>` : ""}</div>
    </section>`;
    $("#alYine").onclick = () => turBaslat().catch(B.hata);
    $("#alDeftere")?.addEventListener("click", olay => {
      o.yanlislar.forEach(s => defterEkle(s.baslik));
      olay.target.disabled = true;
      B.bildir("Kaçan kelimeler defterinize eklendi.");
    });
  }

  function alistirmaTusu(olay) {
    if (/^[1-4]$/.test(olay.key)) yanitla(+olay.key - 1);
    else if (olay.key === "Enter" && oturum.secilen !== null && !olay.target.closest?.("button, a")) { olay.preventDefault(); sonraki(); }
  }

  // ---------- Edebî Sanatlar ----------
  const GRUP_SIRA = ["Söz sanatları", "Anlam sanatları", "Şiir bilgisi", "Nazım biçimleri", "Nazım türleri",
    "Nesir ve anlatı türleri", "Edebî akımlar ve topluluklar", "Modern kavramlar"];

  async function sanatlar() {
    B.yukleniyor();
    const l = await B.api("sanatlar");
    const gruplar = {};
    l.forEach(x => (gruplar[x.alt_tur] ||= []).push(x));
    const adlar = Object.keys(gruplar).sort((a, b) => (GRUP_SIRA.indexOf(a) + 1 || 99) - (GRUP_SIRA.indexOf(b) + 1 || 99));
    B.icerik.innerHTML = `
      <h2 class="bolum-baslik">Edebî Sanatlar ve Terimler</h2>
      <form class="sayfa-ara" role="search"><input type="search" id="sanatAra" placeholder="Sanat, biçim ya da tanım arayın: teşbih, benzetme, gazel…" aria-label="Edebî sanatlarda ara"></form>
      <div class="tur-secici">${adlar.map((g, i) => `<button type="button" class="tanik-cip" data-grup="${i}">${e_(g)} <small>${gruplar[g].length}</small></button>`).join("")}</div>
      ${adlar.map((g, i) => `<section class="sanat-grup" id="grup-${i}">
        <h3 class="alt-baslik">${e_(g)}</h3>
        <div class="liste-izgara">${gruplar[g].map(x => `<a class="sonuc kart sanat-kart" href="${B.bag(x.baslik)}">
          <h3>${e_(x.baslik)} ${x.osmanli ? `<span class="arap">${e_(x.osmanli)}</span>` : ""}</h3>
          <p>${e_(x.anlam || "")}</p>
          ${x.diger || x.ornek ? `<p class="sonuc-alt">${[x.diger ? "Diğer adı: " + e_(x.diger) : "", x.ornek ? "Örnekli" : ""].filter(Boolean).join(" · ")}</p>` : ""}
        </a>`).join("")}</div></section>`).join("")}
      <p class="bos" id="sanatYok" hidden style="text-align:center">Bu adla bir sanat ya da terim yok.</p>`;
    // Satır içi olay işleyicisi CSP gereği yok: Enter sayfayı yenilemesin
    $("#sanatAra").closest("form").addEventListener("submit", o => o.preventDefault());
    $$("[data-grup]").forEach(b => b.onclick = () => $(`#grup-${b.dataset.grup}`).scrollIntoView({ behavior: "smooth", block: "start" }));
    const kartlar = $$(".sanat-kart").map(k => [k, sade(k.textContent)]);
    $("#sanatAra").addEventListener("input", o => {
      const q = sade(o.target.value);
      kartlar.forEach(([k, m]) => { k.hidden = !!q && !m.includes(q); });
      $$(".sanat-grup").forEach(g => { g.hidden = !$(".sanat-kart:not([hidden])", g); });
      $("#sanatYok").hidden = kartlar.some(([k]) => !k.hidden);
    });
  }

  // ---------- Yardım ve hakkında ----------
  async function yardim() {
    B.yukleniyor();
    const [d, ist] = await Promise.all([B.api("durum"), B.api("istatistik")]);
    const ozellik = (bag, ad, metin) => `<li><a href="${bag}"><b>${ad}</b></a>: ${metin}</li>`;
    const telefon = !!document.documentElement.dataset.android;
    const tus = (t, ad) => `<tr><td>${t.map(x => `<kbd>${x}</kbd>`).join(" + ")}</td><td>${ad}</td></tr>`;
    B.icerik.innerHTML = `
      <h2 class="bolum-baslik">Yardım ve Hakkında</h2>
      <div class="izgara">
        <article class="kart suslu k-6"><h3>Neler yapabilirsiniz?</h3><ul class="liste-noktali">
          ${ozellik("#/", "Arama", "Kelime, deyim, atasözü; çekimli biçimler ve Arap harfleriyle de. Yazdıkça öneriler açılır, yazım yanlışında doğrusu önerilir.")}
          ${ozellik("#/rehber", "Rehber", "Sorunuzu kendi cümlenizle sorun; beyit, kafiye, köken, çözümleme.")}
          ${ozellik("#/beyit", "Beyit", "Hatırladığınız dizeyi bulun; beyitleri kelime kelime açıklayın, kafiyeye, şaire ve vezne göre gezin.")}
          ${ozellik("#/derlem", "Derlem taraması", "Bir kelimenin edebî metinlerdeki bütün geçişleri; yüzyıla, yazara ve geleneğe göre süzme, sıklık, CSV.")}
          ${ozellik("#/ders", "Ders araçları", "Metnin sözlükçesi; kelimelerden yanıt anahtarlı çalışma kâğıdı, yazdırma ve Word dosyası.")}
          ${ozellik("#/madde/gönül", "Kaynak gösterme", "Madde ve metin sayfasındaki “Kaynak göster” düğmesi: İSNAD, APA, MLA, Chicago, BibTeX, RIS.")}
          ${ozellik("#/ayarlar", "Okul kipi", "İnterneti ve yapay zekâyı kapatır, kaba sözleri gizler; ortak bilgisayarda Defterim diske yazılmaz.")}
          ${ozellik("#/ceviri", "Çeviri", "Bugünkü Türkçe ⇄ Osmanlıca karşılıklar.")}
          ${ozellik("#/atolye/siir", "Atölye: şiir çözümleme", "Dizeleri yapıştırın; vezin, takti‘, kafiye, redif ve nazım biçimi bulunur.")}
          ${ozellik("#/atolye/yazi", "Atölye: Osmanlıca yaz ve oku", "Latin harfli cümleyi Osmanlı yazısına, Arap harfli metni okunuşuna çevirir.")}
          ${ozellik("#/atolye/ebced", "Atölye: ebced ve takvim", "Tarih düşürme hesabı; Miladî, Hicrî ve Rumî takvim çevirisi.")}
          ${ozellik("#/madde/gönül", "Kelimenin yolculuğu ve haritası", "Madde sayfasında: kelimenin yüzyıllara göre kullanımı, onu en çok anan şairler, birlikte geçtiği kelimeler.")}
          ${ozellik("#/alistirma", "Alıştırma", "Osmanlıca yazıyı okuma, yazım ve anlam soruları; elifba tablosu.")}
          ${ozellik("#/defterim", "Defterim", "Kelime listeniz: notlar, unutmaya yakın geri gelen çalışma kartları, yazdırma ve yedekleme.")}
          ${ozellik("#/sanatlar", "Edebî Sanatlar", "Sanatlar, nazım biçimleri ve terimler.")}
          ${ozellik("#/yazarlar", "Yazarlar", "Biyografiler, eserler, derlemdeki metinler ve şairin söz varlığı.")}
        </ul></article>
        ${telefon ? `<article class="kart suslu k-6"><h3>Telefonda Bengü</h3><ul class="liste-noktali">
          <li><b>Seçtiğiniz kelimeyi arayın:</b> başka bir uygulamada kelimeyi seçin, açılan menüden “Bengü'de ara”ya dokunun. Uzun metin seçerseniz Rehber kelime kelime çözümler.</li>
          <li><b>Paylaşarak gönderin:</b> metni Paylaş menüsünden Bengü'ye gönderebilirsiniz.</li>
          <li><b>Ana ekran aracı:</b> ana ekranda boş yere uzun basın, Araçlar'dan Bengü'yü seçin; günün kelimesi her gün yenilenir.</li>
          <li><b>Kısayollar:</b> Bengü simgesine uzun basınca Ara, Rehber, Beyit ve Defterim açılır.</li>
          <li><b>Sesle arama:</b> arama kutusundaki mikrofona dokunun. Sesi telefonunuzun konuşma tanıma uygulaması yazıya çevirir; bu, ses kaydını kendi sunucusuna gönderebilir.</li></ul></article>` : ""}
        <article class="kart suslu k-6" ${telefon ? "hidden" : ""}><h3>Klavye kısayolları</h3><table class="kisayol"><tbody>
          ${tus(["/"], "Arama kutusuna git")}
          ${tus(["Ctrl", "K"], "Arama kutusuna git (yazarken de)")}
          ${tus(["↑", "↓"], "Arama önerileri arasında gez, Enter ile aç")}
          ${tus(["Esc"], "Yazı alanından çık")}
          ${tus(["Alt", "←"], "Geri")}
          ${tus(["Alt", "→"], "İleri")}
          ${tus(["Ctrl", "+"], "Yazıyı büyüt")}
          ${tus(["Ctrl", "P"], "Sayfayı yazdır ya da PDF olarak kaydet")}
          ${tus(["1 – 4"], "Alıştırmada yanıt seç")}
          ${tus(["Boşluk"], "Çalışma kartının arkasını göster")}
          ${tus(["1 – 3"], "Çalışma kartında: tekrar, bildim, çok kolay")}
          ${tus(["Ctrl", "Enter"], "Atölye'de şiiri çözümle")}
        </tbody></table></article>
        <article class="kart k-6"><h3>Gizlilik</h3>
          ${window.BenguOkul.acik() ? `<p class="okul-not">Okul kipi açık: Bengü internete bağlanmıyor, aşağıdakilerin hiçbiri gönderilmiyor.</p>` : ""}
          <p>Sözlük, çeviri, tanıklar, alıştırma ve Defterim <b>bilgisayarınızda</b> çalışır. Bengü hesap istemez, kullanım verisi toplamaz.</p>
          <p>İnternet varken ve ilgili ayar açıkken dışarıya şunlar gidebilir:</p>
          <ul class="liste-noktali">
            ${telefon ? "" : "<li>Yeni sürüm denetimi: GitHub'dan yalnız son sürüm numarası sorulur.</li>"}
            <li>İnternetteki kaynaklar: aradığınız ya da açtığınız kelime Vikipedi, Vikiveri ve Vikisöz'e; sözlükte anlamı yoksa Vikisözlük, Vikikaynak ve genel web aramasına da (Tavily, Firecrawl) kendiliğinden gönderilir. Çözümlemede sözlükte olmayan kelimeler ve derlemde bulunmayan dizeler de aranır.</li>
            <li>Yapay zekâ: kelime, sözlükteki ipuçları ve bulunan kaynak parçaları; Rehber sorunuzu anlayamazsa sorunun metni. Beyit sayfasında “Bugünkü Türkçeyle açıkla” düğmesine basarsanız o beyit ve kelime anlamları. Ücretsiz servisler gönderilenleri kayda alabilir.</li>
          </ul>
          <p><a href="#/ayarlar">Ayarlar</a>'dan kendiliğinden aramayı, bütün çevrimiçi kaynakları ve yapay zekâyı ayrı ayrı kapatabilirsiniz. “Okul kipi” hepsini birden kapatır, kaba ve müstehcen maddeleri gizler; “Ortak bilgisayar” Defterim'i diske yazmaz.</p></article>
        <article class="kart k-6"><h3>Bengü hakkında</h3>
          <p>Sürüm ${e_(d.surum)} (${e_(d.tarih)}) · ${B.sayi(ist.baslik)} madde başı · ${B.sayi(ist.satir)} tanık satırı.</p>
          <p>Uygulama kodu MIT lisanslıdır. Sözlük verilerinin kaynakları ve lisansları her maddede ve <a href="#/kaynaklar">Kaynaklar</a> sayfasında yazılıdır.
            Her maddede tanımı kimin yazdığı belirtilir. “Bengü açıklaması” etiketli açıklamalar yapay zekâ yardımıyla yazıldı; bunlar, derleme maddeleri ve yazar biyografileri uzman denetiminden geçmedi.</p>
          <p>Bir yanlış mı gördünüz? <a href="https://github.com/MiracLight/bengu-sozluk/issues" target="_blank" rel="noopener">Hata ve öneri bildirin ↗</a></p>
          ${telefon ? "" : `<p class="yontem-notu">Bir sorun yaşarsanız Başlat menüsündeki “Bengü öz testi”ni çalıştırın; kayıtlar %LOCALAPPDATA%\\Bengu\\gunluk.txt dosyasındadır.</p>`}</article>
      </div>`;
  }

  function baslat(yardimcilar) {
    B = yardimcilar;
    hamKoy = B.depo.koy.bind(B.depo);
    localStorage.removeItem("bengu-oyun");  // 1.6 ve öncesinin oyun sayaçları
    B.depo.koy = (k, v) => {
      hamKoy(k, v);
      if (ESLENEN.includes(k)) { hamKoy("bengu-zaman", Date.now()); gonder(); }
    };
    Object.assign(B, { kopyala: panoya, indir, csv, defterEkle, sade, karistir });
    cubukKur();
    duyur("baslat", B);
    temaUygula();
    document.addEventListener("keydown", kisayollar);
    esitle().then(degisti => { if (degisti) B.yonlendir(); });
  }

  const sayfalar = { defterim, alistirma, sanatlar, yardim };
  function ekle(bolum) {
    eklentiler.push(bolum);
    Object.assign(sayfalar, bolum.sayfalar || {});
  }
  return { baslat, madde, anaSayfa, yazar: y => duyur("yazar", y), metin: m => duyur("metin", m), ekle, bekleyenKart, sayfalar };
})();
