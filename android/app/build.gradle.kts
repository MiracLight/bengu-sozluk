import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.chaquo.python")
}

// Sürüm numarası masaüstüyle ortak: surum.py. Aynı sürüm mağazaya yeniden yüklenecekse -PkodEki=1 (2, 3 …) verilir.
val surum = Regex("SURUM = \"(\\d+)\\.(\\d+)\\.(\\d+)\"").find(rootDir.resolve("../surum.py").readText())!!.groupValues.drop(1).map { it.toInt() }
val kodEki = (findProperty("kodEki") as String? ?: "0").toInt()

android {
    namespace = "io.github.miraclight.bengu"
    compileSdk = 36

    defaultConfig {
        applicationId = "io.github.miraclight.bengu"
        minSdk = 24
        targetSdk = 36
        versionCode = (surum[0] * 10000 + surum[1] * 100 + surum[2]) * 100 + kodEki
        versionName = surum.joinToString(".")
        // Yayımlanan pakette yalnız gerçek telefonların mimarisi bulunur; sanal telefon için: -Pabi=x86_64
        ndk { abiFilters += (findProperty("abi") as String? ?: "arm64-v8a").split(",") }
    }

    buildTypes {
        release { isMinifyEnabled = false }
        debug { applicationIdSuffix = ".deneme" }
    }
    buildFeatures { buildConfig = true }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    // Model, dizin ve sözlük paketin içinden doğrudan okunur: sıkıştırılmadan konur
    androidResources { noCompress += listOf("onnx", "bin", "xz", "zip", "json") }
    // Uygulama Türkçe; kitaplıkların öteki dillerdeki yazıları pakete girmesin
    androidResources { localeFilters += listOf("tr", "en") }
    bundle { language { enableSplit = false } }
    lint { abortOnError = true; checkReleaseBuilds = true; textReport = true }
}

kotlin { compilerOptions { jvmTarget.set(JvmTarget.JVM_17) } }

chaquopy {
    defaultConfig {
        version = "3.13"
        pip { install("numpy==1.26.2") }
    }
}

dependencies {
    implementation("androidx.activity:activity-ktx:1.11.0")
    implementation("androidx.core:core-ktx:1.17.0")
    // 1.29 ve sonrası Microsoft'a kullanım verisi gönderir (TelemetryInitializer); içermeyen son sürüm budur, yükseltmeyin
    implementation("com.microsoft.onnxruntime:onnxruntime-android:1.28.0")
}

// Büyük dosyalar depoda tutulmaz; unutulursa eksik paket çıkmasın
tasks.named("preBuild") {
    val bilgi = file("src/main/assets/bengu/bilgi.json")
    doFirst { check(bilgi.exists()) { "Önce: python android/araclar/hazirla.py" } }
}
