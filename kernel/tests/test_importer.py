"""Traer estilos de una carpeta o de una rama de git: qué entra, qué se rechaza y que nada de lo que trae el repositorio se ejecuta.
Los repositorios son REALES (git init/commit en una carpeta temporal y `git fetch` por file://), no dobles; la red pública no se toca.
Los controles negativos están a propósito: direcciones peligrosas, nombres raros, archivos rotos, enlaces simbólicos, archivos enormes, ramas que no existen."""
import json
import os
import shutil
import socket
import stat
import subprocess
import time
from pathlib import Path

import numpy as np
import pytest

from conftest import make_scene
from kernel_ai import cli
from kernel_ai.artistic import capsule as C
from kernel_ai.core import jsonio
from kernel_ai.mcp import server as mcp
from kernel_ai.server import importer, ops
from kernel_ai.server.workspace import Workspace, WorkspaceError
from test_cli import run
from test_server import Client, Running

HAY_GIT = shutil.which("git") is not None
necesita_git = pytest.mark.skipif(not HAY_GIT, reason="hace falta git para probar la importación desde una rama")
GIT_ENV = {"GIT_AUTHOR_NAME": "prueba", "GIT_AUTHOR_EMAIL": "prueba@example.invalid", "GIT_COMMITTER_NAME": "prueba", "GIT_COMMITTER_EMAIL": "prueba@example.invalid",
           "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}


# ───────────────────────────────────────────────────────────── ayudas
def git(repo, *args) -> str:
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, **GIT_ENV})
    assert p.returncode == 0, (args, p.stderr)
    return p.stdout.strip()


def git_init(repo: Path) -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    git(repo, "init", "-q", "-b", "main")
    return repo


def git_commit_all(repo: Path, msg="estilos") -> str:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", msg)
    return git(repo, "rev-parse", "HEAD")


def caps(n=4):
    """n estilos distintos de verdad (otra imagen y otro nombre cada uno): ids distintos."""
    base = make_scene(96)
    imgs = [base, base[::-1, :, [2, 0, 1]].copy(), np.rot90(base)[:, :, [1, 2, 0]].copy(), base[:, ::-1, [1, 0, 2]].copy()]
    out = [C.fit([imgs[i]], f"Estilo {i + 1}") for i in range(n)]
    assert len({c.id for c in out}) == n
    return out


def permitir_file(monkeypatch):
    """Las pruebas usan repositorios locales (file://): eso es lo único que se deja pasar; todo lo demás sigue por la validación real."""
    real = importer.check_git_url
    monkeypatch.setattr(importer, "check_git_url", lambda url, allow_local=False: real(url, allow_local=allow_local or str(url).startswith("file://")))


def solo_nombres(res):
    return {i["name"] for i in res["imported"]}


@pytest.fixture
def ws(kernel_home):
    w = Workspace()
    yield w
    w.close()


@pytest.fixture
def dns(monkeypatch):
    """Un DNS de mentira: así la prueba no depende de la red ni de cómo resuelva esta máquina."""
    tabla = {"github.com": ["140.82.112.3"], "intranet.example.org": ["10.0.0.9"], "rebind.example.org": ["127.0.0.1"], "v6.example.org": ["::1"],
             "mapeada.example.org": ["::ffff:127.0.0.1"], "nube.example.org": ["169.254.169.254"], "mixta.example.org": ["140.82.112.3", "192.168.1.5"]}

    def falso(host, port, *a, **k):
        if host not in tabla:
            raise socket.gaierror("sin DNS en la prueba")
        return [(socket.AF_INET6 if ":" in ip else socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port)) for ip in tabla[host]]
    monkeypatch.setattr(importer.socket, "getaddrinfo", falso)


