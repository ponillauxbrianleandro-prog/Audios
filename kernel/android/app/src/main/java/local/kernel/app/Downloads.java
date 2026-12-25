package local.kernel.app;

import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.net.Uri;
import android.os.Environment;
import android.provider.MediaStore;
import android.webkit.URLUtil;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;

/** Guarda archivos en la carpeta «Descargas» del teléfono (MediaStore: no hace falta ningún permiso de almacenamiento). */
public final class Downloads {
    private Downloads() {}

    /** Nombre sin rutas ni caracteres que Android rechaza en un nombre de archivo. */
    public static String safeName(String s, String fallback) {
        if (s == null) {
            return fallback;
        }
        String n = s.replace('\\', '/');
        n = n.substring(n.lastIndexOf('/') + 1).replaceAll("[\\p{Cntrl}:*?\"<>|]", "_").trim();
        if (n.isEmpty() || n.equals(".") || n.equals("..")) {
            return fallback;
        }
        return n.length() > 120 ? n.substring(n.length() - 120) : n;
    }

    /** Lo que quedó en Descargas: el nombre FINAL y la dirección (content://) para compartirlo con otra aplicación. */
    public static final class Saved {
        public final String name;
        public final Uri uri;

        Saved(String name, Uri uri) {
            this.name = name;
            this.uri = uri;
        }
    }

    /** Copia el flujo a Descargas y devuelve el nombre FINAL (Android agrega « (1)» si ya existía uno igual). */
    public static String saveStream(Context ctx, InputStream in, String displayName, String mime) throws IOException {
        return saveStreamUri(ctx, in, displayName, mime).name;
    }

    /** Igual que saveStream, pero devuelve también la dirección del archivo guardado (para «Compartir»). */
    public static Saved saveStreamUri(Context ctx, InputStream in, String displayName, String mime) throws IOException {
        ContentResolver cr = ctx.getContentResolver();
        ContentValues v = new ContentValues();
        v.put(MediaStore.Downloads.DISPLAY_NAME, displayName);
        v.put(MediaStore.Downloads.MIME_TYPE, mime == null || mime.isEmpty() ? "application/octet-stream" : mime);
        v.put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS);
        v.put(MediaStore.Downloads.IS_PENDING, 1);
        Uri uri = cr.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v);
        if (uri == null) {
            throw new IOException("Android no pudo crear el archivo en Descargas");
        }
        try (OutputStream out = cr.openOutputStream(uri)) {
            if (out == null) {
                throw new IOException("no se pudo abrir el archivo de salida");
            }
            byte[] buf = new byte[64 * 1024];
            int n;
            while ((n = in.read(buf)) > 0) {
                out.write(buf, 0, n);
            }
        } catch (IOException | RuntimeException e) {
            cr.delete(uri, null, null);
            throw e;
        }
        ContentValues done = new ContentValues();
        done.put(MediaStore.Downloads.IS_PENDING, 0);
        cr.update(uri, done, null, null);
        try (Cursor c = cr.query(uri, new String[]{MediaStore.Downloads.DISPLAY_NAME}, null, null, null)) {
            if (c != null && c.moveToFirst()) {
                return new Saved(c.getString(0), uri);
            }
        }
        return new Saved(displayName, uri);
    }

    public static String saveFile(Context ctx, File f, String displayName, String mime) throws IOException {
        try (InputStream in = new FileInputStream(f)) {
            return saveStream(ctx, in, displayName, mime);
        }
    }

    /** Baja una dirección del propio servidor (con la clave en la cabecera) y la guarda en Descargas. Devuelve el nombre final. */
    public static String fromServer(Context ctx, String url, String token, String contentDisposition, String mime) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        try {
            c.setConnectTimeout(10_000);
            c.setReadTimeout(120_000);
            c.setRequestProperty("Authorization", "Bearer " + token);
            int code = c.getResponseCode();
            if (code != 200) {
                throw new IOException("el servidor respondió " + code);
            }
            String cd = c.getHeaderField("Content-Disposition");
            String type = c.getContentType();
            if (type != null && type.contains(";")) {
                type = type.substring(0, type.indexOf(';')).trim();
            }
            String name = safeName(URLUtil.guessFileName(url, cd != null ? cd : contentDisposition, type != null ? type : mime), "kernel-descarga");
            try (InputStream in = c.getInputStream()) {
                return saveStream(ctx, in, name, type != null ? type : mime);
            }
        } finally {
            c.disconnect();
        }
    }
}
