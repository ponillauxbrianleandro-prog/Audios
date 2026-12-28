def ed(p,a,b,n=1):
    s=open(p).read(); assert s.count(a)==n,(a,s.count(a)); open(p,'w').write(s.replace(a,b))
p='kernel_ai/server/ops.py'
ed(p,'RUNNERS = {"replica": run_replica,','''def run_escena(ctx, p):
    """Escenas 3D: render, Godot, plano animado y entrenamiento (ver server/escenas.py)."""
    from . import escenas
    return escenas.run_job(ctx, p)


RUNNERS = {"escena": run_escena, "replica": run_replica,''')
p='kernel_ai/server/app.py'
ed(p,'    # ------------------------------------------------------------------ interfaz estática\n','''    async def scenes_list(request):
        from . import escenas
        return _json(await run_in_threadpool(escenas.listar, ws.home))

    async def scene_file(request):
        from . import escenas
        path, ctype = await run_in_threadpool(escenas.archivo, ws.home, request.path_params["run"], request.path_params["name"])
        return FileResponse(path, media_type=ctype, headers={"Content-Disposition": f'inline; filename="{path.name}"', "Cache-Control": "no-store"})

    # ------------------------------------------------------------------ interfaz estática
''')
ed(p,'Route("/api/research/reject", G(research_reject), methods=["POST"]),','''Route("/api/research/reject", G(research_reject), methods=["POST"]),
        Route("/api/scenes", G(scenes_list)), Route("/api/scenes/files/{run}/{name}", G(scene_file)),''')
p='kernel_ai/cli.py'
ed(p,'def cmd_mcp(a) -> int:','''def cmd_escena(a) -> int:
    from .core import paths
    from .server import escenas
    if a.accion == "listar":
        d = escenas.listar(paths.home())
        print("Herramientas:", ", ".join(f"{k}={'sí' if v else 'no'}" for k, v in d["tools"].items()))
        for s in d["scenes"]:
            print(f"  {s['name']:<20} {s['title']}")
        for pr in d["profiles"]:
            print(f"  perfil {pr['tipo']:<10} {pr['id']} v{pr['version']} ({pr['atributos']} datos)")
        return 0
    r = escenas.correr(paths.home(), a.escena, a.accion, perfil=a.perfil, referencia=a.referencia, cuadros=a.cuadros, muestras=a.muestras, siempre=a.siempre,
                       por_tramo=a.por_tramo, progreso=lambda f, m: print(f"{(f or 0) * 100:3.0f} % {m}", flush=True))
    print(json.dumps(r, ensure_ascii=False, indent=1))
    print("En:", paths.home() / "runs" / "escenas" / r["run"])
    return 0


def cmd_mcp(a) -> int:''')
ed(p,'    p = add("add", cmd_add,','''    p = add("escena", cmd_escena, "escenas 3D: render, Godot (PC o celular), plano animado y entrenamiento con referencia decreciente")
    p.add_argument("accion", choices=["listar", "render", "godot", "plano", "entrenar"]); p.add_argument("escena", nargs="?", default="bano_realista")
    p.add_argument("--perfil", choices=["pc", "celular", "compatibilidad"], default="pc"); p.add_argument("--referencia", help="imagen contra la que entrenar")
    p.add_argument("--cuadros", type=int, default=48); p.add_argument("--muestras", type=int, default=48)
    p.add_argument("--siempre", type=int, default=320); p.add_argument("--por-tramo", type=int, default=45)

    p = add("add", cmd_add,''')
p='kernel_ai/ui/js/app.js'
ed(p,'  produce: { icon: "brush", load: () => import("./views/produce.js") },','''  produce: { icon: "brush", load: () => import("./views/produce.js") },
  scenes: { icon: "layers", load: () => import("./views/scenes.js") },''')
ed('pyproject.toml','"pro3d/godot/*"]','"pro3d/godot/*", "pro3d/escenas/*.json"]')
