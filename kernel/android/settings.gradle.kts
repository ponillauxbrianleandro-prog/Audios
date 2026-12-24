// Proyecto Gradle de la app de Android de Kernel. Se arma con: gradle -p kernel/android assembleRelease   (Gradle 8.10.2, JDK 17, Python 3.10 en el PATH).
// Ver kernel/android/README.md.
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}
rootProject.name = "kernel-android"
include(":app")
