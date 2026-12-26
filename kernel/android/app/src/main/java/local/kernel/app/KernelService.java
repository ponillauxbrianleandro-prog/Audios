package local.kernel.app;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.graphics.drawable.Icon;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.PowerManager;
import android.util.Log;

import com.chaquo.python.PyObject;

import java.io.File;

/**
 * Servicio en primer plano que mantiene vivo el servidor de Kernel (Python, en un hilo propio) mientras la app está abierta o trabajando.
 * Muestra una notificación con «Cerrar Kernel». Mientras haya trabajos en curso toma un wake lock parcial (sin él, con la pantalla apagada el procesador se duerme).
 */
public final class KernelService extends Service {
    public static final String ACTION_STOP = "local.kernel.app.action.STOP";
    private static final String TAG = "KernelService";
    private static final String CHANNEL_ID = "kernel_server";
    private static final int NOTIFICATION_ID = 1;
    private static final long POLL_MS = 1500L;
    private static final long WAKELOCK_MS = 120_000L;       // se renueva en cada vuelta mientras hay trabajo; si el monitor muere, se suelta solo

    private final Handler main = new Handler(Looper.getMainLooper());
    private volatile Thread worker;
    private volatile Thread monitor;
    private volatile boolean monitoring;
    private PowerManager.WakeLock wakeLock;
    private volatile int lastNotified = -1;                 // 0 = listo, 1 = trabajando, 2 = preparando

    /** Arranca (o confirma que sigue corriendo) el servidor. Se llama desde la actividad, que está en primer plano. */
    public static void start(Context ctx) {
        ctx.startForegroundService(new Intent(ctx, KernelService.class));
    }

    /** Pide el cierre ordenado del servidor y del servicio. */
    public static void stop(Context ctx) {
        ctx.startService(new Intent(ctx, KernelService.class).setAction(ACTION_STOP));
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    @Override
    public void onCreate() {
        super.onCreate();
        PowerManager pm = (PowerManager) getSystemService(Context.POWER_SERVICE);
        wakeLock = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "kernel:trabajo");
        wakeLock.setReferenceCounted(false);
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (intent != null && ACTION_STOP.equals(intent.getAction())) {
            requestStop();
            return START_NOT_STICKY;
        }
        if (!goForeground(R.string.notif_starting, 2)) {
            stopSelf();
            return START_NOT_STICKY;
        }
        startServer();
        return START_STICKY;
    }

    private synchronized void startServer() {
        Thread w = worker;
        if (w != null && w.isAlive()) {
            return;
        }
        KernelState.set(KernelState.of("starting"));
        final File home = new File(getFilesDir(), "kernel");
        worker = new Thread(() -> {
            KernelState.Snapshot last;
            try {
                PyObject mod = Py.module();
                // Bloquea hasta que el servidor se cierra; devuelve el estado final (JSON).
                last = KernelState.parse(mod.callAttr("run", home.getAbsolutePath(), 0).toString());
            } catch (Throwable t) {
                Log.e(TAG, "el servidor de Kernel terminó con una excepción", t);
                last = KernelState.failed(t.getClass().getSimpleName() + ": " + t.getMessage());
            }
            Log.i(TAG, "el servidor terminó: " + last.state + (last.error != null ? " (" + last.error + ")" : ""));
            KernelState.set(last);
            main.post(this::onServerEnded);
        }, "kernel-server");
        worker.start();
        startMonitor();
    }

    private synchronized void startMonitor() {
        monitoring = true;                                  // antes de mirar el hilo viejo: si todavía vive, vuelve a ver `true` y sigue
        Thread old = monitor;
        if (old != null && old.isAlive()) {
            return;
        }
        monitor = new Thread(() -> {
            while (monitoring) {
                try {
                    KernelState.Snapshot s = KernelState.parse(Py.module().callAttr("status").toString());
                    Thread w = worker;
                    if ("idle".equals(s.state) && w != null && w.isAlive()) {
                        s = KernelState.of("starting");         // Python todavía no llegó a `run`
                    }
                    if (monitoring) {
                        KernelState.set(s);
                    }
                    applyBusy(s);
                } catch (Throwable t) {
                    Log.w(TAG, "no pude leer el estado del servidor", t);
                }
                try {
                    Thread.sleep(POLL_MS);
                } catch (InterruptedException e) {
                    return;
                }
            }
        }, "kernel-monitor");
        monitor.setDaemon(true);
        monitor.start();
    }