# ───────────────────────────────────────────────────────────── carpeta
def test_una_carpeta_importa_solo_archivos_de_estilo_y_lista_lo_que_falla(ws, tmp_path):
    a, b, c, d = caps()
    raiz = tmp_path / "estilos"
    (raiz / "sub").mkdir(parents=True)
    (raiz / ".oculta").mkdir()
    (raiz / "a" / "b" / "c" / "d" / "e").mkdir(parents=True)
    (raiz / "uno.kernel-style.txt").write_text(a.to_text(), encoding="utf-8")
    (raiz / "sub" / "dos.kernelstyle.txt").write_text(b.to_text(), encoding="utf-8")                  # el otro nombre que existe en el repositorio (engine/QA/evidence/kernel-t2)
    (raiz / "sub" / "tres.kernel-style.json").write_text(jsonio.dumps(c.to_dict()), encoding="utf-8")   # en JSON plano
    (raiz / "rota.kernel-style.txt").write_text("esto no es un estilo", encoding="utf-8")
    (raiz / "binaria.kernel-style.txt").write_bytes(b"\xff\xfe\x00\x01")
    (raiz / "notas.txt").write_text(d.to_text(), encoding="utf-8")                                      # contenido válido pero nombre que no es de estilo: se ignora
    (raiz / ".oculta" / "x.kernel-style.txt").write_text(d.to_text(), encoding="utf-8")                 # carpetas ocultas no se recorren
    (raiz / "a" / "b" / "c" / "d" / "e" / "hondo.kernel-style.txt").write_text(d.to_text(), encoding="utf-8")   # más de 4 niveles: no se recorre
    afuera = tmp_path / "afuera"
    afuera.mkdir()
    (afuera / "ajeno.kernel-style.txt").write_text(d.to_text(), encoding="utf-8")
    os.symlink(afuera / "ajeno.kernel-style.txt", raiz / "enlace.kernel-style.txt")                       # enlace a un archivo: se saltea
    os.symlink(afuera, raiz / "enlace_carpeta")                                                         # enlace a una carpeta: no se sigue
    grande = raiz / "grande.kernel-style.txt"
    with open(grande, "wb") as f:
        f.truncate(importer.MAX_FILE_BYTES + 1)

    res = importer.import_folder(ws, raiz)
    assert solo_nombres(res) == {"Estilo 1", "Estilo 2", "Estilo 3"} and all(i["new"] for i in res["imported"])
    assert {e["file"] for e in res["errors"]} == {"rota.kernel-style.txt", "binaria.kernel-style.txt"}
    assert {s["file"] for s in res["skipped"]} == {"enlace.kernel-style.txt", "grande.kernel-style.txt"}
    assert {c_["id"] for c_ in ws.capsules()} == {a.id, b.id, c.id}, "el cuarto estilo (en un nombre ignorado, carpeta oculta, hondo, enlace) no tiene que haber entrado"
    # la segunda vez, nada es nuevo y no hay duplicados
    res2 = importer.import_folder(ws, raiz)
    assert len(res2["imported"]) == 3 and not any(i["new"] for i in res2["imported"]) and len(ws.capsules()) == 3
    # el texto para la consola dice las tres cosas
    lineas = "\n".join(importer.summary_lines(res))
    assert "✔ Estilo 1" in lineas and "✘ rota.kernel-style.txt" in lineas and "○ enlace.kernel-style.txt" in lineas


def test_carpeta_que_no_existe_y_tope_de_archivos(ws, tmp_path):
    with pytest.raises(WorkspaceError, match="no existe la carpeta"):
        importer.import_folder(ws, tmp_path / "nada")
    raiz = tmp_path / "muchos"
    raiz.mkdir()
    for i, cap in enumerate(caps()):
        (raiz / f"{i}.kernel-style.txt").write_text(cap.to_text(), encoding="utf-8")
    res = importer.import_folder(ws, raiz, max_files=2)
    assert len(res["imported"]) == 2 and len(res["skipped"]) == 2 and "más de 2" in res["skipped"][0]["why"]
    assert len(ws.capsules()) == 2


def test_importar_texto_pegado_sigue_igual(ws):
    cap = caps(1)[0]
    h = ops.capsule_import_text(ws, cap.to_text())
    assert h["id"] == cap.id and h["name"] == "Estilo 1"
    for malo in ("", "   ", "hola", "{}", '{"schema": "otra/9"}', "x" * (importer.MAX_FILE_BYTES + 1)):
        with pytest.raises(WorkspaceError):
            ops.capsule_import_text(ws, malo)
    assert len(ws.capsules()) == 1


