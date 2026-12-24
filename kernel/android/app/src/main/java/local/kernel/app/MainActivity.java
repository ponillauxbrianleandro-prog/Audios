package local.kernel.app;

import android.Manifest;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.ConsoleMessage;
import android.webkit.CookieManager;
import android.webkit.JavascriptInterface;
import android.webkit.PermissionRequest;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.List;
import java.util.Locale;

/**
 * La app: un WebView sobre la interfaz web de Kernel, que sirve el Python de {@link KernelService} en 127.0.0.1.
 * Además hace lo que el navegador no puede: elegir archivos, guardar en Descargas, recibir «Compartir → Kernel», respaldar y restaurar los datos.
 */
public class MainActivity extends Activity {
    private static final String TAG = "KernelMain";
    private static final int REQ_FILE = 1;
    private static final int REQ_RESTORE = 2;
    private static final int REQ_NOTIFICATIONS = 3;

    private final Handler ui = new Handler(Looper.getMainLooper());
    private FrameLayout root;
    private WebView webView;
    private LinearLayout loadingBox;
    private TextView loadingDetail;
    private LinearLayout errorBox;
    private TextView errorTitle;
    private TextView errorText;
    private Button reopenButton;
    private Button retryButton;

    private String loadedBase;                    // dirección con la que está cargado el WebView (cambia si el servidor vuelve a arrancar en otro puerto)
    private ValueCallback<Uri[]> fileCallback;
    private volatile Intent pendingShare;
    private long waitingSince;
    private long lastLoadMs;                      // para no reintentar la carga más de una vez cada 1,5 s
    private boolean ticking;
    private volatile boolean pageReady;           // la interfaz ya cargó entera desde `loadedBase`

