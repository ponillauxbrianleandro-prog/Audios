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
    // Todo (el plugin de Chaquopy, su motor «target» y su «runtime», las pruebas de AndroidX) sale de estos dos repositorios: Google y Maven Central (verificado en Maven Central:
    // com.chaquo.python:gradle 17.2.0, com.chaquo.python:target y com.chaquo.python.runtime). Si algún plugin agregara un repositorio propio al proyecto, se lo ignora con un aviso.
    repositoriesMode.set(RepositoriesMode.PREFER_SETTINGS)
    repositories {
        google()
        mavenCentral()
    }
}
rootProject.name = "kernel-android"
include(":app")
