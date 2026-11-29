r"""Bot de WhatsApp Web de Tazón para Dos (lo usan los botones de Publicaciones :8790; no depende de Claude).

Chrome PROPIO del bot de WhatsApp: perfil marca\.whatsapp_navegador, puerto 9350 (separado del Chrome de TikTok/Facebook,
así las subidas de TikTok no lo cierran). La sesión queda guardada en ese perfil: se vincula UNA vez.

  python -I whatsapp_web.py --login        abre WhatsApp Web y espera (15 min) a que la persona vincule:
                                            QR, o «Vincular con el número de teléfono» (código de 8 letras en el celular)
  python -I whatsapp_web.py --chats        lista los chats y grupos (para elegir el destino)
  python -I whatsapp_web.py --pieza ID [--chat "Nombre exacto"] [--ensayo]
                                            publica la pieza de Publicaciones (salida\rotacion\ID.png + ID.txt) como FOTO
                                            con su texto en el chat/grupo (por defecto el de tools\whatsapp.json)
Estado: salida\whatsapp\sesion.json, chats.json; resultado en estado.json → pieza["whatsapp"]; pantallazos en
salida\whatsapp\. Los selectores de WhatsApp Web pueden cambiar: si falla, mira el pantallazo y ajusta aquí.
"""
import argparse, json, os, re, subprocess, sys, time, urllib.request
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
PERFIL = ROOT / ".whatsapp_navegador"
PUERTO = 9350
SALIDA = ROOT / "salida" / "whatsapp"
ROTACION = ROOT / "salida" / "rotacion"
CONFIG = ROOT / "tools" / "whatsapp.json"
URL = "https://web.whatsapp.com/"
LISTA = "#pane-side"
SALIDA.mkdir(parents=True, exist_ok=True)


def log(t):
    print(t, flush=True)


def escucha():
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{PUERTO}/json/version", timeout=2)
        return True
    except OSError:
        return False


