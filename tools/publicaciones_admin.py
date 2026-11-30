"""Página de administración de publicaciones de Tazón para Dos (solo local).

Uso:  python -I tools/publicaciones_admin.py [--puerto 8790] [--salida <carpeta rotacion>]   -> http://127.0.0.1:8790
      (--puerto y --salida sirven para probar en paralelo sin tocar el servicio que corre en :8790)

Piezas: salida/rotacion/estado.json + <id>.png/.txt (y <id>.historia.png, <id>.mp4 si es video, <id>.analisis.json,
historial de versiones en salida/rotacion/_versiones/<id>/vN/). Aquí se revisan, se EDITAN (texto por red, plantilla,
receta, fotos y su orden, enfoque, titular; en video segmentos, encuadre y subtítulos), se vuelven a generar
(render_editor.py / montaje.py, vía entrada_material.py) y se APRUEBAN.
Al aprobar, la pieza entra a la cola de publicaciones (tools/cola_publicaciones.py → salida/cola/cola.db, se crea al
arrancar): un envío por red según brand/publicaciones.json, cada uno con su ruta: api (nube: Apps Script/Graph),
navegador (Facebook: bot de Business Suite del Estudio TikTok :8778; WhatsApp grupo: tools/whatsapp_web.py) o
compartir (canal y estado de WhatsApp: botón Compartir). La ruta de Facebook se elige por pieza.
Reglas: sin consentimiento confirmado no se aprueba una pieza que lo pide; editar invalida la aprobación (y quita de la
cola lo que aún no salió). El estado por red se copia a la pieza («envios») y a la BD de procesos (datos/bd_enganches.py).
Los botones «Publicar en WhatsApp / Facebook» de cada pieza siguen para envíos sueltos y ensayos.
Mesas: /mesas → publicaciones/mesas/mesas.json (fuera de git: tiene teléfonos de jugadores).
Planificador semanal: /planificador (tools/planificador.py + planificador.json): propone la semana para todas las redes,
se aprueba completa y la agenda en esta cola y en el calendario del Estudio TikTok. Propone solo cada domingo 18:00.
"""
import base64, datetime as dt, json, pathlib, re, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO = ROOT.parent                                   # D:\TAZON_PARA_DOS (el kit de marca es un submódulo)
try:                         # BD de procesos (enganche directo, 18-11-2026): estado de cada publicación y envíos
    sys.path.append(str(REPO / "datos"))
    import bd_enganches as BDE
except Exception:
    BDE = None
sys.path.insert(0, str(ROOT / "tools"))
import cola_publicaciones as CP          # noqa: E402  cola → trabajador → registro (salida/cola/)
import registro_publicaciones as REG     # noqa: E402  brand/publicaciones.json
CFG_RUTA = ROOT / "tools" / "rotacion_config.json"
OUT = ROOT / "salida" / "rotacion"
ESTADO = OUT / "estado.json"
PAGINA = ROOT / "tools" / "publicaciones_admin.html"
PAGINA_MESAS = ROOT / "tools" / "mesas_admin.html"
PUERTO = 8790
MODOS = ("aprobar", "automatico")
ESTADOS = ("pendiente_aprobacion", "aprobada", "listo_automatico", "enviada_whatsapp", "rechazada")
APROBADAS = ("aprobada", "listo_automatico", "enviada_whatsapp")
CONSENTIMIENTOS = ("caras_ok", "solo_manos", "sin_personas")
COLA = None                  # cola_publicaciones.Cola (se crea en iniciar_cola)


def leer(ruta, defecto):
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else defecto


def guardar(ruta, obj):
    ruta.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def piezas():
    estado = leer(ESTADO, {"siguiente": 0, "ultima": None, "cola": []})
    cfg = leer(CFG_RUTA, {})
    lista = []
    for c in estado["cola"]:
        txt = OUT / f"{c['id']}.txt"
        lista.append({**c,
                      "texto": txt.read_text(encoding="utf-8") if txt.exists() else "",
                      "imagen": f"/img/{c['id']}.png" if (OUT / f"{c['id']}.png").exists() else None,
                      **detalle_pieza(c)})
    return {"modo": cfg.get("modo"), "cada_dias": cfg.get("cada_dias"), "siguiente": estado.get("siguiente"),
            "ultima": estado.get("ultima"), "hoy": dt.date.today().isoformat(), "piezas": lista,
            "facebook": estado_facebook(), "whatsapp": estado_whatsapp(),
            "cola": COLA.resumen() if COLA else None, "consentimientos": list(CONSENTIMIENTOS)}


# ---------- WhatsApp: bot propio (tools\whatsapp_web.py, Chrome aparte en el puerto 9350; se vincula una vez) ----------
WA_SCRIPT = ROOT / "tools" / "whatsapp_web.py"
WA_SALIDA = ROOT / "salida" / "whatsapp"
WA_CONFIG = ROOT / "tools" / "whatsapp.json"
_wa = {"proc": None, "que": ""}


def estado_whatsapp():
    ses = leer(WA_SALIDA / "sesion.json", {})
    p = _wa["proc"]
    return {"sesion": bool(ses.get("ok")), "revisada": ses.get("fecha", ""),
            "grupo": leer(WA_CONFIG, {}).get("grupo", ""), "chats": leer(WA_SALIDA / "chats.json", {}).get("chats", []),
            "ocupado": _wa["que"] if p and p.poll() is None else ""}


TRABAJOS_TT = REPO / "podcast" / "tiktok" / "trabajos"


