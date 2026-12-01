"""Genera GUIA_COMPLETA_PARA_CHAT_NUEVO.md incrustando el código fuente actual de render/ en la plantilla.
Uso: python3 tools/build_guide.py   (desde la carpeta zarigueya-demo)"""
import os, re
base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tpl = open(os.path.join(base, 'tools', 'guia_template.md'), encoding='utf-8').read()

def code(m):
    name = m.group(1)
    src = open(os.path.join(base, 'render', name), encoding='utf-8').read()
    return f'### `render/{name}`\n\n```python\n{src.rstrip()}\n```\n'

out = re.sub(r'<<<CODE (\S+)>>>', code, tpl)
open(os.path.join(base, 'GUIA_COMPLETA_PARA_CHAT_NUEVO.md'), 'w', encoding='utf-8').write(out)
print('guía generada:', len(out), 'caracteres')
