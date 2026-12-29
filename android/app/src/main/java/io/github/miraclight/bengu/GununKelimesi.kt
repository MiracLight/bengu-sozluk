package io.github.miraclight.bengu

import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.view.View
import android.widget.RemoteViews
import org.json.JSONObject
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** Ana ekran aracı: günün kelimesi ve arama kutusu. Kelimeler Motor'un yazdığı dosyadan okunur (gelecek üç hafta). */
class GununKelimesi : AppWidgetProvider() {

    override fun onUpdate(baglam: Context, yonetici: AppWidgetManager, kimlikler: IntArray) = ciz(baglam, yonetici, kimlikler)

    companion object {
        const val DOSYA = "gunun-kelimeleri.json"

        fun yenile(baglam: Context) {
            val y = AppWidgetManager.getInstance(baglam) ?: return
            ciz(baglam, y, y.getAppWidgetIds(ComponentName(baglam, GununKelimesi::class.java)))
        }

        private fun ciz(baglam: Context, yonetici: AppWidgetManager, kimlikler: IntArray) {
            if (kimlikler.isNotEmpty()) yonetici.updateAppWidget(kimlikler, gorunum(baglam))
        }

        fun gorunum(baglam: Context): RemoteViews {
            val k = bugun(baglam)
            val g = RemoteViews(baglam.packageName, R.layout.arac)
            if (k != null) {
                val osmanli = k.optString("osmanli")
                g.setTextViewText(R.id.a_baslik, k.getString("baslik"))
                g.setTextViewText(R.id.a_osmanli, osmanli)
                g.setViewVisibility(R.id.a_osmanli, if (osmanli.isEmpty()) View.GONE else View.VISIBLE)
                g.setTextViewText(R.id.a_anlam, k.optString("anlam"))
            }
            g.setOnClickPendingIntent(R.id.a_kelime, git(baglam, 1, k?.let { "#/madde/" + Uri.encode(it.getString("baslik")) } ?: "#/"))
            g.setOnClickPendingIntent(R.id.a_ara, git(baglam, 2, "ara"))
            return g
        }

        /** Bugünün kelimesi; uygulama üç haftadır açılmadıysa dosyadaki kelimeler baştan döner. */
        private fun bugun(baglam: Context): JSONObject? = runCatching {
            val d = JSONObject(File(baglam.filesDir, DOSYA).readText())
            val gun = SimpleDateFormat("yyyy-MM-dd", Locale.ROOT).format(Date())
            d.optJSONObject(gun) ?: d.keys().asSequence().sorted().toList().let { l ->
                d.getJSONObject(l[(System.currentTimeMillis() / 86_400_000L % l.size).toInt()])
            }
        }.getOrNull()

        private fun git(baglam: Context, no: Int, sayfa: String): PendingIntent = PendingIntent.getActivity(
            baglam, no, Intent(baglam, AnaEtkinlik::class.java).setAction(AnaEtkinlik.GIT).putExtra("sayfa", sayfa),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
    }
}
