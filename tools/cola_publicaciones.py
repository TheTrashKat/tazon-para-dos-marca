r"""Cola de publicaciones de Tazón para Dos (la usa Publicaciones :8790; patrón NOGURI: cola → trabajador → registro).

Cada elemento de la cola es UNA pieza (salida\rotacion\<id>.png) o UN video del Estudio TikTok, con fecha y hora,
mensaje y redes. Por cada red hay un «envío» (tabla envios, clave única cola_id + red: nunca se publica dos veces).

Caminos:
  - Facebook, Instagram, Telegram → NUBE (principal): el trabajador sube la imagen y agenda el anuncio en el Apps Script
    (acción cola_encolar con la clave CLAVE_COLA). La nube publica a la hora aunque el PC esté apagado, y el trabajador
    lee de vuelta el resultado por red (cola_estado).
  - Facebook → RESPALDO (si Ajustes lo permite): si la nube dice «fallido» (sin token, error, agotado) o no está
    configurada, encola facebook_imagen en el Estudio TikTok (:8778): el bot de navegador publica la pieza.
  - WhatsApp → bot local (tools\whatsapp_web.py) a la hora; solo uno a la vez.
  - Si el PC estaba apagado: al encender publica lo atrasado, salvo lo que pase de «retraso_max_h» (24 h por defecto):
    eso queda «esperando confirmación» hasta que pulses «Publicar ya».
Ensayo (por elemento): nada se publica. Nube → solo cola_probar (comprueba la clave y qué redes tiene configuradas);
Facebook de respaldo y WhatsApp → los ensayos de los bots (llenan todo y NO publican).

Archivos (todo en salida\cola\, que está en .gitignore): cola.db (SQLite), ajustes.json (incluye la clave: no se sube),
mensajes\ (texto de cada envío para los bots), trabajador.log.
Pruebas sin publicar nada:  python -I tools\cola_publicaciones.py --prueba
"""
import base64, datetime as dt, hashlib, io, json, pathlib, sqlite3, threading, time, urllib.request, uuid

