r"""Cola de publicaciones de Tazón para Dos (la usa Publicaciones :8790; patrón NOGURI: cola → trabajador → registro).

Cada elemento de la cola es UNA pieza (salida\rotacion\<id>.png) o UN video del Estudio TikTok, con fecha y hora,
mensaje y redes. Por cada red hay un «envío» (tabla envios, clave única cola_id + red: nunca se publica dos veces).

Cada envío lleva su RUTA (brand/publicaciones.json → redes.<red>.rutas; se elige por pieza en la página):
  api        → la NUBE (Apps Script + Graph/Telegram).
  navegador  → un bot local (Facebook: Estudio TikTok :8778, acción facebook_imagen; WhatsApp grupo: whatsapp_web.py).
  compartir  → no publica nadie: queda «listo para compartir»; pulsas Compartir y luego «Ya lo compartí»
               (canal y estado de WhatsApp no tienen API).
Los nombres de red son los del registro; «whatsapp» aquí = whatsapp_grupo del registro.

Caminos:
  - Facebook (ruta api), Instagram, Telegram → NUBE: el trabajador sube la imagen y agenda el anuncio en el Apps Script
    (acción cola_encolar con la clave CLAVE_COLA). La nube publica a la hora aunque el PC esté apagado, y el trabajador
    lee de vuelta el resultado por red (cola_estado).
  - Facebook (ruta navegador) → con la nube configurada, el anuncio se agenda en la nube con rutas.facebook="navegador"
    y la nube lo DELEGA al PC: el trabajador sondea cola_navegador_pendientes, lo toma (cola_navegador_tomar), lo manda
    al Estudio TikTok (:8778, facebook_imagen --ruta=navegador) y devuelve el resultado (cola_navegador_resultado).
    Sin nube (o en ensayo): a la hora encola facebook_imagen --ruta=navegador directamente en el Estudio.
    Si al bot le falta la sesión de Facebook (sale con 3, falta_sesion) el envío queda fallido, sin reintento solo.
  - Facebook (ruta api) → RESPALDO (si Ajustes lo permite): si la nube dice «fallido» (sin token, error, agotado) o no
    está configurada, encola facebook_imagen en el Estudio TikTok: el bot de navegador publica la pieza.
  - Clips del Estudio (tipo video): Reel de Facebook/Instagram por la nube con video_rel = drive_rel de
    podcast\tiktok\trabajos\<id>\drive_video.json (el Apps Script lo abre con DriveApp). Sin ese archivo, «programado».
  - Piezas de video (pieza con <id>.mp4, material de Drive): el MP4 se copia a la carpeta del podcast en Drive
    (_entrada_material/_publicar/<id>.mp4, vía Drive para escritorio) y la nube lo publica con video_rel. Con
    Ajustes → nube_reels = false quedan «programado» con aviso. facebook_imagen no publica videos.
  - WhatsApp grupo (ruta navegador) → bot local (tools\whatsapp_web.py) a la hora; solo uno a la vez. Solo piezas
    aprobadas por una persona (agendar lo exige salvo en ensayo).
  - Si el PC estaba apagado: al encender publica lo atrasado, salvo lo que pase de «retraso_max_h» (24 h por defecto):
    eso queda «esperando confirmación» hasta que pulses «Publicar ya».
Ensayo (por elemento): nada se publica. Nube → solo cola_probar (comprueba la clave y qué redes tiene configuradas);
Facebook de respaldo y WhatsApp → los ensayos de los bots (llenan todo y NO publican).

Archivos (todo en salida\cola\, que está en .gitignore): cola.db (SQLite), ajustes.json (incluye la clave: no se sube),
mensajes\ (texto de cada envío para los bots), trabajador.log.
Pruebas sin publicar nada (carpetas temporales, nube y bots falsos):  python -I tools\cola_publicaciones.py --prueba
"""
import base64, datetime as dt, hashlib, io, json, os, pathlib, shutil, sqlite3, sys, threading, time, urllib.request, uuid

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import registro_publicaciones as REG  # noqa: E402  (rutas y formatos por red: brand/publicaciones.json)

REDES = ("facebook", "instagram", "telegram", "whatsapp", "whatsapp_canal", "whatsapp_estado")
NUBE = ("facebook", "instagram", "telegram")
DEL_REGISTRO = {"whatsapp_grupo": "whatsapp"}           # nombre en el registro -> nombre en la cola
AL_REGISTRO = {v: k for k, v in DEL_REGISTRO.items()}
FINALES = ("publicado", "ensayo_ok", "cancelado")
AJUSTES_DEF = {"url_nube": "", "clave": "", "respaldo_facebook": True, "retraso_max_h": 24,
               "antelacion_dias": 7, "activo": True, "nube_reels": True}
# Videos de piezas (material de Drive): el MP4 armado se copia aquí, dentro de la carpeta del podcast en Drive, y la
# nube lo abre con video_rel (Codigo.gs: CARPETA_PODCAST_ID). Ruta relativa a esa carpeta.
VIDEO_PUBLICAR_REL = "_entrada_material/_publicar"


def rutas_de(red):
    """(rutas permitidas, ruta por defecto) de una red de la cola, según el registro."""
    try:
        r = REG.red(AL_REGISTRO.get(red, red))
        return list(r.get("rutas") or []), r.get("ruta_por_defecto")
    except KeyError:
        return ["api"], "api"


def rel_video_clip(trabajo, drive_podcast):
    """video_rel de un clip del Estudio: drive_rel de drive_video.json o, si no está (el Estudio solo guarda «mp4»),
    la ruta de ese MP4 relativa a la carpeta del podcast en Drive. "" si el clip no está en Drive."""
    dv = _leer(pathlib.Path(trabajo) / "drive_video.json", {}) or {}
    if dv.get("drive_rel"):
        return dv["drive_rel"]
    try:
        return pathlib.PureWindowsPath(dv["mp4"]).relative_to(pathlib.PureWindowsPath(str(drive_podcast))).as_posix()
    except (KeyError, ValueError, TypeError):
        return ""


def red_cola(nombre):
    return DEL_REGISTRO.get(nombre, nombre)
ESPERA_NUBE_MIN = 60     # si la nube no ha hecho nada 60 min después de la hora, se avisa (y FB puede ir por respaldo)
ESQUEMA = """
CREATE TABLE IF NOT EXISTS publicaciones (
    id TEXT PRIMARY KEY,             -- c20261114-1000-ab12 (también es el id del anuncio en la nube: pc-<id>)
    tipo TEXT NOT NULL,              -- pieza | video
    ref TEXT NOT NULL,               -- id de la pieza (salida\rotacion) o del clip (Estudio TikTok)
    titulo TEXT, mensaje TEXT,
    publicar_en TEXT NOT NULL,       -- 2026-11-14T10:00 (hora de Bogotá = hora del PC)
    opciones TEXT,                   -- JSON: grupos de WhatsApp, modo (video|enlace)
    ensayo INTEGER DEFAULT 0,
    confirmado INTEGER DEFAULT 0,    -- 1 = publicar aunque esté muy atrasado («Publicar ya»)
    cancelado INTEGER DEFAULT 0,
    imagen_hash TEXT DEFAULT '',
    creada TEXT, actualizada TEXT
);
CREATE TABLE IF NOT EXISTS envios (
    cola_id TEXT NOT NULL, red TEXT NOT NULL,
    estado TEXT NOT NULL,            -- programado|en_nube|enviando|publicado|ensayo_ok|fallido|esperando_confirmacion|cancelado
    ruta TEXT DEFAULT '',            -- api | navegador | compartir (la elegida para esta pieza y red)
    via TEXT DEFAULT '',             -- nube | respaldo | navegador (bot de Facebook del Estudio) | bot (WhatsApp) | compartir
    accion TEXT DEFAULT '',          -- pedido pendiente para el trabajador: publicar_ya | reintentar | cancelar
    intentos INTEGER DEFAULT 0, respaldo_usado INTEGER DEFAULT 0,
    ultimo_error TEXT DEFAULT '', detalle TEXT DEFAULT '', ref_externa TEXT DEFAULT '',
    lanzado_en TEXT DEFAULT '', publicado_en TEXT DEFAULT '', actualizado TEXT,
    PRIMARY KEY (cola_id, red)
);
CREATE TABLE IF NOT EXISTS eventos (
    id INTEGER PRIMARY KEY, fecha TEXT, cola_id TEXT, red TEXT, nivel TEXT, texto TEXT
);
CREATE INDEX IF NOT EXISTS ix_ev_cola ON eventos(cola_id);
"""


