package local.kernel.app;

import android.app.Activity;
import android.app.Instrumentation;
import android.content.ClipData;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.database.Cursor;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.net.Uri;
import android.os.Environment;
import android.os.SystemClock;
import android.provider.MediaStore;
import android.view.InputDevice;
import android.view.MotionEvent;

import androidx.test.platform.app.InstrumentationRegistry;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

/** Herramientas de las pruebas instrumentadas: esperas, HTTP contra el servidor de la app, JavaScript en el WebView, capturas y archivos de Descargas. */
final class TestSupport {
    private TestSupport() {}

    static final String TAG = "KernelTest";

    static Context target() {
        return InstrumentationRegistry.getInstrumentation().getTargetContext();
    }

    /** Respuesta HTTP simple. */
    static final class Resp {
        final int code;
        final String body;

        Resp(int code, String body) {
            this.code = code;
            this.body = body;
        }

        JSONObject json() throws JSONException {
            return new JSONObject(body);
        }

        @Override
        public String toString() {
            return code + " " + (body.length() > 300 ? body.substring(0, 300) + "…" : body);
        }
    }

    interface Check {
        boolean ok() throws Exception;
    }

    /** Espera hasta que se cumpla la condición; si no, falla con el mensaje (y lo último que se vio del servidor). */
    static void waitUntil(String what, long timeoutMs, Check c) throws Exception {
        long end = SystemClock.elapsedRealtime() + timeoutMs;
        Throwable last = null;
        while (SystemClock.elapsedRealtime() < end) {
            try {
                if (c.ok()) {
                    return;
                }
            } catch (Exception e) {
                last = e;
            }
            Thread.sleep(300);
        }
        KernelState.Snapshot s = KernelState.get();
        throw new AssertionError("no se cumplió en " + timeoutMs / 1000 + " s: " + what + " (servidor: " + s.state + (s.error != null ? ", " + s.error : "") + (last != null ? "; último error: " + last : "") + ")");
    }

    /** El servidor de Python listo y escuchando (la primera vez Chaquopy desempaqueta todo y Python importa NumPy y SciPy: puede tardar un par de minutos en un emulador). */
    static KernelState.Snapshot waitReady(long timeoutMs) throws Exception {
        long end = SystemClock.elapsedRealtime() + timeoutMs;
        while (SystemClock.elapsedRealtime() < end) {
            KernelState.Snapshot s = KernelState.get();
            if (s.ready()) {
                return s;
            }
            if (s.finished()) {
                throw new AssertionError("el servidor terminó antes de estar listo: " + s.state + " — " + s.error);
            }
            Thread.sleep(300);
        }
        throw new AssertionError("el servidor no estuvo listo en " + timeoutMs / 1000 + " s (estado: " + KernelState.get().state + ")");
    }

