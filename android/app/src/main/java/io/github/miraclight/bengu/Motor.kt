package io.github.miraclight.bengu

import android.app.ActivityManager
import android.content.Context
import android.os.Handler
import android.os.Looper
import android.util.Log
import com.chaquo.python.PyException
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import org.json.JSONObject
import java.io.File
import kotlin.concurrent.thread

/** Sözlük motorunun durumu: kuruluyor (yüzde), hazır (adres) ya da hata. */
sealed interface Durum {
    data class Kuruluyor(val yuzde: Int) : Durum
    data class Hazir(val adres: String, val anahtar: String) : Durum
    data class Hata(val metin: String, val gerekenMb: String? = null) : Durum
}

/**
 * Sözlüğün Python çekirdeğini (bengu_android.py) uygulama sürecinde bir kez başlatır; ekran döndürülse ya da kapatılıp
 * açılsa da süreç yaşadıkça aynı sunucu kullanılır.
 */
object Motor {
    private val ana = Handler(Looper.getMainLooper())
    private var dinleyici: ((Durum) -> Unit)? = null
    private var calisiyor = false

    var durum: Durum = Durum.Kuruluyor(-1)
        private set

    /** Yalnız ana iş parçacığından çağrılır. Dinleyici hemen şimdiki durumu, sonra her değişikliği alır. */
    fun dinle(baglam: Context, d: (Durum) -> Unit) {
        dinleyici = d
        d(durum)
        if (!calisiyor && durum !is Durum.Hazir) baslat(baglam.applicationContext)
    }

    fun birak(d: (Durum) -> Unit) {
        if (dinleyici === d) dinleyici = null
    }

    private fun bildir(yeni: Durum) = ana.post {
        durum = yeni
        dinleyici?.invoke(yeni)
    }

    /** Python'un çağırdığı ilerleme bildirimi. */
    class Ilerleme {
        private var son = -1

        fun ilerle(yuzde: Int) {
            if (yuzde != son) bildir(Durum.Kuruluyor(yuzde))
            son = yuzde
        }
    }

    private fun baslat(baglam: Context) {
        calisiyor = true
        durum = Durum.Kuruluyor(-1)
        thread(name = "bengu-motor") {
            try {
                if (!Python.isStarted()) Python.start(AndroidPlatform(baglam))
                val modul = Python.getInstance().getModule("bengu_android")
                // Açılan sözlük yedeklenmeyen klasörde (400 MB), Defterim ve ayarlar yedeklenen klasörde durur
                val kok = File(baglam.noBackupFilesDir, "bengu")
                val yanit = JSONObject(modul.callAttr("baslat", Paket(baglam), kok.path, baglam.filesDir.path, Ilerleme(), bellekYeter(baglam)).toString())
                bildir(Durum.Hazir(yanit.getString("adres"), yanit.getString("anahtar")))
                // Ana ekran aracının önümüzdeki günleri: uygulama açılmasa da kelime her gün değişsin
                File(baglam.filesDir, GununKelimesi.DOSYA).writeText(modul.callAttr("gunun_kelimeleri").toString())
                GununKelimesi.yenile(baglam)
            } catch (e: Throwable) {
                Log.e("bengu", "Motor başlatılamadı", e)
                if (durum !is Durum.Hazir) bildir(hata(e))
            } finally {
                ana.post { calisiyor = false }
            }
        }
    }

    private fun hata(e: Throwable): Durum.Hata {
        val metin = e.message.orEmpty()
        return if (e is PyException && metin.startsWith("YerYok")) Durum.Hata(metin, metin.substringAfter(": ").trim())
        else Durum.Hata(metin.take(300))
    }

    /** Anlam modeli ~250 MB bellek ister; 3 GB'ın altındaki telefonlarda Rehber kural tabanlı çalışır. */
    private fun bellekYeter(baglam: Context): Boolean {
        val y = baglam.getSystemService(ActivityManager::class.java)
        val b = ActivityManager.MemoryInfo().also(y::getMemoryInfo)
        return !y.isLowRamDevice && b.totalMem > 2_600_000_000L
    }
}
