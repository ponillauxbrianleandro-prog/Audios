package local.kernel.app;

import static androidx.test.platform.app.InstrumentationRegistry.getInstrumentation;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;
import static org.junit.Assume.assumeTrue;

import android.content.Intent;
import android.net.Uri;
import android.util.Log;

import androidx.test.core.app.ActivityScenario;
import androidx.test.ext.junit.runners.AndroidJUnit4;

import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.After;
import org.junit.Before;
import org.junit.FixMethodOrder;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.junit.runners.MethodSorters;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.net.InetSocketAddress;
import java.net.NetworkInterface;
import java.net.Socket;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Enumeration;
import java.util.concurrent.atomic.AtomicReference;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/**
 * La app de verdad, en un emulador: arranca Python (Chaquopy), levanta el servidor, muestra la interfaz en el WebView y hace lo que el navegador no puede
 * (compartir, descargar a «Descargas», respaldar, restaurar, cerrar y volver a abrir). Corre todo en el proceso de la app, en orden (el servidor se arranca una sola vez).
 */
@RunWith(AndroidJUnit4.class)
@FixMethodOrder(MethodSorters.NAME_ASCENDING)
public class KernelAppTest {
    private static final long BOOT_MS = 300_000;          // el servidor de Python (la primera vez Chaquopy desempaqueta todo)
    private static final long PAGE_MS = 120_000;          // la interfaz en el WebView, con el servidor ya listo
    private ActivityScenario<MainActivity> scenario;
    private final AtomicReference<MainActivity> activityRef = new AtomicReference<>();

    // La actividad se abre en CADA prueba: el corredor de AndroidX cierra todas las actividades abiertas al empezar cada prueba («Finishing activity»),
    // así que una abierta en @BeforeClass ya estaría destruida para la segunda. El servidor (KernelService) sí sigue vivo entre pruebas: es del proceso.
    @Before
    public void abrirLaApp() throws Exception {
        scenario = ActivityScenario.launch(MainActivity.class);
        scenario.onActivity(activityRef::set);
        TestSupport.waitReady(BOOT_MS);
    }

    @After
    public void cerrar() {
        if (scenario != null) {
            scenario.close();
            scenario = null;
        }
    }

    private MainActivity activity() {
        try {
            scenario.onActivity(activityRef::set);
        } catch (NullPointerException destruida) {          // ActivityScenario: «Cannot run onActivity since Activity has been destroyed already»
            throw new AssertionError("la pantalla principal se cerró antes de tiempo (" + destruida.getMessage() + "): la prueba falla ya, sin esperar");
        }
        return activityRef.get();
    }

    private void waitForPage() throws Exception {
        TestSupport.waitUntil("la interfaz cargue en el WebView", PAGE_MS, () -> activity().pageReady());
    }

    // ───────────────────────────────────────────── 1. el servidor
    @Test
    public void t01_elServidorLocalContestaSoloConLaClave() throws Exception {
        KernelState.Snapshot s = TestSupport.waitReady(BOOT_MS);
        assertTrue("puerto", s.port > 1024);
        assertTrue("clave", s.token != null && s.token.length() >= 16);
        assertTrue("Python 3.10 (el de Chaquopy para SciPy)", s.python != null && s.python.startsWith("3.10"));
        TestSupport.Resp sin = TestSupport.get(s, "/api/status", false);
        assertEquals("sin clave tiene que dar 401: " + sin, 401, sin.code);
        TestSupport.Resp mala = TestSupport.http("GET", s.baseUrl() + "/api/status", "clave-equivocada", null, null);
        assertEquals("con una clave equivocada tiene que dar 401: " + mala, 401, mala.code);
        TestSupport.Resp con = TestSupport.get(s, "/api/status", true);
        assertEquals("con la clave tiene que dar 200: " + con, 200, con.code);
        JSONObject st = con.json();
        assertEquals("kernel", st.getString("app"));
        assertFalse("la app no abre la red local", st.getBoolean("lan_active"));
        Log.i(TestSupport.TAG, "estado: " + st);
    }

