"""Procesador de imágenes → publicaciones (pendientes de aprobación).

Vigila la carpeta de entrada (tools/publicaciones_auto.json → carpeta_entrada). Por cada imagen nueva:
  1. La IA local (Ollama, modelo con visión) la analiza y devuelve JSON: tipo, títulos y textos.
  2. Con esos datos llena la plantilla del kit que dice el registro brand/publicaciones.json
     (tipo ludoteca o mesas_semana, formato de rotacion_config.json → formato) y renderiza PNG.
  3. La deja en salida/rotacion/estado.json como "pendiente_aprobacion" → la ves y apruebas en
     la página de administración (http://127.0.0.1:8790). Nada sale a ninguna red desde aquí.
Lo ya procesado queda en bandeja/procesados.json (no se repite).

Uso:  python -I tools/publicaciones_auto.py            vigila la carpeta (cada 10 s)
      python -I tools/publicaciones_auto.py --una-vez  procesa lo que haya y termina
"""
import base64, datetime as dt, json, pathlib, re, shutil, subprocess, sys, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import registro_publicaciones as registro  # noqa: E402  (brand/publicaciones.json: qué plantilla usa cada tipo)
CFG = json.loads((ROOT / "tools" / "publicaciones_auto.json").read_text(encoding="utf-8"))
ROT_CFG = json.loads((ROOT / "tools" / "rotacion_config.json").read_text(encoding="utf-8"))
ENTRADA = pathlib.Path(CFG["carpeta_entrada"])
OUT = ROOT / "salida" / "rotacion"
ESTADO = OUT / "estado.json"
BANDEJA = ROOT / "bandeja"
PROCESADOS = BANDEJA / "procesados.json"
EXT = {".png", ".jpg", ".jpeg", ".webp"}
FORMATO = ROT_CFG.get("formato", "post")   # formato del registro para las piezas automáticas

PROMPT = """Eres el asistente de redes de Tazón para Dos, un espacio de juegos de mesa y rol en Bogotá (Engativá).
Mira la imagen y responde SOLO un JSON con estas claves:
- "tipo": "juegos" si muestra juegos de mesa, cartas, tablero o miniaturas; "mesas" si muestra una mesa de rol o una partida; "otro" si no encaja.
- "titulo": título corto en mayúsculas para la pieza (máximo 4 palabras).
- "juegos": lista de hasta 4 objetos {"nombre": "...", "descripcion": "..."}. Incluye un juego SOLO si su nombre está escrito y legible en la imagen (en la caja, la carta o el tablero). No adivines ni completes nombres a partir de la forma o los colores; si no hay nombres legibles, lista vacía.
- "mesas": lista de hasta 3 objetos {"nombre": "...", "tipo": "Campaña" o "One Shot", "descripcion": "...", "nivel": "..."} solo si la imagen muestra partidas o sus datos; si no, lista vacía.
- "texto": un párrafo corto, cálido e incluyente en español colombiano, sin signos de exclamación en exceso y sin inventar horarios ni precios.
Nunca describas ni identifiques personas. No inventes datos que no estén en la imagen."""


def leer(ruta, defecto):
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else defecto


def guardar(ruta, obj):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def analizar(imagen: pathlib.Path) -> dict:
    """Pide a Ollama (visión) el análisis de la imagen. Devuelve dict o levanta excepción."""
    b64 = base64.b64encode(imagen.read_bytes()).decode("ascii")
    cuerpo = {"model": CFG["modelo_vision"], "stream": False, "format": "json", "think": False,
              "messages": [{"role": "user", "content": PROMPT, "images": [b64]}]}
    req = urllib.request.Request(CFG["ollama_url"] + "/api/chat", data=json.dumps(cuerpo).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=CFG.get("timeout_segundos", 600)) as r:
        respuesta = json.loads(r.read().decode("utf-8"))["message"]["content"]
    return json.loads(respuesta)


def limpiar(s: str) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()


