package io.github.miraclight.bengu

import android.annotation.SuppressLint
import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.speech.RecognizerIntent
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.webkit.CookieManager
import android.webkit.RenderProcessGoneDetail
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.addCallback
import androidx.activity.result.contract.ActivityResultContracts.StartActivityForResult
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import org.json.JSONObject
import kotlin.concurrent.thread

/** Uygulamanın tek ekranı: sözlük hazırlanırken karşılama, sonra arayüzü gösteren WebView. */
class AnaEtkinlik : ComponentActivity() {
    private lateinit var kok: FrameLayout
    private lateinit var karsilama: LinearLayout
    private lateinit var kopru: Kopru
    private var hazir = false              // sayfa yüklendi, komut alabilir
    private var bekleyen: String? = null   // sayfa yüklenince çalışacak komut (paylaşılan metin, kısayol)
    private var sonSayfa = ""              // yeniden oluşturulunca açılacak yer (#/…)
    private var dosyaSecici: ValueCallback<Array<Uri>>? = null
    private var kaydedilecek: Triple<String, String, ByteArray>? = null
    var web: WebView? = null
        private set

    val sesliArama = registerForActivityResult(StartActivityForResult()) { s ->
        s.data?.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)?.firstOrNull()?.let { js("BenguAndroid.ara(${JSONObject.quote(it)})") }
    }
    private val dosyaSec = registerForActivityResult(StartActivityForResult()) { s ->
        dosyaSecici?.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(s.resultCode, s.data))
        dosyaSecici = null
    }
    private val yerSec = registerForActivityResult(StartActivityForResult()) { s ->
        val (ad, tur, bayt) = kaydedilecek ?: return@registerForActivityResult
        kaydedilecek = null
        val u = s.data?.data ?: return@registerForActivityResult
        kopru.kaydedildi(ad, u.takeIf { runCatching { contentResolver.openOutputStream(it)!!.use { c -> c.write(bayt) } }.isSuccess }, tur)
    }

    private val dinleyici: (Durum) -> Unit = ::durumGoster

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        WindowCompat.setDecorFitsSystemWindows(window, false)
        kopru = Kopru(this)
        kok = FrameLayout(this)
        karsilama = karsilamaKur()
        kok.addView(karsilama, FrameLayout.LayoutParams(MATCH_PARENT, MATCH_PARENT))
        setContentView(kok)
        // Durum çubuğu, gezinme çubuğu, kamera çentiği ve klavye arayüzün üstünü örtmesin
        ViewCompat.setOnApplyWindowInsetsListener(kok) { v, i ->
            val b = i.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout() or WindowInsetsCompat.Type.ime())
            v.setPadding(b.left, b.top, b.right, b.bottom)
            WindowInsetsCompat.CONSUMED
        }
        cubukRengi(resources.getColor(R.color.zemin, theme) != 0xFFF3E8CF.toInt())
        onBackPressedDispatcher.addCallback(this) { geri() }
        sonSayfa = savedInstanceState?.getString("sayfa").orEmpty()
        if (savedInstanceState == null) isle(intent)
        Motor.dinle(this, dinleyici)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        this.intent = intent
        isle(intent)
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        outState.putString("sayfa", web?.url?.substringAfter('#', "")?.let { if (it.isEmpty()) "" else "#$it" } ?: sonSayfa)
    }

    override fun onDestroy() {
        Motor.birak(dinleyici)
        kopru.kapat()
        web?.destroy()
        web = null
        super.onDestroy()
    }

    /** Kısayol, ana ekran aracı, paylaşılan ya da seçilen metin. */
    private fun isle(i: Intent) {
        val metin = when (i.action) {
            Intent.ACTION_PROCESS_TEXT -> i.getCharSequenceExtra(Intent.EXTRA_PROCESS_TEXT)
            Intent.ACTION_SEND -> i.getCharSequenceExtra(Intent.EXTRA_TEXT)
            else -> null
        }?.toString()
        val sayfa = i.getStringExtra("sayfa").takeIf { i.action == GIT }
        when {
            !metin.isNullOrBlank() -> js("BenguAndroid.ara(${JSONObject.quote(metin.take(2000))})")
            sayfa == "ara" -> js("BenguAndroid.odakla()")
            sayfa != null && sayfa.startsWith("#/") -> js("BenguAndroid.git(${JSONObject.quote(sayfa)})")
            BuildConfig.DEBUG && i.action == "$GIT.OZTEST" -> thread(name = "oztest") {
                com.chaquo.python.Python.getInstance().getModule("bengu_android").callAttr("oztest")
            }
            BuildConfig.DEBUG && i.action == "$GIT.ARAC" -> android.app.Dialog(this).run { // ana ekran aracının görünüşü
                setContentView(GununKelimesi.gorunum(context).apply(context, null), FrameLayout.LayoutParams(dp(330), dp(170)))
                show()
            }
        }
    }

    /** Sayfada komut çalıştırır; sayfa daha yüklenmediyse yüklenince. */
    fun js(komut: String) {
        if (hazir) web?.evaluateJavascript(komut, null) else bekleyen = komut
    }

    fun cubukRengi(gece: Boolean) {
        kok.setBackgroundColor(if (gece) 0xFF2C2317.toInt() else 0xFFEFE0BD.toInt())
        WindowCompat.getInsetsController(window, kok).run {
            isAppearanceLightStatusBars = !gece
            isAppearanceLightNavigationBars = !gece
        }
    }

    /** Sayfanın kendi odaklaması klavyeyi açmaz (dokunma gerekir); "Ara" kısayolunda uygulama açar. */
    fun klavye(ac: Boolean) {
        val w = web ?: return
        w.requestFocus()
        if (ac) WindowCompat.getInsetsController(window, w).show(WindowInsetsCompat.Type.ime())
    }

    fun yereKaydet(ad: String, tur: String, bayt: ByteArray) {
        kaydedilecek = Triple(ad, tur, bayt)
        yerSec.launch(Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType(tur).putExtra(Intent.EXTRA_TITLE, ad))
    }

    /** Geri: önce açık pencere kapanır, sonra önceki sayfa; ana sayfadaysa uygulamadan çıkılır (motor açık kalır). */
    private fun geri() {
        val w = web
        if (w == null || !hazir) { moveTaskToBack(true); return }
        w.evaluateJavascript("BenguAndroid.geri()") { is_ ->
            when {
                is_ == "true" -> Unit
                w.canGoBack() -> w.goBack()
                else -> moveTaskToBack(true)
            }
        }
    }

    // ---------- Karşılama ----------
    private fun dp(n: Int) = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, n.toFloat(), resources.displayMetrics).toInt()

    private fun yazi(boy: Float, renk: Int, kimlik: Int, metin: String) = TextView(this).apply {
        id = kimlik
        textSize = boy
        text = metin
        gravity = Gravity.CENTER
        typeface = android.graphics.Typeface.SERIF
        setTextColor(getColor(renk))
        setPadding(0, dp(6), 0, dp(6))
    }

    private fun karsilamaKur() = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER
        setPadding(dp(32), dp(32), dp(32), dp(32))
        setBackgroundColor(getColor(R.color.zemin))
        addView(ImageView(context).apply { setImageResource(R.mipmap.simge_on); importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO }, LinearLayout.LayoutParams(dp(150), dp(150)))
        addView(yazi(38f, R.color.bordo, View.generateViewId(), getString(R.string.ad)))
        addView(yazi(16f, R.color.soluk, View.generateViewId(), getString(R.string.alt_ad)))
        addView(ProgressBar(context, null, android.R.attr.progressBarStyleHorizontal).apply { id = android.R.id.progress; isIndeterminate = true },
            LinearLayout.LayoutParams(dp(240), WRAP_CONTENT).apply { topMargin = dp(28) })
        addView(yazi(16f, R.color.yazi, android.R.id.message, getString(R.string.aciliyor)).apply { accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE })
        addView(Button(context).apply {
            id = android.R.id.button1
            text = getString(R.string.yeniden_dene)
            visibility = View.GONE
            setOnClickListener { Motor.dinle(this@AnaEtkinlik, dinleyici) }
        }, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT))
    }

    private fun durumGoster(d: Durum) {
        val cubuk = karsilama.findViewById<ProgressBar>(android.R.id.progress)
        val metin = karsilama.findViewById<TextView>(android.R.id.message)
        val dugme = karsilama.findViewById<Button>(android.R.id.button1)
        when (d) {
            is Durum.Kuruluyor -> {
                dugme.visibility = View.GONE
                cubuk.visibility = View.VISIBLE
                cubuk.isIndeterminate = d.yuzde !in 0..99
                cubuk.progress = d.yuzde
                metin.setText(if (d.yuzde in 0..99) R.string.kuruluyor else R.string.aciliyor)
            }
            is Durum.Hata -> {
                cubuk.visibility = View.INVISIBLE
                dugme.visibility = View.VISIBLE
                metin.text = if (d.gerekenMb != null) getString(R.string.yer_yok, d.gerekenMb) else getString(R.string.hata, d.metin)
            }
            is Durum.Hazir -> if (web == null) webKur(d)
        }
    }

    // ---------- Arayüz ----------
    @SuppressLint("SetJavaScriptEnabled")
    private fun webKur(d: Durum.Hazir) {
        val w = try {
            WebView(this)
        } catch (_: Throwable) { // WebView kaldırılmış ya da güncelleniyor
            return durumGoster(Durum.Hata(getString(R.string.webview_eski)))
        }
        // Arayüz 2022'den yeni bir WebView ister; eski telefonlarda da Play Store'dan güncellenir
        val webSurumu = Regex("Chrome/(\\d+)").find(w.settings.userAgentString)?.groupValues?.get(1)?.toInt() ?: 0
        if (webSurumu < EN_ESKI_WEBVIEW) {
            w.destroy()
            return durumGoster(Durum.Hata(getString(R.string.webview_eski)))
        }
        WebView.setWebContentsDebuggingEnabled(BuildConfig.DEBUG)
        web = w
        w.setBackgroundColor(getColor(R.color.zemin))
        w.isVerticalScrollBarEnabled = true
        w.settings.run {
            javaScriptEnabled = true
            domStorageEnabled = true
            allowFileAccess = false
            allowContentAccess = false
            builtInZoomControls = true
            displayZoomControls = false
        }
        w.addJavascriptInterface(kopru, "BenguTelefon")
        w.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(v: WebView, istek: WebResourceRequest): Boolean {
                if (istek.url.toString().startsWith("${d.adres}/")) return false
                try {
                    startActivity(Intent(Intent.ACTION_VIEW, istek.url).addCategory(Intent.CATEGORY_BROWSABLE))
                } catch (_: ActivityNotFoundException) {
                    Toast.makeText(this@AnaEtkinlik, R.string.uygulama_yok, Toast.LENGTH_LONG).show()
                }
                return true
            }

            override fun onPageFinished(v: WebView, adres: String) {
                if (hazir) return
                hazir = true
                v.visibility = View.VISIBLE
                kok.removeView(karsilama)
                bekleyen?.let { v.evaluateJavascript(it, null) }
                bekleyen = null
            }

            override fun onRenderProcessGone(v: WebView, ayrinti: RenderProcessGoneDetail): Boolean {
                recreate() // bellek azaldığında sistem WebView'i kapatabilir: aynı sayfa yeniden açılır
                return true
            }
        }
        w.webChromeClient = object : WebChromeClient() {
            override fun onShowFileChooser(v: WebView, geri: ValueCallback<Array<Uri>>, p: FileChooserParams): Boolean {
                dosyaSecici?.onReceiveValue(null)
                dosyaSecici = geri
                return try {
                    dosyaSec.launch(p.createIntent())
                    true
                } catch (_: ActivityNotFoundException) {
                    dosyaSecici = null
                    false
                }
            }
        }
        w.visibility = View.INVISIBLE
        kok.addView(w, 0, FrameLayout.LayoutParams(MATCH_PARENT, MATCH_PARENT))
        CookieManager.getInstance().setCookie(d.adres, "bengu=${d.anahtar}; Path=/; HttpOnly; SameSite=Strict") {
            web?.loadUrl("${d.adres}/$sonSayfa")
        }
    }

    companion object {
        const val GIT = "io.github.miraclight.bengu.GIT"
        const val EN_ESKI_WEBVIEW = 105 // CSS :has()
    }
}
