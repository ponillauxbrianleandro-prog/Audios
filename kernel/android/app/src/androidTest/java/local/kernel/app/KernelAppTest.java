package local.kernel.app;

import static androidx.test.platform.app.InstrumentationRegistry.getInstrumentation;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;
import static org.junit.Assume.assumeTrue;

import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.provider.MediaStore;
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

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.net.InetSocketAddress;
import java.net.NetworkInterface;
import java.net.Socket;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Enumeration;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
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
        // la vista se carga aparte, después de mostrar el marco: se espera su título en vez de leerlo una sola vez
        TestSupport.waitUntil("la pantalla tenga su título", 60_000, () -> TestSupport.jsTrue(a, "!!(document.querySelector('main h1')||{}).textContent"));
        String h1 = TestSupport.js(a, "(document.querySelector('main h1')||{}).textContent");
        Log.i(TestSupport.TAG, "título de la pantalla: " + h1);
        assertTrue("la app abre en «Juego»: " + h1, h1 != null && h1.contains("Juego"));
        assertTrue("el puente KernelAndroid existe", TestSupport.jsTrue(a, "typeof window.KernelAndroid === 'object'"));
        String info = TestSupport.js(a, "window.KernelAndroid.info()");
        assertTrue("info() del puente: " + info, info.contains("android") && info.contains("3.10"));
        assertFalse("la clave no puede quedar en la dirección", TestSupport.jsTrue(a, "location.href.indexOf('token=') >= 0"));
        TestSupport.screenshot("01-inicio");
        TestSupport.js(a, "location.hash = '#/settings'; 0");
        TestSupport.waitUntil("aparezca la tarjeta de Android en Ajustes (con su botón de respaldo)", 30_000, () -> TestSupport.jsTrue(a, "!!document.getElementById('set-android-backup')"));
        assertFalse("en la app no hay tarjeta de red local", TestSupport.jsTrue(a, "!!document.getElementById('set-lan')"));
        Thread.sleep(1500);                                              // que termine el diagnóstico
        TestSupport.screenshot("02-ajustes");
        TestSupport.js(a, "location.hash = '#/produce'; 0");
    }

    @Test
    public void t03b_elVisorSoloAbreSitiosSeguros() throws Exception {
        TestSupport.waitReady(BOOT_MS);
        assertTrue(VisorActivity.permitido(Uri.parse("https://www.youtube.com/watch?v=x")));
        assertFalse(VisorActivity.permitido(Uri.parse("https://youtube.com.videos-gratis.example/")));
        assertFalse(VisorActivity.permitido(Uri.parse("http://www.youtube.com/")));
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

    /** Como contesta evaluateJavascript: el texto que devolvió la expresión, convertido otra vez a JSON. */
    private static String[] destino(String json) {
        return ShareUploader.shareTarget(org.json.JSONObject.quote(json));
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

    /** El `<input type=file multiple>` de la interfaz (lo usan, por ejemplo, «Importar estilo» y la versión web): antes, al elegir varias, no entregaba ninguna. */
    @Test
    public void t06d_elInputDeArchivosDelWebViewEntregaVarias() throws Exception {
        waitForPage();
        MainActivity a = activity();
        TestSupport.js(a, "(function(){window.__t06d=0;var i=document.createElement('input');i.type='file';i.multiple=true;i.accept='image/*';i.id='t06d';"
                + "var s=i.style;s.position='fixed';s.left='10px';s.top='90px';s.width='260px';s.height='90px';s.zIndex='99999';"
                + "i.addEventListener('change',function(){Promise.all([].slice.call(i.files).map(function(f){return f.arrayBuffer()}))"
                + ".then(function(l){window.__t06d=l.filter(function(b){return b.byteLength>0}).length})});document.body.appendChild(i);return 0})()");
        TestSupport.Picker picker = TestSupport.answerPicker(fotos("kernel-input", 3));
        try {
            TestSupport.tap(a, "document.getElementById('t06d')");
            TestSupport.waitUntil("Android reciba el pedido del selector", 30_000, () -> picker.asked() != null);
            Intent pedido = picker.asked();
            assertTrue("el selector tiene que dejar elegir varias: " + pedido, pedido.getBooleanExtra(Intent.EXTRA_ALLOW_MULTIPLE, false));
            TestSupport.waitUntil("las 3 lleguen a la página y se puedan leer", 60_000, () -> TestSupport.jsTrue(a, "window.__t06d === 3"));
        } finally {
            picker.stop();
            TestSupport.js(a, "(function(){var e=document.getElementById('t06d');e&&e.remove();return 0})()");
        }
    }

    /** «Mis personajes»: elegir varias de la galería, que queden numeradas; cerrar la galería sin elegir no rompe nada. */
    @Test
    public void t06e_agregarImagenesAUnPersonajeDesdeLaGaleria() throws Exception {
        waitForPage();
        KernelState.Snapshot s = TestSupport.waitReady(BOOT_MS);
        MainActivity a = activity();
        String cid = abrirPersonajeNuevo(s, a, "Galería");
        TestSupport.Picker nada = TestSupport.answerPicker(new ArrayList<>());
        try {
            TestSupport.tap(a, "document.getElementById('add-images')");
            TestSupport.waitUntil("Android reciba el pedido de la galería", 30_000, () -> nada.asked() != null);
            if (Build.VERSION.SDK_INT >= 33) {
                assertEquals("en Android 13+ se usa el selector de fotos", MediaStore.ACTION_PICK_IMAGES, nada.asked().getAction());
            }
        } finally {
            nada.stop();
        }
        Thread.sleep(2000);                                              // que la interfaz reciba el «no elegí nada» antes de volver a tocar
        TestSupport.Picker picker = TestSupport.answerPicker(fotos("kernel-personaje", 3));
        try {
            TestSupport.tap(a, "document.getElementById('add-images')");
            TestSupport.waitUntil("las 3 imágenes queden en el personaje", 90_000, () -> imagenes(s, cid).length() == 3);
            TestSupport.waitUntil("la ficha las muestre numeradas", 60_000, () -> TestSupport.jsTrue(a, "document.querySelectorAll('ul.thumbs button.thumb').length === 3"));
            TestSupport.waitUntil("la interfaz avise", 30_000, () -> TestSupport.jsTrue(a, "document.body.innerText.indexOf('Se agregaron 3 imágenes') >= 0"));
            TestSupport.screenshot("03c-personaje-galeria");
        } finally {
            picker.stop();
        }
    }

    /** HEIC es el formato de muchos teléfonos: Kernel no lo lee tal cual (control negativo), así que la app lo convierte antes de subirlo. */
    @Test
    public void t06f_unaFotoHeicSeConvierteAlSubirla() throws Exception {
        waitForPage();
        KernelState.Snapshot s = TestSupport.waitReady(BOOT_MS);
        MainActivity a = activity();
        String cid = abrirPersonajeNuevo(s, a, "Foto HEIC");
        byte[] heic = TestSupport.asset("dibujo.heic");
        TestSupport.Resp directo = TestSupport.http("POST", s.baseUrl() + "/api/characters/" + cid + "/images", s.token, heic, "image/heic");
        assertTrue("el servidor no lee HEIC tal cual: " + directo, directo.code >= 400);
        ArrayList<Uri> una = new ArrayList<>();
        una.add(TestSupport.insert("kernel-foto.heic", "image/heic", heic));
        TestSupport.Picker picker = TestSupport.answerPicker(una);
        try {
            TestSupport.tap(a, "document.getElementById('add-images')");
            TestSupport.waitUntil("la foto HEIC quede en el personaje", 90_000, () -> imagenes(s, cid).length() == 1);
            JSONObject img = imagenes(s, cid).getJSONObject(0);
            assertEquals("con sus medidas: " + img, 640, img.getInt("width"));
            assertEquals(900, img.getInt("height"));
        } finally {
            picker.stop();
        }
    }

    /** «Compartir → Kernel» con un personaje abierto: la imagen va a ese personaje, no a las referencias. */
    @Test
    public void t06g_compartirConUnPersonajeAbiertoSeLaAgrega() throws Exception {
        waitForPage();
        KernelState.Snapshot s = TestSupport.waitReady(BOOT_MS);
        MainActivity a = activity();
        String cid = abrirPersonajeNuevo(s, a, "Compartidas");
        int referencias = TestSupport.get(s, "/api/datasets/default/items", true).json().getJSONArray("items").length();
        Uri uri = TestSupport.insertImage("kernel-compartir-personaje.png", TestSupport.png(0xFF88AACC, 0xFF442211, 240));
        Intent send = new Intent(Intent.ACTION_SEND).setType("image/png").putExtra(Intent.EXTRA_STREAM, uri)
                .setClassName(TestSupport.target().getPackageName(), MainActivity.class.getName()).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_GRANT_READ_URI_PERMISSION);
        TestSupport.target().startActivity(send);
        TestSupport.waitUntil("la imagen compartida quede en el personaje", 90_000, () -> imagenes(s, cid).length() == 1);
        TestSupport.waitUntil("la interfaz lo diga", 30_000, () -> TestSupport.jsTrue(activity(), "document.body.innerText.indexOf('al personaje') >= 0"));
        assertEquals("no va a las referencias", referencias, TestSupport.get(s, "/api/datasets/default/items", true).json().getJSONArray("items").length());
    }

    private String abrirPersonajeNuevo(KernelState.Snapshot s, MainActivity a, String nombre) throws Exception {
        TestSupport.Resp r = TestSupport.postJson(s, "/api/characters", new JSONObject().put("name", nombre));
        assertEquals("crear el personaje: " + r, 201, r.code);
        String cid = r.json().getString("id");
        TestSupport.js(a, "location.hash = '#/characters/" + cid + "'; 0");
        TestSupport.waitUntil("se abra la ficha del personaje", 60_000, () -> TestSupport.jsTrue(a, "!!document.getElementById('add-images') && location.hash.indexOf('" + cid + "') >= 0"));
        return cid;
    }

    private static JSONArray imagenes(KernelState.Snapshot s, String cid) throws Exception {
        return TestSupport.get(s, "/api/characters/" + cid, true).json().getJSONArray("images");
    }

    /** n fotos distintas en la galería (color y tamaño): el servidor descarta las repetidas. */
    private static ArrayList<Uri> fotos(String nombre, int n) throws Exception {
        ArrayList<Uri> out = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            out.add(TestSupport.insertImage(nombre + "-" + i + ".png", TestSupport.png(0xFF305070 + i * 0x17130B + nombre.length() * 0x000913, 0xFFD0A030 - i * 0x0C0B07, 200 + i * 16)));
        }
        return out;
    }

    @Test
    public void t06_losEnlacesYLosNombresCompartidosSeInterpretanBien() {
        Intent texto = new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, "mirá https://ejemplo.test/a.png y también http://otro.test/b?x=1&y=2 (https://ejemplo.test/a.png otra vez) ftp://no.test/c");
        assertEquals("https://ejemplo.test/a.png http://otro.test/b?x=1&y=2", ShareUploader.links(texto));
        assertEquals("sin enlaces no hay nada", "", ShareUploader.links(new Intent(Intent.ACTION_SEND).putExtra(Intent.EXTRA_TEXT, "hola")));
        assertEquals("/api/datasets/mi-set/items", destino("{\"c\":null,\"d\":\"mi-set\"}")[0]);
        assertEquals("/api/characters/c_0a1b2c3d/images", destino("{\"c\":\"c_0a1b2c3d\",\"d\":\"mi-set\"}")[0]);
        assertEquals("#/characters/c_0a1b2c3d", destino("{\"c\":\"c_0a1b2c3d\"}")[1]);
        assertEquals("/api/datasets/default/items", ShareUploader.shareTarget("null")[0]);
        assertEquals("/api/datasets/default/items", ShareUploader.shareTarget(null)[0]);
        assertEquals("un nombre con espacios no es válido", "/api/datasets/default/items", destino("{\"d\":\"a b\"}")[0]);
        assertEquals("una ruta no es un nombre de conjunto", "/api/datasets/default/items", destino("{\"c\":\"../x\",\"d\":\"../x\"}")[0]);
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

    // ───────────────────────────────────────────── 8. buscar actualización (la propia app hace de «versión nueva», anunciada desde el teléfono): NO instala nada
    @Test
    public void t10_laAppNoPideInstalarAplicacionesYBuscarActualizacionSoloAvisaYAbreLaPagina() throws Exception {
        waitForPage();
        MainActivity a = activity();
        Context ctx = TestSupport.target();
        PackageInfo info = ctx.getPackageManager().getPackageInfo(ctx.getPackageName(), PackageManager.GET_PERMISSIONS);
        List<String> pedidos = Arrays.asList(info.requestedPermissions == null ? new String[0] : info.requestedPermissions);
        assertFalse("Kernel no puede pedir instalar aplicaciones (es lo que marcan los escáneres de seguridad): " + pedidos, pedidos.contains("android.permission.REQUEST_INSTALL_PACKAGES"));
        // Android 14 lo confirma por su cuenta: sin el permiso declarado, preguntar si puede instalar aplicaciones tira SecurityException
        // («Need to declare android.permission.REQUEST_INSTALL_PACKAGES to call this api»). Si en otra versión contesta, la respuesta tiene que ser «no».
        boolean puedeInstalar;
        try {
            puedeInstalar = ctx.getPackageManager().canRequestPackageInstalls();
        } catch (SecurityException sinElPermiso) {
            puedeInstalar = false;
        }
        assertFalse("y no puede estar en condiciones de instalarlas", puedeInstalar);
        File propia = new File(ctx.getPackageCodePath());
        String huella = TestSupport.sha256(propia);
        TestSupport.Picker navegador = TestSupport.answerPicker(new ArrayList<>());           // atrapa lo que se abre (no abre el navegador de verdad)
        try (TestSupport.FakeReleases sitio = new TestSupport.FakeReleases(propia)) {
            UpdateCheck.base = sitio.base();
            UpdateCheck.page = sitio.base() + "pagina-de-descargas";
            sitio.publish(UpdateCheck.installedVersionCode(ctx) + 1, huella, propia.length());
            TestSupport.js(a, "location.hash = '#/settings'; 0");
            buscarActualizacion(a);
            assertTrue("muestra la huella publicada para que se pueda comprobar", TestSupport.jsTrue(activity(), "document.body.innerText.indexOf('" + huella.substring(0, 16) + "') >= 0"));
            TestSupport.tap(a, "document.getElementById('set-update-download')");
            TestSupport.waitUntil("se abra la página de descargas", 30_000, () -> navegador.asked() != null);
            assertEquals(Intent.ACTION_VIEW, navegador.asked().getAction());
            assertEquals(sitio.base() + "pagina-de-descargas", String.valueOf(navegador.asked().getData()));
            assertEquals(sitio.base() + "pagina-de-descargas", UpdateCheck.lastPageOpened);
            assertFalse("no bajó nada a la carpeta de la app", new File(ctx.getCacheDir(), "update").exists());

            // sin versión nueva: solo avisa que está al día (control negativo: no ofrece descargar)
            sitio.publish(UpdateCheck.installedVersionCode(ctx), huella, propia.length());
            // la tarjeta guarda su estado mientras la app sigue abierta y «hay una versión nueva» no ofrece volver a buscar: se la deja como al abrir la app,
            // por el mismo camino por el que el lado Java le avisa su estado (no se toca nada más de la pantalla)
            TestSupport.js(a, "window.__kernelUpdate({ state: 'idle' }); 0");
            TestSupport.js(a, "location.hash = '#/settings'; 0");
            TestSupport.waitUntil("Ajustes muestre el botón para buscar", 60_000, () -> TestSupport.jsTrue(activity(), "!!document.getElementById('set-update-check')"));
            TestSupport.tap(a, "document.getElementById('set-update-check')");
            TestSupport.waitUntil("avise que ya tiene la última versión", 60_000, () -> TestSupport.jsTrue(activity(), "document.body.innerText.indexOf('última versión') >= 0"));
            assertFalse("sin versión nueva no hay botón de descarga", TestSupport.jsTrue(activity(), "!!document.getElementById('set-update-download')"));
        } finally {
            navegador.stop();
            UpdateCheck.base = UpdateCheck.RELEASE_BASE;
            UpdateCheck.page = UpdateCheck.RELEASE_PAGE;
        }
    }

    // ───────────────────────────────────────────── 9. «Enviar informe»: un zip con lo necesario, SIN tus imágenes ni la clave, y la hoja de «Compartir»
    @Test
    public void t11_enviarInformeArmaUnZipSinLaClaveNiTusImagenesYAbreCompartir() throws Exception {
        waitForPage();
        MainActivity a = activity();
        KernelState.Snapshot s = TestSupport.waitReady(BOOT_MS);
        byte[] foto = TestSupport.png(0xFF3366CC, 0xFFCC3322, 160);                   // la imagen de la persona: es justo lo que NO tiene que viajar
        TestSupport.Resp pers = TestSupport.postJson(s, "/api/characters", new JSONObject().put("name", "Informe de prueba"));
        assertEquals("se creó el personaje: " + pers, 201, pers.code);
        String cid = pers.json().getString("id");
        TestSupport.Resp subida = TestSupport.http("POST", s.baseUrl() + "/api/characters/" + cid + "/images", s.token, foto, "image/png");
        assertTrue("se subió la imagen: " + subida, subida.code == 201 || subida.code == 200);

        TestSupport.Picker hoja = TestSupport.answerPicker(new ArrayList<>());             // atrapa la hoja de «Compartir» (no abre ninguna aplicación de verdad)
        try {
            TestSupport.js(a, "location.hash = '#/settings'; 0");
            TestSupport.waitUntil("Ajustes muestre «Enviar informe»", 60_000, () -> TestSupport.jsTrue(activity(), "!!document.getElementById('set-android-report')"));
            TestSupport.tap(a, "document.getElementById('set-android-report')");
            TestSupport.waitUntil("se abra la hoja de compartir", 120_000, () -> hoja.asked() != null);
            Intent chooser = hoja.asked();
            assertEquals(Intent.ACTION_CHOOSER, chooser.getAction());
            Intent envio = chooser.getParcelableExtra(Intent.EXTRA_INTENT);
            assertNotNull("la hoja de compartir lleva lo que se comparte", envio);
            assertEquals(Intent.ACTION_SEND, envio.getAction());
            assertEquals("application/zip", envio.getType());
            Uri zip = envio.getParcelableExtra(Intent.EXTRA_STREAM);
            assertNotNull("el informe va adjunto", zip);
            assertTrue("se le da permiso de lectura a quien lo reciba", (envio.getFlags() & Intent.FLAG_GRANT_READ_URI_PERMISSION) != 0);

            Map<String, byte[]> entradas = new HashMap<>();
            try (InputStream in = TestSupport.target().getContentResolver().openInputStream(zip); ZipInputStream z = new ZipInputStream(in)) {
                ZipEntry e;
                while ((e = z.getNextEntry()) != null) {
                    ByteArrayOutputStream bo = new ByteArrayOutputStream();
                    byte[] buf = new byte[16 * 1024];
                    int n;
                    while ((n = z.read(buf)) > 0) {
                        bo.write(buf, 0, n);
                    }
                    entradas.put(e.getName(), bo.toByteArray());
                }
            }
            for (String esperado : new String[]{"LEEME.txt", "sistema.json", "registro.txt", "trabajos.json", "personajes.json"}) {
                assertTrue("el informe trae " + esperado + ": " + entradas.keySet(), entradas.containsKey(esperado));
            }
            String sistema = new String(entradas.get("sistema.json"), "UTF-8");
            assertTrue("trae los datos del teléfono: " + sistema, sistema.contains("Android") && sistema.contains("ABI"));
            assertTrue("el registro trae el encabezado del teléfono", new String(entradas.get("registro.txt"), "UTF-8").contains("Android"));
            assertTrue("lista el personaje (sin archivos de la persona)", new String(entradas.get("personajes.json"), "UTF-8").contains("Informe de prueba"));
            byte[] clave = s.token.getBytes("UTF-8");
            for (Map.Entry<String, byte[]> en : entradas.entrySet()) {
                assertFalse("la clave de acceso viaja en " + en.getKey(), contiene(en.getValue(), clave));
                assertFalse("tu imagen original viaja en " + en.getKey(), contiene(en.getValue(), foto));
                assertFalse("el informe no puede traer archivos de tus imágenes: " + en.getKey(), en.getKey().contains("original") || en.getKey().contains("refs/"));
            }
            assertTrue("control: el detector de bytes sí encuentra lo que está (si no, la prueba no probaría nada)", contiene(new String("xx" + s.token + "yy").getBytes("UTF-8"), clave));
            assertNotNull("quedó también en Descargas", TestSupport.findInDownloads("kernel-informe-%"));
        } finally {
            hoja.stop();
        }
    }

    private static boolean contiene(byte[] pajar, byte[] aguja) {
        outer:
        for (int i = 0; i + aguja.length <= pajar.length; i++) {
            for (int j = 0; j < aguja.length; j++) {
                if (pajar[i + j] != aguja[j]) {
                    continue outer;
                }
            }
            return true;
        }
        return false;
    }

    private void buscarActualizacion(MainActivity a) throws Exception {
        TestSupport.waitUntil("Ajustes muestre el botón para buscar", 60_000, () -> TestSupport.jsTrue(activity(), "!!document.getElementById('set-update-check')"));
        TestSupport.tap(a, "document.getElementById('set-update-check')");
        TestSupport.waitUntil("avise que hay una versión nueva", 60_000, () -> TestSupport.jsTrue(activity(), "!!document.getElementById('set-update-download')"));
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