# ───────────────────────────────────────────────────────────── direcciones y nombres
@pytest.mark.parametrize("url", [
    "https://github.com/usuario/repositorio", "https://github.com/usuario/repositorio.git", "https://github.com/Usuario-1/repo_2.x",
])
def test_direcciones_publicas_normales_se_aceptan(url, dns):
    assert importer.check_git_url(url) == url


@pytest.mark.parametrize("url,frag", [
    ("http://github.com/a/b", "https://"), ("ssh://git@github.com/a/b", "https://"), ("git://github.com/a/b", "https://"), ("file:///etc", "https://"), ("ext::sh -c id", ""),
    ("ftp://github.com/a/b", "https://"), ("github.com/a/b", "https://"), ("", "no es válida"), (None, "no es válida"), ("https://github.com/" + "a" * 400, "no es válida"),
    ("https://usuario:clave@github.com/a/b", "usuario ni clave"), ("https://usuario@github.com/a/b", "usuario ni clave"),
    ("https://github.com:22/a/b", "443"), ("https://github.com:8080/a/b", "443"), ("https://github.com:99999/a/b", "443"),
    ("https://github.com/a/b?x=1", "no es válida"), ("https://github.com/a/b#frag", "no es válida"), ("https://github.com/a/../b", "ruta"), ("https://github.com//a/b", "ruta"),
    ("https://github.com/a/b c", "no es válida"), ("https://github.com/$(id)", "no es válida"), ("https://github.com/a;b", "no es válida"), ("https://github.com/a'b", "no es válida"),
    ("https://github.com/a\nb", "no es válida"), ("https://github.com", "ruta"), ("https://[::1]/a/b", "no es válida"), ("https://github.com./a/b", "no es válida"),
    ("https://localhost/a/b", "local"), ("https://LOCALHOST/a/b", "local"), ("https://127.0.0.1/a/b", "local"), ("https://10.1.2.3/a/b", "local"), ("https://192.168.0.7/a/b", "local"),
    ("https://172.16.5.5/a/b", "local"), ("https://169.254.169.254/latest/meta-data", "local"), ("https://0.0.0.0/a/b", "local"), ("https://100.64.0.1/a/b", "local"),
    ("https://2130706433/a/b", "local"), ("https://127.1/a/b", "local"), ("https://0x7f.0.0.1/a/b", "local"),
    ("https://intranet/a/b", "local"), ("https://router.local/a/b", "local"), ("https://wiki.internal/a/b", "local"), ("https://nas.lan/a/b", "local"),
    ("https://intranet.example.org/a/b", "local"), ("https://rebind.example.org/a/b", "local"), ("https://v6.example.org/a/b", "local"), ("https://mapeada.example.org/a/b", "local"),
    ("https://nube.example.org/a/b", "local"), ("https://mixta.example.org/a/b", "local"),
])
def test_direcciones_peligrosas_o_raras_se_rechazan_antes_de_llamar_a_git(url, frag, dns):
    with pytest.raises(WorkspaceError) as e:
        importer.check_git_url(url)
    assert frag in str(e.value)


def test_nombres_de_rama_y_de_carpeta():
    for ok in ("main", "claude/sweet-knuth-32qz5u", "v1.2", "feature_x", "HEAD", None, "", "  "):
        assert importer.check_ref(ok) in ("main", "claude/sweet-knuth-32qz5u", "v1.2", "feature_x", "HEAD")
    assert importer.check_ref(None) == "HEAD"
    for malo in ("--upload-pack=touch /tmp/x", "-x", "-", "a..b", "a b", "x;rm", "a/", "x.lock", "@{u}", "a@{1}", "$(id)", "a\nb", "a//b", "a:b", "a~1", "a^", "a?", "a*", "a[1]", "x" * 101, "a\\b", "/abs", "ref.", "."):
        with pytest.raises(WorkspaceError, match="rama"):
            importer.check_ref(malo)
    assert importer.check_subpath(None) == "" and importer.check_subpath("") == "" and importer.check_subpath("/kernel/styles/") == "kernel/styles" and importer.check_subpath("estilos") == "estilos"
    for malo in ("../x", "a/../../b", "/..", "a//b", "a b", "-r", "a;b", "$(id)", "a\nb", "x" * 121, "a\\b", "a:b"):
        with pytest.raises(WorkspaceError, match="carpeta"):
            importer.check_subpath(malo)


