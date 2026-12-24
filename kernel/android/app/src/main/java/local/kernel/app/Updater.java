package local.kernel.app;

import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInstaller;
import android.content.pm.PackageManager;
import android.os.Build;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Locale;
import java.util.regex.Pattern;

/**
 * «Buscar actualización» y «Actualizar»: lee `kernel-latest.json` de la página de descargas del repositorio, baja el APK, comprueba su huella SHA-256 y se lo
 * entrega a Android para que la persona confirme la instalación. Solo corre cuando la persona lo pide. Android además exige que el APK nuevo esté firmado con la
 * misma llave que el instalado y tenga un número de versión mayor: así se instala encima sin perder datos.
 */
final class Updater {
    private Updater() {}

    static final String RELEASE_BASE = "https://github.com/ponillauxbrianleandro-prog/Audios/releases/download/kernel-latest/";
    static volatile String base = RELEASE_BASE;                     // las pruebas instrumentadas la cambian por un servidor local
    static volatile Boolean permissionForTests;                     // ídem, para probar el camino «falta el permiso de instalar»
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

    interface Progress {
        void at(long done, long total);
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

    /** Baja el APK a `dir` y comprueba tamaño y huella. Si algo no coincide, no queda nada. */
    static File download(Release r, File dir, Progress progress) throws IOException {
        if (!dir.isDirectory() && !dir.mkdirs()) {
            throw new IOException("no pude crear la carpeta de la actualización");
        }
        File out = new File(dir, "kernel-update.apk");
        MessageDigest md;
        try {
            md = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            throw new IOException(e);
        }
        boolean ok = false;
        HttpURLConnection c = open(base + r.apk);
        try {
            long done = 0, last = 0;
            try (InputStream in = c.getInputStream(); OutputStream o = new FileOutputStream(out)) {
                byte[] buf = new byte[64 * 1024];
                int n;
                while ((n = in.read(buf)) > 0) {
                    done += n;
                    if (done > r.size) {
                        throw new IOException("el archivo es más grande que lo publicado");
                    }
                    md.update(buf, 0, n);
                    o.write(buf, 0, n);
                    if (done - last >= r.size / 100 || done == r.size) {
                        last = done;
                        progress.at(done, r.size);
                    }
                }
            }
            StringBuilder hex = new StringBuilder();
            for (byte b : md.digest()) {
                hex.append(String.format(Locale.ROOT, "%02x", b));
            }
            if (done != r.size || !hex.toString().equals(r.sha256)) {
                throw new IOException("la huella del archivo bajado no coincide con la publicada: no se instala. Probá de nuevo más tarde.");
            }
            ok = true;
            return out;
        } finally {
            c.disconnect();
            if (!ok) {
                //noinspection ResultOfMethodCallIgnored
                out.delete();
            }
        }
    }

    static long installedVersionCode(Context ctx) {
        try {
            return ctx.getPackageManager().getPackageInfo(ctx.getPackageName(), 0).getLongVersionCode();
        } catch (PackageManager.NameNotFoundException e) {
            return 0;
        }
    }

    static boolean canInstall(Context ctx) {
        Boolean forced = permissionForTests;
        return forced != null ? forced : ctx.getPackageManager().canRequestPackageInstalls();
    }

    /** Entrega el APK a Android: el resultado (incluido el cartel de confirmación) llega a {@link InstallReceiver}. */
    static void install(Context ctx, File apk) throws IOException {
        PackageInstaller installer = ctx.getPackageManager().getPackageInstaller();
        PackageInstaller.SessionParams params = new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
        params.setAppPackageName(ctx.getPackageName());
        params.setSize(apk.length());
        if (Build.VERSION.SDK_INT >= 31) {
            params.setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_REQUIRED);        // siempre lo confirma la persona
        }
        int id = installer.createSession(params);
        boolean committed = false;
        try (PackageInstaller.Session session = installer.openSession(id)) {
            try (InputStream in = new FileInputStream(apk); OutputStream out = session.openWrite("kernel.apk", 0, apk.length())) {
                byte[] buf = new byte[64 * 1024];
                int n;
                while ((n = in.read(buf)) > 0) {
                    out.write(buf, 0, n);
                }
                session.fsync(out);
            }
            Intent result = new Intent(ctx, InstallReceiver.class).setAction(InstallReceiver.ACTION);
            int flags = PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0);     // el sistema le agrega datos: tiene que ser mutable (y explícito)
            session.commit(PendingIntent.getBroadcast(ctx, id, result, flags).getIntentSender());
            committed = true;
        } finally {
            if (!committed) {
                try {
                    installer.abandonSession(id);
                } catch (RuntimeException ignored) {
                    // la sesión ya no existe
                }
            }
        }
    }
}
