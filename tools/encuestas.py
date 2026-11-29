"""Encuestas en redes: un solo registro con los votos de todas las redes, piezas de marca y CSV de historial.

Guarda todo en salida/encuestas/encuestas.json (salida/ está en .gitignore). Cada encuesta:
  id, pregunta, opciones[], creada, abre, cierra, cerrada, estado (borrador | abierta | cerrada), receta, notas,
  redes: { <red>: { votos: [n por opción], fuente: "auto" | "manual", actualizado, nota, url } }

Telegram se llena solo: al abrir, el Apps Script manda la encuesta (encuesta_crear → sendPoll) y al cerrar trae los votos
(encuesta_cerrar → stopPoll). Usa url_nube y clave de salida/cola/ajustes.json (las mismas de la cola); si no están,
Telegram queda en modo manual con un aviso. Las demás redes (Instagram, Facebook, WhatsApp) se anotan a mano.
Las encuestas no llevan fotos de personas: las piezas son solo pregunta, opciones y marca.

Piezas (plantillas del registro brand/publicaciones.json, tipo «encuesta»): post 4:5, historia 9:16 (zona libre para el
sticker de encuesta), enlace 1.91:1 y resultado 4:5 con barras. Se generan con tools/render_editor.py en
salida/encuestas/<id>/<formato>.png.

Uso:
  python -I tools/encuestas.py nueva --pregunta "¿Qué jugamos?" --opcion "Rol" --opcion "Mesa" [--cierra 2026-12-05T18:00] [--abrir]
  python -I tools/encuestas.py lista
  python -I tools/encuestas.py abrir <id>                 # pasa a abierta (y crea la de Telegram si la nube está configurada)
  python -I tools/encuestas.py votos <id> instagram 12 30 [--nota "..."] [--url https://...]
  python -I tools/encuestas.py sincronizar <id>           # trae los votos de Telegram si la nube ya la cerró
  python -I tools/encuestas.py cerrar <id> [--sin-telegram]
  python -I tools/encuestas.py resultado <id>             # totales + pieza de resultados
  python -I tools/encuestas.py piezas <id> [--formato post --formato historia]
  python -I tools/encuestas.py csv [--salida archivo.csv]  # historial de todas las encuestas
  python -I tools/encuestas.py --probar                   # pruebas sin red (nube simulada, carpeta temporal)

Desde Publicaciones (:8790): http_get(handler, ruta) y http_post(ruta, cuerpo) atienden /encuestas y /api/encuestas/*.
"""
import csv, datetime as dt, io, json, os, pathlib, re, subprocess, sys, tempfile, threading, unicodedata, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import registro_publicaciones as REG  # noqa: E402

DIR = ROOT / "salida" / "encuestas"
AJUSTES_COLA = ROOT / "salida" / "cola" / "ajustes.json"
PAGINA = ROOT / "tools" / "encuestas.html"
RENDER = ROOT / "tools" / "render_editor.py"
BOGOTA = dt.timezone(dt.timedelta(hours=-5), "America/Bogota")   # Colombia no tiene horario de verano
ESTADOS = ("borrador", "abierta", "cerrada")
FORMATOS = ("post", "historia", "enlace", "resultado")
MAX_OPCIONES = 4            # las plantillas dibujan hasta 4 (Telegram acepta 10)
MAX_PREGUNTA, MAX_OPCION = 300, 100   # límites de Telegram
ID_OK = re.compile(r"^[\w-]{1,80}$")
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]

# Redes: nombre, sigla para la pieza de resultados, si se llena sola y cómo se hace la encuesta allí.
REDES = {
    "instagram": {"nombre": "Instagram", "sigla": "IG", "auto": False,
                  "como": "Sube la historia 9:16 y pega el sticker «Encuesta» en la zona marcada. Anota los votos que muestra la historia (Actividad) antes de que caduque a las 24 h."},
    "facebook": {"nombre": "Facebook", "sigla": "FB", "auto": False,
                 "como": "En la Página: Crear publicación → Encuesta (o en la historia, sticker de encuesta). Anota los votos al cerrar."},
    "telegram": {"nombre": "Telegram", "sigla": "TG", "auto": True,
                 "como": "Automática: al abrir la encuesta, el Apps Script la manda a los chats de TELEGRAM_CHATS; al cerrarla trae los votos."},
    "whatsapp_canal": {"nombre": "WhatsApp canal", "sigla": "WA", "auto": False,
                       "como": "En el canal: 📎 → Encuesta, pega la pregunta y las opciones (una sola respuesta). Anota los votos del canal."},
    "whatsapp_grupo": {"nombre": "WhatsApp grupo", "sigla": "WA", "auto": False,
                       "como": "En el grupo: 📎 → Encuesta, desactiva «Permitir varias respuestas». Anota los votos al cerrar."},
    "whatsapp_estado": {"nombre": "WhatsApp estado", "sigla": "WA", "auto": False,
                        "como": "Sube la historia 9:16 al estado y pega el sticker de encuesta en la zona marcada. Anota los votos antes de 24 h."},
}

