"""Vocabulario técnico de arte 2D y 3D, animación, juegos, mecánica y cine, en castellano e inglés.

Sirve para dos cosas y nada más: (1) buscar mejor (el término en inglés y sus sinónimos) y (2) cambiar parámetros del dibujante cuando el término tiene un efecto
real. Los que no lo tienen quedan como «solo conocido»: Kernel sabe qué son para buscarlos, no dice que sepa hacerlos."""
from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

# área: «castellano=inglés|sinónimos…» separados por «;»
_TERMINOS = {
    "dibujo y pintura": "boceto=sketch|rough; línea de acción=line of action; gesto=gesture drawing; construcción=construction drawing; silueta=silhouette; contorno=outline|contour; "
        "peso de línea=line weight|line variation; entintado=inking; color base=flat color|base color; capa=layer; máscara de recorte=clipping mask; bloqueo de alfa=alpha lock; "
        "modo de fusión=blend mode; multiplicar=multiply; superponer=overlay; difuminado=smudge|blending; pincel seco=dry brush; veladura=glazing; empaste=impasto; "
        "degradado=gradient; tramado=hatching; tramado cruzado=cross hatching; punteado=stippling; valor=value|tonal value; saturación=saturation; temperatura de color=color temperature; "
        "paleta=color palette; armonía complementaria=complementary colors; claroscuro=chiaroscuro; perspectiva atmosférica=atmospheric perspective; punto de fuga=vanishing point; "
        "escorzo=foreshortening; lineart=line art; cel shading=cel shading|toon shading; acuarela=watercolor; gouache=gouache; óleo=oil painting; pintado digital=digital painting; "
        "pintado a mano=hand painted; pixel art=pixel art|sprite art",
    "anatomía y personaje": "canon de proporciones=proportion canon|head units; hoja de modelo=model sheet|turnaround|character sheet; tres cuartos=three quarter view; perfil=profile view; "
        "cara delgada=thin face; luz dramática=dramatic lighting; cabeza inclinada=head tilted down; cara ovalada=oval face; cara redonda=round face; cara triangular=heart shaped face; mentón marcado=strong chin; nariz ancha=wide nose; nariz respingada=upturned nose; "
        "labios gruesos=full lips; labios finos=thin lips; ojos grandes=large eyes; ojos rasgados=narrow eyes; pecas=freckles; cicatriz=scar; expresión=facial expression; sonrisa=smile|smiling; mirada serena=calm expression|serene; gesto serio=serious expression; gesto enojado=angry expression|frown; gesto triste=sad expression; gesto de sorpresa=surprised expression; "
        "clavícula=clavicle; escápula=scapula; mechón=hair strand|hair clump; flequillo=bangs|fringe; cola de caballo=ponytail; rodete=hair bun; pelo lacio=straight hair; "
        "pelo ondulado=wavy hair; pelo rizado=curly hair; pelo corto=short hair; pelo largo=long hair",
    "ropa y materiales": "caída de la tela=fabric drape; pliegue=fold|wrinkle; pliegue de compresión=compression fold; pliegue en tensión=tension fold; costura=seam|stitching; "
        "dobladillo=hem; solapa=lapel; solapa de bolsillo=pocket flap; punto acanalado=ribbed knit; sarga=twill; lona=canvas fabric; mezclilla=denim; cuero=leather; cuero gastado=worn leather|distressed leather; "
        "ropa gastada=weathered clothing|battle worn; gamuza=suede; lana=wool; seda=silk; metal oxidado=rusty metal; hebilla=buckle; morral=satchel|messenger bag; gabardina=trench coat; "
        "campera larga=long coat; campera corta=short jacket; armadura=armor; capucha=hood; guantes=gloves; bufanda=scarf",
    "3D": "topología=topology|edge flow; quads=quad mesh; retopología=retopology; despliegue UV=UV unwrapping; texel=texel density; mapa de normales=normal map; "
        "mapa de rugosidad=roughness map; mapa metálico=metallic map; oclusión ambiental=ambient occlusion; PBR=physically based rendering; dispersión subsuperficial=subsurface scattering; "
        "anisotropía=anisotropy; esculpido=sculpting; bake=texture baking; nivel de detalle=LOD|level of detail; esqueleto=rig|armature; pesos=weight painting|skinning; "
        "cinemática inversa=inverse kinematics|IK; morfos=blend shapes|shape keys; simulación de tela=cloth simulation; pelo por hebras=hair strands|groom; tarjetas de pelo=hair cards; "
        "trazado de caminos=path tracing; mapa HDR=HDRI; impostor=impostor|billboard; instanciado=instancing",
    "animación": "cuadro clave=keyframe; intermedio=in between; anticipación=anticipation; aplastar y estirar=squash and stretch; acción secundaria=secondary action; "
        "superposición de acción=overlapping action|follow through; aceleración suave=ease in ease out|slow in slow out; arco=arcs; puesta en escena=staging; pose a pose=pose to pose; "
        "ciclo de caminata=walk cycle; ciclo de carrera=run cycle; reposo=idle animation; contacto=contact pose; smear=smear frame; animación limitada=limited animation; "
        "a dos=on twos; sakuga=sakuga; frame de impacto=impact frame; línea de velocidad=speed lines; sincronía labial=lip sync; squash=squash; rotoscopia=rotoscoping; "
        "captura de movimiento=motion capture; árbol de animación=animation tree|blend tree; raíz en movimiento=root motion",
    "juegos": "sensación de juego=game feel|juice; tiempo de coyote=coyote time; búfer de entrada=input buffering; cámara en tercera persona=third person camera; "
        "plano de juego=gameplay loop; diseño de niveles=level design; bloque gris=greybox|blockout; punto de control=checkpoint; interfaz en pantalla=HUD; diégesis=diegetic UI; "
        "máquina de estados=state machine; árbol de comportamiento=behavior tree; navegación=navmesh|navigation mesh; colisión=collision; sacudida de cámara=screen shake; "
        "parada de impacto=hit stop; partículas=particles|VFX; metroidvania=metroidvania; roguelike=roguelike; plataformas=platformer; sigilo=stealth; supervivencia=survival horror; "
        "facción=faction; árbol de habilidades=skill tree; inventario=inventory system",
    "mecánica y objetos": "engranaje=gear; polea=pulley; bisagra=hinge; pistón=piston; biela=connecting rod; resorte=spring; leva=cam mechanism; cadena=chain drive; "
        "remache=rivet; soldadura=weld seam; perno=bolt; palanca=lever; articulación esférica=ball joint; amortiguador=shock absorber; chasis=chassis; panelado=panel lines|greeble",
    "cine y luz": "luz principal=key light; luz de relleno=fill light; contraluz=rim light|back light; luz cenital=top light; bajo contraste=high key; alto contraste=low key; "
        "profundidad de campo=depth of field; distancia focal=focal length; plano detalle=close up; plano americano=cowboy shot; plano general=wide shot; contrapicado=low angle; "
        "picado=high angle; etalonaje=color grading; mapeo de tonos=tone mapping; niebla volumétrica=volumetric fog; resplandor=bloom; grano=film grain",
    "estilo": "realista=realistic|photorealistic; semirrealista=semi realistic; anime=anime style; dibujo animado=cartoon; cómic=comic book style; ligne claire=clear line; "
        "estilizado=stylized; bajo poligonaje=low poly; pictórico=painterly; terror=horror aesthetic; steampunk=steampunk; ciberpunk=cyberpunk; art déco=art deco; art nouveau=art nouveau",
}

