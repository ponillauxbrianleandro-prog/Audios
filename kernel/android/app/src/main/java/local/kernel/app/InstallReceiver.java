package local.kernel.app;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInstaller;
import android.os.Build;
import android.util.Log;
import android.widget.Toast;

/** El resultado de instalar una actualización: muestra el cartel de confirmación de Android o el motivo por el que no se pudo. */
public class InstallReceiver extends BroadcastReceiver {
    static final String ACTION = "local.kernel.app.INSTALL_STATUS";
    private static final String TAG = "KernelUpdate";
    static volatile int lastStatus = Integer.MIN_VALUE;        // lo miran las pruebas instrumentadas

    @Override
    public void onReceive(Context context, Intent intent) {
        int status = intent.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE);
        String message = intent.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE);
        Log.i(TAG, "estado de la instalación: " + status + " " + message);
        lastStatus = status;
        if (status == PackageInstaller.STATUS_PENDING_USER_ACTION) {
            Intent confirm = Build.VERSION.SDK_INT >= 33 ? intent.getParcelableExtra(Intent.EXTRA_INTENT, Intent.class) : legacy(intent);
            if (confirm != null) {
                confirm.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                if (MainActivity.visible) {
                    context.startActivity(confirm);
                } else {
                    MainActivity.pendingInstallConfirm = confirm;     // Android no deja abrirlo desde atrás: se abre al volver a Kernel
                }
            }
        } else if (status != PackageInstaller.STATUS_SUCCESS && status != PackageInstaller.STATUS_FAILURE_ABORTED) {
            int text = status == PackageInstaller.STATUS_FAILURE_CONFLICT ? R.string.toast_update_conflict : R.string.toast_update_failed;
            Toast.makeText(context, context.getString(text, message == null ? String.valueOf(status) : message), Toast.LENGTH_LONG).show();
        }
    }

    @SuppressWarnings("deprecation")
    private static Intent legacy(Intent intent) {
        return intent.getParcelableExtra(Intent.EXTRA_INTENT);
    }
}
