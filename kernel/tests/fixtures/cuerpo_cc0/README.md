# Cuerpo humano de referencia (CC0)

`humano_cc0.npz` (≈ 0,5 MB) guarda seis cuerpos humanos reales —**hombre y mujer neutros, adulto joven, razas mezcladas en partes iguales, de peso medio, mínimo y máximo**— como vértices (float16,
1 unidad = 1 dm), los triángulos de la piel (compartidos) y la parte del cuerpo de cada vértice (cabeza, torso, brazos, manos, piernas, pies). Lo usa `kernel_ai/character/solid/verdad.py` para medir el 3D por capas
con una vista que `capas.construir` no vio: de un dibujo solo se ve el frente; de esta malla se conoce también el costado.

## De dónde sale y con qué licencia

* Repositorio: <https://github.com/makehumancommunity/makehuman>, commit `a8bc2d5` (clon superficial, solo lectura).
* **Los datos son CC0 1.0**: `LICENSE.md` §C («The base mesh and proxies · Targets and modifiers · Textures · … have been released under CC0 1.0 Universal») y `LICENSE.ASSETS.md` (texto de CC0); cada
  `.obj` y `.target` lo repite en su cabecera («This asset was explicitly released as CC0 in september 2020»). **El código de MakeHuman es AGPL y no se usa ni se copia**: `verdad.regenerar` solo lee
  archivos de datos.
* Archivos usados: `makehuman/data/3dobjs/base.obj` (grupo `body`: 13.380 vértices, 26.756 triángulos), `makehuman/data/targets/macrodetails/{african,asian,caucasian}-{female,male}-young.target`,
  `makehuman/data/targets/macrodetails/universal-{female,male}-young-averagemuscle-{minweight,maxweight}.target` y `makehuman/data/rigs/default_weights.mhw` (pesos por hueso, para etiquetar cada vértice con el
  hueso de mayor peso).
* Construcción: base + Σ razas (⅓) · peso de género · target(raza, género, joven) [+ peso de género · target universal de peso mínimo/máximo, músculo medio]. Los targets «universales» de peso y músculo
  medios están vacíos: el cuerpo de peso medio es la base más los targets de raza y género.

Huella: SHA-256 de `V_hombre` (float16, en el orden guardado) = `44ea654c05461c6fedfce1a771c4830db3a5415b9186e92b57202fc06ac85dc1` (la fija `tests/test_verdad_cuerpo.py`: si se regenera desde otro commit de MakeHuman hay que actualizarla junto con este archivo y con `FUENTE` en `verdad.py`).

## Cómo se rehace

```
git clone --depth 1 https://github.com/makehumancommunity/makehuman /ruta/makehuman        # con GIT_LFS_SKIP_SMUDGE=1
cd kernel && python -c "from kernel_ai.character.solid import verdad; print(verdad.regenerar('/ruta/makehuman'))"
python -m kernel_ai.character.solid.verdad ../demo/replica/solido/verdad_de_cuerpo          # cifras + hojas (≈ 1 min)
```

## Qué NO es

Es UNA malla media, no personas medidas: no hay variación individual ni dibujos estilizados; está en A-pose (los brazos salen unos 38° de la vertical y un poco hacia adelante, algo que de frente no se ve);
la partición en partes sale del hueso de mayor peso (bordes irregulares). Sirve para decir cuánto se parece el costado del 3D a un cuerpo real; no dice nada de textura, ropa ni pose.
