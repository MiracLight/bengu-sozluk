package io.github.miraclight.bengu

import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import android.content.Context
import java.io.FileInputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.nio.channels.FileChannel

/** Uygulama paketinin (APK) içindeki büyük dosyalar. Sıkıştırılmadan konduklarından kopyalanmadan okunurlar. */
class Paket(private val baglam: Context) {

    /** Python için: [dosya tanıtıcısı, başlangıç, boy]. Tanıtıcıyı Python kapatır. */
    @Suppress("unused")
    fun ac(ad: String): LongArray = baglam.assets.openFd("bengu/$ad").use { f ->
        longArrayOf(f.parcelFileDescriptor.dup().detachFd().toLong(), f.startOffset, f.length)
    }

    @Suppress("unused")
    fun model(isParcacigi: Int): Model {
        val dosya = baglam.assets.openFd("bengu/model.onnx").use { f ->
            FileInputStream(f.fileDescriptor).channel.map(FileChannel.MapMode.READ_ONLY, f.startOffset, f.length)
        }
        return Model(dosya, isParcacigi)
    }
}

/** Anlam modeli (multilingual-e5-small, int8). Metni anlamına göre sayılara çevirir; metin üretmez. */
class Model(dosya: ByteBuffer, isParcacigi: Int) {
    private val ortam = OrtEnvironment.getEnvironment()
    private val oturum: OrtSession = OrtSession.SessionOptions().use { s ->
        s.setIntraOpNumThreads(isParcacigi)
        s.setCPUArenaAllocator(false) // uzun metinden sonra ayrılan bellek geri verilsin
        ortam.createSession(dosya, s)
    }

    /** ids, maske: küçük uçlu int64 dizileri (satir × boy). Döner: son katman, küçük uçlu float32 (satir × boy × boyut). */
    fun calistir(ids: ByteArray, maske: ByteArray, satir: Int, boy: Int): ByteArray {
        val sekil = longArrayOf(satir.toLong(), boy.toLong())
        fun tensor(b: ByteArray): OnnxTensor {
            val tampon = ByteBuffer.allocateDirect(b.size).order(ByteOrder.LITTLE_ENDIAN).put(b)
            tampon.rewind()
            return OnnxTensor.createTensor(ortam, tampon.asLongBuffer(), sekil)
        }
        tensor(ids).use { a ->
            tensor(maske).use { m ->
                tensor(ByteArray(ids.size)).use { t ->
                    val girdi = mapOf("input_ids" to a, "attention_mask" to m, "token_type_ids" to t).filterKeys { it in oturum.inputNames }
                    oturum.run(girdi).use { s ->
                        val v = (s.get(0) as OnnxTensor).byteBuffer
                        return ByteArray(v.remaining()).also(v::get)
                    }
                }
            }
        }
    }
}
