// Bengü — okul ve ortak bilgisayar ayarları (sunucu tarafı: cekirdek/okul.py).
// Okul kipi açıkken sunucu index.html'e data-okul yazar: internet gerektiren düğmeler (.yalniz-ag) okul.css ile gizlenir.
(function () {
  "use strict";
  let B;
  const acik = () => document.documentElement.dataset.okul === "1";

  async function kaydet(govde) {
    const r = await fetch("/api/ayarlar", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(govde) });
    if (!r.ok) throw new Error("Ayar kaydedilemedi.");
    location.reload();  // bütün sayfalar yeni kiple kurulsun
  }

  // Ayarlar sayfasındaki bölüm. a: /api/ayarlar yanıtı
  function ayar(a) {
    const d = a.okul, kutu = document.createElement("section");
    kutu.className = "kart suslu ayar-kutu";
    kutu.id = "okulAyar";
    const kilit = d.kilitli ? "disabled" : "";
    kutu.innerHTML = `
      <h3>Okul ve ortak bilgisayar</h3>
      ${d.kilitli ? `<p class="okul-not">Bu ayarları bilgisayarın yöneticisi belirledi; buradan değiştirilemez.</p>` : ""}
      <label class="ayar-satir"><input type="checkbox" id="okulKipi" ${d.acik ? "checked" : ""} ${kilit}>
        <span><b>Okul kipi</b>: internet, yapay zekâ ve sürüm denetimi bütünüyle kapanır; kaba ve müstehcen sözlük maddeleri gizlenir</span></label>
      <label class="ayar-satir"><input type="checkbox" id="okulOrtak" ${d.ortak ? "checked" : ""} ${kilit}>
        <span><b>Ortak bilgisayar</b>: Defterim, notlar ve geçmiş diske yazılmaz, Bengü kapanınca silinir</span></label>
      <p class="yontem-notu">Okul kipi bilimsel terimleri (anatomi, tıp) ve edebî metinlerin kendisini süzmez; süzgeç kelime listesine dayanır, gözden kaçan madde olabilir.
        Ortak bilgisayar seçeneği daha önce kaydedilmiş Defterim'i silmez; seçenek kapatılınca o yine görünür.</p>`;
    const kutular = B.icerik.querySelectorAll(".ayar-kutu");
    kutular[kutular.length - 1].before(kutu);
    kutu.addEventListener("change", e => {
      if (e.target.id === "okulKipi") kaydet({ okul_kipi: e.target.checked }).catch(B.hata);
      if (e.target.id === "okulOrtak") kaydet({ ortak_bilgisayar: e.target.checked }).catch(B.hata);
    });
  }

  function anaSayfa() {
    const bekleyen = window.BenguEk.bekleyenKart();
    B.icerik.querySelector(".izgara").insertAdjacentHTML("afterend", `
      <h2 class="bolum-baslik">Ders ve Araştırma</h2>
      <nav class="bugun-seridi">
        <a class="kart" href="#/ders"><b>Ders araçları</b><span>Bir metinden sözlükçe ve çalışma kâğıdı hazırlayın, Word olarak alın</span></a>
        <a class="kart" href="#/derlem"><b>Derlem taraması</b><span>Kelimenin metinlerdeki bütün geçişleri, yüzyıllara ve yazarlara göre sıklığı</span></a>
        <a class="kart" href="#/defterim"><b>Defterim</b><span>${bekleyen ? `${B.sayi(bekleyen)} kart bugün tekrar bekliyor` : "Kelime listeniz, notlarınız ve çalışma kartlarınız"}</span></a>
      </nav>`);
  }

  window.BenguOkul = { acik, ayar };
  window.BenguEk.ekle({ baslat(yardimcilar) { B = yardimcilar; }, anaSayfa });
})();
