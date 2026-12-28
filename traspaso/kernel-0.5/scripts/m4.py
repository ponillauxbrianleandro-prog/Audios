p='kernel_ai/core/schema.py'; s=open(p).read()
s=s.replace('''def current() -> int:''','''@migration(4)
def _perfiles(home):
    """0.5: aparece `profiles/` (estilo, personaje, prenda y escenario con versiones). No toca nada existente."""
    (home / "profiles").mkdir(exist_ok=True)


def current() -> int:''')
open(p,'w').write(s)