# término en castellano -> cambios en la ficha del dibujante («a.b» = ficha[a][b]); «acabado» elige el acabado
EFECTOS = {
    "cara delgada": {"rasgos.cara_llena": -0.9, "rasgos.cara_redonda": -0.6, "rasgos.menton_ancho": -0.6},
    "cara ovalada": {"rasgos.cara_ovalada": 0.8}, "cara redonda": {"rasgos.cara_redonda": 0.7}, "cara triangular": {"rasgos.cara_triangulo": 0.6},
    "mentón marcado": {"rasgos.menton_ancho": 0.5, "rasgos.menton_salido": 0.3}, "nariz ancha": {"rasgos.nariz_ancha": 0.5}, "nariz respingada": {"rasgos.nariz_punta": 0.6},
    "labios gruesos": {"rasgos.labio_sup": 0.6, "rasgos.labio_inf": 0.7}, "labios finos": {"rasgos.labio_sup": -0.5, "rasgos.labio_inf": -0.5},
    "ojos grandes": {"rasgos.ojo_grande": 0.8, "rasgos.ojo_abierto": 0.2}, "ojos rasgados": {"rasgos.ojo_abierto": -0.6},
    "sonrisa": {"expresion": "sonrisa"}, "mirada serena": {"expresion": "serena"}, "gesto serio": {"expresion": "seria"}, "gesto enojado": {"expresion": "enojada"},
    "gesto triste": {"expresion": "triste"}, "gesto de sorpresa": {"expresion": "sorprendida"},
    "luz dramática": {"luz": "dramática"}, "cabeza inclinada": {"pose": "cabeza inclinada"},
    "pecas": {"pecas": 1.0}, "cuero gastado": {"desgaste": 1.0}, "ropa gastada": {"desgaste": 1.0},
    "pelo lacio": {"pelo.onda": 0.05}, "pelo ondulado": {"pelo.onda": 0.75}, "pelo rizado": {"pelo.onda": 1.0, "pelo.volumen": 1.3},
    "pelo corto": {"pelo.largo": "corto"}, "pelo largo": {"pelo.largo": "largo"},
    "campera larga": {"ropa.largo_campera": "rodilla"}, "gabardina": {"ropa.largo_campera": "rodilla"}, "campera corta": {"ropa.largo_campera": "cadera"},
    "realista": {"acabado": "3d"}, "pintado a mano": {"acabado": "hibrido"}, "pictórico": {"acabado": "hibrido"}, "lineart": {"acabado": "2d"}, "cel shading": {"acabado": "cel"},
}


