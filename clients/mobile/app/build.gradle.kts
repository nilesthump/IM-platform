plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
}
val surfaceFixtures = tasks.register<Sync>("surfaceFixtures") {
    from("../../../contracts/fixtures") {
        include("registry/surface-v2.1.json", "registry/poll-v2.2.json", "group/presentation.json")
    }
    into(layout.buildDirectory.dir("generated/surfaceFixtures"))
}
tasks.matching { it.name == "mergeDebugAndroidTestAssets" }.configureEach { dependsOn(surfaceFixtures) }
android {
    sourceSets.getByName("androidTest").assets.srcDir(layout.buildDirectory.dir("generated/surfaceFixtures"))
    namespace = "im.platform.client"
    compileSdk = 35
    defaultConfig {
        applicationId = "im.platform.client"
        minSdk = 34
        targetSdk = 35
        versionCode = 1
        versionName = "0.1"
        testInstrumentationRunner = providers.gradleProperty("imSendInstrumentation").orNull ?: "im.platform.client.storage.StorageInstrumentation"
    }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    kotlinOptions { jvmTarget = "17" }
    buildFeatures { compose = true }
}
dependencies {
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.7")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.7")
    implementation("androidx.navigation:navigation-compose:2.8.5")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")
    implementation(platform("androidx.compose:compose-bom:2024.12.01"))
    implementation("androidx.activity:activity-compose:1.9.3")
    implementation("androidx.compose.foundation:foundation:1.7.6")
    implementation("androidx.compose.material3:material3:1.3.1")
}