def construir(analisis: dict, imagen: pathlib.Path, nombre: str):
    """Devuelve (trabajo_json, texto, tipo) o None si la imagen no encaja en una plantilla."""
    rot = ROT_CFG
    base = {"invita": "Tazón para Dos te invita", "lugar": rot["lugar"], "contacto": rot["contacto"]}
    if analisis.get("tipo") == "juegos" and analisis.get("juegos"):
        v = {**base, "receta": "general", "invertir": False, "foto": str(imagen).replace("\\", "/"),
             "titulo": limpiar(analisis.get("titulo", "Juegos de mesa"))[:40],
             "subtitulo": "Juegos de mesa en Tag Tabú",
             "fecha": rot["fecha_evento"].split(" · ")[0], "hora": rot["fecha_evento"].split(" · ")[1]}
        for i, j in enumerate(analisis["juegos"][:4], 1):
            v[f"j{i}"], v[f"d{i}"] = limpiar(j.get("nombre")), limpiar(j.get("descripcion"))
        plantilla, tipo = registro.plantilla("ludoteca", FORMATO), "juegos"
    elif analisis.get("tipo") == "mesas" and analisis.get("mesas"):
        v = {**base, "fondo": "completo", "titulo": "Sábado", "subtitulo": limpiar(analisis.get("titulo", "Mesas de rol"))[:40],
             "info": rot["fecha_evento"]}
        for i, m in enumerate(analisis["mesas"][:3], 1):
            v[f"n{i}"], v[f"t{i}"] = limpiar(m.get("nombre")), limpiar(m.get("tipo", "Campaña"))
            v[f"i{i}"], v[f"h{i}"] = "", ""              # horario y hora: los pones tú en el editor
            v[f"b{i}"], v[f"d{i}"], v[f"p{i}"] = "", limpiar(m.get("descripcion")), limpiar(m.get("nivel"))
            v[f"m{i}"], v[f"c{i}"] = "[MÁSTER]", "#FFE600"
            v[f"url{i}"] = ""
        plantilla, tipo = registro.plantilla("mesas_semana", FORMATO), "mesas"
    else:
        return None
    trabajo = [{"template": plantilla, "values": v, "output": f"salida/rotacion/{nombre}.png"}]
    texto = limpiar(analisis.get("texto", ""))
    lineas = [f"🎲 {v['titulo'] if tipo == 'juegos' else v['subtitulo']}", "", texto, "",
              rot["fecha_evento"], rot["lugar"], f"Reserva: {rot['contacto']}", rot["usuario"]]
    return trabajo, "\n".join(lineas), tipo


def procesar(imagen: pathlib.Path) -> str:
    registro = leer(PROCESADOS, {})
    sid = re.sub(r"[^A-Za-z0-9_-]", "_", imagen.stem)[:40]
    nombre = f"auto_{dt.datetime.now():%Y%m%d_%H%M%S}_{sid}"
    try:
        analisis = analizar(imagen)
    except Exception as e:
        registro[imagen.name] = {"estado": "error_ia", "detalle": str(e)[:200]}
        guardar(PROCESADOS, registro)
        return "error_ia"
    resultado = construir(analisis, imagen, nombre)
    if resultado is None:
        registro[imagen.name] = {"estado": "revision_manual", "analisis": analisis}
        guardar(PROCESADOS, registro)
        return "revision_manual"
    trabajo, texto, tipo = resultado
    OUT.mkdir(parents=True, exist_ok=True)
    jf = OUT / f"{nombre}.json"
    guardar(jf, trabajo)
    subprocess.run([sys.executable, "-I", str(ROOT / "tools" / "render_editor.py"), str(jf)], check=True, cwd=str(ROOT))
    (OUT / f"{nombre}.txt").write_text(texto, encoding="utf-8")
    estado = leer(ESTADO, {"siguiente": 0, "ultima": None, "cola": []})
    estado["cola"].append({"id": nombre, "fecha": dt.date.today().isoformat(), "tipo": tipo,
                           "titulo": trabajo[0]["values"].get("titulo") if tipo == "juegos" else trabajo[0]["values"]["subtitulo"],
                           "estado": "pendiente_aprobacion", "origen": imagen.name})
    guardar(ESTADO, estado)
    registro[imagen.name] = {"estado": "pendiente_aprobacion", "pieza": nombre}
    guardar(PROCESADOS, registro)
    return "pendiente_aprobacion"


def pendientes() -> list[pathlib.Path]:
    if not ENTRADA.exists():
        return []
    vistos = leer(PROCESADOS, {})
    return sorted(p for p in ENTRADA.iterdir() if p.suffix.lower() in EXT and p.name not in vistos)


def main():
    ENTRADA.mkdir(parents=True, exist_ok=True)
    if "--una-vez" in sys.argv:
        for p in pendientes():
            print(p.name, "->", procesar(p))
        return
    import os, atexit
    PID = OUT / "publicaciones_auto.pid"
    OUT.mkdir(parents=True, exist_ok=True)
    PID.write_text(str(os.getpid()), encoding="utf-8")
    atexit.register(lambda: PID.unlink(missing_ok=True))
    print(f"Vigilando {ENTRADA} (cada {CFG['intervalo_segundos']} s). Ctrl+C para detener.")
    while True:
        for p in pendientes():
            print(dt.datetime.now().isoformat(timespec="seconds"), p.name, "->", procesar(p), flush=True)
        time.sleep(CFG["intervalo_segundos"])


if __name__ == "__main__":
    main()
