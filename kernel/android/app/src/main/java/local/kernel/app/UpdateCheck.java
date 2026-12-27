package local.kernel.app;

import android.content.Context;
import android.content.pm.PackageManager;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.Locale;
import java.util.regex.Pattern;

/**
 * «Buscar actualización»: lee `kernel-latest.json` de la página de descargas del repositorio y compara el número de versión con el instalado.
 *
 * NO baja ni instala nada, y la app NO pide el permiso de instalar aplicaciones (REQUEST_INSTALL_PACKAGES): ese permiso es justo el que Play Protect y
 * los escáneres de los teléfonos marcan como riesgo en una app. Si hay una versión nueva, «Abrir la descarga» abre la página en el navegador y la
 * instalación la confirma la persona en Android; con la misma firma se instala encima y los datos quedan. Solo corre cuando la persona lo pide.
 */
final class UpdateCheck {
    private UpdateCheck() {}

    static final String RELEASE_BASE = "https://github.com/ponillauxbrianleandro-prog/Audios/releases/download/kernel-latest/";
    static final String RELEASE_PAGE = "https://github.com/ponillauxbrianleandro-prog/Audios/releases/tag/kernel-latest";
    static volatile String base = RELEASE_BASE;                     // las pruebas instrumentadas la cambian por un servidor local
    static volatile String page = RELEASE_PAGE;                     // ídem: la página que se abre en el navegador
    static volatile String lastPageOpened;                          // lo mira la prueba instrumentada
    static final String INFO = "kernel-latest.json";
    static final long MAX_APK = 500L * 1024 * 1024;
    private static final Pattern SHA = Pattern.compile("^[0-9a-f]{64}$");

    /** Lo publicado para Android. */
    static final class Release {
        final String apk;
        final String sha256;
        final String versionName;
        final long size;
        final long versionCode;

        Release(String apk, String sha256, String versionName, long size, long versionCode) {
            this.apk = apk;
            this.sha256 = sha256;
            this.versionName = versionName;
            this.size = size;
            this.versionCode = versionCode;
        }
    }

    static Release parse(String json) throws IOException {
        try {
            JSONObject top = new JSONObject(json);
            if (top.optInt("schema") != 1) {
                throw new IOException("la página de descargas contestó algo que no entiendo");
            }
            JSONObject a = top.optJSONObject("android");
            if (a == null) {
                throw new IOException("la última publicación no trae el APK de Android (no pasó sus pruebas)");
            }
            String apk = a.getString("apk");
            String sha = a.getString("sha256").toLowerCase(Locale.ROOT);
            long size = a.getLong("size");
            long code = a.getLong("version_code");
            if (!"kernel-android.apk".equals(apk) || !SHA.matcher(sha).matches() || size < 1 || size > MAX_APK || code < 1) {
                throw new IOException("los datos de la actualización no son válidos");
            }
            String name = a.optString("version_name", "?");
            return new Release(apk, sha, name.length() > 60 ? name.substring(0, 60) : name, size, code);
        } catch (JSONException e) {
            throw new IOException("la página de descargas contestó algo que no entiendo", e);
        }
    }

    static Release fetch() throws IOException {
        HttpURLConnection c = open(base + INFO);
        try (InputStream in = c.getInputStream()) {
            ByteArrayOutputStream bo = new ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            int n;
            while ((n = in.read(buf)) > 0) {
                bo.write(buf, 0, n);
                if (bo.size() > 256 * 1024) {
                    throw new IOException("la página de descargas contestó algo demasiado grande");
                }
            }
            return parse(bo.toString("UTF-8"));
        } finally {
            c.disconnect();
        }
    }

    private static HttpURLConnection open(String url) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(20_000);
        c.setReadTimeout(60_000);
        c.setRequestProperty("User-Agent", "Kernel-Android-update");
        c.setRequestProperty("Cache-Control", "no-cache");
        int code = c.getResponseCode();
        if (code != 200) {
            c.disconnect();
            throw new IOException(code == 404 ? "todavía no hay una versión publicada para actualizar" : "la página de descargas contestó HTTP " + code);
        }
        return c;
    }

    static long installedVersionCode(Context ctx) {
        try {
            return ctx.getPackageManager().getPackageInfo(ctx.getPackageName(), 0).getLongVersionCode();
        } catch (PackageManager.NameNotFoundException e) {
            return 0;
        }
    }
}
