"""Bengü Android — sınama derlemesini takılı telefonda / sanal telefonda baştan sona dener (adb gerekir).

Kullanım:  python android/testler/sanal_telefon.py <app-debug.apk> [çıktı klasörü]
Ekran görüntüleri ve rapor.txt çıktı klasörüne yazılır. Sayfa, WebView'in hata ayıklama kapısından (CDP) okunur.
"""
import json
import re
import shlex
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import websocket  # pip install websocket-client

sys.stdout.reconfigure(encoding="utf-8")
PAKET, SINIF = "io.github.miraclight.bengu.deneme", "io.github.miraclight.bengu.AnaEtkinlik"
APK, CIKTI = sys.argv[1], Path(sys.argv[2] if len(sys.argv) > 2 else "deneme")
CIKTI.mkdir(parents=True, exist_ok=True)
rapor, basarisiz = [], []


def yaz(s):
    print(s, flush=True)
    rapor.append(s)


def adb(*a, sure=120, denetle=False):
    r = subprocess.run(["adb", *a], capture_output=True, timeout=sure)
    if denetle and r.returncode:
        raise SystemExit(f"adb {a}: {r.stderr.decode(errors='replace')}")
    return r.stdout.decode("utf-8", "replace")


def ekran(ad, bekle=1.5):
    time.sleep(bekle)
    (CIKTI / f"{ad}.png").write_bytes(subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True, timeout=60).stdout)


def dene(ad, f):
    t = time.time()
    try:
        r = f()
    except Exception as e:
        r, ad = False, f"{ad}: {e!r}"
    yaz(f"{'✓' if r else '✗'} {ad} ({time.time() - t:.1f} sn)")
    if not r:
        basarisiz.append(ad)
        ekran(f"hata-{len(basarisiz)}", 0)
    return r


def js(ifade):
    pid = adb("shell", "pidof", PAKET).split()[0]
    adb("forward", "tcp:9333", f"localabstract:webview_devtools_remote_{pid}")
    with urllib.request.urlopen("http://127.0.0.1:9333/json", timeout=15) as r:
        sayfa = next(x for x in json.load(r) if x["type"] == "page")
    ws = websocket.create_connection(sayfa["webSocketDebuggerUrl"], timeout=60, suppress_origin=True)
    try:
        ws.send(json.dumps({"id": 1, "method": "Runtime.evaluate", "params": {"expression": ifade, "awaitPromise": True, "returnByValue": True, "userGesture": True}}))
        while (y := json.loads(ws.recv())).get("id") != 1:
            pass
    finally:
        ws.close()
    if "exceptionDetails" in y["result"]:
        raise RuntimeError(y["result"]["exceptionDetails"].get("exception", {}).get("description"))
    return y["result"]["result"].get("value")


def bekle(ifade, sure=60):
    son, hata = time.time() + sure, None
    while time.time() < son:
        try:
            if js(ifade):
                return True
        except Exception as e:
            hata = e
        time.sleep(1)
    if hata:
        print("   son hata:", hata)
    return False


def baslat(*a):
    adb("shell", "am start -W -n " + shlex.join([f"{PAKET}/{SINIF}", *a]))


def git(h):
    js(f"location.hash = {json.dumps(h)}")


yol = "decodeURIComponent(location.hash)"
yaz("Telefon: " + adb("shell", "getprop", "ro.build.version.release").strip() + " / API " + adb("shell", "getprop", "ro.build.version.sdk").strip()
    + ", WebView " + (re.search(r"Current WebView package.*", adb("shell", "dumpsys", "webviewupdate")) or [""])[0])
adb("uninstall", PAKET)
adb("install", "-g", APK, sure=600, denetle=True)
adb("logcat", "-c")

baslat("-a", "android.intent.action.MAIN", "-c", "android.intent.category.LAUNCHER")
ekran("01-kurulum", 3)
if not dene("ilk açılış: sözlük kuruldu, ana sayfa geldi", lambda: bekle("!!document.querySelector('.gunun-kelimesi')", 240)):
    # Açılmadıysa gerisi denenmez; nedeni günlükten okunur
    pid = adb("shell", "pidof", PAKET).strip()
    gunluk = adb("logcat", "-d")
    (CIKTI / "logcat.txt").write_text(gunluk, encoding="utf-8")
    yaz("Süreç: " + (pid or "kapanmış"))
    yaz("\n".join([s for s in gunluk.splitlines() if (pid and f" {pid} " in s) or "AndroidRuntime" in s][-250:]))
    yaz(adb("shell", "cat /proc/net/unix | grep devtools; dumpsys activity activities | grep -i ResumedActivity"))
    yaz(adb("shell", "run-as", PAKET, "ls", "-laR", "no_backup/bengu", "files/Bengu")[:3000])
    (CIKTI / "rapor.txt").write_text("\n".join(rapor), encoding="utf-8")
    sys.exit(1)