_lock = threading.RLock()


# ------------------------------------------------------------------ almacenamiento
def ahora():
    return dt.datetime.now(BOGOTA).isoformat(timespec="seconds")


def _archivo():
    return DIR / "encuestas.json"


def cargar():
    try:
        d = json.loads(_archivo().read_text(encoding="utf-8"))
    except FileNotFoundError:
        d = {"version": 1, "encuestas": []}
    d.setdefault("encuestas", [])
    return d


def guardar(d):
    DIR.mkdir(parents=True, exist_ok=True)
    tmp = _archivo().with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, _archivo())


def listar():
    return cargar()["encuestas"]


def obtener(eid, d=None):
    for e in (d or cargar())["encuestas"]:
        if e["id"] == eid:
            return e
    raise LookupError(f"no hay una encuesta con id «{eid}»")


def _slug(texto, n=40):
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:n].strip("-") or "encuesta"


def _fecha(valor, campo):
    """'' o ISO (con o sin zona; sin zona = hora de Bogotá) → ISO con zona."""
    valor = str(valor or "").strip()
    if not valor:
        return ""
    try:
        f = dt.datetime.fromisoformat(valor)
    except ValueError:
        raise ValueError(f"«{campo}» no es una fecha válida (usa AAAA-MM-DD o AAAA-MM-DDTHH:MM)") from None
    return (f if f.tzinfo else f.replace(tzinfo=BOGOTA)).isoformat(timespec="seconds")


def _validar(pregunta, opciones):
    pregunta = str(pregunta or "").strip()
    if not pregunta:
        raise ValueError("falta la pregunta")
    if len(pregunta) > MAX_PREGUNTA:
        raise ValueError(f"la pregunta tiene {len(pregunta)} caracteres; Telegram acepta hasta {MAX_PREGUNTA}")
    ops = [str(o or "").strip() for o in (opciones or [])]
    ops = [o for o in ops if o]
    if not 2 <= len(ops) <= MAX_OPCIONES:
        raise ValueError(f"una encuesta lleva entre 2 y {MAX_OPCIONES} opciones (llegaron {len(ops)})")
    for i, o in enumerate(ops, 1):
        if len(o) > MAX_OPCION:
            raise ValueError(f"la opción {i} tiene {len(o)} caracteres; Telegram acepta hasta {MAX_OPCION}")
    if len(set(o.lower() for o in ops)) != len(ops):
        raise ValueError("hay opciones repetidas")
    return pregunta, ops


def _red_vacia(red, n):
    return {"votos": [0] * n, "fuente": "auto" if REDES[red]["auto"] else "manual", "actualizado": "", "nota": "", "url": ""}


def crear(pregunta, opciones, abre="", cierra="", redes=None, receta="general", notas=""):
    pregunta, ops = _validar(pregunta, opciones)
    redes = list(redes or REDES)
    malas = [r for r in redes if r not in REDES]
    if malas:
        raise ValueError(f"red desconocida: {', '.join(malas)} (hay: {', '.join(REDES)})")
    with _lock:
        d = cargar()
        base = f"{dt.datetime.now(BOGOTA):%Y-%m-%d}-{_slug(pregunta)}"
        eid, n = base, 1
        while any(e["id"] == eid for e in d["encuestas"]):
            n += 1
            eid = f"{base}-{n}"
        e = {"id": eid, "pregunta": pregunta, "opciones": ops, "creada": ahora(), "abre": _fecha(abre, "abre"),
             "cierra": _fecha(cierra, "cierra"), "cerrada": "", "estado": "borrador", "receta": receta or "general",
             "notas": str(notas or ""), "redes": {r: _red_vacia(r, len(ops)) for r in redes}}
        d["encuestas"].append(e)
        guardar(d)
        return e


def editar(eid, **campos):
    """Cambia pregunta/opciones (solo en borrador), abre, cierra, receta, notas o la lista de redes."""
    with _lock:
        d = cargar()
        e = obtener(eid, d)
        if "pregunta" in campos or "opciones" in campos:
            if e["estado"] != "borrador":
                raise ValueError("la pregunta y las opciones solo se cambian en borrador (ya salió a las redes)")
            e["pregunta"], e["opciones"] = _validar(campos.get("pregunta", e["pregunta"]), campos.get("opciones", e["opciones"]))
            for r in e["redes"]:
                e["redes"][r]["votos"] = [0] * len(e["opciones"])
        for k in ("abre", "cierra"):
            if k in campos:
                e[k] = _fecha(campos[k], k)
        for k in ("receta", "notas"):
            if k in campos:
                e[k] = str(campos[k] or "")
        if "redes" in campos:
            nuevas = [r for r in campos["redes"] if r in REDES]
            e["redes"] = {r: e["redes"].get(r) or _red_vacia(r, len(e["opciones"])) for r in nuevas}
        guardar(d)
        return e