    @Test
    public void t02_elServidorSoloEscuchaEnLoopback() throws Exception {
        KernelState.Snapshot s = TestSupport.waitReady(BOOT_MS);
        try (Socket ok = new Socket()) {                                  // control: por 127.0.0.1 SÍ se conecta (si esto fallara, la prueba de abajo no probaría nada)
            ok.connect(new InetSocketAddress("127.0.0.1", s.port), 3000);
        }
        int probadas = 0;
        Enumeration<NetworkInterface> interfaces = NetworkInterface.getNetworkInterfaces();
        for (NetworkInterface ni : interfaces == null ? new ArrayList<NetworkInterface>() : Collections.list(interfaces)) {
            if (ni.isLoopback() || !ni.isUp()) {
                continue;
            }
            for (java.net.InetAddress a : Collections.list(ni.getInetAddresses())) {
                if (!(a instanceof java.net.Inet4Address)) {
                    continue;
                }
                probadas++;
                try (Socket sock = new Socket()) {
                    sock.connect(new InetSocketAddress(a, s.port), 2000);
                    throw new AssertionError("el servidor aceptó una conexión por " + a.getHostAddress() + ": no puede escuchar fuera de 127.0.0.1");
                } catch (java.io.IOException esperado) {
                    // rechazada o sin respuesta: lo correcto
                }
            }
        }
        Log.i(TestSupport.TAG, "direcciones no locales probadas: " + probadas);
        assumeTrue("el emulador no tiene ninguna interfaz de red no local para probar", probadas > 0);
    }

    // ───────────────────────────────────────────── 2. la interfaz en el WebView
    @Test
    public void t03_laInterfazSeCargaEnElWebView() throws Exception {
        waitForPage();
        MainActivity a = activity();
        TestSupport.waitUntil("el marco de la interfaz se muestre", 60_000, () -> TestSupport.jsTrue(a, "!!document.querySelector('#shell') && !document.querySelector('#shell').hidden"));
        String h1 = TestSupport.js(a, "(document.querySelector('main h1')||{}).textContent");
        Log.i(TestSupport.TAG, "título de la pantalla: " + h1);
        assertTrue("falta el título de Producción: " + h1, h1 != null && h1.length() > 2 && !h1.equals("null"));
        assertTrue("el puente KernelAndroid existe", TestSupport.jsTrue(a, "typeof window.KernelAndroid === 'object'"));
        String info = TestSupport.js(a, "window.KernelAndroid.info()");
        assertTrue("info() del puente: " + info, info.contains("android") && info.contains("3.10"));
        assertFalse("la clave no puede quedar en la dirección", TestSupport.jsTrue(a, "location.href.indexOf('token=') >= 0"));
        TestSupport.screenshot("01-produccion");
        TestSupport.js(a, "location.hash = '#/settings'; 0");
        TestSupport.waitUntil("aparezca la tarjeta de Android en Ajustes (con su botón de respaldo)", 30_000, () -> TestSupport.jsTrue(a, "!!document.getElementById('set-android-backup')"));
        assertFalse("en la app no hay tarjeta de red local", TestSupport.jsTrue(a, "!!document.getElementById('set-lan')"));
        Thread.sleep(1500);                                              // que termine el diagnóstico
        TestSupport.screenshot("02-ajustes");
        TestSupport.js(a, "location.hash = '#/produce'; 0");
    }