    private void applyBusy(KernelState.Snapshot s) {
        boolean busy = "ready".equals(s.state) && s.busy > 0;
        if (busy) {
            wakeLock.acquire(WAKELOCK_MS);
        } else if (wakeLock.isHeld()) {
            wakeLock.release();
        }
        final int level = !"ready".equals(s.state) ? 2 : (busy ? 1 : 0);
        if (level != lastNotified) {
            lastNotified = level;
            main.post(() -> {
                if (monitoring) {                           // no volver a mostrar la notificación de un servicio que ya se está yendo
                    goForeground(level == 1 ? R.string.notif_busy : (level == 0 ? R.string.notif_ready : R.string.notif_starting), level);
                }
            });
        }
    }

    private void requestStop() {
        Thread w = worker;
        if (w == null || !w.isAlive()) {
            finishService();
            return;
        }
        new Thread(() -> {
            try {
                Py.module().callAttr("stop");
            } catch (Throwable t) {
                Log.w(TAG, "stop() falló", t);
            }
        }, "kernel-stop").start();
    }

    private void onServerEnded() {
        finishService();
    }

    private void finishService() {
        monitoring = false;
        if (wakeLock != null && wakeLock.isHeld()) {
            wakeLock.release();
        }
        stopForeground(STOP_FOREGROUND_REMOVE);
        stopSelf();
    }

    @Override
    public void onDestroy() {
        monitoring = false;
        if (wakeLock != null && wakeLock.isHeld()) {
            wakeLock.release();
        }
        Thread w = worker;
        if (w != null && w.isAlive()) {
            new Thread(() -> {
                try {
                    Py.module().callAttr("stop");
                } catch (Throwable ignored) {
                    // el proceso se está yendo
                }
            }, "kernel-stop-destroy").start();
        }
        super.onDestroy();
    }

    // ───────────────────────────────────────── notificación
    private boolean goForeground(int textRes, int level) {
        try {
            NotificationManager nm = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
            if (nm.getNotificationChannel(CHANNEL_ID) == null) {
                NotificationChannel ch = new NotificationChannel(CHANNEL_ID, getString(R.string.notif_channel), NotificationManager.IMPORTANCE_LOW);
                ch.setDescription(getString(R.string.notif_channel_desc));
                ch.setShowBadge(false);
                nm.createNotificationChannel(ch);
            }
            Notification n = buildNotification(textRes);
            if (Build.VERSION.SDK_INT >= 34) {
                startForeground(NOTIFICATION_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
            } else {
                startForeground(NOTIFICATION_ID, n);
            }
            lastNotified = level;
            return true;
        } catch (RuntimeException e) {                     // p. ej. el sistema no deja arrancar un servicio en primer plano desde segundo plano
            Log.e(TAG, "no se pudo pasar a primer plano", e);
            return false;
        }
    }

    private Notification buildNotification(int textRes) {
        Intent open = new Intent(this, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        PendingIntent openPi = PendingIntent.getActivity(this, 0, open, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        Intent stop = new Intent(this, KernelService.class).setAction(ACTION_STOP);
        PendingIntent stopPi = PendingIntent.getService(this, 1, stop, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        Icon icon = Icon.createWithResource(this, R.drawable.ic_stat_kernel);
        return new Notification.Builder(this, CHANNEL_ID)
                .setSmallIcon(icon)
                .setContentTitle(getString(R.string.notif_title))
                .setContentText(getString(textRes))
                .setContentIntent(openPi)
                .setOngoing(true)
                .setOnlyAlertOnce(true)
                .setCategory(Notification.CATEGORY_SERVICE)
                .addAction(new Notification.Action.Builder(icon, getString(R.string.notif_stop), stopPi).build())
                .build();
    }
}
