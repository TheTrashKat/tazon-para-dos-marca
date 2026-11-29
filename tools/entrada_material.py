r"""Entrada de material desde Drive → piezas pendientes de aprobación en Publicaciones (:8790).

Vigila  <raiz>\<publicación>\   (raíz en tools/entrada_material.json; por defecto
        G:\Mi unidad\Juegos de rol\Tazón para Dos - Podcast\_entrada_material). Cada subcarpeta = UNA publicación con:
  - fotos (jpg, png, webp; heic si hay pillow-heif o un ffmpeg que lo lea), video (mp4, mov, m4v) y/o audio
    (mp3, wav, m4a, ogg, opus, flac, aac);
  - info.json opcional: {titulo, texto, fecha, redes[], receta, consentimiento: "caras_ok"|"solo_manos"|"sin_personas",
    tipo (por defecto "material")}. Plantilla: info.ejemplo.json y LEEME.txt (se copian a la raíz al primer arranque).
Empieza cuando la carpeta lleva 3 min sin cambios o tiene LISTO.txt (como la entrada de Drive del podcast).
Las carpetas rol_AAAA-MM-DD_* NO se procesan aquí: son sesiones del podcast (van por su _entrada).

Análisis por tipo (queda en salida\rotacion\<id>.analisis.json, con avisos si algo no estaba disponible):
  - IMAGEN: resolución, orientación, nitidez y brillo (eligen la mejor foto y el enfoque); visión de Ollama con la
    función analizar() de publicaciones_auto.py: descripción, propuesta de titular/texto y si hay personas o caras.
  - VIDEO: ffprobe (duración, orientación, audio), 3–6 fotogramas con la misma visión, transcripción con
    faster-whisper (propios.transcribir del Estudio TikTok, respeta podcast\tiktok\_gpu.lock), segmentos de 2,5–5 s
    con encuadre para tools/montaje.py (9x16, estilo editorial) y portada video_portada con el fotograma más claro.
    Si es corto (video_corto_s) se pasa como clip (recorte 9:16 con el encuadre) en vez de montaje.
  - AUDIO: transcripción, resumen (Ollama) y cita → plantilla audiograma + clip MP4 (imagen fija + audio).
Piezas (plantillas del registro brand/publicaciones.json → material): 1 foto → foto_post + foto_historia;
2 → foto_comparada; 3+ → collage; video → portada + MP4; audio → audiograma + MP4.

Consentimiento: sin info.json o sin consentimiento explícito la pieza queda con «falta confirmar consentimiento» y NO
se puede aprobar hasta marcarlo en la página. Si la visión ve caras/personas que contradicen info.json, también.
Las fotos originales NO se copian a ningún repo: se normalizan (sin EXIF/GPS) en salida\material\ (git-ignorado).
En la carpeta de Drive se escribe _PROCESADO.txt (pieza creada) o _FALLO.txt (bórralo o cambia algo para reintentar).

Uso:  python -I tools/entrada_material.py                 vigila la raíz (cada intervalo_s)
      python -I tools/entrada_material.py --una-vez       procesa lo que esté listo y termina
      python -I tools/entrada_material.py --estado        muestra el estado de cada carpeta
      python -I tools/entrada_material.py --carpeta X     procesa esa carpeta ya (sin esperar)
      Opciones de prueba: --raiz X (otra raíz), --salida X (otra carpeta de piezas, como publicaciones_admin --salida)
"""
import datetime as dt, hashlib, json, os, pathlib, re, shutil, subprocess, sys, threading, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO = ROOT.parent
sys.path.insert(0, str(ROOT / "tools"))
import registro_publicaciones as REG  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass

CFG_RUTA = ROOT / "tools" / "entrada_material.json"
EJEMPLO = ROOT / "tools" / "entrada_material_ejemplo"            # LEEME.txt + info.ejemplo.json (se copian a la raíz)
MATERIAL = ROOT / "salida" / "material"                         # fuentes normalizadas, fotogramas, guiones (git-ignorado)
TIKTOK = REPO / "podcast" / "tiktok"
CFG_DEF = {"raiz": r"G:\Mi unidad\Juegos de rol\Tazón para Dos - Podcast\_entrada_material",
           "estable_min": 3, "listo_espera_s": 30, "intervalo_s": 30, "video_corto_s": 12, "fotogramas": 5,
           "usar_vision": True, "usar_whisper": True, "gpu_espera_s": 600, "max_fotos_vision": 6,
           "receta": "general", "usuario": "@tazonparados", "reel_max_s": 30}
EXT_IMG = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}
EXT_VID = {".mp4", ".mov", ".m4v"}
EXT_AUD = {".mp3", ".wav", ".m4a", ".ogg", ".opus", ".flac", ".aac"}
IGNORAR = {"info.json", "listo.txt", "_procesado.txt", "_fallo.txt", "_aviso.txt", "leeme.txt", "desktop.ini", "thumbs.db"}
CONSENTIMIENTOS = ("caras_ok", "solo_manos", "sin_personas")
RECETAS = ("general", "mesa", "convocatoria", "podcast")
ENFOQUES = ("centro", "arriba", "abajo", "izquierda", "derecha")
PODCAST_RE = re.compile(r"^rol_\d{4}-\d\d-\d\d_")
PORTADA_PODCAST = ROOT / "plantillas" / "png" / "podcast_portada.png"    # foto del audiograma si no hay fotos
# plantillas que el registro aún no nombra para «material» y que sí existen en el kit (propuesta al coordinador)
RESPALDO_KIT = {"comparada": "foto_comparada", "portada_video": "video_portada", "audiograma": "audiograma"}

PROMPT_MATERIAL = """Eres el asistente de redes de Tazón para Dos, un espacio cultural de juegos de mesa y rol en Engativá, Bogotá.
Mira la imagen y responde SOLO un JSON con estas claves:
- "descripcion": una frase sobre lo que se ve (objetos, juego, ambiente). Nunca identifiques ni describas a las personas.
- "personas": true si aparece cualquier persona o parte de una (manos incluidas); si no, false.
- "caras": true si se ve alguna cara (aunque sea de lado o parcialmente); si no, false.
- "solo_manos": true si de las personas solo se ven manos o brazos; si no, false.
- "enfoque": dónde está lo más importante de la foto: "centro", "arriba", "abajo", "izquierda" o "derecha".
- "titulo": titular corto en mayúsculas para la publicación (máximo 4 palabras, termina en punto).
- "texto": un párrafo corto, cálido e incluyente en español colombiano (tú, plural "nosotros"), sin signos de
  exclamación en exceso y sin inventar fechas, horarios, precios ni nombres que no estén escritos en la imagen."""

_vision_lock = threading.Lock()


# ================================================================== configuración y utilidades
def cfg():
    datos = {}
    if CFG_RUTA.exists():
        try:
            datos = json.loads(CFG_RUTA.read_text(encoding="utf-8"))
        except ValueError as e:
            print(f"[aviso] {CFG_RUTA.name} no es JSON válido ({e}); uso los valores por defecto", flush=True)
    return {**CFG_DEF, **{k: v for k, v in datos.items() if not k.startswith("_")}}


