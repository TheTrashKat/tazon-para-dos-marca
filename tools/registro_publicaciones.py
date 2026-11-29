"""Lector del registro único de publicaciones (brand/publicaciones.json).

Responde dos preguntas para todo el proyecto:
  - ¿qué plantilla del kit uso para el tipo X en el formato Y?   plantilla("mesa", "post", familia="boleto")
  - ¿qué formatos y rutas acepta la red Z?                       red("facebook")

Uso por consola:
  python -I tools/registro_publicaciones.py            # tabla tipo × formato
  python -I tools/registro_publicaciones.py --validar  # comprueba que cada plantilla exista en editor/templates.js
"""
import functools
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
REGISTRO = ROOT / "brand" / "publicaciones.json"
TEMPLATES = ROOT / "editor" / "templates.js"
# Plantillas que no viven en templates.js (las genera otro motor).
EXTERNAS = {"estudio_tiktok", "montaje_editorial"}


@functools.lru_cache(maxsize=1)
def cargar():
    return json.loads(REGISTRO.read_text(encoding="utf-8"))


def tipos():
    return list(cargar()["tipos"])


def red(nombre):
    redes = cargar()["redes"]
    if nombre not in redes:
        raise KeyError(f"red desconocida: {nombre} (hay: {', '.join(redes)})")
    return redes[nombre]


def familias(tipo):
    return list(cargar()["tipos"][tipo].get("familias", {}))


def plantilla(tipo, formato, familia=None):
    """Id de plantilla del kit para (tipo, formato). None si el tipo no tiene ese formato."""
    t = cargar()["tipos"].get(tipo)
    if t is None:
        raise KeyError(f"tipo desconocido: {tipo} (hay: {', '.join(tipos())})")
    fams = t.get("familias")
    if fams and formato in ("post", "historia"):
        fam = familia if familia in fams else next(iter(fams))
        return fams[fam].get(formato)
    return t.get(formato)


def formato_para_red(tipo, nombre_red, con_enlace=False):
    """Formato que conviene mandar a una red: el enlace 1.91:1 si hay link y la red lo acepta, si no el primero."""
    r = red(nombre_red)
    t = cargar()["tipos"][tipo]
    disponibles = [f for f in r["formatos"] if plantilla(tipo, f) or (f in ("post", "historia") and t.get("familias"))]
    if con_enlace and "enlace" in disponibles:
        return "enlace"
    sin_enlace = [f for f in disponibles if f != "enlace"]
    return sin_enlace[0] if sin_enlace else None


def plantillas_del_kit():
    src = TEMPLATES.read_text(encoding="utf-8")
    return set(re.findall(r'id: "([^"]+)"', src))


def validar():
    """Lista de problemas: plantillas del registro que no existen en el kit y redes mal referenciadas."""
    reg = cargar()
    kit = plantillas_del_kit()
    problemas = []
    for tipo, t in reg["tipos"].items():
        ids = []
        for clave, valor in t.items():
            if clave in ("nota", "redes", "subtipos"):
                continue
            if clave == "familias":
                for fam, d in valor.items():
                    ids += [(f"{fam}.{k}", v) for k, v in d.items()]
            elif isinstance(valor, str):
                ids.append((clave, valor))
        for donde, tid in ids:
            if tid not in kit and tid not in EXTERNAS:
                problemas.append(f"{tipo}.{donde}: la plantilla '{tid}' no existe en editor/templates.js")
        for r in t.get("redes", []):
            if r not in reg["redes"]:
                problemas.append(f"{tipo}: red desconocida '{r}'")
    for nombre, r in reg["redes"].items():
        if r.get("ruta_por_defecto") not in r.get("rutas", []):
            problemas.append(f"red {nombre}: ruta_por_defecto no está en rutas")
    return problemas


if __name__ == "__main__":
    if "--validar" in sys.argv:
        p = validar()
        print("\n".join(p) if p else "Registro OK: todas las plantillas existen en el kit.")
        sys.exit(1 if p else 0)
    for tipo in tipos():
        fila = {f: plantilla(tipo, f) for f in cargar()["formatos"]}
        print(tipo.ljust(14), "  ".join(f"{k}={v}" for k, v in fila.items() if v))