def plano(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", (t or "").lower()) if unicodedata.category(c) != "Mn")


RECETARIO = Path(__file__).with_name("tecnicas")


def _efecto(texto: str) -> dict | None:
    """«a.b=1; c=palabra» -> {"a.b": 1.0, "c": "palabra"}."""
    out = {}
    for par in texto.split(";"):
        clave, sep, valor = par.partition("=")
        if sep:
            try:
                out[clave.strip()] = float(valor)
            except ValueError:
                out[clave.strip()] = valor.strip()
    return out or None


def _recetario():
    """Las líneas de `tecnicas/*.txt`: nombre | inglés, otras formas | qué es | efecto."""
    for archivo in sorted(RECETARIO.glob("*.txt")):
        if archivo.name == "LEEME.txt":
            continue
        for linea in archivo.read_text(encoding="utf-8").splitlines():
            partes = [x.strip() for x in linea.split("|")]
            if len(partes) >= 3 and partes[0]:
                yield archivo.stem, partes[0], [x.strip() for x in partes[1].split(",") if x.strip()], partes[2], _efecto(partes[3]) if len(partes) > 3 else None


@lru_cache(maxsize=1)
def terminos() -> tuple:
    out: dict = {}
    for area, bloque in _TERMINOS.items():
        for item in bloque.split(";"):
            es, _, en = item.strip().partition("=")
            ingles = [x.strip() for x in en.split("|") if x.strip()]
            out[plano(es.strip())] = {"es": es.strip(), "en": ingles[0], "sinonimos": ingles[1:], "area": area, "que": "", "efecto": EFECTOS.get(es.strip())}
    for area, es, formas, que, efecto in _recetario():
        d = out.get(plano(es))
        if d is None:
            out[plano(es)] = {"es": es, "en": formas[0] if formas else es, "sinonimos": formas[1:], "area": area, "que": que, "efecto": efecto}
        else:                                                          # ya estaba: se suman las formas, la explicación y el efecto
            d["sinonimos"] += [x for x in formas if x != d["en"] and x not in d["sinonimos"]]
            d["que"] = d["que"] or que
            d["efecto"] = {**(d["efecto"] or {}), **(efecto or {})} or None
    return tuple(out.values())


@lru_cache(maxsize=1)
def fuentes() -> dict:
    """término -> artículo para leer más (verificado que existe con tools/verificar_fuentes.py)."""
    try:
        return json.loads((RECETARIO / "fuentes.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def buscar(texto: str = "", area: str = "", con_efecto: bool = False) -> list:
    """Para consultar el recetario: por palabra (en cualquier idioma o en la explicación), por campo o solo lo que cambia el dibujo."""
    q = plano(texto).strip()
    return [d for d in terminos() if (not area or d["area"] == area) and (not con_efecto or d["efecto"])
            and (not q or any(q in plano(x) for x in (d["es"], d["en"], d["que"], *d["sinonimos"])))]


def reconocer(texto: str) -> list:
    """Los términos que aparecen en el texto (en cualquiera de los dos idiomas), los más largos primero y sin solaparse."""
    t = " " + re.sub(r"[^\w]+", " ", plano(texto)) + " "
    hallados, ocupado = [], [False] * len(t)
    formas = sorted(((re.sub(r"[^\w]+", " ", plano(f)), d) for d in terminos() for f in (d["es"], d["en"], *d["sinonimos"])), key=lambda x: -len(x[0]))
    for forma, d in formas:
        i = t.find(f" {forma} ")
        if i >= 0 and not any(ocupado[i + 1:i + 1 + len(forma)]):
            ocupado[i + 1:i + 1 + len(forma)] = [True] * len(forma)
            if d not in hallados:
                hallados.append(d)
    return hallados


def expandir(texto: str, maximo: int = 8) -> list:
    """Consultas técnicas en inglés para buscar lo que el texto nombra."""
    out = []
    for d in reconocer(texto):
        for forma in (d["en"], *d["sinonimos"]):
            if forma not in out:
                out.append(forma)
    return out[:maximo]


def aplicar(ficha: dict, texto: str) -> list:
    """Cambia la ficha según los términos con efecto. -> [{"termino", "efecto"}] para poder decir qué se aplicó y qué quedó solo conocido."""
    informe = []
    for d in reconocer(texto):
        for clave, valor in (d["efecto"] or {}).items():
            destino = ficha
            *ruta, ultima = clave.split(".")
            for r in ruta:
                destino = destino.setdefault(r, {})
            destino[ultima] = valor
        informe.append({"termino": d["es"], "efecto": d["efecto"] or "solo conocido"})
    return informe