def leer(ruta, defecto=None):
    try:
        return json.loads(pathlib.Path(ruta).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return defecto


def guardar(ruta, obj):
    ruta = pathlib.Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def slug(t):
    t = re.sub(r"[^A-Za-z0-9]+", "_", str(t).encode("ascii", "ignore").decode()).strip("_").lower()
    return t[:40] or "material"


def ffprobe(ruta):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration:stream=codec_type,codec_name,width,height:stream_side_data=rotation:stream_tags=rotate",
                        "-of", "json", str(ruta)], capture_output=True, text=True, creationflags=0x08000000)
    if r.returncode:
        raise RuntimeError(f"ffprobe no pudo leer {pathlib.Path(ruta).name}: {r.stderr.strip()[:200]}")
    return json.loads(r.stdout or "{}")


def unidad_disponible(raiz):
    """(ok, aviso). Comprueba la unidad (G:) y la carpeta sin fallar."""
    raiz = pathlib.Path(raiz)
    unidad = raiz.drive
    if unidad and not os.path.exists(unidad + "\\"):
        return False, f"la unidad {unidad} no está disponible (¿Google Drive para escritorio está abierto?)"
    if not raiz.exists():
        try:
            raiz.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            return False, f"no existe {raiz} y no pude crearla: {e}"
    return True, ""


def primer_arranque(raiz):
    """Copia LEEME.txt e info.ejemplo.json a la raíz si aún no están."""
    raiz = pathlib.Path(raiz)
    for nombre in ("LEEME.txt", "info.ejemplo.json"):
        if (EJEMPLO / nombre).exists() and not (raiz / nombre).exists():
            try:
                shutil.copy2(EJEMPLO / nombre, raiz / nombre)
            except OSError as e:
                print(f"[aviso] no pude copiar {nombre} a {raiz}: {e}", flush=True)


# ================================================================== carpetas: estado y estabilidad
def medios_de(d):
    out = []
    for p in sorted(pathlib.Path(d).iterdir()):
        if not p.is_file() or p.name.lower() in IGNORAR or p.name.startswith(("~", ".")):
            continue
        if p.suffix.lower() in EXT_IMG | EXT_VID | EXT_AUD:
            out.append(p)
    return out


def firma(d):
    partes = []
    for p in sorted(pathlib.Path(d).iterdir()):
        if p.is_file() and p.name.lower() not in ("_procesado.txt", "_fallo.txt", "_aviso.txt"):
            st = p.stat()
            partes.append(f"{p.name}|{st.st_size}|{int(st.st_mtime)}")
    return hashlib.sha1("\n".join(partes).encode("utf-8")).hexdigest()[:16]


def estado_carpeta(d, c=None):
    """(estado, detalle): procesada | fallo | podcast | vacia | estabilizando | lista."""
    c = c or cfg()
    d = pathlib.Path(d)
    if (d / "_PROCESADO.txt").exists():
        return "procesada", (d / "_PROCESADO.txt").read_text(encoding="utf-8", errors="replace").splitlines()[0][:200]
    if PODCAST_RE.match(d.name):
        return "podcast", "es una sesión del podcast (rol_AAAA-MM-DD_*): muévela a la _entrada del podcast"
    medios = medios_de(d)
    if not medios:
        return "vacia", "sin fotos, video ni audio todavía"
    f = firma(d)
    fallo = d / "_FALLO.txt"
    if fallo.exists() and f"firma: {f}" in fallo.read_text(encoding="utf-8", errors="replace"):
        return "fallo", "ver _FALLO.txt (cambia algo en la carpeta o bórralo para reintentar)"
    listo = any(p.name.lower() == "listo.txt" for p in d.iterdir())
    ultimo = max(p.stat().st_mtime for p in d.iterdir() if p.is_file())
    quieto = time.time() - ultimo
    espera = (c["listo_espera_s"] if listo else c["estable_min"] * 60) - quieto
    if espera > 0:
        return "estabilizando", f"sin cambios hace {int(quieto)} s; empieza en {int(espera)} s si nada cambia"
    return "lista", f"{len(medios)} archivo(s)" + (" · LISTO.txt" if listo else "")


def escanear(raiz, c=None):
    raiz = pathlib.Path(raiz)
    out = {}
    if not raiz.is_dir():
        return out
    for d in sorted(raiz.iterdir()):
        if d.is_dir() and not d.name.startswith(("_", ".")):
            try:
                out[d] = estado_carpeta(d, c)
            except OSError as e:
                out[d] = ("fallo", f"no pude leer la carpeta: {e}")
    return out


# ================================================================== info.json
def leer_info(d):
    """info.json validado. Devuelve (info, avisos)."""
    avisos = []
    ruta = pathlib.Path(d) / "info.json"
    if not ruta.exists():
        return {}, ["sin info.json: titular y texto propuestos automáticamente"]
    info = leer(ruta, None)
    if not isinstance(info, dict):
        return {}, ["info.json no es JSON válido: lo ignoré"]
    limpio = {}
    for k in ("titulo", "texto"):
        if info.get(k):
            limpio[k] = str(info[k]).strip()[:2000]
    if info.get("fecha"):
        try:
            limpio["fecha"] = dt.date.fromisoformat(str(info["fecha"])[:10]).isoformat()
        except ValueError:
            avisos.append(f"info.json: fecha «{info['fecha']}» no es AAAA-MM-DD; la ignoré")
    if info.get("redes"):
        validas = set(REG.cargar()["redes"])
        limpio["redes"] = [r for r in info["redes"] if r in validas]
        malas = [r for r in info["redes"] if r not in validas]
        if malas:
            avisos.append("info.json: redes desconocidas ignoradas: " + ", ".join(map(str, malas)))
    if info.get("receta"):
        if info["receta"] in RECETAS:
            limpio["receta"] = info["receta"]
        else:
            avisos.append(f"info.json: receta «{info['receta']}» no existe ({', '.join(RECETAS)})")
    if info.get("consentimiento"):
        if info["consentimiento"] in CONSENTIMIENTOS:
            limpio["consentimiento"] = info["consentimiento"]
        else:
            avisos.append(f"info.json: consentimiento «{info['consentimiento']}» no válido ({', '.join(CONSENTIMIENTOS)})")
    tipo = info.get("tipo") or "material"
    limpio["tipo"] = tipo if tipo in REG.tipos() else "material"
    if tipo not in REG.tipos():
        avisos.append(f"info.json: tipo «{tipo}» no está en el registro; uso material")
    return limpio, avisos