def videos_tiktok():
    """Clips del Estudio TikTok que tienen video.mp4, con el mensaje sugerido para WhatsApp y su estado allí."""
    reg = leer(WA_SALIDA / "videos.json", {})
    out = []
    if not TRABAJOS_TT.is_dir():
        return out
    cal_raw = leer(TRABAJOS_TT.parent / "config" / "calendario.json", {})
    cal_items = cal_raw.get("items", []) if isinstance(cal_raw, dict) else cal_raw
    cal = {x.get("id"): x.get("fecha", "") for x in cal_items if isinstance(x, dict)}
    for d in sorted(TRABAJOS_TT.iterdir(), key=lambda x: x.name, reverse=True):
        if d.name.startswith("_") or not (d / "video.mp4").exists():
            continue
        m = leer(d / "momento.json", {}) or {}
        sp = (m.get("spotify") or {}).get("url") if isinstance(m.get("spotify"), dict) else ""
        # enlace del TikTok (lo guarda el Estudio al subir/programar). Si está programado, funciona desde esa hora.
        sub = leer(d / "subida.json", {}) or {}
        tk = sub.get("tiktok") if isinstance(sub.get("tiktok"), dict) else sub
        tk_url = (tk or {}).get("url") or ""
        tk_estado = (tk or {}).get("estado") or ""
        # programado → público desde fecha_programada; subido «Solo tú» → público desde su fecha del calendario
        # (el Estudio lo pasa a «Todo el mundo» a esa hora); sin fecha conocida, no se da por público
        prog = (tk or {}).get("fecha_programada") or ""
        if (tk or {}).get("privacidad") == "solo_yo":
            prog = cal.get(d.name, "")
        ahora_txt = dt.datetime.now().strftime("%Y-%m-%dT%H:%M")
        if (tk or {}).get("privacidad") == "solo_yo" or tk_estado in ("programado", "error", "pendiente"):
            publico = bool(tk_url) and bool(prog) and prog <= ahora_txt
        else:
            publico = bool(tk_url)
        titulo = m.get("titulo_tiktok") or m.get("titulo") or d.name
        desc = re.sub(r"\s*Escúchalo completo:.*$", "", str(m.get("descripcion") or ""), flags=re.S).strip()
        mensaje = "\n".join(x for x in [f"🎲 *{titulo}*", m.get("serie") and f"_{m['serie']}_", "", desc, "",
                                         tk_url and f"▶️ Míralo en TikTok: {tk_url}",
                                         sp and f"🎧 Escúchalo completo en Spotify: {sp}", "", "@tazonparados"]
                            if x is not None)
        mensaje = re.sub(r"\n{3,}", "\n\n", mensaje).strip()
        out.append({"id": d.name, "titulo": titulo, "serie": m.get("serie", ""), "mensaje": mensaje,
                    "tiktok_url": tk_url, "tiktok_estado": tk_estado, "tiktok_programado": prog, "tiktok_publico": publico,
                    "mb": round((d / "video.mp4").stat().st_size / 1e6, 1),
                    "miniatura": f"/video_mini/{d.name}" if (d / "img" / "01.png").exists() else None,
                    "whatsapp": reg.get(d.name) or {}})
    return out


def lanzar_whatsapp(args, que):
    import subprocess
    p = _wa["proc"]
    if p and p.poll() is None:
        raise ValueError(f"el bot de WhatsApp está ocupado ({_wa['que']}); espera a que termine")
    WA_SALIDA.mkdir(parents=True, exist_ok=True)
    log = open(WA_SALIDA / "bot.log", "a", encoding="utf-8")
    log.write(f"\n== {dt.datetime.now():%Y-%m-%d %H:%M:%S} {que}\n")
    log.flush()
    _wa["proc"] = subprocess.Popen([sys.executable, "-I", str(WA_SCRIPT), *args], cwd=str(ROOT), stdout=log,
                                   stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, creationflags=0x08000000)
    _wa["que"] = que
    if BDE:                  # BD: el envío es un proceso; al terminar se releen los estados que dejó el bot de WhatsApp
        el = next((args[i + 1] for i, a in enumerate(args[:-1]) if a in ("--pieza", "--video")), None)
        BDE.proceso_vigilado(_wa["proc"], "whatsapp", "pieza" if "--pieza" in args else "clip" if "--video" in args else None, el,
                             al_terminar=BDE.publicaciones_refrescar, servicio="publicaciones-tazon", origen=f"Publicaciones: {que}",
                             mesa=el.split("__")[0] if el and "__" in el else None, parametros={"args": [str(a) for a in args]})
    return _wa["proc"]


# ---------- Facebook: se publica con el Chrome del bot del Estudio TikTok (misma sesión y página que los Reels) ----------
ESTUDIO = "http://127.0.0.1:8778"
TIKTOK = REPO / "podcast" / "tiktok"


def estado_facebook():
    ses = leer(TIKTOK / ".navegador" / ".sesion_facebook", {})
    try:
        pagina = json.loads((TIKTOK / "config" / "config.json").read_text(encoding="utf-8-sig")).get("facebook_pagina") or {}
    except (OSError, ValueError):
        pagina = {}
    return {"sesion": bool(ses.get("ok")), "revisada": ses.get("fecha", ""), "usuario": ses.get("usuario", ""),
            "pagina": pagina.get("nombre") or pagina.get("id") or "", "paginas": ses.get("paginas") or []}


def encolar_estudio(accion, args):
    import urllib.request
    req = urllib.request.Request(ESTUDIO + "/api/cola", method="POST", headers={"Content-Type": "application/json"},
                                 data=json.dumps({"accion": accion, "args": args, "origen": "api"}).encode())
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read())
    except OSError as e:
        raise ValueError(f"el Estudio TikTok (:8778) no respondió: {e}")


def cambiar_pieza(pid, **campos):
    estado = leer(ESTADO, {"siguiente": 0, "ultima": None, "cola": []})
    for c in estado["cola"]:
        if c["id"] == pid:
            for k, v in campos.items():
                if v is not None:
                    c[k] = v
            guardar(ESTADO, estado)
            if BDE: BDE.pieza(c)     # BD: estado de la pieza y de sus envíos (Facebook / WhatsApp)
            return True
    return False


_lock_nueva = threading.Lock()


def nueva_pieza(png_data_url, texto="", titulo="", tipo="mesas", origen="editor de mesas", extra=None, prefijo="editor",
                archivos=None):
    """Pieza hecha a mano en un editor del kit (o por entrada_material.py) -> cola como pendiente_aprobacion.
    png_data_url: data:image/png;base64,… o los bytes del PNG. extra: campos más de la pieza (consentimiento, edicion…).
    archivos: {sufijo: ruta} que se copian como <id><sufijo> (p. ej. {".mp4": …, ".historia.png": …})."""
    if isinstance(png_data_url, (bytes, bytearray)):
        datos = bytes(png_data_url)
    else:
        m = re.match(r"data:image/png;base64,(.+)$", png_data_url or "", re.S)
        if not m:
            raise ValueError("falta la imagen PNG")
        datos = base64.b64decode(m.group(1))
    if not datos.startswith(b"\x89PNG") or len(datos) > 25_000_000:
        raise ValueError("imagen no válida")
    with _lock_nueva:
        estado = leer(ESTADO, {"siguiente": 0, "ultima": None, "cola": []})
        base = f"{prefijo}_" + dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        pid, n = base, 1
        while any(c["id"] == pid for c in estado["cola"]) or (OUT / f"{pid}.png").exists():
            n += 1
            pid = f"{base}_{n}"
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / f"{pid}.png").write_bytes(datos)
        (OUT / f"{pid}.txt").write_text(texto or "", encoding="utf-8")
        import shutil
        for sufijo, ruta in (archivos or {}).items():
            shutil.copy2(ruta, OUT / f"{pid}{sufijo}")
        estado["cola"].append({"id": pid, "fecha": dt.date.today().isoformat(), "tipo": tipo or "mesas",
                               "titulo": (titulo or "Pieza del editor")[:120], "estado": "pendiente_aprobacion",
                               "origen": origen, **(extra or {})})
        guardar(ESTADO, estado)
    if BDE: BDE.pieza(estado["cola"][-1])
    return pid