    // ───────────────────────────────────────── ciclo de vida
    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        buildUi();
        askNotificationPermissionOnce();
        waitingSince = System.currentTimeMillis();
        KernelState.Snapshot before = KernelState.get();
        if (before.finished() || "idle".equals(before.state)) {
            KernelState.set(KernelState.of("starting"));          // un «cerrado» viejo de una corrida anterior no tiene que mostrarse como error mientras arranca el servicio nuevo
        }
        KernelService.start(this);
        handleIntent(getIntent());
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        if (KernelState.get().finished()) {                 // tocó el ícono con el servidor cerrado: quiere usar la app
            reopenServer();
        }
        handleIntent(intent);
    }

    @Override
    protected void onResume() {
        super.onResume();
        ticking = true;
        ui.removeCallbacks(tick);
        ui.post(tick);
    }

    @Override
    protected void onPause() {
        ticking = false;
        ui.removeCallbacks(tick);
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        ui.removeCallbacksAndMessages(null);
        if (fileCallback != null) {
            fileCallback.onReceiveValue(null);
            fileCallback = null;
        }
        if (webView != null) {
            root.removeView(webView);
            webView.destroy();
            webView = null;
        }
        super.onDestroy();
    }

    @Override
    public void onBackPressed() {
        if (webView != null && webView.canGoBack()) {
            webView.goBack();
        } else {
            moveTaskToBack(true);                           // no cierra el servidor: se sale con «Cerrar Kernel»
        }
    }

    /** Para las pruebas instrumentadas. */
    public WebView webView() {
        return webView;
    }

    /** Para las pruebas instrumentadas: la interfaz ya cargó entera desde el servidor. */
    public boolean pageReady() {
        return pageReady;
    }

    // ───────────────────────────────────────── estado del servidor → pantalla
    private final Runnable tick = new Runnable() {
        @Override
        public void run() {
            if (!ticking) {
                return;
            }
            onTick();
            ui.postDelayed(this, 400);
        }
    };

    private void onTick() {
        KernelState.Snapshot s = KernelState.get();
        if (s.ready()) {
            errorBox.setVisibility(View.GONE);
            long now = System.currentTimeMillis();
            if (webView != null && !s.baseUrl().equals(loadedBase) && now - lastLoadMs > 1500) {
                loadedBase = s.baseUrl();
                lastLoadMs = now;
                pageReady = false;
                webView.loadUrl(s.baseUrl() + "/?token=" + s.token);          // la clave viaja en la dirección solo esta vez: el servidor la cambia por una cookie y la saca de la barra
            } else if (pageReady) {
                loadingBox.setVisibility(View.GONE);
                deliverPendingShare(s);
            }
        } else if (s.finished()) {
            showError(s);
        } else if (!"stopping".equals(s.state)) {
            long secs = (System.currentTimeMillis() - waitingSince) / 1000;
            loadingBox.setVisibility(View.VISIBLE);
            errorBox.setVisibility(View.GONE);
            loadingDetail.setText(getString(R.string.loading_first) + "\n" + getString(R.string.loading_seconds, (int) secs));
        }
    }

    private void showError(KernelState.Snapshot s) {
        loadingBox.setVisibility(View.GONE);
        errorBox.setVisibility(View.VISIBLE);
        boolean failed = "failed".equals(s.state);
        errorTitle.setText(failed ? R.string.error_title : R.string.error_stopped_title);
        StringBuilder sb = new StringBuilder();
        if (failed) {
            sb.append(s.error == null ? "?" : s.error);
            if (s.pageSize > 4096 || (s.pageSize == 0 && pageSizeNow() > 4096)) {
                sb.append("\n\n").append(getString(R.string.error_page_hint, Math.max(s.pageSize, pageSizeNow())));
            }
        } else {
            sb.append(getString(R.string.error_stopped_text));
        }
        errorText.setText(sb.toString());
        reopenButton.setVisibility(failed ? View.GONE : View.VISIBLE);
        retryButton.setVisibility(failed ? View.VISIBLE : View.GONE);
    }

    private static int pageSizeNow() {
        try {
            return (int) android.system.Os.sysconf(android.system.OsConstants._SC_PAGESIZE);
        } catch (Throwable t) {
            return 0;
        }
    }

    private void reopenServer() {
        loadedBase = null;
        pageReady = false;
        waitingSince = System.currentTimeMillis();
        KernelState.set(KernelState.of("starting"));
        loadingBox.setVisibility(View.VISIBLE);
        errorBox.setVisibility(View.GONE);
        KernelService.start(this);
    }

    // ───────────────────────────────────────── armado de la pantalla
    private int dp(int v) {
        return Math.round(TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, getResources().getDisplayMetrics()));
    }

    private TextView text(CharSequence t, int sp, boolean bold, int color) {
        TextView tv = new TextView(this);
        tv.setText(t);
        tv.setTextSize(TypedValue.COMPLEX_UNIT_SP, sp);
        tv.setTextColor(color);
        tv.setGravity(Gravity.CENTER_HORIZONTAL);
        if (bold) {
            tv.setTypeface(Typeface.DEFAULT_BOLD);
        }
        return tv;
    }

    private Button button(int label, View.OnClickListener l) {
        Button b = new Button(this);
        b.setText(label);
        b.setAllCaps(false);
        b.setOnClickListener(l);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.topMargin = dp(8);
        b.setLayoutParams(lp);
        return b;
    }

    private LinearLayout panel() {
        LinearLayout p = new LinearLayout(this);
        p.setOrientation(LinearLayout.VERTICAL);
        p.setGravity(Gravity.CENTER);
        p.setPadding(dp(28), dp(28), dp(28), dp(28));
        p.setBackgroundColor(getColor(R.color.surface));
        p.setClickable(true);                                 // que los toques no pasen al WebView de abajo
        return p;
    }

    private void buildUi() {
        int ink = getColor(R.color.ink);
        root = new FrameLayout(this);
        root.setBackgroundColor(getColor(R.color.surface));
        webView = createWebView();
        root.addView(webView, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        loadingBox = panel();
        ProgressBar pb = new ProgressBar(this);
        pb.setIndeterminate(true);
        loadingBox.addView(pb);
        TextView title = text(getString(R.string.loading_title), 20, true, ink);
        title.setPadding(0, dp(16), 0, dp(8));
        loadingBox.addView(title);
        loadingDetail = text("", 14, false, (ink & 0x00FFFFFF) | 0xB3000000);
        loadingBox.addView(loadingDetail);
        root.addView(loadingBox, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        errorBox = panel();
        errorTitle = text(getString(R.string.error_title), 20, true, ink);
        errorTitle.setPadding(0, 0, 0, dp(12));
        errorBox.addView(errorTitle);
        errorText = text("", 12, false, ink);
        errorText.setTypeface(Typeface.MONOSPACE);
        errorText.setGravity(Gravity.START);
        errorText.setTextIsSelectable(true);
        errorBox.addView(errorText);
        reopenButton = button(R.string.action_reopen, v -> reopenServer());
        retryButton = button(R.string.action_retry, v -> reopenServer());
        errorBox.addView(reopenButton);
        errorBox.addView(retryButton);
        errorBox.addView(button(R.string.action_share_log, v -> shareLog()));
        errorBox.addView(button(R.string.action_quit, v -> finishAndRemoveTask()));
        errorBox.setVisibility(View.GONE);
        root.addView(errorBox, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        setContentView(root);
    }

    private WebView createWebView() {
        WebView wv = new WebView(this);
        wv.setBackgroundColor(getColor(R.color.surface));
        WebSettings ws = wv.getSettings();
        ws.setJavaScriptEnabled(true);
        ws.setDomStorageEnabled(true);
        ws.setAllowFileAccess(false);
        ws.setAllowContentAccess(false);
        ws.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        ws.setSupportMultipleWindows(false);
        ws.setBuiltInZoomControls(false);
        ws.setUserAgentString(ws.getUserAgentString() + " KernelApp/" + versionName());
        CookieManager.getInstance().setAcceptCookie(true);
        wv.addJavascriptInterface(new Bridge(), "KernelAndroid");
        wv.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                if (isOurs(u)) {
                    return false;
                }
                openExternal(u);
                return true;
            }

            @Override
            public void onPageFinished(WebView v, String url) {
                if (url != null && isOurs(Uri.parse(url))) {
                    pageReady = loadedBase != null;                  // si la carga falló, onReceivedError ya dejó loadedBase en null y el próximo tick reintenta
                    if (pageReady) {
                        loadingBox.setVisibility(View.GONE);
                    }
                }
            }

            @Override
            public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
                if (r.isForMainFrame()) {
                    Log.w(TAG, "error al cargar la interfaz: " + e.getErrorCode() + " " + e.getDescription());
                    loadedBase = null;                       // el próximo tick lo reintenta
                    pageReady = false;
                }
            }

            @Override
            public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d) {
                Log.e(TAG, "el proceso de dibujo del WebView terminó (colapso: " + d.didCrash() + "): lo reconstruyo");
                rebuildWebView();
                return true;
            }
        });
        wv.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb, FileChooserParams params) {
                if (fileCallback != null) {
                    fileCallback.onReceiveValue(null);
                }
                fileCallback = cb;
                try {
                    startActivityForResult(params.createIntent(), REQ_FILE);
                } catch (ActivityNotFoundException e) {
                    fileCallback = null;
                    return false;
                }
                return true;
            }

            @Override
            public boolean onConsoleMessage(ConsoleMessage m) {
                Log.println(m.messageLevel() == ConsoleMessage.MessageLevel.ERROR ? Log.ERROR : Log.INFO, "KernelWeb", m.message() + " (" + m.sourceId() + ":" + m.lineNumber() + ")");
                return true;
            }

            @Override
            public void onPermissionRequest(PermissionRequest request) {
                request.deny();                              // la interfaz no necesita cámara ni micrófono
            }
        });
        wv.setDownloadListener((url, userAgent, contentDisposition, mimeType, length) -> download(url, contentDisposition, mimeType));
        return wv;
    }

    private void rebuildWebView() {
        ui.post(() -> {
            if (webView != null) {
                root.removeView(webView);
                webView.destroy();
            }
            webView = createWebView();
            root.addView(webView, 0, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
            loadedBase = null;
            pageReady = false;
        });
    }

    private String versionName() {
        try {
            return getPackageManager().getPackageInfo(getPackageName(), 0).versionName;
        } catch (PackageManager.NameNotFoundException e) {
            return "?";
        }
    }

    /** Solo el propio servidor de la app (http://127.0.0.1:PUERTO) recibe la clave: cualquier otra dirección se abre afuera o se rechaza. Público para las pruebas instrumentadas. */
    public static boolean isOurs(Uri u) {
        return u != null && "http".equals(u.getScheme()) && "127.0.0.1".equals(u.getHost()) && u.getPort() == KernelState.get().port;
    }

    private void openExternal(Uri u) {
        String scheme = u.getScheme();
        if (!"http".equals(scheme) && !"https".equals(scheme) && !"mailto".equals(scheme)) {
            return;
        }
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, u));
        } catch (ActivityNotFoundException e) {
            toast(getString(R.string.toast_no_browser));
        }
    }

    // ───────────────────────────────────────── permisos
    private void askNotificationPermissionOnce() {
        if (Build.VERSION.SDK_INT < 33 || checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED) {
            return;
        }
        SharedPreferences p = getSharedPreferences("kernel", Context.MODE_PRIVATE);
        if (p.getBoolean("asked_notifications", false)) {
            return;
        }
        p.edit().putBoolean("asked_notifications", true).apply();
        requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, REQ_NOTIFICATIONS);
    }

    // ───────────────────────────────────────── archivos: elegir, descargar, compartir
    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQ_FILE) {
            ValueCallback<Uri[]> cb = fileCallback;
            fileCallback = null;
            if (cb != null) {
                cb.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(resultCode, data));
            }
        } else if (requestCode == REQ_RESTORE && resultCode == RESULT_OK && data != null && data.getData() != null) {
            restoreFrom(data.getData());
        }
    }

    private void download(String url, String contentDisposition, String mime) {
        Uri u = Uri.parse(url);
        final KernelState.Snapshot s = KernelState.get();
        if (!isOurs(u) || !s.ready()) {
            toast(getString(R.string.toast_download_failed, "?"));
            return;
        }
        new Thread(() -> {
            try {
                String name = Downloads.fromServer(this, url, s.token, contentDisposition, mime);
                ui.post(() -> toast(getString(R.string.toast_saved_downloads, name)));
            } catch (IOException | RuntimeException e) {
                Log.w(TAG, "descarga fallida", e);
                ui.post(() -> toast(getString(R.string.toast_download_failed, String.valueOf(e.getMessage()))));
            }
        }, "kernel-download").start();
    }

    private void handleIntent(Intent intent) {
        if (intent == null) {
            return;
        }
        String a = intent.getAction();
        if (Intent.ACTION_SEND.equals(a) || Intent.ACTION_SEND_MULTIPLE.equals(a)) {
            pendingShare = intent;                           // se entrega apenas el servidor esté listo
            // Para que girar la pantalla o volver no lo repita: la pantalla queda con el mismo intent que tiene al abrirla desde el ícono (acción MAIN, categoría LAUNCHER,
            // esta clase). Igual a ese, y no un MAIN pelado, porque las pruebas instrumentadas reconocen su pantalla por el intent (`filterEquals`) y, si cambia,
            // dejan de ver cuándo se cierra («Activity never becomes requested state DESTROYED»).
            setIntent(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER).setClass(this, MainActivity.class));
        }
    }

    private void deliverPendingShare(final KernelState.Snapshot s) {
        final Intent it = pendingShare;
        if (it == null || webView == null) {
            return;
        }
        pendingShare = null;
        // el conjunto de referencias que la persona tiene abierto en la interfaz (si no se puede leer, «default»)
        webView.evaluateJavascript("(function(){try{return localStorage.getItem('kernel.ui.dataset')}catch(e){return null}})()",
                value -> uploadShared(it, s, ShareUploader.datasetFromJs(value)));
    }

    private void uploadShared(final Intent it, final KernelState.Snapshot s, final String dataset) {
        new Thread(() -> {
            List<Uri> uris = ShareUploader.imageUris(it);
            String links = ShareUploader.links(it);
            int added = 0;
            String error = null;
            for (Uri u : uris) {
                try {
                    if (ShareUploader.upload(this, u, s.baseUrl(), s.token, dataset) == 201) {
                        added++;
                    }
                } catch (IOException | RuntimeException e) {
                    Log.w(TAG, "no se pudo subir lo compartido", e);
                    error = e.getMessage();
                }
            }
            final int n = added;
            final String err = error;
            ui.post(() -> {
                if (err != null) {
                    toast(getString(R.string.toast_shared_failed, err));
                }
                if (webView != null) {
                    // la interfaz muestra el aviso y refresca las referencias (ver consumeShare en app.js)
                    webView.loadUrl(s.baseUrl() + "/?shared=" + n + (links.isEmpty() ? "" : "&share_links=" + Uri.encode(links)) + "#/produce");
                }
            });
        }, "kernel-share").start();
    }

    // ───────────────────────────────────────── respaldo, restauración, registro (los llama la interfaz por KernelAndroid)
    /** Público para las pruebas instrumentadas: arma el respaldo y lo deja en Descargas. Devuelve el nombre final. */
    public String backupNow() throws Exception {
        File dir = new File(getCacheDir(), "respaldos");
        dir.mkdirs();
        JSONObject r = new JSONObject(Py.module().callAttr("backup", dir.getAbsolutePath()).toString());
        File zip = new File(r.getString("path"));
        try {
            return Downloads.saveFile(this, zip, r.getString("name"), "application/zip");
        } finally {
            //noinspection ResultOfMethodCallIgnored
            zip.delete();
        }
    }

    private void backup() {
        toast(getString(R.string.toast_backup_working));
        new Thread(() -> {
            try {
                String name = backupNow();
                ui.post(() -> toast(getString(R.string.toast_backup_done, name)));
            } catch (Exception e) {
                Log.w(TAG, "respaldo fallido", e);
                ui.post(() -> toast(getString(R.string.toast_backup_failed, String.valueOf(e.getMessage()))));
            }
        }, "kernel-backup").start();
    }

    private void pickRestore() {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        i.addCategory(Intent.CATEGORY_OPENABLE);
        i.setType("*/*");
        i.putExtra(Intent.EXTRA_MIME_TYPES, new String[]{"application/zip", "application/x-zip-compressed", "application/octet-stream"});
        i.putExtra(Intent.EXTRA_TITLE, getString(R.string.restore_picker_title));
        try {
            startActivityForResult(i, REQ_RESTORE);
        } catch (ActivityNotFoundException e) {
            toast(getString(R.string.toast_restore_failed, "no hay un selector de archivos"));
        }
    }

    /** Público para las pruebas instrumentadas: restaura desde un zip local. Devuelve el JSON de kernel_ai.android.restore(). */
    public String restoreZip(File zip) {
        return Py.module().callAttr("restore", zip.getAbsolutePath()).toString();
    }

    private void restoreFrom(Uri uri) {
        toast(getString(R.string.toast_restore_working));
        new Thread(() -> {
            File tmp = new File(getCacheDir(), "restaurar.zip");
            try {
                try (InputStream in = getContentResolver().openInputStream(uri); OutputStream out = new FileOutputStream(tmp)) {
                    if (in == null) {
                        throw new IOException("no pude abrir el archivo");
                    }
                    byte[] buf = new byte[64 * 1024];
                    int n;
                    while ((n = in.read(buf)) > 0) {
                        out.write(buf, 0, n);
                    }
                }
                JSONObject r = new JSONObject(restoreZip(tmp));
                if (r.has("error")) {
                    ui.post(() -> toast(getString(R.string.toast_restore_failed, r.optString("error"))));
                } else {
                    ui.post(() -> {
                        toast(getString(R.string.toast_restore_done, r.optInt("restored"), r.optInt("kept_existing")));
                        if (webView != null) {
                            webView.reload();
                        }
                    });
                }
            } catch (Exception e) {
                Log.w(TAG, "restauración fallida", e);
                ui.post(() -> toast(getString(R.string.toast_restore_failed, String.valueOf(e.getMessage()))));
            } finally {
                //noinspection ResultOfMethodCallIgnored
                tmp.delete();
            }
        }, "kernel-restore").start();
    }

    private String deviceInfo() {
        StringBuilder sb = new StringBuilder();
        sb.append(Build.MANUFACTURER).append(' ').append(Build.MODEL).append(" · Android ").append(Build.VERSION.RELEASE).append(" (API ").append(Build.VERSION.SDK_INT).append(")");
        sb.append(" · ABI ").append(Build.SUPPORTED_ABIS.length > 0 ? Build.SUPPORTED_ABIS[0] : "?");
        sb.append(" · app ").append(versionName());
        try {
            sb.append(" · WebView ").append(WebView.getCurrentWebViewPackage().versionName);
        } catch (Throwable t) {
            sb.append(" · WebView ?");
        }
        return sb.toString();
    }

    /** Público para las pruebas instrumentadas: el final del registro del servidor (sin la clave) con los datos del teléfono arriba. */
    public String logText() {
        return Py.module().callAttr("log_text", deviceInfo()).toString();
    }

    private void shareLog() {
        new Thread(() -> {
            try {
                String text = logText();
                String stamp = new SimpleDateFormat("yyyyMMdd-HHmmss", Locale.ROOT).format(new Date());
                File f = new File(getCacheDir(), "registro.txt");
                try (OutputStream out = new FileOutputStream(f)) {
                    out.write(text.getBytes("UTF-8"));
                }
                String saved = Downloads.saveFile(this, f, "kernel-registro-" + stamp + ".txt", "text/plain");
                //noinspection ResultOfMethodCallIgnored
                f.delete();
                final String tail = text.length() > 40_000 ? text.substring(text.length() - 40_000) : text;
                ui.post(() -> {
                    toast(getString(R.string.toast_log_saved, saved));
                    Intent send = new Intent(Intent.ACTION_SEND).setType("text/plain");
                    send.putExtra(Intent.EXTRA_SUBJECT, getString(R.string.share_log_subject));
                    send.putExtra(Intent.EXTRA_TEXT, tail);
                    startActivity(Intent.createChooser(send, getString(R.string.share_log_chooser)));
                });
            } catch (Exception e) {
                Log.w(TAG, "no pude armar el registro", e);
                ui.post(() -> toast(String.valueOf(e.getMessage())));
            }
        }, "kernel-log").start();
    }

    private void toast(String msg) {
        Toast.makeText(this, msg, Toast.LENGTH_LONG).show();
    }

    /** Lo que la interfaz web ve como `window.KernelAndroid` (solo existe dentro de la app). Todo corre en segundo plano o en el hilo de la interfaz. */
    private final class Bridge {
        @JavascriptInterface
        public String info() {
            KernelState.Snapshot s = KernelState.get();
            try {
                return new JSONObject().put("app", "android").put("version", versionName()).put("python", s.python).put("pageSize", s.pageSize)
                        .put("kernel", s.version).put("busy", s.busy).toString();
            } catch (Exception e) {
                return "{\"app\":\"android\"}";
            }
        }

        @JavascriptInterface
        public void backup() {
            ui.post(MainActivity.this::backup);
        }

        @JavascriptInterface
        public void restore() {
            ui.post(MainActivity.this::pickRestore);
        }

        @JavascriptInterface
        public void shareLog() {
            ui.post(MainActivity.this::shareLog);
        }

        @JavascriptInterface
        public void quit() {
            ui.post(() -> {
                KernelService.stop(MainActivity.this);
                finishAndRemoveTask();
            });
        }
    }
}
