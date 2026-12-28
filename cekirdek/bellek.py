"""Bengü — edebî metin derleminin bellek dizini.

140 bin satırlık derlemin "hangi satırda hangi kelimeler geçiyor, satır kimin, hangi yüzyıldan" bilgisi bir kez (yaklaşık
1 sn) okunur ve tamsayı dizilerinde tutulur (~10 MB). Kelimenin yüzyıllardaki yolculuğu, birlikte anılan kelimeler, şairlerin
söz varlığı ve derlem taraması bunu kullanır; her biri için ayrı tablo kurmaya gerek kalmaz.
"""
import re
import threading
from array import array

from .normal import normal

_kilit = threading.Lock()
_bellek = {}
_ROMA = {"I": 1, "V": 5, "X": 10}

# Anlam taşımayan ya da her metinde geçen kelimeler: kelime haritasında ve söz varlığında gösterilmez
DURAK = set("""
    ve ile de da ki bu şu o bir ne kim ben sen biz siz onlar her hep hiç çok az en pek daha gibi kadar için ey ya yâ eğer ger
    çün çünkü ol olmak etmek eylemek kılmak imek değil yok var ise mi mı mu mü ama fakat lakin veya yahut nice kaç şimdi sonra
    evvel önce böyle öyle şöyle artık bile dahi hem ancak yalnız bana sana ona beni seni onu benim senin onun bizim sizin bize size
    kendi kendü şol işbu bunca ha hey a e i ü u be bre be- vü vu kin gel gelmek gitmek demek dimek almak vermek virmek idi imiş
    olan olur oldu olsa olup oldum et etti eder eyle eyler kıl kıldı kılar diye dedi der di dir ise iken ide idem nasıl niçin neden
    üzere üzre göre karşı dek değin beri doğru iki üç dört beş on yüz bin tek birisi biri bazı bütün hangi nere nerede hani işte
    ta tâ na nâ az aman yar- ler lar den dan bunu buna bunun şunu ondan andan anda ana anı anun anın bunda burda orda sanki yine gene
    gerek olmaz olsun olmuş olmayan içinde içre üstüne üstünde altında ilk son san bi is ın an in al men min kil nem
""".split())


def yuzyil(yasam):
    """Yaşam bilgisinden ("1480? – 1556", "XVI. yy", "? – 1582") eserlerin verildiği yüzyıl; bilinmiyorsa None.

    Doğum ve ölüm biliniyorsa ikisinin ortasından biraz sonrası, yalnız ölüm biliniyorsa 20 yıl öncesi, yalnız doğum
    biliniyorsa 35 yıl sonrası alınır. İki yüzyıl verilmişse (XVI–XVII) sonraki."""
    s = yasam or ""
    m = re.findall(r"(\d{1,2})\. ?yüzyıl", s)
    if m:
        return int(m[-1])
    parca = re.split(r"\s[–-]\s", s)
    yillar = [re.search(r"(?<!\d)(\d{3,4})(?!\d)", p) for p in parca]
    d = int(yillar[0].group(1)) if yillar and yillar[0] else None
    o = int(yillar[1].group(1)) if len(yillar) > 1 and yillar[1] else None
    if len(yillar) == 1 and d and "–" not in s:
        o = None
    if d or o:
        yil = d + round((o - d) * 0.6) if d and o else o - 20 if o else d + 35
        return (yil - 1) // 100 + 1
    r = re.findall(r"\b([XVI]+)(?=\.|\b)", s)
    if r and "yy" in s:
        n, onceki = 0, 0
        for c in reversed(r[-1]):
            v = _ROMA[c]
            n += -v if v < onceki else v
            onceki = max(onceki, v)
        return n
    return None


def metin_adi(sayfa, eser=""):
    """Metnin okura gösterilecek adı: sayfa yolunun sonu; yalnız dize numarasıysa ("Leylâ ve Mecnûn/2901-3000") eser adıyla."""
    parca = (sayfa or eser or "").split("/")
    if len(parca) > 1 and not re.search(r"[^\W\d_]{2,}", parca[-1]):
        return f"{parca[-2]}, {parca[-1]}"
    return parca[-1]