# ---------- Mesas (página /mesas): crear y administrar mesas, jugadores y su grupo de WhatsApp ----------
# Campos como en la plataforma web (Firebase «mesas»): titulo, sistema, tipo, narra, fecha, inicio, fin, lugar, cupos, nivel,
# descripcion. Más: color, estado, jugadores [{nombre, telefono, estado, invitado}], grupo {nombre, enlace}, notas.
MESAS = REPO / "publicaciones" / "mesas" / "mesas.json"     # fuera de git (.gitignore): nombres y teléfonos
COMUNIDAD_WA = "https://chat.whatsapp.com/Gf85g13vkeuBiRvgvgYj1q"   # la de publicador.js
CAMPOS_MESA = ("titulo", "sistema", "tipo", "narra", "fecha", "inicio", "fin", "lugar", "cupos", "nivel",
               "descripcion", "color", "estado", "notas")


def _limpiar_jugador(j):
    tel = re.sub(r"\D", "", str(j.get("telefono", "")))
    if len(tel) == 10 and tel.startswith("3"):
        tel = "57" + tel                      # celular de Colombia sin indicativo
    return {"nombre": str(j.get("nombre", "")).strip()[:80], "telefono": tel,
            "estado": j.get("estado") if j.get("estado") in ("inscrito", "confirmado", "en_grupo", "retirado") else "inscrito",
            "invitado": bool(j.get("invitado"))}


def guardar_mesa(m):
    with _lock_nueva:
        datos = leer(MESAS, {"mesas": []})
        limpia = {k: str(m.get(k, "") or "").strip()[:2000] for k in CAMPOS_MESA}
        limpia["jugadores"] = [_limpiar_jugador(j) for j in (m.get("jugadores") or []) if j.get("nombre") or j.get("telefono")]
        g = m.get("grupo") or {}
        enlace = str(g.get("enlace", "")).strip()
        if enlace and not enlace.startswith("https://chat.whatsapp.com/"):
            raise ValueError("el enlace del grupo debe empezar por https://chat.whatsapp.com/")
        limpia["grupo"] = {"nombre": str(g.get("nombre", "")).strip()[:100], "enlace": enlace}
        limpia["id"] = m.get("id") or "mesa_" + dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        limpia["actualizada"] = dt.datetime.now().isoformat(timespec="seconds")
        lista = [x for x in datos["mesas"] if x["id"] != limpia["id"]]
        previa = next((x for x in datos["mesas"] if x["id"] == limpia["id"]), None)
        limpia["creada"] = previa.get("creada") if previa else limpia["actualizada"]
        datos["mesas"] = ([limpia] + lista) if not previa else [limpia if x["id"] == limpia["id"] else x for x in datos["mesas"]]
        MESAS.parent.mkdir(parents=True, exist_ok=True)
        guardar(MESAS, datos)
    return limpia


def borrar_mesa(mid):
    """La quita de la lista y la guarda en mesas_borradas.json (recuperable)."""
    with _lock_nueva:
        datos = leer(MESAS, {"mesas": []})
        m = next((x for x in datos["mesas"] if x["id"] == mid), None)
        if not m:
            return False
        datos["mesas"] = [x for x in datos["mesas"] if x["id"] != mid]
        papelera = MESAS.with_name("mesas_borradas.json")
        b = leer(papelera, {"mesas": []})
        b["mesas"].append({**m, "borrada": dt.datetime.now().isoformat(timespec="seconds")})
        guardar(papelera, b)
        guardar(MESAS, datos)
    return True


def borrar_pieza(pid):
    """Quita la pieza de la cola y mueve sus archivos a salida/rotacion/_borradas (recuperable a mano)."""
    with _lock_nueva:
        estado = leer(ESTADO, {"siguiente": 0, "ultima": None, "cola": []})
        antes = len(estado["cola"])
        quitada = next((c for c in estado["cola"] if c["id"] == pid), None)
        estado["cola"] = [c for c in estado["cola"] if c["id"] != pid]
        if len(estado["cola"]) == antes:
            return False
        papelera = OUT / "_borradas"
        papelera.mkdir(exist_ok=True)
        for ext in (".png", ".txt", ".json", ".mp4", ".historia.png", ".analisis.json", ".facebook.txt"):
            f = OUT / f"{pathlib.Path(pid).name}{ext}"
            if f.exists():
                f.replace(papelera / f.name)
        guardar(ESTADO, estado)
    quitar_de_cola(quitada)
    if BDE: BDE.pieza(quitada, borrada=True)
    return True


def cambiar_config(cada_dias=None, modo=None):
    cfg = leer(CFG_RUTA, {})
    if cada_dias is not None:
        cfg["cada_dias"] = max(1, int(cada_dias))
    if modo is not None:
        if modo not in MODOS:
            raise ValueError("modo no válido")
        cfg["modo"] = modo
    guardar(CFG_RUTA, cfg)


# ---------- Cola de publicaciones (tools/cola_publicaciones.py): aprobar → un envío por red con su ruta ----------
TIPO_REGISTRO = {"mesas": "mesas_semana", "one shots": "mesas_semana", "juegos": "ludoteca", "ludoteca": "ludoteca",
                 "material": "material", "evento": "evento", "episodio": "episodio", "mesa": "mesa", "partida": "mesa"}
REDES_SIN_IMAGEN = ("tiktok",)          # el TikTok lo publica el Estudio con su propio flujo, no esta cola
SUFIJOS_VERSION = (".png", ".txt", ".mp4", ".historia.png")
_regen = {}


def configurar(salida=None):
    """Cambia la carpeta de piezas (pruebas en paralelo: --salida). La cola vive junto a ella: <salida>/../cola."""
    global OUT, ESTADO
    if salida:
        OUT = pathlib.Path(salida).resolve()
        ESTADO = OUT / "estado.json"
    OUT.mkdir(parents=True, exist_ok=True)


