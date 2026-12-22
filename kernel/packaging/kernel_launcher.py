"""Punto de entrada del ejecutable empaquetado (PyInstaller): hace lo mismo que el comando `kernel`.
Sin argumentos (doble clic en kernel.exe) arranca la aplicación y abre el navegador; si falla, la ventana queda abierta para que se lea el motivo."""
import multiprocessing
import os
import sys


def consola_propia() -> bool:
    """Windows: ¿esta consola se abrió solo para este programa (doble clic)? Si es así, al terminar con error hay que dejarla abierta: si no, se cierra sola
    y la persona no llega a leer qué pasó. Desde una terminal (cmd, PowerShell) hay otro proceso en la consola y no se pausa."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        lista = (ctypes.c_uint * 4)()
        return ctypes.windll.kernel32.GetConsoleProcessList(lista, 4) <= 1
    except Exception:        # noqa: BLE001
        return False


if __name__ == "__main__":
    multiprocessing.freeze_support()          # Windows/macOS: los procesos hijos del ejecutable congelado no vuelven a abrir la aplicación
    from kernel_ai.cli import main

    doble_clic = len(sys.argv) == 1 and consola_propia()
    codigo = main()
    if doble_clic and codigo not in (0, None):
        try:
            input("\nPresioná Enter para cerrar esta ventana…")
        except (EOFError, OSError):
            pass
    sys.exit(codigo)