def _leer(ruta, defecto):
    try:
        return json.loads(pathlib.Path(ruta).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return defecto


def ahora_local():
    return dt.datetime.now().replace(microsecond=0)


def a_fecha(txt):
    """«2026-11-14T10:00» (o con segundos) → datetime local sin zona."""
    t = dt.datetime.fromisoformat(str(txt).strip()[:19])
    return t.replace(tzinfo=None)


def imagen_para_nube(png):
    """JPG (Instagram solo acepta JPG) dentro de la proporción que acepta Instagram (4:5 a 1.91:1), máx. 1440 px."""
    from PIL import Image
    im = Image.open(png)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        fondo = Image.new("RGB", im.size, "white")
        fondo.paste(im, mask=im.split()[-1])
        im = fondo
    im = im.convert("RGB")
    w, h = im.size
    r = w / h
    if r < 0.8 or r > 1.91:                       # relleno blanco hasta la proporción permitida más cercana
        nw, nh = (round(h * 0.8), h) if r < 0.8 else (w, round(w / 1.91))
        lienzo = Image.new("RGB", (nw, nh), "white")
        lienzo.paste(im, ((nw - w) // 2, (nh - h) // 2))
        im = lienzo
    if im.width > 1440:
        im = im.resize((1440, round(im.height * 1440 / im.width)))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=90)
    datos = buf.getvalue()
    return datos, hashlib.sha256(datos).hexdigest()[:24]


class Cola:
    """Toda la lógica. Las dependencias de afuera (nube, bots, reloj) se inyectan: así las pruebas no publican nada."""

    def __init__(self, carpeta=None, rotacion=None, trabajos_tt=None, ahora=ahora_local, nube=None,
                 lanzar_whatsapp=None, whatsapp_ocupado=None, encolar_estudio=None, cambiar_pieza=None, al_cambiar=None, drive_podcast=None):
        self.dir = pathlib.Path(carpeta or ROOT / "salida" / "cola")
        self.rotacion = pathlib.Path(rotacion or ROOT / "salida" / "rotacion")
        self.trabajos_tt = pathlib.Path(trabajos_tt or r"D:\TAZON_PARA_DOS\podcast\tiktok\trabajos")
        self.wa_salida = self.rotacion.parent / "whatsapp"
        raiz_mat = (_leer(ROOT / "tools" / "entrada_material.json", {}) or {}).get("raiz") \
            or r"G:\Mi unidad\Juegos de rol\Tazón para Dos - Podcast\_entrada_material"
        self.drive_podcast = pathlib.Path(drive_podcast or pathlib.Path(raiz_mat).parent)  # carpeta del podcast en Drive
        self.ahora = ahora
        self._nube = nube or self._nube_http
        self._lanzar_wa = lanzar_whatsapp
        self._wa_ocupado = whatsapp_ocupado or (lambda: "")
        self._estudio = encolar_estudio
        self._cambiar_pieza = cambiar_pieza
        self._al_cambiar = al_cambiar           # aviso a Publicaciones: copia el estado por red a la pieza (y a la BD)
        self.procesos = {}                      # cola_id → proceso del bot de WhatsApp lanzado por la cola
        self.lock = threading.RLock()
        self.despertar = threading.Event()
        self.ultimo_tick = ""
        self.ultimo_error_tick = ""
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / "mensajes").mkdir(exist_ok=True)
        with self._bd() as c:
            c.executescript(ESQUEMA)
            if "ruta" not in [r[1] for r in c.execute("PRAGMA table_info(envios)")]:     # cola.db de antes de las rutas
                c.execute("ALTER TABLE envios ADD COLUMN ruta TEXT DEFAULT ''")

    # ------------------------------------------------------------------ almacenamiento
    def _bd(self):
        c = sqlite3.connect(self.dir / "cola.db", timeout=30)
        c.row_factory = sqlite3.Row
        return c

    def ajustes(self):
        return {**AJUSTES_DEF, **_leer(self.dir / "ajustes.json", {})}

    def guardar_ajustes(self, cambios):
        a = self.ajustes()
        for k in AJUSTES_DEF:
            if k in cambios and cambios[k] is not None:
                v = cambios[k]
                if k in ("respaldo_facebook", "activo", "nube_reels"):
                    v = bool(v)
                elif k in ("retraso_max_h", "antelacion_dias"):
                    v = max(0, min(int(v), 24 * 30 if k == "retraso_max_h" else 60))
                else:
                    v = str(v).strip()
                if k == "url_nube" and v and not v.startswith("https://script.google.com/"):
                    raise ValueError("la URL de la nube debe ser la del Apps Script (https://script.google.com/…/exec)")
                if k == "clave" and not v:
                    continue                      # vacío = no cambiar la clave guardada
                a[k] = v
        (self.dir / "ajustes.json").write_text(json.dumps(a, ensure_ascii=False, indent=2), encoding="utf-8")
        return self.ajustes_publicos()

    def ajustes_publicos(self):
        a = self.ajustes()
        return {**{k: v for k, v in a.items() if k != "clave"}, "clave_configurada": len(a.get("clave", "")) >= 20,
                "nube_configurada": self.nube_configurada()}

    def nube_configurada(self):
        a = self.ajustes()
        return bool(a.get("url_nube")) and len(a.get("clave", "")) >= 20

    def evento(self, c, cola_id, red, texto, nivel="info"):
        c.execute("INSERT INTO eventos (fecha, cola_id, red, nivel, texto) VALUES (?,?,?,?,?)",
                  (self.ahora().isoformat(), cola_id, red, nivel, str(texto)[:1000]))
        try:
            with open(self.dir / "trabajador.log", "a", encoding="utf-8") as f:
                f.write(f"{self.ahora():%Y-%m-%d %H:%M:%S} [{nivel}] {cola_id} {red}: {texto}\n")
        except OSError:
            pass

    def _envio(self, c, cola_id, red, **campos):
        campos["actualizado"] = self.ahora().isoformat()
        c.execute(f"UPDATE envios SET {', '.join(k + '=?' for k in campos)} WHERE cola_id=? AND red=?",
                  [*campos.values(), cola_id, red])

    # ------------------------------------------------------------------ elementos
    def _pieza(self, pid):
        est = _leer(self.rotacion / "estado.json", {"cola": []})
        return next((x for x in est.get("cola", []) if x.get("id") == pid), None)

    def agendar(self, d):
        """Crea o edita un elemento. d: tipo, ref, mensaje, publicar_en, redes, rutas {red: ruta}, grupos, modo, ensayo,
        id (editar). Las redes pueden venir con el nombre del registro (whatsapp_grupo)."""
        tipo = d.get("tipo") or "pieza"
        ref = pathlib.Path(str(d.get("ref", ""))).name
        if tipo not in ("pieza", "video"):
            raise ValueError("tipo no válido")
        pedidas = [red_cola(r) for r in (d.get("redes") or [])]
        redes = [r for r in REDES if r in pedidas]
        if not redes:
            raise ValueError("elige al menos una red")
        rutas = {}
        for red in redes:
            permitidas, defecto = rutas_de(red)
            r = (d.get("rutas") or {}).get(red) or (d.get("rutas") or {}).get(AL_REGISTRO.get(red, red)) or defecto
            if r not in permitidas:
                raise ValueError(f"{red}: la ruta «{r}» no está permitida (el registro admite {', '.join(permitidas)})")
            rutas[red] = r
        if tipo == "video" and any(r not in ("whatsapp", "facebook", "instagram") or (r != "whatsapp" and rutas[r] != "api")
                                   for r in redes):
            raise ValueError("los clips de TikTok van a WhatsApp, o a Facebook/Instagram como Reel por la ruta api")
        ensayo = bool(d.get("ensayo"))
        if tipo == "pieza":
            p = self._pieza(ref)
            if not p or not (self.rotacion / f"{ref}.png").exists():
                raise ValueError("no existe esa pieza (o no tiene imagen)")
            if not ensayo and p.get("estado") not in ("aprobada", "listo_automatico", "enviada_whatsapp"):
                raise ValueError("primero aprueba la pieza (o agenda un ensayo)")
            titulo = p.get("titulo") or ref
        else:
            if not (self.trabajos_tt / ref / "video.mp4").exists():
                raise ValueError("ese clip no tiene video")
            titulo = str(d.get("titulo") or ref)
        try:
            cuando = a_fecha(d.get("publicar_en", ""))
        except ValueError:
            raise ValueError("fecha y hora no válidas")
        grupos = [str(g).strip()[:120] for g in (d.get("grupos") or []) if str(g).strip()][:10]
        if "whatsapp" in redes and rutas.get("whatsapp") == "navegador" and not grupos:
            raise ValueError("elige al menos un grupo de WhatsApp")
        opciones = {"grupos": grupos, "modo": "enlace" if d.get("modo") == "enlace" else "video"}
        mensaje = str(d.get("mensaje", "")).strip()[:6000]
        hoy = self.ahora().isoformat()
        with self.lock, self._bd() as c:
            cid = d.get("id")
            if cid:
                fila = c.execute("SELECT * FROM publicaciones WHERE id=?", (cid,)).fetchone()
                if not fila or fila["cancelado"]:
                    raise ValueError("ese elemento ya no está en la cola")
                envs = {e["red"]: e for e in c.execute("SELECT * FROM envios WHERE cola_id=?", (cid,))}
                if any(e["estado"] == "enviando" for e in envs.values()):
                    raise ValueError("se está publicando ahora mismo: espera a que termine para editarlo")
                c.execute("UPDATE publicaciones SET mensaje=?, publicar_en=?, opciones=?, ensayo=?, confirmado=0, "
                          "actualizada=? WHERE id=?", (mensaje, cuando.isoformat(timespec="minutes"),
                                                        json.dumps(opciones, ensure_ascii=False), int(ensayo), hoy, cid))
                for red, e in envs.items():
                    if red not in redes and e["estado"] not in FINALES:
                        nuevo = "cancelando" if e["estado"] == "en_nube" else "cancelado"
                        self._envio(c, cid, red, estado=nuevo, accion="")
                for red in redes:
                    e = envs.get(red)
                    if not e:
                        c.execute("INSERT INTO envios (cola_id, red, estado, ruta, actualizado) VALUES (?,?,?,?,?)",
                                  (cid, red, "programado", rutas[red], hoy))
                    elif e["estado"] not in ("publicado",):
                        # vuelve a programado: la nube recibe los cambios (y conserva lo ya publicado por red)
                        self._envio(c, cid, red, estado="programado", accion="", ultimo_error="", respaldo_usado=0,
                                    ruta=rutas[red])
                self.evento(c, cid, "", f"editado: {cuando:%Y-%m-%d %H:%M} · {', '.join(redes)}" + (" · ensayo" if ensayo else ""))
            else:
                cid = f"c{cuando:%Y%m%d-%H%M}-{uuid.uuid4().hex[:4]}"
                c.execute("INSERT INTO publicaciones (id, tipo, ref, titulo, mensaje, publicar_en, opciones, ensayo, "
                          "creada, actualizada) VALUES (?,?,?,?,?,?,?,?,?,?)",
                          (cid, tipo, ref, titulo[:200], mensaje, cuando.isoformat(timespec="minutes"),
                           json.dumps(opciones, ensure_ascii=False), int(ensayo), hoy, hoy))
                for red in redes:
                    c.execute("INSERT INTO envios (cola_id, red, estado, ruta, actualizado) VALUES (?,?,?,?,?)",
                              (cid, red, "programado", rutas[red], hoy))
                self.evento(c, cid, "", f"agendado {tipo} {ref} para {cuando:%Y-%m-%d %H:%M} · "
                            + ", ".join(f"{r} ({rutas[r]})" for r in redes)
                            + (" · ENSAYO" if ensayo else ""))
        self.despertar.set()
        self._avisar()
        return cid

    def _avisar(self):
        if self._al_cambiar:
            try:
                self._al_cambiar()
            except Exception as e:  # noqa: BLE001 — el aviso nunca frena la cola
                self.ultimo_error_tick = f"al_cambiar: {e}"

    def accion(self, cid, que, red=None):
        """Botones de la página: publicar_ya | reintentar | quitar | compartido (ruta compartir: ya lo compartiste)."""
        with self.lock, self._bd() as c:
            fila = c.execute("SELECT * FROM publicaciones WHERE id=?", (cid,)).fetchone()
            if not fila:
                raise ValueError("no existe ese elemento")
            envs = list(c.execute("SELECT * FROM envios WHERE cola_id=?", (cid,)))
            if que == "quitar":
                if any(e["estado"] == "enviando" for e in envs):
                    raise ValueError("se está publicando ahora mismo: espera a que termine")
                c.execute("UPDATE publicaciones SET cancelado=1, actualizada=? WHERE id=?", (self.ahora().isoformat(), cid))
                for e in envs:
                    if e["estado"] in FINALES:
                        continue
                    self._envio(c, cid, e["red"], estado="cancelando" if e["estado"] == "en_nube" or e["accion"] else "cancelado")
                self.evento(c, cid, "", "quitado de la cola (lo ya publicado no se borra de las redes)")
            elif que == "publicar_ya":
                if fila["cancelado"]:
                    raise ValueError("está quitado de la cola")
                c.execute("UPDATE publicaciones SET publicar_en=?, confirmado=1, actualizada=? WHERE id=?",
                          (self.ahora().isoformat(timespec="minutes"), self.ahora().isoformat(), cid))
                for e in envs:
                    if e["estado"] == "en_nube":
                        self._envio(c, cid, e["red"], accion="publicar_ya")
                    elif e["estado"] == "esperando_confirmacion":
                        self._envio(c, cid, e["red"], estado="programado", ultimo_error="")
                self.evento(c, cid, "", "publicar ya (adelantado por ti)")
            elif que == "compartido":
                hechos = 0
                for e in envs:
                    if (red and e["red"] != red_cola(red)) or e["estado"] != "listo_compartir":
                        continue
                    hechos += 1
                    self._envio(c, cid, e["red"], estado="ensayo_ok" if fila["ensayo"] else "publicado", via="compartir",
                                publicado_en="" if fila["ensayo"] else self.ahora().isoformat(), ultimo_error="")
                    self.evento(c, cid, e["red"], "compartido a mano (lo marcaste tú)")
                if not hechos:
                    raise ValueError("no hay envíos listos para compartir")
            elif que == "reintentar":
                hechos = 0
                for e in envs:
                    if (red and e["red"] != red) or e["estado"] not in ("fallido", "esperando_confirmacion"):
                        continue
                    hechos += 1
                    if e["via"] in ("nube", "respaldo") and e["red"] in NUBE and self.nube_configurada():
                        self._envio(c, cid, e["red"], estado="en_nube", via="nube", accion="reintentar", respaldo_usado=0)
                    else:
                        self._envio(c, cid, e["red"], estado="programado", respaldo_usado=0, accion="")
                if not hechos:
                    raise ValueError("no hay envíos fallidos para reintentar")
                c.execute("UPDATE publicaciones SET confirmado=1, cancelado=0 WHERE id=?", (cid,))
                self.evento(c, cid, red or "", "reintentar (pedido por ti)")
            else:
                raise ValueError("acción no válida")
        self.despertar.set()
        self._avisar()

    def listar(self, limite=200):
        with self._bd() as c:
            filas = list(c.execute("SELECT * FROM publicaciones ORDER BY publicar_en DESC LIMIT ?", (limite,)))
            out = []
            for f in filas:
                envs = [dict(e) for e in c.execute("SELECT * FROM envios WHERE cola_id=? ORDER BY red", (f["id"],))]
                for e in envs:
                    e["detalle"] = _leer_json(e["detalle"])
                evs = [dict(x) for x in c.execute("SELECT fecha, red, nivel, texto FROM eventos WHERE cola_id=? "
                                                  "ORDER BY id DESC LIMIT 12", (f["id"],))]
                item = {**dict(f), "opciones": _leer_json(f["opciones"]) or {}, "envios": envs, "eventos": evs}
                item["estado"] = estado_general(item)
                item["imagen"] = f"/img/{f['ref']}.png" if f["tipo"] == "pieza" else f"/video_mini/{f['ref']}"
                out.append(item)
        return out

    # ------------------------------------------------------------------ nube (Apps Script)
    def _nube_http(self, accion, datos, timeout=330):
        a = self.ajustes()
        if not self.nube_configurada():
            raise RuntimeError("la nube no está configurada (Ajustes de la cola: URL del Apps Script y clave)")
        cuerpo = json.dumps({"accion": accion, "clave": a["clave"], **datos}, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(a["url_nube"], data=cuerpo, method="POST",
                                     headers={"Content-Type": "text/plain;charset=utf-8"})
        with urllib.request.urlopen(req, timeout=timeout) as r:     # Apps Script responde con un 302: urllib lo sigue
            txt = r.read().decode("utf-8", "replace")
        try:
            j = json.loads(txt)
        except ValueError:
            raise RuntimeError("la nube no respondió JSON (¿URL /exec correcta y desplegada para «Cualquier usuario»?): "
                               + txt[:160])
        if not j.get("ok"):
            raise RuntimeError(j.get("error") or "la nube respondió con error")
        return j

    def probar_nube(self, verificar_meta=True):
        return self._nube("cola_probar", {"verificar_meta": verificar_meta}, timeout=60)

    # ------------------------------------------------------------------ trabajador
    def tick(self):
        """Una pasada del trabajador. La llama el hilo cada minuto (o al instante tras una acción)."""
        if not self.ajustes().get("activo", True):
            return
        with self.lock:
            try:
                self._cancelaciones()
                self._acciones_nube()
                self._programados()
                self._leer_nube()
                self._navegador_nube()
                self._seguir_bots()
                self.ultimo_error_tick = ""
                self._avisar()
            except Exception as e:  # noqa: BLE001 — el hilo no debe morir; queda en el registro y en la página
                self.ultimo_error_tick = f"{type(e).__name__}: {e}"
                with self._bd() as c:
                    self.evento(c, "", "", "error del trabajador: " + self.ultimo_error_tick, "error")
            self.ultimo_tick = self.ahora().isoformat()

    def _items(self, c, where, params=()):
        return list(c.execute("SELECT p.*, e.red, e.estado AS e_estado, e.ruta, e.via, e.accion, e.intentos, e.respaldo_usado, "
                              "e.lanzado_en, e.ultimo_error, e.ref_externa, e.actualizado AS e_actualizado FROM envios e "
                              "JOIN publicaciones p ON p.id = e.cola_id WHERE " + where, params))

    def _cancelaciones(self):
        with self._bd() as c:
            for f in self._items(c, "e.estado='cancelando'"):
                try:
                    if self.nube_configurada():
                        # si quedan otras redes en la nube para este elemento, solo se le quita esta red
                        quedan = [r["red"] for r in self._items(c, "e.cola_id=? AND e.red IN ('facebook','instagram','telegram') "
                                                                   "AND e.estado IN ('en_nube','programado')", (f["id"],))]
                        if quedan and not f["cancelado"]:
                            self._subir_a_nube(c, f, quedan)
                        else:
                            self._nube("cola_cancelar", {"id": f["id"]}, timeout=60)
                    self._envio(c, f["id"], f["red"], estado="cancelado", accion="")
                    self.evento(c, f["id"], f["red"], "cancelado también en la nube")
                except Exception as e:  # noqa: BLE001 — se reintenta en la siguiente pasada
                    self._envio(c, f["id"], f["red"], ultimo_error=f"no pude cancelarlo en la nube: {e}"[:400])

    def _acciones_nube(self):
        with self._bd() as c:
            for f in self._items(c, "e.estado='en_nube' AND e.accion IN ('publicar_ya','reintentar')"):
                accion = "cola_publicar_ya" if f["accion"] == "publicar_ya" else "cola_reintentar"
                try:
                    self._envio(c, f["id"], f["red"], accion="")
                    c.commit()
                    datos = {"id": f["id"]} if accion == "cola_publicar_ya" else {"id": f["id"], "red": f["red"]}
                    r = self._nube(accion, datos)
                    self._aplicar_estado_nube(c, f["id"], r.get("estado") or {})
                    # publicar_ya publica TODAS las redes del anuncio de una vez: las demás quedan sin acción
                    if accion == "cola_publicar_ya":
                        c.execute("UPDATE envios SET accion='' WHERE cola_id=? AND accion='publicar_ya'", (f["id"],))
                except Exception as e:  # noqa: BLE001
                    if "no está en la nube" in str(e):
                        self._envio(c, f["id"], f["red"], estado="programado", accion="")
                    else:
                        self._envio(c, f["id"], f["red"], ultimo_error=f"nube: {e}"[:400], accion=f["accion"])
                    self.evento(c, f["id"], f["red"], f"{accion} falló: {e}", "error")

    def _atrasado(self, f, momento):
        """True si pasó la hora hace más de retraso_max_h y no se ha confirmado."""
        horas = (momento - a_fecha(f["publicar_en"])).total_seconds() / 3600
        return horas > float(self.ajustes()["retraso_max_h"]) and not f["confirmado"]

    def _programados(self):
        momento = self.ahora()
        aj = self.ajustes()
        with self._bd() as c:
            filas = self._items(c, "e.estado='programado' AND p.cancelado=0")
            # 1) nube: se agenda con antelación (la nube publica a la hora aunque el PC se apague)
            por_item = {}
            delega = self.nube_configurada()
            for f in filas:
                if f["red"] in NUBE and ((f["ruta"] or "api") == "api" or (self._fb_por_nube(f, delega))):
                    por_item.setdefault(f["id"], []).append(f)
            for cid, fs in por_item.items():
                f = fs[0]
                cuando = a_fecha(f["publicar_en"])
                vencido = cuando <= momento
                if vencido and self._atrasado(f, momento):
                    for x in fs:
                        self._envio(c, cid, x["red"], estado="esperando_confirmacion",
                                    ultimo_error=f"atrasado más de {aj['retraso_max_h']} h (¿PC apagado?): pulsa «Publicar ya» o quítalo")
                    self.evento(c, cid, "", "atrasado: espera tu confirmación", "aviso")
                    continue
                if f["ensayo"]:
                    if vencido:
                        self._ensayo_nube(c, f, [x["red"] for x in fs])
                    continue
                if not self.nube_configurada():
                    if vencido:
                        for x in fs:
                            self._sin_nube(c, x, "la nube no está configurada (Ajustes de la cola)")
                    continue
                if (cuando - momento).total_seconds() > float(aj["antelacion_dias"]) * 86400:
                    continue
                aviso = ""
                if self.es_video(f) and not aj.get("nube_reels"):
                    aviso = "video: espera a que el Apps Script acepte Reels (Ajustes → nube_reels); sigue programado"
                elif self.es_video(f) and not self._video_pieza_rel(f):
                    aviso = (f"video: no pude copiarlo a Drive ({self.drive_podcast}); ¿Drive para escritorio está "
                             "montado? sigue programado")
                elif f["tipo"] == "video" and not self._video_rel(f):
                    aviso = "clip: aún no está en Drive (falta drive_video.json en el trabajo del Estudio); sigue programado"
                if aviso:
                    for x in fs:
                        if x["ultimo_error"] != aviso:
                            self._envio(c, cid, x["red"], ultimo_error=aviso)
                    continue
                try:
                    r = self._subir_a_nube(c, f, [x["red"] for x in fs], publicar_ya=vencido)
                    for x in fs:
                        self._envio(c, cid, x["red"], estado="en_nube", via="nube", ultimo_error="")
                    self.evento(c, cid, ",".join(x["red"] for x in fs),
                                "agendado en la nube" + (" (imagen subida)" if r.get("imagen_subida") else ""))
                    self._aplicar_estado_nube(c, cid, r.get("estado") or {})
                except Exception as e:  # noqa: BLE001 — sin internet o nube caída: se reintenta en la siguiente pasada
                    for x in fs:
                        self._envio(c, cid, x["red"], ultimo_error=f"no pude agendarlo en la nube: {e}"[:400],
                                    intentos=x["intentos"] + 1)
                    self.evento(c, cid, "", f"nube: {e}", "error")
                    if vencido and fs[0]["intentos"] + 1 >= 3:
                        for x in fs:
                            self._sin_nube(c, x, f"la nube no responde: {e}")
            # 2) a la hora: Facebook por navegador (Estudio) y las redes de «compartir» (queda listo para ti)
            for f in filas:
                if a_fecha(f["publicar_en"]) > momento:
                    continue
                ruta = f["ruta"] or rutas_de(f["red"])[1]
                if ruta == "compartir":
                    if f["ensayo"]:
                        self._envio(c, f["id"], f["red"], estado="ensayo_ok", via="compartir", ultimo_error="")
                        self.evento(c, f["id"], f["red"], "ensayo: quedaría listo para compartir (no se publicó)")
                    else:
                        self._envio(c, f["id"], f["red"], estado="listo_compartir", via="compartir", ultimo_error="")
                        self.evento(c, f["id"], f["red"], "listo para compartir: pulsa Compartir y luego «Ya lo compartí»")
                elif f["red"] == "facebook" and ruta == "navegador" and not self._fb_por_nube(f, self.nube_configurada()):
                    if self._atrasado(f, momento):
                        self._envio(c, f["id"], "facebook", estado="esperando_confirmacion",
                                    ultimo_error=f"atrasado más de {aj['retraso_max_h']} h (¿PC apagado?): pulsa «Publicar ya» o quítalo")
                        continue
                    if self.es_video(f):
                        aviso = "video: el bot de navegador (facebook_imagen) solo publica imágenes; usa la ruta api"
                        if f["ultimo_error"] != aviso:
                            self._envio(c, f["id"], "facebook", ultimo_error=aviso)
                        continue
                    self._respaldo_facebook(c, f, "ruta navegador elegida para esta pieza", via="navegador")
            # 3) WhatsApp grupo (ruta navegador): el bot local a la hora, de a uno
            for f in self._items(c, "e.estado='programado' AND p.cancelado=0 AND e.red='whatsapp'"):
                if (f["ruta"] or "navegador") != "navegador" or a_fecha(f["publicar_en"]) > momento:
                    continue
                if self._atrasado(f, momento):
                    self._envio(c, f["id"], "whatsapp", estado="esperando_confirmacion",
                                ultimo_error=f"atrasado más de {aj['retraso_max_h']} h (¿PC apagado?): pulsa «Publicar ya» o quítalo")
                    self.evento(c, f["id"], "whatsapp", "atrasado: espera tu confirmación", "aviso")
                    continue
                ocupado = self._wa_ocupado()
                if ocupado:
                    self._envio(c, f["id"], "whatsapp", ultimo_error=f"esperando a que el bot de WhatsApp termine ({ocupado})")
                    continue
                self._lanzar_whatsapp(c, f)

    def _subir_a_nube(self, c, f, redes, publicar_ya=False):
        rutas = {r["red"]: r["ruta"] or "api" for r in c.execute("SELECT red, ruta FROM envios WHERE cola_id=?", (f["id"],))
                 if r["red"] in redes}
        datos = {"id": f["id"], "titulo": f["titulo"], "texto": f["mensaje"], "redes": list(redes), "rutas": rutas,
                 "publicar_en": f["publicar_en"], "publicar_ya": bool(publicar_ya)}
        if f["tipo"] == "video":
            # clip del Estudio: la nube abre el MP4 en Drive (DriveApp) con video_rel; la miniatura va como imagen
            datos["video_rel"] = self._video_rel(f)
            mini = self.trabajos_tt / f["ref"] / "img" / "01.png"
            if mini.exists():
                jpg, h = imagen_para_nube(mini)
                datos["imagen"] = {"mime": "image/jpeg", "hash": h, "datos": base64.b64encode(jpg).decode()}
            return self._nube("cola_encolar", datos)
        if self.es_video(f):
            # Reel (FB/IG) y video (Telegram): el MP4 ya está en la carpeta del podcast en Drive y la nube lo abre con
            # video_rel (Codigo.gs archivoVideo); la portada va como imagen.
            datos["video_rel"] = self._video_pieza_rel(f)
        jpg, h = imagen_para_nube(self.rotacion / f"{f['ref']}.png")
        datos["imagen"] = {"mime": "image/jpeg", "hash": h}
        if f["imagen_hash"] != h:
            datos["imagen"]["datos"] = base64.b64encode(jpg).decode()
        try:
            r = self._nube("cola_encolar", datos)
        except RuntimeError as e:
            if "Falta la imagen" not in str(e):
                raise
            datos["imagen"]["datos"] = base64.b64encode(jpg).decode()   # la nube no la tenía: se manda completa
            r = self._nube("cola_encolar", datos)
        c.execute("UPDATE publicaciones SET imagen_hash=? WHERE id=?", (h, f["id"]))
        return r

    def _fb_por_nube(self, f, nube_ok):
        """Facebook por navegador va por la nube (que lo delega al PC) si hay nube y no es ensayo."""
        return f["red"] == "facebook" and f["ruta"] == "navegador" and nube_ok and not f["ensayo"]

    def _video_pieza_rel(self, f):
        """Copia <rotacion>/<ref>.mp4 a <Drive del podcast>/_entrada_material/_publicar/ (si cambió) y devuelve su ruta
        relativa para video_rel. "" si Drive no está montado o la copia falla."""
        origen = self.rotacion / f"{f['ref']}.mp4"
        if not origen.exists() or not self.drive_podcast.exists():
            return ""
        rel = f"{VIDEO_PUBLICAR_REL}/{f['ref']}.mp4"
        destino = self.drive_podcast / rel
        try:
            if not destino.exists() or destino.stat().st_size != origen.stat().st_size:
                destino.parent.mkdir(parents=True, exist_ok=True)
                tmp = destino.with_name(destino.name + ".parcial")
                shutil.copyfile(origen, tmp)
                os.replace(tmp, destino)
        except OSError:
            return ""
        return rel

    def _video_rel(self, f):
        return rel_video_clip(self.trabajos_tt / f["ref"], self.drive_podcast)

    def _sin_nube(self, c, f, motivo):
        """La nube no puede: Facebook va por el respaldo (si se permite); lo demás queda fallido con el motivo."""
        if f["red"] == "facebook" and f["ruta"] == "navegador" and f["tipo"] == "pieza":
            self._respaldo_facebook(c, f, motivo + " · va directo al Estudio (ruta navegador)", via="navegador")
        elif f["red"] == "facebook" and self.ajustes()["respaldo_facebook"] and f["tipo"] == "pieza" and not f["respaldo_usado"]:
            self._respaldo_facebook(c, f, motivo)
        else:
            self._envio(c, f["id"], f["red"], estado="fallido", via=f["via"] or "nube", ultimo_error=motivo[:400])
            self.evento(c, f["id"], f["red"], "fallido: " + motivo, "error")

    def _ensayo_nube(self, c, f, redes):
        """Ensayo: no agenda nada en la nube. Comprueba la clave y qué redes tiene configuradas; FB prueba el respaldo."""
        try:
            info = self.probar_nube(verificar_meta=False) if self.nube_configurada() else None
        except Exception as e:  # noqa: BLE001
            info, err = None, str(e)
        else:
            err = "" if info else "la nube no está configurada en Ajustes"
        for red in redes:
            fila = next(x for x in self._items(c, "e.cola_id=? AND e.red=?", (f["id"], red)))
            lista = bool(info and info.get("redes", {}).get(red))
            if lista:
                self._envio(c, f["id"], red, estado="ensayo_ok", via="nube",
                            detalle=json.dumps({"nota": "la nube tiene esta red configurada; no se agendó nada"}),
                            ultimo_error="")
                self.evento(c, f["id"], red, "ensayo: la nube está lista para esta red (no se publicó)")
            else:
                motivo = err or f"la nube no tiene {red} configurado (Propiedades del script)"
                self._sin_nube(c, fila, "ensayo: " + motivo)

    def _aplicar_estado_nube(self, c, cid, est):
        if not est or not est.get("existe", True):
            return
        for red, r in (est.get("redes") or {}).items():
            fila = next(iter(self._items(c, "e.cola_id=? AND e.red=?", (cid, red))), None)
            if not fila or fila["e_estado"] != "en_nube":
                continue
            st = r.get("estado")
            det = json.dumps(r, ensure_ascii=False)[:2000]
            if st == "publicado":
                self._envio(c, cid, red, estado="publicado", via="nube", detalle=det, ultimo_error="",
                            ref_externa=", ".join(r.get("ids") or [])[:400], publicado_en=self.ahora().isoformat())
                self.evento(c, cid, red, "publicado por la nube " + ", ".join(r.get("ids") or []))
            elif st in ("fallido", "parcial"):
                if r.get("desconocido"):
                    self._envio(c, cid, red, estado="fallido", via="nube", detalle=det, ultimo_error=r.get("error", "")[:400])
                    self.evento(c, cid, red, "la nube se cortó publicando: revisa la red antes de reintentar", "error")
                elif st == "parcial":
                    self._envio(c, cid, red, estado="fallido", via="nube", detalle=det,
                                ultimo_error=("salió solo en parte: " + r.get("error", ""))[:400])
                    self.evento(c, cid, red, "publicado en parte: " + r.get("error", ""), "error")
                else:
                    self._envio(c, cid, red, detalle=det, via="nube")
                    self._sin_nube(c, fila, "nube: " + (r.get("error") or "fallido"))
            elif st == "cancelado":
                self._envio(c, cid, red, estado="cancelado", detalle=det)
            else:
                self._envio(c, cid, red, detalle=det, intentos=int(r.get("intentos") or 0),
                            ultimo_error=(r.get("error") or "")[:400])

    def _leer_nube(self):
        momento = self.ahora()
        with self._bd() as c:
            filas = self._items(c, "e.estado='en_nube' AND p.cancelado=0")
            ids = sorted({f["id"] for f in filas if a_fecha(f["publicar_en"]) <= momento})
            if not ids or not self.nube_configurada():
                return
            try:
                r = self._nube("cola_estado", {"ids": ids[:50]}, timeout=120)
            except Exception as e:  # noqa: BLE001
                for f in filas:
                    if f["id"] in ids:
                        self._envio(c, f["id"], f["red"], ultimo_error=f"no pude leer la nube: {e}"[:400])
                return
            for cid, est in (r.get("anuncios") or {}).items():
                if not est.get("existe", True):
                    for f in filas:                     # la nube no lo tiene (¿se borró?): se vuelve a agendar
                        if f["id"] == cid:
                            self._envio(c, cid, f["red"], estado="programado")
                    continue
                self._aplicar_estado_nube(c, cid, est)
            # la nube no ha hecho nada mucho después de la hora: aviso; Facebook puede irse por el respaldo
            for f in self._items(c, "e.estado='en_nube' AND p.cancelado=0"):
                minutos = (momento - a_fecha(f["publicar_en"])).total_seconds() / 60
                if minutos < ESPERA_NUBE_MIN or f["intentos"]:
                    continue
                aviso = (f"la nube no ha publicado {int(minutos)} min después de la hora: ¿está activo el disparador "
                         "«revisar»? (en el Apps Script ejecuta «instalar»)")
                if f["red"] == "facebook" and f["ruta"] == "navegador":
                    aviso = (f"la nube no ha delegado Facebook al PC {int(minutos)} min después de la hora "
                             "(¿cola_navegador_pendientes responde?)")
                    self._envio(c, f["id"], f["red"], ultimo_error=aviso)
                elif f["red"] == "facebook" and self.ajustes()["respaldo_facebook"] and f["tipo"] == "pieza":
                    # se le quita Facebook a la nube ANTES del respaldo: así no puede salir dos veces
                    try:
                        quedan = [x["red"] for x in self._items(c, "e.cola_id=? AND e.estado='en_nube' AND e.red<>'facebook'",
                                                               (f["id"],))]
                        if quedan:
                            self._subir_a_nube(c, f, quedan)
                        else:
                            self._nube("cola_cancelar", {"id": f["id"]}, timeout=60)
                    except Exception as e:  # noqa: BLE001 — sin poder retirarla de la nube, NO hay respaldo
                        self._envio(c, f["id"], "facebook", ultimo_error=aviso + f" · no pude retirarla para el respaldo: {e}"[:400])
                        continue
                    self._respaldo_facebook(c, f, aviso)
                else:
                    self._envio(c, f["id"], f["red"], ultimo_error=aviso)

    def _navegador_nube(self):
        """La nube delega al PC los anuncios con rutas.facebook="navegador": se piden, se toman y van al Estudio."""
        if not self.nube_configurada() or not self._estudio:
            return
        with self._bd() as c:
            if not self._items(c, "e.red='facebook' AND e.ruta='navegador' AND e.estado='en_nube' AND p.cancelado=0"):
                return                                       # nada nuestro esperando: no se molesta a la nube
            try:
                r = self._nube("cola_navegador_pendientes", {}, timeout=60)
            except Exception as e:  # noqa: BLE001
                self.evento(c, "", "facebook", f"cola_navegador_pendientes falló: {e}", "error")
                return
            lista = r.get("pendientes") or r.get("anuncios") or r.get("lista") or []
            for it in lista if isinstance(lista, list) else []:
                aid = str((it or {}).get("anuncioId") or (it or {}).get("id") or "")
                cid = aid[3:] if aid.startswith("pc-") else aid
                f = next(iter(self._items(c, "e.cola_id=? AND e.red='facebook' AND e.ruta='navegador' AND e.estado='en_nube' "
                                             "AND p.cancelado=0", (cid,))), None)
                if not f:
                    continue                                 # no es de esta cola (p. ej. el publicador web) o ya va
                try:
                    self._nube("cola_navegador_tomar", {"anuncioId": aid, "forzar": bool(f["intentos"])}, timeout=60)
                except Exception as e:  # noqa: BLE001
                    self._envio(c, cid, "facebook", ultimo_error=f"no pude tomarlo de la nube: {e}"[:400])
                    continue
                self._envio(c, cid, "facebook", ref_externa=aid, intentos=f["intentos"] + 1)
                self._respaldo_facebook(c, f, "la nube lo delegó al PC (ruta navegador)", via="navegador")

    def _devolver_a_nube(self, c, f, ok, url="", error=""):
        """Resultado de un anuncio delegado (ref_externa = anuncioId) de vuelta a la nube."""
        if not f["ref_externa"] or not self.nube_configurada():
            return
        try:
            self._nube("cola_navegador_resultado", {"anuncioId": f["ref_externa"], "ok": bool(ok), "url": url or "",
                                                    "error": error or ""}, timeout=60)
        except Exception as e:  # noqa: BLE001 — la nube lo marcará «cortado» a los 30 min; queda en el registro
            self.evento(c, f["id"], f["red"], f"no pude devolver el resultado a la nube: {e}", "error")

    # ------------------------------------------------------------------ bots locales
    def es_video(self, f):
        return f["tipo"] == "pieza" and (self.rotacion / f"{f['ref']}.mp4").exists()

    def _respaldo_facebook(self, c, f, motivo, via="respaldo"):
        """Facebook por el bot de navegador del Estudio: como respaldo de la nube o porque la ruta elegida es navegador."""
        if not self._estudio:
            self._envio(c, f["id"], "facebook", estado="fallido", ultimo_error=(motivo + " · sin respaldo disponible")[:400])
            return
        ensayo = bool(f["ensayo"])
        try:
            (self.rotacion / f"{f['ref']}.facebook.txt").write_text(f["mensaje"] or "", encoding="utf-8")
            self._estudio("facebook_imagen", [f["ref"], "--ruta=navegador"] + (["--ensayo"] if ensayo else []))
        except Exception as e:  # noqa: BLE001
            self._envio(c, f["id"], "facebook", estado="fallido", via=via,
                        ultimo_error=f"{motivo} · el Estudio (bot de navegador) no respondió: {e}"[:400],
                        respaldo_usado=int(via == "respaldo"))
            self.evento(c, f["id"], "facebook", f"respaldo falló: {e}", "error")
            return
        lanzado = self.ahora().isoformat(timespec="seconds")
        if self._cambiar_pieza:
            self._cambiar_pieza(f["ref"], facebook={"estado": "en_cola", "fecha": lanzado, "ensayo": ensayo, "origen": "cola"})
        self._envio(c, f["id"], "facebook", estado="enviando", via=via, lanzado_en=lanzado, respaldo_usado=int(via == "respaldo"),
                    ultimo_error=("respaldo: " + motivo)[:400] if via == "respaldo" else "")
        self.evento(c, f["id"], "facebook", f"{via}: en cola en el Estudio (bot de navegador){' · ensayo' if ensayo else ''}"
                    f" · motivo: {motivo}", "aviso" if via == "respaldo" else "info")

    def _lanzar_whatsapp(self, c, f):
        op = _leer_json(f["opciones"]) or {}
        archivo = self.dir / "mensajes" / f"{f['id']}_whatsapp.txt"
        archivo.write_text(f["mensaje"] or "", encoding="utf-8")
        if f["tipo"] == "pieza":
            args = ["--pieza", f["ref"]]
        else:
            args = ["--video", f["ref"]] + (["--solo-enlace"] if op.get("modo") == "enlace" else [])
        args += [x for g in op.get("grupos") or [] for x in ("--chat", g)] + ["--mensaje-archivo", str(archivo)]
        if f["ensayo"]:
            args.append("--ensayo")
        lanzado = self.ahora().isoformat(timespec="seconds")
        # primero queda «enviando» en la base: si algo se cae a mitad, NO se vuelve a lanzar solo
        self._envio(c, f["id"], "whatsapp", estado="enviando", via="bot", lanzado_en=lanzado, ultimo_error="")
        c.commit()
        try:
            self.procesos[f["id"]] = self._lanzar_wa(args, ("cola ensayo " if f["ensayo"] else "cola ") + f["ref"])
        except Exception as e:  # noqa: BLE001 — no arrancó: nada salió, vuelve a programado
            self._envio(c, f["id"], "whatsapp", estado="programado", ultimo_error=f"no arrancó el bot: {e}"[:400])
            self.evento(c, f["id"], "whatsapp", f"no arrancó el bot: {e}", "error")
            return
        self.evento(c, f["id"], "whatsapp", f"bot de WhatsApp lanzado → {', '.join(op.get('grupos') or [])}"
                    + (" · ensayo" if f["ensayo"] else ""))

    def _resultado_bot(self, f):
        """Lee lo que el bot dejó escrito (estado.json de la pieza o videos.json) DESPUÉS de lanzado."""
        if f["red"] == "whatsapp":
            if f["tipo"] == "pieza":
                r = (self._pieza(f["ref"]) or {}).get("whatsapp") or {}
            else:
                r = _leer(self.wa_salida / "videos.json", {}).get(f["ref"]) or {}
        else:
            r = (self._pieza(f["ref"]) or {}).get("facebook") or {}
        if str(r.get("fecha", "")) < (f["lanzado_en"] or "")[:19]:
            return {}
        return r

    def _seguir_bots(self):
        momento = self.ahora()
        with self._bd() as c:
            for f in self._items(c, "e.estado='enviando'"):
                r = self._resultado_bot(f)
                st = r.get("estado")
                proc = self.procesos.get(f["id"]) if f["red"] == "whatsapp" else None
                terminado = proc is not None and proc.poll() is not None
                exito = {"enviada": "publicado", "publicada": "publicado", "ensayo_ok": "ensayo_ok"}.get(st)
                det = json.dumps({k: v for k, v in r.items() if k in ("estado", "chat", "pantallazo", "error", "nota", "pagina",
                                                                      "url", "falta_sesion")},
                                 ensure_ascii=False)[:2000]
                if f["red"] == "facebook" and f["via"] == "navegador" and (exito or st == "error") and not f["ensayo"]:
                    self._devolver_a_nube(c, f, bool(exito), r.get("url", ""), r.get("error", ""))
                if exito:
                    self._envio(c, f["id"], f["red"], estado=exito, detalle=det, ultimo_error=r.get("error", "")[:400] if st else "",
                                publicado_en=momento.isoformat() if exito == "publicado" else "")
                    self.evento(c, f["id"], f["red"], {"publicado": "publicado por el bot", "ensayo_ok": "ensayo OK: no se publicó"}[exito])
                    self.procesos.pop(f["id"], None)
                elif st == "error":
                    error = ("Falta iniciar sesión de Facebook (subir_facebook.bat --login)" if r.get("falta_sesion")
                             else (r.get("error") or "error del bot"))
                    self._envio(c, f["id"], f["red"], estado="fallido", detalle=det, ultimo_error=error[:400])
                    self.evento(c, f["id"], f["red"], "el bot falló: " + str(r.get("error", ""))[:300], "error")
                    self.procesos.pop(f["id"], None)
                elif terminado:
                    # terminó sin dejar resultado (p. ej. WhatsApp sin vincular en un video): fallido, sin reintento solo
                    self._envio(c, f["id"], f["red"], estado="fallido",
                                ultimo_error=f"el bot terminó sin resultado (código {proc.poll()}): mira salida\\whatsapp\\bot.log")
                    self.evento(c, f["id"], f["red"], "el bot terminó sin resultado", "error")
                    self.procesos.pop(f["id"], None)
                else:
                    lanz = a_fecha(f["lanzado_en"]) if f["lanzado_en"] else momento
                    limite = 30 if f["red"] == "whatsapp" else 120      # el Estudio puede tener cola
                    if (momento - lanz).total_seconds() > limite * 60 and (proc is None or terminado):
                        self._envio(c, f["id"], f["red"], estado="fallido",
                                    ultimo_error=f"sin noticias del bot en {limite} min: revisa si salió antes de reintentar")
                        self.evento(c, f["id"], f["red"], "resultado desconocido del bot", "error")

    # ------------------------------------------------------------------ hilo
    def iniciar(self, cada_seg=60):
        def bucle():
            time.sleep(5)
            while True:
                self.tick()
                self.despertar.wait(cada_seg)
                self.despertar.clear()
        threading.Thread(target=bucle, name="cola-publicaciones", daemon=True).start()

    def resumen(self):
        return {"ultimo_tick": self.ultimo_tick, "error": self.ultimo_error_tick, "ajustes": self.ajustes_publicos(),
                "wa_ocupado": self._wa_ocupado()}


def _leer_json(t):
    try:
        return json.loads(t) if t else None
    except ValueError:
        return None


def estado_general(item):
    est = [e["estado"] for e in item["envios"]]
    if not est:
        return "vacio"
    if item.get("cancelado") and all(e in FINALES or e == "fallido" for e in est):
        return "quitado"
    if any(e == "fallido" for e in est):
        return "fallido"
    if any(e == "esperando_confirmacion" for e in est):
        return "esperando_confirmacion"
    if any(e in ("enviando",) for e in est):
        return "publicando"
    if any(e == "listo_compartir" for e in est):
        return "por_compartir"
    if all(e in ("publicado", "cancelado") for e in est) and "publicado" in est:
        return "publicado"
    if all(e in ("ensayo_ok", "cancelado") for e in est):
        return "ensayo_ok"
    return "programado"


# ---------------------------------------------------------------------- prueba (nada sale a ninguna red)
def prueba():
    """Ensayo con carpetas temporales, nube falsa (stubs del Apps Script) y bots falsos: nada sale a ninguna red.
    Comprueba: rutas por red, Facebook navegador delegado por la nube (pendientes → tomar → Estudio → resultado),
    Facebook navegador directo sin nube, compartir, clips con video_rel, piezas de video sin nube_reels y falta_sesion."""
    import tempfile
    from PIL import Image
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="cola_prueba_"))
    rot, tt = tmp / "rotacion", tmp / "tt"
    rot.mkdir()
    (tt / "clip1" / "img").mkdir(parents=True)
    (tt / "clip1" / "video.mp4").write_bytes(b"\0")
    Image.new("RGB", (720, 1280), "#28203B").save(tt / "clip1" / "img" / "01.png")
    (tt / "clip1" / "drive_video.json").write_text(json.dumps({"mp4": "G:/x.mp4", "drive_raiz": "G:/", "drive_rel": "tiktok/clip1.mp4"}),
                                                   encoding="utf-8")
    for pid in ("p1", "p2", "p3"):
        Image.new("RGB", (1080, 1350), "#55C4BF").save(rot / f"{pid}.png")
    (rot / "estado.json").write_text(json.dumps({"cola": [{"id": x, "estado": "aprobada", "titulo": x} for x in ("p1", "p2", "p3")]}),
                                     encoding="utf-8")
    llamadas, nube_anuncios = [], {}
    reloj = [dt.datetime(2026, 12, 1, 9, 0)]
    sin_sesion = {"p3"}

    def nube(accion, datos, timeout=0):
        llamadas.append(("nube", accion, json.loads(json.dumps({k: v for k, v in datos.items() if k != "imagen"}))))
        if accion == "cola_encolar":
            nube_anuncios["pc-" + datos["id"]] = datos
            return {"ok": True, "imagen_subida": True, "estado": {"redes": {r: {"estado": "pendiente"} for r in datos["redes"]}}}
        if accion == "cola_estado":
            return {"ok": True, "anuncios": {i: {"redes": {r: {"estado": "publicado", "ids": [r + "1"]}
                                                           for r in nube_anuncios.get("pc-" + i, {}).get("redes", [])
                                                           if nube_anuncios["pc-" + i]["rutas"].get(r) == "api"}}
                                             for i in datos["ids"]}}
        if accion == "cola_navegador_pendientes":
            return {"ok": True, "pendientes": [{"anuncioId": a} for a, d in nube_anuncios.items()
                                               if d["rutas"].get("facebook") == "navegador" and not d.get("_tomado")]
                    + [{"anuncioId": "web-ajeno"}]}
        if accion == "cola_navegador_tomar":
            nube_anuncios[datos["anuncioId"]]["_tomado"] = True
        return {"ok": True}

    def estudio(accion, args):
        llamadas.append(("estudio", accion, list(args)))
        assert "--ruta=navegador" in args, args
        est = json.loads((rot / "estado.json").read_text(encoding="utf-8"))
        for c in est["cola"]:
            if c["id"] == args[0]:
                c["facebook"] = ({"estado": "error", "falta_sesion": True, "error": "sin sesión"} if c["id"] in sin_sesion else
                                 {"estado": "ensayo_ok" if "--ensayo" in args else "publicada", "url": "https://fb/x"})
                c["facebook"]["fecha"] = (reloj[0] + dt.timedelta(seconds=5)).isoformat()
        (rot / "estado.json").write_text(json.dumps(est), encoding="utf-8")
        return {"ok": True}

    avisos = []
    q = Cola(carpeta=tmp / "cola", rotacion=rot, trabajos_tt=tt, ahora=lambda: reloj[0], nube=nube,
             encolar_estudio=estudio, lanzar_whatsapp=lambda a, q: llamadas.append(("wa", a)), al_cambiar=lambda: avisos.append(1),
             drive_podcast=tmp / "drive_podcast")
    (tmp / "drive_podcast").mkdir()
    q.guardar_ajustes({"url_nube": "https://script.google.com/x/exec", "clave": "k" * 24})
    # 1) con nube: FB navegador delegado + IG api + canal compartir
    cid = q.agendar({"tipo": "pieza", "ref": "p1", "publicar_en": "2026-12-01T10:00", "mensaje": "hola",
                     "redes": ["facebook", "instagram", "whatsapp_canal"], "rutas": {"facebook": "navegador"}})
    try:
        q.agendar({"tipo": "pieza", "ref": "p1", "publicar_en": "2026-12-01T10:00", "redes": ["instagram"],
                   "rutas": {"instagram": "navegador"}})
        raise AssertionError("debió rechazar instagram por navegador")
    except ValueError:
        pass
    # clip del Estudio como Reel por api (video_rel)
    cid_clip = q.agendar({"tipo": "video", "ref": "clip1", "publicar_en": "2026-12-01T10:00", "redes": ["instagram"], "mensaje": "clip"})
    q.tick()                                    # 09:00: todo lo de nube se agenda con antelación
    enc = [x[2] for x in llamadas if x[1] == "cola_encolar"]
    p1 = next(d for d in enc if d["id"] == cid)
    assert p1["rutas"] == {"facebook": "navegador", "instagram": "api"}, p1["rutas"]
    assert next(d for d in enc if d["id"] == cid_clip)["video_rel"] == "tiktok/clip1.mp4"
    reloj[0] = dt.datetime(2026, 12, 1, 10, 1)
    q.tick()                                    # 10:01: IG leído de la nube; FB pendiente → tomar → Estudio; canal listo
    q.tick()                                    # el bot dejó resultado → publicado y resultado devuelto a la nube
    envs = {e["red"]: e for e in next(x for x in q.listar() if x["id"] == cid)["envios"]}
    assert envs["facebook"]["estado"] == "publicado" and envs["facebook"]["via"] == "navegador", envs["facebook"]
    assert envs["instagram"]["estado"] == "publicado", envs["instagram"]
    assert envs["whatsapp_canal"]["estado"] == "listo_compartir", envs["whatsapp_canal"]
    res = [x[2] for x in llamadas if x[1] == "cola_navegador_resultado"]
    assert res and res[0]["anuncioId"] == "pc-" + cid and res[0]["ok"] and res[0]["url"] == "https://fb/x", res
    assert sum(1 for x in llamadas if x[0] == "estudio") == 1, "el Estudio debe llamarse una sola vez"
    q.accion(cid, "compartido", "whatsapp_canal")
    assert next(x for x in q.listar() if x["id"] == cid)["estado"] == "publicado"
    # 2) falta de sesión: fallido con el mensaje, sin reintento solo
    cid3 = q.agendar({"tipo": "pieza", "ref": "p3", "publicar_en": "2026-12-01T10:00", "redes": ["facebook"],
                      "rutas": {"facebook": "navegador"}, "mensaje": "x"})
    for _ in range(3):
        q.tick()
    e3 = next(x for x in q.listar() if x["id"] == cid3)["envios"][0]
    assert e3["estado"] == "fallido" and "subir_facebook.bat --login" in e3["ultimo_error"], e3
    n_estudio = sum(1 for x in llamadas if x[0] == "estudio")
    q.tick()
    assert sum(1 for x in llamadas if x[0] == "estudio") == n_estudio, "no debe reintentar solo"
    # 3) sin nube: FB navegador directo al Estudio, nada a la nube
    q.guardar_ajustes({"url_nube": ""})
    a = q.ajustes(); a["url_nube"] = ""
    (q.dir / "ajustes.json").write_text(json.dumps(a), encoding="utf-8")
    antes = len([x for x in llamadas if x[0] == "nube"])
    cid2 = q.agendar({"tipo": "pieza", "ref": "p2", "publicar_en": "2026-12-01T10:00", "redes": ["facebook"],
                      "rutas": {"facebook": "navegador"}, "mensaje": "y", "ensayo": True})
    q.tick(); q.tick()
    e2 = next(x for x in q.listar() if x["id"] == cid2)["envios"][0]
    assert e2["estado"] == "ensayo_ok", e2
    assert len([x for x in llamadas if x[0] == "nube"]) == antes, "sin nube no se llama a la nube"
    # 4) pieza de video con nube_reels apagado: queda programada con aviso
    q.guardar_ajustes({"url_nube": "https://script.google.com/x/exec", "nube_reels": False})
    (rot / "p2.mp4").write_bytes(b"\0" * 10)
    cid4 = q.agendar({"tipo": "pieza", "ref": "p2", "publicar_en": "2026-12-01T10:00", "redes": ["instagram"], "mensaje": "v"})
    q.tick()
    e4 = next(x for x in q.listar() if x["id"] == cid4)["envios"][0]
    assert e4["estado"] == "programado" and "Reels" in e4["ultimo_error"], e4
    # 5) con nube_reels: el MP4 se copia a la carpeta del podcast en Drive y la nube lo recibe como video_rel
    q.guardar_ajustes({"nube_reels": True})
    q.tick()
    enc = [d for n, a, d in (x for x in llamadas if len(x) == 3) if n == "nube" and a == "cola_encolar" and d.get("id") == cid4]
    assert enc and enc[-1].get("video_rel") == f"{VIDEO_PUBLICAR_REL}/p2.mp4" and "video" not in enc[-1], enc
    assert (tmp / "drive_podcast" / VIDEO_PUBLICAR_REL / "p2.mp4").read_bytes() == b"\0" * 10
    assert avisos, "al_cambiar no se llamó"
    print("PRUEBA OK ·", len(llamadas), "llamadas a stubs (nube/Estudio/WhatsApp) ·", tmp)


if __name__ == "__main__":
    if "--prueba" in sys.argv:
        prueba()
    else:
        print(__doc__)