def borrar(eid):
    with _lock:
        d = cargar()
        e = obtener(eid, d)
        if e["estado"] == "abierta" and (e["redes"].get("telegram") or {}).get("chats"):
            raise ValueError("está abierta en Telegram: ciérrala antes de borrarla")
        d["encuestas"] = [x for x in d["encuestas"] if x["id"] != eid]
        guardar(d)


def registrar_votos(eid, red, votos, fuente="manual", nota=None, url=None):
    if red not in REDES:
        raise ValueError(f"red desconocida: {red}")
    if fuente not in ("auto", "manual"):
        raise ValueError("fuente debe ser «auto» o «manual»")
    with _lock:
        d = cargar()
        e = obtener(eid, d)
        try:
            vs = [int(str(v).strip() or 0) for v in votos]
        except ValueError:
            raise ValueError("los votos son números enteros") from None
        if len(vs) != len(e["opciones"]):
            raise ValueError(f"esta encuesta tiene {len(e['opciones'])} opciones y llegaron {len(vs)} números")
        if any(v < 0 for v in vs):
            raise ValueError("no hay votos negativos")
        r = e["redes"].setdefault(red, _red_vacia(red, len(vs)))
        r.update(votos=vs, fuente=fuente, actualizado=ahora())
        if nota is not None:
            r["nota"] = str(nota)
        if url is not None:
            r["url"] = str(url)
        guardar(d)
        return e


def porcentajes(votos):
    """Porcentajes enteros que suman 100 (mayor residuo), igual que la plantilla encuesta_resultado."""
    total = sum(votos)
    if not total:
        return [0] * len(votos)
    exactos = [v * 100 / total for v in votos]
    base = [int(x) for x in exactos]
    for i in sorted(range(len(votos)), key=lambda i: exactos[i] - base[i], reverse=True)[:100 - sum(base)]:
        base[i] += 1
    return base


def totales(e):
    n = len(e["opciones"])
    votos = [0] * n
    por_red = {}
    for red, r in e["redes"].items():
        vs = (r.get("votos") or [0] * n)[:n]
        for i, v in enumerate(vs):
            votos[i] += int(v or 0)
        por_red[red] = sum(int(v or 0) for v in vs)
    total = sum(votos)
    maximo = max(votos) if votos else 0
    return {"votos": votos, "total": total, "pct": porcentajes(votos), "por_red": por_red,
            "ganadoras": [i for i, v in enumerate(votos) if total and v == maximo]}