# ───────────────────────────────────────────────────────────── repositorios de verdad
def repo_de_estilos(tmp_path):
    """main: 3 estilos en `estilos/` y `otros/`, uno roto, un enlace simbólico, un archivo enorme, un script que NO tiene que correr. Rama `extra`: un estilo más."""
    a, b, c, d = caps()
    repo = git_init(tmp_path / "repo")
    (repo / "estilos").mkdir()
    (repo / "otros").mkdir()
    (repo / "estilos" / "uno.kernel-style.txt").write_text(a.to_text(), encoding="utf-8")
    (repo / "estilos" / "dos.kernel-style.txt").write_text(b.to_text(), encoding="utf-8")
    (repo / "otros" / "tres.kernelstyle.txt").write_text(c.to_text(), encoding="utf-8")
    (repo / "estilos" / "rota.kernel-style.txt").write_text("-----BEGIN KERNEL STYLE v1-----\nAAAA\n-----END KERNEL STYLE sha256:000000000000-----", encoding="utf-8")
    (repo / "README.md").write_text("no es un estilo", encoding="utf-8")
    os.symlink("/etc/hostname", repo / "enlace.kernel-style.txt")                              # git lo guarda como enlace (modo 120000): su «contenido» es la ruta, nunca se lee ese archivo
    with open(repo / "otros" / "enorme.kernel-style.txt", "wb") as f:
        f.truncate(importer.MAX_FILE_BYTES + 1)
    marca = tmp_path / "SE_EJECUTO"
    script = repo / "estilos" / "instalar.sh"
    script.write_text(f"#!/bin/sh\ntouch {marca}\n", encoding="utf-8")
    script.chmod(0o755)
    (repo / ".gitattributes").write_text("*.kernel-style.txt filter=malo\n", encoding="utf-8")   # un filtro que, con checkout, buscaría un comando: no hay checkout
    sha = git_commit_all(repo)
    git(repo, "checkout", "-q", "-b", "extra")
    (repo / "estilos" / "cuatro.kernel-style.txt").write_text(d.to_text(), encoding="utf-8")
    sha_extra = git_commit_all(repo, "uno más")
    git(repo, "checkout", "-q", "main")
    return {"repo": repo, "url": repo.as_uri(), "sha_main": sha, "sha_extra": sha_extra, "marca": marca, "caps": (a, b, c, d)}


def sin_restos(ws):
    return not list((Path(os.environ["KERNEL_HOME"]) / "cache").glob("git-import-*"))


def simular_windows(monkeypatch):
    """En Windows no se puede borrar un archivo de solo lectura (y git deja así sus objetos). Linux sí; acá se le enseña a `os.unlink` la regla de Windows
    para que la prueba falle de verdad si el borrado deja de darle permiso de escritura (también corriendo como root, que se salta los permisos)."""
    real = os.unlink

    def unlink(path, *a, dir_fd=None, **k):
        if not os.stat(path, dir_fd=dir_fd, follow_symlinks=False).st_mode & stat.S_IWRITE:
            raise PermissionError(13, "Acceso denegado (archivo de solo lectura)", str(path))
        return real(path, *a, dir_fd=dir_fd, **k)
    monkeypatch.setattr(os, "unlink", unlink)


def arbol_de_solo_lectura(raiz: Path) -> Path:
    for rel in ("objects/pack/pack-1.pack", "objects/pack/pack-1.idx", "objects/ab/cdef", "HEAD"):
        f = raiz / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"x")
        os.chmod(f, stat.S_IREAD)
    return raiz


