plugins {
    id("com.android.application") version "8.8.2"
    id("org.jetbrains.kotlin.android") version "2.0.0"
    id("org.jetbrains.kotlin.plugin.compose") version "2.0.0"
}

val spatialBom = providers.gradleProperty("windowPairSdk").getOrElse("6.3.4")
require(spatialBom in setOf("6.3.4", "6.2.8")) { "Use 6.3.4 or 6.2.8 for this example." }
val legacy = spatialBom == "6.2.8"

android {
    namespace = "org.example.windowpair"
    compileSdk = 35
    defaultConfig {
        applicationId = if (legacy) "org.example.windowpair.os62" else "org.example.windowpair"
        minSdk = 35
        targetSdk = 35
        versionCode = 1
        versionName = "1.0"
        resValue("string", "app_name", if (legacy) "Window Pair 6.2" else "Window Pair")
        ndk { abiFilters.add("arm64-v8a") }
    }
    buildFeatures { compose = true }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }
    kotlinOptions { jvmTarget = "11" }
}

dependencies {
    implementation(platform("com.pico.spatial:bom:$spatialBom"))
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