# ------------------------------------------------------------------ nube (Apps Script) para Telegram
def nube_configurada():
    try:
        a = json.loads(AJUSTES_COLA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    url, clave = str(a.get("url_nube") or ""), str(a.get("clave") or "")
    if url.startswith("https://script.google.com/") and len(clave) >= 20:
        return url, clave
    return None


def _nube_http(accion, datos, timeout=90):
    conf = nube_configurada()
    if not conf:
        raise RuntimeError("la nube no está configurada (Publicaciones → Cola → Ajustes: URL del Apps Script y clave)")
    cuerpo = json.dumps({"accion": accion, "clave": conf[1], **datos}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(conf[0], data=cuerpo, method="POST", headers={"Content-Type": "text/plain;charset=utf-8"})
    with urllib.request.urlopen(req, timeout=timeout) as r:     # Apps Script responde con un 302: urllib lo sigue
        txt = r.read().decode("utf-8", "replace")
    try:
        j = json.loads(txt)
    except ValueError:
        raise RuntimeError("la nube no respondió JSON (¿URL /exec correcta?): " + txt[:160]) from None
    if not j.get("ok"):
        raise RuntimeError(j.get("error") or "la nube respondió con error")
    return j


nube = _nube_http     # las pruebas lo reemplazan por un simulador


def _telegram_desde_nube(e, enc_nube):
    """Copia a la red telegram lo que devolvió el Apps Script (chats, errores y, si ya cerró, los votos)."""
    r = e["redes"].setdefault("telegram", _red_vacia("telegram", len(e["opciones"])))
    chats = enc_nube.get("chats") or {}
    r["fuente"] = "auto"
    r["chats"] = {k: {kk: v.get(kk) for kk in ("ok", "message_id", "cerrada", "error")} for k, v in chats.items()}
    errores = [f"{k}: {v['error']}" for k, v in chats.items() if v.get("error")]
    r["nota"] = ("; ".join(errores) if errores else f"Automática en {len(chats)} chat(s) de Telegram.")[:400]
    if enc_nube.get("estado") == "cerrada" or any(v.get("votos") for v in chats.values()):
        votos = list(enc_nube.get("votos") or [])[:len(e["opciones"])]
        if len(votos) == len(e["opciones"]):
            r["votos"] = [int(v or 0) for v in votos]
            r["actualizado"] = ahora()
    return r


def _telegram_manual(e, motivo):
    r = e["redes"].get("telegram")
    if r is not None:
        r["fuente"] = "manual"
        r["nota"] = f"Modo manual: {motivo}. Haz la encuesta en Telegram (📎 → Encuesta) y anota los votos aquí."[:400]


def abrir(eid):
    """Pasa a «abierta». Si la encuesta incluye Telegram y la nube está configurada, la crea allí (sendPoll)."""
    avisos = []
    with _lock:
        d = cargar()
        e = obtener(eid, d)
        if e["estado"] == "cerrada":
            raise ValueError("esa encuesta ya está cerrada")
        if "telegram" in e["redes"] and not (e["redes"]["telegram"].get("chats") and e["estado"] == "abierta"):
            if not nube_configurada():
                _telegram_manual(e, "la nube no está configurada")
                avisos.append("Telegram queda manual: falta la URL del Apps Script o la clave en Publicaciones → Cola → Ajustes.")
            else:
                datos = {"id": eid, "pregunta": e["pregunta"], "opciones": e["opciones"], "anonima": True}
                if e.get("cierra"):
                    datos["cierra"] = e["cierra"]
                try:
                    _telegram_desde_nube(e, nube("encuesta_crear", datos)["encuesta"])
                except Exception as err:  # noqa: BLE001  la encuesta se abre igual en las demás redes
                    e["redes"]["telegram"]["nota"] = f"No se pudo crear en Telegram: {err}"[:400]
                    avisos.append(f"Telegram: {err}")
        e["estado"] = "abierta"
        e["abre"] = e.get("abre") or ahora()
        guardar(d)
        return e, avisos


def sincronizar(eid):
    """Pregunta a la nube por la encuesta de Telegram (la cierra sola el Apps Script cuando pasa «cierra»)."""
    with _lock:
        d = cargar()
        e = obtener(eid, d)
        tg = e["redes"].get("telegram") or {}
        if tg.get("fuente") != "auto" or not tg.get("chats"):
            return e, ["Telegram no está en modo automático para esta encuesta."]
        if not nube_configurada():
            return e, ["La nube no está configurada."]
        enc = nube("encuesta_estado", {"id": eid})["encuesta"]
        _telegram_desde_nube(e, enc)
        guardar(d)
        return e, []


def cerrar(eid, sin_telegram=False):
    """Cierra la encuesta. Telegram automático: stopPoll en la nube y sus votos quedan en la red telegram.
    Si la nube falla, NO se cierra (RuntimeError) salvo con sin_telegram=True."""
    avisos = []
    with _lock:
        d = cargar()
        e = obtener(eid, d)
        if e["estado"] == "cerrada":
            return e, ["Ya estaba cerrada."]
        tg = e["redes"].get("telegram") or {}
        if tg.get("fuente") == "auto" and tg.get("chats") and not sin_telegram:
            if not nube_configurada():
                raise RuntimeError("la nube no está configurada: no se puede cerrar la encuesta de Telegram "
                                   "(usa «cerrar sin Telegram» y anota esos votos a mano)")
            enc = nube("encuesta_cerrar", {"id": eid})["encuesta"]
            _telegram_desde_nube(e, enc)
            if enc.get("estado") != "cerrada":
                guardar(d)
                raise RuntimeError("Telegram no cerró en todos los chats: " + (tg.get("nota") or "vuelve a intentar"))
        elif sin_telegram and tg.get("chats"):
            avisos.append("La encuesta de Telegram sigue abierta allá: ciérrala a mano y anota sus votos.")
        e["estado"] = "cerrada"
        e["cerrada"] = ahora()
        guardar(d)
        return e, avisos


# ------------------------------------------------------------------ piezas
def fecha_corta(iso):
    try:
        f = dt.datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        f = dt.datetime.now(BOGOTA)
    return f"{f.day} de {MESES[f.month - 1]}"


def valores(e, formato):
    v = {"receta": e.get("receta") or "general", "pregunta": e["pregunta"]}
    for i in range(MAX_OPCIONES):
        v[f"opcion{i + 1}"] = e["opciones"][i] if i < len(e["opciones"]) else ""
    if formato == "resultado":
        t = totales(e)
        for i in range(MAX_OPCIONES):
            v[f"votos{i + 1}"] = t["votos"][i] if i < len(t["votos"]) else 0
        siglas = []
        for red, n in t["por_red"].items():
            if n and REDES[red]["sigla"] not in siglas:
                siglas.append(REDES[red]["sigla"])
        v["redes"] = " · ".join(siglas)
        v["fecha"] = fecha_corta(e.get("cerrada") or e.get("cierra") or "")
    if formato == "post":
        con_sticker = [REDES[r]["nombre"] for r in e["redes"] if r in ("instagram", "whatsapp_estado")]
        v["pie"] = "VOTA EN LAS HISTORIAS Y EN EL CANAL." if con_sticker else "VOTA EN EL CANAL Y EN EL GRUPO."
    return v


def ruta_pieza(eid, formato):
    return DIR / eid / f"{formato}.png"


def render(eid, formatos=("post", "historia", "resultado")):
    """Genera las piezas con render_editor.py. Devuelve {formato: ruta}."""
    e = obtener(eid)
    jobs, salida = [], {}
    for fmt in formatos:
        if fmt not in FORMATOS:
            raise ValueError(f"formato desconocido: {fmt} (hay: {', '.join(FORMATOS)})")
        tid = REG.plantilla("encuesta", fmt)
        if not tid:
            raise ValueError(f"el registro no tiene plantilla de encuesta para «{fmt}»")
        salida[fmt] = ruta_pieza(eid, fmt)
        jobs.append({"template": tid, "values": valores(e, fmt), "output": str(salida[fmt])})
    (DIR / eid).mkdir(parents=True, exist_ok=True)
    jf = DIR / eid / "jobs.json"
    jf.write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf-8")
    subprocess.run([sys.executable, "-I", str(RENDER), str(jf)], check=True, stdout=subprocess.DEVNULL, timeout=600)
    return salida


# ------------------------------------------------------------------ CSV (historial)
def csv_texto(encuestas=None):
    """Una fila por encuesta × opción, con los votos de cada red. Separador «;» y BOM para el Excel en español."""
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow(["id", "pregunta", "estado", "creada", "abre", "cierra", "cerrada", "n", "opcion",
                *[f"votos_{r}" for r in REDES], "votos_total", "porcentaje", "ganadora", "total_encuesta", "fuentes"])
    for e in (cargar()["encuestas"] if encuestas is None else encuestas):
        t = totales(e)
        fuentes = ", ".join(f"{r}:{x.get('fuente')}" for r, x in e["redes"].items())
        for i, op in enumerate(e["opciones"]):
            por_red = [((e["redes"].get(r) or {}).get("votos") or [""] * len(e["opciones"]))[i] if r in e["redes"] else "" for r in REDES]
            w.writerow([e["id"], e["pregunta"], e["estado"], e["creada"], e.get("abre", ""), e.get("cierra", ""), e.get("cerrada", ""),
                        i + 1, op, *por_red, t["votos"][i], t["pct"][i], "sí" if i in t["ganadoras"] else "", t["total"], fuentes])
    return "﻿" + buf.getvalue()


# ------------------------------------------------------------------ HTTP (lo monta publicaciones_admin.py en :8790)
def _vista(e):
    return {**e, "totales": totales(e), "piezas": {f: ruta_pieza(e["id"], f).exists() for f in FORMATOS}}


def http_get(h, ruta):
    """GET de /encuestas y /api/encuestas… · h = el Handler de publicaciones_admin. True si lo atendió."""
    if ruta == "/encuestas":
        return _enviar(h, PAGINA.read_bytes(), "text/html; charset=utf-8")
    if ruta == "/api/encuestas":
        h._json({"encuestas": [_vista(e) for e in reversed(listar())],
                 "redes": REDES, "nube": bool(nube_configurada()), "formatos": list(FORMATOS)})
        return True
    if ruta == "/api/encuestas/csv":
        nombre = f"encuestas_{dt.datetime.now(BOGOTA):%Y-%m-%d}.csv"
        return _enviar(h, csv_texto().encode("utf-8"), "text/csv; charset=utf-8", {"Content-Disposition": f'attachment; filename="{nombre}"'})
    m = re.match(r"^/api/encuestas/pieza/([\w-]{1,80})/(\w+)\.png$", ruta)
    if m and m.group(2) in FORMATOS:
        archivo = ruta_pieza(m.group(1), m.group(2))
        if not archivo.exists():
            h._json({"error": "no existe"}, 404)
            return True
        return _enviar(h, archivo.read_bytes(), "image/png", {"Cache-Control": "no-store"})
    return False


def _enviar(h, datos, tipo, extra=None):
    h.send_response(200)
    h.send_header("Content-Type", tipo)
    h.send_header("Content-Length", str(len(datos)))
    for k, v in (extra or {}).items():
        h.send_header(k, v)
    h.end_headers()
    h.wfile.write(datos)
    return True


def _publicaciones():
    """El módulo de Publicaciones que está corriendo (para mandar una pieza a su cola de aprobación)."""
    for nombre in ("__main__", "publicaciones_admin"):
        m = sys.modules.get(nombre)
        if m is not None and hasattr(m, "nueva_pieza"):
            return m
    raise RuntimeError("Publicaciones no está corriendo en este proceso")


def http_post(ruta, cuerpo):
    """POST /api/encuestas/<acción> → dict. ValueError/LookupError suben (Publicaciones responde 400/404);
    los errores de la nube vuelven como {"error": …} para mostrarlos en la página."""
    accion = ruta.rsplit("/", 1)[-1]
    eid = str(cuerpo.get("id") or "")
    if eid and not ID_OK.match(eid):
        raise ValueError("id no válido")
    try:
        if accion == "nueva":
            e = crear(cuerpo.get("pregunta"), cuerpo.get("opciones"), cuerpo.get("abre", ""), cuerpo.get("cierra", ""),
                      cuerpo.get("redes"), cuerpo.get("receta", "general"), cuerpo.get("notas", ""))
            return {"ok": True, "encuesta": _vista(e)}
        if accion == "editar":
            campos = {k: cuerpo[k] for k in ("pregunta", "opciones", "abre", "cierra", "receta", "notas", "redes") if k in cuerpo}
            return {"ok": True, "encuesta": _vista(editar(eid, **campos))}
        if accion == "votos":
            e = registrar_votos(eid, cuerpo.get("red"), cuerpo.get("votos") or [], "manual", cuerpo.get("nota"), cuerpo.get("url"))
            return {"ok": True, "encuesta": _vista(e)}
        if accion in ("abrir", "cerrar", "sincronizar"):
            if accion == "abrir":
                e, avisos = abrir(eid)
            elif accion == "cerrar":
                e, avisos = cerrar(eid, bool(cuerpo.get("sin_telegram")))
            else:
                e, avisos = sincronizar(eid)
            return {"ok": True, "encuesta": _vista(e), "avisos": avisos}
        if accion == "piezas":
            formatos = cuerpo.get("formatos") or ["post", "historia"]
            render(eid, formatos)
            return {"ok": True, "encuesta": _vista(obtener(eid))}
        if accion == "a_publicaciones":
            fmt = cuerpo.get("formato") or "post"
            archivo = ruta_pieza(eid, fmt)
            if not archivo.exists():
                render(eid, [fmt])
            e = obtener(eid)
            pid = _publicaciones().nueva_pieza(archivo.read_bytes(), cuerpo.get("texto") or e["pregunta"],
                                               f"Encuesta: {e['pregunta']}"[:120], "encuesta", "encuestas", prefijo="encuesta")
            return {"ok": True, "pieza": pid}
        if accion == "borrar":
            borrar(eid)
            return {"ok": True}
    except (RuntimeError, OSError, subprocess.SubprocessError) as err:
        return {"error": str(err)}
    raise LookupError(f"acción desconocida: {accion}")


# ------------------------------------------------------------------ pruebas sin red
def probar():
    global DIR, AJUSTES_COLA, nube
    import contextlib
    antes = (DIR, AJUSTES_COLA, nube)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="tpd-encuestas-"))
    DIR, AJUSTES_COLA = tmp / "encuestas", tmp / "cola" / "ajustes.json"
    llamadas, nube_doc = [], {}

    def simulada(accion, datos, timeout=0):
        llamadas.append((accion, datos))
        if accion == "encuesta_crear":
            nube_doc.update(estado="abierta", votos=[0] * len(datos["opciones"]),
                            chats={"@canal": {"ok": True, "message_id": 901}})
        elif accion == "encuesta_cerrar":
            nube_doc.update(estado="cerrada", votos=[4, 1], chats={"@canal": {"ok": True, "message_id": 901, "cerrada": "x", "votos": [4, 1]}})
        return {"ok": True, "encuesta": dict(nube_doc)}

    nube = simulada
    ok = fallas = 0

    @contextlib.contextmanager
    def prueba(nombre):
        nonlocal ok, fallas
        try:
            yield
            ok += 1
            print("  ✓ " + nombre)
        except Exception as err:  # noqa: BLE001
            fallas += 1
            print(f"  ✗ {nombre}: {type(err).__name__}: {err}")

    try:
        with prueba("crear valida pregunta y opciones (2–4, ≤100, sin repetir) y arranca en borrador con todas las redes"):
            for mal in [("", ["a", "b"]), ("¿?", ["a"]), ("¿?", ["a", "b", "c", "d", "e"]), ("¿?", ["a", "A"]), ("x" * 301, ["a", "b"]), ("¿?", ["a", "b" * 101])]:
                try:
                    crear(*mal)
                    raise AssertionError(f"debió fallar: {mal}")
                except ValueError:
                    pass
            e = crear("¿Rol o mesa?", ["Rol", "Mesa", " "], cierra="2026-12-05T18:00")
            assert e["estado"] == "borrador" and e["opciones"] == ["Rol", "Mesa"] and set(e["redes"]) == set(REDES)
            assert e["cierra"] == "2026-12-05T18:00:00-05:00" and e["redes"]["telegram"]["fuente"] == "auto"
            assert e["redes"]["instagram"]["votos"] == [0, 0]
        eid = e["id"]
        with prueba("sin nube configurada: abrir deja Telegram en modo manual con aviso y no llama a la nube"):
            e, avisos = abrir(eid)
            assert e["estado"] == "abierta" and avisos and "manual" in avisos[0]
            assert e["redes"]["telegram"]["fuente"] == "manual" and not llamadas
        with prueba("votos manuales por red: validan cantidad y números; totales suman y % suma 100"):
            registrar_votos(eid, "instagram", [12, 30], nota="historia del lunes")
            registrar_votos(eid, "whatsapp_grupo", ["1", "2"])
            for mal in ([1], [1, -1], ["x", 1]):
                try:
                    registrar_votos(eid, "instagram", mal)
                    raise AssertionError("debió fallar")
                except ValueError:
                    pass
            t = totales(obtener(eid))
            assert t["votos"] == [13, 32] and t["total"] == 45 and sum(t["pct"]) == 100 and t["ganadoras"] == [1], t
            assert porcentajes([1, 1, 1]) == [34, 33, 33] and porcentajes([0, 0]) == [0, 0]
        with prueba("con nube: abrir crea la de Telegram (encuesta_crear con cierra) y cerrar trae sus votos (encuesta_cerrar)"):
            AJUSTES_COLA.parent.mkdir(parents=True)
            AJUSTES_COLA.write_text(json.dumps({"url_nube": "https://script.google.com/macros/s/x/exec", "clave": "k" * 24}), encoding="utf-8")
            e2 = crear("¿Sábado o domingo?", ["Sábado", "Domingo"], cierra="2026-12-01T20:00", redes=["telegram", "instagram"])
            e2, avisos = abrir(e2["id"])
            assert not avisos and llamadas[0][0] == "encuesta_crear" and llamadas[0][1]["cierra"] == "2026-12-01T20:00:00-05:00"
            assert llamadas[0][1]["anonima"] is True and e2["redes"]["telegram"]["chats"]["@canal"]["message_id"] == 901
            registrar_votos(e2["id"], "instagram", [2, 2])
            e2, _ = cerrar(e2["id"])
            assert llamadas[-1] == ("encuesta_cerrar", {"id": e2["id"]})
            assert e2["estado"] == "cerrada" and e2["redes"]["telegram"]["votos"] == [4, 1] and totales(e2)["votos"] == [6, 3]
            assert cerrar(e2["id"])[1] == ["Ya estaba cerrada."] and len(llamadas) == 2
        with prueba("si la nube falla al cerrar, la encuesta sigue abierta; «sin Telegram» la cierra con aviso"):
            e3 = crear("¿Té o café?", ["Té", "Café"], redes=["telegram"])
            abrir(e3["id"])
            nube = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("HTTP 500"))  # noqa: E731
            try:
                cerrar(e3["id"])
                raise AssertionError("debió fallar")
            except RuntimeError:
                pass
            assert obtener(e3["id"])["estado"] == "abierta"
            e3, avisos = cerrar(e3["id"], sin_telegram=True)
            assert e3["estado"] == "cerrada" and "a mano" in avisos[0]
            nube = simulada
        with prueba("valores de las plantillas: opciones vacías, votos, siglas sin repetir WA y fecha en español"):
            v = valores(obtener(eid), "resultado")
            assert v["opcion3"] == "" and v["votos1"] == 13 and v["votos2"] == 32 and v["redes"] == "IG · WA", v
            assert valores(obtener(eid), "post")["pie"].startswith("VOTA") and fecha_corta("2026-12-05T18:00:00-05:00") == "5 de diciembre"
            assert REG.plantilla("encuesta", "resultado") == "encuesta_resultado"
        with prueba("CSV: una fila por encuesta × opción, «;» y BOM, con votos por red y ganadora"):
            filas = list(csv.reader(io.StringIO(csv_texto().lstrip("﻿")), delimiter=";"))
            assert filas[0][0] == "id" and len(filas) == 1 + 2 + 2 + 2
            fila = next(f for f in filas if f[0] == eid and f[8] == "Mesa")
            cab = filas[0]
            assert fila[cab.index("votos_instagram")] == "30" and fila[cab.index("votos_total")] == "32" and fila[cab.index("ganadora")] == "sí"
        with prueba("HTTP: lista, votos, errores de nube como {error}, acción desconocida y id raro"):
            class H:
                def __init__(self):
                    self.r = None

                def _json(self, o, c=200):
                    self.r = (c, o)
            h = H()
            assert http_get(h, "/api/encuestas") and h.r[1]["encuestas"][0]["totales"]["total"] >= 0 and h.r[1]["nube"] is True
            assert http_post("/api/encuestas/votos", {"id": eid, "red": "facebook", "votos": [1, 0]})["ok"]
            assert http_get(h, "/api/encuestas/pieza/no-existe/post.png") and h.r[0] == 404
            assert not http_get(h, "/otra")
            for ruta, cuerpo, exc in (("/api/encuestas/nada", {}, LookupError), ("/api/encuestas/votos", {"id": "../x"}, ValueError)):
                try:
                    http_post(ruta, cuerpo)
                    raise AssertionError("debió fallar")
                except exc:
                    pass
            nube = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("sin red"))  # noqa: E731
            e4 = crear("¿Uno o dos?", ["Uno", "Dos"], redes=["telegram"])
            abrir(e4["id"])  # falla la nube al crear: se abre con aviso
            assert "No se pudo crear" in obtener(e4["id"])["redes"]["telegram"]["nota"]
            nube = simulada
        with prueba("borrar: no deja borrar una abierta en Telegram; sí un borrador"):
            e6 = crear("¿Abierta?", ["Sí", "No"], redes=["telegram"])
            abrir(e6["id"])
            try:
                borrar(e6["id"])
                raise AssertionError("no debió borrarse")
            except ValueError:
                pass
            e5 = crear("¿Borrar?", ["Sí", "No"])
            borrar(e5["id"])
            try:
                obtener(e5["id"])
                raise AssertionError("debió borrarse")
            except LookupError:
                pass
    finally:
        DIR, AJUSTES_COLA, nube = antes
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{ok} pruebas bien, {fallas} con fallas")
    return fallas == 0


