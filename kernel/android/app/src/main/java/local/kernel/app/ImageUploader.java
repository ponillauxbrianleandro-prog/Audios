package local.kernel.app;

import android.content.ContentResolver;
import android.content.Context;
import android.database.Cursor;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.ImageDecoder;
import android.net.Uri;
import android.provider.OpenableColumns;
import android.util.Size;

import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/**
 * Sube UNA imagen del teléfono (de la galería o de «Compartir») al servidor de la app. Lo que Kernel no sabe leer (HEIC o AVIF, que usan muchos teléfonos) o es
 * demasiado grande se convierte antes a JPEG (PNG si tiene transparencia), con la rotación de la cámara ya aplicada. El archivo original del teléfono no se toca.
 */
final class ImageUploader {
    private ImageUploader() {}

    static final long MAX_DIRECT_BYTES = 20L * 1024 * 1024;       // el servidor acepta 25 MB de fábrica (se puede bajar en Ajustes: por eso también se reintenta si dice «demasiado grande»)
    static final long MAX_DIRECT_PIXELS = 40_000_000L;
    static final int MAX_SIDE = 4096;
    /** Los formatos que Kernel lee tal cual (los de Pillow dentro de la app). */
    private static final Set<String> READABLE = new HashSet<>(Arrays.asList("image/jpeg", "image/png", "image/webp", "image/gif", "image/bmp", "image/x-ms-bmp"));

    /** 201 = imagen nueva; 200 = ya estaba (no se duplica). */
    static int upload(Context ctx, Uri uri, String url, String token, Map<String, String> headers) throws IOException {
        ContentResolver cr = ctx.getContentResolver();
        String mime = cr.getType(uri);
        mime = mime == null ? "" : mime.toLowerCase(Locale.ROOT);
        String name = displayName(cr, uri);
        if (!needsConversion(cr, uri, mime)) {
            try (InputStream in = cr.openInputStream(uri)) {
                if (in == null) {
                    throw new IOException("no pude abrir la imagen");
                }
                int code = post(url, token, headers, name, mime, in);
                if (code != 413) {
                    return code;                                     // 200 o 201 (lo demás ya salió como IOException)
                }
            }
        }
        Converted c = convert(cr, uri);
        String base = name.replaceFirst("\\.[A-Za-z0-9]{2,5}$", "");
        int code = post(url, token, headers, base + (c.png ? ".png" : ".jpg"), c.png ? "image/png" : "image/jpeg", new ByteArrayInputStream(c.data));
        if (code == 413) {
            throw new IOException("la imagen pesa más que el límite de Ajustes, incluso reducida");
        }
        return code;
    }