def pieza_de(pid):
    return next((c for c in leer(ESTADO, {"cola": []})["cola"] if c.get("id") == pid), None)


def tipo_registro(p):
    t = p.get("tipo_registro") or TIPO_REGISTRO.get(str(p.get("tipo") or "").lower())
    return t if t in REG.tipos() else None


def redes_posibles(p):
    """[{red, rutas, ruta_por_defecto, requiere_aprobacion}] según el registro (tipo de la pieza → redes)."""
    t = tipo_registro(p)
    nombres = REG.cargar()["tipos"][t].get("redes", []) if t else ["facebook", "instagram", "telegram", "whatsapp_grupo"]
    out = []
    for n in nombres:
        if n in REDES_SIN_IMAGEN:
            continue
        r = REG.red(n)
        if n == "whatsapp_estado" and not (OUT / f"{p['id']}.historia.png").exists() and not (OUT / f"{p['id']}.mp4").exists():
            continue                     # el estado es 9:16: sin versión historia no se ofrece
        out.append({"red": n, "rutas": r.get("rutas", []), "ruta_por_defecto": r.get("ruta_por_defecto"),
                    "requiere_aprobacion": bool(r.get("requiere_aprobacion"))})
    return out


def motivo_no_aprobable(p):
    if p.get("requiere_consentimiento") and not p.get("consentimiento_ok"):
        return "falta confirmar consentimiento (marca en la pieza si hay caras con permiso, solo manos o sin personas)"
    if p.get("regenerando"):
        return "se está volviendo a generar: espera la vista previa"
    if p.get("edicion_pendiente"):
        return "tiene ediciones sin generar: pulsa «Volver a generar» y revisa la vista previa"
    if p.get("datos_pendientes"):            # planificador: lo que no se sabe queda [PENDIENTE] y bloquea esta pieza
        return "faltan datos: " + ", ".join(map(str, p["datos_pendientes"])) + " (complétalos en /planificador → Datos)"
    txt = OUT / f"{p.get('id')}.txt"
    if txt.exists() and "[PENDIENTE" in txt.read_text(encoding="utf-8"):
        return "el texto tiene [PENDIENTE]: complétalo antes de aprobar"
    return ""


def quitar_de_cola(p, estricto=True):
    """Quita de la cola los envíos que aún no salieron (lo publicado no se borra de las redes)."""
    if not p or not COLA:
        return
    for cid in p.get("cola_ids") or []:
        try:
            COLA.accion(cid, "quitar")
        except ValueError as e:
            if estricto and "publicando" in str(e):
                raise ValueError("se está publicando ahora mismo en alguna red: espera a que termine")


def invalidar(pid, motivo):
    """Una edición invalida la aprobación: vuelve a pendiente y sale de la cola lo no publicado."""
    p = pieza_de(pid)
    if not p or (p.get("estado") not in APROBADAS and not p.get("cola_ids")):
        return False
    quitar_de_cola(p)
    publicados = {r: e for r, e in (p.get("envios") or {}).items() if e.get("estado") == "publicado"}
    cambiar_pieza(pid, estado="pendiente_aprobacion", cola_ids=[], envios=publicados,
                  invalidada={"fecha": dt.datetime.now().isoformat(timespec="seconds"), "motivo": motivo})
    return True


def _hora_por_defecto(p):
    hora = leer(CFG_RUTA, {}).get("hora_inicio") or "10:00"
    try:
        cuando = dt.datetime.fromisoformat(f"{p.get('fecha') or dt.date.today().isoformat()}T{hora}")
    except ValueError:
        cuando = dt.datetime.now()
    return max(cuando, dt.datetime.now().replace(second=0, microsecond=0)).isoformat(timespec="minutes")


def aprobar(pid, rutas=None, redes=None, publicar_en=None, grupos=None, ensayo=False):
    """Aprobación humana: la pieza pasa a «aprobada» y se agenda en la cola, un envío por red con su ruta.
    ensayo=True: se agenda como ensayo (nada se publica) y la pieza NO cambia de estado."""
    if not COLA:
        raise ValueError("la cola de publicaciones no está iniciada")
    p = pieza_de(pid)
    if not p:
        raise LookupError("no existe la pieza")
    bloqueo = motivo_no_aprobable(p)
    if bloqueo and not ensayo:
        raise ValueError(bloqueo)
    if p.get("estado") == "rechazada" and not ensayo:
        raise ValueError("está rechazada: cámbiala a pendiente antes de aprobarla")
    posibles = {x["red"]: x for x in redes_posibles(p)}
    elegidas = [r for r in (redes if redes is not None else (p.get("redes") or list(posibles))) if r in posibles]
    if not elegidas:
        raise ValueError("elige al menos una red (las posibles: " + ", ".join(posibles) + ")")
    rutas = {**(p.get("rutas") or {}), **(rutas or {})}
    rutas = {r: rutas.get(r) or posibles[r]["ruta_por_defecto"] for r in elegidas}
    for r, ru in rutas.items():
        if ru not in posibles[r]["rutas"]:
            raise ValueError(f"{r}: la ruta «{ru}» no está permitida ({', '.join(posibles[r]['rutas'])})")
    grupos = [g for g in (grupos or (p.get("whatsapp_config") or {}).get("grupos") or [leer(WA_CONFIG, {}).get("grupo")]) if g]
    if "whatsapp_grupo" in elegidas and rutas["whatsapp_grupo"] == "navegador" and not grupos:
        raise ValueError("elige el grupo de WhatsApp (arriba, «Grupo de destino»)")
    cuando = publicar_en or _hora_por_defecto(p)
    txt = OUT / f"{pid}.txt"
    base = txt.read_text(encoding="utf-8") if txt.exists() else ""
    por_red = p.get("textos_por_red") or {}
    grupos_texto = {}                       # un elemento de la cola por texto distinto (casi siempre uno)
    for r in elegidas:
        grupos_texto.setdefault((por_red.get(r) or base).strip(), []).append(r)
    if p.get("cola_ids"):
        quitar_de_cola(p)                   # re-aprobar (o ensayo previo): lo no publicado se reemplaza
    if not ensayo:
        cambiar_pieza(pid, estado="aprobada")       # la cola exige la pieza aprobada (aprobación humana)
    ids = []
    try:
        for mensaje, rs in grupos_texto.items():
            ids.append(COLA.agendar({"tipo": "pieza", "ref": pid, "mensaje": mensaje, "publicar_en": cuando, "redes": rs,
                                     "rutas": {r: rutas[r] for r in rs}, "grupos": grupos, "ensayo": ensayo}))
    except Exception:
        for cid in ids:                     # nada a medias: lo agendado se quita y la pieza vuelve a como estaba
            try:
                COLA.accion(cid, "quitar")
            except ValueError:
                pass
        cambiar_pieza(pid, estado=p.get("estado"), cola_ids=[])
        raise
    campos = {"cola_ids": ids, "rutas": {**(p.get("rutas") or {}), **rutas}, "redes": elegidas, "publicar_en": cuando,
              "whatsapp_config": {**(p.get("whatsapp_config") or {}), "grupos": grupos}}
    if "facebook" in rutas:          # el Estudio lee facebook_config.ruta de la pieza (api = el bot no hace nada)
        campos["facebook_config"] = {**(p.get("facebook_config") or {}), "ruta": rutas["facebook"]}
    if not ensayo:
        campos.update(estado="aprobada", aprobada={"fecha": dt.datetime.now().isoformat(timespec="seconds"),
                                                   "version": p.get("version"), "por": "usuario (Publicaciones)"})
    cambiar_pieza(pid, **campos)
    espejo_envios()
    return ids


