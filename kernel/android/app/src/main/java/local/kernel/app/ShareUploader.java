package local.kernel.app;

import android.content.ContentResolver;
import android.content.Context;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.provider.OpenableColumns;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** «Compartir → Kernel»: sube las imágenes compartidas como referencias (mismo camino que arrastrarlas en la interfaz) y extrae los enlaces. */
public final class ShareUploader {
    private ShareUploader() {}

    private static final Pattern LINK = Pattern.compile("https?://[^\\s<>\"']+");
    public static final int MAX_IMAGES = 50;
    public static final int MAX_LINKS = 20;

    /** Las imágenes que trae un ACTION_SEND / ACTION_SEND_MULTIPLE. */
    @SuppressWarnings("deprecation")
    public static List<Uri> imageUris(Intent intent) {
        List<Uri> out = new ArrayList<>();
        if (Intent.ACTION_SEND.equals(intent.getAction())) {
            Uri u = Build.VERSION.SDK_INT >= 33 ? intent.getParcelableExtra(Intent.EXTRA_STREAM, Uri.class) : (Uri) intent.getParcelableExtra(Intent.EXTRA_STREAM);
            if (u != null) {
                out.add(u);
            }
        } else if (Intent.ACTION_SEND_MULTIPLE.equals(intent.getAction())) {
            ArrayList<Uri> list = Build.VERSION.SDK_INT >= 33 ? intent.getParcelableArrayListExtra(Intent.EXTRA_STREAM, Uri.class) : intent.<Uri>getParcelableArrayListExtra(Intent.EXTRA_STREAM);
            if (list != null) {
                out.addAll(list);
            }
        }
        return out.size() > MAX_IMAGES ? new ArrayList<>(out.subList(0, MAX_IMAGES)) : out;
    }

    /** Los enlaces http(s) que haya en el texto compartido (sin repetidos), separados por espacios. */
    public static String links(Intent intent) {
        StringBuilder text = new StringBuilder();
        for (String key : new String[]{Intent.EXTRA_TEXT, Intent.EXTRA_SUBJECT}) {
            CharSequence cs = intent.getCharSequenceExtra(key);
            if (cs != null) {
                text.append(' ').append(cs.length() > 2048 ? cs.subSequence(0, 2048) : cs);
            }
        }
        Set<String> found = new LinkedHashSet<>();
        Matcher m = LINK.matcher(text);
        while (m.find() && found.size() < MAX_LINKS) {
            found.add(m.group());
        }
        return String.join(" ", found);
    }

    /** El conjunto activo de la interfaz: `localStorage['kernel.ui.dataset']` guarda un JSON ("nombre"), y evaluateJavascript devuelve ESO como texto JSON. Si algo no cuadra, «default». */
    public static String datasetFromJs(String js) {
        try {
            if (js == null || js.equals("null")) {
                return "default";
            }
            String inner = new JSONArray("[" + js + "]").getString(0);
            String name = new JSONArray("[" + inner + "]").getString(0);
            return datasetOrDefault(name);
        } catch (Exception e) {
            return "default";
        }
    }

    private static String datasetOrDefault(String name) {
        return name != null && name.matches("[A-Za-z0-9_-]{1,40}") ? name : "default";     // las mismas reglas que el servidor para el nombre de un conjunto
    }

    private static String displayName(ContentResolver cr, Uri uri) {
        try (Cursor c = cr.query(uri, new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (c != null && c.moveToFirst() && !c.isNull(0)) {
                return c.getString(0);
            }
        } catch (RuntimeException ignored) {
            // el proveedor no da nombre: se usa uno genérico
        }
        return "imagen-compartida";
    }

    /** Sube UNA imagen. 201 = nueva, 200 = ya estaba (duplicado). Cualquier otra cosa es un error con el motivo que dio el servidor. */
    public static int upload(Context ctx, Uri uri, String baseUrl, String token, String dataset) throws IOException {
        ContentResolver cr = ctx.getContentResolver();
        String mime = cr.getType(uri);
        String name = Downloads.safeName(displayName(cr, uri), "imagen-compartida");
        HttpURLConnection c = (HttpURLConnection) new URL(baseUrl + "/api/datasets/" + datasetOrDefault(dataset) + "/items").openConnection();
        try {
            c.setRequestMethod("POST");
            c.setDoOutput(true);
            c.setChunkedStreamingMode(64 * 1024);
            c.setConnectTimeout(10_000);
            c.setReadTimeout(120_000);
            c.setRequestProperty("Authorization", "Bearer " + token);
            c.setRequestProperty("X-Kernel", "1");
            c.setRequestProperty("Content-Type", mime == null ? "application/octet-stream" : mime);
            c.setRequestProperty("X-Filename", Uri.encode(name));
            c.setRequestProperty("X-License", Uri.encode("sin verificar"));      // algo compartido desde otra app no es «propia» hasta que lo confirmes en Referencias
            c.setRequestProperty("X-Origin", Uri.encode("compartida"));
            try (InputStream in = cr.openInputStream(uri); OutputStream out = c.getOutputStream()) {
                if (in == null) {
                    throw new IOException("no pude leer la imagen compartida");
                }
                byte[] buf = new byte[64 * 1024];
                int n;
                while ((n = in.read(buf)) > 0) {
                    out.write(buf, 0, n);
                }
            }
            int code = c.getResponseCode();
            if (code == 200 || code == 201) {
                return code;
            }
            String why = "HTTP " + code;
            try (InputStream err = c.getErrorStream()) {
                if (err != null) {
                    java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream();     // InputStream.readAllBytes() no existe antes de Android 13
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
            throw new IOException(why);
        } finally {
            c.disconnect();
        }
    }
}