# ================================================================== imágenes: normalizar y calidad
def normalizar_imagen(origen, destino):
    """Copia local JPG (sin EXIF/GPS, girada según EXIF, máx. 2400 px). Lee HEIC con pillow-heif o ffmpeg."""
    from PIL import Image, ImageOps
    origen = pathlib.Path(origen)
    if origen.suffix.lower() in (".heic", ".heif"):
        try:
            import pillow_heif  # type: ignore
            pillow_heif.register_heif_opener()
        except ImportError:
            tmp = destino.with_suffix(".ffmpeg.jpg")
            r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(origen), "-frames:v", "1", str(tmp)],
                               capture_output=True, text=True, creationflags=0x08000000)
            if r.returncode or not tmp.exists():
                raise RuntimeError("HEIC sin soporte (instala pillow-heif o conviértela a JPG)")
            origen = tmp
    im = Image.open(origen)
    im = ImageOps.exif_transpose(im).convert("RGB")
    im.thumbnail((2400, 2400))
    destino.parent.mkdir(parents=True, exist_ok=True)
    im.save(destino, "JPEG", quality=90)              # sin exif=: no viajan GPS ni datos del teléfono
    if origen.name.endswith(".ffmpeg.jpg"):
        origen.unlink(missing_ok=True)
    return destino


def calidad(ruta):
    """Resolución, orientación, brillo, nitidez y enfoque sugerido (centro de masa de los bordes)."""
    from PIL import Image, ImageFilter, ImageStat
    im = Image.open(ruta)
    w, h = im.size
    g = im.convert("L")
    g.thumbnail((512, 512))
    brillo = ImageStat.Stat(g).mean[0] / 255
    bordes = g.filter(ImageFilter.FIND_EDGES)
    nitidez = ImageStat.Stat(bordes).var[0] ** 0.5 / 128
    px = bordes.load()
    bw, bh = bordes.size
    sx = sy = tot = 0.0
    for y in range(0, bh, 4):
        for x in range(0, bw, 4):
            v = px[x, y]
            if v > 40:
                sx += x * v; sy += y * v; tot += v
    cx, cy = (sx / tot / bw, sy / tot / bh) if tot else (0.5, 0.5)
    dx, dy = cx - 0.5, cy - 0.5
    if abs(dy) > abs(dx) and abs(dy) > 0.08:
        enfoque = "arriba" if dy < 0 else "abajo"
    elif abs(dx) > 0.08:
        enfoque = "izquierda" if dx < 0 else "derecha"
    else:
        enfoque = "centro"
    mp = w * h / 1e6
    puntaje = round(min(nitidez, 1.0) * (1 - min(abs(brillo - 0.5) * 1.4, 0.9)) * min(1.0, mp / 2), 4)
    return {"ancho": w, "alto": h, "orientacion": "vertical" if h > w * 1.05 else "horizontal" if w > h * 1.05 else "cuadrada",
            "megapixeles": round(mp, 2), "brillo": round(brillo, 3), "nitidez": round(nitidez, 3),
            "centro_x": round(cx, 3), "centro_y": round(cy, 3), "enfoque_bordes": enfoque, "puntaje": puntaje,
            "baja_resolucion": min(w, h) < 900}


# ================================================================== visión (Ollama, función de publicaciones_auto.py)
def vision_disponible(c):
    """(ok, aviso). Ollama encendido y con el modelo de visión que usa publicaciones_auto.py."""
    if not c.get("usar_vision"):
        return False, "visión apagada en entrada_material.json"
    try:
        import publicaciones_auto as PA
    except Exception as e:  # noqa: BLE001
        return False, f"no pude cargar publicaciones_auto.py: {e}"
    try:
        with urllib.request.urlopen(PA.CFG["ollama_url"] + "/api/tags", timeout=3) as r:
            modelos = [m.get("name") for m in json.loads(r.read()).get("models", [])]
    except OSError as e:
        return False, f"Ollama no responde en {PA.CFG['ollama_url']} ({e.__class__.__name__}): análisis de imagen sin IA"
    if PA.CFG["modelo_vision"] not in modelos:
        return False, f"Ollama no tiene el modelo {PA.CFG['modelo_vision']}"
    return True, ""


def ver(imagen):
    """Reutiliza publicaciones_auto.analizar() (misma llamada a Ollama, mismo modelo y tiempo de espera) con la
    pregunta de material. analizar() lee PROMPT del módulo: se cambia solo durante la llamada, con candado."""
    import publicaciones_auto as PA
    with _vision_lock:
        previo = PA.PROMPT
        PA.PROMPT = PROMPT_MATERIAL
        try:
            r = PA.analizar(pathlib.Path(imagen))
        finally:
            PA.PROMPT = previo
    return r if isinstance(r, dict) else {}


def texto_ollama(prompt):
    """Texto (JSON) con Ollama: comun.ollama() del Estudio TikTok, con el modelo de publicaciones_auto.json."""
    import publicaciones_auto as PA
    sys.path.insert(0, str(TIKTOK / "etapas"))
    import comun  # type: ignore
    r = comun.ollama(PA.CFG["modelo_vision"], prompt, formato="json", timeout=PA.CFG.get("timeout_segundos", 600))
    return json.loads(r) if isinstance(r, str) else r


# ================================================================== whisper (propios.transcribir del Estudio TikTok)
def gpu_libre(espera_s):
    """Espera (sin tomarlo) a que el candado de GPU del Estudio quede libre. False si sigue ocupado."""
    lock = TIKTOK / "_gpu.lock"
    if not lock.exists():
        return True
    import msvcrt
    t0 = time.time()
    while True:
        try:
            with open(lock, "r+") as f:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            return True
        except OSError:
            if time.time() - t0 > espera_s:
                return False
            time.sleep(5)


def transcribir(medio, trabajo, c):
    """[{t0, t1, texto}] y aviso. Usa propios.transcribir (faster-whisper large-v3, toma el candado de GPU)."""
    if not c.get("usar_whisper"):
        return [], "transcripción apagada en entrada_material.json"
    try:
        sys.path.insert(0, str(TIKTOK / "etapas"))
        import propios  # type: ignore
        import faster_whisper  # noqa: F401
    except Exception as e:  # noqa: BLE001
        return [], f"whisper no disponible ({e.__class__.__name__}: {e})"[:300]
    if not gpu_libre(c["gpu_espera_s"]):
        quien = (TIKTOK / "_gpu.quien").read_text(encoding="utf-8", errors="replace").strip() if (TIKTOK / "_gpu.quien").exists() else "?"
        return [], f"GPU ocupada más de {c['gpu_espera_s']} s ({quien}): sin transcripción; vuelve a generar luego"
    guion = pathlib.Path(trabajo) / "transcripcion.txt"
    try:
        propios.transcribir(pathlib.Path(medio), guion)
    except Exception as e:  # noqa: BLE001
        return [], f"whisper falló: {e.__class__.__name__}: {e}"[:300]
    lineas = []
    for ln in guion.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\[(\d+):(\d\d):(\d\d)\]\s*[^:]+:\s*(.*)", ln)
        if m and m.group(4).strip():
            lineas.append({"t0": int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)), "texto": m.group(4).strip()})
    for i, x in enumerate(lineas):
        x["t1"] = lineas[i + 1]["t0"] if i + 1 < len(lineas) else x["t0"] + 5
    return lineas, ""