def espejo_envios():
    """Copia el estado de cada envío de la cola a su pieza (pieza["envios"][red]) y a la BD de procesos."""
    if not COLA:
        return
    items = {it["id"]: it for it in COLA.listar(1000) if it["tipo"] == "pieza"}
    cambiadas = []
    with _lock_nueva:
        estado = leer(ESTADO, {"siguiente": 0, "ultima": None, "cola": []})
        for c in estado["cola"]:
            ids = c.get("cola_ids") or []
            if not ids:
                continue
            envios = {r: e for r, e in (c.get("envios") or {}).items() if e.get("estado") == "publicado"}
            for cid in ids:
                it = items.get(cid)
                for e in (it or {}).get("envios", []):
                    envios[CP.AL_REGISTRO.get(e["red"], e["red"])] = {
                        "estado": e["estado"], "ruta": e.get("ruta") or "", "via": e.get("via") or "",
                        "error": e.get("ultimo_error") or "", "actualizado": e.get("actualizado") or "",
                        "publicado_en": e.get("publicado_en") or "", "cola_id": cid, "ensayo": bool(it["ensayo"])}
            if envios != (c.get("envios") or {}):
                c["envios"] = envios
                cambiadas.append(c)
        if cambiadas:
            guardar(ESTADO, estado)
    if BDE:
        for c in cambiadas:
            BDE.pieza(c)


def iniciar_cola(hilo=True):
    """Crea salida/cola/ y la cola, con los bots de este servicio (Estudio :8778, WhatsApp) inyectados."""
    global COLA
    carpeta = OUT.parent / "cola"
    carpeta.mkdir(parents=True, exist_ok=True)

    def ocupado():
        p = _wa["proc"]
        return _wa["que"] if p and p.poll() is None else ""
    COLA = CP.Cola(carpeta=carpeta, rotacion=OUT, trabajos_tt=TRABAJOS_TT, lanzar_whatsapp=lanzar_whatsapp,
                   whatsapp_ocupado=ocupado, encolar_estudio=encolar_estudio, cambiar_pieza=cambiar_pieza,
                   al_cambiar=espejo_envios)
    if hilo:
        COLA.iniciar()
    return COLA


# ---------- Consentimiento, edición, «Volver a generar» y versiones (piezas hechas desde material) ----------
CAMPOS_EDICION = ("plantilla", "historia", "receta", "invertir", "titulo", "titulo2", "texto_pieza", "etiqueta", "fotos",
                  "enfoques", "segmentos", "subtitulos", "encuadre", "modo_video", "cita", "portada")


def marcar_consentimiento(pid, valor):
    if valor not in CONSENTIMIENTOS:
        raise ValueError("consentimiento no válido (caras_ok | solo_manos | sin_personas)")
    p = pieza_de(pid)
    if not p:
        raise LookupError("no existe la pieza")
    avisos = [a for a in (p.get("avisos") or []) if "consentimiento" not in a]
    ok = cambiar_pieza(pid, consentimiento=valor, consentimiento_ok=True, avisos=avisos,
                       consentimiento_marcado={"fecha": dt.datetime.now().isoformat(timespec="seconds"),
                                               "por": "usuario (Publicaciones)", "valor": valor})
    if valor != (p.get("consentimiento") or "") and p.get("estado") in APROBADAS:
        invalidar(pid, "cambió el consentimiento")
    return ok


def editar(pid, cambios):
    """Cambios de la vista de aprobación. Texto/titular/textos por red se aplican ya; los visuales dejan la pieza con
    «edicion_pendiente» hasta «Volver a generar». Cualquier edición invalida una aprobación previa."""
    p = pieza_de(pid)
    if not p:
        raise LookupError("no existe la pieza")
    campos = {}
    if "titulo_pieza" in cambios:
        campos["titulo"] = str(cambios["titulo_pieza"]).strip()[:120] or p.get("titulo")
    if "texto" in cambios:
        (OUT / f"{pid}.txt").write_text(str(cambios["texto"])[:6000], encoding="utf-8")
    if "textos_por_red" in cambios:
        validas = {x["red"] for x in redes_posibles(p)}
        campos["textos_por_red"] = {r: str(t)[:6000] for r, t in (cambios["textos_por_red"] or {}).items()
                                    if r in validas and str(t).strip()}
    visuales = {k: cambios[k] for k in CAMPOS_EDICION if k in cambios}
    if visuales:
        if not p.get("edicion"):
            raise ValueError("esta pieza no se hizo desde material: cámbiala en su editor y vuelve a enviarla")
        import entrada_material as EM
        campos["edicion"] = EM.aplicar_cambios(p["edicion"], visuales)     # valida contra el registro y el kit
        campos["edicion_pendiente"] = True
    if not campos and "texto" not in cambios:
        raise ValueError("no hay cambios")
    cambiar_pieza(pid, **campos)
    invalidar(pid, "editada")
    return pieza_de(pid)


