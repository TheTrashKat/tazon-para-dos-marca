r"""Planificador semanal unificado de Tazón para Dos: una parrilla para TODAS las redes, aprobada por semana completa.

Parrilla: tools/planificador.json (horas de Bogotá; parrilla «intenso» y «minima»; canales, embudo de mesa, hashtags,
textos evergreen). Cada hueco = día + hora + canal + contenido (con respaldo «si_no»).

  proponer  llena cada hueco con la mejor fuente disponible y sin repetir:
            mesas próximas (Firestore `mesas` por la API REST pública + publicaciones/mesas/mesas.json), embudo de cada
            mesa (−7 anuncio, −3 «Quedan N cupos» solo con cupos reales, −1 recordatorio; −5 Reel y +1 crónica solo con
            material aprobado), clips del Estudio TikTok sin usar (podcast/tiktok/trabajos/*/video.mp4), episodios
            recientes (podcast/publicar/inventario.sqlite), material aprobado de Drive (piezas «material» con
            consentimiento confirmado) y evergreen (textos de planificador.json, en la voz de marca; Ollama los reescribe
            si responde a tiempo). Renderiza con render_editor.py la plantilla que dice brand/publicaciones.json para el
            formato del canal y deja cada pieza PENDIENTE en Publicaciones (salida/rotacion) con plan_semana y slot.
            Lo que no se sabe queda como [PENDIENTE: …] y bloquea la aprobación de ESE hueco (no se inventan fechas,
            precios ni nombres).
  aprobar   «Aprobar semana»: aprueba las piezas listas y las agenda en la cola (tools/cola_publicaciones.py) con su
            publicar_en y rutas; los Reels (clips) van por la cola con video_rel; los TikTok al calendario del Estudio
            (:8778, POST /api/calendario/agregar, redes ["tiktok"]) sin tocar lo ya programado. «Ensayo»: todo en ensayo
            (nada se publica y el Estudio no se toca).
  vista     estado por hueco y red (programado / publicado / fallido) leyendo la cola, las piezas y el calendario del
            Estudio; totales por red, por tipo, mezcla frente al objetivo y alertas de huecos y reservas.

Página: http://127.0.0.1:8790/planificador (la sirve tools/publicaciones_admin.py; propone sola cada domingo 18:00
la semana siguiente si auto.activo). Registro: salida/planificador/registro.log · planes: salida/planificador/planes/.

CLI:  python -I tools/planificador.py proponer --semana 2026-W49 [--parrilla minima] [--sin-ia] [--salida <rotacion>]
      python -I tools/planificador.py vista --semana 2026-W49
      python -I tools/planificador.py aprobar --semana 2026-W49 [--ensayo]      (pide al servidor :8790, que tiene la cola)
      python -I tools/planificador.py --prueba                                   (todo simulado; nada sale a ninguna red)
"""
import datetime as dt, json, pathlib, re, sqlite3, subprocess, sys, threading, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO = ROOT.parent
sys.path.insert(0, str(ROOT / "tools"))
import registro_publicaciones as REG  # noqa: E402

CFG_RUTA = ROOT / "tools" / "planificador.json"
PAGINA = ROOT / "tools" / "planificador.html"
TIKTOK = REPO / "podcast" / "tiktok"
DIAS = ["lun", "mar", "mie", "jue", "vie", "sab", "dom"]
DIAS_ES = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES_ES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
            "noviembre", "diciembre"]
MESES_AB = ["ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"]
ZONA = dt.timezone(dt.timedelta(hours=-5), "America/Bogota")
CANALES_FEED = ("feed", "reel", "difusion", "grupo_wa", "fb_compartir")     # lo que no sale el sábado
SECCIONES = {"entremes": ("Entremeses", "Entremés"), "mesa_principal": ("Mesa Principal",), "postre": ("Dessert", "Postre")}
ETIQUETA_SECCION = {"Entremeses": "Entremés", "Mesa Principal": "Mesa Principal", "Dessert": "Postre", "Postre": "Postre"}
CATEGORIA = {"agenda": "convocatoria", "sabado": "convocatoria", "recordatorio": "convocatoria", "fb_evento": "convocatoria",
             "fb_grupos": "convocatoria", "hoy_juegos": "convocatoria", "cuenta_regresiva": "convocatoria",
             "mesa_nueva": "convocatoria", "mesa_anuncio": "convocatoria", "mesa_cupos": "convocatoria", "cupos": "convocatoria",
             "mesa_recordatorio": "convocatoria", "inscripcion": "convocatoria", "convocatoria": "convocatoria",
             "ludoteca": "convocatoria", "clip": "clips", "mejor_clip": "clips", "evergreen_video": "clips",
             "reel_prueba": "clips", "cronica": "comunidad", "mesa_cronica": "comunidad", "gracias": "comunidad",
             "cita": "comunidad", "carrusel_evergreen": "educativo", "evergreen": "educativo", "detras": "detras",
             "quien_dirige": "detras", "mesa_reel_gm": "detras", "episodio": "detras", "encuesta": "interaccion",
             "pregunta": "interaccion"}
PUB = None                     # módulo publicaciones_admin que corre (enlazar) o importado (CLI)
_lock = threading.RLock()


# ====================================================================== dependencias (las pruebas las reemplazan)
def _ahora():
    return dt.datetime.now(ZONA).replace(tzinfo=None, second=0, microsecond=0)


DEP = {"ahora": _ahora, "trabajos": TIKTOK / "trabajos", "calendario": TIKTOK / "config" / "calendario.json",
       "publicar": REPO / "podcast" / "publicar", "mesas_local": REPO / "publicaciones" / "mesas" / "mesas.json",
       "firestore": None, "episodios": None, "render": None, "ia": None, "estudio_post": None, "estudio_vivo": None}


def cfg():
    return json.loads(CFG_RUTA.read_text(encoding="utf-8"))


def enlazar(modulo):
    """publicaciones_admin le pasa su propio módulo (corre como __main__: importarlo daría otra copia sin la cola)."""
    global PUB
    PUB = modulo


def _pub():
    global PUB
    if PUB is None:
        import publicaciones_admin as m
        PUB = m
    return PUB


def carpeta():
    d = _pub().OUT.parent / "planificador"
    (d / "planes").mkdir(parents=True, exist_ok=True)
    return d