def test_borrado_forzado_quita_archivos_de_solo_lectura_como_los_de_git_en_windows(tmp_path, monkeypatch):
    simular_windows(monkeypatch)
    # control negativo: con el borrado común, esa carpeta NO se puede borrar (así que la prueba puede fallar)
    crudo = arbol_de_solo_lectura(tmp_path / "crudo")
    shutil.rmtree(crudo, ignore_errors=True)
    assert crudo.exists(), "la simulación de Windows tiene que impedir el borrado común; si no, esta prueba no prueba nada"
    # el borrado de Kernel sí la quita entera
    importer.rmtree_forzado(crudo)
    assert not crudo.exists()
    otra = arbol_de_solo_lectura(tmp_path / "otra")
    importer.rmtree_forzado(otra)
    assert not otra.exists()


@necesita_git
def test_una_importacion_barre_las_carpetas_viejas_que_dejo_una_importacion_interrumpida(ws, tmp_path):
    cache = Path(os.environ["KERNEL_HOME"]) / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    vieja, reciente, ajena = cache / "git-import-vieja", cache / "git-import-reciente", cache / "otra-cosa"
    for d in (vieja, reciente, ajena):
        (d / "x").mkdir(parents=True)
        (d / "x" / "f").write_bytes(b"1")
    hace_dos_horas = time.time() - 2 * 3600
    os.utime(vieja, (hace_dos_horas, hace_dos_horas))
    os.utime(ajena, (hace_dos_horas, hace_dos_horas))
    r = repo_de_estilos(tmp_path)
    importer.import_git(ws, r["url"], "main", allow_local=True)       # la importación real es la que barre, no una llamada suelta
    assert not vieja.exists(), "una carpeta de importación de hace horas es un resto: se borra"
    assert reciente.exists(), "la de la última hora puede ser de otra importación en curso: no se toca"
    assert ajena.exists(), "lo que no es de una importación de git no se toca nunca"


@necesita_git
def test_importar_una_rama_trae_solo_estilos_y_no_ejecuta_nada(ws, tmp_path):
    r = repo_de_estilos(tmp_path)
    res = importer.import_git(ws, r["url"], "main", allow_local=True)
    assert res["commit"] == r["sha_main"] and res["ref"] == "main" and res["path"] == ""
    assert solo_nombres(res) == {"Estilo 1", "Estilo 2", "Estilo 3"} and all(i["new"] for i in res["imported"])
    assert {e["file"] for e in res["errors"]} == {"estilos/rota.kernel-style.txt"}
    assert {s["file"] for s in res["skipped"]} == {"enlace.kernel-style.txt", "otros/enorme.kernel-style.txt"}
    assert "enlace" in next(s for s in res["skipped"] if s["file"].startswith("enlace"))["why"] and "12 MB" in next(s for s in res["skipped"] if "enorme" in s["file"])["why"]
    assert {c["id"] for c in ws.capsules()} == {x.id for x in r["caps"][:3]}
    assert not r["marca"].exists(), "el script del repositorio no puede haberse ejecutado"
    assert sin_restos(ws), "la carpeta temporal de git se borra siempre"
    # el contenido importado es el del repositorio, byte a byte (mismo id = mismo contenido)
    assert ws.capsule_get(r["caps"][0].id).to_dict() == r["caps"][0].to_dict()


@necesita_git
def test_importar_una_rama_distinta_y_una_carpeta_dentro_del_repositorio(ws, tmp_path):
    r = repo_de_estilos(tmp_path)
    res = importer.import_git(ws, r["url"], "extra", "estilos", allow_local=True)
    assert res["commit"] == r["sha_extra"] and res["path"] == "estilos"
    assert solo_nombres(res) == {"Estilo 1", "Estilo 2", "Estilo 4"}, "en «estilos» de la rama extra: los dos de siempre y el nuevo, no el de «otros»"
    assert {e["file"] for e in res["errors"]} == {"estilos/rota.kernel-style.txt"}
    # misma dirección, otra rama, y lo ya importado queda como «ya estaba»
    res2 = importer.import_git(ws, r["url"], "main", allow_local=True)
    assert {i["name"]: i["new"] for i in res2["imported"]} == {"Estilo 1": False, "Estilo 2": False, "Estilo 3": True}
    # sin rama: la principal (HEAD)
    res3 = importer.import_git(ws, r["url"], None, allow_local=True)
    assert res3["ref"] == "HEAD" and res3["commit"] == r["sha_main"]


