"""Punto de entrada del ejecutable empaquetado (PyInstaller): hace lo mismo que el comando `kernel`."""
import multiprocessing
import sys

if __name__ == "__main__":
    multiprocessing.freeze_support()          # Windows/macOS: los procesos hijos del ejecutable congelado no vuelven a abrir la aplicación
    from kernel_ai.cli import main

    sys.exit(main())