# ================================================================== video: datos, fotogramas, segmentos
def datos_video(ruta):
    j = ffprobe(ruta)
    v = next((s for s in j.get("streams", []) if s.get("codec_type") == "video"), None)
    if not v:
        raise RuntimeError(f"{pathlib.Path(ruta).name} no tiene pista de video")
    w, h = int(v.get("width") or 0), int(v.get("height") or 0)
    rot = 0
    for sd in v.get("side_data_list") or []:
        if "rotation" in sd:
            rot = int(float(sd["rotation"]))
    rot = rot or int((v.get("tags") or {}).get("rotate") or 0)
    if abs(rot) in (90, 270):
        w, h = h, w
    return {"duracion": round(float((j.get("format") or {}).get("duration") or 0), 2), "ancho": w, "alto": h,
            "orientacion": "vertical" if h > w else "horizontal" if w > h else "cuadrada",
            "audio": any(s.get("codec_type") == "audio" for s in j.get("streams", []))}


def fotogramas(ruta, dur, n, destino):
    n = max(3, min(6, int(n)))
    out = []
    for i in range(n):
        t = round(dur * (i + 0.5) / n, 2)
        f = pathlib.Path(destino) / f"fotograma_{i + 1:02d}.jpg"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(t), "-i", str(ruta), "-frames:v", "1",
                        "-vf", "scale='min(1440,iw)':-2", "-q:v", "3", str(f)], capture_output=True, creationflags=0x08000000)
        if f.exists():
            out.append({"t": t, "ruta": str(f)})
    return out


def proponer_segmentos(dur, frames, subs, info_video, corto_s, max_s):
    """Segmentos de 2,5–5 s (o el clip entero si es corto) con encuadre por fotograma cercano."""
    def encuadre_en(t):
        if info_video["orientacion"] != "horizontal" or not frames:
            return "centro"
        f = min(frames, key=lambda x: abs(x["t"] - t))
        return round(min(0.85, max(0.15, f.get("calidad", {}).get("centro_x", 0.5))), 2)
    if dur <= corto_s:
        return [{"inicio": 0.0, "duracion": round(dur, 2), "texto": "", "encuadre": encuadre_en(dur / 2)}]
    segs, total = [], 0.0
    if subs:
        for s in subs:
            ini = float(s["t0"])
            d = max(2.5, min(5.0, float(s["t1"]) - ini))
            if ini + d > dur:
                d = round(dur - ini, 2)
            if d < 2.0 or (segs and ini < segs[-1]["inicio"] + segs[-1]["duracion"]):
                continue
            segs.append({"inicio": round(ini, 2), "duracion": round(d, 2), "texto": "", "encuadre": encuadre_en(ini + d / 2)})
            total += d
            if total >= max_s or len(segs) >= 6:
                break
    if not segs:                                     # sin habla: ventanas de 4 s en los mejores fotogramas
        mejores = sorted(frames, key=lambda x: -x.get("calidad", {}).get("puntaje", 0))[:5]
        for f in sorted(mejores, key=lambda x: x["t"]):
            ini = max(0.0, min(dur - 4.0, f["t"] - 2.0))
            if segs and ini < segs[-1]["inicio"] + segs[-1]["duracion"]:
                continue
            segs.append({"inicio": round(ini, 2), "duracion": 4.0, "texto": "", "encuadre": encuadre_en(ini + 2)})
            if sum(s["duracion"] for s in segs) >= max_s:
                break
    return segs


# ================================================================== opciones de edición (registro + kit)
def _kit():
    try:
        return REG.plantillas_del_kit()
    except OSError:
        return set()


def plantilla_material(clave, tipo="material"):
    """Plantilla del registro para el tipo (material por defecto); si el registro no la nombra, la del kit sugerida."""
    try:
        t = REG.plantilla(tipo, clave)
    except KeyError:
        t = None
    if not t and tipo != "material":
        t = REG.plantilla("material", clave)
    if not t and clave in RESPALDO_KIT and RESPALDO_KIT[clave] in _kit():
        t = RESPALDO_KIT[clave]
    return t


def opciones(ed):
    """Lo que la UI puede elegir para esta pieza, dentro de lo que permite el registro."""
    tipo = ed.get("tipo_registro") or "material"
    n = len(ed.get("fotos") or [])
    if ed.get("tipo_material") == "imagen":
        claves = ["post", "cuadrado", "cita"] if n <= 1 else ["comparada", "post"] if n == 2 else ["collage", "post"]
        principal = [plantilla_material(k, tipo) for k in claves]
        historia = [plantilla_material("historia", tipo)]
    elif ed.get("tipo_material") == "video":
        principal = [plantilla_material("portada_video", tipo)]
        historia = []
    else:
        principal = [plantilla_material("audiograma", tipo)]
        historia = []
    return {"plantillas": [p for p in dict.fromkeys(principal) if p], "historias": [h for h in historia if h],
            "recetas": list(RECETAS), "enfoques": list(ENFOQUES), "modos_video": ["clip", "montaje"],
            "fotos_disponibles": ed.get("fotos_disponibles") or [], "fotogramas": ed.get("fotogramas") or []}


def plantilla_por_defecto(ed):
    op = opciones(ed)
    return op["plantillas"][0] if op["plantillas"] else None


def aplicar_cambios(ed, cambios):
    """Valida los cambios de la UI contra el registro y el kit y devuelve la edición nueva (no toca archivos)."""
    ed = json.loads(json.dumps(ed))
    for k in ("titulo", "titulo2", "etiqueta", "texto_pieza", "cita"):
        if k in cambios:
            ed[k] = str(cambios[k] or "").strip()[:400 if k in ("texto_pieza", "cita") else 80]
    if "receta" in cambios:
        if cambios["receta"] not in RECETAS:
            raise ValueError("receta no válida")
        ed["receta"] = cambios["receta"]
    if "invertir" in cambios:
        ed["invertir"] = bool(cambios["invertir"])
    if "fotos" in cambios:
        disp = ed.get("fotos_disponibles") or []
        fotos = [f for f in cambios["fotos"] if f in disp]
        if ed.get("tipo_material") == "imagen" and not fotos:
            raise ValueError("deja al menos una foto")
        ed["fotos"] = list(dict.fromkeys(fotos))
    if "enfoques" in cambios:
        for f, v in (cambios["enfoques"] or {}).items():
            if v not in ENFOQUES:
                raise ValueError(f"enfoque «{v}» no válido")
            ed.setdefault("enfoques", {})[f] = v
    if "plantilla" in cambios and cambios["plantilla"]:
        if cambios["plantilla"] not in opciones(ed)["plantillas"]:
            raise ValueError(f"plantilla «{cambios['plantilla']}» no permitida para {len(ed.get('fotos') or [])} foto(s)")
        ed["plantilla"] = cambios["plantilla"]
    elif ed.get("plantilla") not in opciones(ed)["plantillas"]:
        ed["plantilla"] = plantilla_por_defecto(ed)          # cambió el número de fotos
    if "historia" in cambios:
        h = cambios["historia"] or None
        if h and h not in opciones(ed)["historias"]:
            raise ValueError("plantilla de historia no permitida")
        ed["historia"] = h
    if "modo_video" in cambios:
        if cambios["modo_video"] not in ("clip", "montaje"):
            raise ValueError("modo de video no válido")
        ed["modo_video"] = cambios["modo_video"]
    if "portada" in cambios and cambios["portada"]:
        if cambios["portada"] not in [f["ruta"] for f in ed.get("fotogramas") or []]:
            raise ValueError("ese fotograma no existe")
        ed["portada"] = cambios["portada"]
    if "encuadre" in cambios:
        ed["encuadre"] = _encuadre(cambios["encuadre"])
    if "segmentos" in cambios:
        dur = float((ed.get("video_info") or {}).get("duracion") or 0)
        segs = []
        for s in cambios["segmentos"] or []:
            ini, d = float(s.get("inicio", 0)), float(s.get("duracion", 0))
            if ini < 0 or not 0.5 <= d <= 15 or (dur and ini + d > dur + 0.05):
                raise ValueError(f"segmento fuera del video: {ini}+{d} s (dura {dur} s)")
            segs.append({"inicio": round(ini, 2), "duracion": round(d, 2), "texto": str(s.get("texto") or "")[:80],
                         "encuadre": _encuadre(s.get("encuadre", "centro"))})
        if ed.get("tipo_material") == "video" and not segs:
            raise ValueError("deja al menos un segmento")
        ed["segmentos"] = segs
    if "subtitulos" in cambios:
        ed["subtitulos"] = [{"t0": float(x.get("t0", 0)), "t1": float(x.get("t1", 0)), "texto": str(x.get("texto") or "")[:300]}
                            for x in cambios["subtitulos"] or []]
    return ed