@necesita_git
def test_importar_falla_con_mensajes_claros_y_sin_dejar_restos(ws, tmp_path, monkeypatch):
    r = repo_de_estilos(tmp_path)
    with pytest.raises(WorkspaceError, match="git no pudo traer"):
        importer.import_git(ws, r["url"], "no-existe", allow_local=True)
    with pytest.raises(WorkspaceError, match="git no pudo traer"):
        importer.import_git(ws, (tmp_path / "no_hay_repo").as_uri(), "main", allow_local=True)
    with pytest.raises(WorkspaceError, match="no encontré archivos de estilo.*«carpeta-vacia»"):
        importer.import_git(ws, r["url"], "main", "carpeta-vacia", allow_local=True)
    vacio = git_init(tmp_path / "sin_estilos")
    (vacio / "README.md").write_text("nada", encoding="utf-8")
    git_commit_all(vacio)
    with pytest.raises(WorkspaceError, match="no encontré archivos de estilo"):
        importer.import_git(ws, Path(vacio).as_uri(), "main", allow_local=True)
    assert ws.capsules() == [] and sin_restos(ws)
    # control negativo de la prueba: con `file://` SIN permiso explícito la dirección se rechaza (es lo que ve el usuario de verdad)
    with pytest.raises(WorkspaceError, match="https://"):
        importer.import_git(ws, r["url"], "main")
    # sin git instalado el mensaje dice qué hacer
    monkeypatch.setattr(importer.shutil, "which", lambda *_: None)
    with pytest.raises(WorkspaceError, match="no está instalado git"):
        importer.import_git(ws, r["url"], "main", allow_local=True)


@necesita_git
def test_el_tope_de_archivos_y_el_avance(ws, tmp_path, monkeypatch):
    r = repo_de_estilos(tmp_path)
    monkeypatch.setattr(importer, "MAX_FILES", 2)
    avance = []
    res = importer.import_git(ws, r["url"], "main", allow_local=True, progress=lambda f, m: avance.append((f, m)))
    assert len(res["imported"]) + len(res["errors"]) == 2 and any("más de 2" in s["why"] for s in res["skipped"])
    fracs = [f for f, _ in avance]
    assert fracs == sorted(fracs) and fracs[0] < 0.1 and fracs[-1] <= 1.0 and any("Conectando" in m for _, m in avance)


@necesita_git
def test_la_orden_de_consola_trae_estilos_de_una_carpeta_y_de_una_rama(tmp_path, capsys, monkeypatch):
    r = repo_de_estilos(tmp_path)
    # carpeta: el repositorio mismo, clonado al lado, como lo tendría el usuario en su disco
    code, out, err = run("capsule", "import", r["repo"] / "estilos", capsys=capsys)
    assert code == 0 and "✔ Estilo 1" in out and "✘ rota.kernel-style.txt" in out and "2 estilo(s) importado(s), 1 con error" in out, (out, err)
    # rama: en el uso real la dirección tiene que ser https y pública
    code, out, err = run("capsule", "import", "--git", "http://github.com/a/b", capsys=capsys)
    assert code == 1 and "https://" in err
    permitir_file(monkeypatch)
    code, out, err = run("capsule", "import", "--git", r["url"], "--ref", "extra", "--path", "estilos", "--quiet", capsys=capsys)
    assert code == 0 and "Estilo 4" in out and "nuevo" in out and "ya estaba" in out, (out, err)
    code, out, _ = run("capsule", "list", "--json", capsys=capsys)
    assert {c["name"] for c in json.loads(out)} == {"Estilo 1", "Estilo 2", "Estilo 4"}
    # todo falla: código 1; se importa algo y falla algo: código 0 con el detalle
    code, out, err = run("capsule", "import", "--git", r["url"], "--ref", "no-existe", "--quiet", capsys=capsys)
    assert code == 1 and "git no pudo traer" in err
    solo_roto = git_init(tmp_path / "solo_roto")
    (solo_roto / "x.kernel-style.txt").write_text("no es un estilo", encoding="utf-8")
    git_commit_all(solo_roto)
    code, out, err = run("capsule", "import", "--git", Path(solo_roto).as_uri(), "--quiet", capsys=capsys)
    assert code == 1 and "✘ x.kernel-style.txt" in out and "0 estilo(s) importado(s), 1 con error" in out
    # uso incorrecto
    for argv in (["capsule", "import", "--git", r["url"], "archivo.txt"], ["capsule", "import", "--ref", "main", "archivo.txt"], ["capsule", "import", "--path", "x", "archivo.txt"],
                 ["capsule", "export", "abc", "--git", r["url"]], ["capsule", "import"]):
        code, out, err = run(*argv, capsys=capsys)
        assert code == 2, argv


