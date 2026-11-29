# Editor de plantillas · Tazón para Dos

Un editor web para hacer publicaciones sin saber diseño. Eliges la plantilla, cambias los textos y descargas el PNG.

## Cómo abrirlo

| Dónde | Enlace |
|---|---|
| Internet (GitHub Pages) | https://thetrashkat.github.io/tazon-para-dos-marca/editor/ |
| En tu computador | Ejecuta `python -m http.server 8765` en la carpeta del repositorio y abre http://127.0.0.1:8765/editor/ |

> ⚠️ No lo abras con doble clic (`file://`). Así el navegador no puede cargar las fuentes y el PNG saldría con otra tipografía.

## Cómo se usa

1. Elige una plantilla en la columna izquierda.
2. Cambia los textos en el formulario. La vista previa se actualiza al instante.
3. Pulsa **⬇ Descargar PNG**. La imagen sale al tamaño exacto para publicar.

- **Se guarda solo:** el editor recuerda lo que escribes en ese navegador, para cada plantilla.
- **Titulares que se ajustan:** si el texto es largo, el titular se achica o se parte en dos líneas.
- **Guardar JSON / Abrir JSON:** sirven para guardar el contenido de una publicación, compartirlo o reutilizarlo.
- **SVG:** descarga la pieza en vector, con las fuentes incluidas, para editarla en Inkscape o Illustrator.
- **Restablecer:** vuelve a los textos originales.

## Plantillas

| ID | Nombre | Tamaño final |
|---|---|---|
| `post_general` | Post general | 1080 × 1080 |
| `historia_general` | Historia general | 1080 × 1920 |
| `evento_vertical` | Evento semanal 4:5 | 1080 × 1350 |
| `evento_historia` | Evento semanal historia | 1080 × 1920 |
| `convocatoria_cuadrado` | Convocatoria 1:1 | 1080 × 1080 |
| `convocatoria_historia` | Convocatoria historia | 1080 × 1920 |
| `podcast_cuadrado` | Podcast 1:1 | 1080 × 1080 |
| `podcast_historia` | Podcast historia | 1080 × 1920 |
| `podcast_episodio` | Portada de episodio | 3000 × 3000 |
| `carrusel_portada` | Carrusel: portada | 1080 × 1350 |
| `carrusel_paso` | Carrusel: lámina de contenido | 1080 × 1350 |
| `destacada` | Portada de destacada | 1080 × 1920 |
| `foto_post` | Foto con marco 4:5 | 1080 × 1350 |
| `foto_cuadrado` | Foto con marco 1:1 | 1080 × 1080 |
| `foto_historia` | Foto historia | 1080 × 1920 |
| `foto_cita` | Foto con cita 4:5 | 1080 × 1350 |
| `collage` | Collage de 3 fotos | 1080 × 1350 |
| `foto_polaroid` | Una o dos fotos instantáneas con pie de foto | 1080 × 1350 |
| `foto_comparada` | Dos fotos comparadas (personaje / jugador, antes / después) | 1080 × 1350 |
| `foto_carrusel` | Lámina de carrusel con foto, número y «Desliza» | 1080 × 1350 |
| `collage_4` | Collage de 4 fotos con el sello al centro | 1080 × 1080 |
| `foto_evento` | Foto con fecha, hora, lugar y botón | 1080 × 1350 |
| `foto_pregunta` | Historia con pregunta y recuadro para la encuesta de Instagram | 1080 × 1920 |
| `cuenta_regresiva` | Historia «Faltan 3 días», con foto o ilustración | 1080 × 1920 |
| `foto_completa` | Foto a sangre con banda de color diagonal, titular y sticker | 1080 × 1350 |
| `foto_tira` | Tira de 3 fotos tipo fotomatón (historia) | 1080 × 1920 |
| `foto_mosaico` | Mosaico de 6 fotos (álbum de la jornada) | 1080 × 1350 |
| `foto_circulo` | Foto en círculo con etiqueta y sticker | 1080 × 1080 |
| `video_portada` | Portada de Reel / video | 1080 × 1920 |
| `miniatura` | Miniatura de video | 1280 × 720 |
| `overlay_reel` | Capa de marca para Reel (transparente) | 1080 × 1920 |
| `tercio_inferior_h` / `_v` | Rótulo de nombre (transparente) | 1920 × 1080 / 1080 × 1920 |
| `texto_pantalla` | Texto en pantalla (transparente) | 1080 × 1920 |
| `tarjeta_final_v` / `_h` | Tarjeta final de video | 1080 × 1920 / 1920 × 1080 |
| `guia_zonas` | Guía de zonas seguras (transparente) | 1080 × 1920 |
| `marco_video` | Marco para video horizontal en Reel (transparente, con ventana 16:9) | 1080 × 1920 |
| `texto_pantalla_h` | Texto en pantalla 16:9 (transparente) | 1920 × 1080 |
| `overlay_video_h` | Capa de marca 16:9 (transparente) | 1920 × 1080 |
| `separador_v` / `separador_h` | Separador de capítulo para videos | 1080 × 1920 / 1920 × 1080 |
| `intro_logo_v` / `intro_logo_h` | Sello, nombre y horario grandes para la intro (transparente; lo anima `tools/video.py`) | 1080 × 1920 / 1920 × 1080 |
| `overlay_reel_banda` | Capa de Reel estilo **banda**: bloque diagonal arriba con la cabecera grande y franja tinta abajo (transparente) | 1080 × 1920 |
| `overlay_reel_stickers` | Capa de Reel estilo **stickers**: sello, nombre y datos como etiquetas inclinadas (transparente) | 1080 × 1920 |
| `marco_vertical` | Capa de Reel estilo **marco**: el clip va en una ventana con borde tinta (transparente) | 1080 × 1920 |
| `overlay_video_h_banda` | Capa 16:9 estilo banda (transparente) | 1920 × 1080 |
| `video_portada_banda` | Portada de Reel que combina con el estilo banda | 1080 × 1920 |
| `aviso_nuevo_reel` | Historia para avisar que hay Reel nuevo (con recuadro donde pegas el Reel) | 1080 × 1920 |
| `editorial_marco_v` / `zine_marco_v` | Marcos para video en las líneas Editorial y Zine (transparentes, con ventana para el clip) | 1080 × 1920 |
| `editorial_cierre_v` / `zine_cierre_v` | Tarjetas finales de video en las líneas Editorial y Zine | 1080 × 1920 |
| `subtitulo_tiktok` / `gancho_tiktok` / `overlay_tiktok` | Estilo TikTok: subtítulo de 1 a 3 palabras (5 estilos: karaoke, caja, recorte, pop, editorial), gancho inicial y marca discreta (transparentes) | 1080 × 1920 |
| `numero_tiktok` | Número y título para videos tipo lista (transparente) | 1080 × 1920 |
| `audiograma` | Clip de podcast: foto, onda de sonido y frase | 1080 × 1080 |
| `partida_post` / `partida_historia` | Partida de rol (familia clásica; también `partida_boleto_*`, `partida_afiche_*`, `partida_ficha_*`). Campo opcional `lema` (frase del GM, una línea) | 1080 × 1350 / 1080 × 1920 |
| `partida_enlace` | Partida de rol para post con enlace (Facebook, Telegram): mismos campos + `enlace` (URL, se muestra corta abajo) | 1200 × 630 |
| `podcast_enlace` | Podcast para post con enlace (campos de `podcast_cuadrado`) | 1200 × 630 |
| `evento_enlace` | Evento semanal para post con enlace (campos de `evento_vertical`) | 1200 × 630 |
| `encuesta_post` | Encuesta: pregunta y de 2 a 4 opciones (`opcion1`…`opcion4`; las vacías no se dibujan) con letra, número o emoji | 1080 × 1350 |
| `encuesta_historia` | Encuesta en historia: pregunta arriba y zona libre para pegar el sticker de encuesta; opciones abajo (opcional) | 1080 × 1920 |
| `encuesta_enlace` | Encuesta para post con enlace (Facebook, Telegram) | 1200 × 630 |
| `encuesta_resultado` | Resultado de encuesta: barras con % y votos (`votos1`…`votos4`), ganadora resaltada, total, redes y fecha | 1080 × 1350 |
| `mesas_rol_post` / `_historia` | Resumen de hasta 3 mesas de rol por imagen (rotación y editor de mesas) | 1080 × 1350 / 1080 × 1920 |
| `ludoteca_post` / `_historia` | Ludoteca familiar: hasta 4 juegos | 1080 × 1350 / 1080 × 1920 |