class Derlem:
    def __init__(self, db):
        self.metin_yazar, self.metin_gelenek = {}, {}
        self.yazar = {r[0]: {"id": r[0], "ad": r[1], "yasam": r[2], "gelenek": r[3], "yy": yuzyil(r[2])} for r in db.execute(
            "SELECT id, COALESCE(gorunen, ad), yasam, gelenek FROM yazar")}
        for mid, yid, gel, donem in db.execute("SELECT id, yazar_id, gelenek, donem FROM metin"):
            self.metin_yazar[mid], self.metin_gelenek[mid] = yid, gel
            if donem == "islam-oncesi" and yid in self.yazar:
                self.yazar[yid]["yy"] = 8  # Orhun yazıtları (732-735)
        ust = db.execute("SELECT max(id) FROM satir").fetchone()[0] or 0
        self.satir_metin = array("I", bytes(4 * (ust + 1)))
        self.satir_es = array("I", bytes(4 * (ust + 1)))  # beytin öteki dizesi (yoksa 0)
        onceki, yer = None, 0
        for sid, mid, kita in db.execute("SELECT id, metin_id, kita FROM satir ORDER BY id"):
            self.satir_metin[sid] = mid
            yer = yer + 1 if (mid, kita) == onceki else 0
            onceki = (mid, kita)
            if yer % 2 and kita:  # kıtanın 1-2., 3-4. … dizeleri birbirinin eşidir
                self.satir_es[sid], self.satir_es[sid - 1] = sid - 1, sid
        # Satırların kelimeleri art arda: satır s'nin kelimeleri jeton[bas[s]:bas[s+1]]
        self.no, self.kelime, self.siklik = {}, [], array("I")
        self.bas, self.jeton = array("I", bytes(4 * (ust + 2))), array("I")
        satir = 0
        for norm, sid in db.execute("SELECT norm, satir_id FROM satir_dizin ORDER BY satir_id"):
            while satir < sid:
                satir += 1
                self.bas[satir] = len(self.jeton)
            k = self.no.get(norm)
            if k is None:
                k = self.no[norm] = len(self.kelime)
                self.kelime.append(norm)
                self.siklik.append(0)
            self.siklik[k] += 1
            self.jeton.append(k)
        while satir < ust + 1:
            satir += 1
            self.bas[satir] = len(self.jeton)
        self.satir_sayisi = ust
        self._cekimleri_birlestir(db)
        self.durak = {self.no[d] for d in DURAK if d in self.no}
        # Eş yazılış karışması: "gül" hem çiçek hem gülmek fiilinin emri, "dağlar" hem çoğul hem dağlamak sayılır. Kökü ayrı bir
        # kelime olan ve ondan belirgin biçimde sık olmayan mastarların sayımı güvenilmez; keşif sayfalarında kullanılmaz.
        self.belirsiz = set()
        for k, n in enumerate(self.kelime):
            if n.endswith(("mak", "mek")):
                govde = n[:-3]
                kok = max((self.siklik[self.no[x]] for x in {govde, govde[:-2] if govde.endswith(("la", "le")) else govde} if x in self.no), default=0)
                if kok >= 0.45 * self.siklik[k]:
                    self.belirsiz.add(k)
        self._yazar_say = None

    def _cekimleri_birlestir(self, db):
        """Vikisözlük'te çekimli biçimler de ayrı maddedir ("dökerim: dökmek fiilinin … çekimi"). Başka anlamı olmayanlar mastarın
        sayımına katılır; hangi mastardan geldiği belirsizse (kapar: kapmak, kapamak) yalnız işaretlenir."""
        kok, self.cekim_madde, self.bicim = {}, set(), {}
        for norm, metin in db.execute("""SELECT k.norm, a.metin FROM anlam a JOIN kayit k ON k.id=a.kayit_id
                                         WHERE a.metin LIKE '%n_n %çekimi%' OR a.metin LIKE '% zamirinin % hâli%'"""):
            m = _CEKIM_TANIMI.match(metin)
            if not m:
                if re.search(r"(?:zamir|sözcüğ|kelimes|ad|isim|ism)[iıuü]n[iıuü]n ", metin):
                    self.cekim_madde.add(norm)
            elif norm in self.no and not norm.endswith(("mak", "mek")):
                kok.setdefault(norm, set()).add(normal(m.group(1)))
        yeni = list(range(len(self.kelime)))
        for norm, mastarlar in kok.items():
            if db.execute("""SELECT 1 FROM kayit k JOIN anlam a ON a.kayit_id=k.id WHERE k.norm=? AND k.tur!='özel ad'
                             AND a.metin NOT LIKE '%n_n %çekimi%' LIMIT 1""", (norm,)).fetchone():
                continue
            self.cekim_madde.add(norm)
            if len(mastarlar) == 1:
                mastar = next(iter(mastarlar))
                if mastar not in self.no:
                    self.no[mastar] = len(self.kelime)
                    self.kelime.append(mastar)
                    self.siklik.append(0)
                k, m = self.no[norm], self.no[mastar]
                yeni[k] = m
                self.siklik[m] += self.siklik[k]
                self.siklik[k] = 0
                self.bicim.setdefault(mastar, []).append(norm)
        self.jeton = array("I", [yeni[k] for k in self.jeton])

    def satirlar(self, db, norm):
        """Kelimenin (çekimli biçimleriyle) geçtiği satır kimlikleri, tekrarsız ve sıralı."""
        b = [norm, *self.bicim.get(norm, ())]
        return [r[0] for r in db.execute(
            f"SELECT DISTINCT satir_id FROM satir_dizin WHERE norm IN ({','.join('?' * len(b))}) ORDER BY satir_id", b)]

    def satir_kelimeleri(self, sid):
        return self.jeton[self.bas[sid]:self.bas[sid + 1]] if 0 < sid <= self.satir_sayisi else ()

    def satir_yazar(self, sid):
        return self.metin_yazar.get(self.satir_metin[sid])

    def yazar_sayimlari(self):
        """{yazar_id: {kelime no: kaç kez}}; ilk çağrıda kurulur."""
        with _kilit:
            if self._yazar_say is None:
                out = {}
                for sid in range(1, self.satir_sayisi + 1):
                    d = out.setdefault(self.satir_yazar(sid), {})
                    for k in self.jeton[self.bas[sid]:self.bas[sid + 1]]:
                        d[k] = d.get(k, 0) + 1
                self._yazar_say = out
            return self._yazar_say

    def yuzyil_toplam(self):
        """{yüzyıl: o yüzyıldan derlenen toplam kelime sayısı}"""
        out = {}
        for yid, d in self.yazar_sayimlari().items():
            yy = (self.yazar.get(yid) or {}).get("yy")
            if yy:
                out[yy] = out.get(yy, 0) + sum(d.values())
        return out