    static String displayName(ContentResolver cr, Uri uri) {
        try (Cursor c = cr.query(uri, new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (c != null && c.moveToFirst() && !c.isNull(0)) {
                return Downloads.safeName(c.getString(0), "imagen");
            }
        } catch (RuntimeException ignored) {
            // el proveedor no da nombre: se usa uno genérico
        }
        return "imagen";
    }

    private static long sizeOf(ContentResolver cr, Uri uri) {
        try (Cursor c = cr.query(uri, new String[]{OpenableColumns.SIZE}, null, null, null)) {
            if (c != null && c.moveToFirst() && !c.isNull(0)) {
                return c.getLong(0);
            }
        } catch (RuntimeException ignored) {
            // sin tamaño: si el servidor dice que es demasiado grande, se convierte
        }
        return 0;
    }

    private static boolean needsConversion(ContentResolver cr, Uri uri, String mime) {
        if (!READABLE.contains(mime) || sizeOf(cr, uri) > MAX_DIRECT_BYTES) {
            return true;
        }
        BitmapFactory.Options o = new BitmapFactory.Options();
        o.inJustDecodeBounds = true;                               // solo las medidas, sin cargar los píxeles
        try (InputStream in = cr.openInputStream(uri)) {
            BitmapFactory.decodeStream(in, null, o);
        } catch (IOException | RuntimeException e) {
            return false;                                          // que lo diga el servidor con su mensaje
        }
        return o.outWidth > 0 && (long) o.outWidth * o.outHeight > MAX_DIRECT_PIXELS;
    }

    private static final class Converted {
        final byte[] data;
        final boolean png;

        Converted(byte[] data, boolean png) {
            this.data = data;
            this.png = png;
        }
    }

    private static Converted convert(ContentResolver cr, Uri uri) throws IOException {
        Bitmap bmp;
        try {
            bmp = ImageDecoder.decodeBitmap(ImageDecoder.createSource(cr, uri), (decoder, info, source) -> {      // aplica la rotación EXIF sola
                Size s = info.getSize();
                int side = Math.max(s.getWidth(), s.getHeight());
                if (side > MAX_SIDE) {
                    float k = MAX_SIDE / (float) side;
                    decoder.setTargetSize(Math.max(1, Math.round(s.getWidth() * k)), Math.max(1, Math.round(s.getHeight() * k)));
                }
                decoder.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE);
            });
        } catch (IOException | RuntimeException e) {
            throw new IOException("no es una imagen que pueda leer (" + e.getClass().getSimpleName() + ")", e);
        }
        try {
            if (bmp.hasAlpha()) {
                byte[] png = compress(bmp, Bitmap.CompressFormat.PNG);
                if (png.length <= MAX_DIRECT_BYTES) {
                    return new Converted(png, true);
                }
            }
            return new Converted(compress(bmp, Bitmap.CompressFormat.JPEG), false);
        } finally {
            bmp.recycle();
        }
    }

    private static byte[] compress(Bitmap bmp, Bitmap.CompressFormat format) throws IOException {
        ByteArrayOutputStream bo = new ByteArrayOutputStream();
        if (!bmp.compress(format, 95, bo)) {
            throw new IOException("no pude convertir la imagen");
        }
        return bo.toByteArray();
    }

    /** POST del archivo crudo. Devuelve 200, 201 o 413; cualquier otra respuesta es una IOException con el motivo que dio el servidor. */
    private static int post(String url, String token, Map<String, String> headers, String name, String mime, InputStream body) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        try {
            c.setRequestMethod("POST");
            c.setDoOutput(true);
            c.setChunkedStreamingMode(64 * 1024);
            c.setConnectTimeout(10_000);
            c.setReadTimeout(180_000);
            c.setRequestProperty("Authorization", "Bearer " + token);
            c.setRequestProperty("X-Kernel", "1");
            c.setRequestProperty("Content-Type", mime.isEmpty() ? "application/octet-stream" : mime);
            c.setRequestProperty("X-Filename", Uri.encode(name));
            for (Map.Entry<String, String> h : headers.entrySet()) {
                c.setRequestProperty(h.getKey(), Uri.encode(h.getValue()));
            }
            try (OutputStream out = c.getOutputStream()) {
                byte[] buf = new byte[64 * 1024];
                int n;
                while ((n = body.read(buf)) > 0) {
                    out.write(buf, 0, n);
                }
            }
            int code = c.getResponseCode();
            if (code == 200 || code == 201 || code == 413) {
                return code;
            }
            throw new IOException(reason(c, code));
        } finally {
            c.disconnect();
        }
    }

    private static String reason(HttpURLConnection c, int code) {
        String why = "HTTP " + code;
        try (InputStream err = c.getErrorStream()) {
            if (err != null) {
                ByteArrayOutputStream bo = new ByteArrayOutputStream();     // InputStream.readAllBytes() no existe antes de Android 13
                byte[] eb = new byte[4096];
                int en;
                while ((en = err.read(eb)) > 0 && bo.size() < 65536) {
                    bo.write(eb, 0, en);
                }
                why = new JSONObject(bo.toString("UTF-8")).optString("error", why);
            }
        } catch (Exception ignored) {
            // sin detalle: queda el código
        }
        return why;
    }
}
