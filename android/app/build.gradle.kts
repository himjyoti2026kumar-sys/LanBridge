plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.himproduction.lanbridge"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.himproduction.lanbridge"
        minSdk = 24
        targetSdk = 34
        versionCode = (project.findProperty("versionCode")?.toString()?.toIntOrNull()) ?: 200
        versionName = (project.findProperty("versionName")?.toString()) ?: "2.0.0"
    }

    signingConfigs {
        create("release") {
            val ksPath = System.getenv("ANDROID_KEYSTORE_PATH") ?: "release-keystore.jks"
            val ksFile = file(ksPath)
            if (ksFile.exists()) {
                storeFile = ksFile
                storePassword = System.getenv("ANDROID_KEYSTORE_PASSWORD") ?: "himproduction"
                keyAlias = System.getenv("ANDROID_KEY_ALIAS") ?: "himlanbridge"
                keyPassword = System.getenv("ANDROID_KEY_PASSWORD") ?: "himproduction"
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
            val relConfig = signingConfigs.findByName("release")
            signingConfig = if (relConfig?.storeFile?.exists() == true) {
                relConfig
            } else {
                signingConfigs.getByName("debug")
            }
        }
        debug {
            isMinifyEnabled = false
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = "17"
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.appcompat:appcompat:1.7.0")
    implementation("com.google.android.material:material:1.12.0")
    implementation("androidx.activity:activity-ktx:1.9.2")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.6")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")

    // Encrypted LAN WebSocket + Streaming Multipart HTTP
    implementation("com.squareup.okhttp3:okhttp:4.12.0")

    // Google Code Scanner (zero camera-permission QR pairing)
    implementation("com.google.android.gms:play-services-code-scanner:16.1.0")

    // ML Kit Document Scanner ("Snap Whiteboard/Notes to PC Ctrl+V")
    implementation("com.google.android.gms:play-services-mlkit-document-scanner:16.0.0-beta1")
}
