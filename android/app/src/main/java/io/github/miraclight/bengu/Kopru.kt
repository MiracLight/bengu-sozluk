package io.github.miraclight.bengu

import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.ClipboardManager
import android.content.ContentValues
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.print.PrintAttributes
import android.print.PrintManager
import android.provider.MediaStore
import android.speech.RecognizerIntent
import android.speech.tts.TextToSpeech
import android.util.Base64
import android.webkit.JavascriptInterface
import android.widget.Toast
import androidx.core.content.FileProvider
import org.json.JSONObject
import java.io.File
import java.util.Locale

/**
 * Arayüzün (ui/android.js) `window.BenguTelefon` adıyla çağırdığı telefon işlevleri. WebView yalnız Bengü'nün kendi
 * sayfasını açar (dış bağlantılar tarayıcıya gider), dolayısıyla bu işlevlere başka site ulaşamaz.
 */
class Kopru(private val e: AnaEtkinlik) {
    private var sesHazir = false
    private lateinit var ses: TextToSpeech

    init {
        ses = TextToSpeech(e.applicationContext) { sonuc ->
            sesHazir = sonuc == TextToSpeech.SUCCESS && runCatching { ses.setLanguage(TURKCE) >= TextToSpeech.LANG_AVAILABLE }.getOrDefault(false)
            if (sesHazir) ses.setSpeechRate(0.85f)
        }
    }

    fun kapat() = ses.shutdown()

    @JavascriptInterface fun tema(gece: Boolean) = e.runOnUiThread { e.cubukRengi(gece) }

    @JavascriptInterface fun klavye(ac: Boolean) = e.runOnUiThread { e.klavye(ac) }

    // ---------- Seslendirme ve sesli arama ----------
    @JavascriptInterface fun sesVar() = sesHazir
    @JavascriptInterface fun seslendir(metin: String) { ses.speak(metin, TextToSpeech.QUEUE_FLUSH, null, "bengu") }
    @JavascriptInterface fun sus() { ses.stop() }

    @JavascriptInterface fun sesliAramaVar() = sesIstegi().resolveActivity(e.packageManager) != null
    @JavascriptInterface fun sesliArama() = e.runOnUiThread { ac { e.sesliArama.launch(sesIstegi()) } }

    private fun sesIstegi() = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
        .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
        .putExtra(RecognizerIntent.EXTRA_LANGUAGE, "tr-TR")
        .putExtra(RecognizerIntent.EXTRA_PROMPT, e.getString(R.string.ses_istemi))

    // ---------- Pano ----------
    private val pano get() = e.getSystemService(ClipboardManager::class.java)

    @JavascriptInterface fun kopyala(metin: String) = kopyala(metin, "")
    @JavascriptInterface fun kopyala(metin: String, html: String) =
        pano.setPrimaryClip(if (html.isEmpty()) ClipData.newPlainText("Bengü", metin) else ClipData.newHtmlText("Bengü", metin, html))

    @JavascriptInterface fun resimKopyala(veri: String) = pano.setPrimaryClip(ClipData.newUri(e.contentResolver, "Bengü", resim(veri)))
    @JavascriptInterface fun panoOku() = pano.primaryClip?.takeIf { it.itemCount > 0 }?.getItemAt(0)?.coerceToText(e)?.toString().orEmpty()

    // ---------- Paylaşma ----------
    @JavascriptInterface fun paylas(metin: String) = gonder(Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, metin))
    @JavascriptInterface fun resimPaylas(veri: String) = dosyaPaylas(resim(veri).toString(), "image/png")
    @JavascriptInterface fun dosyaPaylas(adres: String, tur: String) {
        val u = Uri.parse(adres)
        gonder(Intent(Intent.ACTION_SEND).setType(tur).putExtra(Intent.EXTRA_STREAM, u).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            .apply { clipData = ClipData.newRawUri("Bengü", u) })
    }

    private fun gonder(i: Intent) = e.runOnUiThread { ac { e.startActivity(Intent.createChooser(i, null)) } }

    private fun resim(veri: String): Uri {
        val d = File(e.cacheDir, "paylas").apply { mkdirs() }
        d.listFiles()?.forEach { if (System.currentTimeMillis() - it.lastModified() > 3_600_000) it.delete() }
        val f = File(d, "bengu-${System.currentTimeMillis()}.png").apply { writeBytes(Base64.decode(veri, Base64.DEFAULT)) }
        return FileProvider.getUriForFile(e, "${e.packageName}.dosya", f)
    }

    // ---------- Dosya kaydetme ----------
    /** Dosyayı İndirilenler'e yazar; Android 9 ve öncesinde kullanıcı yeri seçer. */
    @JavascriptInterface fun kaydet(ad: String, tur: String, veri: String) {
        val bayt = Base64.decode(veri, Base64.DEFAULT)
        val guvenli = ad.replace(Regex("[\\\\/:*?\"<>|\\p{Cntrl}]"), "-").take(100)
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q) return e.runOnUiThread { ac { e.yereKaydet(guvenli, tur, bayt) } }
        val u = runCatching {
            val c = e.contentResolver
            val deger = ContentValues().apply {
                put(MediaStore.Downloads.DISPLAY_NAME, guvenli)
                put(MediaStore.Downloads.MIME_TYPE, tur)
                put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/Bengü")
            }
            c.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, deger)!!.also { u -> c.openOutputStream(u)!!.use { it.write(bayt) } }
        }.getOrNull()
        kaydedildi(guvenli, u, tur)
    }

    fun kaydedildi(ad: String, u: Uri?, tur: String) = e.runOnUiThread {
        if (u == null) Toast.makeText(e, R.string.kaydedilemedi, Toast.LENGTH_LONG).show()
        else e.js("BenguAndroid.kaydedildi(${JSONObject.quote(ad)}, ${JSONObject.quote(u.toString())}, ${JSONObject.quote(tur)})")
    }

    @JavascriptInterface fun dosyaAc(adres: String, tur: String) = e.runOnUiThread {
        ac { e.startActivity(Intent(Intent.ACTION_VIEW).setDataAndType(Uri.parse(adres), tur).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)) }
    }

    // ---------- Yazdırma ----------
    @JavascriptInterface fun yazdir(baslik: String) = e.runOnUiThread {
        val ad = baslik.ifBlank { "Bengü" }
        val ozellik = PrintAttributes.Builder().setMediaSize(PrintAttributes.MediaSize.ISO_A4).build()
        ac { e.getSystemService(PrintManager::class.java).print(ad, e.web!!.createPrintDocumentAdapter(ad), ozellik) }
    }

    private fun ac(is_: () -> Unit) = try {
        is_()
    } catch (_: ActivityNotFoundException) {
        Toast.makeText(e, R.string.uygulama_yok, Toast.LENGTH_LONG).show()
    }

    private companion object {
        val TURKCE: Locale = Locale.forLanguageTag("tr-TR")
    }
}
