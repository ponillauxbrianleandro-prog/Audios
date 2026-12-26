package local.kernel.app;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;

/** Acceso a kernel_ai.android (Python lo arranca PyApplication al iniciar el proceso). */
final class Py {
    private Py() {}

    static PyObject module() {
        return Python.getInstance().getModule("kernel_ai.android");
    }
}
