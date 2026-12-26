package local.kernel.app;

import android.content.Intent;
import android.net.Uri;
import android.os.Build;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** «Compartir → Kernel»: qué imágenes y enlaces llegaron y adónde van (las sube {@link ImageUploader}). */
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

    /** La expresión que se evalúa en la interfaz para saber a dónde va lo compartido: el personaje abierto o, si no hay, el conjunto de referencias activo. */
    static final String SHARE_TARGET_JS = "(function(){var m=location.hash.match(/^#\\/characters\\/([a-z0-9_]{3,40})/),d=null;"
            + "try{d=JSON.parse(localStorage.getItem('kernel.ui.dataset'))}catch(e){}return JSON.stringify({c:m?m[1]:null,d:d})})()";

    /** Adónde subir lo compartido: {ruta de la API, sección de la interfaz a mostrar, "1" si es un personaje}. Si algo no cuadra, las referencias «default». */
    static String[] shareTarget(String js) {
        try {
            // evaluateJavascript devuelve el texto como JSON: primero se saca el texto y después el objeto
            JSONObject o = new JSONObject(new JSONArray("[" + js + "]").getString(0));
            String cid = o.isNull("c") ? "" : o.optString("c");
            if (cid.matches("[ce]_[a-z0-9_]{1,38}")) {
                return new String[]{"/api/characters/" + cid + "/images", "#/characters/" + cid, "1"};
            }
            return new String[]{"/api/datasets/" + datasetOrDefault(o.isNull("d") ? null : o.optString("d")) + "/items", "#/produce", ""};
        } catch (Exception e) {
            return new String[]{"/api/datasets/default/items", "#/produce", ""};
        }
    }

    private static String datasetOrDefault(String name) {
        return name != null && name.matches("[A-Za-z0-9_-]{1,40}") ? name : "default";     // las mismas reglas que el servidor para el nombre de un conjunto
    }
}
