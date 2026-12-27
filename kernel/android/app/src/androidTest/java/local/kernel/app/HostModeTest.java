package local.kernel.app;

import static org.junit.Assume.assumeTrue;

import android.os.SystemClock;
import android.util.Log;

import androidx.test.core.app.ActivityScenario;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;

import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;

import java.util.concurrent.atomic.AtomicBoolean;

/**
 * «Modo anfitrión» para el flujo de CI: abre la app, espera al servidor y anuncia en el registro (`adb logcat -s KernelHost`) su puerto y su clave; después se queda
 * quieta hasta que el flujo la cierre (`adb shell am force-stop`). Así la prueba de humo por API y la de la interfaz (Playwright) corren desde el ejecutor, por
 * `adb forward`, contra el servidor REAL que corre dentro del emulador, con el mismo Python, NumPy y SciPy que va en el APK.
 * Solo se activa con `-e kernel.host 1`: en una corrida normal de pruebas se omite.
 */
@RunWith(AndroidJUnit4.class)
public class HostModeTest {
    @Test
    public void servirParaElFlujoDeCI() throws Exception {
        assumeTrue("modo anfitrión: se pide con -e kernel.host 1", "1".equals(InstrumentationRegistry.getArguments().getString("kernel.host")));
        long t0 = SystemClock.elapsedRealtime();
        ActivityScenario<MainActivity> sc = ActivityScenario.launch(MainActivity.class);
        try {
            KernelState.Snapshot s = TestSupport.waitReady(300_000);
            long readyMs = SystemClock.elapsedRealtime() - t0;
            // la interfaz también tiene que cargar en el WebView (si no, la app «anda» pero no se ve nada): se espera antes de anunciar
            final AtomicBoolean pagina = new AtomicBoolean(false);
            TestSupport.waitUntil("la interfaz cargue en el WebView", 120_000, () -> {
                try {
                    sc.onActivity(a -> pagina.set(a.pageReady()));
                } catch (NullPointerException destruida) {               // la pantalla se cerró: no tiene sentido seguir esperando
                    throw new AssertionError("la pantalla principal se cerró antes de tiempo: " + destruida.getMessage());
                }
                return pagina.get();
            });
            long pageMs = SystemClock.elapsedRealtime() - t0;
            // ready_ms: del lanzamiento de la app hasta que el servidor de Python contesta (con datos nuevos: incluye lo que Chaquopy desempaqueta la primera vez);
            // page_ms: hasta que la interfaz terminó de cargar en el WebView
            Log.i("KernelHost", "HOST " + new JSONObject().put("port", s.port).put("token", s.token).put("python", s.python).put("page_size", s.pageSize)
                    .put("ready_ms", readyMs).put("page_ms", pageMs));
            long end = SystemClock.elapsedRealtime() + 45 * 60_000L;
            while (SystemClock.elapsedRealtime() < end) {
                Thread.sleep(2000);
            }
        } finally {
            sc.close();
        }
    }
}