**Plantillas de enlace (1.91:1):** texto a la izquierda y foto o ilustración en el bloque derecho. Facebook puede tapar la franja de abajo con el título del enlace, así que debajo de y ≈ 556 solo van adornos, la URL corta y el @usuario.

**Registro de publicaciones:** qué plantilla usa cada tipo de publicación (mesa, mesas_semana, ludoteca, episodio, evento, material…) en cada formato (post, historia, enlace…) y qué formatos acepta cada red está en [`../brand/publicaciones.json`](../brand/publicaciones.json), la fuente única. Léelo con `tools/registro_publicaciones.py` (`plantilla(tipo, formato, familia)`); `python -I tools/registro_publicaciones.py --validar` comprueba que todas existan en `templates.js`. `tools/rotacion.py`, `tools/publicaciones_auto.py` y `mesas-editor.html` eligen la plantilla así, sin ids fijos.

**Editor de mesas (`mesas-editor.html`):** formulario, importación de Excel/CSV y datos de la herramienta Mesas (`#datos=`). Ya no tiene diseño propio: dibuja con estas plantillas. Una mesa → tipo `mesa` (estilo clásica/boleto/afiche/ficha y formato post, historia o enlace); varias mesas → tipo `mesas_semana` (3 mesas por imagen). Descarga PNG del tamaño de la plantilla y, desde este PC, envía a Publicaciones (`:8790/api/nueva_pieza`) con `tipo`, `formato` y `plantilla`.

