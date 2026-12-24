# Llave de firma de la app de Android (PÚBLICA a propósito)

`kernel-debug.p12.b64` es un keystore PKCS12 (alias `kernel-debug`, contraseña `kernel-debug`) en base64. **Está en el repositorio, a la vista de todos, por diseño.**

Para qué sirve: Android solo instala una versión nueva de una app encima de la vieja (sin borrar tus datos) si las dos están firmadas con la MISMA llave. Con una llave fija,
cada APK que arma el flujo de GitHub se actualiza sobre el anterior.

Qué NO es: una identidad ni una garantía de autoría. Como la llave es pública, cualquiera podría firmar otro APK que Android trate como «actualización» de Kernel si vos
lo aceptás a mano. Para usar Kernel en tu teléfono propio es un riesgo bajo (instalás solo lo que bajás de tu propio repositorio, con la huella SHA-256 que figura en las
notas de la descarga), pero si querés distribuir la app a otras personas o publicarla en Google Play, firmala con TU llave:

1. Creá tu llave:  `keytool -genkeypair -alias miapp -keyalg RSA -keysize 2048 -validity 36500 -storetype PKCS12 -keystore mi-llave.p12`
2. Guardala en un lugar seguro (si la perdés no podés actualizar la app: hay que desinstalarla, y eso borra los datos; usá antes «Respaldar» en Ajustes).
3. Cargá en los secretos de GitHub del repositorio `KERNEL_KEYSTORE_B64` (el archivo en base64), `KERNEL_KEYSTORE_PASSWORD`, `KERNEL_KEY_ALIAS` y `KERNEL_KEY_PASSWORD`:
   el flujo (`.github/workflows/android.yml`) los usa si existen y, si no, firma con esta llave pública.

Cambiar de llave una vez obliga a desinstalar la versión anterior: antes, «Ajustes → Respaldar mis datos» y después «Restaurar».
