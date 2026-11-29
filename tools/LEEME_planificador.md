# Planificador semanal (todas las redes, aprobación por semana)

Página: **http://127.0.0.1:8790/planificador** (la sirve `tools/publicaciones_admin.py`). Código: `tools/planificador.py`.
Parrilla y textos: `tools/planificador.json`. Registro: `salida/planificador/registro.log`; planes: `salida/planificador/planes/<semana>.json`; memoria para no repetir: `salida/planificador/usados.json`.

## Cómo se usa

1. **Proponer** (o se propone solo cada domingo 18:00 la semana siguiente): llena cada hueco de la parrilla con la mejor fuente disponible y deja cada pieza *pendiente* en Publicaciones con `plan_semana` y `slot`.
2. Revisa la semana: columnas = días, filas = canales. Cada tarjeta muestra miniatura, redes (chips con su estado; ✋ = se comparte a mano), tipo, texto y avisos.
   - **Editar** abre la pieza en Publicaciones (texto por red, consentimiento…). **Datos** corrige los `[PENDIENTE: …]` de la imagen y los vuelve a generar (el mismo dato se cambia en el texto).
   - **Cambiar** = otra fuente; **Regenerar** = la siguiente variante; **Quitar**; **Mover** (día + hora) o arrastrar: sobre otra tarjeta del mismo formato las intercambia, sobre una celda la cambia de día.
3. **Ensayo de la semana**: todo a la cola como ensayo (nada se publica; el Estudio no se toca).
4. **Aprobar semana**: aprueba lo listo y lo agenda con su hora: piezas → cola (`aprobar` de Publicaciones, rutas por red); Reels de clips → cola tipo video (`video_rel`); TikTok → calendario del Estudio (`POST :8778/api/calendario/agregar`, redes `["tiktok"]`; lo ya programado allí no se toca). Lo que tenga `[PENDIENTE]`, falte consentimiento o un clip sin Drive queda bloqueado **solo en ese hueco**.

CLI: `python -I tools/planificador.py proponer --semana 2026-W49 [--parrilla minima] [--sin-ia]` · `vista --semana …` · `aprobar --semana … [--ensayo]` (pide al servidor :8790) · `--prueba` (todo simulado).

## Parrilla (`planificador.json`)

- `parrillas.intenso` (por defecto, de la investigación de exposición) y `parrillas.minima` (automática si hay menos de `minima_viable.clips_disponibles_menos_de` clips libres y no hay mesas ni material aprobado). Cada hueco: `dia`, `hora` (Bogotá), `canal`, `contenido`, `si_no` (respaldo), `filtro` (clips: `seccion` entremes|mesa_principal|postre, `max_s`), `mismo_que` («lun 19:00»: el TikTok usa el clip de ese Reel), `redes_extra`, `opcional`, `carrusel`, `collab`.
- `canales`: redes y ruta de cada canal (difusión = canal WA + Telegram; historias = IG/FB por *compartir* + estado WA; grupo WA por bot; FB grupos/evento a mano; `manual` = recordatorios sin publicación).
- `sin_feed: ["sab"]`: el sábado no hay feed (lo del embudo que caiga en sábado pasa al viernes).
- `embudo_mesa`: por cada mesa próxima −7 anuncio, −5 Reel del GM (solo con material aprobado de esa mesa), −3 «Quedan N cupos» (solo con cupos reales), −1 recordatorio, +1 crónica (solo con material).
- `hashtags` (máx. 5: 2 locales, 2 de nicho, 1 de serie, en rotación), `src_por_red` (enlaces `?src=ig|fb|tt|wa|tg` en `textos_por_red`), `cta_clip`, `mezcla_objetivo`, `reserva` (alertas de clips y evergreen), `perfiles_gm` («Quién dirige» solo con perfil aprobado), `textos` (banco evergreen en voz de marca), `ia` (Ollama vía la cola :11434, prioridad baja, con tiempo límite; si no responde o el texto trae cifras, quedan los textos fijos).

## Fuentes (nada inventado)

Mesas de Firestore (`mesas`, API REST pública) + `publicaciones/mesas/mesas.json`; clips del Estudio (`podcast/tiktok/trabajos/*/video.mp4`, sección del menú desde la ficha del episodio); episodios publicados (`podcast/publicar/inventario.sqlite`, solo lectura); material de Drive con consentimiento confirmado; sábado y dirección desde `brand/brand.json`. Lo que falte queda `[PENDIENTE: …]`. Las fotos del calendario viejo (`salida/publicaciones/calendario.py`) no se usan: solo sus textos, ya pasados a `textos`.

## Límites conocidos

- Historias de IG/FB van por **compartir** (la nube aún no publica historias sueltas): quedan «listo para compartir» en la cola.
- Carrusel = una imagen (la portada); la cola publica una imagen por pieza.
- El TikTok usa el texto del Estudio (momento.json); el planificador solo pone la fecha.
- «Evergreen en video» y «detrás de cámaras» aún no tienen fuente: usan el respaldo (clip) con aviso.
