import java.util.Base64

// App de Android de Kernel: la MISMA IA y la MISMA interfaz web, con Python 3.10 adentro (Chaquopy) y un WebView nativo.
// Todo lo que hay que saber para armarla está en kernel/android/README.md.

plugins {
    id("com.android.application")
    id("com.chaquo.python")
}

// ───────────────────────── versión: sale de kernel_ai/__init__.py (la misma que usa el resto del proyecto)
val kernelSource = rootProject.file("../kernel_ai")
val kernelVersion: String = Regex("""__version__\s*=\s*["']([^"']+)["']""")
    .find(File(kernelSource, "__init__.py").readText())?.groupValues?.get(1)
    ?: throw GradleException("No encontré __version__ en ${kernelSource}/__init__.py")
val gitSha: String = (System.getenv("GITHUB_SHA") ?: "local").take(7)
// versionCode crece con cada compilación (Android exige que una actualización tenga un número mayor): minutos desde 2026-01-01
val kernelVersionCode: Int = ((System.currentTimeMillis() / 60_000L) - 29_453_760L).toInt().coerceAtLeast(1)

// ───────────────────────── el código de Kernel se copia al proyecto en CADA corrida (fuente de verdad: kernel/kernel_ai; la copia no se versiona)
val pythonSources = file("src/main/python/kernel_ai")
if (!kernelSource.isDirectory) throw GradleException("Falta ${kernelSource}: esta carpeta tiene que estar dentro del repositorio completo.")
pythonSources.deleteRecursively()
kernelSource.copyRecursively(pythonSources, overwrite = true)
pythonSources.walkBottomUp().filter { it.isDirectory && it.name == "__pycache__" }.toList().forEach { it.deleteRecursively() }
// avisos de licencias de lo que lleva la app
rootProject.file("THIRD_PARTY_NOTICES.txt").copyTo(file("src/main/assets/THIRD_PARTY_NOTICES.txt"), overwrite = true)

// ───────────────────────── firma: llave pública fija (ver signing/README.md) o la tuya, desde variables de entorno
val signingDir = layout.buildDirectory.dir("signing").get().asFile.also { it.mkdirs() }
val signFile: File
val signStorePassword: String
val signAlias: String
val signKeyPassword: String
if (System.getenv("KERNEL_KEYSTORE_B64").isNullOrBlank()) {
    signFile = File(signingDir, "kernel-debug.p12")
    signFile.writeBytes(Base64.getMimeDecoder().decode(rootProject.file("signing/kernel-debug.p12.b64").readText()))
    signStorePassword = "kernel-debug"; signAlias = "kernel-debug"; signKeyPassword = "kernel-debug"
} else {
    signFile = File(signingDir, "propia.p12")
    signFile.writeBytes(Base64.getMimeDecoder().decode(System.getenv("KERNEL_KEYSTORE_B64")))
    signStorePassword = System.getenv("KERNEL_KEYSTORE_PASSWORD") ?: throw GradleException("Falta KERNEL_KEYSTORE_PASSWORD")
    signAlias = System.getenv("KERNEL_KEY_ALIAS") ?: throw GradleException("Falta KERNEL_KEY_ALIAS")
    signKeyPassword = System.getenv("KERNEL_KEY_PASSWORD") ?: signStorePassword
}

android {
    namespace = "local.kernel.app"
    compileSdk = 35

    defaultConfig {
        applicationId = "local.kernel.app"
        minSdk = 29                         // Android 10+: almacenamiento por MediaStore (Descargas) y todo lo que usa la app sin permisos de almacenamiento
        targetSdk = 34
        versionCode = kernelVersionCode
        versionName = "$kernelVersion+$gitSha"
        // Un solo APK con las dos ABI: arm64-v8a (casi todos los teléfonos actuales, el Redmi incluido) y x86_64 (el emulador de CI):
        // lo que se prueba en el emulador son los MISMOS bytes que se descargan (menos las bibliotecas nativas de arm64, que ahí no corren).
        ndk { abiFilters += listOf("arm64-v8a", "x86_64") }
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    signingConfigs {
        create("kernel") {
            storeFile = signFile
            storePassword = signStorePassword
            keyAlias = signAlias
            keyPassword = signKeyPassword
            enableV1Signing = false
            enableV2Signing = true
            enableV3Signing = true
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false          // el código Java es chico; lo pesado es Python
            isShrinkResources = false
            signingConfig = signingConfigs.getByName("kernel")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    packaging {
        jniLibs {
            useLegacyPackaging = true        // las bibliotecas nativas van comprimidas en el APK (más chico) y se extraen al instalar
        }
    }

    lint {
        abortOnError = false
        checkReleaseBuilds = false
    }

    // El APK de pruebas instrumentadas se firma con la misma llave (hace falta para instalar los dos juntos)
    testBuildType = "release"
}

chaquopy {
    defaultConfig {
        version = "3.10"
        // En CI el Python 3.10 del PATH alcanza; en otra máquina: KERNEL_BUILD_PYTHON=/ruta/a/python3.10
        System.getenv("KERNEL_BUILD_PYTHON")?.let { buildPython(it) }
        pip {
            install("-r", "../requirements-android.txt")    // ruta relativa a la carpeta app/: kernel/android/requirements-android.txt
        }
        // `kernel_ai` trae la interfaz web, plantillas y modelos como ARCHIVOS: se extrae completo para que Starlette los sirva desde el disco
        extractPackages("kernel_ai")
    }
}

dependencies {
    androidTestImplementation("androidx.test:runner:1.6.2")
    androidTestImplementation("androidx.test.ext:junit:1.2.1")
    androidTestImplementation("androidx.test:core:1.6.1")
    androidTestImplementation("junit:junit:4.13.2")
}