def guardar_version(pid, nota=""):
    """Copia los archivos actuales de la pieza a _versiones/<id>/vN (N = siguiente) y lo anota en la pieza."""
    import shutil
    p = pieza_de(pid)
    # siguiente número = el mayor que exista + 1 (tras «volver a v1» no se pisa la v2)
    n = max([int(v.get("n") or 0) for v in p.get("versiones") or []] + [int(p.get("version") or 0)]) + 1
    d = OUT / "_versiones" / pid / f"v{n}"
    while d.exists():
        n += 1
        d = OUT / "_versiones" / pid / f"v{n}"
    d.mkdir(parents=True, exist_ok=True)
    for suf in SUFIJOS_VERSION:
        if (OUT / f"{pid}{suf}").exists():
            shutil.copy2(OUT / f"{pid}{suf}", d / f"pieza{suf}")
    guardar(d / "pieza.json", {k: p.get(k) for k in ("titulo", "edicion", "textos_por_red", "consentimiento")})
    versiones = (p.get("versiones") or []) + [{"n": n, "fecha": dt.datetime.now().isoformat(timespec="seconds"), "nota": nota}]
    cambiar_pieza(pid, version=n, versiones=versiones)
    return n


def regenerar(pid, esperar=False):
    """Re-renderiza la pieza con su «edicion» (render_editor.py / montaje.py vía entrada_material) en un hilo."""
    p = pieza_de(pid)
    if not p:
        raise LookupError("no existe la pieza")
    if not p.get("edicion"):
        raise ValueError("esta pieza no se hizo desde material: no hay qué volver a generar")
    h = _regen.get(pid)
    if h and h.is_alive():
        raise ValueError("ya se está generando")
    cambiar_pieza(pid, regenerando=True, error_regenerar="")

    def trabajo():
        try:
            import entrada_material as EM
            res = EM.renderizar(pid, pieza_de(pid)["edicion"], OUT)
            cambiar_pieza(pid, regenerando=False, edicion_pendiente=False, avisos_render=res.get("avisos") or [])
            guardar_version(pid, "vuelta a generar")
        except Exception as e:  # noqa: BLE001 — queda visible en la pieza
            cambiar_pieza(pid, regenerando=False, error_regenerar=f"{type(e).__name__}: {e}"[:600])
    h = threading.Thread(target=trabajo, daemon=True, name=f"regenerar-{pid}")
    _regen[pid] = h
    h.start()
    if esperar:
        h.join()
    return True


def volver_a_version(pid, n):
    import shutil
    p = pieza_de(pid)
    if not p:
        raise LookupError("no existe la pieza")
    d = OUT / "_versiones" / pid / f"v{int(n)}"
    if not d.is_dir():
        raise ValueError(f"no existe la versión v{n}")
    for suf in SUFIJOS_VERSION:
        f = d / f"pieza{suf}"
        if f.exists():
            shutil.copy2(f, OUT / f"{pid}{suf}")
        elif suf in (".mp4", ".historia.png") and (OUT / f"{pid}{suf}").exists():
            (OUT / f"{pid}{suf}").unlink()            # esa versión no tenía ese formato
    datos = leer(d / "pieza.json", {})
    cambiar_pieza(pid, **{k: v for k, v in datos.items() if k != "consentimiento" and v is not None},
                  edicion_pendiente=False, version=int(n))
    invalidar(pid, f"volvió a la versión v{n}")
    return True


