# Encuestas en redes

Todos los votos se guardan en un solo lugar: `salida/encuestas/encuestas.json`. Se manejan desde la página **Encuestas** de Publicaciones (http://127.0.0.1:8790/encuestas) o con `python -I tools/encuestas.py`.

Las encuestas no llevan fotos de personas. Las piezas solo tienen la pregunta, las opciones y la marca.

## Paso a paso

1. **Crear:** escribe la pregunta (corta, termina en «?»), de 2 a 4 opciones, la fecha de cierre y las redes. Queda en **borrador**.
2. **Piezas:** pulsa «Generar post e historia». La pieza 4:5 es para el feed y la 9:16 para las historias.
3. **Publicar** en cada red (ver abajo) y pulsar **Abrir**. Si la nube está configurada, al abrir también sale la encuesta de Telegram.
4. **Anotar votos:** en cada red manual, escribe los votos de cada opción y pulsa «Guardar». Puedes corregirlos cuantas veces quieras.
5. **Cerrar:** cierra la encuesta en las apps y pulsa **Cerrar**. Telegram trae sus votos solo.
6. **Resultado:** pulsa «Generar resultado» (barras con % y votos) y, si quieres publicarlo, «Mandar resultado a Publicaciones» para aprobarlo como cualquier pieza.
7. **Historial:** «Descargar CSV» guarda todas las encuestas: una fila por opción, con los votos de cada red. Se abre en Excel.

## Cómo se hace en cada red

| Red | Cómo se hace | Votos |
|---|---|---|
| Instagram (historia) | Sube la historia 9:16. Pon el sticker **Encuesta** dentro del recuadro punteado y escribe las mismas opciones. | Mira la historia → Actividad. Anótalos **antes de 24 h**, porque después la historia caduca. |
| Facebook | En la Página: Crear publicación → **Encuesta**, o el sticker de encuesta en la historia. Puedes adjuntar el post 4:5. | Al cerrar, anota lo que muestra la encuesta. |
| Telegram | **Automática:** al pulsar «Abrir», el Apps Script manda la encuesta (anónima) a los chats de `TELEGRAM_CHATS`. Al pulsar «Cerrar» (o al llegar la hora de cierre) la detiene y trae los votos. | Se llenan solos. Si la nube no está configurada, queda en modo manual: 📎 → Encuesta en la app y anota los votos. |
| WhatsApp canal | En el canal: 📎 → **Encuesta**. Pega la pregunta y las opciones, con una sola respuesta. Puedes mandar antes el post 4:5. | Anota los votos del canal al cerrar. |
| WhatsApp grupo | En el grupo: 📎 → **Encuesta** y desactiva «Permitir varias respuestas». | Anota los votos al cerrar. |
| WhatsApp estado | Sube la historia 9:16 al estado y pon el sticker de encuesta en el recuadro. | Anótalos antes de 24 h. |

Usa en todas las redes el mismo texto y el mismo orden de opciones (A, B, C, D). Así los votos se suman bien.

## Por consola

```
python -I tools/encuestas.py nueva --pregunta "¿Qué jugamos el sábado?" --opcion "Rol" --opcion "Juegos de mesa" --cierra 2026-12-05T18:00
python -I tools/encuestas.py abrir <id>
python -I tools/encuestas.py votos <id> instagram 12 30
python -I tools/encuestas.py cerrar <id>
python -I tools/encuestas.py resultado <id>
python -I tools/encuestas.py csv
```

`python -I tools/encuestas.py --probar` prueba todo sin red.

## Telegram y la nube

- Telegram usa la URL del Apps Script y la clave de la cola (Publicaciones → Cola → Ajustes).
- Telegram solo entrega los votos al cerrar la encuesta.
- Si alguien cierra la encuesta a mano en Telegram, el bot ya no puede leer los votos. En ese caso, anótalos a mano.
- Si la nube falla al cerrar, la página ofrece «cerrar sin Telegram». La encuesta de Telegram sigue abierta allá: ciérrala en la app y anota sus votos.
- Detalles técnicos: `publicaciones/partidas/apps-script/LEEME.md` → «Encuestas de Telegram».