ekran("02-ana")
adb("shell", "am", "force-stop", PAKET)
baslat("-a", "android.intent.action.MAIN", "-c", "android.intent.category.LAUNCHER")
dene("ikinci açılış", lambda: bekle("!!document.querySelector('.gunun-kelimesi')", 90))

baslat("-a", "io.github.miraclight.bengu.GIT.OZTEST")
son = time.time() + 400
while time.time() < son and "SONUÇ" not in (oz := adb("shell", "run-as", PAKET, "cat", "files/Bengu/oztest.txt")):
    time.sleep(5)
yaz(oz)
dene("öz test", lambda: "BAŞARILI" in oz)

baslat("-a", "android.intent.action.PROCESS_TEXT", "-t", "text/plain", "--es", "android.intent.extra.PROCESS_TEXT", "gönül")
dene("başka uygulamada seçilen kelime aranıyor", lambda: bekle(f"{yol} === '#/ara/gönül' && !!document.querySelector('.sonuc')"))
ekran("03-arama")
baslat("-a", "android.intent.action.SEND", "-t", "text/plain", "--es", "android.intent.extra.TEXT", "Beni candan usandırdı cefâdan yâr usanmaz mı")
dene("paylaşılan dize Rehber'de çözümleniyor", lambda: bekle(f"{yol}.startsWith('#/rehber/çözümle: Beni candan') && !!document.querySelector('.rehber-bolum')"))
ekran("04-cozumleme")
baslat("-a", "io.github.miraclight.bengu.GIT", "--es", "sayfa", "#/beyit")
dene("kısayol Beyit sayfasını açıyor", lambda: bekle(f"{yol} === '#/beyit' && document.querySelector('#icerik').innerText.length > 200"))
ekran("05-beyit")

git("#/madde/gönül")
dene("madde sayfası ve Paylaş düğmesi", lambda: bekle("!!document.querySelector('#anPaylas')"))
ekran("06-madde")
js("document.querySelector('#anMenuTus').click()")
ekran("07-tumu")
adb("shell", "input", "keyevent", "BACK")
dene("geri tuşu önce menüyü kapatıyor", lambda: bekle(f"!document.querySelector('.an-kagit.acik') && {yol} === '#/madde/gönül'", 10))
adb("shell", "input", "keyevent", "BACK")
dene("geri tuşu önceki sayfaya dönüyor", lambda: bekle(f"{yol} === '#/beyit'", 10))

js("(() => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob(['a;b'], { type: 'text/csv' })); a.download = 'bengu-deneme.csv'; document.body.append(a); a.click(); a.remove(); })()")
dene("dosya İndirilenler'e kaydediliyor", lambda: bekle("!!document.querySelector('.an-dosya')", 15) and "bengu-deneme" in adb("shell", "ls", "/sdcard/Download/Bengü"))
ekran("08-dosya", 0.5)
js("navigator.clipboard.writeText('gönül')")
dene("pano", lambda: js("navigator.clipboard.readText()") == "gönül")
js("BenguTelefon.paylas('gönül')")
ekran("09-paylas", 3)
adb("shell", "input", "keyevent", "BACK")
time.sleep(1)
git("#/madde/aşk")
bekle("!!document.querySelector('#anPaylas')")
js("window.print()")
ekran("10-yazdir", 8)
dene("yazdırma ekranı açılıyor", lambda: "print" in adb("shell", "dumpsys activity activities | grep -i ResumedActivity").lower())
for _ in range(10):  # yazdırma ekranı yavaş kapanır
    adb("shell", "input", "keyevent", "BACK")
    time.sleep(2)
    if PAKET in adb("shell", "dumpsys activity activities | grep -i ResumedActivity"):
        break
time.sleep(2)

