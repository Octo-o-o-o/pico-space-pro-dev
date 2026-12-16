plugins {
    id("com.android.application") version "8.8.2"
    id("org.jetbrains.kotlin.android") version "2.0.0"
    id("org.jetbrains.kotlin.plugin.compose") version "2.0.0"
}

val label = "Hand Signal"

android {
    namespace = "org.example.handsignal"
    compileSdk = 35
    defaultConfig {
        val defaultId = "org.example.handsignal"
        applicationId = providers.gradleProperty("sampleAppId").orElse(defaultId).get()
        minSdk = 35
        targetSdk = 35
        versionCode = 1
        versionName = "1.0"
        resValue("string", "app_name", label)
        ndk { abiFilters.add("arm64-v8a") }
    }
    buildFeatures {
        compose = true
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }
    kotlinOptions { jvmTarget = "11" }
}

dependencies {
    implementation(platform("com.pico.spatial:bom:6.3.4"))
    implementation("com.pico.spatial.tracking:tracking")
    implementation("com.pico.spatial.core:core")
    implementation("com.pico.spatial.ui:platform")
    implementation("com.pico.spatial.ui:foundation")
    implementation("com.pico.spatial.ui:design")
}

// This spatial-only module gets its Compose implementation from SpatialUI.
configurations.configureEach {
    for (name in listOf("ui", "ui-graphics", "ui-text")) exclude("androidx.compose.ui", name)
    exclude("androidx.compose.foundation", "foundation")
}