_CEKIM_TANIMI = re.compile(r"\W*(\S+(?: \S+)?) (?:fiilinin|eyleminin) .*çekimi")
_FIIL_EKI = re.compile(r"(.{2,}?)(?:m[ae]z|y?[ae]r[ae]k|y?[ıiuü]p|y?[ıiuü]nc[ae])$")
_HAL_EKI = re.compile(r"(.{2,}?)(?:l[ae]r)?(?:[dt][ae]n?)$")


def derlem(db):
    a = db.execute("PRAGMA database_list").fetchone()[2] or id(db)
    with _kilit:
        if a not in _bellek:
            _bellek[a] = Derlem(db)
        return _bellek[a]


def cekimli(db, norm):
    """Kelime başka bir maddenin çekimli biçimi mi (aşkına, gözün, bağda, solmaz)? Mastarlar çekimli sayılmaz."""
    if norm.endswith(("mak", "mek")):
        return False
    if any(normal(r[0]) != norm for r in db.execute("SELECT DISTINCT lemma FROM cekim WHERE norm=?", (norm,))):
        return True
    # Sözlükte ayrı madde olsa da derlemdeki kullanımı büyük olasılıkla ekli biçimdir: kökü çok daha sıktır
    d = derlem(db)
    if norm in d.cekim_madde:
        return True
    sik = lambda n: d.siklik[d.no[n]] if n in d.no else 0  # noqa: E731
    f = _FIIL_EKI.match(norm)
    if f and any(sik(f.group(1) + m) >= sik(norm) for m in ("mak", "mek")):
        return True
    m = _HAL_EKI.match(norm)
    return bool(m) and sik(m.group(1)) >= 4 * sik(norm)
