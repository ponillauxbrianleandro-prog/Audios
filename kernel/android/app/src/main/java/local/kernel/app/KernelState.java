package local.kernel.app;

import org.json.JSONException;
import org.json.JSONObject;

/**
 * Estado del servidor de Python que ven la actividad y el servicio (viven en el mismo proceso).
 * Lo llena el monitor de {@link KernelService} leyendo kernel_ai.android.status() (un texto JSON).
 */
public final class KernelState {
    private KernelState() {}

    /** Una foto inmutable del estado (se reemplaza entera, así no hay lecturas a medias entre hilos). */
    public static final class Snapshot {
        public final String state;     // idle | starting | ready | stopping | stopped | failed
        public final int port;
        public final String token;     // solo con state == ready
        public final String error;
        public final String version;
        public final String python;
        public final int busy;         // trabajos en curso
        public final int pageSize;

        Snapshot(String state, int port, String token, String error, String version, String python, int busy, int pageSize) {
            this.state = state;
            this.port = port;
            this.token = token;
            this.error = error;
            this.version = version;
            this.python = python;
            this.busy = busy;
            this.pageSize = pageSize;
        }

        public boolean ready() {
            return "ready".equals(state) && port > 0 && token != null && !token.isEmpty();
        }

        public boolean finished() {
            return "stopped".equals(state) || "failed".equals(state);
        }

        public String baseUrl() {
            return "http://127.0.0.1:" + port;
        }
    }

    private static volatile Snapshot current = of("idle");

    public static Snapshot get() {
        return current;
    }

    static void set(Snapshot s) {
        current = s;
    }

    static Snapshot of(String state) {
        return new Snapshot(state, 0, null, null, null, null, 0, 0);
    }

    static Snapshot failed(String error) {
        return new Snapshot("failed", 0, null, error, null, null, 0, 0);
    }

    /** Convierte el JSON de kernel_ai.android.status(); si no se entiende, es un fallo y se dice por qué. */
    static Snapshot parse(String json) {
        try {
            JSONObject o = new JSONObject(json);
            return new Snapshot(
                    o.optString("state", "idle"),
                    o.optInt("port", 0),
                    o.isNull("token") ? null : o.optString("token", null),
                    o.isNull("error") ? null : o.optString("error", null),
                    o.optString("version", ""),
                    o.optString("python", ""),
                    o.optInt("busy", 0),
                    o.optInt("page_size", 0));
        } catch (JSONException e) {
            return failed("Respuesta ilegible del servidor interno: " + e.getMessage());
        }
    }
}