# ------------------------------------------------------------------ consola
def _imprimir(e):
    t = totales(e)
    print(f"{e['id']}  [{e['estado']}]  {e['pregunta']}")
    for i, op in enumerate(e["opciones"]):
        barra = "█" * round(t["pct"][i] / 4)
        print(f"  {'ABCD'[i]}. {op:<30} {t['votos'][i]:>5}  {t['pct'][i]:>3} %  {barra}{'  ← gana' if i in t['ganadoras'] else ''}")
    print(f"  total {t['total']} · " + " · ".join(f"{r} {n} ({e['redes'][r]['fuente']})" for r, n in t["por_red"].items()))


def main(argv=None):
    import argparse
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    ap = argparse.ArgumentParser(description="Encuestas en redes de Tazón para Dos (registro único de votos)")
    ap.add_argument("--probar", action="store_true", help="pruebas sin red en una carpeta temporal")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("nueva")
    p.add_argument("--pregunta", required=True)
    p.add_argument("--opcion", action="append", required=True)
    p.add_argument("--abre", default="")
    p.add_argument("--cierra", default="")
    p.add_argument("--red", action="append", choices=list(REDES))
    p.add_argument("--receta", default="general")
    p.add_argument("--abrir", action="store_true", help="la abre ya (crea la de Telegram si la nube está configurada)")
    sub.add_parser("lista")
    for nombre in ("ver", "abrir", "sincronizar", "resultado", "borrar"):
        sub.add_parser(nombre).add_argument("id")
    p = sub.add_parser("cerrar")
    p.add_argument("id")
    p.add_argument("--sin-telegram", action="store_true")
    p = sub.add_parser("votos")
    p.add_argument("id")
    p.add_argument("red", choices=list(REDES))
    p.add_argument("votos", nargs="+", type=int)
    p.add_argument("--nota")
    p.add_argument("--url")
    p = sub.add_parser("piezas")
    p.add_argument("id")
    p.add_argument("--formato", action="append", choices=list(FORMATOS))
    p = sub.add_parser("csv")
    p.add_argument("--salida", help="por defecto salida/encuestas/encuestas.csv")
    a = ap.parse_args(argv)
    if a.probar:
        return 0 if probar() else 1
    try:
        if a.cmd == "nueva":
            e = crear(a.pregunta, a.opcion, a.abre, a.cierra, a.red, a.receta)
            if a.abrir:
                e, avisos = abrir(e["id"])
                for x in avisos:
                    print("aviso:", x)
            _imprimir(e)
        elif a.cmd == "lista":
            for e in listar():
                t = totales(e)
                print(f"{e['id']:<60} {e['estado']:<9} {t['total']:>5} votos")
        elif a.cmd == "ver":
            _imprimir(obtener(a.id))
        elif a.cmd in ("abrir", "sincronizar", "cerrar"):
            fn = {"abrir": abrir, "sincronizar": sincronizar}.get(a.cmd) or (lambda i: cerrar(i, a.sin_telegram))
            e, avisos = fn(a.id)
            for x in avisos:
                print("aviso:", x)
            _imprimir(e)
        elif a.cmd == "votos":
            _imprimir(registrar_votos(a.id, a.red, a.votos, "manual", a.nota, a.url))
        elif a.cmd == "resultado":
            _imprimir(obtener(a.id))
            print("pieza:", render(a.id, ["resultado"])["resultado"])
        elif a.cmd == "piezas":
            for fmt, ruta in render(a.id, a.formato or ["post", "historia", "resultado"]).items():
                print(f"{fmt}: {ruta}")
        elif a.cmd == "csv":
            destino = pathlib.Path(a.salida) if a.salida else DIR / "encuestas.csv"
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(csv_texto(), encoding="utf-8", newline="")
            print(destino)
        elif a.cmd == "borrar":
            borrar(a.id)
        else:
            ap.print_help()
    except (ValueError, LookupError, RuntimeError) as err:
        print("error:", err, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
