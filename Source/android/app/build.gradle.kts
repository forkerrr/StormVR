plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.stormvr.app"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.stormvr.app"
        minSdk = 26
        targetSdk = 34
        // numero/nome da versao vem do CI (tag da release); localmente continuam 1 / 0.4.0. Cada release precisa de versionCode MAIOR para o Android aceitar atualizar por cima.
        versionCode = (System.getenv("STORMVR_VERSION_CODE") ?: "1").toInt()
        versionName = System.getenv("STORMVR_VERSION_NAME") ?: "0.4.0"
    }
    // Assinatura da release. Chave FIXA (keystore/stormvr-fork.p12, senha "stormvr-fork") para que cada versao possa ATUALIZAR a anterior sem
    // desinstalar. Ela e publica: serve para manter a assinatura estavel, nao para provar autoria. O CI usa outra chave se receber uma
    // nos segredos do repositorio (STORMVR_KEYSTORE + STORMVR_KEYSTORE_PASSWORD).
    signingConfigs {
        create("storm") {
            // variavel de ambiente VAZIA (segredo que nao existe) conta como "nao definida"
            fun env(name: String): String? = System.getenv(name)?.takeIf { it.isNotBlank() }
            val envKs = env("STORMVR_KEYSTORE")
            val ks = if (envKs != null && File(envKs).exists()) File(envKs) else rootProject.file("keystore/stormvr-fork.p12")
            if (ks.exists()) {
                val pass = if (envKs != null && File(envKs).exists()) env("STORMVR_KEYSTORE_PASSWORD") ?: "stormvr-fork" else "stormvr-fork"
                storeFile = ks
                storeType = "pkcs12"
                storePassword = pass
                keyAlias = env("STORMVR_KEY_ALIAS") ?: "stormvr"
                keyPassword = pass
            }
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = false
            // So celulares ARM de 64 bits (todo celular com ARCore): as bibliotecas x86/x86_64 (OpenCV, MediaPipe) so servem em emulador e pesavam ~140 MB.
            // O build de depuracao continua com todas, porque o emulador do CI e x86_64.
            ndk { abiFilters += listOf("arm64-v8a") }
            signingConfig = if (signingConfigs.getByName("storm").storeFile != null) signingConfigs.getByName("storm") else signingConfigs.getByName("debug")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    buildFeatures { aidl = true }                                   // IShellService (UserService do Shizuku)
    packaging { resources { pickFirsts.add("META-INF/versions/9/OSGI-INF/MANIFEST.MF") } }   // bouncycastle duplicado (Moonlight)
}
dependencies {
    // S Pen Remote SDK da Samsung (opcional): coloque spenremote-v1.0.X.jar e sdk-v1.0.0.jar em app/libs. Sem eles o app compila igual (a S Pen so fica desligada).
    implementation(fileTree(mapOf("dir" to "libs", "include" to listOf("*.jar"))))
    // Vindas do app VR Room (agora dentro do StormVR): so a Sala VR usa estas duas.
    implementation("com.google.ar:core:1.44.0")                    // 6DoF (rastreamento de posicao por camera)
    implementation("com.google.mediapipe:tasks-vision:0.10.14")    // rastreamento de maos
    implementation(project(":moonlightcore"))                      // streaming Moonlight (nucleo do Artemis)
    // Shizuku (operacoes privilegiadas sem root no Android 11+): API oficial https://github.com/RikkaApps/Shizuku-API
    implementation("dev.rikka.shizuku:api:13.1.5")
    implementation("dev.rikka.shizuku:provider:13.1.5")             // ShizukuProvider: recebe o Binder do servico Shizuku ao abrir o app
}