# ───────────────────────────────────────────────────────────── servidor y MCP
@pytest.fixture
def srv():
    s = Running()
    yield s
    s.stop()


@necesita_git
def test_la_api_trae_estilos_como_trabajo_en_segundo_plano(srv, tmp_path, monkeypatch):
    api = Client(srv.port)
    # dirección peligrosa: el trabajo falla con el motivo, sin tocar la red
    st, _, job = api.post("/api/jobs", {"kind": "capsule_import_git", "params": {"url": "http://127.0.0.1/a/b"}, "title": "t"})
    assert st == 202, "el pedido se acepta y el trabajo sigue en segundo plano"
    fin = api.wait_job(job["id"])
    assert fin["status"] == "failed" and "https://" in fin["error"]
    r = repo_de_estilos(tmp_path)
    permitir_file(monkeypatch)
    st, _, job = api.post("/api/jobs", {"kind": "capsule_import_git", "params": {"url": r["url"], "ref": "main", "path": "estilos"}, "title": "Traer"})
    fin = api.wait_job(job["id"])
    assert fin["status"] == "done", fin
    res = fin["result"]
    assert {i["name"] for i in res["imported"]} == {"Estilo 1", "Estilo 2"} and [e["file"] for e in res["errors"]] == ["estilos/rota.kernel-style.txt"]
    st, _, lst = api.get("/api/capsules")
    assert {c["name"] for c in lst["capsules"]} == {"Estilo 1", "Estilo 2"}
    # parámetros de más o de menos: error claro, no un fallo interno
    for params in ({}, {"url": 5}, {"url": r["url"], "ref": "--upload-pack=x"}, {"url": r["url"], "path": "../x"}):
        st, _, job = api.post("/api/jobs", {"kind": "capsule_import_git", "params": params})
        assert api.wait_job(job["id"])["status"] == "failed", params


@necesita_git
def test_la_herramienta_mcp_importa_de_carpeta_y_de_rama(kernel_home, tmp_path, monkeypatch):
    r = repo_de_estilos(tmp_path)
    permitir_file(monkeypatch)
    c = mcp.Ctx()
    try:
        def call(args):
            return mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "kernel_import_style", "arguments": args}}, c)["result"]

        def data(res):
            assert res["isError"] is False, res
            return json.loads(res["content"][0]["text"])
        d = data(call({"folder": str(r["repo"] / "estilos")}))
        assert {i["name"] for i in d["imported"]} == {"Estilo 1", "Estilo 2"} and len(d["errors"]) == 1
        d = data(call({"git_url": r["url"], "git_ref": "extra", "git_path": "estilos", "wait_seconds": 60}))
        assert d["status"] == "done" and {i["name"]: i["new"] for i in d["result"]["imported"]} == {"Estilo 1": False, "Estilo 2": False, "Estilo 4": True}
        d = data(call({"text": r["caps"][2].to_text()}))
        assert d["name"] == "Estilo 3"
        for args, frag in (({}, "uno solo"), ({"text": "x", "folder": "y"}, "uno solo"), ({"git_ref": "main"}, "uno solo"), ({"text": r["caps"][0].to_text(), "git_ref": "main"}, "git_url"),
                           ({"folder": str(tmp_path / "nada")}, "no existe la carpeta"), ({"git_url": "http://127.0.0.1/a/b", "wait_seconds": 30}, "https://")):
            res = call(args)
            assert res["isError"] is True and frag in res["content"][0]["text"], (args, res)
    finally:
        c.close()