    @Test
    public void t04_elDiagnosticoDiceLaVerdadDelTelefono() throws Exception {
        KernelState.Snapshot s = TestSupport.waitReady(BOOT_MS);
        JSONObject d = TestSupport.get(s, "/api/doctor", true).json();
        JSONObject mods = d.getJSONObject("modules");
        for (String m : new String[]{"numpy", "scipy", "PIL", "starlette", "uvicorn"}) {
            assertTrue("falta el módulo " + m + ": " + mods, mods.optBoolean(m));
        }
        JSONObject caps = d.getJSONObject("capabilities");
        assertTrue("pintar", caps.getBoolean("pintar"));
        assertTrue("aprender estilos", caps.getBoolean("aprender_estilo"));
        assertFalse("sin PyTorch no se pueden entrenar redes: tiene que decirlo", caps.getBoolean("entrenar_redes"));
        assertFalse("sin Godot no se puede verificar un juego de Godot: tiene que decirlo", caps.getBoolean("verificar_godot"));
        assertFalse("sin Rojo/Lune no se puede verificar un juego de Roblox: tiene que decirlo", caps.getBoolean("verificar_roblox"));
        Log.i(TestSupport.TAG, "capacidades: " + caps + " · módulos: " + mods + " · página: " + s.pageSize);
    }

    // ───────────────────────────────────────────── 3. compartir desde otra app
    @Test
    public void t05_compartirUnaImagenLaAgregaComoReferencia() throws Exception {
        waitForPage();
        KernelState.Snapshot s = TestSupport.waitReady(BOOT_MS);
        int antes = TestSupport.get(s, "/api/datasets/default/items", true).json().getJSONArray("items").length();
        Uri uri = TestSupport.insertImage("kernel-prueba-compartir.png", TestSupport.png(0xFFE8D9B5, 0xFFB83A09, 256));
        Intent send = new Intent(Intent.ACTION_SEND).setType("image/png").putExtra(Intent.EXTRA_STREAM, uri)
                .setClassName(TestSupport.target().getPackageName(), MainActivity.class.getName()).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_GRANT_READ_URI_PERMISSION);
        TestSupport.target().startActivity(send);
        final int esperado = antes + 1;
        TestSupport.waitUntil("la imagen compartida aparezca como referencia (había " + antes + ")", 60_000, () -> TestSupport.get(s, "/api/datasets/default/items", true).json().getJSONArray("items").length() == esperado);
        JSONArray items = TestSupport.get(s, "/api/datasets/default/items", true).json().getJSONArray("items");
        JSONObject nuevo = items.getJSONObject(items.length() - 1);
        Log.i(TestSupport.TAG, "referencia nueva: " + nuevo);
        assertEquals("compartida", nuevo.optString("origin"));
        assertEquals("sin verificar", nuevo.optString("license"));
        MainActivity a = activity();
        TestSupport.waitUntil("la interfaz avise de lo compartido", 30_000, () -> TestSupport.jsTrue(a, "document.body.innerText.indexOf('referencia compartida') >= 0"));
        TestSupport.screenshot("03-compartido");

