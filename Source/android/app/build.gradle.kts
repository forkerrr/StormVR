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
    // Assinatura da release: so existe quando o CI recebe a chave dos segredos do repositorio (STORMVR_KEYSTORE). Sem ela a release sai com a chave de debug.
    signingConfigs {
        create("storm") {
            val ks = System.getenv("STORMVR_KEYSTORE")
            if (ks != null && File(ks).exists()) {
                storeFile = File(ks)
                storeType = "pkcs12"
                storePassword = System.getenv("STORMVR_KEYSTORE_PASSWORD")
                keyAlias = System.getenv("STORMVR_KEY_ALIAS") ?: "stormvr"
                keyPassword = System.getenv("STORMVR_KEYSTORE_PASSWORD")
            }
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = if (System.getenv("STORMVR_KEYSTORE") != null) signingConfigs.getByName("storm") else signingConfigs.getByName("debug")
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
