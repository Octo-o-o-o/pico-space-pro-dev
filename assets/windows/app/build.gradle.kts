plugins {
    id("com.android.application") version "8.8.2"
    id("org.jetbrains.kotlin.android") version "2.0.0"
    id("org.jetbrains.kotlin.plugin.compose") version "2.0.0"
}

val preview = file("src/main/assets/models/card.glb").isFile
val label = if (preview) "GLB Preview" else "Window Pair"

android {
    namespace = "org.example.windowpair"
    compileSdk = 35
    defaultConfig {
        val defaultId = if (preview) "org.example.windowpair.model" else "org.example.windowpair"
        applicationId = providers.gradleProperty("sampleAppId").orElse(defaultId).get()
        minSdk = 35
        targetSdk = 35
        versionCode = 1
        versionName = "1.0"
        ndk { abiFilters.add("arm64-v8a") }
        buildConfigField("boolean", "HAS_MODEL", preview.toString())
    }
    flavorDimensions += "platform"
    productFlavors {
        create("os63") {
            dimension = "platform"
            resValue("string", "app_name", label)
        }
        create("os62") {
            dimension = "platform"
            applicationIdSuffix = ".os62"
            resValue("string", "app_name", "$label 6.2")
        }
    }
    androidResources { noCompress.add("glb") }
    buildFeatures {
        compose = true
        buildConfig = true
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }
    kotlinOptions { jvmTarget = "11" }
}

dependencies {
    add("os63Implementation", platform("com.pico.spatial:bom:6.3.4"))
    add("os62Implementation", platform("com.pico.spatial:bom:6.2.8"))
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
