package local.kernel.app;

import android.app.Activity;
import android.graphics.Bitmap;
import android.graphics.Rect;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.PixelCopy;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.PermissionRequest;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;

/**
 * Visor de video en sitios seguros (los de {@code research/confiables.py}; cualquier otra página no se abre).
 * No descarga nada, no abre ventanas nuevas y no da permisos. «Tomar cuadro» copia lo que se ve en pantalla, Kernel mide sus rasgos y lo descarta.
 * Un video protegido puede verse negro al copiarlo: eso lo decide el sitio y acá no se intenta saltear.
 */
public class VisorActivity extends Activity {
    static final String EXTRA_URL = "url";
    private static final String TAG = "KernelVisor";
    private final Handler ui = new Handler(Looper.getMainLooper());
    private WebView web;
    private TextView aviso;

    /** Pública para las pruebas instrumentadas. */
    public static boolean permitido(Uri u) {
        return u != null && "https".equals(u.getScheme()) && Py.module().callAttr("sitio_permitido", u.toString()).toBoolean();
    }

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        String url = getIntent().getStringExtra(EXTRA_URL);
        if (url == null || !permitido(Uri.parse(url))) {
            finish();
            return;
        }
        LinearLayout caja = new LinearLayout(this);
        caja.setOrientation(LinearLayout.VERTICAL);
        LinearLayout barra = new LinearLayout(this);
        Button tomar = new Button(this);
        tomar.setText("Tomar cuadro");
        tomar.setAllCaps(false);
        tomar.setOnClickListener(v -> tomarCuadro());
        Button cerrar = new Button(this);
        cerrar.setText("Cerrar");
        cerrar.setAllCaps(false);
        cerrar.setOnClickListener(v -> finish());
        aviso = new TextView(this);
        aviso.setPadding(16, 0, 16, 0);
        barra.addView(tomar);
        barra.addView(cerrar);
        barra.addView(aviso);
        caja.addView(barra);
        web = new WebView(this);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);                          // los reproductores no andan sin esto
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setSupportMultipleWindows(false);
        s.setJavaScriptCanOpenWindowsAutomatically(false);
        s.setGeolocationEnabled(false);
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                if (permitido(r.getUrl())) {
                    return false;
                }
                aviso.setText("Bloqueado: no es un sitio seguro (" + r.getUrl().getHost() + ")");
                return true;
            }

            @Override
            public void onPageStarted(WebView v, String u, Bitmap icono) {
                if (!u.startsWith("about:") && !permitido(Uri.parse(u))) {
                    v.stopLoading();
                    v.loadUrl("about:blank");
                }
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onPermissionRequest(PermissionRequest request) {
                request.deny();
            }
        });
        caja.addView(web, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));
        setContentView(caja);
        web.loadUrl(url);
    }

    private void tomarCuadro() {
        if (web == null || web.getWidth() < 16 || web.getUrl() == null) {
            return;
        }
        if (Build.VERSION.SDK_INT < 26) {
            aviso.setText("Tomar cuadros necesita Android 8 o más nuevo");
            return;
        }
        final String url = web.getUrl();
        int[] xy = new int[2];
        web.getLocationInWindow(xy);
        final Bitmap bmp = Bitmap.createBitmap(web.getWidth(), web.getHeight(), Bitmap.Config.ARGB_8888);
        Rect r = new Rect(xy[0], xy[1], xy[0] + web.getWidth(), xy[1] + web.getHeight());
        PixelCopy.request(getWindow(), r, bmp, resultado -> {
            if (resultado != PixelCopy.SUCCESS) {
                aviso.setText("No se pudo copiar la pantalla");
                return;
            }
            new Thread(() -> {
                ByteArrayOutputStream png = new ByteArrayOutputStream();
                bmp.compress(Bitmap.CompressFormat.PNG, 100, png);
                bmp.recycle();
                String texto;
                try {
                    JSONObject o = new JSONObject(Py.module().callAttr("visor_cuadro", url, png.toByteArray()).toString());
                    texto = o.has("error") ? o.getString("error") : o.getString("motivo");
                } catch (Exception e) {
                    Log.w(TAG, "no se pudo anotar el cuadro", e);
                    texto = "No se pudo anotar el cuadro";
                }
                final String final_ = texto;
                ui.post(() -> aviso.setText(final_));
            }, "kernel-visor").start();
        }, ui);
    }

    @Override
    public void onBackPressed() {
        if (web != null && web.canGoBack()) {
            web.goBack();
        } else {
            super.onBackPressed();
        }
    }

    @Override
    protected void onDestroy() {
        if (web != null) {
            ((ViewGroup) web.getParent()).removeView(web);
            web.destroy();
            web = null;
        }
        super.onDestroy();
    }
}