def abrir_chrome(pw):
    if not escucha():
        exe = next((x for x in [os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
                                os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
                                os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe")]
                    if os.path.exists(x)), None)
        if not exe:
            sys.exit("No encuentro Google Chrome instalado")
        PERFIL.mkdir(exist_ok=True)
        subprocess.Popen([exe, f"--remote-debugging-port={PUERTO}", f"--user-data-dir={PERFIL}", "--no-first-run",
                          "--no-default-browser-check", "--window-size=1300,950", URL],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=0x00000200 | 0x00000008)   # grupo propio + DETACHED: sigue abierto al terminar
        for _ in range(60):
            if escucha():
                break
            time.sleep(0.5)
        else:
            sys.exit(f"Chrome no abrió el puerto {PUERTO}")
    b = pw.chromium.connect_over_cdp(f"http://127.0.0.1:{PUERTO}")
    return b, b.contexts[0]


def pagina_wa(ctx):
    for p in ctx.pages:
        if "web.whatsapp.com" in p.url:
            p.bring_to_front()
            return p
    p = ctx.new_page()
    p.goto(URL, wait_until="domcontentloaded", timeout=90000)
    return p


def con_sesion(pg, seg):
    t0 = time.time()
    while time.time() - t0 < seg:
        if pg.locator(LISTA).count():
            return True
        pg.wait_for_timeout(2000)
    return False


def foto(pg, nombre):
    p = SALIDA / f"{time.strftime('%Y%m%d_%H%M%S')}_{nombre}.png"
    pg.screenshot(path=str(p))
    return str(p)


def guardar_sesion(ok):
    (SALIDA / "sesion.json").write_text(json.dumps({"ok": ok, "fecha": time.strftime("%Y-%m-%d %H:%M:%S")}),
                                        encoding="utf-8")


def anotar_pieza(pid, datos):
    ruta = ROTACION / "estado.json"
    est = json.loads(ruta.read_text(encoding="utf-8"))
    for c in est["cola"]:
        if c["id"] == pid:
            c["whatsapp"] = {**(c.get("whatsapp") or {}), **datos}
            if datos.get("estado") == "enviada":
                c["estado"] = "enviada_whatsapp"
    ruta.write_text(json.dumps(est, ensure_ascii=False, indent=2), encoding="utf-8")


def chats(pg):
    nombres = pg.locator(f"{LISTA} span[title]").evaluate_all("els => els.map(e => e.title)")
    # los span[title] incluyen también la vista previa del último mensaje: WhatsApp la envuelve en marcas de
    # dirección (U+202A…U+202C) y suele traer saltos de línea; los nombres de chats/grupos no.
    lista = [n.strip() for n in dict.fromkeys(nombres)
             if n.strip() and not n.startswith("‪") and "\n" not in n and len(n) <= 80]
    (SALIDA / "chats.json").write_text(json.dumps({"fecha": time.strftime("%Y-%m-%d %H:%M:%S"), "chats": lista},
                                                  ensure_ascii=False, indent=1), encoding="utf-8")
    return lista


def jpg_de(png):
    """WhatsApp trata un PNG pegado como sticker; se envía un JPG por el adjunto de «Fotos y videos»."""
    from PIL import Image
    destino = SALIDA / (Path(png).stem + ".jpg")
    Image.open(png).convert("RGB").save(destino, quality=92)
    return destino


TRABAJOS = Path(r"D:\TAZON_PARA_DOS\podcast\tiktok\trabajos")
VIDEOS_WA = SALIDA / "videos"
REGISTRO_VIDEOS = SALIDA / "videos.json"


def copia_whatsapp(clip, origen=None):
    """Copia liviana del video del clip para WhatsApp (720x1280, ~2 Mb/s, AAC 96k → unos 6–12 MB): WhatsApp recorta o
    rechaza videos pesados. Se codifica con la tarjeta de video (NVENC) y, si falla, con la CPU.
    origen: otro MP4 (p. ej. la pieza de video de Publicaciones, salida\\rotacion\\<id>.mp4)."""
    import subprocess
    origen = Path(origen) if origen else TRABAJOS / clip / "video.mp4"
    if not origen.exists():
        raise RuntimeError(f"el clip {clip} no tiene video.mp4")
    VIDEOS_WA.mkdir(parents=True, exist_ok=True)
    destino = VIDEOS_WA / f"{clip}.mp4"
    if destino.exists() and destino.stat().st_mtime >= origen.stat().st_mtime:
        return destino
    base = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(origen), "-vf", "scale=720:1280",
            "-r", "30", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", "-pix_fmt", "yuv420p"]
    for cod in (["-c:v", "h264_nvenc", "-preset", "p5", "-b:v", "1800k", "-maxrate", "2500k", "-bufsize", "5000k"],
                ["-c:v", "libx264", "-preset", "veryfast", "-b:v", "1800k", "-maxrate", "2500k", "-bufsize", "5000k"]):
        r = subprocess.run(base + cod + [str(destino)], capture_output=True, text=True, creationflags=0x08000000)
        if r.returncode == 0 and destino.exists():
            return destino
    raise RuntimeError("no pude preparar la copia del video para WhatsApp: " + (r.stderr or "")[-300:])


def anotar_video(clip, datos):
    reg = json.loads(REGISTRO_VIDEOS.read_text(encoding="utf-8")) if REGISTRO_VIDEOS.exists() else {}
    reg[clip] = {**reg.get(clip, {}), **datos}
    REGISTRO_VIDEOS.write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")


def clic(loc):
    """Clic por JavaScript: WhatsApp Web pone capas transparentes que roban el clic del ratón."""
    loc.evaluate("e => e.click()")


def limpiar(pg):
    """Cierra un editor de fotos o diálogo que haya quedado abierto (descartando lo no enviado)."""
    for _ in range(4):
        editor = pg.locator("[aria-label*='seleccionado'], [aria-label*='selected']")
        dialogo = pg.get_by_role("button", name=re.compile(r"^(Descartar|Discard)$"))
        if dialogo.count():
            clic(dialogo.first)
        elif editor.count():
            cerrar = pg.locator("button[aria-label='Cerrar'], button[aria-label='Close']")
            # el «Cerrar» del editor es el que está más a la izquierda dentro del panel del chat
            idx = pg.evaluate("""() => { const bs = [...document.querySelectorAll("button[aria-label='Cerrar'],button[aria-label='Close']")];
                let m = -1, x = 1e9; bs.forEach((b, i) => { const r = b.getBoundingClientRect();
                if (r.width && r.x > innerWidth * 0.3 && r.x < x) { x = r.x; m = i; } }); return m; }""")
            if idx < 0:
                break
            clic(cerrar.nth(idx))
        else:
            break
        pg.wait_for_timeout(1200)
    pg.keyboard.press("Escape")


def abrir_chat(pg, chat):
    limpiar(pg)
    # caja de búsqueda: hoy es un <input>; su aria-label desaparece cuando ya tiene texto (se busca por tipo)
    busc = pg.locator("#side input[type='text'], input[role='textbox'], #side div[contenteditable='true']").first
    if busc.evaluate("e => e.tagName") == "INPUT":
        busc.fill("")
        busc.press_sequentially(chat, delay=30)
    else:
        clic(busc)
        pg.keyboard.press("Control+A")
        pg.keyboard.type(chat, delay=30)
    pg.wait_for_timeout(2500)
    # OJO comunidades: el nombre de la comunidad sale también como etiqueta encima de sus grupos. Se elige la fila
    # cuyo ÚNICO título (sin contar la vista previa del mensaje) es exactamente el chat buscado.
    idx = pg.evaluate("""(chat) => {
        const filas = [...document.querySelectorAll('#pane-side [role=listitem], #pane-side [role=row]')];
        return filas.findIndex(f => {
            const t = [...f.querySelectorAll('span[title]')].map(s => s.title.trim())
                .filter(x => x && !x.startsWith('\\u202a') && !x.includes('\\n'));
            return t.length === 1 && t[0] === chat;
        });
    }""", chat)
    if idx < 0:
        raise RuntimeError(f"no encuentro el chat «{chat}»: {foto(pg, 'sin_chat')}")
    fila = pg.locator("#pane-side [role=listitem], #pane-side [role=row]").nth(idx)
    fila.locator("span[title]").first.click(force=True)
    pg.wait_for_timeout(2500)
    # comprobación de seguridad: la caja de mensaje dice «Escribir un mensaje para el grupo <nombre>». Es la prueba
    # fiable (en la cabecera de un grupo de comunidad también sale el nombre de la comunidad). Si no cuadra, NO se envía.
    caja = pg.locator("footer div[contenteditable='true']").first
    etiqueta = (caja.get_attribute("aria-label") or "") if caja.count() else ""
    titulo = pg.locator("#main header span[title], #main header span[dir='auto']").first
    cabecera = (titulo.get_attribute("title") or titulo.inner_text() or "").strip() if titulo.count() else ""
    if not ((chat in etiqueta) if etiqueta else (cabecera == chat)):
        raise RuntimeError(f"se abrió otro chat («{etiqueta or cabecera}») en vez de «{chat}»; no envío nada: "
                           + foto(pg, "chat_equivocado"))
    return caja


def escribir(pg, texto):
    lineas = texto.split("\n")
    for k, ln in enumerate(lineas):
        pg.keyboard.type(ln, delay=3)
        if k < len(lineas) - 1:
            pg.keyboard.press("Shift+Enter")


def enviar_texto(pg, chat, texto, ensayo):
    """Solo el mensaje (p. ej. con el enlace del TikTok): WhatsApp arma la vista previa del enlace antes de enviar."""
    caja = abrir_chat(pg, chat)
    clic(caja)
    escribir(pg, texto)
    pg.wait_for_timeout(6000)   # tiempo para que cargue la vista previa del enlace (miniatura del TikTok)
    p = foto(pg, "listo_texto")
    if ensayo:   # borrar lo escrito: no queda borrador en el chat
        clic(caja)
        pg.keyboard.press("Control+A")
        pg.keyboard.press("Delete")
        return {"estado": "ensayo_ok", "pantallazo": p, "nota": "solo el mensaje con el enlace (con vista previa)"}
    pg.keyboard.press("Enter")
    pg.wait_for_timeout(5000)
    return {"estado": "enviada", "pantallazo": foto(pg, "enviado_texto")}


def enviar(pg, chat, imagen, texto, ensayo):
    abrir_chat(pg, chat)
    adj = pg.locator("footer button[aria-label='Adjuntar'], footer [aria-label='Adjuntar'], footer [aria-label='Attach'], "
                     "footer [data-icon='plus'], footer [data-icon='plus-rounded'], footer [data-icon='clip']").first
    if not adj.count():
        raise RuntimeError("no encuentro el botón de adjuntar: " + foto(pg, "sin_adjuntar"))
    clic(adj)
    pg.wait_for_timeout(1500)
    # OJO: NO usar «el primer input[type=file] con image»: en un grupo ese es el de la FOTO DEL GRUPO (cabecera).
    # Se pulsa la opción «Fotos y videos» del menú y se carga el archivo en el selector que ESA opción abre.
    opcion = pg.get_by_text(re.compile(r"^\s*(Fotos y videos|Photos & videos)\s*$")).last
    if not opcion.count():
        raise RuntimeError("no encuentro «Fotos y videos» en el menú de adjuntar: " + foto(pg, "sin_fotos"))
    with pg.expect_file_chooser(timeout=15000) as fc:
        opcion.click(force=True)
    fc.value.set_files(str(imagen))
    # editor de fotos: botón «Enviar 1 seleccionado». (13-11-2026: esta versión no trae caja de pie de foto; si hay una
    # se usa, si no el mensaje va justo después de la foto, como mensaje aparte)
    enviar_foto = pg.locator("[aria-label^='Enviar'][aria-label*='seleccionado'], [aria-label^='Send'][aria-label*='selected']").last
    enviar_foto.wait_for(state="visible", timeout=120000)   # un video tarda más en cargarse
    pg.wait_for_timeout(1000)
    cands = pg.locator("div[contenteditable='true']")
    pie = next((cands.nth(i) for i in range(cands.count())
                if cands.nth(i).is_visible() and not cands.nth(i).evaluate("e => !!e.closest('footer, #side')")), None)
    if pie is not None and texto:
        clic(pie)
        escribir(pg, texto)
    p = foto(pg, "listo")
    if ensayo:
        limpiar(pg)   # descarta la foto sin enviar
        return {"estado": "ensayo_ok", "pantallazo": p,
                "nota": "mensaje como pie de foto" if pie is not None else "el mensaje irá aparte, justo después de la foto"}
    clic(enviar_foto)
    pg.wait_for_timeout(6000 if str(imagen).lower().endswith((".jpg", ".png")) else 20000)
    if pie is None and texto:
        caja = pg.locator("footer div[contenteditable='true']").first
        clic(caja)
        escribir(pg, texto)
        pg.wait_for_timeout(800)
        pg.keyboard.press("Enter")
        pg.wait_for_timeout(5000)
    return {"estado": "enviada", "pantallazo": foto(pg, "enviado")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--login", action="store_true")
    ap.add_argument("--chats", action="store_true")
    ap.add_argument("--pieza")
    ap.add_argument("--video", help="id de un clip del Estudio TikTok")
    ap.add_argument("--solo-enlace", action="store_true", help="con --video: envía solo el mensaje (con el enlace de TikTok)")
    ap.add_argument("--chat", action="append")
    ap.add_argument("--mensaje-archivo")
    ap.add_argument("--ensayo", action="store_true")
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b, ctx = abrir_chrome(pw)
        pg = pagina_wa(ctx)
        if a.login:
            log("Vincula WhatsApp en la ventana: QR o «Vincular con el número de teléfono»…")
            ok = con_sesion(pg, 900)
            guardar_sesion(ok)
            if ok:
                pg.wait_for_timeout(5000)
                log(f"SESION_OK · {len(chats(pg))} chats leídos")
            else:
                log("SIN_SESION")
            return 0 if ok else 2
        ok = con_sesion(pg, 90)
        guardar_sesion(ok)
        if not ok:
            if a.pieza:
                anotar_pieza(a.pieza, {"estado": "error", "fecha": datetime.now().isoformat(timespec="seconds"),
                                       "error": "WhatsApp no está vinculado: pulsa «Vincular WhatsApp» en Publicaciones"})
            log("SIN_SESION")
            return 2
        pg.wait_for_timeout(3000)
        if a.chats:
            log(json.dumps(chats(pg), ensure_ascii=False))
            return 0
        if a.video:
            por_defecto = (json.loads(CONFIG.read_text(encoding="utf-8")) if CONFIG.exists() else {}).get("grupo")
            grupos = [c for c in (a.chat or [por_defecto]) if c]
            ahora = datetime.now().isoformat(timespec="seconds")
            if not grupos:
                anotar_video(a.video, {"estado": "error", "fecha": ahora, "error": "falta elegir el grupo de destino"})
                return 2
            texto = Path(a.mensaje_archivo).read_text(encoding="utf-8").strip() if a.mensaje_archivo else ""
            anotar_video(a.video, {"estado": "enviando", "fecha": ahora, "chat": ", ".join(grupos), "error": "",
                                   "ensayo": a.ensayo})
            archivo = None
            if not a.solo_enlace:
                try:
                    archivo = copia_whatsapp(a.video)
                except Exception as e:  # noqa: BLE001
                    anotar_video(a.video, {"estado": "error", "error": str(e)[:400]})
                    return 1
            resultados = {}
            for chat in grupos:
                try:
                    resultados[chat] = (enviar_texto(pg, chat, texto, a.ensayo) if a.solo_enlace
                                        else enviar(pg, chat, archivo, texto, a.ensayo))
                except Exception as e:  # noqa: BLE001
                    resultados[chat] = {"estado": "error", "error": f"{type(e).__name__}: {e}"[:400]}
                    try:
                        limpiar(pg)
                    except Exception:
                        pass
            malos = {c: x for c, x in resultados.items() if x["estado"] == "error"}
            r = {"estado": "error" if malos else ("ensayo_ok" if a.ensayo else "enviada"), "grupos": resultados,
                 "error": " | ".join(f"{c}: {x['error']}" for c, x in malos.items()),
                 "modo": "enlace" if a.solo_enlace else "video",
                 "mb": round(archivo.stat().st_size / 1e6, 1) if archivo else 0}
            anotar_video(a.video, {**r, "fecha": datetime.now().isoformat(timespec="seconds"), "chat": ", ".join(grupos)})
            log(json.dumps(r, ensure_ascii=False))
            return 0 if not malos else 1
        if a.pieza:
            por_defecto = (json.loads(CONFIG.read_text(encoding="utf-8")) if CONFIG.exists() else {}).get("grupo")
            grupos = [c for c in (a.chat or [por_defecto]) if c]
            ahora = datetime.now().isoformat(timespec="seconds")
            if not grupos:
                anotar_pieza(a.pieza, {"estado": "error", "fecha": ahora, "error": "falta elegir el grupo de destino"})
                return 2
            png = ROTACION / f"{a.pieza}.png"
            fuente = Path(a.mensaje_archivo) if a.mensaje_archivo else ROTACION / f"{a.pieza}.txt"
            texto = fuente.read_text(encoding="utf-8").strip() if fuente.exists() else ""
            anotar_pieza(a.pieza, {"estado": "enviando", "fecha": ahora, "chat": ", ".join(grupos), "error": ""})
            # pieza de video (material de Drive): va el MP4 (copia liviana) con el texto de pie; si no, la imagen como JPG
            mp4 = ROTACION / f"{a.pieza}.mp4"
            imagen = copia_whatsapp(f"pieza_{a.pieza}", mp4) if mp4.exists() else jpg_de(png)
            resultados = {}
            for chat in grupos:
                try:
                    resultados[chat] = enviar(pg, chat, imagen, texto, a.ensayo)
                except Exception as e:  # noqa: BLE001
                    resultados[chat] = {"estado": "error", "error": f"{type(e).__name__}: {e}"[:400]}
                    try:
                        limpiar(pg)
                    except Exception:
                        pass
            malos = {c: x for c, x in resultados.items() if x["estado"] == "error"}
            buenos = [c for c, x in resultados.items() if x["estado"] != "error"]
            r = {"estado": "error" if malos else ("ensayo_ok" if a.ensayo else "enviada"),
                 "grupos": resultados, "error": " | ".join(f"{c}: {x['error']}" for c, x in malos.items()),
                 "nota": next((x.get("nota") for x in resultados.values() if x.get("nota")), "")}
            if malos and buenos:
                r["error"] = f"enviada a {', '.join(buenos)}; falló en " + r["error"]
            anotar_pieza(a.pieza, {**r, "fecha": datetime.now().isoformat(timespec="seconds"), "chat": ", ".join(grupos)})
            log(json.dumps(r, ensure_ascii=False))
            return 0 if not malos else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