def detalle_pieza(c):
    """Lo que la página necesita además de la pieza: envíos, redes posibles, formatos, análisis y opciones de edición."""
    pid = c["id"]
    extra = {"redes_posibles": redes_posibles(c), "bloqueo": motivo_no_aprobable(c),
             "historia": f"/media/{pid}.historia.png" if (OUT / f"{pid}.historia.png").exists() else None,
             "video": f"/media/{pid}.mp4" if (OUT / f"{pid}.mp4").exists() else None}
    an = leer(OUT / f"{pid}.analisis.json", None)
    if an:
        extra["analisis"] = {k: an.get(k) for k in ("tipo", "avisos", "resumen", "transcripcion", "personas", "analizadores")}
    if c.get("edicion"):
        try:
            import entrada_material as EM
            extra["opciones"] = EM.opciones(c["edicion"])
            extra["fuentes"] = [{"ruta": f, "url": EM.url_fuente(pid, f)} for f in c["edicion"].get("fotos_disponibles") or []]
        except Exception as e:  # noqa: BLE001
            extra["opciones"] = {"error": str(e)[:200]}
    return extra


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _origen_local(self):
        # Solo páginas servidas desde este PC (p. ej. el editor en :5505) pueden mandar piezas a la cola.
        o = self.headers.get("Origin", "")
        return o if urlsplit(o).hostname in ("127.0.0.1", "localhost") else ""

    def do_OPTIONS(self):
        self.send_response(204)
        if self._origen_local():
            self.send_header("Access-Control-Allow-Origin", self._origen_local())
            self.send_header("Access-Control-Allow-Methods", "POST")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def _json(self, obj, codigo=200):
        datos = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        if self._origen_local():
            self.send_header("Access-Control-Allow-Origin", self._origen_local())
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self):
        ruta = self.path.split("?")[0]
        if ruta.startswith(("/planificador", "/api/planificador")):
            import planificador as PL
            if PL.http_get(self, ruta):
                return
        if ruta.startswith(("/encuestas", "/api/encuestas")):
            import encuestas as ENC
            if ENC.http_get(self, ruta):
                return
        if ruta.startswith(("/subir", "/api/subir")):
            import entrada_subir as SUB
            if SUB.http_get(self, ruta):
                return
        if ruta in ("/", "/mesas"):
            datos = (PAGINA if ruta == "/" else PAGINA_MESAS).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(datos)))
            self.end_headers()
            self.wfile.write(datos)
        elif ruta == "/api/piezas":
            self._json(piezas())
        elif ruta == "/api/videos":
            self._json({"videos": videos_tiktok()})
        elif ruta.startswith("/video_mini/"):
            clip = pathlib.Path(ruta[len("/video_mini/"):]).name
            archivo = TRABAJOS_TT / clip / "img" / "01.png"
            if not archivo.exists():
                return self._json({"error": "no existe"}, 404)
            datos = archivo.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(datos)))
            self.end_headers()
            self.wfile.write(datos)
        elif ruta.startswith("/media/"):
            archivo = OUT / pathlib.Path(ruta[7:]).name
            tipos = {".png": "image/png", ".jpg": "image/jpeg", ".mp4": "video/mp4"}
            if not archivo.exists() or archivo.suffix not in tipos:
                return self._json({"error": "no existe"}, 404)
            self._archivo(archivo, tipos[archivo.suffix])
        elif ruta.startswith("/material/"):
            import entrada_material as EM
            archivo = EM.archivo_fuente(*ruta[len("/material/"):].split("/", 1)) if ruta.count("/") >= 3 else None
            if not archivo:
                return self._json({"error": "no existe"}, 404)
            self._archivo(archivo, "image/jpeg")
        elif ruta == "/api/cola":
            self._json({"cola": COLA.listar() if COLA else [], "resumen": COLA.resumen() if COLA else None})
        elif ruta == "/api/mesas":
            self._json({"mesas": leer(MESAS, {"mesas": []})["mesas"], "comunidad": COMUNIDAD_WA})
        elif ruta.startswith("/img/"):
            nombre = pathlib.Path(ruta[5:]).name
            archivo = OUT / nombre
            if not archivo.exists() or archivo.suffix != ".png":
                return self._json({"error": "no existe"}, 404)
            datos = archivo.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(datos)))
            self.end_headers()
            self.wfile.write(datos)
        else:
            self._json({"error": "no encontrado"}, 404)

    def _archivo(self, archivo, tipo):
        datos = archivo.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-store")         # tras «Volver a generar» se ve la imagen nueva
        self.end_headers()
        self.wfile.write(datos)

    def do_POST(self):
        if self.path.startswith("/api/subir/archivo"):   # cuerpo = bytes del archivo (no JSON): se escribe por partes
            import entrada_subir as SUB
            try:
                return self._json(SUB.guardar_archivo(self, self.path.partition("?")[2]))
            except LookupError as e:
                return self._json({"error": str(e)}, 404)
            except (ValueError, OSError) as e:
                self.close_connection = True
                return self._json({"error": str(e)}, 400)
        largo = int(self.headers.get("Content-Length", 0))
        cuerpo = json.loads(self.rfile.read(largo) or b"{}")
        ruta = self.path
        try:
            if ruta.startswith("/api/planificador/"):
                import planificador as PL
                return self._json(PL.http_post(ruta, cuerpo))
            if ruta.startswith("/api/encuestas/"):
                import encuestas as ENC
                return self._json(ENC.http_post(ruta, cuerpo))
            if ruta.startswith("/api/subir/"):
                import entrada_subir as SUB
                return self._json(SUB.http_post(ruta, cuerpo))
            if ruta == "/api/pieza":
                estado = cuerpo.get("estado")
                if estado is not None and estado not in ESTADOS:
                    return self._json({"error": "estado no válido"}, 400)
                fecha = cuerpo.get("fecha")
                if fecha is not None:
                    dt.date.fromisoformat(fecha)
                p = pieza_de(cuerpo.get("id", ""))
                if not p:
                    return self._json({"ok": False}, 404)
                if estado in APROBADAS and motivo_no_aprobable(p):
                    return self._json({"error": motivo_no_aprobable(p)}, 400)
                if estado in ("rechazada", "pendiente_aprobacion") and p.get("cola_ids"):
                    quitar_de_cola(p)
                    cambiar_pieza(p["id"], cola_ids=[])
                ok = cambiar_pieza(cuerpo.get("id", ""), estado=estado, fecha=fecha)
                return self._json({"ok": ok}, 200 if ok else 404)
            if ruta == "/api/aprobar":
                ids = aprobar(cuerpo.get("id", ""), rutas=cuerpo.get("rutas"), redes=cuerpo.get("redes"),
                              publicar_en=cuerpo.get("publicar_en") or None, grupos=cuerpo.get("grupos"),
                              ensayo=bool(cuerpo.get("ensayo")))
                return self._json({"ok": True, "cola_ids": ids})
            if ruta == "/api/consentimiento":
                return self._json({"ok": marcar_consentimiento(cuerpo.get("id", ""), cuerpo.get("valor"))})
            if ruta == "/api/editar":
                p = editar(cuerpo.get("id", ""), cuerpo.get("cambios") or {})
                if cuerpo.get("regenerar") and p.get("edicion_pendiente"):
                    regenerar(p["id"])
                return self._json({"ok": True})
            if ruta == "/api/regenerar":
                return self._json({"ok": regenerar(cuerpo.get("id", ""))})
            if ruta == "/api/version":
                return self._json({"ok": volver_a_version(cuerpo.get("id", ""), int(cuerpo.get("n", 0)))})
            if ruta == "/api/cola/accion":
                if not COLA:
                    return self._json({"error": "la cola no está iniciada"}, 400)
                COLA.accion(cuerpo.get("cola_id", ""), cuerpo.get("que", ""), cuerpo.get("red") or None)
                return self._json({"ok": True})
            if ruta == "/api/cola/ajustes":
                if not COLA:
                    return self._json({"error": "la cola no está iniciada"}, 400)
                return self._json({"ok": True, "ajustes": COLA.guardar_ajustes(cuerpo or {})})
            if ruta == "/api/mesas/guardar":
                return self._json({"ok": True, "mesa": guardar_mesa(cuerpo.get("mesa") or {})})
            if ruta == "/api/mesas/borrar":
                ok = borrar_mesa(cuerpo.get("id", ""))
                return self._json({"ok": ok}, 200 if ok else 404)
            if ruta == "/api/facebook":
                pid = cuerpo.get("id", "")
                pieza = next((c for c in leer(ESTADO, {"cola": []})["cola"] if c["id"] == pid), None)
                if not pieza:
                    return self._json({"error": "no existe la pieza"}, 404)
                ensayo = bool(cuerpo.get("ensayo"))
                if not ensayo and pieza.get("estado") not in ("aprobada", "listo_automatico", "enviada_whatsapp"):
                    return self._json({"error": "primero aprueba la pieza"}, 400)
                # mensaje propio de este anuncio en Facebook (ventana al publicar): lo lee subir_facebook --pieza
                if "mensaje" in cuerpo:
                    (OUT / f"{pathlib.Path(pid).name}.facebook.txt").write_text(str(cuerpo["mensaje"]).strip()[:6000],
                                                                              encoding="utf-8")
                # botón suelto = bot de navegador (el Estudio acepta --ruta=navegador|api; con api no hace nada)
                r = encolar_estudio("facebook_imagen", [pid, "--ruta=navegador"] + (["--ensayo"] if ensayo else []))
                cambiar_pieza(pid, facebook={"estado": "en_cola", "fecha": dt.datetime.now().isoformat(timespec="seconds"),
                                             "ensayo": ensayo},
                              facebook_config={"mensaje": cuerpo.get("mensaje")} if "mensaje" in cuerpo else None)
                return self._json({"ok": True, "tarea": r})
            if ruta == "/api/facebook/login":
                return self._json({"ok": True, "tarea": encolar_estudio("login_facebook", [])})
            if ruta == "/api/whatsapp/login":
                lanzar_whatsapp(["--login"], "vinculando")
                return self._json({"ok": True})
            if ruta == "/api/whatsapp/chats":
                lanzar_whatsapp(["--chats"], "leyendo chats")
                return self._json({"ok": True})
            if ruta == "/api/whatsapp/grupo":
                grupo = str(cuerpo.get("grupo", "")).strip()[:120]
                guardar(WA_CONFIG, {**leer(WA_CONFIG, {}), "grupo": grupo})
                return self._json({"ok": True, "grupo": grupo})
            if ruta == "/api/whatsapp/video":
                clip = pathlib.Path(str(cuerpo.get("id", ""))).name
                if not clip or not (TRABAJOS_TT / clip / "video.mp4").exists():
                    return self._json({"error": "ese clip no tiene video"}, 404)
                grupos = [str(g).strip()[:120] for g in (cuerpo.get("grupos") or []) if str(g).strip()][:10]
                if not grupos:
                    return self._json({"error": "elige al menos un grupo de destino"}, 400)
                WA_SALIDA.mkdir(parents=True, exist_ok=True)
                archivo = WA_SALIDA / f"video_{clip}_mensaje.txt"
                archivo.write_text(str(cuerpo.get("mensaje", "")).strip()[:4000], encoding="utf-8")
                ensayo = bool(cuerpo.get("ensayo"))
                p = _wa["proc"]
                if p and p.poll() is None:
                    return self._json({"error": f"el bot de WhatsApp está ocupado ({_wa['que']}); espera"}, 409)
                reg = leer(WA_SALIDA / "videos.json", {})
                reg[clip] = {**reg.get(clip, {}), "estado": "enviando", "ensayo": ensayo, "error": "",
                             "fecha": dt.datetime.now().isoformat(timespec="seconds"),
                             "config": {"grupos": grupos, "mensaje": str(cuerpo.get("mensaje", ""))}}
                guardar(WA_SALIDA / "videos.json", reg)
                modo = "enlace" if cuerpo.get("modo") == "enlace" else "video"
                reg[clip]["config"]["modo"] = modo
                guardar(WA_SALIDA / "videos.json", reg)
                lanzar_whatsapp(["--video", clip, "--mensaje-archivo", str(archivo)]
                                + [x for g in grupos for x in ("--chat", g)] + (["--ensayo"] if ensayo else [])
                                + (["--solo-enlace"] if modo == "enlace" else []),
                                ("ensayo video " if ensayo else "enviando video ") + clip)
                return self._json({"ok": True})
            if ruta == "/api/whatsapp":
                pid = cuerpo.get("id", "")
                pieza = next((c for c in leer(ESTADO, {"cola": []})["cola"] if c["id"] == pid), None)
                if not pieza:
                    return self._json({"error": "no existe la pieza"}, 404)
                ensayo = bool(cuerpo.get("ensayo"))
                if not ensayo and pieza.get("estado") not in ("aprobada", "listo_automatico", "enviada_whatsapp"):
                    return self._json({"error": "primero aprueba la pieza"}, 400)
                # configuración de ESTE anuncio (ventana «Publicar en WhatsApp»): grupos y mensaje que va con la imagen
                grupos = [str(g).strip()[:120] for g in (cuerpo.get("grupos") or []) if str(g).strip()][:10]
                grupos = grupos or [g for g in [leer(WA_CONFIG, {}).get("grupo")] if g]
                if not grupos:
                    return self._json({"error": "elige al menos un grupo de destino"}, 400)
                mensaje = str(cuerpo.get("mensaje", "")).strip()[:4000] if "mensaje" in cuerpo else None
                args = ["--pieza", pid] + [x for g in grupos for x in ("--chat", g)]
                if mensaje is not None:
                    WA_SALIDA.mkdir(parents=True, exist_ok=True)
                    archivo = WA_SALIDA / f"{pid}_mensaje.txt"
                    archivo.write_text(mensaje, encoding="utf-8")
                    args += ["--mensaje-archivo", str(archivo)]
                lanzar_whatsapp(args + (["--ensayo"] if ensayo else []), ("ensayo " if ensayo else "enviando ") + pid)
                ahora = dt.datetime.now().isoformat(timespec="seconds")
                cambiar_pieza(pid, whatsapp={**(pieza.get("whatsapp") or {}), "estado": "enviando", "fecha": ahora,
                                             "ensayo": ensayo, "error": ""},
                              whatsapp_config={"grupos": grupos, "mensaje": mensaje if mensaje is not None else
                                               (pieza.get("whatsapp_config") or {}).get("mensaje")})
                return self._json({"ok": True})
            if ruta == "/api/borrar":
                ok = borrar_pieza(cuerpo.get("id", ""))
                return self._json({"ok": ok}, 200 if ok else 404)
            if ruta == "/api/nueva_pieza":
                pid = nueva_pieza(cuerpo.get("png"), cuerpo.get("texto", ""), cuerpo.get("titulo", ""),
                                  cuerpo.get("tipo", "mesas"), cuerpo.get("origen", "editor de mesas"))
                return self._json({"ok": True, "id": pid})
            if ruta == "/api/config":
                cambiar_config(cuerpo.get("cada_dias"), cuerpo.get("modo"))
                return self._json({"ok": True})
            self._json({"error": "no encontrado"}, 404)
        except LookupError as e:
            self._json({"error": str(e)}, 404)
        except (ValueError, TypeError) as e:
            self._json({"error": str(e)}, 400)


def main():
    import argparse
    ap = argparse.ArgumentParser(description="Publicaciones de Tazón para Dos (solo local)")
    ap.add_argument("--puerto", type=int, default=PUERTO)
    ap.add_argument("--salida", help="carpeta de piezas (por defecto salida/rotacion); la cola queda en <salida>/../cola")
    ap.add_argument("--sin-trabajador", action="store_true", help="no arranca el hilo de la cola (pruebas)")
    ap.add_argument("--sin-planificador-auto", action="store_true", help="no propone sola la semana los domingos (pruebas)")
    a = ap.parse_args()
    configurar(a.salida)
    iniciar_cola(hilo=not a.sin_trabajador)
    import planificador as PL
    PL.enlazar(sys.modules[__name__])        # corre como __main__: el planificador usa ESTE módulo (con su cola)
    if not a.sin_planificador_auto:
        PL.iniciar_auto()
    print(f"Publicaciones: http://127.0.0.1:{a.puerto}  ·  piezas {OUT}  ·  cola {COLA.dir}  (Ctrl+C para detener)")
    ThreadingHTTPServer(("127.0.0.1", a.puerto), Handler).serve_forever()


if __name__ == "__main__":
    main()