def _encuadre(v):
    if v in ("izquierda", "centro", "derecha"):
        return v
    try:
        return round(min(1.0, max(0.0, float(v))), 2)
    except (TypeError, ValueError):
        raise ValueError(f"encuadre «{v}» no válido (izquierda | centro | derecha | 0–1)")


def url_fuente(pid, ruta):
    p = pathlib.Path(ruta)
    return f"/material/{p.parent.parent.name}/{p.name}"


def archivo_fuente(trabajo, nombre):
    """Ruta segura de una fuente (foto normalizada o fotograma) para la página."""
    trabajo, nombre = pathlib.Path(trabajo).name, pathlib.Path(nombre).name
    f = MATERIAL / trabajo / "fuentes" / nombre
    return f if f.suffix.lower() == ".jpg" and f.exists() else None


# ================================================================== render (render_editor.py / montaje.py / ffmpeg)
def _valores(tid, ed, fotos):
    enf = ed.get("enfoques") or {}
    comunes = {"receta": ed.get("receta") or "general", "invertir": bool(ed.get("invertir")), "usuario": ed.get("usuario") or "@tazonparados"}
    titulo = ed.get("titulo") or ""
    texto = ed.get("texto_pieza") or ""
    if tid in ("foto_post", "foto_cuadrado"):
        return {**comunes, "foto": fotos[0], "enfoque": enf.get(fotos[0], "centro"), "etiqueta": ed.get("etiqueta", ""),
                "titulo": titulo, "texto": texto}
    if tid == "foto_cita":
        return {**comunes, "foto": fotos[0], "enfoque": enf.get(fotos[0], "centro"), "cita": ed.get("cita") or texto, "autor": ""}
    if tid == "foto_historia":
        return {**comunes, "foto": fotos[0], "enfoque": enf.get(fotos[0], "centro"), "etiqueta": ed.get("etiqueta", ""),
                "titulo1": titulo, "titulo2": ed.get("titulo2") or "", "texto": texto}
    if tid == "foto_comparada":
        return {**comunes, "foto1": fotos[0], "enfoque1": enf.get(fotos[0], "centro"), "foto2": fotos[1],
                "enfoque2": enf.get(fotos[1], "centro"), "etiqueta1": "", "etiqueta2": "", "insignia": "ninguna",
                "titulo": titulo, "texto": texto[:80]}
    if tid in ("collage", "collage_4"):
        v = {**comunes, "etiqueta": ed.get("etiqueta", ""), "titulo": titulo}
        for i, f in enumerate(fotos[:4 if tid == "collage_4" else 3], 1):
            v[f"foto{i}"], v[f"enfoque{i}"] = f, enf.get(f, "centro")
        return v
    if tid == "video_portada":
        f = ed.get("portada") or (fotos[0] if fotos else "")
        return {"foto": f, "enfoque": enf.get(f, "centro"), "etiqueta": ed.get("etiqueta") or "REEL", "titulo": titulo,
                "caja": "sol", "play": True, "usuario": comunes["usuario"]}
    if tid == "audiograma":
        # sin foto: la portada del podcast del kit (nunca el marcador «TU FOTO AQUÍ»)
        f = fotos[0] if fotos else str(PORTADA_PODCAST) if PORTADA_PODCAST.exists() else ""
        return {"foto": f, "enfoque": enf.get(f, "centro"),
                "receta": ed.get("receta") or "podcast", "etiqueta": ed.get("etiqueta") or "", "cita": ed.get("cita") or texto,
                "episodio": titulo.rstrip("."), "usuario": comunes["usuario"]}
    return {**comunes, "titulo": titulo, "texto": texto}


def _render_editor(trabajos, carpeta):
    jf = pathlib.Path(carpeta) / f"trabajos_{int(time.time() * 1000)}.json"
    guardar(jf, trabajos)
    r = subprocess.run([sys.executable, "-I", str(ROOT / "tools" / "render_editor.py"), str(jf)], cwd=str(ROOT),
                       capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=0x08000000)
    if r.returncode:
        raise RuntimeError("render_editor.py falló: " + (r.stderr or r.stdout)[-400:])
    for t in trabajos:
        if not pathlib.Path(t["output"]).exists():
            raise RuntimeError(f"render_editor.py no generó {t['output']}")


def _ff(args):
    r = subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", creationflags=0x08000000)
    if r.returncode:
        raise RuntimeError("ffmpeg: " + r.stderr[-400:])