def leer(ruta, defecto):
    try:
        return json.loads(pathlib.Path(ruta).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return defecto


def guardar(ruta, obj):
    pathlib.Path(ruta).parent.mkdir(parents=True, exist_ok=True)
    tmp = pathlib.Path(str(ruta) + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(ruta)


def registrar(texto):
    with open(carpeta() / "registro.log", "a", encoding="utf-8") as f:
        f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S}  {texto}\n")


# ====================================================================== semanas y fechas
def semana_de(fecha):
    y, w, _ = fecha.isocalendar()
    return f"{y}-W{w:02d}"


def dias_semana(semana):
    m = re.match(r"^(\d{4})-W(\d{1,2})$", str(semana or ""))
    if not m:
        raise ValueError("semana no válida (usa AAAA-Wnn, p. ej. 2026-W49)")
    lunes = dt.date.fromisocalendar(int(m.group(1)), int(m.group(2)), 1)
    return [lunes + dt.timedelta(days=i) for i in range(7)]


def semana_siguiente(ahora=None):
    return semana_de((ahora or DEP["ahora"]()).date() + dt.timedelta(days=7))


def fecha_larga(d):
    return f"{DIAS_ES[d.weekday()].capitalize()} {d.day} de {MESES_ES[d.month - 1]}"


def ruta_plan(semana):
    return carpeta() / "planes" / f"{semana}.json"


def leer_plan(semana):
    return leer(ruta_plan(semana), None)


def hm(t):
    h, m = str(t).split(":")[:2]
    return int(h), int(m)


# ====================================================================== fuentes
def _firestore_http():
    c = cfg()["fuentes"]
    cuerpo = {"structuredQuery": {"from": [{"collectionId": "mesas"}], "orderBy": [{"field": {"fieldPath": "fecha"}}],
                                  "limit": 200}}
    req = urllib.request.Request(f"{c['firestore']}:runQuery?key={c['firestore_key']}", data=json.dumps(cuerpo).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        filas = json.loads(r.read())
    out = []
    for x in filas:
        doc = x.get("document")
        if not doc:
            continue
        f = {k: next(iter(v.values()), None) if isinstance(v, dict) else v for k, v in doc.get("fields", {}).items()}
        f["id"] = doc["name"].rsplit("/", 1)[-1]
        out.append(f)
    return out


def _entero(v):
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return None


def mesas(desde, hasta, avisos):
    """Mesas reales entre desde y hasta (datetime de Bogotá). Firestore + mesas.json local. Nada inventado."""
    out = []
    try:
        filas = (DEP["firestore"] or _firestore_http)()
    except Exception as e:  # noqa: BLE001
        filas = []
        avisos.append(f"Firestore (mesas) no respondió: {type(e).__name__}: {e}"[:200])
    for f in filas:
        if str(f.get("estado") or "").lower() in ("cancelada", "borrador", "cerrada", "rechazada", "finalizada"):
            continue
        if str(f.get("titulo") or "").upper().startswith("PRUEBA"):
            continue
        try:
            t = dt.datetime.fromisoformat(str(f.get("fecha")).replace("Z", "+00:00")).astimezone(ZONA).replace(tzinfo=None)
        except ValueError:
            continue
        cupos, insc = _entero(f.get("cupos")), _entero(f.get("inscritos"))
        out.append({"ref": "fs:" + f["id"], "titulo": str(f.get("titulo") or "").strip(), "sistema": f.get("sistema") or "",
                    "tipo": f.get("tipo") or "", "narra": f.get("gmNombre") or "", "fecha": t, "hora": t.strftime("%H:%M"),
                    "lugar": str(f.get("lugar") or "").strip(), "modalidad": f.get("modalidad") or "",
                    "cupos": cupos, "libres": (cupos - insc) if cupos is not None and insc is not None else None,
                    "nivel": " · ".join(f.get("etiquetas") or []) if isinstance(f.get("etiquetas"), list) else "",
                    "descripcion": f.get("descripcion") or "", "lema": f.get("lema") or "", "origen": "Firestore"})
    for m in (leer(DEP["mesas_local"], {}) or {}).get("mesas", []):
        if str(m.get("estado") or "").lower() in ("cancelada", "borrada", "cerrada", "terminada"):
            continue
        try:
            t = dt.datetime.fromisoformat(f"{m.get('fecha')}T{m.get('inicio') or '00:00'}")
        except ValueError:
            continue
        cupos = _entero(m.get("cupos"))
        ocupados = sum(1 for j in m.get("jugadores") or [] if j.get("estado") in ("inscrito", "confirmado", "en_grupo"))
        out.append({"ref": "local:" + str(m.get("id")), "titulo": str(m.get("titulo") or "").strip(),
                    "sistema": m.get("sistema") or "", "tipo": m.get("tipo") or "", "narra": m.get("narra") or "",
                    "fecha": t, "hora": m.get("inicio") or "", "lugar": str(m.get("lugar") or "").strip(),
                    "cupos": cupos, "libres": (cupos - ocupados) if cupos is not None else None, "nivel": m.get("nivel") or "",
                    "descripcion": m.get("descripcion") or "", "lema": "", "origen": "mesas.json"})
    return sorted([m for m in out if desde <= m["fecha"] <= hasta and m["titulo"]], key=lambda m: m["fecha"])


def calendario_estudio():
    cal = leer(DEP["calendario"], {}) or {}
    return cal.get("items", []) if isinstance(cal, dict) else cal


def estado_tiktok(clip):
    s = leer(DEP["trabajos"] / clip / "subida.json", {}) or {}
    tk = s.get("tiktok") if isinstance(s.get("tiktok"), dict) else {k: v for k, v in s.items() if k != "facebook"}
    return {"estado": tk.get("estado") or ("publicado" if tk.get("url") else ""), "url": tk.get("url") or "",
            "fecha_programada": tk.get("fecha_programada") or ""}


def clips():
    """Clips del Estudio con video.mp4: sección del menú (ficha del episodio), duración, puntaje, Drive y uso."""
    d0 = DEP["trabajos"]
    if not d0.is_dir():
        return []
    cal = {x.get("id"): x for x in calendario_estudio() if isinstance(x, dict)}
    out = []
    for d in sorted(d0.iterdir()):
        if d.name.startswith("_") or not (d / "video.mp4").exists():
            continue
        m = leer(d / "momento.json", {}) or {}
        if m.get("descartado"):
            continue
        ficha = leer(DEP["publicar"] / str(m.get("sesion")) / str(m.get("episodio")) / "ficha.json", {}) or {}
        tk = estado_tiktok(d.name)
        en_cal = cal.get(d.name)
        sp = m.get("spotify") if isinstance(m.get("spotify"), dict) else {}
        out.append({"id": d.name, "titulo": m.get("titulo_tiktok") or m.get("titulo") or d.name, "serie": m.get("serie") or "",
                    "descripcion": re.sub(r"\s*Escúchalo completo:.*$", "", str(m.get("descripcion") or ""), flags=re.S).strip(),
                    "seccion": ficha.get("seccion") or "", "duracion": float(m.get("duracion") or 0),
                    "puntaje": float(m.get("puntaje_total") or 0), "revisado": bool(m.get("revisado")),
                    "drive": bool(_rel_video(d)),
                    "spotify": sp.get("url") or "", "mini": (d / "img" / "01.png").exists(),
                    "en_calendario": (en_cal or {}).get("fecha") or "", "cal_redes": (en_cal or {}).get("redes") or [],
                    "tiktok_usado": bool(en_cal) or tk["estado"] not in ("", "pendiente") or bool(tk["url"])})
    return out


def _rel_video(trabajo):
    """video_rel del clip (como lo calcula la cola): sin él el Reel no puede salir por la nube."""
    import cola_publicaciones as CP
    P = _pub()
    if getattr(P, "COLA", None):
        drive = P.COLA.drive_podcast
    else:
        raiz = (leer(ROOT / "tools" / "entrada_material.json", {}) or {}).get("raiz") \
            or r"G:\Mi unidad\Juegos de rol\Tazón para Dos - Podcast\_entrada_material"
        drive = pathlib.Path(raiz).parent
    return CP.rel_video_clip(trabajo, drive)


def _episodios_bd(dias):
    bd = DEP["publicar"] / "inventario.sqlite"
    if not bd.exists():
        return []
    cat = {(e.get("sesion"), str(e.get("numero"))): e.get("id") for e in
           (leer(DEP["publicar"] / "spotify_catalogo.json", {}) or {}).get("episodios", []) if e.get("sesion")}
    limite = (DEP["ahora"]() - dt.timedelta(days=dias)).strftime("%Y-%m-%d")
    c = sqlite3.connect(f"file:{bd}?mode=ro", uri=True, timeout=5)
    try:
        filas = c.execute("SELECT sesion, numero, titulo, serie, subido_fecha FROM episodios WHERE spotify_estado='publicado' "
                          "AND subido_fecha >= ? ORDER BY subido_fecha DESC, numero", (limite,)).fetchall()
    finally:
        c.close()
    out = []
    for ses, num, tit, serie, fecha in filas:
        ficha = leer(DEP["publicar"] / ses / str(num) / "ficha.json", {}) or {}
        desc = str(ficha.get("descripcion") or "")
        parrafos = [p.strip() for p in desc.split("\n\n") if p.strip() and not p.startswith("Grabado")]
        sid = cat.get((ses, str(num)))
        out.append({"ref": f"ep:{ses}:{num}", "titulo": tit, "serie": serie or "", "numero": str(num).lstrip("0"),
                    "seccion": ficha.get("seccion") or "", "resumen": parrafos[0] if parrafos else "",
                    "url": f"https://open.spotify.com/episode/{sid}" if sid else "", "fecha": fecha})
    return out


def episodios(avisos):
    try:
        return (DEP["episodios"] or _episodios_bd)(cfg()["fuentes"].get("episodios_recientes_dias", 21))
    except Exception as e:  # noqa: BLE001
        avisos.append(f"inventario de episodios no se pudo leer: {e}"[:200])
        return []


def material_aprobado():
    """Piezas de material de Drive con consentimiento confirmado, aún sin semana ni publicación."""
    out = []
    for c in leer(_pub().ESTADO, {"cola": []}).get("cola", []):
        if (c.get("tipo_registro") == "material" or c.get("tipo") == "material") and c.get("consentimiento_ok") \
                and not c.get("plan_semana") and c.get("estado") == "pendiente_aprobacion":
            out.append({"id": c["id"], "titulo": c.get("titulo") or c["id"], "video": (_pub().OUT / f"{c['id']}.mp4").exists(),
                        "mesa": c.get("mesa") or ""})
    return out


# ====================================================================== textos, hashtags y enlaces
def hashtags(us):
    h = cfg()["hashtags"]
    i = us.setdefault("hashtags_i", 0)
    us["hashtags_i"] = i + 1
    loc, nic = h["locales"], h["nicho"]
    sel = [loc[(2 * i) % len(loc)], loc[(2 * i + 1) % len(loc)], nic[(2 * i) % len(nic)], nic[(2 * i + 1) % len(nic)],
           h["serie"][i % len(h["serie"])]]
    return " ".join(list(dict.fromkeys(sel))[:h.get("max", 5)])


def enlace(red):
    c = cfg()
    return f"{c['web']}?src={c['src_por_red'].get(red, 'web')}"


def textos_por_red(texto, redes):
    return {r: texto.replace("{WEB}", enlace(r)) for r in redes if r != "tiktok"}


def corto(texto, n):
    """Recorta para la imagen sin dejar frases a medias: hasta el último punto que quepa, si no la última palabra + «…»."""
    t = re.sub(r"\s+", " ", str(texto or "")).strip()
    if len(t) <= n:
        return t
    cab = t[:n]
    fin = max(cab.rfind(". "), cab.rfind("? "))
    if fin >= n * 0.45:
        return cab[:fin + 1]
    return cab.rsplit(" ", 1)[0].rstrip(",;:") + "…"


def rueda(us, clave, lista):
    i = us.setdefault(clave, 0)
    us[clave] = i + 1
    return lista[i % len(lista)]


def lugar_marca():
    loc = json.loads((ROOT / "brand" / "brand.json").read_text(encoding="utf-8"))["identity"]["location"]
    return loc


def horario_sabado():
    s = lugar_marca().get("schedule") or {}
    if s.get("open") == "11:00" and s.get("close") == "21:00":
        return "11:00 a. m. – 9:00 p. m."
    return f"{s.get('open', '[PENDIENTE: hora]')} – {s.get('close', '')}".strip(" –")


def direccion():
    loc = lugar_marca()
    return f"{loc['venue']} · {loc['address']}, {loc['locality']}"


# ====================================================================== generadores de contenido
def _sabado(ctx):
    return next(d for d in ctx["dias"] if d.weekday() == 5)


def prop(tipo, tipo_registro, titulo, texto, job=None, **kw):
    return {"tipo": tipo, "tipo_registro": tipo_registro, "titulo": titulo, "texto": texto, "job": job,
            "fuente": kw.pop("fuente", "evergreen"), "ref": kw.pop("ref", tipo), "pendientes": kw.pop("pendientes", []),
            "avisos": kw.pop("avisos", []), **kw}


def pie_texto(cuerpo, us, con_web=True):
    partes = [cuerpo.strip()]
    if con_web:
        partes.append("Más en {WEB}")
    partes.append(hashtags(us))
    return "\n\n".join(partes)


def g_evento(slot, ctx, tipo, linea1, linea2, cuerpo, frase=None):
    sab = _sabado(ctx)
    v = {"receta": "mesa" if tipo != "hoy_juegos" else "general", "etiqueta": "AGENDA SEMANAL", "linea1": linea1,
         "linea2": linea2, "dia": fecha_larga(sab), "horario": horario_sabado(), "lugar": direccion()}
    if frase:
        v["frase"] = frase
    txt = (f"{cuerpo}\n\n📅 {fecha_larga(sab)} · {horario_sabado()}\n📍 {direccion()}")
    return prop(tipo, "evento", f"{linea1.capitalize()} {linea2.lower()}", pie_texto(txt, ctx["us"]),
                {"template": "evento", "values": v}, fuente="brand.json", ref=f"evento:{sab}:{tipo}:{slot['canal']}")


def _job_mesa(m, sello="", con_cupos=True):
    pend = []
    lugar = m["lugar"] or ""
    if not lugar:
        if m.get("modalidad") == "virtual":
            lugar = "Virtual"
        else:
            lugar, pend = "[PENDIENTE: lugar]", ["lugar de la mesa"]
    hora = m["hora"] or "[PENDIENTE: hora]"
    if not m["hora"]:
        pend.append("hora de la mesa")
    v = {"juego": (m["sistema"] or "JUEGO DE ROL").upper(), "titulo": m["titulo"].upper().rstrip(".") + ".",
         "lema": m.get("lema", "")[:80], "dia": str(m["fecha"].day), "mes": MESES_AB[m["fecha"].month - 1],
         "fecha": fecha_larga(m["fecha"].date()), "hora": hora, "lugar": lugar if lugar in ("Virtual",) else "Tazón para Dos",
         "direccion": lugar, "nivel": (m["nivel"] or "").upper()[:28], "narra": f"NARRA {m['narra'].upper()}" if m["narra"] else "",
         "cupos": (f"{m['libres']} CUPOS LIBRES" if m.get("libres") is not None else f"{m['cupos']} CUPOS")
         if con_cupos and m.get("cupos") else "", "sello": sello, "tipo": "rol"}
    return v, pend


def g_mesa(slot, ctx, m, tipo, sello=""):
    v, pend = _job_mesa(m, sello)
    cuerpo = [f"🎲 {m['titulo']}" + (f" · {m['sistema']}" if m["sistema"] else ""), "",
              (m["descripcion"] or "").strip()[:500], "",
              f"📅 {fecha_larga(m['fecha'].date())} · {v['hora']}", f"📍 {v['direccion']}"]
    if m.get("narra"):
        cuerpo.append(f"Narra: {m['narra']}")
    if m.get("libres") is not None and tipo in ("mesa_cupos", "cupos"):
        cuerpo.append(f"Quedan {m['libres']} cupos.")
    cuerpo.append("Inscríbete en {WEB}")
    txt = "\n".join(x for x in cuerpo if x is not None)
    txt = re.sub(r"\n{3,}", "\n\n", txt) + "\n\n" + hashtags(ctx["us"])
    return prop(tipo, "mesa", m["titulo"], txt, {"template": "mesa", "values": v}, fuente=m["origen"], ref=m["ref"],
                pendientes=pend, mesa=m["ref"])


def _mesas_semana(slot, ctx):
    ini = slot["_dt"]
    fin = dt.datetime.combine(ctx["dias"][-1], dt.time(23, 59))
    return [m for m in ctx["mesas"] if ini < m["fecha"] <= fin]


def c_agenda(slot, ctx):
    ms = _mesas_semana(slot, ctx)
    if len(ms) == 1:
        p = g_mesa(slot, ctx, ms[0], "agenda")
        p["ref"] = f"agenda:{ms[0]['ref']}:{slot['canal']}"
        return p
    if len(ms) >= 2:
        sab = _sabado(ctx)
        v = {"fondo": "marco", "invita": "Tazón para Dos te invita", "titulo": "Esta semana",
             "subtitulo": "Mesas de rol", "info": f"{fecha_larga(sab)} · {horario_sabado()}", "lugar": direccion(),
             "contacto": leer(ROOT / "tools" / "rotacion_config.json", {}).get("contacto", "")}
        pend = []
        for i, m in enumerate(ms[:3], 1):
            vm, pm = _job_mesa(m)
            pend += pm
            v.update({f"n{i}": m["sistema"] or m["titulo"], f"t{i}": m["titulo"], f"i{i}": vm["hora"],
                      f"h{i}": fecha_larga(m["fecha"].date()), f"b{i}": str(m["libres"] if m.get("libres") is not None else (m.get("cupos") or "")),
                      f"d{i}": (m["descripcion"] or "")[:140], f"p{i}": (m["nivel"] or "")[:24],
                      f"m{i}": m["narra"] or "", f"c{i}": ["#55C4BF", "#EA6077", "#F8CB67"][i - 1], f"url{i}": ""})
        lineas = ["🎲 Mesas de esta semana", ""] + [f"• {m['titulo']} ({m['sistema'] or 'rol'}) · {fecha_larga(m['fecha'].date())} {m['hora']}"
                                                   for m in ms] + ["", f"Y el {fecha_larga(sab).lower()} la mesa está abierta: {horario_sabado()}.",
                                                                   f"📍 {direccion()}", "Inscríbete en {WEB}"]
        return prop("agenda", "mesas_semana", "Mesas de la semana", "\n".join(lineas) + "\n\n" + hashtags(ctx["us"]),
                    {"template": "mesas_semana", "values": v}, fuente="mesas", ref=f"agenda:{ctx['semana']}:{slot['canal']}",
                    pendientes=pend)
    return g_evento(slot, ctx, "agenda", "ESTA SEMANA", "JUGAMOS.",
                    "Esta semana la mesa se abre el sábado: rol, juegos de mesa y podcast. Ven con tu gente.")


def c_sabado(slot, ctx):
    return g_evento(slot, ctx, "sabado", "ESTE SÁBADO", "JUGAMOS.",
                    "Este sábado la mesa está abierta. Juegos de mesa, rol y gente bonita. Ven a jugar.")


def c_recordatorio(slot, ctx):
    t = cfg()["textos"]["recordatorio"]
    if slot["_dt"].date() >= _sabado(ctx):
        return None
    falta = (_sabado(ctx) - slot["_dt"].date()).days
    l1 = t["linea1"] if falta == 1 else "ESTE SÁBADO"
    return g_evento(slot, ctx, "recordatorio", l1, t["linea2"], t["texto"] if falta == 1 else "Este sábado la mesa está abierta.",
                    frase=t["frase"])


def c_fb_evento(slot, ctx):
    p = c_sabado(slot, ctx)
    p["tipo"] = "fb_evento"
    p["avisos"].append("Facebook a mano: crea/actualiza el EVENTO del sábado y comparte esta pieza en grupos")
    return p


def c_fb_grupos(slot, ctx):
    p = c_mesa_nueva(slot, ctx) or c_sabado(slot, ctx)
    p["tipo"] = "fb_grupos"
    p["ref"] = "fb_grupos:" + p["ref"]
    p["avisos"].append("Facebook grupos: se comparte a mano (sin bot)")
    return p


def c_hoy_juegos(slot, ctx):
    if slot["_dt"].date() != _sabado(ctx):
        return None
    t = cfg()["textos"]["hoy_juegos"]
    p = g_evento(slot, ctx, "hoy_juegos", t["linea1"], t["linea2"], t["texto"])
    p["job"]["values"]["dia"] = "Hoy, " + fecha_larga(_sabado(ctx)).lower()
    return p


def c_cuenta_regresiva(slot, ctx):
    n = (_sabado(ctx) - slot["_dt"].date()).days
    if n <= 0:
        return None
    return g_evento(slot, ctx, "cuenta_regresiva", "FALTA 1 DÍA" if n == 1 else f"FALTAN {n} DÍAS", "PARA JUGAR.",
                    "Cuenta regresiva para el sábado. ¿Ya sabes qué vas a jugar?")


def _antes(ctx, clave, ref):
    """¿Se usó en OTRA semana? (re-proponer la misma semana no cuenta)."""
    v = ctx["us"].get(clave, {}).get(ref)
    return bool(v) and v != ctx["semana"]


def _mesa_por_anunciar(slot, ctx, dias_max=10):
    for m in ctx["mesas"]:
        if m["ref"] in ctx["anunciadas"] or _antes(ctx, "mesas_anunciadas", m["ref"]):
            continue
        if slot["_dt"] < m["fecha"] <= slot["_dt"] + dt.timedelta(days=dias_max):
            return m
    return None


def c_mesa_nueva(slot, ctx):
    m = _mesa_por_anunciar(slot, ctx)
    if not m:
        return None
    ctx["anunciadas"].add(m["ref"])
    return g_mesa(slot, ctx, m, "mesa_nueva")


def _mesa_ref(slot, ctx):
    return next((m for m in ctx["mesas"] if m["ref"] == slot.get("mesa")), None)


def c_mesa_anuncio(slot, ctx):
    m = _mesa_ref(slot, ctx)
    if not m:
        return None
    ctx["anunciadas"].add(m["ref"])
    return g_mesa(slot, ctx, m, "mesa_anuncio")


def c_mesa_cupos(slot, ctx, m=None):
    m = m or _mesa_ref(slot, ctx)
    if not m or not m.get("libres") or m["libres"] <= 0:
        return None
    p = g_mesa(slot, ctx, m, "mesa_cupos", sello=f"QUEDAN {m['libres']}")
    p["ref"] = f"cupos:{m['ref']}"
    return p


def c_cupos(slot, ctx):
    for m in ctx["mesas"]:
        if slot["_dt"] < m["fecha"] <= slot["_dt"] + dt.timedelta(days=8) and m.get("libres"):
            if f"cupos:{m['ref']}" not in ctx["usados"]:
                return c_mesa_cupos(slot, ctx, m)
    return None


def c_mesa_recordatorio(slot, ctx):
    m = _mesa_ref(slot, ctx)
    if not m:
        return None
    p = g_mesa(slot, ctx, m, "mesa_recordatorio", sello="ES MAÑANA")
    p["ref"] = f"recordatorio:{m['ref']}"
    return p


def _material(ctx, video=False, mesa=None):
    for x in ctx["material"]:
        if x["id"] in ctx["usados"] or (video and not x["video"]) or (mesa and x["mesa"] != mesa):
            continue
        return x
    return None


def c_cronica(slot, ctx, mesa=None):
    x = _material(ctx, video=slot["canal"] == "reel", mesa=mesa)
    if not x:
        return None
    return prop("cronica", "material", x["titulo"], None, None, fuente="material de Drive", ref=x["id"], pieza_existente=x["id"])


def c_mesa_cronica(slot, ctx):
    return c_cronica(slot, ctx, mesa=slot.get("mesa"))


def c_mesa_reel_gm(slot, ctx):
    return c_cronica(slot, ctx, mesa=slot.get("mesa"))


def c_detras(slot, ctx):
    return None                    # aún no hay fuente de «detrás de cámaras»: usa el respaldo (si_no)


def c_quien_dirige(slot, ctx):
    for g in cfg().get("perfiles_gm") or []:
        if g.get("aprobado") and g.get("clip") and f"gm:{g['clip']}" not in ctx["usados"]:
            c = next((x for x in ctx["clips"] if x["id"] == g["clip"]), None)
            if c:
                p = _prop_clip(slot, ctx, c, "quien_dirige", extra=g.get("texto", ""))
                return p
    return None


def _seccion_ok(c, filtro):
    if not filtro:
        return True
    if filtro.get("seccion") and c["seccion"] not in SECCIONES.get(filtro["seccion"], (filtro["seccion"],)):
        return False
    if filtro.get("max_s") and c["duracion"] > float(filtro["max_s"]):
        return False
    return True


def _clip_libre(slot, ctx, c):
    """¿Sirve este clip para este hueco? TikTok: sin subir ni en el calendario. Reel: no usado como Reel y no el mismo día
    que su TikTok. Nunca dos veces en la semana para el mismo canal."""
    dia = slot["_dt"].date().isoformat()
    if f"{slot['canal']}:{c['id']}" in ctx["usados"] or c["id"] in slot.get("descartados", []):
        return False
    if slot["canal"] == "tiktok":
        return not c["tiktok_usado"] and c["id"] not in ctx["tiktok_semana"] and c["id"] not in ctx["reservados"]
    if _antes(ctx, "clips_reel", c["id"]) or {f"reel:{c['id']}", f"manual:{c['id']}"} & ctx["usados"]:
        return False
    tk_dia = (c["en_calendario"] or "")[:10] or ctx["tiktok_semana"].get(c["id"], "")[:10]
    return tk_dia != dia or slot.get("mismo_que_reel")


def _prop_clip(slot, ctx, c, tipo, aviso="", extra=""):
    etiqueta = ETIQUETA_SECCION.get(c["seccion"], "")
    linea = " · ".join(x for x in (etiqueta, c["serie"]) if x)
    txt = "\n\n".join(x for x in [c["titulo"], linea, extra or c["descripcion"], cfg()["cta_clip"], hashtags(ctx["us"])] if x)
    av = [aviso] if aviso else []
    if slot["canal"] in ("reel", "manual") and not c["drive"]:
        av.append("el clip no está en Drive (falta drive_video.json): el Reel no puede salir por la nube")
    if not c["revisado"]:
        av.append("clip sin marcar como revisado en el Estudio")
    return prop(tipo, "clip", c["titulo"], txt, None, fuente="Estudio TikTok", ref=f"clip:{slot['canal']}:{c['id']}", clip=c["id"], avisos=av,
                seccion=etiqueta)


def c_clip(slot, ctx, mejor=False):
    if slot.get("mismo_que"):
        ref = ctx["por_clave"].get(slot["mismo_que"])
        cid = (ref or {}).get("clip")
        c = next((x for x in ctx["clips"] if x["id"] == cid), None)
        if c and (slot["canal"] != "tiktok" or (not c["tiktok_usado"] and c["id"] not in ctx["tiktok_semana"])):
            return _prop_clip(slot, ctx, c, "clip")
        aviso = "el Reel de referencia no tiene clip libre para TikTok: uso otro" if ref else ""
    else:
        aviso = ""
    filtro = slot.get("filtro") or {}
    libres = [c for c in ctx["clips"] if _clip_libre(slot, ctx, c)]
    if slot["canal"] in ("reel", "manual"):
        # Reel: primero los que están en Drive; si un TikTok usará «el mismo Reel», uno aún sin TikTok
        orden = sorted(libres, key=lambda c: (not c["drive"], bool(slot.get("_lo_siguen")) and c["tiktok_usado"], -c["puntaje"]))
    else:
        orden = sorted(libres, key=lambda c: -c["puntaje"])
    c = next((x for x in orden if _seccion_ok(x, filtro)), None)
    if not c and filtro:
        c = next((x for x in orden if _seccion_ok(x, {"seccion": filtro.get("seccion")})), None)
        if c:
            aviso = aviso or f"no hay clip de {filtro.get('seccion')} de menos de {filtro.get('max_s')} s: uso uno más largo"
        else:
            c = orden[0] if orden else None
            if c:
                aviso = aviso or f"no hay clip libre de «{filtro.get('seccion')}»: uso otro"
    if not c:
        return None
    return _prop_clip(slot, ctx, c, "mejor_clip" if mejor else "clip", aviso)


def c_mejor_clip(slot, ctx):
    return c_clip(slot, ctx, mejor=True)


def c_evergreen_video(slot, ctx):
    return None                    # aún no hay videos evergreen («tu primera partida»): respaldo con clip y aviso


def c_reel_prueba(slot, ctx):
    p = c_clip(slot, ctx)
    if p:
        p["tipo"] = "reel_prueba"
        p["avisos"].append("Reel de prueba (Trial): se publica a mano desde la app de Instagram")
    return p


def c_historias_salida(slot, ctx):
    return prop("historias_salida", None, "Historias al salir", "", None, fuente="a mano", ref=f"salida:{slot['id']}",
                avisos=["a mano: historias resumen al salir, sin ubicación en vivo; fotos solo con consentimiento"])


def _marca(slot, ctx, tipo, linea1, linea2, cuerpo, pie="", cierre=("VEN A JUGAR.", "QUÉDATE A COMPARTIR."), ilus="mixto",
           receta="general", ref=None, nota=None, con_web=True):
    v = {"receta": receta, "linea1": linea1, "linea2": linea2, "ilustracion": ilus}
    if slot["formato"] == "historia":
        v.update(texto=corto(cuerpo, 120), cierre1=cierre[0], cierre2=cierre[1])
        if pie:
            v["pie"] = pie[:60]
    else:
        v["pie"] = (pie or "JUEGOS DE MESA · ROL · PODCAST")[:60]
    p = prop(tipo, "marca", f"{linea1.capitalize()} {linea2.lower()}", pie_texto(cuerpo, ctx["us"], con_web),
             {"template": "marca", "values": v}, ref=ref or f"{tipo}:{linea1}")
    if nota:
        p["avisos"].append(nota)
    return p


def _encuesta_registrada(slot, ctx, t):
    """Anota la encuesta en el registro de votos (tools/encuestas.py) una sola vez por semana y hueco, para que los
    votos de cada red se guarden en un solo lugar. Devuelve su id ("" si el registro falla: la pieza sale igual)."""
    nota = f"plan:{ctx['semana']}:{slot['id']}"
    try:
        import encuestas as ENC
        previa = next((e for e in ENC.cargar()["encuestas"] if e.get("notas") == nota), None)
        if previa:
            return previa["id"]
        cuando = slot["_dt"]
        cierra = cuando + dt.timedelta(hours=int(t.get("cierra_h") or 24))
        return ENC.crear(t["pregunta"], t["opciones"], abre=cuando.isoformat(timespec="minutes"),
                         cierra=cierra.isoformat(timespec="minutes"), receta="convocatoria", notas=nota)["id"]
    except Exception as e:  # noqa: BLE001 — sin registro la pieza igual se puede publicar
        registrar(f"no pude anotar la encuesta de {slot.get('id')} en el registro: {e}")
        return ""


def c_encuesta(slot, ctx, clave="encuesta"):
    t = cfg()["textos"][clave].get(slot.get("tema") or "", None) or next(iter(cfg()["textos"][clave].values()))
    if clave == "encuesta" and t.get("opciones"):
        ops = list(t["opciones"])[:4]
        v = {"receta": "convocatoria", "pregunta": t.get("pregunta") or f"{t['linea1']} {t['linea2']}".capitalize(),
             "marcador": t.get("marcador", "letras"), **{f"opcion{i + 1}": (ops[i] if i < len(ops) else "") for i in range(4)}}
        if slot["formato"] == "historia":
            v["mostrar_opciones"] = False           # el sticker de la app lleva las opciones
        eid = _encuesta_registrada(slot, ctx, t)
        txt = t["texto"] + "\n\n" + "\n".join(f"{chr(65 + i)}. {o}" for i, o in enumerate(ops))
        p = prop("encuesta", "encuesta", v["pregunta"], pie_texto(txt, ctx["us"], False),
                 {"template": "encuesta", "values": v}, ref=f"encuesta:{slot.get('tema')}", encuesta=eid)
        if t.get("nota"):
            p["avisos"].append(t["nota"])
        if eid:
            p["avisos"].append(f"votos en /encuestas (encuesta {eid})")
        return p
    return _marca(slot, ctx, clave, t["linea1"], t["linea2"], t["texto"],
                  pie="CUÉNTANOS TU RESPUESTA" if slot["formato"] == "post" else "",
                  cierre=("VOTA EN", "LA ENCUESTA.") if clave == "encuesta" else ("CUÉNTANOS", "EN LA CAJITA."),
                  receta="convocatoria", nota=t.get("nota"), ref=f"{clave}:{slot.get('tema')}", con_web=False)


def c_pregunta(slot, ctx):
    return c_encuesta(slot, ctx, "pregunta")


def c_inscripcion(slot, ctx):
    t = rueda(ctx["us"], "inscripcion_i", cfg()["textos"]["inscripcion"])
    p = _marca(slot, ctx, "inscripcion", t["linea1"], t["linea2"], t["texto"] + " Inscríbete en {WEB}",
               pie="TAZON-PARA-DOS.ONLINE", cierre=("INSCRÍBETE", "EN LA WEB."), ilus="rol", con_web=False)
    p["job"]["values"]["texto"] = t["texto"]
    p["avisos"].append("agrega el sticker de enlace a la web al compartir la historia")
    return p


def c_carrusel_evergreen(slot, ctx):
    banco = cfg()["textos"]["evergreen"]
    for _ in range(len(banco)):
        i = ctx["us"].setdefault("evergreen_i", 0)
        ctx["us"]["evergreen_i"] = i + 1
        t = banco[i % len(banco)]
        if f"evergreen:{i % len(banco)}" not in ctx["usados"]:
            break
    receta = {"rol": "general", "mesa": "mesa", "podcast": "podcast", "convocatoria": "convocatoria"}.get(t["tipo"], "general")
    p = _marca(slot, ctx, "carrusel_evergreen" if slot["canal"] == "feed" else "evergreen", t["linea1"], t["linea2"],
               t["texto"], pie=t["pie"], ilus=t["ilustracion"], receta=receta, ref=f"evergreen:{i % len(banco)}")
    if slot.get("carrusel"):
        p["avisos"].append("carrusel: la cola publica una imagen por pieza (esta es la portada); agrega láminas a mano si quieres")
    if slot.get("collab"):
        p["avisos"].append("colaborativo: invita al aliado como colaborador al publicar (Instagram)")
    p["ia"] = True
    return p


def c_gracias(slot, ctx):
    t = rueda(ctx["us"], "gracias_i", cfg()["textos"]["gracias"])
    cuerpo = t["texto"]
    prox = [m for m in ctx["mesas"] if m["fecha"].date() > ctx["dias"][-1]][:3]
    if prox:
        cuerpo += " La próxima semana: " + "; ".join(f"{m['titulo']} ({fecha_larga(m['fecha'].date()).lower()})" for m in prox) + "."
    elif ctx["episodios"]:
        cuerpo += f" Y en el podcast ya está «{ctx['episodios'][0]['titulo']}»."
    p = _marca(slot, ctx, "gracias", t["linea1"], t["linea2"], cuerpo, pie="GRACIAS POR JUGAR", ilus="mixto",
               cierre=("NOS VEMOS", "LA PRÓXIMA SEMANA."), ref=f"gracias:{ctx['semana']}:{slot['canal']}")
    p["job"]["values"]["texto"] = t["texto"]
    return p


def c_episodio(slot, ctx):
    ep = next((e for e in ctx["episodios"] if e["ref"] not in ctx["usados"] and not _antes(ctx, "episodios", e["ref"])), None)
    if ep:
        v = {"etiqueta": "NUEVO EPISODIO", "linea1": (ep["serie"] or "PODCAST").upper()[:28],
             "linea2": f"EPISODIO {ep['numero']}." if ep["numero"] else "YA AL AIRE.", "texto": corto(ep["resumen"], 120)}
        etiq = ETIQUETA_SECCION.get(ep["seccion"], ep["seccion"])
        url = ep["url"] or json.loads((ROOT / "brand" / "brand.json").read_text(encoding="utf-8"))["identity"]["links"]["spotify_show"]
        txt = "\n\n".join(x for x in [f"🎧 {ep['titulo']}", etiq, ep["resumen"], f"Escúchalo en Spotify: {url}", hashtags(ctx["us"])] if x)
        return prop("episodio", "episodio", ep["titulo"], txt, {"template": "episodio", "values": v}, fuente="podcast", ref=ep["ref"])
    t = rueda(ctx["us"], "podcast_i", cfg()["textos"]["podcast"])
    p = prop("episodio", "episodio", "Del juego al aire", pie_texto(t, ctx["us"]),
             {"template": "episodio", "values": {"texto": corto(t, 120)}}, ref=f"podcast:{t[:20]}")
    p["ia"] = True
    return p


def c_convocatoria(slot, ctx):
    t = rueda(ctx["us"], "convocatoria_i", cfg()["textos"]["convocatoria"])
    v = {"linea1": t["linea1"], "linea2": t["linea2"], "linea3": t["linea3"]}
    if slot["formato"] == "historia":
        v["texto"] = corto(t["texto"], 120)
    p = prop("convocatoria", "convocatoria", "Convocatoria", pie_texto(t["texto"], ctx["us"]),
             {"template": "convocatoria", "values": v}, ref=f"convocatoria:{t['linea1']}")
    p["ia"] = True
    return p


def c_ludoteca(slot, ctx):
    sab = _sabado(ctx)
    if slot["_dt"].date() > sab:
        return None
    rot = leer(ROOT / "tools" / "rotacion_config.json", {})
    item = rueda(ctx["us"], "ludoteca_i", rot.get("juegos_de_mesa") or [{"titulo": "Ludoteca", "juegos": []}])
    v = {"titulo": item["titulo"].upper(), "subtitulo": "Juegos de mesa en Tag Tabú", "fecha": fecha_larga(sab),
         "hora": horario_sabado(), "lugar": direccion(), "contacto": rot.get("contacto", ""), "foto": ""}
    for i, (j, d) in enumerate(item["juegos"][:4], 1):
        v[f"j{i}"], v[f"d{i}"] = j, d
    txt = "\n".join([f"🎲 {item['titulo']}", ""] + [f"• {j}: {d}" for j, d in item["juegos"][:4]] +
                    ["", f"📅 {fecha_larga(sab)} · {horario_sabado()}", f"📍 {direccion()}"])
    return prop("ludoteca", "ludoteca", item["titulo"], txt + "\n\n" + hashtags(ctx["us"]),
                {"template": "ludoteca", "values": v}, fuente="rotacion_config.json", ref=f"ludoteca:{item['titulo']}",
                avisos=["ludoteca: confirma que los juegos estarán ese sábado"])


def c_cita(slot, ctx):
    cita = rueda(ctx["us"], "citas_i", cfg()["textos"]["citas"])
    pal = cita.upper().rstrip(".").split()
    mitad = max(1, len(pal) // 2)
    l1, l2 = " ".join(pal[:mitad]), " ".join(pal[mitad:]) + "."
    if len(cita) > 40:
        l1, l2 = "JUGAR TAMBIÉN", "ES ESCUCHAR."
    return _marca(slot, ctx, "cita", l1, l2, cita, pie="TAZÓN PARA DOS", ref=f"cita:{cita[:20]}")


def c_relleno_historia(slot, ctx):
    lista = cfg()["textos"]["relleno_historia"]
    for _ in range(len(lista)):
        q = rueda(ctx["us"], "relleno_i", lista)
        p = {"episodio": c_episodio, "convocatoria": c_convocatoria, "ludoteca": c_ludoteca, "cita": c_cita,
             "evergreen": c_carrusel_evergreen}[q](slot, ctx)
        if p and p["ref"] not in ctx["usados"]:
            return p
    return None


CONTENIDOS = {k[2:]: v for k, v in globals().items() if k.startswith("c_") and callable(v)}


# ====================================================================== esqueleto de la semana
def _slot(dia, s, canales, extra=None):
    h, m = hm(s["hora"])
    cuando = dt.datetime.combine(dia, dt.time(h, m))
    can = canales[s["canal"]]
    redes = {**can["redes"], **(s.get("redes_extra") or {})}
    return {"id": f"{cuando:%m%d-%H%M}-{s['canal']}", "fecha": cuando.isoformat(timespec="minutes"), "dia": DIAS[dia.weekday()],
            "hora": s["hora"], "canal": s["canal"], "formato": can["formato"], "redes": redes, "contenido": s["contenido"],
            "si_no": s.get("si_no"), "filtro": s.get("filtro"), "tema": s.get("tema"), "mismo_que": s.get("mismo_que"),
            "carrusel": bool(s.get("carrusel")), "collab": bool(s.get("collab")), "opcional": bool(s.get("opcional")),
            "nota": s.get("nota", ""), "manual": can["formato"] == "manual", "estado": "propuesto", **(extra or {})}


def elegir_parrilla(c, ctx, pedida=None):
    if pedida:
        return pedida, ""
    mv = c.get("minima_viable") or {}
    libres = sum(1 for x in ctx["clips"] if not x["tiktok_usado"])
    if mv.get("auto") and libres < mv.get("clips_disponibles_menos_de", 0) and not ctx["mesas"] and not ctx["material"]:
        return "minima", f"parrilla mínima viable: solo {libres} clips sin usar, sin mesas ni material aprobado"
    return c.get("parrilla_por_defecto", "intenso"), ""


def esqueleto(c, ctx, parrilla):
    canales = c["canales"]
    dias = {DIAS[d.weekday()]: d for d in ctx["dias"]}
    slots = []
    for s in c["parrillas"][parrilla]:
        if s["dia"] in c.get("sin_feed", []) and s["canal"] in CANALES_FEED:
            continue
        slots.append(_slot(dias[s["dia"]], s, canales))
    # embudo de cada mesa próxima
    em = c.get("embudo_mesa") or {}
    if em.get("activo"):
        for m in ctx["mesas"]:
            for paso in em["pasos"]:
                dia = m["fecha"].date() + dt.timedelta(days=paso["dias"])
                if paso["canal"] in CANALES_FEED and DIAS[dia.weekday()] in c.get("sin_feed", []):
                    dia -= dt.timedelta(days=1)
                if dia not in ctx["dias"]:
                    continue
                if paso.get("requiere_cupos") and not m.get("libres"):
                    continue
                if paso.get("requiere_material") and not _material(ctx, video=paso["canal"] == "reel", mesa=m["ref"]):
                    continue
                s = _slot(dia, paso, canales, {"embudo": True, "mesa": m["ref"]})
                if dt.datetime.fromisoformat(s["fecha"]) >= m["fecha"] and paso["dias"] < 0:
                    continue
                mismos = [x for x in slots if x["fecha"][:10] == s["fecha"][:10] and x["canal"] == s["canal"]
                          and not x.get("embudo")]
                igual = next((x for x in mismos if x["contenido"] == "relleno_historia"), mismos[0] if mismos else None)
                if igual:
                    igual.update(contenido=s["contenido"], embudo=True, mesa=m["ref"], si_no=igual["contenido"],
                                 redes={**igual["redes"], **s["redes"]})
                else:
                    slots.append(s)
    # lo ya programado en el Estudio esta semana ocupa el TikTok más cercano de ese día (no se toca)
    for it in calendario_estudio():
        f = str(it.get("fecha") or "")
        if not f or dt.date.fromisoformat(f[:10]) not in ctx["dias"]:
            continue
        candidatos = [x for x in slots if x["canal"] == "tiktok" and x["fecha"][:10] == f[:10] and not x.get("fijo")]
        t = dt.datetime.fromisoformat(f[:16])
        if candidatos:
            x = min(candidatos, key=lambda x: abs((dt.datetime.fromisoformat(x["fecha"]) - t).total_seconds()))
        else:
            x = _slot(t.date(), {"hora": t.strftime("%H:%M"), "canal": "tiktok", "contenido": "clip"}, canales)
            slots.append(x)
        cl = next((c for c in ctx["clips"] if c["id"] == it.get("id")), {})
        x.update(titulo=cl.get("titulo") or it.get("id"), categoria="clips")
        x.update(fijo=True, fecha=t.isoformat(timespec="minutes"), hora=t.strftime("%H:%M"), clip=it.get("id"),
                 estado="en_estudio", fuente="Estudio TikTok (ya programado)", contenido="clip", tipo="clip", ref=it.get("id"))
        ctx["tiktok_semana"][it.get("id")] = f
    vistos = {}
    for s in sorted(slots, key=lambda s: s["fecha"]):
        n = vistos.get(s["id"], 0)
        vistos[s["id"]] = n + 1
        if n:
            s["id"] += f"-{n + 1}"
    return sorted(slots, key=lambda s: (s["fecha"], s["canal"]))


# ====================================================================== redacción con IA (opcional, con respaldo)
def _ia_ollama(textos):
    c = cfg()["ia"]
    lista = "\n".join(f'- "{k}": {v}' for k, v in textos.items())
    prompt = ("Eres quien escribe las redes de Tazón para Dos (comunidad de rol y juegos de mesa en Engativá, Bogotá; "
              "espacio seguro LGBTI+). Reescribe cada texto en español de Colombia, cálido, lúdico e incluyente, en primera "
              "persona plural y tuteando, sin signos de exclamación en exceso, sin cifras, fechas, horas, precios, nombres "
              "ni enlaces, y de largo parecido. Responde SOLO un JSON {\"textos\": {clave: texto}} con las mismas claves.\n"
              + lista)
    cuerpo = {"model": c["modelo"], "stream": False, "format": "json", "think": False, "keep_alive": 0,
              "messages": [{"role": "user", "content": prompt}], "options": {"temperature": 0.7}}
    req = urllib.request.Request(c["url"] + "/api/chat", data=json.dumps(cuerpo).encode(),
                                 headers={"Content-Type": "application/json", "X-Prioridad": c.get("prioridad", "baja"),
                                          "X-Origen": "planificador.py"})
    with urllib.request.urlopen(req, timeout=c.get("timeout_s", 90)) as r:
        return json.loads(json.loads(r.read())["message"]["content"]).get("textos") or {}


def texto_ia_valido(nuevo, base):
    if not isinstance(nuevo, str) or not (30 <= len(nuevo) <= 2 * len(base) + 80):
        return False
    if re.search(r"\d|https?:|#|\[|@|\$", nuevo) or nuevo.count("!") > 1:
        return False
    return True


def redactar(props, avisos):
    """Reescribe con Ollama el cuerpo de las piezas evergreen (una llamada por semana). Si no responde, textos fijos."""
    if not cfg()["ia"].get("usar"):
        return 0
    bases = {}
    for sid, p in props.items():
        if p.get("ia") and p.get("texto"):
            cuerpo = p["texto"].split("\n\n")[0]
            if not re.search(r"\d|https?:", cuerpo):
                bases[sid] = cuerpo
    if not bases:
        return 0
    try:
        nuevos = (DEP["ia"] or _ia_ollama)(bases)
    except Exception as e:  # noqa: BLE001
        avisos.append(f"Ollama no respondió a tiempo ({type(e).__name__}): quedan los textos fijos")
        return 0
    n = 0
    for sid, base in bases.items():
        if texto_ia_valido(nuevos.get(sid), base):
            props[sid]["texto"] = props[sid]["texto"].replace(base, nuevos[sid].strip(), 1)
            props[sid]["fuente"] += " + IA"
            n += 1
    return n


# ====================================================================== render
def _render_real(jobs, carpeta_jobs):
    jf = pathlib.Path(carpeta_jobs) / "trabajos.json"
    guardar(jf, jobs)
    r = subprocess.run([sys.executable, "-I", str(ROOT / "tools" / "render_editor.py"), str(jf)], cwd=str(ROOT),
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120 + 40 * len(jobs),
                       creationflags=0x08000000 if sys.platform == "win32" else 0)
    if r.returncode:
        raise RuntimeError("render_editor.py falló: " + (r.stderr or r.stdout)[-500:])


def plantilla_de(p, formato):
    tid = REG.plantilla(p["tipo_registro"], formato)
    if not tid:
        raise ValueError(f"el registro no tiene formato {formato} para {p['tipo_registro']}")
    return tid


def construir_jobs(slot, p, destino):
    """Trabajos de render_editor para la pieza del hueco: el formato del canal y, si va al estado de WhatsApp desde un
    canal de post, también la versión historia."""
    jobs = []
    formato = slot["formato"]
    vals = {k: v for k, v in p["job"]["values"].items()}
    jobs.append({"template": plantilla_de(p, formato), "values": vals, "output": str(destino / f"{slot['id']}.png")})
    if formato == "post" and "whatsapp_estado" in slot["redes"] and REG.plantilla(p["tipo_registro"], "historia"):
        jobs.append({"template": plantilla_de(p, "historia"), "values": vals, "output": str(destino / f"{slot['id']}.historia.png")})
    return jobs


# ====================================================================== proponer
def _contexto(semana, avisos):
    ahora = DEP["ahora"]()
    dias = dias_semana(semana)
    us = leer(carpeta() / "usados.json", {})
    ini = dt.datetime.combine(dias[0], dt.time(0, 0))
    ctx = {"semana": semana, "dias": dias, "ahora": ahora, "us": us, "usados": set(), "anunciadas": set(),
           "tiktok_semana": {}, "por_clave": {}, "reservados": set(),
           "mesas": mesas(max(ini, ahora), dt.datetime.combine(dias[-1], dt.time(23, 59)) + dt.timedelta(days=8), avisos),
           "clips": clips(), "episodios": episodios(avisos), "material": material_aprobado()}
    return ctx


def _llenar(slot, ctx):
    """Prueba el contenido del hueco y su respaldo «si_no»; devuelve la propuesta o None."""
    pedidos = [slot["contenido"]] + ([slot["si_no"]] if slot.get("si_no") else [])
    if slot["canal"] in ("reel", "tiktok", "manual") and "clip" not in pedidos and slot["contenido"] not in ("historias_salida",):
        pedidos.append("clip")
    for i, cont in enumerate(pedidos):
        f = CONTENIDOS.get(cont)
        if not f:
            continue
        if slot["formato"] in ("post", "historia") and cont in ("clip", "mejor_clip", "evergreen_video", "reel_prueba"):
            continue
        p = f(slot, ctx)
        if p and p["ref"] not in ctx["usados"]:
            if i:
                p["avisos"].append(f"respaldo: no había «{slot['contenido']}», va «{cont}»")
            return p
    return None


def _marcar_usado(slot, p, ctx):
    ctx["usados"].add(p["ref"])
    if p.get("clip"):
        ctx["usados"].add(f"{slot['canal']}:{p['clip']}")
        if slot.get("_lo_siguen") and not next((c for c in ctx["clips"] if c["id"] == p["clip"]), {}).get("tiktok_usado"):
            ctx["reservados"].add(p["clip"])      # lo tomará el TikTok «mismo Reel»; ningún otro TikTok
        if slot["canal"] == "tiktok":
            ctx["tiktok_semana"][p["clip"]] = slot["fecha"]
    if p.get("mesa") and p["tipo"] in ("mesa_nueva", "mesa_anuncio"):
        ctx["anunciadas"].add(p["mesa"])


def _borrar_hueco(s):
    """Quita lo que el planificador creó para un hueco no aprobado (la pieza va a _borradas; el material se suelta)."""
    P = _pub()
    if s.get("pieza"):
        p = P.pieza_de(s["pieza"])
        if p and s.get("pieza_existente"):
            P.cambiar_pieza(s["pieza"], plan_semana="", slot="")
        elif p:
            P.borrar_pieza(s["pieza"])
    if s.get("cola_ids") and P.COLA:
        for cid in s["cola_ids"]:
            try:
                P.COLA.accion(cid, "quitar")
            except ValueError:
                pass


def _crear_piezas(semana, plan_slots, props, avisos):
    """Renderiza en un solo lote y deja cada pieza pendiente en Publicaciones."""
    P = _pub()
    destino = carpeta() / "_render" / semana / dt.datetime.now().strftime("%H%M%S%f")
    destino.mkdir(parents=True, exist_ok=True)
    jobs, por_slot = [], {}
    for s in plan_slots:
        p = props.get(s["id"])
        if p and p.get("job"):
            js = construir_jobs(s, p, destino)
            por_slot[s["id"]] = js
            jobs += js
    if jobs:
        (DEP["render"] or _render_real)(jobs, destino)
    for s in plan_slots:
        p = props.get(s["id"])
        if not p:
            continue
        redes = [r for r in s["redes"] if r != "tiktok"]
        if p.get("pieza_existente"):
            P.cambiar_pieza(p["pieza_existente"], plan_semana=semana, slot=s["id"], fecha=s["fecha"][:10], redes=redes,
                            rutas={r: s["redes"][r] for r in redes},
                            textos_por_red=textos_por_red((P.OUT / f"{p['pieza_existente']}.txt").read_text(encoding="utf-8")
                                                          if (P.OUT / f"{p['pieza_existente']}.txt").exists() else "", redes))
            s["pieza"] = p["pieza_existente"]
            continue
        if s["id"] not in por_slot:
            continue
        js = por_slot[s["id"]]
        png = pathlib.Path(js[0]["output"])
        if not png.exists():
            s["avisos"].append("no se generó la imagen")
            continue
        archivos = {}
        if s["formato"] == "historia":
            archivos[".historia.png"] = str(png)
        elif len(js) > 1 and pathlib.Path(js[1]["output"]).exists():
            archivos[".historia.png"] = js[1]["output"]
        pend = list(p["pendientes"])
        if "[PENDIENTE" in (p["texto"] or "") and not pend:
            pend.append("texto con [PENDIENTE]")
        base = p["texto"].replace("{WEB}", enlace(redes[0] if redes else "web"))
        pid = P.nueva_pieza(png.read_bytes(), base, p["titulo"], tipo=p["tipo_registro"],
                            origen=f"planificador {semana}", prefijo="plan", archivos=archivos,
                            extra={"tipo_registro": p["tipo_registro"], "plan_semana": semana, "slot": s["id"],
                                   "plan_fuente": p["fuente"], "plan_ref": p["ref"], "formato": s["formato"],
                                   "redes": redes, "rutas": {r: s["redes"][r] for r in redes},
                                   "textos_por_red": textos_por_red(p["texto"], redes), "datos_pendientes": pend,
                                   "avisos": p["avisos"][:10], "plan_job": {"template": js[0]["template"], "values": js[0]["values"]},
                                   "plan_job_historia": {"template": js[1]["template"], "values": js[1]["values"]} if len(js) > 1 else None})
        P.cambiar_pieza(pid, fecha=s["fecha"][:10])
        s["pieza"] = pid


def _aplicar_prop(s, p):
    s.update(tipo=p["tipo"], tipo_registro=p["tipo_registro"], categoria=CATEGORIA.get(p["tipo"]),
             fuente=p["fuente"], ref=p["ref"], titulo=p["titulo"], texto=(p.get("texto") or "")[:4000],
             clip=p.get("clip"), pieza_existente=p.get("pieza_existente"), avisos=list(p["avisos"]),
             pendientes=list(p["pendientes"]), estado="a_mano" if s["manual"] else "propuesto")
    if p.get("mesa"):
        s["mesa"] = p["mesa"]


def proponer(semana=None, parrilla=None, sin_ia=False):
    """Propone (o vuelve a proponer) la semana. Lo aprobado y lo ya programado en el Estudio se conserva."""
    with _lock:
        semana = semana or semana_siguiente()
        c = cfg()
        avisos = []
        ctx = _contexto(semana, avisos)
        previo = leer_plan(semana) or {}
        conservar = {s["id"]: s for s in previo.get("slots", []) if s.get("estado") in ("aprobado", "hecho") and not s.get("fijo")}
        for s in previo.get("slots", []):
            if s["id"] not in conservar:
                _borrar_hueco(s)
        for s in conservar.values():
            if s.get("ref"):
                ctx["usados"].add(s["ref"])
            if s.get("clip"):
                ctx["usados"].add(f"{s['canal']}:{s['clip']}")
        nombre, motivo = elegir_parrilla(c, ctx, parrilla)
        if motivo:
            avisos.append(motivo)
        slots = esqueleto(c, ctx, nombre)
        for s in slots:
            s["_dt"] = dt.datetime.fromisoformat(s["fecha"])
            ctx["por_clave"].setdefault(f"{s['dia']} {s['hora']}", s)
        for s in slots:
            if s.get("mismo_que") and ctx["por_clave"].get(s["mismo_que"]):
                ctx["por_clave"][s["mismo_que"]]["_lo_siguen"] = True
        props = {}
        # orden de llenado: embudo de mesa (prioridad máxima), Reels antes que sus TikTok «mismo», luego por fecha
        orden = sorted(slots, key=lambda s: (not s.get("embudo"), s["canal"] == "tiktok" and bool(s.get("mismo_que")), s["fecha"]))
        for s in orden:
            if s["id"] in conservar:
                viejo = conservar[s["id"]]
                s.clear()
                s.update(viejo, _dt=dt.datetime.fromisoformat(viejo["fecha"]))
                continue
            if s.get("fijo"):
                ctx["usados"].add(f"tiktok:{s['clip']}")
                s.pop("_lo_siguen", None)
                continue
            if s["_dt"] <= ctx["ahora"] + dt.timedelta(minutes=30):
                s.update(estado="pasado", avisos=["la hora ya pasó"])
                continue
            p = _llenar(s, ctx)
            if not p:
                s.update(estado="hueco" if not s.get("opcional") else "sin_contenido",
                         avisos=["sin contenido disponible" if not s.get("opcional") else "opcional: no hay mesa con cupos reales"])
                continue
            _aplicar_prop(s, p)
            _marcar_usado(s, p, ctx)
            props[s["id"]] = p
        for sid in list(conservar):
            if not any(s.get("id") == sid for s in slots):
                slots.append({**conservar[sid]})
        n_ia = 0 if sin_ia else redactar(props, avisos)
        for s in slots:
            if s["id"] in props:
                s["texto"] = (props[s["id"]].get("texto") or "")[:4000]
                s["fuente"] = props[s["id"]]["fuente"]
        _crear_piezas(semana, [s for s in slots if s["id"] in props and not s.get("pieza")], props, avisos)
        for s in slots:
            s.pop("_dt", None)
            s.pop("_lo_siguen", None)
        # memoria entre semanas (no repetir): clips usados como Reel, mesas anunciadas, episodios
        us = ctx["us"]
        for s in slots:
            if s.get("estado") in ("pasado", "hueco"):
                continue
            if s["canal"] == "reel" and s.get("clip"):
                us.setdefault("clips_reel", {})[s["clip"]] = semana
            if s.get("tipo") in ("mesa_nueva", "mesa_anuncio") and s.get("mesa"):
                us.setdefault("mesas_anunciadas", {})[s["mesa"]] = semana
            if s.get("tipo") == "episodio" and str(s.get("ref", "")).startswith("ep:"):
                us.setdefault("episodios", {})[s["ref"]] = semana
        guardar(carpeta() / "usados.json", us)
        plan = {"semana": semana, "parrilla": nombre, "creado": dt.datetime.now().isoformat(timespec="seconds"),
                "avisos": avisos, "ia_textos": n_ia, "slots": sorted(slots, key=lambda s: (s["fecha"], s["canal"])),
                "aprobacion": previo.get("aprobacion")}
        guardar(ruta_plan(semana), plan)
        llenos = sum(1 for s in slots if s.get("pieza") or s.get("clip") or s.get("estado") == "a_mano")
        registrar(f"proponer {semana} · parrilla {nombre} · {llenos}/{len(slots)} huecos con contenido · "
                  f"{len(ctx['mesas'])} mesas · IA {n_ia} textos" + (f" · avisos: {'; '.join(avisos)}" if avisos else ""))
        return plan


# ====================================================================== cambios por tarjeta
def _plan_o_error(semana):
    plan = leer_plan(semana)
    if not plan:
        raise LookupError(f"no hay plan para {semana}: pulsa «Proponer»")
    return plan


def _slot_o_error(plan, sid):
    s = next((x for x in plan["slots"] if x["id"] == sid), None)
    if not s:
        raise LookupError("no existe ese hueco")
    return s


def _desaprobar(s, motivo):
    P = _pub()
    if s.get("fijo"):
        raise ValueError("ya está en el calendario del Estudio TikTok: cámbialo allí")
    if s["canal"] == "tiktok" and s.get("estado") == "aprobado":
        raise ValueError("ese TikTok ya se mandó al calendario del Estudio: muévelo o quítalo allí")
    if s.get("pieza"):
        P.invalidar(s["pieza"], motivo)
    if s.get("cola_ids") and P.COLA:
        for cid in s["cola_ids"]:
            try:
                P.COLA.accion(cid, "quitar")
            except ValueError:
                pass
        s["cola_ids"] = []
    if s.get("estado") in ("aprobado", "ensayo"):
        s["estado"] = "propuesto"


def mover(semana, sid, dia=None, hora=None, a_slot=None):
    """Mueve una tarjeta a otro día/hora (o la intercambia con otro hueco del mismo formato)."""
    with _lock:
        plan = _plan_o_error(semana)
        s = _slot_o_error(plan, sid)
        c = cfg()
        if a_slot:
            t = _slot_o_error(plan, a_slot)
            if t["formato"] != s["formato"]:
                raise ValueError(f"no se puede: «{s['formato']}» y «{t['formato']}» son formatos distintos")
            for x in (s, t):
                _desaprobar(x, "movida en el planificador")
            campos = ("contenido", "tipo", "tipo_registro", "categoria", "fuente", "ref", "titulo", "texto", "clip", "pieza",
                      "pieza_existente", "avisos", "pendientes", "estado", "mesa", "cola_ids")
            a, b = {k: s.get(k) for k in campos}, {k: t.get(k) for k in campos}
            s.update(b)
            t.update(a)
            cambiados = [s, t]
        else:
            dias = dias_semana(semana)
            nd = dias[DIAS.index(dia)] if dia else dt.date.fromisoformat(s["fecha"][:10])
            h, m = hm(hora or s["hora"])
            if DIAS[nd.weekday()] in c.get("sin_feed", []) and s["canal"] in CANALES_FEED:
                raise ValueError("el sábado no se programa feed")
            nueva = dt.datetime.combine(nd, dt.time(h, m))
            if nueva <= DEP["ahora"]():
                raise ValueError("esa hora ya pasó")
            _desaprobar(s, "movida en el planificador")
            s.update(fecha=nueva.isoformat(timespec="minutes"), dia=DIAS[nd.weekday()], hora=f"{h:02d}:{m:02d}")
            cambiados = [s]
        P = _pub()
        for x in cambiados:
            if x.get("pieza") and P.pieza_de(x["pieza"]):
                P.cambiar_pieza(x["pieza"], slot=x["id"], fecha=x["fecha"][:10])
        plan["slots"].sort(key=lambda x: (x["fecha"], x["canal"]))
        guardar(ruta_plan(semana), plan)
        registrar(f"mover {semana} {sid} → {a_slot or (dia, hora)}")
        return plan


def quitar(semana, sid):
    with _lock:
        plan = _plan_o_error(semana)
        s = _slot_o_error(plan, sid)
        _desaprobar(s, "quitada del planificador")
        _borrar_hueco(s)
        for k in ("pieza", "clip", "ref", "tipo", "titulo", "texto", "cola_ids", "pieza_existente"):
            s.pop(k, None)
        s.update(estado="quitado", avisos=["quitado a mano"], pendientes=[])
        guardar(ruta_plan(semana), plan)
        registrar(f"quitar {semana} {sid}")
        return plan


def cambiar(semana, sid, descartar=True, contenido=None):
    """Otra fuente para el hueco (descarta la actual). descartar=False = regenerar con la siguiente variante."""
    with _lock:
        plan = _plan_o_error(semana)
        s = _slot_o_error(plan, sid)
        _desaprobar(s, "cambiada en el planificador")
        if descartar and s.get("ref"):
            s.setdefault("descartados", []).append(s.get("clip") or s["ref"])
        _borrar_hueco(s)
        avisos = []
        ctx = _contexto(semana, avisos)
        for x in plan["slots"]:
            if x["id"] != sid and x.get("ref"):
                ctx["usados"].add(x["ref"])
                if x.get("clip"):
                    ctx["usados"].add(f"{x['canal']}:{x['clip']}")
                    if x["canal"] == "tiktok":
                        ctx["tiktok_semana"][x["clip"]] = x["fecha"]
            ctx["por_clave"].setdefault(f"{x['dia']} {x['hora']}", x)
        ctx["usados"].update(s.get("descartados", []))
        if contenido:
            s["contenido"] = contenido
        for k in ("pieza", "clip", "pieza_existente", "cola_ids"):
            s.pop(k, None)
        s["_dt"] = dt.datetime.fromisoformat(s["fecha"])
        p = _llenar(s, ctx)
        if not p:
            s.pop("_dt", None)
            s.update(estado="hueco", avisos=["no hay otra fuente disponible"], ref=None, tipo=None, titulo="", texto="")
            guardar(ruta_plan(semana), plan)
            return plan
        _aplicar_prop(s, p)
        _crear_piezas(semana, [s], {s["id"]: p}, avisos)
        s.pop("_dt", None)
        guardar(ruta_plan(semana), plan)
        guardar(carpeta() / "usados.json", ctx["us"])
        registrar(f"cambiar {semana} {sid} → {p['tipo']} {p['ref']}")
        return plan


def datos(semana, sid, valores):
    """Corrige los datos de la imagen (p. ej. un [PENDIENTE]) y la vuelve a generar en el mismo id de pieza."""
    with _lock:
        plan = _plan_o_error(semana)
        s = _slot_o_error(plan, sid)
        P = _pub()
        p = P.pieza_de(s.get("pieza") or "")
        if not p or not p.get("plan_job"):
            raise ValueError("esta tarjeta no tiene una imagen del planificador para corregir")
        _desaprobar(s, "datos corregidos en el planificador")
        job = p["plan_job"]
        vals = {**job["values"], **{k: str(v)[:400] for k, v in (valores or {}).items() if k in job["values"]}}
        destino = carpeta() / "_render" / semana / ("datos_" + dt.datetime.now().strftime("%H%M%S%f"))
        destino.mkdir(parents=True, exist_ok=True)
        jobs = [{"template": job["template"], "values": vals, "output": str(destino / "pieza.png")}]
        if p.get("plan_job_historia"):
            jobs.append({"template": p["plan_job_historia"]["template"], "values": vals, "output": str(destino / "historia.png")})
        (DEP["render"] or _render_real)(jobs, destino)
        (P.OUT / f"{p['id']}.png").write_bytes((destino / "pieza.png").read_bytes())
        if s["formato"] == "historia":
            (P.OUT / f"{p['id']}.historia.png").write_bytes((destino / "pieza.png").read_bytes())
        elif (destino / "historia.png").exists():
            (P.OUT / f"{p['id']}.historia.png").write_bytes((destino / "historia.png").read_bytes())
        pend = [k for k, v in vals.items() if "[PENDIENTE" in str(v)]
        # el mismo [PENDIENTE: …] que estaba en la imagen se reemplaza también en el texto (base y por red)
        cambios = {str(job["values"][k]): vals[k] for k in vals if "[PENDIENTE" in str(job["values"].get(k, "")) and vals[k] != job["values"][k]}
        txt = P.OUT / f"{p['id']}.txt"
        base = txt.read_text(encoding="utf-8") if txt.exists() else ""
        por_red = dict(p.get("textos_por_red") or {})
        for viejo, nuevo in cambios.items():
            base = base.replace(viejo, nuevo)
            por_red = {r: t.replace(viejo, nuevo) for r, t in por_red.items()}
        txt.write_text(base, encoding="utf-8")
        s["texto"] = (s.get("texto") or "")
        for viejo, nuevo in cambios.items():
            s["texto"] = s["texto"].replace(viejo, nuevo)
        P.cambiar_pieza(p["id"], plan_job={"template": job["template"], "values": vals}, datos_pendientes=pend,
                        textos_por_red=por_red, version=int(p.get("version") or 0) + 1)
        if p.get("plan_job_historia"):
            P.cambiar_pieza(p["id"], plan_job_historia={**p["plan_job_historia"], "values": vals})
        s["pendientes"] = pend
        guardar(ruta_plan(semana), plan)
        registrar(f"datos {semana} {sid}: {', '.join(valores or {})}")
        return plan


def hecho(semana, sid):
    with _lock:
        plan = _plan_o_error(semana)
        s = _slot_o_error(plan, sid)
        s["estado"] = "hecho"
        guardar(ruta_plan(semana), plan)
        registrar(f"hecho a mano {semana} {sid}")
        return plan


# ====================================================================== aprobar la semana
def _estudio_post_http(ruta, datos):
    req = urllib.request.Request(cfg()["fuentes"]["estudio"] + ruta, method="POST", data=json.dumps(datos).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read())


def motivo_bloqueo(s):
    """Por qué este hueco no se puede aprobar ('' = listo)."""
    P = _pub()
    if s.get("estado") in ("hueco", "quitado", "pasado", "sin_contenido") or not (s.get("pieza") or s.get("clip") or s.get("manual")):
        return "sin contenido"
    if dt.datetime.fromisoformat(s["fecha"]) <= DEP["ahora"]() + dt.timedelta(minutes=5):
        return "la hora ya pasó"
    if s.get("pieza"):
        p = P.pieza_de(s["pieza"])
        if not p:
            return "la pieza ya no existe en Publicaciones"
        return P.motivo_no_aprobable(p)
    if s["canal"] == "reel" and s.get("clip"):
        c = next((x for x in clips() if x["id"] == s["clip"]), None)
        if not c:
            return "el clip ya no tiene video"
        if not c["drive"]:
            return "el clip no está en Drive (falta drive_video.json en el Estudio): el Reel no puede salir"
    return ""


def redes_reel(s):
    """Reel por la cola: Instagram y Facebook, salvo que el Estudio ya publique ese clip en Facebook."""
    c = next((x for x in clips() if x["id"] == s["clip"]), {}) or {}
    redes = [r for r in s["redes"] if r in ("instagram", "facebook")]
    if "facebook" in c.get("cal_redes", []):
        redes = [r for r in redes if r != "facebook"]
    return redes


def aprobar_semana(semana, ensayo=False):
    """Aprueba y agenda todo lo listo de la semana. Devuelve {aprobados, bloqueados:[{id, motivo}], ...}."""
    with _lock:
        P = _pub()
        if not P.COLA:
            raise ValueError("la cola de publicaciones no está iniciada (esto corre dentro de Publicaciones :8790)")
        plan = _plan_o_error(semana)
        res = {"aprobados": [], "bloqueados": [], "estudio": [], "ensayo": ensayo}
        for s in plan["slots"]:
            if s.get("fijo") or s.get("estado") in ("hecho", "quitado", "hueco", "pasado", "sin_contenido"):
                continue
            if not ensayo and s.get("estado") == "aprobado":
                continue
            motivo = motivo_bloqueo(s)
            if motivo and not (ensayo and motivo not in ("sin contenido", "la hora ya pasó", "la pieza ya no existe en Publicaciones")):
                s["bloqueo"] = motivo
                res["bloqueados"].append({"id": s["id"], "motivo": motivo})
                continue
            s["bloqueo"] = ""
            try:
                if s.get("manual"):
                    s["estado"] = "a_mano"
                    res["aprobados"].append(s["id"])
                    continue
                if s.get("pieza"):
                    redes = [r for r in s["redes"] if r != "tiktok"]
                    ids = P.aprobar(s["pieza"], rutas={r: s["redes"][r] for r in redes}, redes=redes,
                                    publicar_en=s["fecha"], ensayo=ensayo)
                    s["cola_ids"] = ids
                elif s["canal"] == "reel" and s.get("clip"):
                    for cid in s.get("cola_ids") or []:
                        try:
                            P.COLA.accion(cid, "quitar")
                        except ValueError:
                            pass
                    redes = redes_reel(s)
                    if not redes:
                        raise ValueError("el Estudio ya publica este clip en Facebook y no queda otra red")
                    s["cola_ids"] = [P.COLA.agendar({"tipo": "video", "ref": s["clip"], "titulo": s.get("titulo") or s["clip"],
                                                     "mensaje": s.get("texto") or "", "publicar_en": s["fecha"],
                                                     "redes": redes, "ensayo": ensayo})]
                elif s["canal"] == "tiktok" and s.get("clip"):
                    if ensayo:
                        res["estudio"].append({"id": s["id"], "clip": s["clip"], "ensayo": True})
                    else:
                        r = (DEP["estudio_post"] or _estudio_post_http)(
                            "/api/calendario/agregar", {"ids": [s["clip"]], "fechas": [s["fecha"]], "redes": ["tiktok"]})
                        hechos = [x[0] if isinstance(x, (list, tuple)) else x for x in (r or {}).get("agregados", [])]
                        if s["clip"] not in hechos:
                            raise ValueError("el Estudio no lo agregó (¿ya estaba en su calendario?): " + json.dumps(r)[:200])
                        res["estudio"].append({"id": s["id"], "clip": s["clip"]})
                s["estado"] = "ensayo" if ensayo else "aprobado"
                res["aprobados"].append(s["id"])
            except Exception as e:  # noqa: BLE001 — un hueco que falla no frena la semana
                s["bloqueo"] = f"{type(e).__name__}: {e}"[:300]
                res["bloqueados"].append({"id": s["id"], "motivo": s["bloqueo"]})
        plan["aprobacion"] = {"fecha": dt.datetime.now().isoformat(timespec="seconds"), "ensayo": ensayo,
                              "aprobados": len(res["aprobados"]), "bloqueados": len(res["bloqueados"])}
        guardar(ruta_plan(semana), plan)
        registrar(f"{'ENSAYO' if ensayo else 'APROBAR'} {semana}: {len(res['aprobados'])} agendados, "
                  f"{len(res['bloqueados'])} bloqueados" + "".join(f"\n    · {b['id']}: {b['motivo']}" for b in res["bloqueados"]))
        return res


# ====================================================================== vista (estado por red, totales, alertas)
_cache = {}


def _estudio_vivo():
    if DEP["estudio_vivo"]:
        return DEP["estudio_vivo"]()
    t = _cache.get("estudio")
    if t and time.time() - t[0] < 60:
        return t[1]
    try:
        urllib.request.urlopen(cfg()["fuentes"]["estudio"] + "/api/calendario", timeout=2).read(100)
        ok = True
    except Exception:  # noqa: BLE001
        ok = False
    _cache["estudio"] = (time.time(), ok)
    return ok


def vista(semana=None):
    P = _pub()
    semana = semana or semana_siguiente()
    plan = leer_plan(semana)
    c = cfg()
    out = {"semana": semana, "dias": [{"id": DIAS[d.weekday()], "fecha": d.isoformat(), "nombre": fecha_larga(d)}
                                      for d in dias_semana(semana)],
           "ahora": DEP["ahora"]().isoformat(timespec="minutes"), "plan": None, "canales": c["canales"],
           "alertas": [], "totales_red": {}, "totales_tipo": {}, "mezcla": {}, "mezcla_objetivo": c["mezcla_objetivo"],
           "semana_anterior": semana_de(dias_semana(semana)[0] - dt.timedelta(days=7)),
           "semana_siguiente": semana_de(dias_semana(semana)[0] + dt.timedelta(days=7)), "editor": "/",
           "parrillas": list(c["parrillas"])}
    try:
        P.espejo_envios()
    except Exception:  # noqa: BLE001
        pass
    cola = {it["id"]: it for it in (P.COLA.listar(1000) if P.COLA else [])}
    todos_clips = {x["id"]: x for x in clips()}
    if plan:
        for s in plan["slots"]:
            s["envios"] = {}
            s["bloqueo"] = motivo_bloqueo(s) if s.get("estado") not in ("aprobado", "hecho", "ensayo", "en_estudio") else s.get("bloqueo", "")
            if s.get("pieza"):
                p = P.pieza_de(s["pieza"]) or {}
                s["mini"] = f"/planificador/mini/{s['pieza']}"
                s["estado_pieza"] = p.get("estado")
                s["consentimiento"] = bool(p.get("requiere_consentimiento")) and not p.get("consentimiento_ok")
                s["datos_campos"] = {k: v for k, v in ((p.get("plan_job") or {}).get("values") or {}).items()
                                     if isinstance(v, str) and not k.startswith(("foto", "qr", "url"))}
                s["pendientes"] = list(p.get("datos_pendientes") or s.get("pendientes") or [])
                for r, e in (p.get("envios") or {}).items():
                    s["envios"][r] = {"estado": e.get("estado"), "error": e.get("error", ""), "ensayo": e.get("ensayo")}
            elif s.get("clip"):
                s["mini"] = f"/planificador/mini_clip/{s['clip']}" if (DEP["trabajos"] / s["clip"] / "img" / "01.png").exists() else ""
                if s["canal"] == "tiktok":
                    tk = estado_tiktok(s["clip"])
                    en_cal = todos_clips.get(s["clip"], {}).get("en_calendario")
                    s["envios"]["tiktok"] = {"estado": tk["estado"] or ("en_calendario" if en_cal else
                                                                        ("ensayo_ok" if s.get("estado") == "ensayo" else "")),
                                             "error": ""}
                for cid in s.get("cola_ids") or []:
                    for e in (cola.get(cid) or {}).get("envios", []):
                        s["envios"][e["red"]] = {"estado": e["estado"], "error": e.get("ultimo_error", ""),
                                                 "ensayo": bool(cola[cid]["ensayo"])}
            for r in s.get("redes", {}):
                if r == "tiktok" and s.get("clip") or s.get("pieza") or (s["canal"] == "reel" and s.get("clip")):
                    out["totales_red"][r] = out["totales_red"].get(r, 0) + 1
            if s.get("tipo"):
                out["totales_tipo"][s["tipo"]] = out["totales_tipo"].get(s["tipo"], 0) + 1
                cat = s.get("categoria")
                if cat:
                    out["mezcla"][cat] = out["mezcla"].get(cat, 0) + 1
        out["plan"] = plan
        huecos = [s for s in plan["slots"] if s.get("estado") == "hueco"]
        if huecos:
            out["alertas"].append(f"{len(huecos)} hueco(s) sin contenido: " + ", ".join(f"{s['dia']} {s['hora']} {s['canal']}" for s in huecos[:8]))
        pend = [s for s in plan["slots"] if s.get("pendientes")]
        if pend:
            out["alertas"].append(f"{len(pend)} tarjeta(s) con [PENDIENTE]: complétalas en «Datos» (bloquean solo ese hueco)")
        out["alertas"] += plan.get("avisos") or []
        total = sum(out["mezcla"].values()) or 1
        out["mezcla"] = {k: round(100 * v / total) for k, v in out["mezcla"].items()}
        for k, obj in c["mezcla_objetivo"].items():
            if abs(out["mezcla"].get(k, 0) - obj) >= 12:
                out["alertas"].append(f"mezcla: {k} va en {out['mezcla'].get(k, 0)} % (objetivo {obj} %)")
    # reservas y conexiones
    libres = sum(1 for x in todos_clips.values() if not x["tiktok_usado"])
    if libres < c["reserva"]["clips"]:
        out["alertas"].append(f"reserva baja: {libres} clips sin usar en TikTok (mínimo {c['reserva']['clips']}): renderiza más en el Estudio")
    banco = len(c["textos"]["evergreen"])
    recientes = set()                      # evergreen usados en esta semana y las 3 anteriores
    for k in range(4):
        pl = leer_plan(semana_de(dias_semana(semana)[0] - dt.timedelta(days=7 * k))) or {}
        recientes |= {x.get("ref") for x in pl.get("slots", []) if str(x.get("ref") or "").startswith("evergreen:")}
    restan = banco - len(recientes)
    if restan < c["reserva"]["carruseles_evergreen"]:
        out["alertas"].append(f"reserva evergreen: quedan {restan} carruseles sin repetir en el ciclo (mínimo "
                              f"{c['reserva']['carruseles_evergreen']}): agrega textos en planificador.json → textos.evergreen")
    aj = P.COLA.ajustes_publicos() if P.COLA else {}
    if not aj.get("nube_configurada"):
        out["alertas"].append("nube sin configurar: Instagram, Facebook y Telegram no saldrán solos (Ajustes de la cola)")
    try:
        if not P.estado_facebook().get("sesion"):
            out["alertas"].append("falta sesión de Facebook en el bot del Estudio (solo importa para la ruta navegador)")
        wa = P.estado_whatsapp()
        if not wa.get("grupo"):
            out["alertas"].append("WhatsApp: falta elegir el grupo de destino (Publicaciones → Grupo de destino)")
        elif not wa.get("sesion"):
            out["alertas"].append("WhatsApp: el bot no tiene sesión vinculada")
    except Exception:  # noqa: BLE001
        pass
    if not _estudio_vivo():
        out["alertas"].append("el Estudio TikTok (:8778) no responde: «Aprobar semana» no podrá agregar los TikTok")
    out["clips_libres"] = libres
    return out


# ====================================================================== miniaturas y HTTP (lo llama publicaciones_admin)
def miniatura(origen, clave):
    from PIL import Image
    d = carpeta() / "_mini"
    d.mkdir(exist_ok=True)
    destino = d / f"{clave}.jpg"
    if not destino.exists() or destino.stat().st_mtime < origen.stat().st_mtime:
        im = Image.open(origen).convert("RGB")
        im.thumbnail((260, 460))
        im.save(destino, "JPEG", quality=82)
    return destino.read_bytes()


def http_get(h, ruta):
    """GET de /planificador… · h = el Handler de publicaciones_admin. True si lo atendió."""
    from urllib.parse import parse_qs, urlsplit
    q = parse_qs(urlsplit(h.path).query)
    if ruta == "/planificador":
        datos = PAGINA.read_bytes()
        h.send_response(200)
        h.send_header("Content-Type", "text/html; charset=utf-8")
        h.send_header("Content-Length", str(len(datos)))
        h.end_headers()
        h.wfile.write(datos)
        return True
    if ruta == "/api/planificador":
        try:
            h._json(vista((q.get("semana") or [None])[0]))
        except (ValueError, LookupError) as e:
            h._json({"error": str(e)}, 400)
        return True
    if ruta.startswith("/planificador/mini/") or ruta.startswith("/planificador/mini_clip/"):
        nombre = pathlib.Path(ruta.rsplit("/", 1)[-1]).name
        origen = (DEP["trabajos"] / nombre / "img" / "01.png") if "/mini_clip/" in ruta else (_pub().OUT / f"{nombre}.png")
        if not origen.exists():
            h._json({"error": "no existe"}, 404)
            return True
        datos = miniatura(origen, ("clip_" if "/mini_clip/" in ruta else "") + nombre)
        h.send_response(200)
        h.send_header("Content-Type", "image/jpeg")
        h.send_header("Content-Length", str(len(datos)))
        h.send_header("Cache-Control", "no-store")
        h.end_headers()
        h.wfile.write(datos)
        return True
    return False


def http_post(ruta, d):
    """POST /api/planificador/<acción> → dict (los errores suben como ValueError/LookupError)."""
    accion = ruta.rsplit("/", 1)[-1]
    sem = d.get("semana")
    if accion == "proponer":
        proponer(sem, d.get("parrilla") or None, sin_ia=bool(d.get("sin_ia")))
    elif accion == "aprobar":
        r = aprobar_semana(sem, ensayo=bool(d.get("ensayo")))
        return {"ok": True, "resultado": r, **vista(sem)}
    elif accion == "mover":
        mover(sem, d.get("id"), d.get("dia"), d.get("hora"), d.get("a_slot"))
    elif accion == "quitar":
        quitar(sem, d.get("id"))
    elif accion == "cambiar":
        cambiar(sem, d.get("id"), descartar=True, contenido=d.get("contenido") or None)
    elif accion == "regenerar":
        cambiar(sem, d.get("id"), descartar=False)
    elif accion == "datos":
        datos(sem, d.get("id"), d.get("valores") or {})
    elif accion == "hecho":
        hecho(sem, d.get("id"))
    else:
        raise LookupError("acción desconocida")
    return {"ok": True, **vista(sem)}


def iniciar_auto():
    """Hilo: cada domingo a la hora de auto propone la semana siguiente (una vez; nunca aprueba)."""
    def bucle():
        while True:
            try:
                a = cfg().get("auto") or {}
                ahora = DEP["ahora"]()
                if a.get("activo") and DIAS[ahora.weekday()] == a.get("dia", "dom") and ahora.strftime("%H:%M") >= a.get("hora", "18:00"):
                    sem = semana_siguiente(ahora)
                    if not leer_plan(sem):
                        registrar(f"auto: propongo {sem}")
                        proponer(sem)
            except Exception as e:  # noqa: BLE001
                try:
                    registrar(f"auto falló: {type(e).__name__}: {e}")
                except OSError:
                    pass
            time.sleep(300)
    threading.Thread(target=bucle, daemon=True, name="planificador-auto").start()


# ====================================================================== prueba (todo simulado)
def prueba():
    """Firestore, Estudio, clips, episodios, render e IA falsos; Publicaciones y la cola de verdad en carpetas temporales
    (sin BD de procesos, sin trabajador): nada sale a ninguna red."""
    import tempfile
    from PIL import Image
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="planificador_prueba_"))
    import encuestas as ENC
    ENC.DIR = tmp / "encuestas"                                  # la prueba no toca el registro real de encuestas
    ENC.DIR.mkdir(parents=True, exist_ok=True)
    import publicaciones_admin as A
    A.BDE = None
    A.configurar(tmp / "rotacion")
    tt = tmp / "tt" / "trabajos"
    A.TRABAJOS_TT = tt
    A.WA_SALIDA = tmp / "whatsapp"
    A.WA_CONFIG = tmp / "whatsapp.json"
    A.TIKTOK = tmp / "tt"
    guardar(A.WA_CONFIG, {"grupo": "Grupo de prueba"})
    enlazar(A)
    A.iniciar_cola(hilo=False)
    pub = tmp / "publicar"
    reloj = [dt.datetime(2026, 11, 29, 19, 0)]                 # domingo: se planea la 2026-W49 (30 nov – 6 dic)
    secciones = ["Mesa Principal", "Entremeses", "Mesa Principal", "Dessert"]
    for i in range(14):
        d = tt / f"rol_2026-01-0{i % 9 + 1}_s{i}__01__01"
        (d / "img").mkdir(parents=True)
        (d / "video.mp4").write_bytes(b"\0")
        Image.new("RGB", (360, 640), "#28203B").save(d / "img" / "01.png")
        guardar(d / "momento.json", {"titulo_tiktok": f"Clip {i}", "serie": "Serie X", "sesion": f"s{i}", "episodio": "01",
                                     "descripcion": "Un momento de la mesa.", "duracion": 20 if i == 3 else 35,
                                     "puntaje_total": i, "revisado": i % 2 == 0})
        guardar(pub / f"s{i}" / "01" / "ficha.json", {"seccion": secciones[i % 4]})
        if i != 5:
            guardar(d / "drive_video.json", {"drive_rel": f"tiktok/{d.name}.mp4"})
    fijo = sorted(p.name for p in tt.iterdir())[0]
    guardar(tmp / "calendario.json", {"items": [{"id": fijo, "fecha": "2026-11-30T11:00", "redes": ["tiktok", "facebook"]}]})
    llamadas = {"estudio": [], "render": 0, "ia": 0}

    def render(jobs, carpeta_jobs):
        llamadas["render"] += len(jobs)
        for j in jobs:
            w, h = (1080, 1920) if "historia" in j["template"] else (1080, 1350)
            Image.new("RGB", (w, h), "#55C4BF").save(j["output"])

    def ia(textos):
        llamadas["ia"] += 1
        k = list(textos)
        return {k[0]: "Construimos mundos en comunidad y te esperamos en la mesa con ganas de imaginar.",
                **({k[1]: "Ven el 5 de diciembre!!!"} if len(k) > 1 else {})}           # la segunda trae cifras: se descarta

    fs = [{"id": "m1", "titulo": "La cripta", "sistema": "Cthulhu", "fecha": "2026-12-04T23:00:00Z", "cupos": "5",
           "inscritos": "2", "gmNombre": "Ana", "lugar": "Tag Tabú", "estado": "abierta"},
          {"id": "m2", "titulo": "Sin lugar", "sistema": "D&D", "fecha": "2026-12-10T23:00:00Z", "cupos": "4", "estado": "abierta"},
          {"id": "m3", "titulo": "PRUEBA · x", "fecha": "2026-12-02T23:00:00Z"},
          {"id": "m4", "titulo": "Cancelada", "fecha": "2026-12-02T23:00:00Z", "estado": "cancelada"}]
    DEP.update(ahora=lambda: reloj[0], trabajos=tt, calendario=tmp / "calendario.json", publicar=pub,
               mesas_local=tmp / "mesas.json", firestore=lambda: fs, render=render, ia=ia, estudio_vivo=lambda: True,
               episodios=lambda dias: [{"ref": "ep:s1:03", "titulo": "Serie 3: Algo", "serie": "Serie", "numero": "3",
                                        "seccion": "Mesa Principal", "resumen": "Resumen.", "url": "", "fecha": "2026-11-27"}],
               estudio_post=lambda r, d: llamadas["estudio"].append((r, d)) or {"ok": True, "agregados": [[d["ids"][0], d["fechas"][0]]]})
    # material aprobado (consentimiento confirmado) y otro sin consentimiento
    png = tmp / "m.png"
    Image.new("RGB", (1080, 1350), "#EA6077").save(png)
    m_ok = A.nueva_pieza(png.read_bytes(), "Así se vivió la mesa.", "Crónica", tipo="material", prefijo="material",
                         extra={"tipo_registro": "material", "requiere_consentimiento": True, "consentimiento_ok": True,
                                "consentimiento": "solo_manos"})
    A.nueva_pieza(png.read_bytes(), "Sin permiso.", "Otra", tipo="material", prefijo="material",
                  extra={"tipo_registro": "material", "requiere_consentimiento": True, "consentimiento_ok": False})

    plan = proponer("2026-W49")
    S = {s["id"]: s for s in plan["slots"]}
    sab = [s for s in plan["slots"] if s["dia"] == "sab"]
    assert sab and all(s["canal"] not in CANALES_FEED for s in sab), "el sábado no lleva feed"
    tik = [s for s in plan["slots"] if s["canal"] == "tiktok" and s.get("clip")]
    assert len({s["clip"] for s in tik}) == len(tik), "un clip no se repite en TikTok"
    f = next(s for s in tik if s.get("fijo"))
    assert f["clip"] == fijo and f["fecha"] == "2026-11-30T11:00", f
    lun = S["1130-1915-tiktok"]
    assert lun.get("clip") == S["1130-1900-reel"].get("clip") or "uso otro" in " ".join(lun.get("avisos", [])), (lun, S["1130-1900-reel"])
    assert S["1130-1900-reel"]["tipo"] == "clip" and any("respaldo" in a for a in S["1130-1900-reel"]["avisos"]), \
        "crónica en Reel sin material de video → clip"
    assert S["1206-1800-feed"].get("pieza") == m_ok, "la crónica del domingo usa el material con consentimiento"
    # embudo: −3 cupos (1 dic, historia) y −1 recordatorio (3 dic, difusión) para La cripta (vie 4 dic 18:00)
    cupos = [s for s in plan["slots"] if s.get("tipo") == "mesa_cupos"]
    assert cupos and cupos[0]["fecha"][:10] == "2026-12-01" and "Quedan 3 cupos" in cupos[0]["texto"], cupos
    rec = [s for s in plan["slots"] if s.get("tipo") == "mesa_recordatorio"]
    assert rec and rec[0]["fecha"][:10] == "2026-12-03" and "whatsapp_estado" in rec[0]["redes"], rec
    an = [s for s in plan["slots"] if s.get("tipo") in ("mesa_anuncio", "mesa_nueva")]
    assert any(s.get("mesa") == "fs:m2" and s["pendientes"] for s in an), "la mesa sin lugar queda con [PENDIENTE]"
    assert not any("PRUEBA" in (s.get("titulo") or "") or "Cancelada" == s.get("titulo") for s in plan["slots"])
    vie20 = S.get("1204-2000-historias")
    assert vie20 and vie20["estado"] in ("sin_contenido",) or (vie20 or {}).get("tipo") == "mesa_cupos", vie20
    for s in plan["slots"]:
        t = s.get("texto") or ""
        assert len(re.findall(r"#\w+", t)) <= 5, ("más de 5 hashtags", s["id"], t)
    p_fb = next(A.pieza_de(s["pieza"]) for s in plan["slots"] if s.get("pieza") and "telegram" in s["redes"])
    tpr = p_fb["textos_por_red"]
    assert "?src=tg" in tpr["telegram"] and "?src=wa" in tpr["whatsapp_canal"], tpr
    assert llamadas["ia"] == 1 and plan["ia_textos"] == 1, plan["ia_textos"]
    assert (A.OUT / f"{rec[0]['pieza']}.historia.png").exists(), "difusión con estado lleva versión 9:16"
    clip_txt = next(s["texto"] for s in tik if not s.get("fijo"))
    assert cfg()["cta_clip"] in clip_txt and ("Mesa Principal" in clip_txt or "Entremés" in clip_txt or "Postre" in clip_txt)
    # vista
    v = vista("2026-W49")
    assert v["totales_red"].get("tiktok") and v["totales_red"].get("instagram") and v["mezcla"], v["totales_red"]
    assert any("PENDIENTE" in a for a in v["alertas"])
    # ensayo de la semana: todo en ensayo, el Estudio no se toca
    r = aprobar_semana("2026-W49", ensayo=True)
    assert r["aprobados"] and not llamadas["estudio"], r
    items = A.COLA.listar(1000)
    assert items and all(it["ensayo"] for it in items), "en ensayo todo va como ensayo"
    # aprobar de verdad: [PENDIENTE] y el clip sin Drive bloquean SOLO su hueco
    r = aprobar_semana("2026-W49")
    bloq = {b["id"]: b["motivo"] for b in r["bloqueados"]}
    assert any("faltan datos" in m for m in bloq.values()), bloq
    assert len(llamadas["estudio"]) == len([s for s in tik if not s.get("fijo") and s["id"] not in bloq])
    assert all(d["redes"] == ["tiktok"] and d["ids"][0] != fijo for _, d in llamadas["estudio"])
    plan = leer_plan("2026-W49")
    reel = next(s for s in plan["slots"] if s["canal"] == "reel" and s.get("estado") == "aprobado")
    it = next(x for x in A.COLA.listar(1000) if x["id"] == reel["cola_ids"][0])
    assert it["tipo"] == "video" and not it["ensayo"] and it["publicar_en"] == reel["fecha"], it
    hist = next(s for s in plan["slots"] if s["canal"] == "historias" and s.get("estado") == "aprobado")
    p = A.pieza_de(hist["pieza"])
    assert p["estado"] == "aprobada" and p["publicar_en"] == hist["fecha"] and p["rutas"]["instagram"] == "compartir", p
    # datos: completar el [PENDIENTE] desbloquea ese hueco
    sid = next(i for i, m in bloq.items() if "faltan datos" in m)
    s = next(x for x in plan["slots"] if x["id"] == sid)
    claves = [k for k, x in A.pieza_de(s["pieza"])["plan_job"]["values"].items() if "[PENDIENTE" in str(x)]
    datos("2026-W49", sid, {k: "Tag Tabú" for k in claves})
    assert not A.motivo_no_aprobable(A.pieza_de(s["pieza"])), A.motivo_no_aprobable(A.pieza_de(s["pieza"]))
    # mover una historia aprobada: se desaprueba y sale de la cola
    mover("2026-W49", hist["id"], "jue", "15:30")
    s2 = next(x for x in leer_plan("2026-W49")["slots"] if x["id"] == hist["id"])
    assert s2["estado"] == "propuesto" and s2["fecha"] == "2026-12-03T15:30" and A.pieza_de(hist["pieza"])["estado"] == "pendiente_aprobacion"
    try:
        mover("2026-W49", next(x["id"] for x in plan["slots"] if x["canal"] == "feed"), "sab", "10:00")
        raise AssertionError("el sábado no debe aceptar feed")
    except ValueError:
        pass
    # cambiar y quitar
    feed = next(x for x in leer_plan("2026-W49")["slots"] if x["canal"] == "difusion" and x.get("pieza"))
    viejo = feed["pieza"]
    cambiar("2026-W49", feed["id"])
    nuevo = next(x for x in leer_plan("2026-W49")["slots"] if x["id"] == feed["id"])
    assert A.pieza_de(viejo) is None and (nuevo.get("pieza") != viejo or nuevo["estado"] == "hueco"), nuevo
    quitar("2026-W49", feed["id"])
    assert next(x for x in leer_plan("2026-W49")["slots"] if x["id"] == feed["id"])["estado"] == "quitado"
    # re-proponer conserva lo aprobado y los TikTok ya en el Estudio
    apro = {x["id"] for x in leer_plan("2026-W49")["slots"] if x["estado"] == "aprobado"}
    plan2 = proponer("2026-W49")
    assert apro <= {x["id"] for x in plan2["slots"] if x["estado"] == "aprobado"}
    # mínima viable: sin clips libres, sin mesas ni material
    DEP["firestore"] = lambda: []
    guardar(tmp / "calendario.json", {"items": [{"id": p.name, "fecha": "2026-11-01T11:00"} for p in tt.iterdir()]})
    A.cambiar_pieza(m_ok, plan_semana="2026-W49")
    p3 = proponer("2026-W50")
    assert p3["parrilla"] == "minima", p3["parrilla"]
    assert any("reserva baja" in a for a in vista("2026-W50")["alertas"])
    print(f"PRUEBA OK · {len(plan['slots'])} huecos W49 · {llamadas['render']} renders simulados · "
          f"{len(llamadas['estudio'])} TikTok al Estudio (simulado) · {tmp}")


# ====================================================================== CLI
def main(argv):
    import argparse
    ap = argparse.ArgumentParser(description="Planificador semanal de Tazón para Dos")
    ap.add_argument("accion", nargs="?", choices=["proponer", "vista", "aprobar"])
    ap.add_argument("--semana")
    ap.add_argument("--parrilla")
    ap.add_argument("--sin-ia", action="store_true")
    ap.add_argument("--ensayo", action="store_true")
    ap.add_argument("--salida", help="carpeta de piezas (como publicaciones_admin --salida)")
    ap.add_argument("--servidor", default="http://127.0.0.1:8790")
    ap.add_argument("--prueba", action="store_true")
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    if a.prueba:
        prueba()
        return 0
    if a.accion == "aprobar":
        req = urllib.request.Request(a.servidor + "/api/planificador/aprobar", method="POST",
                                     data=json.dumps({"semana": a.semana, "ensayo": a.ensayo}).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=600) as r:
            print(json.dumps(json.loads(r.read())["resultado"], ensure_ascii=False, indent=1))
        return 0
    P = _pub()
    P.configurar(a.salida)
    if a.accion == "proponer":
        plan = proponer(a.semana, a.parrilla, sin_ia=a.sin_ia)
    elif a.accion == "vista":
        plan = leer_plan(a.semana or semana_siguiente()) or {"slots": [], "semana": a.semana}
    else:
        print(__doc__)
        return 0
    print(f"Semana {plan.get('semana')} · parrilla {plan.get('parrilla')}")
    for s in plan["slots"]:
        print(f"  {s['dia']} {s['hora']}  {s['canal']:12s} {str(s.get('tipo') or s['estado']):18s} "
              f"{(s.get('titulo') or '')[:50]}" + (f"  ⚠ {'; '.join(s['pendientes'])}" if s.get("pendientes") else ""))
    for x in plan.get("avisos") or []:
        print("  aviso:", x)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
