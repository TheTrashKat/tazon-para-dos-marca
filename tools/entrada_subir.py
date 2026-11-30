"""Subir material desde el PC a la entrada de Drive (página /subir de Publicaciones, :8790).

Crea una carpeta en la raíz de entrada_material.json (la misma que vigila tools/entrada_material.py),
copia los archivos, escribe info.json y LISTO.txt. Desde ahí sigue el flujo de siempre: el vigilante
genera la pieza y queda «pendiente de aprobación» en Publicaciones. Nada se publica solo.

Rutas (las llama publicaciones_admin.py):
  GET  /subir                         página
  GET  /api/subir/estado              carpetas de la entrada con su estado + opciones del formulario
  POST /api/subir/nueva               {titulo, texto, fecha, redes, receta, consentimiento, nombre} → {carpeta}
  POST /api/subir/archivo?carpeta=&nombre=   cuerpo = bytes del archivo (se escribe por partes)
  POST /api/subir/listo               {carpeta} → LISTO.txt (empieza en ~30 s)
"""
import datetime as dt
import json
import pathlib
import re
import unicodedata
import urllib.parse

import entrada_material as EM
import registro_publicaciones as REG

PAGINA = pathlib.Path(__file__).with_name("entrada_subir.html")
CARPETA_OK = re.compile(r"^\d{4}-\d\d-\d\d_[a-z0-9_]{1,50}$")
MAX_BYTES = 4 * 1024 ** 3          # 4 GB por archivo
EXTS = EM.EXT_IMG | EM.EXT_VID | EM.EXT_AUD


def _slug(t):
    t = unicodedata.normalize("NFKD", str(t)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", t.lower()).strip("_")[:40] or "material"


def _raiz():
    r = pathlib.Path(EM.cfg()["raiz"])
    if not r.is_dir():
        raise ValueError(f"no encuentro la carpeta de entrada en Drive ({r}). ¿Google Drive está abierto?")
    return r


def _carpeta(nombre):
    if not CARPETA_OK.match(str(nombre or "")):
        raise ValueError("carpeta no válida")
    d = _raiz() / nombre
    if not d.is_dir():
        raise LookupError("esa carpeta ya no existe")
    return d


def _nombre_archivo(nombre):
    p = pathlib.PurePath(str(nombre or "")).name            # sin rutas
    base, ext = p.rsplit(".", 1) if "." in p else (p, "")
    ext = "." + ext.lower()
    if ext not in EXTS:
        raise ValueError(f"«{p}» no es foto, video ni audio ({', '.join(sorted(EXTS))})")
    return _slug(base)[:60] + ext


def estado():
    c = EM.cfg()
    try:
        carpetas = EM.escanear(_raiz(), c)
        error = ""
    except ValueError as e:
        carpetas, error = {}, str(e)
    lista = []
    for d, (est, det) in sorted(carpetas.items(), key=lambda kv: kv[0].stat().st_mtime, reverse=True)[:30]:
        info = EM.leer(d / "info.json", {}) or {}
        lista.append({"carpeta": d.name, "estado": est, "detalle": det, "titulo": info.get("titulo", ""),
                      "archivos": [p.name for p in EM.medios_de(d)]})
    return {"raiz": c["raiz"], "error": error, "carpetas": lista,
            "redes": list(REG.cargar()["redes"]), "recetas": list(EM.RECETAS),
            "consentimientos": list(EM.CONSENTIMIENTOS), "receta_def": c.get("receta", "general")}


def nueva(d):
    raiz = _raiz()
    fecha = str(d.get("fecha") or dt.date.today().isoformat())[:10]
    dt.date.fromisoformat(fecha)
    if d.get("consentimiento") not in EM.CONSENTIMIENTOS:
        raise ValueError("elige el consentimiento: es obligatorio en este espacio seguro")
    base = f"{fecha}_{_slug(d.get('nombre') or d.get('titulo') or 'material')}"
    nombre, n = base, 2
    while (raiz / nombre).exists():
        nombre, n = f"{base}_{n}", n + 1
    redes_validas = set(REG.cargar()["redes"])
    info = {"titulo": str(d.get("titulo") or "").strip()[:300], "texto": str(d.get("texto") or "").strip()[:2000],
            "fecha": fecha, "redes": [r for r in (d.get("redes") or []) if r in redes_validas],
            "receta": d.get("receta") if d.get("receta") in EM.RECETAS else "general",
            "consentimiento": d["consentimiento"], "tipo": "material", "_origen": "subido desde /subir"}
    info = {k: v for k, v in info.items() if v not in ("", [])}
    carpeta = raiz / nombre
    carpeta.mkdir()
    (carpeta / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "carpeta": nombre}


def guardar_archivo(handler, query):
    """Lee el cuerpo por partes y lo escribe en la carpeta. Devuelve dict para _json."""
    q = urllib.parse.parse_qs(query)
    d = _carpeta((q.get("carpeta") or [""])[0])
    if (d / "_PROCESADO.txt").exists():
        raise ValueError("esa carpeta ya se procesó: crea una nueva")
    nombre = _nombre_archivo((q.get("nombre") or [""])[0])
    largo = int(handler.headers.get("Content-Length", 0))
    if largo <= 0 or largo > MAX_BYTES:
        raise ValueError("archivo vacío o de más de 4 GB")
    destino, n = d / nombre, 2
    while destino.exists():
        destino, n = d / f"{pathlib.Path(nombre).stem}_{n}{pathlib.Path(nombre).suffix}", n + 1
    tmp = destino.with_name("~" + destino.name)          # el vigilante ignora los «~…» mientras se copia
    falta = largo
    with open(tmp, "wb") as f:
        while falta:
            trozo = handler.rfile.read(min(1 << 20, falta))
            if not trozo:
                break
            f.write(trozo)
            falta -= len(trozo)
    if falta:
        tmp.unlink(missing_ok=True)
        raise ValueError("la subida se cortó; vuelve a intentarlo")
    tmp.replace(destino)
    return {"ok": True, "archivo": destino.name}


def listo(d):
    c = _carpeta(d.get("carpeta"))
    if not EM.medios_de(c):
        raise ValueError("la carpeta no tiene fotos, video ni audio todavía")
    (c / "LISTO.txt").write_text("subido desde /subir\n", encoding="utf-8")
    return {"ok": True}


def http_get(h, ruta):
    if ruta == "/subir":
        datos = PAGINA.read_bytes()
        h.send_response(200)
        h.send_header("Content-Type", "text/html; charset=utf-8")
        h.send_header("Content-Length", str(len(datos)))
        h.end_headers()
        h.wfile.write(datos)
        return True
    if ruta == "/api/subir/estado":
        h._json(estado())
        return True
    return False


def http_post(ruta, cuerpo):
    accion = ruta.rsplit("/", 1)[-1]
    if accion == "nueva":
        return nueva(cuerpo)
    if accion == "listo":
        return listo(cuerpo)
    raise LookupError("acción desconocida")