def renderizar(pid, ed, destino):
    """Genera los archivos de la pieza en <destino>: <pid>.png (principal), <pid>.historia.png, <pid>.mp4.
    Devuelve {"archivos": {...}, "avisos": [...]}. Lo usa la creación y «Volver a generar» de Publicaciones."""
    destino = pathlib.Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    trabajo = pathlib.Path(ed["trabajo"])
    trabajo.mkdir(parents=True, exist_ok=True)
    fotos = ed.get("fotos") or []
    avisos, archivos = [], {}
    png, historia, mp4 = destino / f"{pid}.png", destino / f"{pid}.historia.png", destino / f"{pid}.mp4"
    tipo = ed.get("tipo_material")
    plantilla = ed.get("plantilla") or plantilla_por_defecto(ed)
    if not plantilla:
        raise RuntimeError("el registro no tiene plantilla para esta pieza")
    if tipo == "imagen" and plantilla == "foto_comparada" and len(fotos) < 2:
        plantilla = plantilla_material("post", ed.get("tipo_registro") or "material")
    trabajos = [{"template": plantilla, "values": _valores(plantilla, ed, fotos), "output": str(png)}]
    if tipo == "imagen" and ed.get("historia") and fotos:
        trabajos.append({"template": ed["historia"], "values": _valores(ed["historia"], ed, fotos), "output": str(historia)})
    elif historia.exists():
        historia.unlink()
    _render_editor(trabajos, trabajo)
    archivos["png"] = str(png)
    if len(trabajos) > 1:
        archivos["historia"] = str(historia)
    if tipo == "video":
        archivos["mp4"] = str(_render_video(ed, trabajo, mp4, avisos))
    elif tipo == "audio":
        info = ed.get("audio_info") or {}
        dur = min(float(info.get("duracion") or 60), float(ed.get("reel_max_s") or 30) * 2)
        _ff(["-loop", "1", "-i", str(png), "-i", ed["audio"], "-t", f"{dur:.2f}", "-vf", "scale=1080:1080,format=yuv420p",
             "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage", "-r", "30", "-c:a", "aac", "-b:a", "160k",
             "-shortest", "-movflags", "+faststart", str(mp4)])
        archivos["mp4"] = str(mp4)
    elif mp4.exists():
        mp4.unlink()
    return {"archivos": archivos, "avisos": avisos}


def _render_video(ed, trabajo, mp4, avisos):
    info = ed.get("video_info") or {}
    segs = ed.get("segmentos") or []
    if ed.get("modo_video") == "clip":
        s = segs[0] if segs else {"inicio": 0, "duracion": info.get("duracion") or 10, "encuadre": ed.get("encuadre", "centro")}
        enc = s.get("encuadre", "centro")
        x = {"izquierda": 0.0, "centro": 0.5, "derecha": 1.0}.get(enc, enc) if not isinstance(enc, (int, float)) else enc
        # recorte 9:16 con el encuadre elegido (horizontal) y escala a 1080x1920
        vf = (f"scale=-2:1920,crop=1080:1920:(iw-1080)*{float(x):.2f}:0" if info.get("orientacion") == "horizontal"
              else "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920")
        args = ["-ss", str(s["inicio"]), "-t", str(s["duracion"]), "-i", ed["video"], "-vf", vf + ",format=yuv420p",
                "-r", "30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-movflags", "+faststart"]
        args += ["-c:a", "aac", "-b:a", "128k"] if info.get("audio") else ["-an"]
        _ff(args + [str(mp4)])
        return mp4
    subs = ed.get("subtitulos") or []
    segmentos = []
    for i, s in enumerate(segs):
        texto = s.get("texto") or ""
        if not texto and subs:               # subtítulo de la transcripción que cae en el segmento (titular corto)
            dentro = [x["texto"] for x in subs if x["t0"] < s["inicio"] + s["duracion"] and x["t1"] > s["inicio"]]
            texto = " ".join(dentro[:1]).strip()
            texto = " ".join(texto.split()[:7])
        if not texto and i == 0:
            texto = ed.get("titulo") or ""
        segmentos.append({"clip": ed["video"], "inicio": s["inicio"], "duracion": s["duracion"], "texto": texto,
                          "encuadre": s.get("encuadre", "centro")})
    guion = {"formato": "9x16", "salida": str(mp4), "intro": True, "cierre": True,
             "audio": "original" if info.get("audio") else "silencio",
             "capa": {"estilo": "editorial", "etiqueta": ed.get("etiqueta") or "", "usuario": ed.get("usuario") or "@tazonparados"},
             "segmentos": segmentos}
    gj = pathlib.Path(trabajo) / "guion.json"
    guardar(gj, guion)
    r = subprocess.run([sys.executable, "-I", str(ROOT / "tools" / "montaje.py"), str(gj)], cwd=str(ROOT),
                       capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=0x08000000)
    if r.returncode or not mp4.exists():
        raise RuntimeError("montaje.py falló: " + (r.stderr or r.stdout)[-500:])
    return mp4


# ================================================================== procesar una carpeta
def _titular(t):
    t = re.sub(r"\s+", " ", str(t or "")).strip().upper()
    return (t if t.endswith((".", "?")) else t + ".") if t else ""