baslat("-a", "io.github.miraclight.bengu.GIT", "--es", "sayfa", "ara")
dene("Ara kısayolu klavyeyi açıyor", lambda: any("mInputShown=true" in adb("shell", "dumpsys", "input_method") or time.sleep(1) for _ in range(8)))
adb("shell", "input", "text", "muhabet")
dene("yazarken öneriler, klavye açık", lambda: bekle("document.querySelector('#oneriKutu').innerText.includes('muhabbet')", 15))
ekran("11-klavye")
adb("shell", "input", "keyevent", "BACK")
time.sleep(1)

git("#/rehber/" + "sabırla ilgili atasözleri")
dene("Rehber anlam modeliyle yanıtlıyor", lambda: bekle("!!document.querySelector('.rehber-bolum') && document.querySelector('#rehberDurum').innerText.includes('açık')", 60))
ekran("12-rehber")
adb("shell", "cmd", "uimode", "night", "yes")
dene("gece görünümü sistemle değişiyor, sayfa korunuyor", lambda: bekle(f"document.documentElement.classList.contains('gece') && {yol}.startsWith('#/rehber/sabır') && !!document.querySelector('.rehber-bolum')", 60))
dene("görünüm değişince arama kutusu kendiliğinden açılmıyor", lambda: time.sleep(2) or js("document.activeElement.tagName !== 'INPUT'"))
ekran("13-gece")
baslat("-a", "io.github.miraclight.bengu.GIT.ARAC")
ekran("14-arac", 3)
adb("shell", "input", "keyevent", "BACK")
adb("shell", "cmd", "uimode", "night", "no")
time.sleep(4)

adb("shell", "svc", "wifi", "disable")
adb("shell", "svc", "data", "disable")
time.sleep(4)
git("#/ceviri/tr-ota/savaş")
dene("internet kapalıyken çalışıyor", lambda: bekle("document.querySelector('#icerik').innerText.includes('harp')", 30))
ekran("15-internetsiz")
adb("shell", "settings", "put", "system", "accelerometer_rotation", "0")
adb("shell", "settings", "put", "system", "user_rotation", "1")
ekran("16-yatay", 4)
js("scrollTo(0, 0)")
dene("ekran dönünce sayfa korunuyor", lambda: bekle(f"{yol} === '#/ceviri/tr-ota/savaş' && innerWidth > innerHeight", 10))
adb("shell", "settings", "put", "system", "user_rotation", "0")
time.sleep(2)

js("document.querySelector('.logo').click()")
time.sleep(1)
for _ in range(25):
    adb("shell", "input", "keyevent", "BACK")
    time.sleep(0.3)
    if PAKET not in adb("shell", "dumpsys activity activities | grep -i ResumedActivity"):
        break
dene("ana sayfadan geri tuşu uygulamadan çıkıyor", lambda: PAKET not in adb("shell", "dumpsys activity activities | grep -i ResumedActivity") and adb("shell", "pidof", PAKET).strip())
baslat("-a", "android.intent.action.MAIN", "-c", "android.intent.category.LAUNCHER")
dene("geri gelince hemen açık", lambda: bekle("!!document.querySelector('#icerik').innerText", 5))

b = re.search(r"TOTAL PSS:\s+(\d+)", adb("shell", "dumpsys", "meminfo", PAKET))
yaz(f"Bellek (PSS): {int(b[1]) // 1024} MB" if b else "Bellek okunamadı")
yaz("Yer: " + adb("shell", "run-as", PAKET, "du", "-sh", "no_backup", "files").replace("\n", " "))
gunluk = adb("logcat", "-d")
(CIKTI / "logcat.txt").write_text(gunluk, encoding="utf-8")
cokme = [s for s in gunluk.splitlines() if PAKET in s and ("FATAL" in s or "ANR in" in s or "am_crash" in s)] + re.findall(r"E AndroidRuntime.*", gunluk)[:10]
dene(f"çökme yok {cokme[:3] or ''}", lambda: not cokme)
hata = [s for s in gunluk.splitlines() if "bengu:" in s and ("Traceback" in s or "hatası" in s)]
dene(f"günlükte hata yok {hata[:3] or ''}", lambda: not hata)
yaz(f"SONUÇ: {'BAŞARILI' if not basarisiz else str(len(basarisiz)) + ' deneme başarısız'}")
(CIKTI / "rapor.txt").write_text("\n".join(rapor), encoding="utf-8")
sys.exit(bool(basarisiz))