    static Resp http(String method, String url, String token, byte[] body, String contentType) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        try {
            c.setRequestMethod(method);
            c.setConnectTimeout(10_000);
            c.setReadTimeout(120_000);
            if (token != null) {
                c.setRequestProperty("Authorization", "Bearer " + token);
            }
            if (!"GET".equals(method)) {
                c.setRequestProperty("X-Kernel", "1");
            }
            if (body != null) {
                c.setDoOutput(true);
                c.setRequestProperty("Content-Type", contentType == null ? "application/json" : contentType);
                try (OutputStream o = c.getOutputStream()) {
                    o.write(body);
                }
            }
            int code = c.getResponseCode();
            InputStream in = code >= 400 ? c.getErrorStream() : c.getInputStream();
            return new Resp(code, in == null ? "" : readAll(in));
        } finally {
            c.disconnect();
        }
    }

    static Resp get(KernelState.Snapshot s, String path, boolean withToken) throws IOException {
        return http("GET", s.baseUrl() + path, withToken ? s.token : null, null, null);
    }

    static Resp postJson(KernelState.Snapshot s, String path, JSONObject body) throws IOException {
        return http("POST", s.baseUrl() + path, s.token, body.toString().getBytes("UTF-8"), "application/json");
    }

    static String readAll(InputStream in) throws IOException {
        ByteArrayOutputStream bo = new ByteArrayOutputStream();
        byte[] buf = new byte[16 * 1024];
        int n;
        while ((n = in.read(buf)) > 0) {
            bo.write(buf, 0, n);
        }
        return bo.toString("UTF-8");
    }

    /** Lanza un trabajo y espera a que termine bien; devuelve su resultado. */
    static JSONObject runJob(KernelState.Snapshot s, String kind, JSONObject params, long timeoutMs) throws Exception {
        Resp r = postJson(s, "/api/jobs", new JSONObject().put("kind", kind).put("params", params).put("title", "prueba instrumentada"));
        if (r.code != 202) {
            throw new AssertionError("no se pudo lanzar el trabajo «" + kind + "»: " + r);
        }
        final String id = r.json().getString("id");
        final JSONObject[] last = new JSONObject[1];
        waitUntil("el trabajo «" + kind + "» (" + id + ") termine", timeoutMs, () -> {
            last[0] = get(s, "/api/jobs/" + id, true).json();
            String st = last[0].getString("status");
            return st.equals("done") || st.equals("failed") || st.equals("cancelled") || st.equals("interrupted");
        });
        if (!"done".equals(last[0].getString("status"))) {
            throw new AssertionError("el trabajo «" + kind + "» no terminó bien: " + last[0].optString("status") + " — " + last[0].optString("error", last[0].optString("message")));
        }
        return last[0].getJSONObject("result");
    }

    // ───────────────────────── WebView
    /** Evalúa JavaScript en la página y devuelve el valor como texto JSON (los textos vienen entre comillas). */
    static String js(MainActivity a, String code) throws Exception {
        final CountDownLatch latch = new CountDownLatch(1);
        final AtomicReference<String> out = new AtomicReference<>();
        InstrumentationRegistry.getInstrumentation().runOnMainSync(() -> a.webView().evaluateJavascript(code, v -> {
            out.set(v);
            latch.countDown();
        }));
        if (!latch.await(30, TimeUnit.SECONDS)) {
            throw new AssertionError("el WebView no contestó al JavaScript: " + code);
        }
        return out.get();
    }

    static boolean jsTrue(MainActivity a, String code) throws Exception {
        return "true".equals(js(a, code));
    }

    // ───────────────────────── tocar la pantalla y contestar el selector de imágenes
    /** Un toque de verdad (con gesto de la persona) en el centro del elemento que devuelve la expresión de JavaScript. */
    static void tap(MainActivity a, String element) throws Exception {
        js(a, "(function(){var e=" + element + ";e.scrollIntoView({block:'center'});return 0})()");
        Thread.sleep(600);
        JSONArray r = new JSONArray(js(a, "(function(){var b=(" + element + ").getBoundingClientRect();return [b.left+b.width/2,b.top+b.height/2,window.devicePixelRatio]})()"));
        final int[] loc = new int[2];
        Instrumentation inst = InstrumentationRegistry.getInstrumentation();
        inst.runOnMainSync(() -> a.webView().getLocationOnScreen(loc));
        float x = loc[0] + (float) (r.getDouble(0) * r.getDouble(2));
        float y = loc[1] + (float) (r.getDouble(1) * r.getDouble(2));
        long t = SystemClock.uptimeMillis();
        MotionEvent down = MotionEvent.obtain(t, t, MotionEvent.ACTION_DOWN, x, y, 0);
        MotionEvent up = MotionEvent.obtain(t, t + 60, MotionEvent.ACTION_UP, x, y, 0);
        down.setSource(InputDevice.SOURCE_TOUCHSCREEN);
        up.setSource(InputDevice.SOURCE_TOUCHSCREEN);
        inst.sendPointerSync(down);
        inst.sendPointerSync(up);
        down.recycle();
        up.recycle();
    }

    /** Contesta el próximo selector de archivos/imágenes que abra la app con estas fotos, como lo haría la galería. */
    static final class Picker extends Instrumentation.ActivityMonitor {
        private final List<Uri> uris;
        private volatile Intent asked;

        Picker(List<Uri> uris) {
            this.uris = uris;
        }

        Intent asked() {
            return asked;
        }

        @Override
        public Instrumentation.ActivityResult onStartActivity(Intent intent) {
            if (Intent.ACTION_MAIN.equals(intent.getAction())) {
                return null;                                   // la propia pantalla principal
            }
            asked = intent;
            Intent data = new Intent().addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            if (uris.size() == 1) {
                data.setData(uris.get(0));                     // así contesta una galería cuando se elige UNA
            } else {
                ClipData clip = ClipData.newRawUri("imagenes", uris.get(0));
                for (int i = 1; i < uris.size(); i++) {
                    clip.addItem(new ClipData.Item(uris.get(i)));
                }
                data.setClipData(clip);                        // y así cuando se eligen VARIAS
            }
            return new Instrumentation.ActivityResult(Activity.RESULT_OK, data);
        }

        void stop() {
            InstrumentationRegistry.getInstrumentation().removeMonitor(this);
        }
    }

    static Picker answerPicker(List<Uri> uris) {
        Picker p = new Picker(uris);
        InstrumentationRegistry.getInstrumentation().addMonitor(p);
        return p;
    }

    // ───────────────────────── capturas y archivos
    /** Captura de pantalla real del emulador, guardada en Descargas (de ahí la baja el flujo con `adb pull`). */
    static void screenshot(String name) throws Exception {
        Bitmap bmp = InstrumentationRegistry.getInstrumentation().getUiAutomation().takeScreenshot();
        if (bmp == null) {
            throw new AssertionError("no se pudo capturar la pantalla");
        }
        ByteArrayOutputStream bo = new ByteArrayOutputStream();
        bmp.compress(Bitmap.CompressFormat.PNG, 100, bo);
        Downloads.saveStream(target(), new java.io.ByteArrayInputStream(bo.toByteArray()), "kernel-ci-" + name + ".png", "image/png");
    }

    /** Un PNG de colores sólidos y un círculo: lo que dejaría una galería. */
    static byte[] png(int bg, int fg, int side) {
        Bitmap bmp = Bitmap.createBitmap(side, side, Bitmap.Config.ARGB_8888);
        Canvas cv = new Canvas(bmp);
        cv.drawColor(bg);
        Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        p.setColor(fg);
        cv.drawCircle(side / 2f, side / 2f, side / 3f, p);
        p.setColor(Color.argb(255, 30, 30, 30));
        cv.drawRect(side / 8f, side * 0.8f, side * 0.9f, side * 0.88f, p);
        ByteArrayOutputStream bo = new ByteArrayOutputStream();
        bmp.compress(Bitmap.CompressFormat.PNG, 100, bo);
        return bo.toByteArray();
    }

    /** Guarda el PNG en Imágenes (MediaStore) como lo haría la galería y devuelve su Uri content://. */
    static Uri insertImage(String displayName, byte[] png) throws IOException {
        ContentResolver cr = target().getContentResolver();
        ContentValues v = new ContentValues();
        v.put(MediaStore.Images.Media.DISPLAY_NAME, displayName);
        v.put(MediaStore.Images.Media.MIME_TYPE, "image/png");
        v.put(MediaStore.Images.Media.RELATIVE_PATH, Environment.DIRECTORY_PICTURES + "/KernelPrueba");
        Uri uri = cr.insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, v);
        if (uri == null) {
            throw new IOException("MediaStore no creó la imagen de prueba");
        }
        try (OutputStream out = cr.openOutputStream(uri)) {
            out.write(png);
        }
        return uri;
    }

    /** Busca en Descargas, entre lo que guardó esta app, un archivo cuyo nombre cumpla `like` (patrón SQL). Devuelve su Uri o null. */
    static Uri findInDownloads(String like) {
        ContentResolver cr = target().getContentResolver();
        try (Cursor c = cr.query(MediaStore.Downloads.EXTERNAL_CONTENT_URI, new String[]{MediaStore.Downloads._ID}, MediaStore.Downloads.DISPLAY_NAME + " LIKE ?", new String[]{like},
                MediaStore.Downloads._ID + " DESC")) {
            if (c != null && c.moveToFirst()) {
                return android.content.ContentUris.withAppendedId(MediaStore.Downloads.EXTERNAL_CONTENT_URI, c.getLong(0));
            }
        }
        return null;
    }
}