def analizar_carpeta(d, trabajo, c, info):
    """Análisis por tipo → (analisis, edicion parcial). No renderiza."""
    d, trabajo = pathlib.Path(d), pathlib.Path(trabajo)
    fuentes = trabajo / "fuentes"
    fuentes.mkdir(parents=True, exist_ok=True)
    medios = medios_de(d)
    imgs = [p for p in medios if p.suffix.lower() in EXT_IMG]
    vids = [p for p in medios if p.suffix.lower() in EXT_VID]
    auds = [p for p in medios if p.suffix.lower() in EXT_AUD]
    an = {"carpeta": d.name, "fecha": dt.datetime.now().isoformat(timespec="seconds"), "avisos": [], "analizadores": {},
          "archivos": [p.name for p in medios], "imagenes": [], "personas": {"personas": False, "caras": False, "solo_manos": False,
                                                                               "revisado": False}}
    an["tipo"] = "video" if vids else "imagen" if imgs else "audio" if auds else "otro"
    if an["tipo"] == "otro":
        raise RuntimeError("no hay fotos, video ni audio que yo sepa leer")
    if len(vids) > 1:
        an["avisos"].append(f"hay {len(vids)} videos: uso {vids[0].name} (separa los demás en otra carpeta)")
    vok, vaviso = vision_disponible(c)
    an["analizadores"]["vision"] = "ok" if vok else vaviso
    if not vok:
        an["avisos"].append(vaviso + " · no se revisó automáticamente si hay caras")

    def con_vision(ruta):
        if not vok:
            return {}
        try:
            r = ver(ruta)
        except Exception as e:  # noqa: BLE001
            an["avisos"].append(f"visión falló en {pathlib.Path(ruta).name}: {e}"[:200])
            return {}
        p = an["personas"]
        p["revisado"] = True
        p["personas"] |= bool(r.get("personas"))
        p["caras"] |= bool(r.get("caras"))
        p["solo_manos"] = (p["solo_manos"] or bool(r.get("solo_manos"))) and not p["caras"]
        return r

    # ---- imágenes (también acompañan a un audio o video)
    for i, p in enumerate(imgs, 1):
        try:
            local = normalizar_imagen(p, fuentes / f"foto_{i:02d}.jpg")
        except Exception as e:  # noqa: BLE001
            an["avisos"].append(f"{p.name}: no la pude leer ({e})"[:200])
            continue
        q = calidad(local)
        if q["baja_resolucion"]:
            an["avisos"].append(f"{p.name}: resolución baja ({q['ancho']}x{q['alto']}), puede verse pixelada")
        vi = con_vision(local) if i <= c["max_fotos_vision"] else {}
        if vi.get("enfoque") in ENFOQUES:
            q["enfoque_ia"] = vi["enfoque"]
        an["imagenes"].append({"origen": p.name, "ruta": str(local), "calidad": q, "vision": vi})
    if imgs and not an["imagenes"]:
        raise RuntimeError("no pude leer ninguna foto")
    ed = {"tipo_material": an["tipo"], "trabajo": str(trabajo), "tipo_registro": info.get("tipo") or "material",
          "receta": info.get("receta") or (c["receta"] if an["tipo"] != "audio" else "podcast"), "invertir": False,
          "usuario": c["usuario"], "reel_max_s": c["reel_max_s"], "etiqueta": ""}
    orden = sorted(an["imagenes"], key=lambda x: -x["calidad"]["puntaje"])
    ed["fotos_disponibles"] = [x["ruta"] for x in orden]
    ed["fotos"] = list(ed["fotos_disponibles"])
    # enfoque: el de la visión si lo hay; si no, centro (el centro de bordes se deja solo como pista en el análisis:
    # en las pruebas lo jalaba el fondo nítido, p. ej. estantes, y recortaba lo importante)
    ed["enfoques"] = {x["ruta"]: x["calidad"].get("enfoque_ia") or "centro" for x in orden}
    propuesta = next((x["vision"] for x in orden if x["vision"].get("titulo")), {})
    subs = []

    # ---- video
    if an["tipo"] == "video":
        v = vids[0]
        vinfo = datos_video(v)
        an["video"] = vinfo
        an["analizadores"]["ffprobe"] = "ok"
        frames = fotogramas(v, vinfo["duracion"], c["fotogramas"], fuentes)
        for f in frames:
            f["calidad"] = calidad(f["ruta"])
            f["vision"] = con_vision(f["ruta"])
        an["fotogramas"] = frames
        if vinfo["audio"]:
            subs, aviso = transcribir(v, trabajo, c)
            an["analizadores"]["whisper"] = "ok" if not aviso else aviso
            if aviso:
                an["avisos"].append(aviso)
        else:
            an["analizadores"]["whisper"] = "sin audio"
        portada = max(frames, key=lambda f: f["calidad"]["puntaje"] * (0.5 + f["calidad"]["brillo"]))["ruta"] if frames else ""
        corto = vinfo["duracion"] <= c["video_corto_s"]
        ed.update(video=str(v), video_info=vinfo, fotogramas=[{"t": f["t"], "ruta": f["ruta"]} for f in frames],
                  portada=portada, modo_video="clip" if corto else "montaje",
                  segmentos=proponer_segmentos(vinfo["duracion"], frames, subs, vinfo, c["video_corto_s"], c["reel_max_s"]))
        ed["enfoques"].update({f["ruta"]: (f["vision"] or {}).get("enfoque") if (f["vision"] or {}).get("enfoque") in ENFOQUES
                               else "centro" for f in frames})
        propuesta = propuesta or next((f["vision"] for f in frames if f["vision"].get("titulo")), {})
        if vinfo["duracion"] > 90:
            an["avisos"].append(f"el video dura {int(vinfo['duracion'])} s: propuse un Reel de ≤{c['reel_max_s']} s con segmentos")

    # ---- audio
    if an["tipo"] == "audio":
        a = auds[0]
        j = ffprobe(a)
        ainfo = {"duracion": round(float((j.get("format") or {}).get("duration") or 0), 2)}
        an["audio"] = ainfo
        subs, aviso = transcribir(a, trabajo, c)
        an["analizadores"]["whisper"] = "ok" if not aviso else aviso
        if aviso:
            an["avisos"].append(aviso)
        ed.update(audio=str(a), audio_info=ainfo, etiqueta="")
        if not imgs and PORTADA_PODCAST.exists():
            # recorte de la portada del podcast del kit: mascota y destellos, sin el logotipo (que el marco cortaría)
            from PIL import Image
            im = Image.open(PORTADA_PODCAST).convert("RGB")
            w, h = im.size
            recorte = fuentes / "portada_podcast.jpg"
            im.crop((int(w * 0.03), int(h * 0.17), int(w * 0.97), int(h * 0.63))).save(recorte, "JPEG", quality=90)
            ed["fotos_disponibles"] = ed["fotos"] = [str(recorte)]
            ed["enfoques"] = {str(recorte): "centro"}
            an["avisos"].append("audio sin foto: el audiograma usa la portada del podcast; añade una foto si quieres otra")

    # ---- texto: info.json > visión > transcripción (resumen con Ollama si está)
    an["transcripcion"] = subs
    texto_trans = " ".join(x["texto"] for x in subs).strip()
    resumen = {}
    if texto_trans and vok:
        try:
            resumen = texto_ollama(
                "Eres el asistente de redes de Tazón para Dos (juegos de mesa y rol, Engativá, Bogotá). Con esta "
                "transcripción responde SOLO un JSON: {\"resumen\": una o dos frases, \"titulo\": titular de máximo 4 "
                "palabras en mayúsculas terminado en punto, \"texto\": párrafo corto cálido en español de Colombia sin "
                "inventar datos, \"cita\": la frase más bonita literal de la transcripción (máximo 20 palabras)}. "
                "No pongas nombres de personas.\n\nTranscripción:\n" + texto_trans[:6000])
            an["analizadores"]["resumen"] = "ok"
        except Exception as e:  # noqa: BLE001
            an["analizadores"]["resumen"] = f"falló: {e}"[:200]
            an["avisos"].append(f"resumen con Ollama falló: {e}"[:200])
    elif texto_trans:
        an["analizadores"]["resumen"] = "sin Ollama: uso la primera frase"
    an["resumen"] = resumen.get("resumen") or (texto_trans[:240] if texto_trans else
                                                 (propuesta.get("descripcion") or ""))
    frases = [f.strip() for f in re.split(r"(?<=[.?!])\s+", texto_trans) if f.strip()]
    buenas = [f for f in frases if 6 <= len(f.split()) <= 20] or frases     # la frase más completa, no «Hola.»
    cita = resumen.get("cita") or (max(buenas, key=lambda f: len(f.split()))[:160] if buenas else "")
    titulo = info.get("titulo") or resumen.get("titulo") or propuesta.get("titulo") or ""
    if not titulo:
        titulo = {"video": "ASÍ SE VIVE LA MESA.", "audio": "ESCUCHA ESTO."}.get(an["tipo"], "ESTO PASÓ EN LA MESA.")
        an["avisos"].append("titular genérico (no hubo info.json ni IA): revísalo antes de aprobar")
    texto = info.get("texto") or resumen.get("texto") or propuesta.get("texto") or ""
    if not texto:
        an["avisos"].append("sin texto para la publicación: escríbelo antes de aprobar")
    ed.update(titulo=_titular(titulo), titulo2="", texto_pieza=texto[:400], cita=cita,
              subtitulos=subs)
    if an["tipo"] == "imagen":
        ed["plantilla"] = plantilla_por_defecto(ed)
        ed["historia"] = (opciones(ed)["historias"] or [None])[0]
    else:
        ed["plantilla"] = plantilla_por_defecto(ed)
        ed["historia"] = None
    if an["tipo"] == "audio" and texto_trans:
        an["personas"]["voces"] = True
    return an, ed