ROOT = pathlib.Path(__file__).resolve().parent.parent
REDES = ("facebook", "instagram", "telegram", "whatsapp")
NUBE = ("facebook", "instagram", "telegram")
FINALES = ("publicado", "ensayo_ok", "cancelado")
AJUSTES_DEF = {"url_nube": "", "clave": "", "respaldo_facebook": True, "retraso_max_h": 24,
               "antelacion_dias": 7, "activo": True}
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
    via TEXT DEFAULT '',             -- nube | respaldo (bot de Facebook del Estudio) | bot (WhatsApp)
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
                 lanzar_whatsapp=None, whatsapp_ocupado=None, encolar_estudio=None, cambiar_pieza=None):
        self.dir = pathlib.Path(carpeta or ROOT / "salida" / "cola")
        self.rotacion = pathlib.Path(rotacion or ROOT / "salida" / "rotacion")
        self.trabajos_tt = pathlib.Path(trabajos_tt or r"D:\TAZON_PARA_DOS\podcast\tiktok\trabajos")
        self.wa_salida = self.rotacion.parent / "whatsapp"
        self.ahora = ahora
        self._nube = nube or self._nube_http
        self._lanzar_wa = lanzar_whatsapp
        self._wa_ocupado = whatsapp_ocupado or (lambda: "")
        self._estudio = encolar_estudio
        self._cambiar_pieza = cambiar_pieza
        self.procesos = {}                      # cola_id → proceso del bot de WhatsApp lanzado por la cola
        self.lock = threading.RLock()
        self.despertar = threading.Event()
        self.ultimo_tick = ""
        self.ultimo_error_tick = ""
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / "mensajes").mkdir(exist_ok=True)
        with self._bd() as c:
            c.executescript(ESQUEMA)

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
                if k in ("respaldo_facebook", "activo"):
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
        """Crea o edita un elemento. d: tipo, ref, mensaje, publicar_en, redes, grupos, modo, ensayo, id (editar)."""
        tipo = d.get("tipo") or "pieza"
        ref = pathlib.Path(str(d.get("ref", ""))).name
        if tipo not in ("pieza", "video"):
            raise ValueError("tipo no válido")
        redes = [r for r in REDES if r in (d.get("redes") or [])]
        if not redes:
            raise ValueError("elige al menos una red")
        if tipo == "video" and redes != ["whatsapp"]:
            raise ValueError("los videos de TikTok solo se agendan para WhatsApp")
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
        if "whatsapp" in redes and not grupos:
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
                        c.execute("INSERT INTO envios (cola_id, red, estado, actualizado) VALUES (?,?,?,?)",
                                  (cid, red, "programado", hoy))
                    elif e["estado"] not in ("publicado",):
                        # vuelve a programado: la nube recibe los cambios (y conserva lo ya publicado por red)
                        self._envio(c, cid, red, estado="programado", accion="", ultimo_error="", respaldo_usado=0)
                self.evento(c, cid, "", f"editado: {cuando:%Y-%m-%d %H:%M} · {', '.join(redes)}" + (" · ensayo" if ensayo else ""))
            else:
                cid = f"c{cuando:%Y%m%d-%H%M}-{uuid.uuid4().hex[:4]}"
                c.execute("INSERT INTO publicaciones (id, tipo, ref, titulo, mensaje, publicar_en, opciones, ensayo, "
                          "creada, actualizada) VALUES (?,?,?,?,?,?,?,?,?,?)",
                          (cid, tipo, ref, titulo[:200], mensaje, cuando.isoformat(timespec="minutes"),
                           json.dumps(opciones, ensure_ascii=False), int(ensayo), hoy, hoy))
                for red in redes:
                    c.execute("INSERT INTO envios (cola_id, red, estado, actualizado) VALUES (?,?,?,?)",
                              (cid, red, "programado", hoy))
                self.evento(c, cid, "", f"agendado {tipo} {ref} para {cuando:%Y-%m-%d %H:%M} · {', '.join(redes)}"
                            + (" · ENSAYO" if ensayo else ""))
        self.despertar.set()
        return cid

    def accion(self, cid, que, red=None):
        """Botones de la página: publicar_ya | reintentar | quitar."""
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
                self._seguir_bots()
                self.ultimo_error_tick = ""
            except Exception as e:  # noqa: BLE001 — el hilo no debe morir; queda en el registro y en la página
                self.ultimo_error_tick = f"{type(e).__name__}: {e}"
                with self._bd() as c:
                    self.evento(c, "", "", "error del trabajador: " + self.ultimo_error_tick, "error")
            self.ultimo_tick = self.ahora().isoformat()

    def _items(self, c, where, params=()):
        return list(c.execute("SELECT p.*, e.red, e.estado AS e_estado, e.via, e.accion, e.intentos, e.respaldo_usado, "
                              "e.lanzado_en, e.ultimo_error, e.actualizado AS e_actualizado FROM envios e "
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
            for f in filas:
                if f["red"] in NUBE:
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
            # 2) WhatsApp: el bot local a la hora, de a uno
            for f in filas:
                if f["red"] != "whatsapp" or a_fecha(f["publicar_en"]) > momento:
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
        datos = {"id": f["id"], "titulo": f["titulo"], "texto": f["mensaje"], "redes": list(redes),
                 "publicar_en": f["publicar_en"], "publicar_ya": bool(publicar_ya)}
        if f["tipo"] != "pieza":
            raise RuntimeError("solo las piezas con imagen van a la nube")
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

    def _sin_nube(self, c, f, motivo):
        """La nube no puede: Facebook va por el respaldo (si se permite); lo demás queda fallido con el motivo."""
        if f["red"] == "facebook" and self.ajustes()["respaldo_facebook"] and f["tipo"] == "pieza" and not f["respaldo_usado"]:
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
                if f["red"] == "facebook" and self.ajustes()["respaldo_facebook"] and f["tipo"] == "pieza":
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

    # ------------------------------------------------------------------ bots locales
    def _respaldo_facebook(self, c, f, motivo):
        if not self._estudio:
            self._envio(c, f["id"], "facebook", estado="fallido", ultimo_error=(motivo + " · sin respaldo disponible")[:400])
            return
        ensayo = bool(f["ensayo"])
        try:
            (self.rotacion / f"{f['ref']}.facebook.txt").write_text(f["mensaje"] or "", encoding="utf-8")
            self._estudio("facebook_imagen", [f["ref"]] + (["--ensayo"] if ensayo else []))
        except Exception as e:  # noqa: BLE001
            self._envio(c, f["id"], "facebook", estado="fallido", via="respaldo",
                        ultimo_error=f"{motivo} · el respaldo (Estudio) tampoco: {e}"[:400], respaldo_usado=1)
            self.evento(c, f["id"], "facebook", f"respaldo falló: {e}", "error")
            return
        lanzado = self.ahora().isoformat(timespec="seconds")
        if self._cambiar_pieza:
            self._cambiar_pieza(f["ref"], facebook={"estado": "en_cola", "fecha": lanzado, "ensayo": ensayo, "origen": "cola"})
        self._envio(c, f["id"], "facebook", estado="enviando", via="respaldo", lanzado_en=lanzado, respaldo_usado=1,
                    ultimo_error=("respaldo: " + motivo)[:400])
        self.evento(c, f["id"], "facebook", f"respaldo: en cola en el Estudio (bot de navegador){' · ensayo' if ensayo else ''}"
                    f" · motivo: {motivo}", "aviso")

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
                det = json.dumps({k: v for k, v in r.items() if k in ("estado", "chat", "pantallazo", "error", "nota", "pagina")},
                                 ensure_ascii=False)[:2000]
                if exito:
                    self._envio(c, f["id"], f["red"], estado=exito, detalle=det, ultimo_error=r.get("error", "")[:400] if st else "",
                                publicado_en=momento.isoformat() if exito == "publicado" else "")
                    self.evento(c, f["id"], f["red"], {"publicado": "publicado por el bot", "ensayo_ok": "ensayo OK: no se publicó"}[exito])
                    self.procesos.pop(f["id"], None)
                elif st == "error":
                    self._envio(c, f["id"], f["red"], estado="fallido", detalle=det, ultimo_error=(r.get("error") or "error del bot")[:400])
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

    def _nube(self, accion, datos, timeout=330):
        try:
            return self._nube(accion, datos, timeout) if False else self._nube_llamar(accion, datos, timeout)
        except TypeError:
            return self._nube_llamar(accion, datos, timeout)

    def _nube_llamar(self, accion, datos, timeout):
        try:
            return self.__dict__["_nube_fn"](accion, datos, timeout=timeout)
        except KeyError:
            raise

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
    if all(e in ("publicado", "cancelado") for e in est) and "publicado" in est:
        return "publicado"
    if all(e in ("ensayo_ok", "cancelado") for e in est):
        return "ensayo_ok"
    return "programado"
