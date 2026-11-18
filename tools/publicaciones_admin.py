"""Página de administración de publicaciones de Tazón para Dos (solo local).

Uso:  python -I tools/publicaciones_admin.py          -> http://127.0.0.1:8790

Muestra la cola de salida/rotacion/estado.json con imagen y texto. Permite aprobar,
rechazar, programar la fecha de cada pieza, cambiar cada cuántos días sale una pieza y
el modo (aprobar / automatico), y marcar piezas como enviadas a WhatsApp.
No envía nada a ninguna red: WhatsApp se envía a mano desde el botón de copiar/descargar,
y Facebook queda pendiente hasta redesplegar el script de Apps Script.
"""
import base64, datetime as dt, json, pathlib, re, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
try:                         # BD de procesos (enganche directo, 18-11-2026): estado de cada publicación y envíos
    sys.path.append(r"D:\TAZON_PARA_DOS\datos")
    import bd_enganches as BDE
except Exception:
    BDE = None

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG_RUTA = ROOT / "tools" / "rotacion_config.json"
OUT = ROOT / "salida" / "rotacion"
ESTADO = OUT / "estado.json"
PAGINA = ROOT / "tools" / "publicaciones_admin.html"
PAGINA_MESAS = ROOT / "tools" / "mesas_admin.html"
PUERTO = 8790
MODOS = ("aprobar", "automatico")
ESTADOS = ("pendiente_aprobacion", "aprobada", "listo_automatico", "enviada_whatsapp", "rechazada")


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
                      "imagen": f"/img/{c['id']}.png" if (OUT / f"{c['id']}.png").exists() else None})
    return {"modo": cfg.get("modo"), "cada_dias": cfg.get("cada_dias"), "siguiente": estado.get("siguiente"),
            "ultima": estado.get("ultima"), "hoy": dt.date.today().isoformat(), "piezas": lista,
            "facebook": estado_facebook(), "whatsapp": estado_whatsapp()}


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


TRABAJOS_TT = pathlib.Path(r"D:\TAZON_PARA_DOS\podcast\tiktok\trabajos")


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


# ---------- Facebook: se publica con el Chrome del bot del Estudio TikTok (misma sesión y página que los Reels) ----------
ESTUDIO = "http://127.0.0.1:8778"
TIKTOK = pathlib.Path(r"D:\TAZON_PARA_DOS\podcast\tiktok")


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


def nueva_pieza(png_data_url, texto="", titulo="", tipo="mesas", origen="editor de mesas"):
    """Pieza hecha a mano en un editor del kit -> cola como pendiente_aprobacion (igual que el procesador)."""
    m = re.match(r"data:image/png;base64,(.+)$", png_data_url or "", re.S)
    if not m:
        raise ValueError("falta la imagen PNG")
    datos = base64.b64decode(m.group(1))
    if not datos.startswith(b"\x89PNG") or len(datos) > 25_000_000:
        raise ValueError("imagen no válida")
    with _lock_nueva:
        estado = leer(ESTADO, {"siguiente": 0, "ultima": None, "cola": []})
        base = "editor_" + dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        pid, n = base, 1
        while any(c["id"] == pid for c in estado["cola"]) or (OUT / f"{pid}.png").exists():
            n += 1
            pid = f"{base}_{n}"
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / f"{pid}.png").write_bytes(datos)
        (OUT / f"{pid}.txt").write_text(texto or "", encoding="utf-8")
        estado["cola"].append({"id": pid, "fecha": dt.date.today().isoformat(), "tipo": tipo or "mesas",
                               "titulo": (titulo or "Pieza del editor")[:120], "estado": "pendiente_aprobacion",
                               "origen": origen})
        guardar(ESTADO, estado)
    if BDE: BDE.pieza(estado["cola"][-1])
    return pid


# ---------- Mesas (página /mesas): crear y administrar mesas, jugadores y su grupo de WhatsApp ----------
# Campos como en la plataforma web (Firebase «mesas»): titulo, sistema, tipo, narra, fecha, inicio, fin, lugar, cupos, nivel,
# descripcion. Más: color, estado, jugadores [{nombre, telefono, estado, invitado}], grupo {nombre, enlace}, notas.
MESAS = pathlib.Path(r"D:\TAZON_PARA_DOS\publicaciones\mesas\mesas.json")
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
        for ext in (".png", ".txt", ".json"):
            f = OUT / f"{pathlib.Path(pid).name}{ext}"
            if f.exists():
                f.replace(papelera / f.name)
        guardar(ESTADO, estado)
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

    def do_POST(self):
        largo = int(self.headers.get("Content-Length", 0))
        cuerpo = json.loads(self.rfile.read(largo) or b"{}")
        ruta = self.path
        try:
            if ruta == "/api/pieza":
                estado = cuerpo.get("estado")
                if estado is not None and estado not in ESTADOS:
                    return self._json({"error": "estado no válido"}, 400)
                fecha = cuerpo.get("fecha")
                if fecha is not None:
                    dt.date.fromisoformat(fecha)
                ok = cambiar_pieza(cuerpo.get("id", ""), estado=estado, fecha=fecha)
                return self._json({"ok": ok}, 200 if ok else 404)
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
                r = encolar_estudio("facebook_imagen", [pid] + (["--ensayo"] if ensayo else []))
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
        except (ValueError, TypeError) as e:
            self._json({"error": str(e)}, 400)


def main():
    print(f"Publicaciones: http://127.0.0.1:{PUERTO}  (Ctrl+C para detener)")
    ThreadingHTTPServer(("127.0.0.1", PUERTO), Handler).serve_forever()


if __name__ == "__main__":
    main()