def consentimiento(info, an):
    """(valor, ok, avisos): ok solo si info.json lo da explícito y la revisión no lo contradice."""
    valor = info.get("consentimiento")
    p = an["personas"]
    avisos = []
    if not valor:
        return None, False, ["falta confirmar consentimiento (no hay info.json con «consentimiento»)"]
    conflicto = ((valor in ("solo_manos", "sin_personas") and p.get("caras"))
                 or (valor == "sin_personas" and (p.get("personas") or p.get("voces"))))
    if conflicto:
        que = "caras" if p.get("caras") else "voces" if p.get("voces") and not p.get("personas") else "personas"
        avisos.append(f"falta confirmar consentimiento: info.json dice «{valor}» pero la revisión detectó {que}")
        return valor, False, avisos
    if not p.get("revisado") and an["tipo"] != "audio":
        # sin revisión automática no basta info.json: una persona lo confirma en la misma vista (un clic). Así una
        # foto con caras marcada por error como «sin_personas» no se aprueba sin que alguien la mire con eso en mente.
        avisos.append(f"falta confirmar consentimiento: info.json dice «{valor}», pero no se pudo revisar "
                      "automáticamente si hay caras")
        return valor, False, avisos
    return valor, True, avisos


def texto_publicacion(ed, info):
    titulo = info.get("titulo") if info.get("titulo") and not info["titulo"].isupper() else ed["titulo"].rstrip(".").capitalize() + "."
    lineas = [titulo, "", ed.get("texto_pieza") or ""]
    lineas += ["", ed.get("usuario") or "@tazonparados"]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lineas)).strip()


def procesar(d, c=None):
    """Una carpeta → una pieza pendiente_aprobacion. Escribe _PROCESADO.txt o _FALLO.txt en la carpeta."""
    import publicaciones_admin as PUB
    c = c or cfg()
    d = pathlib.Path(d)
    f = firma(d)
    trabajo = MATERIAL / f"{dt.datetime.now():%Y%m%d_%H%M%S}_{slug(d.name)}"
    try:
        if PODCAST_RE.match(d.name):
            raise RuntimeError("es una sesión del podcast (rol_AAAA-MM-DD_*): va por el flujo del podcast (_entrada), no por aquí")
        info, avisos_info = leer_info(d)
        an, ed = analizar_carpeta(d, trabajo, c, info)
        an["avisos"] = avisos_info + an["avisos"]
        valor, ok, avisos_c = consentimiento(info, an)
        an["avisos"] += avisos_c
        res = renderizar("pieza", ed, trabajo / "render")
        an["avisos"] += res["avisos"]
        archivos = {}
        if "historia" in res["archivos"]:
            archivos[".historia.png"] = res["archivos"]["historia"]
        if "mp4" in res["archivos"]:
            archivos[".mp4"] = res["archivos"]["mp4"]
        extra = {"tipo_registro": info.get("tipo") or "material", "edicion": ed, "material": {"carpeta": str(d), "firma": f},
                 "requiere_consentimiento": True, "consentimiento": valor, "consentimiento_ok": ok,
                 "avisos": [a for a in an["avisos"] if a][:20], "subtipo": an["tipo"]}
        if info.get("redes"):
            extra["redes"] = info["redes"]
        pid = PUB.nueva_pieza(pathlib.Path(res["archivos"]["png"]).read_bytes(), texto_publicacion(ed, info),
                              ed["titulo"].rstrip(".").capitalize(), tipo="material", origen=f"Drive: {d.name}",
                              extra=extra, prefijo="material", archivos=archivos)
        if info.get("fecha"):
            PUB.cambiar_pieza(pid, fecha=info["fecha"])
        guardar(PUB.OUT / f"{pid}.analisis.json", an)
        guardar(trabajo / "analisis.json", an)
        PUB.guardar_version(pid, "generada desde Drive")
        (d / "_FALLO.txt").unlink(missing_ok=True)
        (d / "_PROCESADO.txt").write_text(
            f"pieza {pid} · {dt.datetime.now():%Y-%m-%d %H:%M} · pendiente de aprobación en http://127.0.0.1:8790\n"
            + "".join(f"- {a}\n" for a in extra["avisos"]), encoding="utf-8")
        return pid
    except Exception as e:  # noqa: BLE001 — queda escrito en la carpeta; se reintenta si la carpeta cambia
        (d / "_FALLO.txt").write_text(f"{dt.datetime.now():%Y-%m-%d %H:%M} · {type(e).__name__}: {e}\nfirma: {f}\n"
                                      "Cambia algo en la carpeta (o borra este archivo) para reintentar.\n", encoding="utf-8")
        raise


# ================================================================== CLI
def una_pasada(raiz, c):
    hechas = []
    for d, (est, det) in escanear(raiz, c).items():
        if est == "podcast" and not (d / "_AVISO.txt").exists():
            (d / "_AVISO.txt").write_text(det + "\n", encoding="utf-8")
        if est != "lista":
            continue
        try:
            pid = procesar(d, c)
            print(f"{dt.datetime.now():%H:%M:%S} {d.name} -> {pid}", flush=True)
            hechas.append(pid)
        except Exception as e:  # noqa: BLE001
            print(f"{dt.datetime.now():%H:%M:%S} {d.name} -> FALLO: {e}", flush=True)
    return hechas


def main():
    import argparse
    ap = argparse.ArgumentParser(description="Material de Drive → piezas pendientes de aprobación")
    ap.add_argument("--una-vez", action="store_true")
    ap.add_argument("--estado", action="store_true")
    ap.add_argument("--carpeta")
    ap.add_argument("--raiz")
    ap.add_argument("--salida", help="carpeta de piezas (pruebas); por defecto salida/rotacion")
    a = ap.parse_args()
    c = cfg()
    if a.raiz:
        c["raiz"] = a.raiz
    if a.salida:
        import publicaciones_admin as PUB
        PUB.configurar(a.salida)
    if a.carpeta:
        print(procesar(pathlib.Path(a.carpeta), c))
        return 0
    ok, aviso = unidad_disponible(c["raiz"])
    if not ok:
        print(f"[aviso] {aviso}. Raíz: {c['raiz']} (cámbiala en {CFG_RUTA.name}). " +
              ("Termino." if (a.una_vez or a.estado) else "Vuelvo a mirar cada minuto."), flush=True)
        if a.una_vez or a.estado:
            return 0
    else:
        primer_arranque(c["raiz"])
    if a.estado:
        for d, (est, det) in escanear(c["raiz"], c).items():
            print(f"{est:14} {d.name}  · {det}")
        return 0
    if a.una_vez:
        una_pasada(c["raiz"], c)
        return 0
    print(f"Vigilando {c['raiz']} (cada {c['intervalo_s']} s). Ctrl+C para detener.", flush=True)
    while True:
        ok, aviso = unidad_disponible(c["raiz"])
        if ok:
            primer_arranque(c["raiz"])
            una_pasada(c["raiz"], c)
            time.sleep(c["intervalo_s"])
        else:
            print(f"[aviso] {aviso}", flush=True)
            time.sleep(60)


if __name__ == "__main__":
    sys.exit(main())