**Fotos:** pulsa *Elegir foto* y la foto se reduce sola a un máximo de 2400 px. En el JSON para `render_editor.py`, el campo de foto lleva la ruta de la imagen, relativa al archivo JSON. Hay un ejemplo en [`ejemplos/fotos_video.json`](ejemplos/fotos_video.json).

**Transparentes:** las plantillas de capas para video se ven sobre un fondo de cuadros y el PNG se descarga con transparencia.

Los campos de cada plantilla están en `fields`, dentro de [`templates.js`](templates.js). Para ver la lista de plantillas desde la terminal: `python -I tools/render_editor.py --list`.

## Encuestas

Grupo «Encuestas» del editor y tipo `encuesta` del registro (`brand/publicaciones.json`).

- **Pregunta:** `encuesta_post` (4:5) para el feed y `encuesta_historia` (9:16) para la historia. La historia deja un recuadro punteado vacío en el centro: ahí va el sticker de encuesta de Instagram o del estado de WhatsApp. No pongas texto encima.
- **Resultado:** `encuesta_resultado` (4:5). Dibuja las barras con los votos de `votos1`…`votos4`, resalta la ganadora en sol y muestra el total, las redes y la fecha. Con 0 votos dice «Sin votos todavía.».
- **Registro de votos:** `python -I tools/encuestas.py` (o la página `/encuestas` de Publicaciones). Guarda la pregunta y los votos de cada red en `salida/encuestas/encuestas.json` y genera las piezas con `render_editor.py`. `encuestas.py csv` exporta el historial.
- Las encuestas no llevan fotos de personas.
- Cómo hacer la encuesta en cada red y anotar los votos: [`tools/LEEME_encuestas.md`](../tools/LEEME_encuestas.md).

## Generar imágenes sin abrir el navegador (IA y automatización)

Escribe el contenido en un JSON, que puede ser un objeto o una lista:

```json
[
  { "template": "evento_vertical",
    "values": { "linea1": "ESTE SÁBADO", "linea2": "JUGAMOS.", "dia": "Sábado 18 de octubre" },
    "output": "salida/evento-18-oct.png" }
]
```

y ejecuta:

```bash
python -I tools/render_editor.py editor/ejemplos/semana.json
```

- Los campos que omitas toman su valor por defecto.
- El script levanta un servidor temporal y usa Edge o Chrome en modo headless.
- Para probar, usa el ejemplo completo en [`ejemplos/semana.json`](ejemplos/semana.json).

También puedes ver una pieza directamente por URL (modo *embed*):
`editor/index.html?embed=1&t=<id>&d=<JSON en base64url>`

## Cómo está hecho

| Archivo | Qué contiene |
|---|---|
| `brand-data.js` | Colores, íconos, mascota, agenda y menú del podcast. **Se genera** con `python -I tools/build.py` desde `brand/*.json`, así que no lo edites a mano |
| `primitives.js` | Piezas de dibujo: cabecera, píldoras, d20, d6, carta, micrófono, globo, pasos, tarjeta de agenda, ilustraciones, recetas de color y medición real de texto (`fit`, `wrap`) |
| `templates.js` | Las plantillas: campos y función `render(valores)` que devuelve el SVG |
| `app.js` | La interfaz, la vista previa, el guardado y la exportación PNG/SVG (con fuentes incrustadas) |

**Para agregar una plantilla:**
1. Copia un bloque `add({...})` en `templates.js`.
2. Cambia `id`, `name`, `w`, `h` y `fields`.
3. Dibuja en `render` usando las funciones de `TPDDraw`.
4. Usa `D.fit()` en todo texto editable para que nunca se desborde.
5. Revisa con `render_editor.py` y mira el PNG.

## Líneas de diseño

**Editorial** y **Mesa / Zine** son las dos líneas oficiales (elegidas el 10 de octubre de 2026). **Bloques** queda como alternativa. Cada una tiene su grupo en el editor:

| Dirección | Plantillas | Cómo se ve |
|---|---|---|
| A · Editorial | `editorial_post`, `_historia`, `_reel` | Papel crema, foto grande con margen de revista, titular enorme |
| B · Mesa / Zine | `zine_post`, `_historia`, `_reel` | Foto como tarjeta con cinta, titular en recortes, calendario sticker y dados |
| C · Bloques | `bloques_post`, `_historia`, `_reel` | Fecha gigante, foto en arco o círculo, diagonales de color |

## Validación (dos pasadas)

Cada plantilla se valida dos veces antes de publicarse en el repositorio:

1. **Automática:** `python -I tools/validar.py`. Pinta cada plantilla con sus textos normales y con textos muy largos, y revisa con las fuentes reales que ningún texto se salga, se encime, quede pegado a otro o tapado por una píldora. También avisa de textos en la zona que tapa Instagram, bajo los botones del Reel o de menos de 18 px. También puedes abrir `editor/validar.html` en el navegador y ver la tabla.
2. **Visual:** `python -I tools/validar.py --hojas` crea hojas de contacto en `salida/validacion/` (versión normal y versión con textos largos lado a lado) para revisarlas a ojo.

Una plantilla está lista cuando la validación automática da **0 errores** y las hojas se ven bien.