        // control negativo: compartir la MISMA imagen otra vez no suma una segunda referencia (el servidor la reconoce) y la interfaz lo dice
        TestSupport.target().startActivity(send);
        TestSupport.waitUntil("la interfaz diga que no hay nada nuevo", 60_000, () -> TestSupport.jsTrue(activity(), "document.body.innerText.indexOf('No se agregó nada nuevo') >= 0"));
        int despues = TestSupport.get(s, "/api/datasets/default/items", true).json().getJSONArray("items").length();
        assertEquals("compartir lo mismo dos veces no puede sumar dos referencias", esperado, despues);
    }

    // ───────────────────────────────────────────── 3b. elegir imágenes de la galería desde la interfaz
    @Test
    public void t06b_elegirUnaImagenEnElSelectorLaSube() throws Exception {
        elegirEnElSelector("kernel-galeria-una", 1);
    }

    @Test
    public void t06c_elegirVariasImagenesEnElSelectorLasSube() throws Exception {
        elegirEnElSelector("kernel-galeria-varias", 3);
    }

    /** Toca la zona de «agregar imágenes» como una persona, contesta el selector de Android con `n` fotos de la galería y espera verlas en el conjunto. */
    private void elegirEnElSelector(String nombre, int n) throws Exception {
        waitForPage();
        KernelState.Snapshot s = TestSupport.waitReady(BOOT_MS);
        MainActivity a = activity();
        TestSupport.js(a, "location.hash = '#/produce'; 0");
        TestSupport.waitUntil("aparezca la zona para agregar imágenes", 60_000, () -> TestSupport.jsTrue(a, "!!document.querySelector('label.drop input[type=file]')"));
        int antes = TestSupport.get(s, "/api/datasets/default/items", true).json().getJSONArray("items").length();
        ArrayList<Uri> fotos = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            // cada foto distinta (color y tamaño): el servidor descarta las repetidas
            fotos.add(TestSupport.insertImage(nombre + "-" + i + ".png", TestSupport.png(0xFF204060 + i * 0x1F1A05 + n * 0x00070B, 0xFFE0B040 - i * 0x0B0A09, 180 + i * 20 + n)));
        }
        TestSupport.Picker picker = TestSupport.answerPicker(fotos);
        try {
            TestSupport.tap(a, "document.querySelector('label.drop')");
            TestSupport.waitUntil("Android reciba el pedido del selector de imágenes", 30_000, () -> picker.asked() != null);
            Log.i(TestSupport.TAG, "selector pedido: " + picker.asked());
            final int esperado = antes + n;
            TestSupport.waitUntil("las " + n + " imágenes elegidas aparezcan en el conjunto (había " + antes + ")", 90_000,
                    () -> TestSupport.get(s, "/api/datasets/default/items", true).json().getJSONArray("items").length() == esperado);
            assertFalse("elegir imágenes no puede dejar la app en «sin conexión»", TestSupport.jsTrue(a, "!document.querySelector('#offline').hidden"));
        } finally {
            TestSupport.screenshot("03b-selector-" + n);
            picker.stop();
        }
    }

    @Test
    public void t06_losEnlacesYLosNombresCompartidosSeInterpretanBien() {
        Intent texto = new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, "mirá https://ejemplo.test/a.png y también http://otro.test/b?x=1&y=2 (https://ejemplo.test/a.png otra vez) ftp://no.test/c");
        assertEquals("https://ejemplo.test/a.png http://otro.test/b?x=1&y=2", ShareUploader.links(texto));
        assertEquals("sin enlaces no hay nada", "", ShareUploader.links(new Intent(Intent.ACTION_SEND).putExtra(Intent.EXTRA_TEXT, "hola")));
        assertEquals("mi-set", ShareUploader.datasetFromJs("\"\\\"mi-set\\\"\""));
        assertEquals("default", ShareUploader.datasetFromJs("null"));
        assertEquals("default", ShareUploader.datasetFromJs(null));
        assertEquals("un nombre con espacios no es válido", "default", ShareUploader.datasetFromJs("\"\\\"a b\\\"\""));
        assertEquals("una ruta no es un nombre de conjunto", "default", ShareUploader.datasetFromJs("\"\\\"../x\\\"\""));
        assertEquals("c_d.png", Downloads.safeName("a/b\\c:d.png", "x"));
        assertEquals("x", Downloads.safeName("..", "x"));
    }

    // ───────────────────────────────────────────── 4. descargas a «Descargas»
    @Test
    public void t07_unaDescargaDeLaInterfazTerminaEnLaCarpetaDescargas() throws Exception {
        waitForPage();
        KernelState.Snapshot s = TestSupport.waitReady(BOOT_MS);
        TestSupport.Resp ejemplos = TestSupport.postJson(s, "/api/datasets/default/examples", new JSONObject());           // las imágenes CC0 que trae Kernel (la primera es una pintura)
        assertEquals("agregar los ejemplos: " + ejemplos, 201, ejemplos.code);
        int seq = ejemplos.json().getJSONArray("items").getJSONObject(0).getJSONObject("item").getInt("seq");
        JSONObject fit = TestSupport.runJob(s, "fit", new JSONObject().put("name", "Prueba del emulador").put("mode", "painterly").put("seqs", new JSONArray().put(seq)), 240_000);
        String cid = fit.getJSONObject("capsule").getString("id");
        assertNotNull(cid);
        // lo que hace el botón «Exportar» de la interfaz: un enlace con `download` que el WebView entrega a la app
        MainActivity a = activity();
        TestSupport.js(a, "(function(){var l=document.createElement('a');l.href='/api/capsules/" + cid + "/export';l.download='';document.body.appendChild(l);l.click();l.remove();})(); 0");
        TestSupport.waitUntil("el estilo exportado aparezca en Descargas", 60_000, () -> TestSupport.findInDownloads("estilo-prueba-del-emulador%.kernel-style.txt") != null);
        Uri uri = TestSupport.findInDownloads("estilo-prueba-del-emulador%.kernel-style.txt");
        try (InputStream in = TestSupport.target().getContentResolver().openInputStream(uri)) {
            String text = TestSupport.readAll(in);
            assertTrue("el archivo bajado es el estilo (" + text.length() + " caracteres): " + text.substring(0, Math.min(120, text.length())), text.length() > 200 && text.contains("BEGIN KERNEL STYLE"));
        }
        // controles negativos: la clave solo se manda al servidor de la propia app (mismo esquema, dirección y puerto); a cualquier otra dirección, jamás
        assertTrue(MainActivity.isOurs(Uri.parse(s.baseUrl() + "/api/capsules")));
        assertFalse("otro puerto", MainActivity.isOurs(Uri.parse("http://127.0.0.1:" + (s.port + 1) + "/api/capsules")));
        assertFalse("otro nombre (localhost no es lo mismo)", MainActivity.isOurs(Uri.parse("http://localhost:" + s.port + "/")));
        assertFalse("otro servidor", MainActivity.isOurs(Uri.parse("http://ejemplo.test:" + s.port + "/")));
        assertFalse("https no es el servidor de la app", MainActivity.isOurs(Uri.parse("https://127.0.0.1:" + s.port + "/")));
        // y una descarga que falla se informa (no queda en silencio)
        boolean fallo = false;
        try {
            Downloads.fromServer(TestSupport.target(), "http://127.0.0.1:1/api/capsules/" + cid + "/export", s.token, null, null);
        } catch (java.io.IOException esperado) {
            fallo = true;
        }
        assertTrue("una dirección inalcanzable tiene que fallar, no quedar en silencio", fallo);
    }

    // ───────────────────────────────────────────── 5. respaldo y restauración
    @Test
    public void t08_respaldarYRestaurar() throws Exception {
        waitForPage();
        MainActivity a = activity();
        String name = a.backupNow();
        assertTrue("nombre del respaldo: " + name, name.startsWith("kernel-") && name.endsWith(".zip"));
        Uri uri = TestSupport.findInDownloads(name);
        assertNotNull("el respaldo no está en Descargas", uri);
        boolean tieneFicha = false;
        int entradas = 0;
        boolean sinClave = true;
        File copia = new File(TestSupport.target().getCacheDir(), "respaldo-de-prueba.zip");
        try (InputStream in = TestSupport.target().getContentResolver().openInputStream(uri); FileOutputStream out = new FileOutputStream(copia)) {
            byte[] buf = new byte[32 * 1024];
            int n;
            while ((n = in.read(buf)) > 0) {
                out.write(buf, 0, n);
            }
        }
        try (ZipInputStream z = new ZipInputStream(new java.io.FileInputStream(copia))) {
            ZipEntry e;
            while ((e = z.getNextEntry()) != null) {
                entradas++;
                String n = e.getName();
                tieneFicha |= n.endsWith("BACKUP.json");
                if (n.equals("token") || n.endsWith("/token") || n.endsWith("server.json") || n.contains("logs/")) {
                    sinClave = false;
                }
            }
        }
        assertTrue("el zip trae BACKUP.json", tieneFicha);
        assertTrue("el zip no puede llevar la clave ni el registro", sinClave);
        assertTrue("el zip tiene contenido (" + entradas + " entradas)", entradas > 3);
        // restaurar el mismo respaldo sobre los mismos datos: no pisa nada (todo «ya estaba»)
        JSONObject r = new JSONObject(a.restoreZip(copia));
        Log.i(TestSupport.TAG, "restaurar: " + r);
        assertFalse("restaurar un respaldo válido no puede dar error: " + r, r.has("error"));
        assertTrue("restaurar encima de lo mismo casi no agrega nada (un archivo temporal que se borró entre el respaldo y la restauración puede sumar uno): " + r, r.getInt("restored") <= 2);
        assertTrue("todo lo que ya estaba se conserva", r.getInt("kept_existing") > 0);
        // control negativo: algo que no es un respaldo da un error claro y no rompe nada
        File basura = new File(TestSupport.target().getCacheDir(), "no-es-un-respaldo.zip");
        try (FileOutputStream out = new FileOutputStream(basura)) {
            out.write("esto no es un zip".getBytes("UTF-8"));
        }
        JSONObject mal = new JSONObject(a.restoreZip(basura));
        assertTrue("un archivo que no es un respaldo tiene que dar error: " + mal, mal.has("error"));
        assertTrue("el servidor sigue vivo después de una restauración fallida", TestSupport.get(TestSupport.waitReady(BOOT_MS), "/api/status", true).code == 200);
        //noinspection ResultOfMethodCallIgnored
        copia.delete();
        //noinspection ResultOfMethodCallIgnored
        basura.delete();
        TestSupport.screenshot("04-despues-del-respaldo");
    }

    // ───────────────────────────────────────────── 6. registro (para pedir correcciones)
    @Test
    public void t09_elRegistroNoLlevaLaClave() throws Exception {
        KernelState.Snapshot s = TestSupport.waitReady(BOOT_MS);
        String log = activity().logText();
        assertTrue("el registro tiene contenido: " + log, log.length() > 20 && log.contains("Android"));
        assertFalse("el registro no puede contener la clave de acceso", log.contains(s.token));
    }

    // ───────────────────────────────────────────── 7. cerrar y volver a abrir (siempre al final: reinicia el servidor)
    @Test
    public void t99_cerrarYVolverAAbrirElServidor() throws Exception {
        KernelState.Snapshot antes = TestSupport.waitReady(BOOT_MS);
        KernelService.stop(TestSupport.target());
        TestSupport.waitUntil("el servidor se cierre", 60_000, () -> KernelState.get().finished());
        assertEquals("stopped", KernelState.get().state);
        boolean cerrado = false;
        try (Socket sock = new Socket()) {
            sock.connect(new InetSocketAddress("127.0.0.1", antes.port), 2000);
        } catch (java.io.IOException esperado) {
            cerrado = true;
        }
        assertTrue("con el servidor cerrado el puerto " + antes.port + " no puede aceptar conexiones", cerrado);
        // volver a abrir en el mismo proceso: tiene que arrancar de nuevo y conservar el puerto (así la interfaz no pierde lo que recuerda)
        getInstrumentation().runOnMainSync(() -> KernelService.start(TestSupport.target()));
        TestSupport.waitUntil("el servidor vuelva a estar listo", BOOT_MS, () -> KernelState.get().ready());
        KernelState.Snapshot despues = KernelState.get();
        assertEquals("el puerto se conserva entre cierres", antes.port, despues.port);
        assertEquals("la clave se conserva entre cierres", antes.token, despues.token);
        assertEquals(200, TestSupport.get(despues, "/api/status", true).code);
    }
}
