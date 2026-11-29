// Plantillas editables de Tazón para Dos.
// Cada plantilla: { id, name, group, w, h, out?: {w,h}, fields: [...], render(v) => cuerpo SVG }
// Tipos de campo: text | textarea | select (options: [[valor, etiqueta]]) | checkbox | number
// Para crear una plantilla nueva copia una existente, cambia id/name y ajusta fields + render.
(function () {
  const D = window.TPDDraw, T = window.TPD;
  const { INK, CORAL, SUN, TEAL, CREAM, TEAL_L, RECIPES } = D;
  const L = T.location;

  const RECIPE_OPTS = Object.entries(RECIPES).map(([k, r]) => [k, r.label]);
  const ILLUS_OPTS = [["mixto", "Mixto (dado, carta, micrófono)"], ["rol", "Rol (d20)"], ["mesa", "Juegos de mesa (cartas, meeple)"], ["podcast", "Podcast (micrófono)"]];
  const ICON_OPTS = Object.entries(T.icons).map(([k, v]) => [k, `${v.label} (${k})`]);
  const COLOR_OPTS = [["teal", "Turquesa"], ["coral", "Coral"], ["sun", "Sol"], ["ink", "Tinta"]];
  const COLOR = { teal: TEAL, coral: CORAL, sun: SUN, ink: INK, cream: CREAM };
  const MENU = T.podcastMenu.map((m) => [m.name, m.name]);
  const SCHEDULE = L.schedule ? `${L.schedule.open === "11:00" ? "11:00 a.m." : L.schedule.open} – ${L.schedule.close === "21:00" ? "9:00 p.m." : L.schedule.close}` : "";
  const PLACE = `${L.address} · ${L.locality}`;
  const STEP = T.process.map((p) => p.short);
  const INFO = SCHEDULE ? `SÁBADOS · ${SCHEDULE.toUpperCase()}` : "";

  const f = {
    receta: { key: "receta", label: "Combinación de color", type: "select", options: RECIPE_OPTS, default: "general" },
    etiqueta: (d) => ({ key: "etiqueta", label: "Etiqueta (píldora, opcional)", type: "text", default: d }),
    usuario: { key: "usuario", label: "Usuario / redes", type: "text", default: "@tazonparados" },
    invertir: { key: "invertir", label: "Invertir colores (fondo tinta; podcast: fondo crema)", type: "checkbox", default: false },
    ilustracion: { key: "ilustracion", label: "Ilustración", type: "select", options: ILLUS_OPTS, default: "mixto" },
  };
  const chipColors = (block) => (block === TEAL ? [CORAL, SUN, CREAM] : [TEAL, SUN, CREAM]);
  const splitList = (s) => String(s || "").split(",").map((x) => x.trim()).filter(Boolean);

  const templates = [];
  const add = (t) => templates.push(t);

  // ------------------------------------------------------------ POST GENERAL 1:1
  add({
    id: "post_general", name: "Post general", group: "Publicaciones", w: 1080, h: 1080,
    fields: [f.receta, f.etiqueta(""), { key: "linea1", label: "Titular línea 1", type: "text", default: "JUGAR TAMBIÉN" },
      { key: "linea2", label: "Titular línea 2 (destacada)", type: "text", default: "ES ESCUCHAR." }, f.ilustracion,
      { key: "pie", label: "Texto del pie", type: "text", default: "JUEGOS DE MESA · ROL · PODCAST" }, f.usuario],
    variants: [{ etiqueta: "JUEGOS DE ROL" }],
    render(v) {
      const r = RECIPES[v.receta];
      const tag = v.etiqueta ? D.pillAuto(64, 186, 50, r.ink === CREAM ? TEAL : INK, r.ink === CREAM ? INK : CREAM, v.etiqueta, 20) : "";
      return `${D.background(1080, 1080, r.bg, r.light)}${D.corner(1080, ...r.corner)}${D.header(110, 104, 1, r.ink)}${tag}
        ${D.headline(64, tag ? 340 : 300, v.linea1, D.fit(v.linea1, tag ? 100 : 122, 760), r.ink)}
        ${D.headline(64, tag ? 462 : 430, v.linea2, D.fit(v.linea2, tag ? 120 : 146, 860), r.hl, r.hlShadow, 7)}
        ${D.sparkle(880, 230, 70, r.accent)}${D.sparkle(980, 340, 34, CREAM)}
        <path d="M0,560 L1080,480 L1080,518 L0,598 Z" fill="${CREAM}"/>
        <path d="M0,598 L1080,518 L1080,900 L0,950 Z" fill="${r.block}"/><path d="M0,598 L1080,518 L1080,900 L0,950 Z" fill="url(#dots)"/>
        ${D.illustration(v.ilustracion, 540, 705, 0.95)}
        <path d="M0,950 L1080,900 L1080,1080 L0,1080 Z" fill="${INK}"/><path d="M0,950 L1080,900 L1080,910 L0,960 Z" fill="${SUN}"/>
        <text x="540" y="1010" text-anchor="middle" class="sans" font-weight="700" font-size="${D.fit(v.pie, 26, 940, "sans", 700, 3)}" fill="${CREAM}" letter-spacing="3">${D.esc(v.pie)}</text>
        <text x="540" y="1052" text-anchor="middle" class="sans" font-weight="700" font-size="26" fill="${SUN}">${D.esc(v.usuario)}</text>`;
    },
  });

  // Etiqueta bajo un paso: una línea, o dos equilibradas si no cabe a 20 px o más
  function stepLabel(cx, y, text, fill, maxW = 280, size = 24) {
    const up = String(text || "").toUpperCase();
    let lines = [up], fs = D.fit(up, size, maxW, "sans", 700, 3);
    if (fs < 20) { lines = D.twoLines(up).filter(Boolean); fs = Math.min(...lines.map((l) => D.fit(l, size, maxW, "sans", 700, 3))); }
    return `<text text-anchor="middle" class="sans" font-weight="700" font-size="${fs}" fill="${fill}" letter-spacing="3">` +
      lines.map((l, i) => `<tspan x="${cx}" y="${Math.round(y + i * fs * 1.3)}">${D.esc(l)}</tspan>`).join("") + `</text>`;
  }

  // ------------------------------------------------------------ HISTORIA GENERAL 9:16
  add({
    id: "historia_general", name: "Historia general", group: "Publicaciones", w: 1080, h: 1920,
    fields: [f.receta, f.etiqueta(""), { key: "linea1", label: "Titular línea 1", type: "text", default: "JUGAR TAMBIÉN" },
      { key: "linea2", label: "Titular línea 2 (destacada)", type: "text", default: "ES ESCUCHAR." },
      { key: "texto", label: "Texto", type: "textarea", default: "Un lugar para jugar, imaginar y convertir nuestras voces en historias que se escuchan." },
      f.ilustracion, { key: "cierre1", label: "Cierre línea 1", type: "text", default: "VEN A JUGAR." },
      { key: "cierre2", label: "Cierre línea 2", type: "text", default: "QUÉDATE A COMPARTIR." },
      { key: "pie", label: "Texto del pie", type: "text", default: "JUEGOS DE MESA · ROL · PODCAST" }, f.usuario],
    render(v) {
      const r = RECIPES[v.receta];
      const tag = v.etiqueta ? D.pillAuto(76, 400, 60, r.ink === CREAM ? TEAL : INK, r.ink === CREAM ? INK : CREAM, v.etiqueta, 24) : "";
      const p = D.paragraph(76, 800, v.texto, 34, 900, r.ink, { maxLines: 2 });
      return `${D.background(1080, 1920, r.bg, r.light)}${D.corner(1080, ...r.corner, 260)}${D.header(132, 300, 1.22, r.ink)}${tag}
        ${D.headline(72, 570, v.linea1, D.fit(v.linea1, 150, 860), r.ink)}
        ${D.headline(72, 730, v.linea2, D.fit(v.linea2, 178, 900), r.hl, r.hlShadow, 9)}
        ${D.sparkle(985, 390, 74, r.accent)}${p.svg}
        <path d="M0,920 L1080,850 L1080,892 L0,962 Z" fill="${CREAM}"/>
        <path d="M0,962 L1080,892 L1080,1330 L0,1390 Z" fill="${r.block}"/><path d="M0,962 L1080,892 L1080,1330 L0,1390 Z" fill="url(#dots)"/>
        ${D.illustration(v.ilustracion, 540, 1130, 1.12)}
        <path d="M0,1390 L1080,1330 L1080,1920 L0,1920 Z" fill="${INK}"/><path d="M0,1390 L1080,1330 L1080,1342 L0,1402 Z" fill="${SUN}"/>
        <text x="540" y="1478" text-anchor="middle" class="cond" font-size="${D.fit(v.cierre1, 112, 940)}" fill="${CREAM}">${D.esc(v.cierre1)}</text>
        <text x="540" y="1548" text-anchor="middle" class="cond" font-size="${D.fit(v.cierre2, 72, 940)}" fill="${SUN}">${D.esc(v.cierre2)}</text>
        <text x="540" y="1594" text-anchor="middle" class="sans" font-weight="700" font-size="${D.fit(v.pie, 26, 940, "sans", 700, 4)}" fill="${CREAM}" letter-spacing="4">${D.esc(v.pie)}</text>
        ${D.pillAuto(540, 1610, 58, SUN, INK, v.usuario, 26, { anchor: "middle" })}`;
    },
  });

  // ------------------------------------------------------------ EVENTO SEMANAL 4:5 y 9:16
  const eventoFields = [f.receta, f.etiqueta("AGENDA SEMANAL"),
    { key: "linea1", label: "Titular línea 1", type: "text", default: "ESTE SÁBADO" },
    { key: "linea2", label: "Titular línea 2 (destacada)", type: "text", default: "JUGAMOS." },
    { key: "dia", label: "Día / fecha", type: "text", default: L.schedule ? L.schedule.days : "Sábado" },
    { key: "horario", label: "Horario", type: "text", default: SCHEDULE },
    { key: "lugar", label: "Lugar", type: "text", default: PLACE },
    { key: "actividades", label: "Actividades (separadas por coma)", type: "text", default: "ROL, JUEGOS DE MESA, PODCAST" },
    { key: "frase", label: "Frase final", type: "text", default: "Ven a jugar. Quédate a compartir." }, f.usuario,
    { key: "dado", label: "Mostrar dado", type: "checkbox", default: true }];

  add({
    id: "evento_vertical", name: "Evento semanal 4:5", group: "Eventos", w: 1080, h: 1350, fields: eventoFields,
    render(v) {
      const r = RECIPES[v.receta];
      const card = D.infoCard(64, 730, 952, [["calendario", v.dia], ["reloj", v.horario], ["ubicacion", v.lugar]], 40);
      const cc = chipColors(r.block);
      const tag = v.etiqueta ? D.pillAuto(64, 186, 50, r.ink === CREAM ? TEAL : INK, r.ink === CREAM ? INK : CREAM, v.etiqueta, 20) : "";
      return `${D.background(1080, 1350, r.bg, r.light)}${D.corner(1080, ...r.corner)}${D.header(110, 104, 1, r.ink)}${tag}
        ${D.headline(60, 390, v.linea1, D.fit(v.linea1, 146, v.dado ? 700 : 940), r.ink)}
        ${D.headline(60, 570, v.linea2, D.fit(v.linea2, 196, v.dado ? 880 : 940), r.hl, r.hlShadow, 10)}
        ${v.dado ? D.d20(915, 320, 92, 12) : ""}${D.sparkle(1000, 520, 44, CREAM)}${D.sparkle(820, 210, 40, r.ink)}
        <path d="M0,640 L1080,580 L1080,618 L0,678 Z" fill="${CREAM}"/>
        <path d="M0,678 L1080,618 L1080,1350 L0,1350 Z" fill="${r.block}"/><path d="M0,678 L1080,618 L1080,1350 L0,1350 Z" fill="url(#dots)"/>
        ${card.svg}${D.chips(64, 730 + card.height + 50, splitList(v.actividades).map((a, i) => [a.toUpperCase(), cc[i % 3]]), 60, 22)}
        <text x="64" y="1300" class="sans" font-weight="700" font-size="${D.fit(v.frase, 28, 600, "sans", 700)}" fill="${INK}">${D.esc(v.frase)}</text>
        <text x="1016" y="1300" text-anchor="end" class="sans" font-weight="700" font-size="28" fill="${INK}">${D.esc(v.usuario)}</text>`;
    },
  });

  add({
    id: "evento_historia", name: "Evento semanal historia", group: "Eventos", w: 1080, h: 1920, fields: eventoFields,
    render(v) {
      const r = RECIPES[v.receta];
      const card = D.infoCard(76, 1040, 928, [["calendario", v.dia], ["reloj", v.horario], ["ubicacion", v.lugar]], 42);
      const cc = chipColors(r.block);
      const tag = v.etiqueta ? D.pillAuto(76, 400, 60, r.ink === CREAM ? TEAL : INK, r.ink === CREAM ? INK : CREAM, v.etiqueta, 24) : "";
      return `${D.background(1080, 1920, r.bg, r.light)}${D.corner(1080, ...r.corner, 260)}${D.header(132, 300, 1.22, r.ink)}${tag}
        ${D.headline(70, 660, v.linea1, D.fit(v.linea1, 172, 930), r.ink)}
        ${D.headline(70, 880, v.linea2, D.fit(v.linea2, 236, v.dado ? 760 : 900), r.hl, r.hlShadow, 12)}
        ${D.sparkle(990, 560, 70, r.accent)}
        <path d="M0,960 L1080,900 L1080,942 L0,1002 Z" fill="${CREAM}"/>
        <path d="M0,1002 L1080,942 L1080,1920 L0,1920 Z" fill="${r.block}"/><path d="M0,1002 L1080,942 L1080,1920 L0,1920 Z" fill="url(#dots)"/>
        ${v.dado ? D.d20(940, 960, 80, 14) : ""}
        ${card.svg}${D.chips(76, 1040 + card.height + 50, splitList(v.actividades).map((a, i) => [a.toUpperCase(), cc[i % 3]]), 64, 24)}
        <text x="540" y="1572" text-anchor="middle" class="sans" font-weight="700" font-size="${D.fit(v.frase, 32, 920, "sans", 700)}" fill="${INK}">${D.esc(v.frase)}</text>
        ${D.pillAuto(540, 1598, 64, INK, CREAM, v.usuario, 28, { anchor: "middle" })}`;
    },
  });

  // ------------------------------------------------------------ CONVOCATORIA
  const convFields = [f.etiqueta("CONVOCATORIA ABIERTA"),
    { key: "linea1", label: "Titular línea 1", type: "text", default: "¿QUÉ MUNDO" },
    { key: "linea2", label: "Titular línea 2", type: "text", default: "QUIERES TRAER" },
    { key: "linea3", label: "Titular línea 3 (destacada)", type: "text", default: "A LA MESA?" },
    { key: "burbuja", label: "Texto del globo", type: "text", default: "Mi historia trata sobre..." },
    { key: "paso1", label: "Paso 1", type: "text", default: STEP[0] }, { key: "paso2", label: "Paso 2", type: "text", default: STEP[1] },
    { key: "paso3", label: "Paso 3", type: "text", default: STEP[2] },
    { key: "cta", label: "Botón", type: "text", default: "POSTULA TU IDEA →" },
    { key: "web", label: "Web", type: "text", default: "tazon-para-dos.online" }, f.usuario];

  add({
    id: "convocatoria_cuadrado", name: "Convocatoria 1:1", group: "Convocatorias", w: 1080, h: 1080, fields: convFields,
    render(v) {
      return `${D.background(1080, 1080, SUN)}${D.corner(1080, TEAL, CORAL)}${D.header(110, 104, 1, INK)}
        ${D.pillAuto(64, 186, 50, INK, CREAM, v.etiqueta, 20)}
        ${D.headline(60, 360, v.linea1, D.fit(v.linea1, 124, 760), INK)}${D.headline(60, 478, v.linea2, D.fit(v.linea2, 124, 760), INK)}
        ${D.headline(60, 610, v.linea3, D.fit(v.linea3, 150, 760), CREAM, INK, 10)}
        ${D.sparkle(880, 300, 70, CORAL)}${D.sparkle(960, 400, 34, CREAM)}${D.d20(900, 560, 82, 14, true, TEAL, TEAL_L)}
        <path d="M0,780 L1080,730 L1080,960 L0,960 Z" fill="${CORAL}"/><path d="M0,780 L1080,730 L1080,960 L0,960 Z" fill="url(#dots)"/>
        ${D.bubble(470, 650, 420, 92, v.burbuja, 30)}
        ${D.steps([180, 540, 900], 826, 32, [v.paso1, v.paso2, v.paso3], INK, 22)}
        <rect x="0" y="960" width="1080" height="120" fill="${INK}"/>
        ${(() => { const cs = D.fit(v.cta, 24, 430, "sans", 700, 2); return D.pill(64, 984, Math.max(320, D.measure(v.cta, "sans", cs, 700, 2) + 90), 72, SUN, INK, v.cta, cs); })()}
        <text x="1016" y="1018" text-anchor="end" class="sans" font-weight="700" font-size="${D.fit(v.web, 24, 400, "sans", 700)}" fill="${CREAM}">${D.esc(v.web)}</text>
        <text x="1016" y="1050" text-anchor="end" class="sans" font-weight="700" font-size="${D.fit(v.usuario, 22, 400, "sans", 700)}" fill="${SUN}">${D.esc(v.usuario)}</text>`;
    },
  });

  add({
    id: "convocatoria_historia", name: "Convocatoria historia", group: "Convocatorias", w: 1080, h: 1920,
    fields: [...convFields.slice(0, 4), { key: "texto", label: "Texto", type: "textarea", default: "Estamos buscando voces, recuerdos y mundos para convertirlos en una nueva serie de podcast narrativo." }, ...convFields.slice(4)],
    render(v) {
      const p = D.paragraph(76, 1060, v.texto, 34, 900, INK, { maxLines: 2, lineHeight: 42 });
      return `${D.background(1080, 1920, SUN)}${D.corner(1080, TEAL, CORAL, 260)}${D.header(132, 300, 1.22, INK)}
        ${D.pillAuto(76, 400, 60, INK, CREAM, v.etiqueta, 24)}
        ${D.headline(70, 640, v.linea1, D.fit(v.linea1, 160, 900), INK)}${D.headline(70, 790, v.linea2, D.fit(v.linea2, 160, 920), INK)}
        ${D.headline(70, 970, v.linea3, D.fit(v.linea3, 196, 900), CREAM, INK, 12)}
        ${D.sparkle(990, 500, 70, CORAL)}${p.svg}
        <path d="M0,1330 L1080,1280 L1080,1920 L0,1920 Z" fill="${CORAL}"/><path d="M0,1330 L1080,1280 L1080,1920 L0,1920 Z" fill="url(#dots)"/>
        ${D.bubble(76, 1190, 640, 110, v.burbuja, 38)}${D.d20(890, 1230, 110, 14, true, TEAL, TEAL_L)}
        ${D.steps([200, 540, 880], 1400, 40, [v.paso1, v.paso2, v.paso3], INK, 22)}
        ${D.pillAuto(540, 1528, 76, INK, CREAM, v.cta, D.fit(v.cta, 30, 860, "sans", 700, 2), { anchor: "middle" })}
        <text x="540" y="1650" text-anchor="middle" class="sans" font-weight="700" font-size="30" fill="${INK}">${D.esc([v.web, v.usuario].filter(Boolean).join(" · "))}</text>`;
    },
  });

  // ------------------------------------------------------------ PODCAST
  const podFields = [f.etiqueta("PODCAST NARRATIVO"),
    { key: "linea1", label: "Titular línea 1", type: "text", default: "DEL JUEGO" },
    { key: "linea2", label: "Titular línea 2 (destacada)", type: "text", default: "AL AIRE." },
    { key: "texto", label: "Texto", type: "textarea", default: "Reproduce nuestras series narrativas y acompáñanos a imaginar nuevos mundos." },
    { key: "cta", label: "Botón", type: "text", default: "▶  ESCÚCHALO EN SPOTIFY" }, f.usuario];

  add({
    id: "podcast_cuadrado", name: "Podcast 1:1", group: "Podcast", w: 1080, h: 1080, fields: podFields,
    render(v) {
      const p = D.paragraph(64, 800, v.texto, 30, 900, INK, { maxLines: 2, lineHeight: 40 });
      return `${D.background(1080, 1080, INK, true)}${D.corner(1080, SUN, CORAL)}${D.header(110, 104, 1, CREAM)}
        ${D.pillAuto(64, 186, 50, TEAL, INK, v.etiqueta, 20)}
        ${D.headline(60, 390, v.linea1, D.fit(v.linea1, 156, 600), CREAM)}
        ${D.headline(60, 550, v.linea2, D.fit(v.linea2, 178, 600), SUN, TEAL, 10)}
        <path d="M0,690 L1080,628 L1080,668 L0,730 Z" fill="${CREAM}"/>
        <path d="M0,730 L1080,668 L1080,1080 L0,1080 Z" fill="${TEAL}"/><path d="M0,730 L1080,668 L1080,1080 L0,1080 Z" fill="url(#dots)"/>
        ${D.mic(870, 430, 1.0, CREAM)}${D.d20(640, 640, 62, 12, false)}${D.sparkle(980, 250, 40, CREAM)}${D.sparkle(700, 210, 54, SUN)}
        ${p.svg}${D.waveform(64, 1016, 910, 56, INK)}
        ${D.pillAuto(64, 970, 70, INK, CREAM, v.cta, D.fit(v.cta, 24, 520, "sans", 700, 2))}
        <text x="1016" y="1016" text-anchor="end" class="sans" font-weight="700" font-size="${D.fit(v.usuario, 28, 330, "sans", 700)}" fill="${INK}">${D.esc(v.usuario)}</text>`;
    },
  });

  add({
    id: "podcast_historia", name: "Podcast historia", group: "Podcast", w: 1080, h: 1920, fields: podFields,
    render(v) {
      const p = D.paragraph(540, 1395, v.texto, 34, 900, INK, { maxLines: 2, lineHeight: 44, anchor: "middle" });
      return `${D.background(1080, 1920, INK, true)}${D.corner(1080, SUN, CORAL, 260)}${D.header(132, 300, 1.22, CREAM)}
        ${D.pillAuto(76, 400, 60, TEAL, INK, v.etiqueta, 24)}
        ${D.headline(70, 660, v.linea1, D.fit(v.linea1, 210, 860), CREAM)}
        ${D.headline(70, 870, v.linea2, D.fit(v.linea2, 236, 860), SUN, TEAL, 12)}
        ${D.sparkle(980, 500, 70, SUN)}${D.sparkle(930, 800, 40, CREAM)}
        <path d="M0,1300 L1080,1240 L1080,1282 L0,1342 Z" fill="${CREAM}"/>
        <path d="M0,1342 L1080,1282 L1080,1920 L0,1920 Z" fill="${TEAL}"/><path d="M0,1342 L1080,1282 L1080,1920 L0,1920 Z" fill="url(#dots)"/>
        ${D.mic(560, 1046, 0.95, CREAM)}${D.d20(190, 1160, 90, -12)}${D.meeple(845, 1110, 100, SUN)}${D.sparkle(120, 990, 44, CREAM)}
        ${p.svg}${D.waveform(76, 1004, 1500, 64, INK)}
        ${D.pillAuto(540, 1550, 72, INK, CREAM, v.cta, D.fit(v.cta, 28, 860, "sans", 700, 2), { anchor: "middle" })}
        <text x="540" y="1660" text-anchor="middle" class="sans" font-weight="700" font-size="26" fill="${INK}">${D.esc(v.usuario)}</text>`;
    },
  });

  add({
    id: "podcast_episodio", name: "Portada de episodio (3000 px)", group: "Podcast", w: 1080, h: 1080, out: { w: 3000, h: 3000 },
    fields: [{ key: "seccion", label: "Sección del menú", type: "select", options: MENU, default: MENU[0] ? MENU[0][0] : "Mesa Principal" },
      { key: "numero", label: "Número (opcional, ej. EP. 03)", type: "text", default: "" },
      { key: "titulo", label: "Título del episodio", type: "text", default: "Press Start" }],
    render(v) {
      const sec = T.podcastMenu.find((m) => m.name === v.seccion) || { color: "coral" };
      const bg = COLOR[sec.color] || CORAL;
      const accent = bg === TEAL ? SUN : bg === SUN ? CORAL : TEAL;
      let size = 140, lines;
      for (;;) { lines = D.wrapBalanced(String(v.titulo).toUpperCase(), size, 960, "cond", 800); if (lines.length <= 2 || size <= 80) break; size -= 10; }
      const lh = size * 0.93, y0 = 900 - (lines.length - 1) * lh;
      const title = lines.map((l, k) => D.headline(540, n(y0 + k * lh), l, size, INK, CREAM, 8, "middle")).join("");
      const menu = ["MENÚ", String(v.seccion).toUpperCase(), v.numero && String(v.numero).toUpperCase()].filter(Boolean).join(" · ");
      return `${D.background(1080, 1080, bg)}${D.corner(1080, accent, CREAM, 160)}${D.header(100, 96, 1.0, INK, "PODCAST DE ROL")}
        ${D.pillAuto(64, 170, 52, INK, CREAM, menu, 22)}
        <circle cx="540" cy="${y0 - 330}" r="210" fill="${CREAM}" stroke="${INK}" stroke-width="8"/>
        <circle cx="540" cy="${y0 - 330}" r="160" fill="none" stroke="${INK}" stroke-width="3" opacity="0.25"/>
        ${D.d20(540, y0 - 340, 120, -10, true, accent === CREAM ? SUN : accent)}${D.sparkle(820, y0 - 480, 56, CREAM)}${title}`;
    },
  });
  const n = (x) => Math.round(x * 10) / 10;

  // ------------------------------------------------------------ CARRUSEL
  add({
    id: "carrusel_portada", name: "Carrusel: portada", group: "Carrusel", w: 1080, h: 1350,
    fields: [f.etiqueta("CÓMO FUNCIONA"), { key: "linea1", label: "Titular línea 1", type: "text", default: "DE LA IDEA" },
      { key: "linea2", label: "Titular línea 2 (destacada)", type: "text", default: "AL AIRE." },
      { key: "texto", label: "Texto", type: "text", default: "Encuentros que luego se convierten en sonido." },
      { key: "icono1", label: "Ícono 1", type: "select", options: ICON_OPTS, default: "idea" }, { key: "paso1", label: "Etiqueta 1", type: "text", default: "POSTULA" },
      { key: "icono2", label: "Ícono 2", type: "select", options: ICON_OPTS, default: "dado" }, { key: "paso2", label: "Etiqueta 2", type: "text", default: "JUGAMOS" },
      { key: "icono3", label: "Ícono 3", type: "select", options: ICON_OPTS, default: "microfono" }, { key: "paso3", label: "Etiqueta 3", type: "text", default: "AL AIRE" },
      { key: "total", label: "Total de láminas", type: "number", default: 5 }],
    render(v) {
      const items = [[220, TEAL, v.icono1, v.paso1], [540, CORAL, v.icono2, v.paso2], [860, SUN, v.icono3, v.paso3]];
      return `${D.background(1080, 1350, INK, true)}${D.corner(1080, SUN, CORAL)}${D.header(110, 104, 1, CREAM)}
        ${D.pillAuto(64, 186, 50, TEAL, INK, v.etiqueta, 20)}
        ${D.headline(60, 420, v.linea1, D.fit(v.linea1, 176, 860), CREAM)}
        ${D.headline(60, 610, v.linea2, D.fit(v.linea2, 200, 860), SUN, TEAL, 10)}
        <text x="64" y="690" class="sans" font-weight="600" font-size="${D.fit(v.texto, 32, 950, "sans", 600)}" fill="${CREAM}">${D.esc(v.texto)}</text>
        <path d="M220,940 H860" stroke="${CREAM}" stroke-width="6" stroke-dasharray="4 18" stroke-linecap="round"/>
        ${items.map(([cx, c, ic, t]) => `<circle cx="${cx}" cy="940" r="110" fill="${c}" stroke="${CREAM}" stroke-width="6"/>${D.icon(ic, cx, 940, 120)}
          ${stepLabel(cx, 1110, t, CREAM)}`).join("")}
        ${D.sparkle(960, 300, 60, SUN)}${carouselFooter(1, v.total, CREAM, "DESLIZA →")}`;
    },
  });

  function carouselFooter(pos, total, ink, label) {
    total = Math.max(1, Math.min(10, Number(total) || 5));
    const dots = Array.from({ length: total }, (_, j) => `<circle cx="${1016 - (total - 1 - j) * 30}" cy="1290" r="9" fill="${ink}" opacity="${j === pos - 1 ? 1 : 0.3}"/>`).join("");
    return `<text x="64" y="1300" class="sans" font-weight="700" font-size="24" fill="${ink}" letter-spacing="3">${D.esc(label)}</text>${dots}`;
  }

  add({
    id: "carrusel_paso", name: "Carrusel: lámina de contenido", group: "Carrusel", w: 1080, h: 1350,
    fields: [{ key: "color", label: "Color de fondo", type: "select", options: COLOR_OPTS.filter(([k]) => k !== "ink"), default: "teal" },
      { key: "numero", label: "Número grande", type: "text", default: "01" },
      { key: "icono", label: "Ícono", type: "select", options: ICON_OPTS, default: "idea" },
      { key: "titulo", label: "Título", type: "text", default: T.process[0].title },
      { key: "texto", label: "Texto", type: "textarea", default: T.process[0].text },
      { key: "boton", label: "Etiqueta inferior (opcional)", type: "text", default: T.process[0].short.toUpperCase() },
      { key: "posicion", label: "Posición de la lámina", type: "number", default: 2 }, { key: "total", label: "Total de láminas", type: "number", default: 5 },
      { key: "pie", label: "Texto del pie", type: "text", default: "DESLIZA →" }],
    render(v) {
      const bg = COLOR[v.color] || TEAL;
      let size = 124, tl;
      for (;;) { tl = D.wrapBalanced(String(v.titulo).toUpperCase(), size, 950, "cond", 800); if (tl.length <= 3 || size <= 70) break; size -= 8; }
      const lh = size * 0.95;
      const titleSvg = tl.map((l, k) => `<text x="64" y="${n(640 + k * lh)}" class="cond" font-size="${size}" fill="${INK}">${D.esc(l)}</text>`).join("");
      const py = 640 + tl.length * lh + 40;
      const p = D.paragraph(64, py, v.texto, 38, 900, INK, { maxLines: Math.max(1, Math.min(5, Math.floor((1120 - py) / 50) + 1)), lineHeight: 50 });
      return `${D.background(1080, 1350, bg)}${D.header(110, 104, 1, INK)}
        ${D.headline(56, 470, v.numero, D.fit(v.numero, 330, 560), CREAM, INK, 14)}
        <circle cx="830" cy="350" r="170" fill="${CREAM}" stroke="${INK}" stroke-width="8"/>${D.icon(v.icono, 830, 350, 200)}
        ${D.sparkle(1000, 190, 50, INK)}${titleSvg}${p.svg}
        ${v.boton ? D.pillAuto(64, 1150, 60, INK, CREAM, v.boton, 22) : ""}
        ${carouselFooter(Number(v.posicion) || 2, v.total, INK, v.pie)}`;
    },
  });

  // ------------------------------------------------------------ DESTACADA
  add({
    id: "destacada", name: "Portada de destacada", group: "Perfil", w: 1080, h: 1920,
    fields: [{ key: "icono", label: "Ícono", type: "select", options: ICON_OPTS, default: "d20" },
      { key: "etiqueta", label: "Etiqueta", type: "text", default: "ROL" },
      { key: "color", label: "Color de fondo", type: "select", options: COLOR_OPTS, default: "teal" }],
    render(v) {
      const bg = COLOR[v.color] || TEAL;
      return `${D.background(1080, 1920, bg, bg === INK)}
        <circle cx="540" cy="960" r="330" fill="${CREAM}" stroke="${INK}" stroke-width="12"/>${D.icon(v.icono, 540, 960, 380, INK, 3.5)}
        <text x="540" y="1420" text-anchor="middle" class="cond" font-size="${D.fit(v.etiqueta, 90, 900, "cond", 800, 4)}" fill="${bg === INK ? CREAM : INK}" letter-spacing="4">${D.esc(v.etiqueta)}</text>`;
    },
  });

  // ============================================================ FOTOS
  const foto = (key = "foto", label = "Foto") => ({ key, label, type: "image", default: "" });
  // Combinación de color de una plantilla de fotos, invertida si se marca «Invertir colores»
  const rec = (v) => (v.invertir ? D.invert(RECIPES[v.receta] || RECIPES.general) : RECIPES[v.receta] || RECIPES.general);
  const INV_VARIANTS = [{ invertir: true }, { receta: "podcast", invertir: true }];
  const enfoque = (key = "enfoque") => ({ key, label: "Enfoque de la foto", type: "select", options: D.FOCUS_OPTS, default: "centro" });
  const STICKER_OPTS = [["d20", "Dado d20"], ["mic", "Micrófono"], ["meeple", "Meeple"], ["destello", "Destellos"], ["ninguno", "Ninguno"]];
  function sticker(kind, x, y, s = 1) {
    if (kind === "d20") return D.d20(x, y, 95 * s, 12);
    if (kind === "mic") return `<circle cx="${x}" cy="${y}" r="${95 * s}" fill="${CORAL}" stroke="${INK}" stroke-width="${7 * s}"/>${D.mic(x, y - 8 * s, 0.38 * s, INK, false)}`;
    if (kind === "meeple") return `<circle cx="${x}" cy="${y}" r="${90 * s}" fill="${SUN}" stroke="${INK}" stroke-width="${7 * s}"/>${D.meeple(x - 60 * s, y - 62 * s, 120 * s, INK)}`;
    if (kind === "destello") return D.sparkle(x, y, 110 * s, SUN) + D.sparkle(x - 90 * s, y + 70 * s, 50 * s, CREAM);
    return "";
  }
  const headerChip = (x, y, s = 1) => {
    const k = s;
    const tw = Math.max(D.measure("TAZÓN PARA DOS", "cond", 44 * k, 800, 1), D.measure("ESPACIO CULTURAL · ENGATIVÁ", "sans", 22 * k, 600, 2.6 * k));
    return `<rect x="${x}" y="${y}" width="${Math.round(56 * s + 68 * k + tw + 40 * s)}" height="${104 * s}" rx="${52 * s}" fill="${CREAM}" stroke="${INK}" stroke-width="${4 * s}"/>${D.header(x + 56 * s, y + 52 * s, k, INK)}`;
  };

  add({
    id: "foto_post", name: "Foto con marco 4:5", group: "Fotos", w: 1080, h: 1350,
    fields: [foto(), enfoque(), f.receta, f.invertir, f.etiqueta("ARCHIVO"), { key: "titulo", label: "Título", type: "text", default: "LA MESA ES UN TERRITORIO" },
      { key: "texto", label: "Texto", type: "textarea", default: "Personas que se reúnen para imaginar juntas." },
      { key: "sticker", label: "Sticker", type: "select", options: STICKER_OPTS, default: "d20" }, f.usuario],
    variants: INV_VARIANTS,
    render(v) {
      const r = rec(v);
      const p = D.paragraph(64, 1160, v.texto, 32, 950, r.ink, { maxLines: 2, lineHeight: 40 });
      return `${D.background(1080, 1350, r.bg, r.light)}${D.corner(1080, ...r.corner)}${D.header(110, 96, 1, r.ink)}
        ${D.photo(64, 170, 952, 800, v.foto, { focus: v.enfoque, shadow: true, shadowColor: r.shadow })}
        ${v.etiqueta ? D.pillAuto(96, 200, 52, INK, CREAM, v.etiqueta, 20) : ""}
        ${sticker(v.sticker, 955, 950)}
        ${D.headline(64, 1100, v.titulo, D.fit(v.titulo, 100, v.sticker === "ninguno" ? 950 : 820), r.ink)}
        ${p.svg}
        <text x="1016" y="1300" text-anchor="end" class="sans" font-weight="700" font-size="28" fill="${r.ink}">${D.esc(v.usuario)}</text>`;
    },
  });

  add({
    id: "foto_cuadrado", name: "Foto con marco 1:1", group: "Fotos", w: 1080, h: 1080,
    fields: [foto(), enfoque(), f.receta, f.invertir, f.etiqueta(""), { key: "titulo", label: "Título", type: "text", default: "HISTORIAS COMPARTIDAS" },
      { key: "texto", label: "Texto (1 línea)", type: "text", default: "Encuentros que luego se convierten en sonido." },
      { key: "sticker", label: "Sticker", type: "select", options: STICKER_OPTS, default: "meeple" }, f.usuario],
    variants: INV_VARIANTS,
    render(v) {
      const r = rec(v);
      return `${D.background(1080, 1080, r.bg, r.light)}${D.corner(1080, ...r.corner, 150)}${D.header(110, 96, 1, r.ink)}
        ${D.photo(64, 170, 952, 640, v.foto, { focus: v.enfoque, shadow: true, shadowColor: r.shadow })}
        ${v.etiqueta ? D.pillAuto(96, 200, 52, INK, CREAM, v.etiqueta, 20) : ""}
        ${sticker(v.sticker, 960, 790, 0.9)}
        ${D.headline(64, 920, v.titulo, D.fit(v.titulo, 96, v.sticker === "ninguno" ? 950 : 830), r.ink)}
        <text x="64" y="975" class="sans" font-weight="600" font-size="${D.fit(v.texto, 30, 950, "sans", 600)}" fill="${r.ink}">${D.esc(v.texto)}</text>
        <text x="1016" y="1040" text-anchor="end" class="sans" font-weight="700" font-size="26" fill="${r.ink}">${D.esc(v.usuario)}</text>`;
    },
  });

  add({
    id: "foto_historia", name: "Foto historia 9:16", group: "Fotos", w: 1080, h: 1920,
    fields: [foto(), enfoque(), f.receta, f.invertir, f.etiqueta(""), { key: "titulo1", label: "Título línea 1", type: "text", default: "ESTO PASÓ" },
      { key: "titulo2", label: "Título línea 2 (destacada)", type: "text", default: "EN LA MESA." },
      { key: "texto", label: "Texto", type: "textarea", default: "Personas que se reúnen para imaginar juntas." }, f.usuario],
    variants: INV_VARIANTS,
    render(v) {
      const r = rec(v);
      const p = D.paragraph(76, 1615, v.texto, 40, 920, r.ink, { maxLines: 2, lineHeight: 50 });
      return `${D.background(1080, 1920, r.bg, r.light)}
        ${D.photo(0, 0, 1080, 1260, v.foto, { focus: v.enfoque, stroke: false, path: "M0,0 H1080 V1180 L0,1262 Z" })}
        <path d="M0,1262 L1080,1180 L1080,1222 L0,1304 Z" fill="${CREAM}"/><path d="M0,1262 L1080,1180" stroke="${INK}" stroke-width="6"/>
        ${headerChip(64, 250)}
        ${v.etiqueta ? D.pillAuto(76, 1120, 56, INK, CREAM, v.etiqueta, 22) : ""}
        ${D.headline(72, 1440, v.titulo1, D.fit(v.titulo1, 130, 930), r.ink)}
        ${D.headline(72, 1560, v.titulo2, D.fit(v.titulo2, 150, 900), r.hl, r.hlShadow, 9)}
        ${p.svg}
        ${D.pillAuto(1016, 1060, 60, CREAM, INK, v.usuario, 26, { anchor: "end", stroke: INK })}`;
    },
  });

  add({
    id: "foto_cita", name: "Foto con cita 4:5", group: "Fotos", w: 1080, h: 1350,
    fields: [foto(), enfoque(), { key: "cita", label: "Cita / frase", type: "textarea", default: "Nos reunimos para inventar mundos y terminamos encontrando nuevas formas de habitar el nuestro." },
      { key: "autor", label: "Autor/a (opcional)", type: "text", default: "Tazón para Dos" }, { ...f.invertir, label: "Invertir colores (banda crema)" }, f.usuario],
    variants: [{ invertir: true }],
    render(v) {
      // invertida: banda crema con texto en tinta y franja coral (en vez de tinta con texto crema)
      const [band, txt, dots, stripe, autorC] = v.invertir ? [CREAM, INK, "dots", CORAL, INK] : [INK, CREAM, "dotsLight", SUN, SUN];
      let size = 74, lines;
      for (;;) { lines = D.wrap(String(v.cita).toUpperCase(), size, 950, "cond", 800); if (lines.length <= 4 || size <= 44) break; size -= 4; }
      lines = lines.slice(0, 4);
      const lh = size * 0.98, y0 = 1010;
      const quote = lines.map((l, i) => `<text x="64" y="${Math.round(y0 + i * lh)}" class="cond" font-size="${size}" fill="${txt}">${D.esc(l)}</text>`).join("");
      const ay = y0 + (lines.length - 1) * lh + 62;
      return `${D.photo(0, 0, 1080, 960, v.foto, { focus: v.enfoque, stroke: false, rx: 0 })}
        <path d="M0,900 L1080,840 V1350 H0 Z" fill="${band}"/><path d="M0,900 L1080,840 V1350 H0 Z" fill="url(#${dots})"/>
        <path d="M0,900 L1080,840 L1080,852 L0,912 Z" fill="${stripe}"/>
        ${headerChip(64, 64)}
        <circle cx="950" cy="850" r="74" fill="${SUN}" stroke="${INK}" stroke-width="7"/>
        <text x="950" y="925" text-anchor="middle" class="cond" font-size="190" fill="${INK}">“</text>
        ${quote}
        ${v.autor ? `<text x="64" y="${Math.round(ay)}" class="sans" font-weight="700" font-size="30" fill="${autorC}" letter-spacing="2">— ${D.esc(v.autor)}</text>` : ""}
        <text x="1016" y="1300" text-anchor="end" class="sans" font-weight="700" font-size="26" fill="${txt}">${D.esc(v.usuario)}</text>`;
    },
  });

  add({
    id: "collage", name: "Collage de 3 fotos 4:5", group: "Fotos", w: 1080, h: 1350,
    fields: [foto("foto1", "Foto grande"), enfoque("enfoque1"), foto("foto2", "Foto 2"), enfoque("enfoque2"), foto("foto3", "Foto 3"), enfoque("enfoque3"),
      f.receta, f.invertir, f.etiqueta("ASÍ VAMOS"), { key: "titulo", label: "Título", type: "text", default: "CRÓNICAS DE LA MESA" }, f.usuario],
    variants: INV_VARIANTS,
    render(v) {
      const r = rec(v);
      return `${D.background(1080, 1350, r.bg, r.light)}${D.corner(1080, ...r.corner, 150)}${D.header(110, 96, 1, r.ink)}
        ${D.photo(64, 170, 952, 560, v.foto1, { focus: v.enfoque1, shadow: true, shadowColor: r.shadow })}
        ${D.photo(64, 760, 466, 400, v.foto2, { focus: v.enfoque2, shadow: true, shadowColor: r.shadow, rx: 22 })}
        ${D.photo(560, 760, 456, 400, v.foto3, { focus: v.enfoque3, shadow: true, shadowColor: r.shadow, rx: 22 })}
        ${v.etiqueta ? D.pillAuto(96, 200, 52, INK, CREAM, v.etiqueta, 20) : ""}
        ${D.sparkle(1010, 735, 70, r.accent)}
        ${D.headline(64, 1270, v.titulo, D.fit(v.titulo, 96, Math.min(700, 952 - D.measure(v.usuario, "sans", 26, 700) - 48)), r.ink)}
        <text x="1016" y="1268" text-anchor="end" class="sans" font-weight="700" font-size="26" fill="${r.ink}">${D.esc(v.usuario)}</text>`;
    },
  });

  // ============================================================ VIDEO
  const BOX = { sol: [SUN, INK], crema: [CREAM, INK], turquesa: [TEAL, INK], coral: [CORAL, INK], tinta: [INK, CREAM] };
  const BOX_OPTS = [["sol", "Tinta sobre sol"], ["crema", "Tinta sobre crema"], ["turquesa", "Tinta sobre turquesa"], ["coral", "Tinta sobre coral"], ["tinta", "Crema sobre tinta"]];

  add({
    id: "video_portada", cover: true, name: "Portada de Reel / video 9:16", group: "Video", w: 1080, h: 1920,
    fields: [foto("foto", "Foto o fotograma"), enfoque(), f.etiqueta("REEL"), { key: "titulo", label: "Título", type: "text", default: "ASÍ SE VIVE UNA PARTIDA." },
      { key: "caja", label: "Color de la caja del título", type: "select", options: BOX_OPTS, default: "sol" },
      { key: "play", label: "Mostrar botón de reproducción", type: "checkbox", default: true }, f.usuario],
    render(v) {
      const [fill, ink] = BOX[v.caja] || BOX.sol;
      let size = 120, tb;
      for (;;) { tb = D.textBox(540, 700, String(v.titulo).toUpperCase(), size, 900, fill, ink, { kind: "cond", weight: 800, maxLines: 3 }); if ((tb.width <= 940 && tb.height <= 400) || size <= 64) break; size -= 6; }
      return `${D.photo(0, 0, 1080, 1920, v.foto, { focus: v.enfoque, stroke: false, rx: 0, guide: [540, 1660], guideSize: 120 })}
        ${headerChip(64, 436, 1.25)}
        ${v.etiqueta ? D.pillAuto(540, 600, 76, INK, CREAM, v.etiqueta, 32, { anchor: "middle" }) : ""}
        ${tb.svg}
        ${v.play ? D.playBadge(540, Math.min(700 + tb.height + 170, 1270), 100) : ""}
        ${D.pillAuto(540, 1400, 84, CREAM, INK, v.usuario, 36, { anchor: "middle", stroke: INK })}`;
    },
  });

  add({
    id: "miniatura", name: "Miniatura de video 16:9", group: "Video", w: 1280, h: 720,
    fields: [foto("foto", "Foto o fotograma"), enfoque(), f.receta, f.etiqueta("PODCAST · EP. 07"),
      { key: "titulo", label: "Título", type: "text", default: "LA TABERNA DEL DRAGÓN" }, f.usuario],
    render(v) {
      const r = RECIPES[v.receta];
      let size = 110, lines;
      // ancho máximo 440: la franja diagonal llega a x = 512 abajo; con la sombra el titular no debe tocarla
      // prefiere 2 líneas grandes; solo pasa a 3 si el título no cabe en 2 a 86 px
      for (;;) { lines = D.wrapBalanced(String(v.titulo).toUpperCase(), size, 440, "cond", 800); if (lines.length <= 2 || (lines.length <= 3 && size <= 86) || size <= 56) break; size -= 6; }
      lines = lines.slice(0, 3);
      const lh = size * 0.95, y0 = 250 + size * 0.8;
      const title = lines.map((l, i) => D.headline(56, Math.round(y0 + i * lh), l, size, i === lines.length - 1 ? r.hl : r.ink, i === lines.length - 1 ? r.hlShadow : null, 6)).join("");
      return `${D.background(1280, 720, r.bg, r.light)}
        ${D.photo(0, 0, 1280, 720, v.foto, { focus: v.enfoque, stroke: false, path: "M640,0 H1280 V720 H540 Z", guide: [930, 330], guideSize: 110 })}
        <path d="M612,0 H640 L540,720 H512 Z" fill="${CREAM}"/><path d="M640,0 L540,720" stroke="${INK}" stroke-width="6"/>
        ${D.header(116, 86, 1.25, r.ink, "ESPACIO CULTURAL")}
        ${v.etiqueta ? D.pillAuto(56, 160, 66, r.ink === CREAM ? TEAL : INK, r.ink === CREAM ? INK : CREAM, v.etiqueta, 28) : ""}
        ${title}
        ${D.playBadge(1150, 590, 70)}
        <text x="56" y="672" class="sans" font-weight="700" font-size="30" fill="${r.ink}">${D.esc(v.usuario)}</text>`;
    },
  });

  add({
    id: "overlay_reel", name: "Capa de marca para Reel (transparente)", group: "Video", w: 1080, h: 1920, transparent: true,
    fields: [f.etiqueta(""), f.usuario, { key: "info", label: "Información (horario, lugar…)", type: "text", default: INFO },
      { key: "sello", label: "Mostrar cabecera con el logo", type: "checkbox", default: true },
      { key: "pos", label: "Posición de usuario e información", type: "select", options: [["izquierda", "Abajo a la izquierda"], ["centro", "Abajo al centro"]], default: "izquierda" }],
    render(v) {
      const c = v.pos === "centro";
      const o = (extra = {}) => (c ? { anchor: "middle", ...extra } : extra);
      const x = c ? 540 : 64;
      return `${v.sello ? headerChip(64, 250, 1.25) : ""}
        ${v.etiqueta ? D.pillAuto(64, v.sello ? 404 : 270, 72, INK, CREAM, v.etiqueta, 30) : ""}
        ${v.info ? D.pillAuto(x, 1306, 72, SUN, INK, v.info, 30, o({ stroke: INK })) : ""}
        ${D.pillAuto(x, 1396, 84, CREAM, INK, v.usuario, 36, o({ stroke: INK }))}`;
    },
  });

  function lowerThird(x, y, nombre, rol, s = 1, maxW = 1100) {
    const ns = D.fit(String(nombre).toUpperCase(), 64 * s, maxW - 210 * s), rs = D.fit(rol, 30 * s, maxW - 210 * s, "sans", 700);
    const w = Math.max(D.measure(String(nombre).toUpperCase(), "cond", ns), D.measure(rol, "sans", rs, 700)) + 210 * s;
    const h = 150 * s;
    return `<rect x="${x + 10 * s}" y="${y + 10 * s}" width="${w}" height="${h}" rx="${24 * s}" fill="${INK}" opacity="0.35"/>
      <rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${24 * s}" fill="${INK}"/>
      <rect x="${x}" y="${y + h - 12 * s}" width="${w}" height="${12 * s}" fill="${SUN}"/>
      <circle cx="${x + 80 * s}" cy="${y + h / 2 - 4 * s}" r="${54 * s}" fill="${CREAM}" stroke="${TEAL}" stroke-width="${5 * s}"/>
      <use href="#bowl" x="${x + 46 * s}" y="${y + h / 2 - 40 * s}" width="${68 * s}" height="${70 * s}"/>
      <text x="${x + 160 * s}" y="${y + 74 * s}" class="cond" font-size="${ns}" fill="${CREAM}">${D.esc(String(nombre).toUpperCase())}</text>
      <text x="${x + 162 * s}" y="${y + 116 * s}" class="sans" font-weight="700" font-size="${rs}" fill="${SUN}">${D.esc(rol)}</text>`;
  }
  const ltFields = [{ key: "nombre", label: "Nombre", type: "text", default: "Nombre Apellido" }, { key: "rol", label: "Rol / descripción", type: "text", default: "Narración · Tazón para Dos" }];
  add({ id: "tercio_inferior_h", name: "Rótulo de nombre 16:9 (transparente)", group: "Video", w: 1920, h: 1080, transparent: true, fields: ltFields, render: (v) => lowerThird(96, 790, v.nombre, v.rol, 1.2, 1300) });
  add({ id: "tercio_inferior_v", name: "Rótulo de nombre 9:16 (transparente)", group: "Video", w: 1080, h: 1920, transparent: true, fields: ltFields, render: (v) => lowerThird(64, 1130, v.nombre, v.rol, 1.05, 860) });

  add({
    id: "texto_pantalla", name: "Texto en pantalla 9:16 (transparente)", group: "Video", w: 1080, h: 1920, transparent: true,
    fields: [{ key: "texto", label: "Texto", type: "textarea", default: "¿Qué harías si tu personaje tuviera que elegir?" },
      { key: "caja", label: "Estilo", type: "select", options: BOX_OPTS, default: "tinta" },
      { key: "fuente", label: "Tipografía", type: "select", options: [["sans", "Texto (Barlow)"], ["cond", "Titular (Barlow Condensed)"]], default: "sans" },
      { key: "tam", label: "Tamaño", type: "number", default: 66 },
      { key: "pos", label: "Posición", type: "select", options: [["arriba", "Arriba"], ["centro", "Centro"], ["abajo", "Abajo (zona de subtítulos)"]], default: "abajo" }],
    render(v) {
      const [fill, ink] = BOX[v.caja] || BOX.tinta;
      const kind = v.fuente === "cond" ? "cond" : "sans";
      const txt = kind === "cond" ? String(v.texto).toUpperCase() : v.texto;
      const tb = D.textBox(540, 0, txt, Math.max(24, Math.min(120, Number(v.tam) || 54)), 900, fill, ink, { kind, weight: kind === "cond" ? 800 : 700, maxLines: 4 });
      const y = v.pos === "arriba" ? 440 : v.pos === "centro" ? 960 - tb.height / 2 : 1276 - tb.height;   // termina sobre la información de la capa de marca
      return `<g transform="translate(0,${Math.round(y)})">${tb.svg}</g>`;
    },
  });

  function endCard(w, h, v) {
    const r = RECIPES[v.receta];
    const H = w < h;   // vertical
    const icons = ["dado", "d20", "microfono"].map((ic, i) => {
      const cx = H ? 540 + (i - 1) * 200 : 1080 + i * 180, cy = H ? 1520 : 920;
      return `<circle cx="${cx}" cy="${cy}" r="72" fill="${[TEAL, CORAL, SUN][i] === r.bg ? CREAM : [TEAL, CORAL, SUN][i]}" stroke="${INK}" stroke-width="6"/>${D.icon(ic, cx, cy, 80)}`;
    }).join("");
    const seal = (cx, cy, rr) => `<circle cx="${cx + 12}" cy="${cy + 12}" r="${rr}" fill="${INK}"/><circle cx="${cx}" cy="${cy}" r="${rr}" fill="${CREAM}" stroke="${INK}" stroke-width="10"/><use href="#bowl" x="${cx - rr * 0.6}" y="${cy - rr * 0.63}" width="${rr * 1.2}" height="${rr * 1.24}"/>`;
    if (H) return `${D.background(w, h, r.bg, r.light)}${D.corner(w, ...r.corner, 260)}${seal(540, 560, 180)}
      ${D.headline(540, 920, v.linea1, D.fit(v.linea1, 130, 800), r.ink, null, 0, "middle")}
      ${D.headline(540, 1080, v.linea2, D.fit(v.linea2, 170, 770), r.hl, r.hlShadow, 10, "middle")}
      ${D.pillAuto(540, 1150, 104, r.bg === INK ? SUN : INK, r.bg === INK ? INK : CREAM, v.cta, D.fit(v.cta, 46, 680, "sans", 700, 2), { anchor: "middle" })}
      <text x="540" y="1350" text-anchor="middle" class="sans" font-weight="700" font-size="${D.fit(v.sub, 42, 790, "sans", 700)}" fill="${r.ink}">${D.esc(v.sub)}</text>${icons}
      ${D.sparkle(180, 360, 80, r.accent)}${D.sparkle(900, 820, 50, CREAM)}`;
    return `${D.background(w, h, r.bg, r.light)}${D.corner(w, ...r.corner, 260)}${seal(440, 540, 240)}
      ${D.headline(780, 400, v.linea1, D.fit(v.linea1, 120, 1060), r.ink)}
      ${D.headline(780, 560, v.linea2, D.fit(v.linea2, 160, 1040), r.hl, r.hlShadow, 10)}
      ${D.pillAuto(780, 610, 104, r.bg === INK ? SUN : INK, r.bg === INK ? INK : CREAM, v.cta, 46)}
      <text x="782" y="800" class="sans" font-weight="700" font-size="${D.fit(v.sub, 42, 1080, "sans", 700)}" fill="${r.ink}">${D.esc(v.sub)}</text>${icons}
      ${D.sparkle(160, 180, 80, r.accent)}`;
  }
  const endFields = [f.receta, { key: "linea1", label: "Línea 1", type: "text", default: "¿TE GUSTÓ?" }, { key: "linea2", label: "Línea 2 (destacada)", type: "text", default: "VEN A JUGAR." },
    { key: "cta", label: "Botón", type: "text", default: "@tazonparados" }, { key: "sub", label: "Texto inferior", type: "text", default: "tazon-para-dos.online · Sábados 11 a.m. – 9 p.m." }];
  add({ id: "tarjeta_final_v", name: "Tarjeta final de video 9:16", group: "Video", w: 1080, h: 1920, fields: endFields, render: (v) => endCard(1080, 1920, v) });
  add({ id: "tarjeta_final_h", name: "Tarjeta final de video 16:9", group: "Video", w: 1920, h: 1080, fields: endFields, render: (v) => endCard(1920, 1080, v) });

  add({
    id: "guia_zonas", name: "Guía de zonas seguras 9:16 (transparente)", group: "Video", w: 1080, h: 1920, transparent: true,
    fields: [{ key: "notas", label: "Mostrar etiquetas", type: "checkbox", default: true }],
    render(v) {
      const lab = (x, y, t, a = "start") => v.notas ? `<text x="${x}" y="${y}" class="sans" font-weight="700" font-size="26" fill="${INK}" text-anchor="${a}" letter-spacing="2">${t}</text>` : "";
      return `<rect x="0" y="0" width="1080" height="250" fill="${CORAL}" opacity="0.45"/>${lab(540, 140, "INTERFAZ (NOMBRE, AUDIO) · EVITAR TEXTO", "middle")}
        <rect x="0" y="1500" width="1080" height="420" fill="${CORAL}" opacity="0.45"/>${lab(540, 1720, "DESCRIPCIÓN Y BOTONES · EVITAR TEXTO", "middle")}
        <rect x="940" y="900" width="140" height="600" fill="${CORAL}" opacity="0.45"/>${lab(1010, 880, "BOTONES", "middle")}
        <rect x="64" y="285" width="952" height="1350" fill="none" stroke="${TEAL}" stroke-width="6" stroke-dasharray="18 12"/>${lab(80, 325, "RECORTE 4:5 EN LA CUADRÍCULA")}
        <rect x="64" y="250" width="876" height="1250" fill="none" stroke="${INK}" stroke-width="4"/>${lab(80, 1480, "ZONA SEGURA PARA TEXTO")}`;
    },
  });

  // ---- Marco de video: deja una ventana transparente 16:9 para poner clips horizontales en un Reel 9:16
  const roundRect = (x, y, w, h, r) => `M${x + r},${y} H${x + w - r} A${r},${r} 0 0 1 ${x + w},${y + r} V${y + h - r} A${r},${r} 0 0 1 ${x + w - r},${y + h} H${x + r} A${r},${r} 0 0 1 ${x},${y + h - r} V${y + r} A${r},${r} 0 0 1 ${x + r},${y} Z`;
  add({
    id: "marco_video", name: "Marco para video horizontal en Reel (transparente)", group: "Video", w: 1080, h: 1920, transparent: true,
    fields: [f.receta, f.etiqueta("SÁBADOS · 11 A.M. – 9 P.M."), { key: "titulo", label: "Título (arriba)", type: "text", default: "ASÍ SE VIVE TAZÓN PARA DOS" },
      { key: "texto", label: "Texto (debajo del video)", type: "textarea", default: "Jugamos en comunidad." }, f.usuario],
    render(v) {
      const r = RECIPES[v.receta];
      const W = { x: 60, y: 650, w: 960, h: 540, r: 26 };
      const win = roundRect(W.x, W.y, W.w, W.h, W.r);
      const full = "M0,0 H1080 V1920 H0 Z";
      const top = v.etiqueta ? 486 : 400;                       // debajo de la cabecera (y la etiqueta)
      let size = 100, lines;
      for (;;) {
        lines = D.wrapBalanced(String(v.titulo).toUpperCase(), size, 960, "cond", 800);
        const fits = lines.length <= 2 && top + size * (0.72 + (lines.length - 1) * 0.95) <= W.y - 28;
        if (fits || size <= 56) break;
        size -= 4;
      }
      lines = lines.slice(0, 2);
      const ty = Math.max(top + size * 0.72, W.y - 30 - (lines.length - 1) * size * 0.95);
      const title = lines.map((l, i) => D.headline(60, Math.round(ty + i * size * 0.95), l, size, i === lines.length - 1 ? r.hl : r.ink, i === lines.length - 1 ? r.hlShadow : null, 8)).join("");
      const tb = v.texto ? D.textBox(540, 1226, v.texto, 54, 800, r.bg === INK ? SUN : INK, r.bg === INK ? INK : CREAM, { maxLines: 2 }) : { svg: "", height: 0 };
      const userY = Math.max(1412, Math.round(1226 + tb.height + 30));   // con texto de 2 líneas la píldora baja para no tocar la caja
      return `<path fill-rule="evenodd" d="${full} ${win}" fill="${r.bg}"/><path fill-rule="evenodd" d="${full} ${win}" fill="url(#${r.light ? "dotsLight" : "dots"})"/>
        <path fill-rule="evenodd" d="${roundRect(W.x + 14, W.y + 14, W.w, W.h, W.r)} ${win}" fill="${INK}"/>
        <path d="${win}" fill="none" stroke="${INK}" stroke-width="10"/>
        ${D.corner(1080, ...r.corner, 260)}${headerChip(64, 250, 1.2)}
        ${v.etiqueta ? D.pillAuto(64, 398, 62, r.ink === CREAM ? TEAL : INK, r.ink === CREAM ? INK : CREAM, v.etiqueta, 26) : ""}
        ${title}${tb.svg}
        ${D.pillAuto(540, userY, 80, CREAM, INK, v.usuario, 34, { anchor: "middle", stroke: INK })}
        ${D.sparkle(1012, 1212, 56, r.accent)}`;
    },
  });

  add({
    id: "texto_pantalla_h", name: "Texto en pantalla 16:9 (transparente)", group: "Video", w: 1920, h: 1080, transparent: true,
    fields: [{ key: "texto", label: "Texto", type: "textarea", default: "Ven a jugar. Quédate a compartir." },
      { key: "caja", label: "Estilo", type: "select", options: BOX_OPTS, default: "tinta" },
      { key: "fuente", label: "Tipografía", type: "select", options: [["sans", "Texto (Barlow)"], ["cond", "Titular (Barlow Condensed)"]], default: "sans" },
      { key: "tam", label: "Tamaño", type: "number", default: 72 },
      { key: "pos", label: "Posición", type: "select", options: [["arriba", "Arriba"], ["centro", "Centro"], ["abajo", "Abajo (subtítulos)"]], default: "abajo" }],
    render(v) {
      const [fill, ink] = BOX[v.caja] || BOX.tinta;
      const kind = v.fuente === "cond" ? "cond" : "sans";
      const txt = kind === "cond" ? String(v.texto).toUpperCase() : v.texto;
      const tb = D.textBox(960, 0, txt, Math.max(24, Math.min(140, Number(v.tam) || 56)), 1500, fill, ink, { kind, weight: kind === "cond" ? 800 : 700, maxLines: 3 });
      const y = v.pos === "arriba" ? 230 : v.pos === "centro" ? 540 - tb.height / 2 : 1000 - tb.height;
      return `<g transform="translate(0,${Math.round(y)})">${tb.svg}</g>`;
    },
  });

  add({
    id: "overlay_video_h", name: "Capa de marca 16:9 (transparente)", group: "Video", w: 1920, h: 1080, transparent: true,
    fields: [f.etiqueta(""), f.usuario, { key: "info", label: "Información (horario, lugar…)", type: "text", default: INFO },
      { key: "sello", label: "Mostrar cabecera con el logo", type: "checkbox", default: true }],
    render(v) {
      return `${v.sello ? headerChip(56, 48, 1.25) : ""}
        ${v.etiqueta ? D.pillAuto(56, v.sello ? 200 : 56, 72, INK, CREAM, v.etiqueta, 30) : ""}
        ${D.pillAuto(1864, 56, 84, CREAM, INK, v.usuario, 36, { anchor: "end", stroke: INK })}
        ${v.info ? D.pillAuto(1864, 160, 72, SUN, INK, v.info, 30, { anchor: "end", stroke: INK }) : ""}`;
    },
  });

  // ============================================================ FOTOS (más formatos)
  // Líneas de titular que caben en maxW, bajando el tamaño hasta maxLines
  function fitLines(text, size, maxW, maxLines, min = 48) {
    let lines;
    for (;;) { lines = D.wrapBalanced(String(text).toUpperCase(), size, maxW, "cond", 800); if (lines.length <= maxLines || size <= min) break; size -= 4; }
    return { lines: lines.slice(0, maxLines), size };
  }

  add({
    id: "foto_polaroid", name: "Fotos instantáneas 4:5", group: "Fotos", w: 1080, h: 1350,
    fields: [foto("foto", "Foto principal"), enfoque(), { key: "pie", label: "Pie de la foto principal", type: "text", default: "la primera tirada de la noche" },
      foto("foto2", "Segunda foto (opcional)"), enfoque("enfoque2"), f.receta, f.invertir,
      { key: "titulo", label: "Título", type: "text", default: "RECUERDOS DE LA MESA." }, f.usuario],
    variants: INV_VARIANTS,
    render(v) {
      const r = rec(v);
      const two = !!v.foto2;
      const pola = (cx, cy, rot, w, href, focus, cap, tape) => {
        const pw = w - 80, h = pw + (cap !== null ? 200 : 80);
        const x = -w / 2, y = -h / 2;
        const cs = cap ? D.fit(cap, 44, pw, "sans", 600) : 0;
        return `<g transform="translate(${cx},${cy}) rotate(${rot})">
          <rect x="${x + 14}" y="${y + 14}" width="${w}" height="${h}" rx="10" fill="${INK}"/>
          <rect x="${x}" y="${y}" width="${w}" height="${h}" rx="10" fill="${CREAM}" stroke="${INK}" stroke-width="7"/>
          ${D.photo(x + 40, y + 40, pw, pw, href, { focus, rx: 4, strokeWidth: 5 })}
          ${cap ? `<text x="0" y="${y + pw + 135}" text-anchor="middle" class="sans" font-weight="600" font-style="italic" font-size="${cs}" fill="${INK}">${D.esc(cap)}</text>` : ""}
          <rect x="-80" y="${y - 28}" width="160" height="56" fill="${tape}" stroke="${INK}" stroke-width="4" transform="rotate(${-rot * 0.8 + 3} 0 ${y})"/></g>`;
      };
      const t = fitLines(v.titulo, 96, 950, 1, 56);
      return `${D.background(1080, 1350, r.bg, r.light)}${D.corner(1080, ...r.corner)}${D.header(110, 96, 1, r.ink)}
        ${two ? pola(820, 470, 8, 380, v.foto2, v.enfoque2, null, r.accent) : D.sparkle(930, 330, 80, r.accent) + D.sparkle(1000, 430, 36, CREAM)}
        ${pola(two ? 440 : 520, 690, -4, 720, v.foto, v.enfoque, v.pie, SUN)}
        ${D.headline(64, 1240, t.lines[0], t.size, r.ink)}
        <text x="1016" y="1305" text-anchor="end" class="sans" font-weight="700" font-size="28" fill="${r.ink}">${D.esc(v.usuario)}</text>`;
    },
  });

  add({
    id: "foto_comparada", name: "Dos fotos comparadas 4:5", group: "Fotos", w: 1080, h: 1350,
    fields: [foto("foto1", "Foto izquierda"), enfoque("enfoque1"), { key: "etiqueta1", label: "Etiqueta izquierda", type: "text", default: "PERSONAJE" },
      foto("foto2", "Foto derecha"), enfoque("enfoque2"), { key: "etiqueta2", label: "Etiqueta derecha", type: "text", default: "JUGADOR" },
      { key: "insignia", label: "Insignia central", type: "select", options: [["flecha", "Flecha"], ["vs", "VS"], ["ninguna", "Ninguna"]], default: "flecha" },
      f.receta, f.invertir, { key: "titulo", label: "Título", type: "text", default: "DETRÁS DE CADA PERSONAJE." },
      { key: "texto", label: "Texto (1 línea)", type: "text", default: "Hay alguien que lo imaginó." }, f.usuario],
    variants: INV_VARIANTS,
    render(v) {
      const r = rec(v);
      const L = "M64,170 H600 L480,1110 H64 Z", R = "M624,170 H1016 V1110 H504 Z";
      const badge = v.insignia === "vs"
        ? `<circle cx="562" cy="650" r="74" fill="${SUN}" stroke="${INK}" stroke-width="7"/><text x="562" y="680" text-anchor="middle" class="cond" font-size="84" fill="${INK}">VS</text>`
        : v.insignia === "flecha"
          ? `<circle cx="562" cy="650" r="74" fill="${SUN}" stroke="${INK}" stroke-width="7"/><path d="M522,650 H600 M574,620 L604,650 L574,680" fill="none" stroke="${INK}" stroke-width="12" stroke-linecap="round" stroke-linejoin="round"/>`
          : "";
      const t = fitLines(v.titulo, 90, 950, 1, 56);
      return `${D.background(1080, 1350, r.bg, r.light)}${D.corner(1080, ...r.corner, 150)}${D.header(110, 96, 1, r.ink)}
        <path d="M76,182 H1028 V1122 H76 Z" fill="${INK}"/>
        ${D.photo(64, 170, 536, 940, v.foto1, { focus: v.enfoque1, path: L })}
        ${D.photo(504, 170, 512, 940, v.foto2, { focus: v.enfoque2, path: R })}
        ${D.pillAuto(96, 200, 56, INK, CREAM, v.etiqueta1, 22)}${D.pillAuto(984, 1030, 56, CREAM, INK, v.etiqueta2, 22, { anchor: "end", stroke: INK })}
        ${badge}
        ${D.headline(64, 1225, t.lines[0], t.size, r.ink)}
        <text x="64" y="1290" class="sans" font-weight="600" font-size="${D.fit(v.texto, 32, 620, "sans", 600)}" fill="${r.ink}">${D.esc(v.texto)}</text>
        <text x="1016" y="1290" text-anchor="end" class="sans" font-weight="700" font-size="28" fill="${r.ink}">${D.esc(v.usuario)}</text>`;
    },
  });

  add({
    id: "foto_carrusel", name: "Carrusel de fotos (lámina) 4:5", group: "Fotos", w: 1080, h: 1350,
    fields: [foto(), enfoque(), f.receta, f.invertir, { key: "numero", label: "Número de lámina", type: "number", default: 2 }, { key: "total", label: "Total de láminas", type: "number", default: 5 },
      { key: "titulo", label: "Título", type: "text", default: "PRIMERO, LA MESA." },
      { key: "texto", label: "Texto (hasta 2 líneas)", type: "textarea", default: "Llegamos temprano, sacamos los dados y repartimos las fichas de personaje." },
      { key: "desliza", label: "Mostrar «Desliza»", type: "checkbox", default: true }, f.usuario],
    variants: INV_VARIANTS,
    render(v) {
      const r = rec(v);
      const num = `${Number(v.numero) || 1}/${Number(v.total) || 1}`;
      const t = fitLines(v.titulo, 84, 800, 1, 52);
      const p = D.paragraph(64, 1185, v.texto, 32, 950, r.ink, { maxLines: 2, lineHeight: 42 });
      return `${D.background(1080, 1350, r.bg, r.light)}
        ${D.photo(0, 0, 1080, 1010, v.foto, { focus: v.enfoque, stroke: false, path: "M0,0 H1080 V940 L0,1010 Z" })}
        <path d="M0,1010 L1080,940 L1080,980 L0,1050 Z" fill="${CREAM}"/><path d="M0,1010 L1080,940" stroke="${INK}" stroke-width="6"/>
        ${headerChip(48, 48, 1)}
        <circle cx="${960 + 8}" cy="${960 + 8}" r="76" fill="${INK}"/><circle cx="960" cy="960" r="76" fill="${SUN}" stroke="${INK}" stroke-width="7"/>
        <text x="960" y="${960 + D.fit(num, 64, 120) * 0.36}" text-anchor="middle" class="cond" font-size="${D.fit(num, 64, 120)}" fill="${INK}">${D.esc(num)}</text>
        ${D.headline(64, 1125, t.lines[0], t.size, r.ink)}
        ${p.svg}
        ${v.desliza ? D.pillAuto(1016, 1250, 60, r.ink === CREAM ? SUN : INK, r.ink === CREAM ? INK : CREAM, "DESLIZA →", 24, { anchor: "end" }) : ""}
        <text x="64" y="1290" class="sans" font-weight="700" font-size="28" fill="${r.ink}">${D.esc(v.usuario)}</text>`;
    },
  });

  add({
    id: "collage_4", name: "Collage de 4 fotos 1:1", group: "Fotos", w: 1080, h: 1080,
    fields: [foto("foto1", "Foto 1"), enfoque("enfoque1"), foto("foto2", "Foto 2"), enfoque("enfoque2"), foto("foto3", "Foto 3"), enfoque("enfoque3"), foto("foto4", "Foto 4"), enfoque("enfoque4"),
      f.receta, f.invertir, f.etiqueta(""), { key: "titulo", label: "Título", type: "text", default: "UN SÁBADO CUALQUIERA." }, f.usuario],
    variants: INV_VARIANTS,
    render(v) {
      const r = rec(v);
      const cells = [[64, 160], [550, 160], [64, 560], [550, 560]];
      const ph = cells.map(([x, y], i) => D.photo(x, y, 466, 380, v[`foto${i + 1}`], { focus: v[`enfoque${i + 1}`], shadow: true, shadowColor: r.shadow, rx: 22, strokeWidth: 6 })).join("");
      const t = fitLines(v.titulo, 80, 700, 1, 48);
      return `${D.background(1080, 1080, r.bg, r.light)}${D.corner(1080, ...r.corner, 150)}${D.header(112, 90, 1, r.ink)}
        ${ph}
        <circle cx="552" cy="562" r="88" fill="${INK}"/><circle cx="540" cy="550" r="88" fill="${CREAM}" stroke="${INK}" stroke-width="8"/>
        <use href="#bowl" x="487" y="495" width="106" height="110"/>
        ${v.etiqueta ? D.pillAuto(92, 186, 50, INK, CREAM, v.etiqueta, 20) : ""}
        ${D.headline(64, 1030, t.lines[0], t.size, r.ink)}
        <text x="1016" y="1030" text-anchor="end" class="sans" font-weight="700" font-size="26" fill="${r.ink}">${D.esc(v.usuario)}</text>`;
    },
  });

  add({
    id: "foto_evento", name: "Foto + datos del evento 4:5", group: "Fotos", w: 1080, h: 1350,
    fields: [foto(), enfoque(), f.receta, f.invertir, f.etiqueta("ESTE SÁBADO"),
      { key: "dia", label: "Día (número)", type: "text", default: "18" }, { key: "mes", label: "Mes (abreviado)", type: "text", default: "OCT" },
      { key: "titulo", label: "Título", type: "text", default: "NOCHE DE ROL ABIERTA." },
      { key: "hora", label: "Hora", type: "text", default: SCHEDULE ? `Sábado · ${SCHEDULE}` : "[HORA]" },
      { key: "lugar", label: "Lugar", type: "text", default: PLACE },
      { key: "cta", label: "Botón", type: "text", default: "ESCRÍBENOS PARA RESERVAR" }, f.usuario],
    variants: INV_VARIANTS,
    render(v) {
      const r = rec(v);
      const t = fitLines(v.titulo, 96, 950, 1, 56);
      const card = D.infoCard(64, 930, 952, [["reloj", v.hora], ["ubicacion", v.lugar]], 30);
      const date = v.dia ? `<g transform="translate(900,250) rotate(6)">
          <rect x="-96" y="-90" width="192" height="200" rx="22" fill="${INK}" transform="translate(10,10)"/>
          <rect x="-96" y="-90" width="192" height="200" rx="22" fill="${SUN}" stroke="${INK}" stroke-width="7"/>
          <rect x="-96" y="-90" width="192" height="56" rx="22" fill="${CORAL}" stroke="${INK}" stroke-width="7"/><rect x="-92" y="-50" width="184" height="14" fill="${CORAL}"/>
          <text x="0" y="-48" text-anchor="middle" class="sans" font-weight="700" font-size="${D.fit(v.mes, 30, 160, "sans", 700, 3)}" fill="${INK}" letter-spacing="3">${D.esc(String(v.mes).toUpperCase())}</text>
          <text x="0" y="88" text-anchor="middle" class="cond" font-size="${D.fit(v.dia, 120, 160)}" fill="${INK}">${D.esc(v.dia)}</text></g>` : "";
      return `${D.background(1080, 1350, r.bg, r.light)}${D.corner(1080, ...r.corner, 150)}${D.header(110, 96, 1, r.ink)}
        ${D.photo(64, 170, 952, 600, v.foto, { focus: v.enfoque, shadow: true, shadowColor: r.shadow })}
        ${v.etiqueta ? D.pillAuto(96, 200, 56, INK, CREAM, v.etiqueta, 22) : ""}
        ${date}
        ${D.headline(64, 880, t.lines[0], t.size, r.ink)}
        ${card.svg}
        ${v.cta ? D.pillAuto(64, 930 + card.height + 40, 76, r.ink === CREAM ? SUN : INK, r.ink === CREAM ? INK : CREAM, v.cta, 28, { shadow: r.ink !== CREAM }) : ""}
        <text x="1016" y="1305" text-anchor="end" class="sans" font-weight="700" font-size="28" fill="${r.ink}">${D.esc(v.usuario)}</text>`;
    },
  });

  add({
    id: "foto_pregunta", name: "Historia con pregunta (encuesta) 9:16", group: "Fotos", w: 1080, h: 1920,
    fields: [foto(), enfoque(), f.receta, f.invertir, f.etiqueta("PREGUNTA DE LA SEMANA"),
      { key: "pregunta", label: "Pregunta", type: "textarea", default: "¿Qué clase jugarías en tu primera partida?" },
      { key: "guia", label: "Mostrar recuadro para el sticker de Instagram", type: "checkbox", default: true }, f.usuario],
    variants: INV_VARIANTS,
    render(v) {
      const r = rec(v);
      const q = fitLines(v.pregunta, 104, 940, 3, 60);
      const qTop = 1040, lh = q.size * 1.02;
      const qsvg = q.lines.map((l, i) => D.headline(72, Math.round(qTop + q.size * 0.8 + i * lh), l, q.size, i === q.lines.length - 1 ? r.hl : r.ink, i === q.lines.length - 1 ? r.hlShadow : null, 8)).join("");
      const zy = Math.round(qTop + q.lines.length * lh + 70), zh = Math.max(200, 1560 - zy);
      return `${D.background(1080, 1920, r.bg, r.light)}${D.corner(1080, ...r.corner, 200)}
        ${D.photo(0, 0, 1080, 920, v.foto, { focus: v.enfoque, stroke: false, path: "M0,0 H1080 V840 L0,920 Z" })}
        <path d="M0,920 L1080,840 L1080,880 L0,960 Z" fill="${CREAM}"/><path d="M0,920 L1080,840" stroke="${INK}" stroke-width="6"/>
        ${headerChip(64, 250)}
        ${v.etiqueta ? D.pillAuto(72, 970, 56, r.ink === CREAM ? TEAL : INK, r.ink === CREAM ? INK : CREAM, v.etiqueta, 22) : ""}
        ${qsvg}
        ${v.guia ? `<rect x="140" y="${zy}" width="800" height="${zh}" rx="36" fill="${CREAM}" fill-opacity="0.35" stroke="${r.ink}" stroke-width="5" stroke-dasharray="20 14"/>
          <text data-guia="1" x="540" y="${zy + zh / 2 + 10}" text-anchor="middle" class="sans" font-weight="700" font-size="26" fill="${r.ink}" letter-spacing="3" opacity="0.8">PON AQUÍ LA ENCUESTA</text>` : ""}
        ${D.sparkle(990, zy + 30, 70, r.accent)}${D.sparkle(90, zy + zh - 10, 40, CREAM)}
        ${D.pillAuto(540, 1600, 60, CREAM, INK, v.usuario, 26, { anchor: "middle", stroke: INK })}`;
    },
  });

  add({
    id: "cuenta_regresiva", name: "Cuenta regresiva (historia) 9:16", group: "Fotos", w: 1080, h: 1920,
    fields: [foto("foto", "Foto (opcional)"), enfoque(), f.receta, f.invertir, { key: "numero", label: "Número", type: "text", default: "3" },
      { key: "unidad", label: "Unidad", type: "text", default: "DÍAS" }, { key: "evento", label: "Para qué", type: "text", default: "PARA LA NOCHE DE ROL." },
      { key: "fecha", label: "Fecha", type: "text", default: "SÁBADO 18 DE OCTUBRE" }, f.usuario],
    variants: INV_VARIANTS,
    render(v) {
      const r = rec(v);
      const ns = Math.min(360, D.fit(v.numero, 360, 480));
      const nw = D.measure(v.numero, "cond", ns);
      const us = D.fit(String(v.unidad).toUpperCase(), 140, 1016 - (64 + nw + 40));
      const ev = fitLines(v.evento, 80, 950, 1, 48);
      const ph = v.foto ? D.photo(64, 400, 952, 560, v.foto, { focus: v.enfoque, shadow: true, shadowColor: r.shadow }) : D.illustration("mixto", 540, 700, 0.85);
      return `${D.background(1080, 1920, r.bg, r.light)}${D.corner(1080, ...r.corner, 220)}${D.header(110, 320, 1, r.ink)}
        ${ph}
        ${D.headline(64, 1110, "FALTAN", 96, r.ink)}
        ${D.headline(64, 1420, v.numero, ns, r.hl, r.hlShadow, 14)}
        ${D.headline(64 + nw + 40, 1420, String(v.unidad).toUpperCase(), us, r.ink)}
        ${D.headline(64, 1520, ev.lines[0], ev.size, r.ink)}
        ${v.fecha ? D.pillAuto(64, 1560, 70, r.ink === CREAM ? SUN : INK, r.ink === CREAM ? INK : CREAM, v.fecha, 28) : ""}
        ${D.sparkle(960, 1180, 90, r.accent)}${D.sparkle(880, 1290, 40, CREAM)}
        <text x="1016" y="1660" text-anchor="end" class="sans" font-weight="700" font-size="30" fill="${r.ink}">${D.esc(v.usuario)}</text>`;
    },
  });

  // ---- Más plantillas de fotos (todas con combinación de color e «Invertir colores») ----
  const stripeOf = (r) => (r.bg === CREAM ? SUN : CREAM);   // franja entre bloques: crema, o sol si el fondo ya es crema
  const circlePath = (cx, cy, R) => `M${cx - R},${cy} a${R},${R} 0 1,0 ${2 * R},0 a${R},${R} 0 1,0 ${-2 * R},0 Z`;

  add({
    id: "foto_completa", name: "Foto a sangre con banda 4:5", group: "Fotos", w: 1080, h: 1350,
    fields: [foto(), enfoque(), f.receta, f.invertir, f.etiqueta("CRÓNICA"),
      { key: "titulo1", label: "Título línea 1", type: "text", default: "ASÍ SE VIVE" },
      { key: "titulo2", label: "Título línea 2 (destacada)", type: "text", default: "UN SÁBADO." },
      { key: "texto", label: "Texto (1 línea, opcional)", type: "text", default: "Juego, historias y comunidad." },
      { key: "sticker", label: "Sticker", type: "select", options: STICKER_OPTS, default: "d20" }, f.usuario],
    variants: INV_VARIANTS,
    render(v) {
      const r = rec(v);
      const block = "M0,990 L1080,900 V1350 H0 Z";
      const a = String(v.titulo1 || "").toUpperCase(), b = String(v.titulo2 || "").toUpperCase();
      const s1 = Math.min(96, D.fit(a, 96, 950)), s2 = Math.min(116, D.fit(b, 116, 940));
      const y1 = Math.round(1052 + s1 * 0.74), y2 = Math.round(y1 + s2 * 0.96);
      const us = D.fit(v.usuario, 26, 320, "sans", 700), uw = D.measure(v.usuario, "sans", us, 700);
      return `${D.photo(0, 0, 1080, 1000, v.foto, { focus: v.enfoque, stroke: false, path: "M0,0 H1080 V900 L0,990 Z", guide: [540, 480] })}
        <path d="${block}" fill="${r.bg}"/><path d="${block}" fill="url(#${r.light ? "dotsLight" : "dots"})"/>
        <path d="M0,990 L1080,900 L1080,938 L0,1028 Z" fill="${stripeOf(r)}"/><path d="M0,990 L1080,900" stroke="${INK}" stroke-width="6"/>
        ${D.corner(1080, ...r.corner, 170)}${headerChip(64, 64)}
        ${v.etiqueta ? D.pillAuto(64, 860, 56, INK, CREAM, v.etiqueta, 22) : ""}
        ${sticker(v.sticker, 930, 900, 0.9)}
        ${a ? D.headline(64, y1, a, s1, r.ink) : ""}
        ${D.headline(64, y2, b, s2, r.hl, r.hlShadow, 9)}
        ${v.texto ? `<text x="64" y="1296" class="sans" font-weight="600" font-size="${D.fit(v.texto, 30, 952 - uw - 60, "sans", 600)}" fill="${r.ink}">${D.esc(v.texto)}</text>` : ""}
        <text x="1016" y="1296" text-anchor="end" class="sans" font-weight="700" font-size="${us}" fill="${r.ink}">${D.esc(v.usuario)}</text>`;
    },
  });

  add({
    id: "foto_tira", name: "Tira de fotos (fotomatón) 9:16", group: "Fotos", w: 1080, h: 1920,
    fields: [foto("foto1", "Foto 1"), foto("foto2", "Foto 2"), foto("foto3", "Foto 3"), f.receta, f.invertir,
      { key: "titulo1", label: "Título (primera parte)", type: "text", default: "ASÍ NOS" },
      { key: "titulo2", label: "Título (parte destacada)", type: "text", default: "VIMOS." },
      { key: "pie", label: "Pie de la tira", type: "text", default: "sábado de juegos" },
      { key: "sticker", label: "Sticker", type: "select", options: STICKER_OPTS, default: "d20" }, f.usuario],
    variants: INV_VARIANTS,
    render(v) {
      const r = rec(v);
      const a = String(v.titulo1 || "").toUpperCase(), b = String(v.titulo2 || "").toUpperCase();
      // en una línea si cabe grande; si no, cada parte en su línea
      const one = Math.min(120, D.fit(`${a} ${b}`.trim(), 120, 940)), two = !!a && one < 96;
      const sa = two ? Math.min(100, D.fit(a, 100, 940)) : one, sb = two ? Math.min(110, D.fit(b, 110, 930)) : one;
      const x2 = two ? 64 : 64 + (a ? D.measure(`${a} `, "cond", one) : 0), ya = two ? 1560 : 1650;
      // tira de 700 px de ancho girada -3°, con la parte de arriba en y = 390; con título de dos líneas las fotos
      // son más bajas para que la tira termine antes del título
      const PH = two ? 280 : 330, GAP = 20, SH = 30 + 3 * PH + 2 * GAP + 90, TOP = -SH / 2, CY = 390 + SH / 2;
      const us = D.fit(v.usuario, 24, 260, "sans", 700), uw = D.measure(v.usuario, "sans", us, 700);
      const shots = [v.foto1, v.foto2, v.foto3].map((src, i) => D.photo(-320, TOP + 30 + i * (PH + GAP), 640, PH, src, { rx: 8, strokeWidth: 5, guideSize: 70 })).join("");
      return `${D.background(1080, 1920, r.bg, r.light)}${D.corner(1080, ...r.corner, 220)}${D.header(110, 300, 1, r.ink)}
        <g transform="translate(540,${CY}) rotate(-3)">
          <rect x="-336" y="${TOP + 14}" width="700" height="${SH}" rx="14" fill="${r.shadow || INK}"/>
          <rect x="-350" y="${TOP}" width="700" height="${SH}" rx="14" fill="${CREAM}" stroke="${INK}" stroke-width="7"/>
          ${shots}
          ${v.pie ? `<text x="-320" y="${TOP + SH - 42}" class="sans" font-weight="600" font-style="italic" font-size="${D.fit(v.pie, 30, 640 - uw - 30, "sans", 600)}" fill="${INK}">${D.esc(v.pie)}</text>` : ""}
          <text x="320" y="${TOP + SH - 42}" text-anchor="end" class="sans" font-weight="700" font-size="${us}" fill="${INK}">${D.esc(v.usuario)}</text>
        </g>
        ${sticker(v.sticker, 905, 440, 0.85)}
        ${D.sparkle(985, 1250, 70, r.accent)}${D.sparkle(110, 1500, 46, r.accent)}
        ${a ? D.headline(64, ya, a, sa, r.ink) : ""}
        ${D.headline(x2, 1650, b, sb, r.hl, r.hlShadow, 9)}`;
    },
  });

  add({
    id: "foto_mosaico", name: "Mosaico de 6 fotos 4:5", group: "Fotos", w: 1080, h: 1350,
    fields: [foto("foto1", "Foto ancha"), enfoque("enfoque1"), foto("foto2", "Foto 2"), foto("foto3", "Foto 3"), foto("foto4", "Foto 4"),
      foto("foto5", "Foto 5"), foto("foto6", "Foto 6"), f.receta, f.invertir, f.etiqueta("ÁLBUM"),
      { key: "titulo", label: "Título", type: "text", default: "LA JORNADA EN FOTOS." }, f.usuario],
    variants: INV_VARIANTS,
    render(v) {
      const r = rec(v);
      const o = (rx, focus) => ({ rx, focus, shadow: true, shadowColor: r.shadow, strokeWidth: 6, guideSize: 60 });
      const us = D.fit(v.usuario, 26, 320, "sans", 700), uw = D.measure(v.usuario, "sans", us, 700);
      return `${D.background(1080, 1350, r.bg, r.light)}${D.corner(1080, ...r.corner, 150)}${D.header(110, 96, 1, r.ink)}
        ${D.photo(64, 170, 952, 330, v.foto1, { ...o(22, v.enfoque1), guideSize: 90 })}
        ${D.photo(64, 524, 466, 290, v.foto2, o(18))}${D.photo(550, 524, 466, 290, v.foto3, o(18))}
        ${[v.foto4, v.foto5, v.foto6].map((src, i) => D.photo(64 + i * 324, 838, 304, 290, src, o(16))).join("")}
        ${v.etiqueta ? D.pillAuto(96, 200, 52, INK, CREAM, v.etiqueta, 22) : ""}
        ${D.sparkle(1010, 510, 64, r.accent)}${D.sparkle(48, 830, 40, r.accent)}
        ${D.headline(64, 1250, v.titulo, D.fit(v.titulo, 92, 952 - uw - 48), r.ink)}
        <text x="1016" y="1248" text-anchor="end" class="sans" font-weight="700" font-size="${us}" fill="${r.ink}">${D.esc(v.usuario)}</text>`;
    },
  });

  add({
    id: "foto_circulo", name: "Foto en círculo 1:1", group: "Fotos", w: 1080, h: 1080,
    fields: [foto(), enfoque(), f.receta, f.invertir, f.etiqueta("NUEVO EN LA MESA"),
      { key: "titulo", label: "Título", type: "text", default: "TE ESPERAMOS EN LA MESA." },
      { key: "texto", label: "Texto (1 línea)", type: "text", default: "Sábados de juego, historias y comunidad." },
      { key: "sticker", label: "Sticker", type: "select", options: STICKER_OPTS, default: "d20" }, f.usuario],
    variants: INV_VARIANTS,
    render(v) {
      const r = rec(v);
      const cx = 540, cy = 492, R = 290;
      const us = D.fit(v.usuario, 26, 300, "sans", 700), uw = D.measure(v.usuario, "sans", us, 700);
      return `${D.background(1080, 1080, r.bg, r.light)}${D.corner(1080, ...r.corner, 150)}${D.header(110, 96, 1, r.ink)}
        <circle cx="${cx + 16}" cy="${cy + 16}" r="${R}" fill="${r.shadow || INK}"/>
        ${D.photo(cx - R, cy - R, 2 * R, 2 * R, v.foto, { focus: v.enfoque, path: circlePath(cx, cy, R), strokeWidth: 9 })}
        ${v.etiqueta ? D.pillAuto(cx, cy + R - 34, 62, INK, CREAM, v.etiqueta, 24, { anchor: "middle" }) : ""}
        ${sticker(v.sticker, 830, 300, 0.85)}
        ${D.sparkle(200, 300, 70, r.accent)}${D.sparkle(250, 760, 40, r.accent)}
        ${D.headline(64, 918, v.titulo, D.fit(v.titulo, 92, 952), r.ink)}
        ${v.texto ? `<text x="64" y="980" class="sans" font-weight="600" font-size="${D.fit(v.texto, 30, 952 - uw - 60, "sans", 600)}" fill="${r.ink}">${D.esc(v.texto)}</text>` : ""}
        <text x="1016" y="980" text-anchor="end" class="sans" font-weight="700" font-size="${us}" fill="${r.ink}">${D.esc(v.usuario)}</text>`;
    },
  });

  // ============================================================ VIDEO (más formatos)
  function separador(w, h, v) {
    const r = rec(v);
    const H = w < h;
    const num = String(v.numero || "");
    const t = fitLines(v.titulo, H ? 150 : 140, H ? 800 : 960, 2, 70);
    const cx = H ? 540 : 470, cy = H ? 720 : 540, R = H ? 210 : 230;
    const circle = num ? `<circle cx="${cx + 14}" cy="${cy + 14}" r="${R}" fill="${INK}"/><circle cx="${cx}" cy="${cy}" r="${R}" fill="${SUN}" stroke="${INK}" stroke-width="12"/>
      <text x="${cx}" y="${cy + D.fit(num, 230, R * 1.5) * 0.36}" text-anchor="middle" class="cond" font-size="${D.fit(num, 230, R * 1.5)}" fill="${INK}">${D.esc(num)}</text>` : "";
    const lh = t.size * 0.95;
    const tx = H ? 540 : (num ? 800 : 960), anchor = H || !num ? "middle" : "start";
    const ty0 = H ? 1120 : 540 - ((t.lines.length - 1) * lh) / 2 + t.size * 0.3 - (v.subtitulo ? 30 : 0);
    const title = t.lines.map((l, i) => D.headline(tx, Math.round(ty0 + i * lh), l, t.size, i === t.lines.length - 1 ? r.hl : r.ink, i === t.lines.length - 1 ? r.hlShadow : null, 10, anchor)).join("");
    const sy = Math.round(ty0 + (t.lines.length - 1) * lh + (H ? 90 : 80));
    const sub = v.subtitulo ? `<text x="${tx}" y="${sy}" text-anchor="${anchor}" class="sans" font-weight="700" font-size="${D.fit(v.subtitulo, 40, H ? 800 : 1000, "sans", 700)}" fill="${r.ink}">${D.esc(v.subtitulo)}</text>` : "";
    const band = H ? `<path d="M0,1640 L1080,1560 L1080,1600 L0,1680 Z" fill="${CREAM}"/><path d="M0,1680 L1080,1600 V1920 H0 Z" fill="${r.block}"/><path d="M0,1680 L1080,1600 V1920 H0 Z" fill="url(#dots)"/>`
      : `<path d="M0,1000 L1920,940 L1920,964 L0,1024 Z" fill="${CREAM}"/><path d="M0,1024 L1920,964 V1080 H0 Z" fill="${r.block}"/>`;
    return `${D.background(w, h, r.bg, r.light)}${D.corner(w, ...r.corner, H ? 260 : 220)}${band}
      ${circle}${title}${sub}
      ${D.sparkle(H ? 200 : 140, H ? 420 : 160, 80, r.accent)}${D.sparkle(H ? 900 : 1780, H ? 1000 : 820, 50, CREAM)}`;
  }
  const sepFields = [f.receta, { key: "numero", label: "Número (opcional)", type: "text", default: "01" },
    { key: "titulo", label: "Título", type: "text", default: "LA PARTIDA." }, { key: "subtitulo", label: "Subtítulo (opcional)", type: "text", default: "Donde todo empieza a rodar." }];
  add({ id: "separador_v", name: "Separador de capítulo 9:16", group: "Video", w: 1080, h: 1920, fields: sepFields, render: (v) => separador(1080, 1920, v) });
  add({ id: "separador_h", name: "Separador de capítulo 16:9", group: "Video", w: 1920, h: 1080, fields: sepFields, render: (v) => separador(1920, 1080, v) });

  add({
    id: "audiograma", name: "Clip de podcast (audiograma) 1:1", group: "Video", w: 1080, h: 1080,
    fields: [foto("foto", "Foto o portada"), enfoque(), { key: "receta", label: "Combinación de color", type: "select", options: RECIPE_OPTS, default: "podcast" },
      f.etiqueta("PODCAST · EP. 07"), { key: "cita", label: "Frase del clip", type: "textarea", default: "En la mesa aprendimos que cada voz cuenta una parte de la historia." },
      { key: "episodio", label: "Episodio", type: "text", default: "La taberna del dragón" }, f.usuario],
    render(v) {
      const r = RECIPES[v.receta];
      let size = 58, lines;
      for (;;) { lines = D.wrap(String(v.cita).toUpperCase(), size, 950, "cond", 800); if (lines.length <= 3 || size <= 36) break; size -= 3; }
      lines = lines.slice(0, 3);
      const y0 = 790, lh = size * 1.0;
      const quote = lines.map((l, i) => `<text x="64" y="${Math.round(y0 + size * 0.8 + i * lh)}" class="cond" font-size="${size}" fill="${r.ink}">${D.esc(l)}</text>`).join("");
      const ey = Math.round(y0 + size * 0.8 + (lines.length - 1) * lh + 58);
      return `${D.background(1080, 1080, r.bg, r.light)}${D.corner(1080, ...r.corner, 150)}${D.header(112, 90, 1, r.ink)}
        ${D.photo(64, 160, 952, 470, v.foto, { focus: v.enfoque, shadow: true })}
        ${v.etiqueta ? D.pillAuto(92, 186, 52, r.ink === CREAM ? SUN : INK, r.ink === CREAM ? INK : CREAM, v.etiqueta, 20) : ""}
        ${D.playBadge(950, 600, 62)}
        ${D.waveform(64, 860, 720, 80, r.ink === CREAM ? TEAL : INK)}
        ${quote}
        <text x="64" y="${ey}" class="sans" font-weight="700" font-size="${D.fit("— " + v.episodio, 30, 640, "sans", 700)}" fill="${r.ink === CREAM ? SUN : r.ink}">— ${D.esc(v.episodio)}</text>
        <text x="1016" y="1040" text-anchor="end" class="sans" font-weight="700" font-size="26" fill="${r.ink}">${D.esc(v.usuario)}</text>`;
    },
  });

  // ============================================================ ESTILOS DE MARCA PARA REELS (banda, stickers, marco)
  // Etiqueta tipo cinta/sticker, girada, con sombra dura
  function tag(x, y, rot, text, size, fill, ink, kind = "sans", anchor = "start") {
    if (!text) return "";
    const cond = kind === "cond";
    const t = cond ? String(text).toUpperCase() : String(text);
    const w = D.measure(t, kind, size, cond ? 800 : 700, cond ? 1 : 2) + size * 1.1, h = size * 1.7;
    const x0 = anchor === "middle" ? -w / 2 : anchor === "end" ? -w : 0;
    return `<g transform="translate(${x},${y}) rotate(${rot})">
      <rect x="${x0 + 9}" y="${-h / 2 + 9}" width="${w}" height="${h}" rx="${h * 0.2}" fill="${INK}"/>
      <rect x="${x0}" y="${-h / 2}" width="${w}" height="${h}" rx="${h * 0.2}" fill="${fill}" stroke="${INK}" stroke-width="5"/>
      <text x="${x0 + w / 2}" y="${size * 0.36}" text-anchor="middle" class="${kind}" font-weight="${cond ? 800 : 700}" font-size="${size}" fill="${ink}" letter-spacing="${cond ? 1 : 2}">${D.esc(t)}</text></g>`;
  }
  const infoField = { key: "info", label: "Información (horario, lugar…)", type: "text", default: INFO };

  add({
    id: "overlay_reel_banda", name: "Capa de marca Reel: banda (transparente)", group: "Video", w: 1080, h: 1920, transparent: true,
    fields: [f.receta, f.etiqueta("SÁBADO DE JUEGOS"), f.usuario, infoField],
    render(v) {
      const r = RECIPES[v.receta];
      const top = "M0,0 H1080 V400 L0,470 Z", bot = "M0,1350 L1080,1300 L1080,1440 L0,1490 Z";
      return `<path d="${top}" fill="${r.bg}"/><path d="${top}" fill="url(#${r.light ? "dotsLight" : "dots"})"/>
        <path d="M0,470 L1080,400 L1080,430 L0,500 Z" fill="${CREAM}"/><path d="M0,500 L1080,430" stroke="${INK}" stroke-width="6"/>
        ${D.corner(1080, ...r.corner, 220)}
        ${D.header(140, 318, 1.55, r.ink)}
        ${v.etiqueta ? `<g transform="rotate(-4 900 420)">${D.pillAuto(1010, 384, 72, r.bg === SUN ? CORAL : SUN, INK, v.etiqueta, 30, { anchor: "end", stroke: INK, shadow: true })}</g>` : ""}
        <path d="M0,1336 L1080,1286 L1080,1300 L0,1350 Z" fill="${SUN}"/>
        <path d="${bot}" fill="${INK}"/><path d="${bot}" fill="url(#dotsLight)"/>
        ${v.info ? `<text x="64" y="1406" class="sans" font-weight="700" font-size="${D.fit(v.info, 30, 780, "sans", 700, 2)}" fill="${SUN}" letter-spacing="2">${D.esc(v.info)}</text>` : ""}
        <text x="64" y="1458" class="sans" font-weight="700" font-size="${D.fit(v.usuario, 40, 780, "sans", 700)}" fill="${CREAM}">${D.esc(v.usuario)}</text>
        ${D.sparkle(860, 1385, 50, SUN)}${D.sparkle(800, 1420, 22, CREAM)}`;
    },
  });

  add({
    id: "overlay_reel_stickers", name: "Capa de marca Reel: stickers (transparente)", group: "Video", w: 1080, h: 1920, transparent: true,
    fields: [f.etiqueta("SÁBADO DE JUEGOS"), f.usuario, infoField, { key: "sticker", label: "Sticker", type: "select", options: STICKER_OPTS, default: "d20" }],
    render(v) {
      const seal = `<g transform="translate(182,384) rotate(-8)"><circle cx="10" cy="10" r="104" fill="${INK}"/><circle r="104" fill="${CREAM}" stroke="${INK}" stroke-width="8"/>
        <use href="#bowl" x="-64" y="-66" width="128" height="132"/></g>`;
      return `${tag(290, 344, -4, "TAZÓN PARA DOS", 66, SUN, INK, "cond")}
        ${tag(308, 442, 2, "ESPACIO CULTURAL · ENGATIVÁ", 24, CREAM, INK)}
        ${seal}
        ${tag(110, 538, -3, v.etiqueta, D.fit(v.etiqueta, 30, 760, "sans", 700, 2), CORAL, INK)}
        ${sticker(v.sticker, 935, 350, 0.95)}
        ${D.sparkle(1000, 520, 54, SUN)}${D.sparkle(960, 580, 26, CREAM)}
        ${tag(64, 1328, 2, v.info, D.fit(v.info, 28, 780, "sans", 700, 2), SUN, INK)}
        ${tag(64, 1420, -3, v.usuario, D.fit(v.usuario, 36, 780, "sans", 700, 2), CREAM, INK)}`;
    },
  });

  // Marco para clips verticales: ventana transparente 960×1000 en (60, 400); montaje.py pone el clip ahí
  add({
    id: "marco_vertical", name: "Marco para video vertical en Reel (transparente)", group: "Video", w: 1080, h: 1920, transparent: true,
    fields: [f.receta, f.etiqueta("SÁBADO DE JUEGOS"), f.usuario, infoField, { key: "sticker", label: "Sticker", type: "select", options: STICKER_OPTS, default: "d20" }],
    render(v) {
      const r = RECIPES[v.receta];
      const W = { x: 60, y: 400, w: 960, h: 1000, r: 32 };
      const win = roundRect(W.x, W.y, W.w, W.h, W.r), full = "M0,0 H1080 V1920 H0 Z";
      const band = "M0,1666 L1080,1606 V1920 H0 Z";
      const dark = r.ink === CREAM;
      return `<path fill-rule="evenodd" d="${full} ${win}" fill="${r.bg}"/><path fill-rule="evenodd" d="${full} ${win}" fill="url(#${r.light ? "dotsLight" : "dots"})"/>
        <path d="M0,1640 L1080,1580 L1080,1606 L0,1666 Z" fill="${CREAM}"/><path d="${band}" fill="${r.block}"/><path d="${band}" fill="url(#dots)"/>
        <path fill-rule="evenodd" d="${roundRect(W.x + 16, W.y + 16, W.w, W.h, W.r)} ${win}" fill="${INK}"/>
        <path d="${win}" fill="none" stroke="${INK}" stroke-width="10"/>
        ${D.corner(1080, ...r.corner, 240)}
        ${headerChip(64, 250, 1.1)}
        ${v.etiqueta ? D.pillAuto(100, 368, 64, dark ? SUN : INK, dark ? INK : CREAM, v.etiqueta, D.fit(v.etiqueta, 28, 330, "sans", 700, 2), { allowSmall: true }) : ""}
        ${D.pillAuto(980, 368, 64, CREAM, INK, v.usuario, D.fit(v.usuario, 30, 330, "sans", 700, 2), { anchor: "end", stroke: INK, allowSmall: true })}
        ${sticker(v.sticker, 118, 1392, 0.8)}
        ${v.info ? D.pillAuto(560, 1430, 68, SUN, INK, v.info, D.fit(v.info, 28, 640, "sans", 700, 2), { anchor: "middle", stroke: INK, shadow: true }) : ""}
        ${D.sparkle(1000, 1440, 50, dark ? SUN : CREAM)}`;
    },
  });

  add({
    id: "overlay_video_h_banda", name: "Capa de marca 16:9: banda (transparente)", group: "Video", w: 1920, h: 1080, transparent: true,
    fields: [f.receta, f.etiqueta("SÁBADO DE JUEGOS"), f.usuario, infoField],
    render(v) {
      const r = RECIPES[v.receta];
      const top = "M0,0 H1920 V110 L0,170 Z";
      const info = v.info ? `<text x="1640" y="70" text-anchor="end" class="sans" font-weight="700" font-size="${D.fit(v.info, 30, 760, "sans", 700, 2)}" fill="${r.ink}" letter-spacing="2">${D.esc(v.info)}</text>` : "";
      return `<path d="${top}" fill="${r.bg}"/><path d="${top}" fill="url(#${r.light ? "dotsLight" : "dots"})"/>
        <path d="M0,170 L1920,110 L1920,134 L0,194 Z" fill="${CREAM}"/><path d="M0,194 L1920,134" stroke="${INK}" stroke-width="6"/>
        ${D.corner(1920, ...r.corner, 200)}
        ${D.header(96, 80, 1.2, r.ink)}
        ${info}
        <text x="1640" y="${v.info ? 116 : 90}" text-anchor="end" class="sans" font-weight="700" font-size="${D.fit(v.usuario, 36, 760, "sans", 700)}" fill="${r.ink}">${D.esc(v.usuario)}</text>
        ${v.etiqueta ? `<g transform="rotate(-3 56 230)">${D.pillAuto(56, 214, 72, r.bg === SUN ? CORAL : SUN, INK, v.etiqueta, 30, { stroke: INK, shadow: true })}</g>` : ""}`;
    },
  });

  add({
    id: "video_portada_banda", cover: true, name: "Portada de Reel: banda 9:16", group: "Video", w: 1080, h: 1920,
    fields: [foto("foto", "Foto o fotograma"), enfoque(), f.receta, f.etiqueta("REEL"),
      { key: "titulo", label: "Título", type: "text", default: "ASÍ SE VIVE UNA PARTIDA." },
      { key: "play", label: "Mostrar botón de reproducción", type: "checkbox", default: true }, f.usuario],
    render(v) {
      const r = RECIPES[v.receta];
      const block = "M0,0 H1080 V900 L0,980 Z";
      const t = fitLines(v.titulo, 116, 950, 2, 64);
      const lh = t.size * 0.98, y0 = 664 + t.size * 0.72;
      const title = t.lines.map((l, i) => D.headline(64, Math.round(y0 + i * lh), l, t.size, i === t.lines.length - 1 ? r.hl : r.ink, i === t.lines.length - 1 ? r.hlShadow : null, 10)).join("");
      return `${D.photo(0, 0, 1080, 1920, v.foto, { focus: v.enfoque, stroke: false, rx: 0, guide: [540, 1660], guideSize: 120 })}
        <path d="${block}" fill="${r.bg}"/><path d="${block}" fill="url(#${r.light ? "dotsLight" : "dots"})"/>
        <path d="M0,980 L1080,900 L1080,936 L0,1016 Z" fill="${CREAM}"/><path d="M0,1016 L1080,936" stroke="${INK}" stroke-width="7"/>
        ${D.corner(1080, ...r.corner, 240)}
        ${D.header(150, 480, 1.6, r.ink)}
        ${v.etiqueta ? D.pillAuto(64, 570, 64, r.ink === CREAM ? SUN : INK, r.ink === CREAM ? INK : CREAM, v.etiqueta, 28) : ""}
        ${title}
        ${v.play ? D.playBadge(540, 1190, 110) : ""}
        ${D.pillAuto(540, 1360, 84, CREAM, INK, v.usuario, D.fit(v.usuario, 36, 760, "sans", 700, 2), { anchor: "middle", stroke: INK, shadow: true })}`;
    },
  });

  add({
    id: "aviso_nuevo_reel", name: "Historia «Nuevo Reel» 9:16", group: "Video", w: 1080, h: 1920, safe: "story",
    fields: [f.receta, { key: "titulo", label: "Título", type: "text", default: "NUEVO REEL." },
      { key: "texto", label: "Texto", type: "text", default: "Así se vive un sábado de juegos." },
      { key: "cta", label: "Botón", type: "text", default: "TÓCALO PARA VERLO" },
      { key: "guia", label: "Mostrar recuadro donde va el Reel", type: "checkbox", default: true }, f.usuario],
    render(v) {
      const r = RECIPES[v.receta];
      const t = fitLines(v.titulo, 150, 950, 1, 80);
      const box = { x: 190, y: 600, w: 700, h: 800 };
      const dark = r.ink === CREAM;
      return `${D.background(1080, 1920, r.bg, r.light)}${D.corner(1080, ...r.corner, 240)}
        ${headerChip(64, 250, 1.1)}
        ${D.headline(64, 500, t.lines[0], t.size, r.hl, r.hlShadow, 10)}
        <text x="64" y="562" class="sans" font-weight="700" font-size="${D.fit(v.texto, 38, 950, "sans", 700)}" fill="${r.ink}">${D.esc(v.texto)}</text>
        ${v.guia ? `<rect x="${box.x}" y="${box.y}" width="${box.w}" height="${box.h}" rx="40" fill="${CREAM}" fill-opacity="0.35" stroke="${r.ink}" stroke-width="6" stroke-dasharray="22 14"/>
          <text data-guia="1" x="540" y="${box.y + box.h / 2}" text-anchor="middle" class="sans" font-weight="700" font-size="28" fill="${r.ink}" letter-spacing="3" opacity="0.8">PON AQUÍ EL REEL</text>` : ""}
        ${D.sparkle(120, 760, 70, r.accent)}${D.sparkle(970, 1300, 80, SUN)}${D.sparkle(1000, 1200, 30, CREAM)}
        <path d="M540,1428 v44 m-22,-22 l22,22 l22,-22" fill="none" stroke="${r.ink}" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>
        ${D.pillAuto(540, 1500, 90, dark ? SUN : INK, dark ? INK : CREAM, v.cta, D.fit(v.cta, 38, 800, "sans", 700, 2), { anchor: "middle", shadow: !dark })}
        <text x="540" y="1650" text-anchor="middle" class="sans" font-weight="700" font-size="34" fill="${r.ink}">${D.esc(v.usuario)}</text>`;
    },
  });

  // ============================================================ PROPUESTAS DE DIRECCIÓN VISUAL (A editorial · B zine · C bloques)
  const MUTED = D.C.muted;
  // Firma pequeña: sello + nombre. y = línea base del nombre. anchor "end" alinea a la derecha.
  function firma(x, y, s, ink, anchor = "start") {
    const w = 64 * s + D.measure("TAZÓN PARA DOS", "cond", 30 * s, 800, 1);
    const x0 = anchor === "end" ? x - w : x;
    return `<circle cx="${x0 + 26 * s}" cy="${y - 11 * s}" r="${26 * s}" fill="${CREAM}" stroke="${INK}" stroke-width="${3 * s}"/>
      <use href="#bowl" x="${x0 + 10 * s}" y="${y - 28 * s}" width="${32 * s}" height="${33 * s}"/>
      <text x="${x0 + 64 * s}" y="${y}" class="cond" font-size="${30 * s}" fill="${ink}" letter-spacing="1">TAZÓN PARA DOS</text>`;
  }
  // Titular en dos líneas del mismo tamaño
  function twoTitle(t1, t2, max, maxW, min = 60) {
    const a = String(t1 || "").toUpperCase(), b = String(t2 || "").toUpperCase();
    const size = Math.max(min, Math.min(D.fit(a, max, maxW), b ? D.fit(b, max, maxW) : max));
    return { a, b, size };
  }
  // Recorte de titular tipo etiqueta (zine)
  function cutout(x, cy, rot, text, size, fill, ink) {
    const t = String(text || "").toUpperCase();
    if (!t) return "";
    const w = D.measure(t, "cond", size, 800, 1) + size * 0.62, h = size * 1.14;
    return `<g transform="translate(${x},${cy}) rotate(${rot})">
      <rect x="10" y="${-h / 2 + 10}" width="${w}" height="${h}" rx="${size * 0.08}" fill="${INK}"/>
      <rect x="0" y="${-h / 2}" width="${w}" height="${h}" rx="${size * 0.08}" fill="${fill}" stroke="${INK}" stroke-width="6"/>
      <text x="${size * 0.31}" y="${size * 0.36}" class="cond" font-size="${size}" fill="${ink}" letter-spacing="1">${D.esc(t)}</text></g>`;
  }
  const cutoutSize = (text, max, maxW) => Math.min(max, D.fit(String(text || "").toUpperCase(), max, maxW - max * 0.62));
  function dateTile(cx, cy, rot, dia, mes, s = 1) {
    if (!dia) return "";
    const m = String(mes || "").toUpperCase();
    return `<g transform="translate(${cx},${cy}) rotate(${rot}) scale(${s})">
      <rect x="-86" y="-80" width="192" height="200" rx="22" fill="${INK}"/>
      <rect x="-96" y="-90" width="192" height="200" rx="22" fill="${CREAM}" stroke="${INK}" stroke-width="7"/>
      <path d="M-96,-34 V-68 A22,22 0 0 1 -74,-90 H74 A22,22 0 0 1 96,-68 V-34 Z" fill="${CORAL}" stroke="${INK}" stroke-width="7"/>
      <text x="0" y="-50" text-anchor="middle" class="sans" font-weight="700" font-size="${D.fit(m, 30, 160, "sans", 700, 3)}" fill="${INK}" letter-spacing="3">${D.esc(m)}</text>
      <text x="0" y="86" text-anchor="middle" class="cond" font-size="${D.fit(dia, 120, 160)}" fill="${INK}">${D.esc(dia)}</text></g>`;
  }
  const tape = (x, y, w, rot, fill = SUN) => `<rect x="${x - w / 2}" y="${y - 26}" width="${w}" height="52" fill="${fill}" stroke="${INK}" stroke-width="4" transform="rotate(${rot} ${x} ${y})"/>`;
  const motif = (cx, cy, R, rot, o = 0.1) => `<g opacity="${o}">${D.d20(cx, cy, R, rot, false, "none", "none")}</g>`;
  const arch = (x, y, w, h) => `M${x},${y + h} V${y + w / 2} A${w / 2},${w / 2} 0 0 1 ${x + w},${y + w / 2} V${y + h} Z`;
  const circ = (cx, cy, r) => `M${cx - r},${cy} A${r},${r} 0 1 0 ${cx + r},${cy} A${r},${r} 0 1 0 ${cx - r},${cy} Z`;
  const pf = {
    titulo1: { key: "titulo1", label: "Titular línea 1", type: "text", default: "NOCHE DE ROL" },
    titulo2: { key: "titulo2", label: "Titular línea 2 (destacada)", type: "text", default: "ABIERTA." },
    dia: { key: "dia", label: "Día (número)", type: "text", default: "18" },
    mes: { key: "mes", label: "Mes (abreviado)", type: "text", default: "OCT" },
    lugar: { key: "lugar", label: "Lugar", type: "text", default: PLACE },
    pie: { key: "pie", label: "Pie de foto", type: "text", default: "la mesa de los sábados" },
  };

  // ---------- A · EDITORIAL
  add({
    id: "editorial_post", name: "Editorial: post 4:5", group: "Editorial", w: 1080, h: 1350,
    fields: [foto(), enfoque(), f.etiqueta("AGENDA · SÁBADO 18 OCT"), pf.titulo1, pf.titulo2, pf.lugar],
    render(v) {
      const t = twoTitle(v.titulo1, v.titulo2, 132, 968);
      const y1 = 962 + t.size * 0.74, y2 = y1 + t.size * 0.94;
      return `<rect width="1080" height="1350" fill="${CREAM}"/>
        ${D.photo(48, 48, 984, 790, v.foto, { focus: v.enfoque, stroke: false, rx: 6 })}
        ${v.etiqueta ? `<text x="54" y="924" class="sans" font-weight="700" font-size="${D.fit(String(v.etiqueta).toUpperCase(), 26, 960, "sans", 700, 5)}" fill="${CORAL}" letter-spacing="5">${D.esc(String(v.etiqueta).toUpperCase())}</text>` : ""}
        <text x="50" y="${Math.round(y1)}" class="cond" font-size="${t.size}" fill="${INK}">${D.esc(t.a)}</text>
        <text x="50" y="${Math.round(y2)}" class="cond" font-size="${t.size}" fill="${CORAL}">${D.esc(t.b)}</text>
        <rect x="54" y="1228" width="972" height="4" fill="${INK}"/>
        ${firma(54, 1296, 1, INK)}
        <text x="1026" y="1293" text-anchor="end" class="sans" font-weight="600" font-size="${D.fit(v.lugar, 24, 560, "sans", 600)}" fill="${MUTED}">${D.esc(v.lugar)}</text>`;
    },
  });
  add({
    id: "editorial_historia", name: "Editorial: historia 9:16", group: "Editorial", w: 1080, h: 1920, safe: "story",
    fields: [foto(), enfoque(), f.etiqueta("AGENDA · SÁBADO 18 OCT"), pf.titulo1, pf.titulo2,
      { key: "texto", label: "Texto (1 línea)", type: "text", default: "Trae a tu grupo o ven a conocer uno nuevo." }],
    render(v) {
      const t = twoTitle(v.titulo1, v.titulo2, 150, 968);
      const y1 = 1290 + t.size * 0.74, y2 = y1 + t.size * 0.94;
      return `<rect width="1080" height="1920" fill="${CREAM}"/>
        ${D.photo(48, 48, 984, 1140, v.foto, { focus: v.enfoque, stroke: false, rx: 6 })}
        ${v.etiqueta ? `<text x="54" y="1262" class="sans" font-weight="700" font-size="${D.fit(String(v.etiqueta).toUpperCase(), 26, 560, "sans", 700, 5)}" fill="${CORAL}" letter-spacing="5">${D.esc(String(v.etiqueta).toUpperCase())}</text>` : ""}
        ${firma(1026, 1266, 0.95, INK, "end")}
        <text x="50" y="${Math.round(y1)}" class="cond" font-size="${t.size}" fill="${INK}">${D.esc(t.a)}</text>
        <text x="50" y="${Math.round(y2)}" class="cond" font-size="${t.size}" fill="${CORAL}">${D.esc(t.b)}</text>
        <text x="54" y="1618" class="sans" font-weight="600" font-size="${D.fit(v.texto, 36, 968, "sans", 600)}" fill="${INK}">${D.esc(v.texto)}</text>`;
    },
  });
  add({
    id: "editorial_reel", cover: true, name: "Editorial: portada de Reel", group: "Editorial", w: 1080, h: 1920,
    fields: [foto("foto", "Foto o fotograma"), enfoque(), f.etiqueta("REEL · SÁBADO DE JUEGOS"), pf.titulo1, pf.titulo2, f.usuario],
    render(v) {
      const t = twoTitle(v.titulo1, v.titulo2, 124, 880);
      const y1 = 1080 + t.size * 0.74, y2 = y1 + t.size * 0.94;
      return `${D.photo(0, 0, 1080, 1920, v.foto, { focus: v.enfoque, stroke: false, rx: 0 })}
        <rect x="56" y="980" width="968" height="476" rx="10" fill="${CREAM}"/>
        ${v.etiqueta ? `<text x="100" y="1050" class="sans" font-weight="700" font-size="${D.fit(String(v.etiqueta).toUpperCase(), 24, 880, "sans", 700, 5)}" fill="${CORAL}" letter-spacing="5">${D.esc(String(v.etiqueta).toUpperCase())}</text>` : ""}
        <text x="96" y="${Math.round(y1)}" class="cond" font-size="${t.size}" fill="${INK}">${D.esc(t.a)}</text>
        <text x="96" y="${Math.round(y2)}" class="cond" font-size="${t.size}" fill="${CORAL}">${D.esc(t.b)}</text>
        <rect x="100" y="1332" width="880" height="4" fill="${INK}"/>
        ${firma(100, 1402, 0.95, INK)}
        <text x="980" y="1398" text-anchor="end" class="sans" font-weight="700" font-size="${D.fit(v.usuario, 26, 420, "sans", 700)}" fill="${INK}">${D.esc(v.usuario)}</text>`;
    },
  });

  // ---------- B · MESA / ZINE
  function zineCard(cx, cy, rot, w, h, v, capSize = 34) {
    const pw = w - 60, ph = h - 140;
    return `<g transform="translate(${cx},${cy}) rotate(${rot})">
      <rect x="${-w / 2 + 16}" y="${-h / 2 + 16}" width="${w}" height="${h}" rx="8" fill="${INK}"/>
      <rect x="${-w / 2}" y="${-h / 2}" width="${w}" height="${h}" rx="8" fill="${CREAM}" stroke="${INK}" stroke-width="7"/>
      ${D.photo(-pw / 2, -h / 2 + 30, pw, ph, v.foto, { focus: v.enfoque, rx: 4, strokeWidth: 5 })}
      ${v.pie ? `<text x="0" y="${h / 2 - 40}" text-anchor="middle" class="sans" font-weight="600" font-style="italic" font-size="${D.fit(v.pie, capSize, pw, "sans", 600)}" fill="${INK}">${D.esc(v.pie)}</text>` : ""}
      ${tape(0, -h / 2, 200, -rot * 1.5 + 2)}</g>`;
  }
  add({
    id: "zine_post", name: "Mesa/Zine: post 4:5", group: "Mesa / Zine", w: 1080, h: 1350,
    fields: [foto(), enfoque(), pf.pie, pf.titulo1, pf.titulo2, pf.dia, pf.mes, pf.lugar, f.usuario],
    render(v) {
      const s1 = cutoutSize(v.titulo1, 104, 690), s2 = cutoutSize(v.titulo2, 118, 690);
      return `${D.background(1080, 1350, TEAL)}${motif(930, 1190, 330, 14)}
        ${D.header(104, 72, 1.0, INK)}
        ${zineCard(540, 548, -3, 860, 720, v)}
        ${D.sparkle(1010, 160, 64, SUN)}${D.sparkle(1040, 250, 28, CREAM)}${D.d6(110, 880, 0.9, -16)}
        ${cutout(56, 1000, -2, v.titulo1, s1, SUN, INK)}
        ${cutout(70, 1146, 1.5, v.titulo2, s2, INK, CREAM)}
        ${dateTile(890, 1075, 7, v.dia, v.mes, 0.95)}
        <text x="64" y="1306" class="sans" font-weight="700" font-size="${D.fit(v.lugar, 26, 560, "sans", 700)}" fill="${INK}">${D.esc(v.lugar)}</text>
        <text x="1016" y="1306" text-anchor="end" class="sans" font-weight="700" font-size="${D.fit(v.usuario, 26, 360, "sans", 700)}" fill="${INK}">${D.esc(v.usuario)}</text>`;
    },
  });
  add({
    id: "zine_historia", name: "Mesa/Zine: historia 9:16", group: "Mesa / Zine", w: 1080, h: 1920, safe: "story",
    fields: [foto(), enfoque(), pf.pie, pf.titulo1, pf.titulo2, pf.dia, pf.mes, pf.lugar, f.usuario],
    render(v) {
      const s1 = cutoutSize(v.titulo1, 112, 680), s2 = cutoutSize(v.titulo2, 126, 680);
      return `${D.background(1080, 1920, CORAL)}${motif(900, 1700, 380, -10, 0.12)}
        ${D.header(132, 300, 1.1, INK)}
        ${zineCard(540, 830, 3, 900, 860, v, 38)}
        ${D.sparkle(990, 330, 72, SUN)}${D.sparkle(1030, 430, 30, CREAM)}${D.d6(118, 450, 0.95, -16)}
        ${cutout(56, 1376, -2, v.titulo1, s1, SUN, INK)}
        ${cutout(72, 1528, 1.5, v.titulo2, s2, INK, CREAM)}
        ${dateTile(888, 1450, 7, v.dia, v.mes, 0.95)}
        <text x="64" y="1650" class="sans" font-weight="700" font-size="${D.fit(v.lugar, 28, 560, "sans", 700)}" fill="${INK}">${D.esc(v.lugar)}</text>
        <text x="1016" y="1650" text-anchor="end" class="sans" font-weight="700" font-size="${D.fit(v.usuario, 28, 360, "sans", 700)}" fill="${INK}">${D.esc(v.usuario)}</text>`;
    },
  });
  add({
    id: "zine_reel", cover: true, name: "Mesa/Zine: portada de Reel", group: "Mesa / Zine", w: 1080, h: 1920,
    fields: [foto("foto", "Foto o fotograma"), enfoque(), f.etiqueta("SÁBADO DE JUEGOS"), pf.titulo1, pf.titulo2, f.usuario],
    render(v) {
      const s1 = cutoutSize(v.titulo1, 120, 820), s2 = cutoutSize(v.titulo2, 136, 820);
      return `${D.photo(0, 0, 1080, 1920, v.foto, { focus: v.enfoque, stroke: false, rx: 0 })}
        ${tag(64, 900, -4, v.etiqueta, D.fit(v.etiqueta, 30, 600, "sans", 700, 2), CORAL, INK)}
        ${cutout(56, 1030, -2, v.titulo1, s1, SUN, INK)}
        ${cutout(70, 1196, 1.5, v.titulo2, s2, INK, CREAM)}
        ${D.d20(905, 800, 110, 14)}${D.sparkle(800, 700, 60, SUN)}${D.sparkle(990, 950, 34, CREAM)}
        <g transform="rotate(-3 200 1360)"><circle cx="${118 + 10}" cy="${1360 + 10}" r="62" fill="${INK}"/><circle cx="118" cy="1360" r="62" fill="${CREAM}" stroke="${INK}" stroke-width="6"/>
          <use href="#bowl" x="80" y="1321" width="76" height="78"/></g>
        ${tag(196, 1364, -3, "TAZÓN PARA DOS", 40, SUN, INK, "cond")}
        ${tag(200, 1430, 2, v.usuario, D.fit(v.usuario, 26, 420, "sans", 700, 2), CREAM, INK)}`;
    },
  });

  // ---------- C · BLOQUES
  add({
    id: "bloques_post", name: "Bloques: post 4:5", group: "Bloques", w: 1080, h: 1350,
    fields: [foto(), enfoque(), pf.dia, pf.mes, { key: "semana", label: "Día de la semana", type: "text", default: "SÁBADO" },
      pf.titulo1, pf.titulo2, { key: "info", label: "Información", type: "text", default: SCHEDULE ? `${SCHEDULE.toUpperCase()} · ENGATIVÁ` : "" }, f.usuario],
    render(v) {
      const ds = Math.min(380, D.fit(v.dia, 380, 470));
      const t = twoTitle(v.titulo1, v.titulo2, 118, 968, 56);
      const A = arch(560, 64, 456, 700);
      return `${D.background(1080, 1350, CORAL)}
        <path d="${arch(578, 82, 456, 700)}" fill="${TEAL}" stroke="${INK}" stroke-width="7"/>
        ${D.photo(560, 64, 456, 700, v.foto, { focus: v.enfoque, path: A, strokeWidth: 8 })}
        ${D.headline(44, 420, v.dia, ds, CREAM, INK, 16)}
        <text x="54" y="540" class="cond" font-size="${D.fit(String(v.mes).toUpperCase(), 120, 470)}" fill="${INK}">${D.esc(String(v.mes).toUpperCase())}</text>
        <text x="58" y="600" class="sans" font-weight="700" font-size="${D.fit(String(v.semana).toUpperCase(), 30, 460, "sans", 700, 6)}" fill="${INK}" letter-spacing="6">${D.esc(String(v.semana).toUpperCase())}</text>
        ${D.sparkle(470, 690, 60, SUN)}${D.sparkle(400, 740, 26, CREAM)}
        <path d="M0,872 L1080,812 L1080,842 L0,902 Z" fill="${SUN}"/>
        <path d="M0,902 L1080,842 V1350 H0 Z" fill="${INK}"/><path d="M0,902 L1080,842 V1350 H0 Z" fill="url(#dotsLight)"/>
        <text x="50" y="${Math.round(950 + t.size * 0.74)}" class="cond" font-size="${t.size}" fill="${CREAM}">${D.esc(t.a)}</text>
        ${D.headline(50, Math.round(950 + t.size * 1.68), t.b, t.size, SUN, TEAL, 8)}
        ${v.info ? `<text x="54" y="1232" class="sans" font-weight="700" font-size="${D.fit(v.info, 28, 968, "sans", 700, 3)}" fill="${CREAM}" letter-spacing="3">${D.esc(v.info)}</text>` : ""}
        ${firma(54, 1306, 1, CREAM)}
        <text x="1026" y="1302" text-anchor="end" class="sans" font-weight="700" font-size="${D.fit(v.usuario, 26, 460, "sans", 700)}" fill="${SUN}">${D.esc(v.usuario)}</text>`;
    },
  });
  add({
    id: "bloques_historia", name: "Bloques: historia 9:16", group: "Bloques", w: 1080, h: 1920, safe: "story",
    fields: [foto(), enfoque(), pf.titulo1, pf.titulo2, { key: "info", label: "Información", type: "text", default: SCHEDULE ? `SÁBADOS · ${SCHEDULE.toUpperCase()}` : "" }, f.usuario],
    render(v) {
      const t = twoTitle(v.titulo1, v.titulo2, 124, 960, 60);
      const y1 = Math.round(1300 + t.size * 0.74), y2 = Math.round(y1 + t.size * 1.04);
      const cx = 540, cy = 770, R = 320;
      const orbit = (a, el) => { const r = 400, x = cx + r * Math.cos(a), y = cy + r * Math.sin(a); return el(x, y); };
      return `${D.background(1080, 1920, TEAL)}${D.corner(1080, SUN, CORAL, 240)}
        ${D.header(132, 300, 1.15, INK)}
        <circle cx="${cx}" cy="${cy}" r="400" fill="none" stroke="${INK}" stroke-width="5" stroke-dasharray="2 22" stroke-linecap="round"/>
        <circle cx="${cx + 20}" cy="${cy + 20}" r="${R}" fill="${SUN}" stroke="${INK}" stroke-width="7"/>
        ${D.photo(cx - R, cy - R, 2 * R, 2 * R, v.foto, { focus: v.enfoque, path: circ(cx, cy, R), strokeWidth: 8 })}
        ${orbit(-0.55, (x, y) => D.d20(x, y, 70, 12))}${orbit(2.5, (x, y) => D.d6(x, y, 1.1, -12))}
        ${orbit(0.75, (x, y) => D.sparkle(x, y, 64, SUN))}${orbit(3.6, (x, y) => D.sparkle(x, y, 40, CREAM))}
        <path d="M0,1250 L1080,1190 L1080,1222 L0,1282 Z" fill="${CREAM}"/>
        <path d="M0,1282 L1080,1222 V1920 H0 Z" fill="${CORAL}"/><path d="M0,1282 L1080,1222 V1920 H0 Z" fill="url(#dots)"/>
        ${D.headline(56, y1, t.a, t.size, CREAM, INK, 9)}
        <text x="56" y="${y2}" class="cond" font-size="${t.size}" fill="${INK}">${D.esc(t.b)}</text>
        ${v.info ? `<text x="60" y="${y2 + 66}" class="sans" font-weight="700" font-size="${D.fit(v.info, 30, 960, "sans", 700, 3)}" fill="${INK}" letter-spacing="3">${D.esc(v.info)}</text>` : ""}
        <text x="60" y="${y2 + 120}" class="sans" font-weight="700" font-size="${D.fit(v.usuario, 30, 600, "sans", 700)}" fill="${INK}">${D.esc(v.usuario)}</text>`;
    },
  });
  add({
    id: "bloques_reel", cover: true, name: "Bloques: portada de Reel", group: "Bloques", w: 1080, h: 1920,
    fields: [foto("foto", "Foto o fotograma"), enfoque(), f.etiqueta("SÁBADO DE JUEGOS"), pf.titulo1, pf.titulo2],
    render(v) {
      const t = twoTitle(v.titulo1, v.titulo2, 150, 940, 70);
      const block = "M0,1090 L1080,990 V1920 H0 Z";
      return `${D.photo(0, 0, 1080, 1920, v.foto, { focus: v.enfoque, stroke: false, rx: 0 })}
        <path d="M0,1066 L1080,966 L1080,990 L0,1090 Z" fill="${INK}"/>
        <path d="${block}" fill="${CORAL}"/><path d="${block}" fill="url(#dots)"/>
        <circle cx="${905 + 12}" cy="${985 + 12}" r="112" fill="${INK}"/><circle cx="905" cy="985" r="112" fill="${SUN}" stroke="${INK}" stroke-width="8"/>
        <path d="M878,940 L948,985 L878,1030 Z" fill="${INK}" stroke="${INK}" stroke-width="8" stroke-linejoin="round"/>
        ${v.etiqueta ? `<text x="60" y="1150" class="sans" font-weight="700" font-size="${D.fit(String(v.etiqueta).toUpperCase(), 28, 700, "sans", 700, 5)}" fill="${INK}" letter-spacing="5">${D.esc(String(v.etiqueta).toUpperCase())}</text>` : ""}
        <text x="54" y="${Math.round(1170 + t.size * 0.74)}" class="cond" font-size="${t.size}" fill="${INK}">${D.esc(t.a)}</text>
        ${D.headline(54, Math.round(1170 + t.size * 1.68), t.b, t.size, CREAM, INK, 10)}
        ${firma(60, 1478, 1.05, INK)}`;
    },
  });

  // ============================================================ LÍNEA EDITORIAL: más formatos
  const edLabel = (x, y, text, maxW, color = CORAL, size = 26) => {
    const s = String(text || "").toUpperCase();
    return s ? `<text x="${x}" y="${y}" class="sans" font-weight="700" font-size="${D.fit(s, size, maxW, "sans", 700, 5)}" fill="${color}" letter-spacing="5">${D.esc(s)}</text>` : "";
  };
  // Titular de varias líneas: la última en el color de acento
  function edTitle(x, top, text, max, maxW, maxLines, ink, accent, min = 60, lhK = 0.94) {
    const t = fitLines(text, max, maxW, maxLines, min);
    const lh = t.size * lhK;
    const svg = t.lines.map((l, i) => `<text x="${x}" y="${Math.round(top + t.size * 0.74 + i * lh)}" class="cond" font-size="${t.size}" fill="${i === t.lines.length - 1 && t.lines.length > 1 ? accent : ink}">${D.esc(l)}</text>`).join("");
    return { svg, bottom: top + t.size * 0.74 + (t.lines.length - 1) * lh, size: t.size };
  }
  const edFooter = (y, ink, right, rightColor = MUTED) => `<rect x="54" y="${y - 68}" width="${1080 - 108}" height="4" fill="${ink}"/>${firma(54, y, 1, ink)}
    ${right ? `<text x="1026" y="${y - 3}" text-anchor="end" class="sans" font-weight="700" font-size="${D.fit(right, 26, 520, "sans", 700, 2)}" fill="${rightColor}" letter-spacing="2">${D.esc(right)}</text>` : ""}`;

  add({
    id: "editorial_anuncio", name: "Editorial: anuncio 1:1", group: "Editorial", w: 1080, h: 1080,
    fields: [f.etiqueta("CONVOCATORIA ABIERTA"), { key: "titulo", label: "Titular (la última línea va en coral)", type: "textarea", default: "¿Qué mundo quieres traer a la mesa?" },
      { key: "texto", label: "Texto (hasta 2 líneas)", type: "textarea", default: "Cuéntanos tu historia: elegimos dos por votación abierta y las convertimos en podcast." },
      { key: "pie", label: "Texto a la derecha del pie", type: "text", default: "tazon-para-dos.online" }],
    render(v) {
      const t = edTitle(50, 170, v.titulo, 150, 960, 3, INK, CORAL, 70, 1.04);
      const p = D.paragraph(54, Math.round(t.bottom + 84), v.texto, 36, 960, INK, { maxLines: 2, lineHeight: 48 });
      return `<rect width="1080" height="1080" fill="${CREAM}"/>
        ${edLabel(54, 130, v.etiqueta, 800)}${D.sparkle(1000, 112, 64, SUN)}${D.sparkle(940, 160, 26, CORAL)}
        ${t.svg}${p.svg}
        ${edFooter(1010, INK, v.pie)}`;
    },
  });

  add({
    id: "editorial_carrusel_portada", name: "Editorial: carrusel portada 4:5", group: "Editorial", w: 1080, h: 1350,
    fields: [foto(), enfoque(), f.etiqueta("CÓMO FUNCIONA"), pf.titulo1, pf.titulo2, { key: "total", label: "Total de láminas", type: "number", default: 5 }],
    render(v) {
      const t = twoTitle(v.titulo1, v.titulo2, 128, 968);
      const y1 = 800 + t.size * 0.74, y2 = y1 + t.size * 0.94;
      return `<rect width="1080" height="1350" fill="${CREAM}"/>
        ${D.photo(48, 48, 984, 652, v.foto, { focus: v.enfoque, stroke: false, rx: 6 })}
        ${edLabel(54, 770, v.etiqueta, 700)}
        <text x="1026" y="770" text-anchor="end" class="cond" font-size="40" fill="${INK}">1/${Number(v.total) || 5}</text>
        <text x="50" y="${Math.round(y1)}" class="cond" font-size="${t.size}" fill="${INK}">${D.esc(t.a)}</text>
        <text x="50" y="${Math.round(y2)}" class="cond" font-size="${t.size}" fill="${CORAL}">${D.esc(t.b)}</text>
        ${edFooter(1296, INK, "DESLIZA →", CORAL)}`;
    },
  });
  // Tabla de valores en la lámina (paso del proceso)
  const P0 = T.process[0] || { title: "Postula tu idea", text: "" };
  add({
    id: "editorial_carrusel_lamina", name: "Editorial: carrusel lámina 4:5", group: "Editorial", w: 1080, h: 1350,
    fields: [{ key: "numero", label: "Número grande", type: "text", default: "01" }, { key: "icono", label: "Ícono", type: "select", options: ICON_OPTS, default: "idea" },
      { key: "titulo", label: "Título", type: "text", default: P0.title },
      { key: "texto", label: "Texto", type: "textarea", default: P0.text },
      { key: "posicion", label: "Posición de la lámina", type: "number", default: 2 }, { key: "total", label: "Total de láminas", type: "number", default: 5 }],
    render(v) {
      const ns = D.fit(v.numero, 250, 560);
      // Bloque de texto anclado abajo (estilo póster): primero se mide, luego se ubica
      const lines = D.wrap(v.texto, 44, 960, "sans", 500).slice(0, 7);
      const pH = (lines.length - 1) * 60;
      const tt = fitLines(v.titulo, 104, 968, 2, 64);
      const tH = tt.size * 0.74 + (tt.lines.length - 1) * tt.size * 0.98;
      const top = Math.max(420, 1150 - pH - 84 - tH);
      const t = edTitle(50, top, v.titulo, 104, 968, 2, INK, INK, 64, 0.98);
      const p = D.paragraph(54, Math.round(top + tH + 84), v.texto, 44, 960, INK, { maxLines: 7, lineHeight: 60, weight: 500 });
      return `<rect width="1080" height="1350" fill="${CREAM}"/>
        <text x="44" y="300" class="cond" font-size="${ns}" fill="${CORAL}">${D.esc(v.numero)}</text>
        <circle cx="${872 + 12}" cy="${206 + 12}" r="134" fill="${INK}"/><circle cx="872" cy="206" r="134" fill="${SUN}" stroke="${INK}" stroke-width="7"/>${D.icon(v.icono, 872, 206, 160)}
        <rect x="54" y="${Math.round(top - 56)}" width="120" height="8" fill="${CORAL}"/>
        ${t.svg}${p.svg}
        ${edFooter(1296, INK, `${Number(v.posicion) || 2}/${Number(v.total) || 5} · DESLIZA →`, CORAL)}`;
    },
  });

  add({
    id: "editorial_podcast", name: "Editorial: podcast 1:1", group: "Editorial", w: 1080, h: 1080,
    fields: [foto("foto", "Foto o portada"), enfoque(), f.etiqueta("PODCAST · EP. 07"), { key: "titulo1", label: "Titular línea 1", type: "text", default: "LA TABERNA" },
      { key: "titulo2", label: "Titular línea 2 (destacada)", type: "text", default: "DEL DRAGÓN." }, { key: "pie", label: "Texto a la derecha del pie", type: "text", default: "ESCÚCHALO EN SPOTIFY" }],
    render(v) {
      const t = twoTitle(v.titulo1, v.titulo2, 104, 968);
      const y1 = 700 + t.size * 0.74, y2 = y1 + t.size * 0.94;
      return `<rect width="1080" height="1080" fill="${INK}"/><rect width="1080" height="1080" fill="url(#dotsLight)"/>
        ${D.photo(48, 48, 984, 560, v.foto, { focus: v.enfoque, stroke: false, rx: 6 })}
        ${edLabel(54, 672, v.etiqueta, 700, SUN)}
        ${D.waveform(760, 1026, 660, 40, TEAL)}
        <text x="50" y="${Math.round(y1)}" class="cond" font-size="${t.size}" fill="${CREAM}">${D.esc(t.a)}</text>
        <text x="50" y="${Math.round(y2)}" class="cond" font-size="${t.size}" fill="${SUN}">${D.esc(t.b)}</text>
        ${edFooter(1030, CREAM, v.pie, SUN)}`;
    },
  });

  add({
    id: "editorial_cita", name: "Editorial: foto con frase 4:5", group: "Editorial", w: 1080, h: 1350,
    fields: [foto(), enfoque(), { key: "cita", label: "Frase", type: "textarea", default: "Nos reunimos para inventar mundos y terminamos encontrando nuevas formas de habitar el nuestro." },
      { key: "autor", label: "Autor/a (opcional)", type: "text", default: "Comunidad Tazón para Dos" }],
    render(v) {
      let size = 66, lines;
      for (;;) { lines = D.wrap(String(v.cita).toUpperCase(), size, 860, "cond", 800); if (lines.length <= 4 || size <= 40) break; size -= 3; }
      lines = lines.slice(0, 4);
      const y0 = 830 + size * 0.74, lh = size * 1.08;
      const q = lines.map((l, i) => `<text x="160" y="${Math.round(y0 + i * lh)}" class="cond" font-size="${size}" fill="${INK}">${D.esc(l)}</text>`).join("");
      const ay = Math.round(y0 + (lines.length - 1) * lh + 56);
      return `<rect width="1080" height="1350" fill="${CREAM}"/>
        ${D.photo(48, 48, 984, 710, v.foto, { focus: v.enfoque, stroke: false, rx: 6 })}
        <text x="44" y="${Math.round(830 + 170)}" class="cond" font-size="230" fill="${CORAL}">“</text>
        ${q}
        ${v.autor ? `<text x="162" y="${ay}" class="sans" font-weight="700" font-size="${D.fit("— " + v.autor, 28, 860, "sans", 700)}" fill="${CORAL}">— ${D.esc(v.autor)}</text>` : ""}
        ${edFooter(1296, INK, "")}`;
    },
  });

  add({
    id: "editorial_collage", name: "Editorial: crónica con 3 fotos 4:5", group: "Editorial", w: 1080, h: 1350,
    fields: [foto("foto1", "Foto grande"), enfoque("enfoque1"), foto("foto2", "Foto 2"), enfoque("enfoque2"), foto("foto3", "Foto 3"), enfoque("enfoque3"),
      f.etiqueta("CRÓNICA · SÁBADO 11 OCT"), { key: "titulo", label: "Titular", type: "text", default: "ASÍ SE VIVIÓ LA MESA." }],
    render(v) {
      const ts = D.fit(String(v.titulo).toUpperCase(), 112, 968);
      return `<rect width="1080" height="1350" fill="${CREAM}"/>
        ${D.photo(48, 48, 984, 560, v.foto1, { focus: v.enfoque1, stroke: false, rx: 6 })}
        ${D.photo(48, 632, 480, 300, v.foto2, { focus: v.enfoque2, stroke: false, rx: 6 })}
        ${D.photo(552, 632, 480, 300, v.foto3, { focus: v.enfoque3, stroke: false, rx: 6 })}
        ${edLabel(54, 1002, v.etiqueta, 968)}
        <text x="50" y="${Math.round(1030 + ts * 0.74)}" class="cond" font-size="${ts}" fill="${INK}">${D.esc(String(v.titulo).toUpperCase())}</text>
        ${edFooter(1296, INK, PLACE)}`;
    },
  });

  // ============================================================ LÍNEA MESA / ZINE: más formatos
  const ZINE_BG = [["teal", "Turquesa"], ["coral", "Coral"], ["sun", "Sol"], ["ink", "Tinta"]];
  const zineBg = { key: "fondo", label: "Color de fondo", type: "select", options: ZINE_BG, default: "teal" };
  const zInk = (bg) => (bg === INK ? CREAM : INK);
  // Recortes alternos: en fondo tinta, la línea oscura pasa a turquesa
  const zAlt = (bg) => (bg === INK ? [TEAL, INK] : [INK, CREAM]);
  function zineNote(x, y, w, h, rot, inner) {
    return `<g transform="rotate(${rot} ${x + w / 2} ${y + h / 2})">
      <rect x="${x + 14}" y="${y + 14}" width="${w}" height="${h}" rx="10" fill="${INK}"/>
      <rect x="${x}" y="${y}" width="${w}" height="${h}" rx="10" fill="${CREAM}" stroke="${INK}" stroke-width="7"/>${inner}
      ${tape(x + w / 2, y, 200, 3)}</g>`;
  }

  add({
    id: "zine_anuncio", name: "Mesa/Zine: anuncio 1:1", group: "Mesa / Zine", w: 1080, h: 1080,
    fields: [zineBg, { key: "linea1", label: "Recorte 1", type: "text", default: "¿QUÉ MUNDO" }, { key: "linea2", label: "Recorte 2", type: "text", default: "QUIERES TRAER" },
      { key: "linea3", label: "Recorte 3", type: "text", default: "A LA MESA?" }, { key: "burbuja", label: "Burbuja", type: "text", default: "Mi historia trata sobre..." }, f.usuario],
    render(v) {
      const bg = COLOR[v.fondo] || TEAL, ink = zInk(bg), [alt, altInk] = zAlt(bg);
      const s = Math.min(cutoutSize(v.linea1, 112, 720), cutoutSize(v.linea2, 112, 720), cutoutSize(v.linea3, 124, 720));
      return `${D.background(1080, 1080, bg, bg === INK)}${motif(930, 900, 300, 12, bg === INK ? 0.08 : 0.1)}
        ${D.header(104, 80, 1, ink)}
        ${cutout(54, 290, -2, v.linea1, s, SUN, INK)}
        ${cutout(70, 440, 1.5, v.linea2, s, alt, altInk)}
        ${cutout(58, 594, -1, v.linea3, Math.min(124, s * 1.1), bg === CORAL ? SUN : CORAL, INK)}
        ${v.burbuja ? D.bubble(64, 740, 600, 104, v.burbuja, 34) : ""}
        ${D.d20(880, 700, 120, 14)}${D.d6(740, 870, 1.1, -12)}${D.sparkle(980, 300, 70, SUN)}${D.sparkle(1010, 400, 30, CREAM)}
        <text x="1016" y="1030" text-anchor="end" class="sans" font-weight="700" font-size="${D.fit(v.usuario, 30, 420, "sans", 700)}" fill="${ink}">${D.esc(v.usuario)}</text>`;
    },
  });

  add({
    id: "zine_carrusel_portada", name: "Mesa/Zine: carrusel portada 4:5", group: "Mesa / Zine", w: 1080, h: 1350,
    fields: [foto(), enfoque(), pf.pie, zineBg, pf.titulo1, pf.titulo2, f.usuario],
    render(v) {
      const bg = COLOR[v.fondo] || TEAL, ink = zInk(bg), [alt, altInk] = zAlt(bg);
      const s1 = cutoutSize(v.titulo1, 108, 760), s2 = cutoutSize(v.titulo2, 120, 760);
      return `${D.background(1080, 1350, bg, bg === INK)}${motif(940, 1180, 320, 10, bg === INK ? 0.08 : 0.1)}
        ${D.header(104, 72, 1, ink)}
        ${zineCard(540, 500, -3, 840, 640, v)}
        ${D.sparkle(1010, 170, 64, SUN)}${D.d6(110, 820, 0.9, -16)}
        ${cutout(54, 940, -2, v.titulo1, s1, SUN, INK)}
        ${cutout(70, 1088, 1.5, v.titulo2, s2, alt, altInk)}
        ${tag(1016, 1262, -3, "DESLIZA →", 30, CREAM, INK, "sans", "end")}
        <text x="64" y="1290" class="sans" font-weight="700" font-size="${D.fit(v.usuario, 28, 420, "sans", 700)}" fill="${ink}">${D.esc(v.usuario)}</text>`;
    },
  });

  add({
    id: "zine_carrusel_lamina", name: "Mesa/Zine: carrusel lámina 4:5", group: "Mesa / Zine", w: 1080, h: 1350,
    fields: [zineBg, { key: "numero", label: "Número", type: "text", default: "01" }, { key: "icono", label: "Ícono", type: "select", options: ICON_OPTS, default: "idea" },
      { key: "titulo", label: "Título", type: "text", default: P0.title },
      { key: "texto", label: "Texto", type: "textarea", default: P0.text },
      { key: "posicion", label: "Posición de la lámina", type: "number", default: 2 }, { key: "total", label: "Total de láminas", type: "number", default: 5 }],
    render(v) {
      const bg = COLOR[v.fondo] || TEAL, ink = zInk(bg);
      const ts = cutoutSize(v.titulo, 92, 800);
      const p = D.paragraph(116, 650, v.texto, 44, 800, INK, { maxLines: 8, lineHeight: 60, weight: 500 });
      const ruled = Array.from({ length: 9 }, (_, i) => `<line x1="96" y1="${666 + i * 60}" x2="984" y2="${666 + i * 60}" stroke="${TEAL}" stroke-width="3" opacity="0.45"/>`).join("") +
        `<line x1="100" y1="580" x2="100" y2="1150" stroke="${CORAL}" stroke-width="3" opacity="0.6"/>`;
      const iconSticker = `<g transform="translate(940,1150) rotate(10)"><circle cx="10" cy="10" r="96" fill="${INK}"/><circle r="96" fill="${CORAL}" stroke="${INK}" stroke-width="7"/>${D.icon(v.icono, 0, 0, 110)}</g>`;
      const num = `<g transform="translate(176,250) rotate(-8)"><circle cx="12" cy="12" r="118" fill="${INK}"/><circle r="118" fill="${SUN}" stroke="${INK}" stroke-width="8"/>
        <text x="0" y="${D.fit(v.numero, 130, 180) * 0.36}" text-anchor="middle" class="cond" font-size="${D.fit(v.numero, 130, 180)}" fill="${INK}">${D.esc(v.numero)}</text></g>`;
      return `${D.background(1080, 1350, bg, bg === INK)}${D.corner(1080, SUN, CORAL, 160)}
        ${num}${D.sparkle(380, 150, 56, SUN)}${D.sparkle(420, 230, 24, CREAM)}
        ${cutout(54, 450, -2, v.titulo, ts, bg === SUN ? CREAM : SUN, INK)}
        ${zineNote(64, 560, 952, 600, 1, ruled + p.svg)}${iconSticker}
        ${tag(1016, 1262, -3, "DESLIZA →", 30, CREAM, INK, "sans", "end")}
        <text x="64" y="1290" class="cond" font-size="44" fill="${ink}">${Number(v.posicion) || 2}/${Number(v.total) || 5}</text>`;
    },
  });

  add({
    id: "zine_podcast", name: "Mesa/Zine: podcast 1:1", group: "Mesa / Zine", w: 1080, h: 1080,
    fields: [foto("foto", "Foto o portada"), enfoque(), { key: "pie", label: "Pie de foto", type: "text", default: "grabando en la mesa" },
      f.etiqueta("EP. 07 · MESA PRINCIPAL"), { key: "titulo1", label: "Recorte 1", type: "text", default: "LA TABERNA" }, { key: "titulo2", label: "Recorte 2", type: "text", default: "DEL DRAGÓN." },
      { key: "cta", label: "Llamado", type: "text", default: "▶ ESCÚCHALO EN SPOTIFY" }, f.usuario],
    render(v) {
      const s1 = cutoutSize(v.titulo1, 96, 860), s2 = cutoutSize(v.titulo2, 104, 860);
      return `${D.background(1080, 1080, INK, true)}${motif(940, 930, 280, 12, 0.1)}
        ${D.header(104, 72, 1, CREAM)}
        ${zineCard(400, 402, -3, 640, 450, v, 30)}
        <g transform="translate(860,380) rotate(8)">${D.mic(0, 0, 0.62, CREAM)}</g>
        ${D.sparkle(1010, 170, 60, SUN)}
        ${tag(64, 690, -3, v.etiqueta, D.fit(v.etiqueta, 28, 700, "sans", 700, 2), CORAL, INK)}
        ${cutout(54, 790, -2, v.titulo1, s1, SUN, INK)}
        ${cutout(70, 912, 1.5, v.titulo2, s2, TEAL, INK)}
        <text x="64" y="1036" class="sans" font-weight="700" font-size="${D.fit(v.cta, 28, 560, "sans", 700, 2)}" fill="${CREAM}" letter-spacing="2">${D.esc(v.cta)}</text>
        <text x="1016" y="1036" text-anchor="end" class="sans" font-weight="700" font-size="${D.fit(v.usuario, 28, 360, "sans", 700)}" fill="${SUN}">${D.esc(v.usuario)}</text>`;
    },
  });

  add({
    id: "zine_cita", name: "Mesa/Zine: foto con frase 4:5", group: "Mesa / Zine", w: 1080, h: 1350,
    fields: [foto(), enfoque(), pf.pie, zineBg, { key: "cita", label: "Frase", type: "textarea", default: "Aquí aprendí que cada voz cuenta una parte de la historia." },
      { key: "autor", label: "Autor/a (opcional)", type: "text", default: "Jugadora de los sábados" }, f.usuario],
    render(v) {
      const bg = COLOR[v.fondo] || CORAL, ink = zInk(bg);
      let size = 64, lines;
      for (;;) { lines = D.wrap(String(v.cita).toUpperCase(), size, 820, "cond", 800); if (lines.length <= 3 || size <= 40) break; size -= 3; }
      lines = lines.slice(0, 3);
      const q = lines.map((l, i) => `<text x="112" y="${Math.round(886 + size * 0.74 + i * size * 1.1)}" class="cond" font-size="${size}" fill="${INK}">${D.esc(l)}</text>`).join("");
      return `${D.background(1080, 1350, bg, bg === INK)}${motif(150, 1220, 260, -12, bg === INK ? 0.08 : 0.1)}
        ${zineCard(560, 410, 2, 820, 640, v)}
        ${D.sparkle(110, 150, 60, SUN)}${D.sparkle(80, 240, 26, CREAM)}
        ${zineNote(64, 830, 952, 300, -1.5, q)}
        <g transform="translate(968,846) rotate(10)"><circle cx="10" cy="10" r="66" fill="${INK}"/><circle r="66" fill="${SUN}" stroke="${INK}" stroke-width="7"/>
          <text x="0" y="78" text-anchor="middle" class="cond" font-size="170" fill="${INK}">“</text></g>
        ${v.autor ? tag(96, 1196, -2, "— " + v.autor, D.fit("— " + v.autor, 28, 700, "sans", 700, 2), SUN, INK) : ""}
        <text x="1016" y="1300" text-anchor="end" class="sans" font-weight="700" font-size="${D.fit(v.usuario, 28, 420, "sans", 700)}" fill="${ink}">${D.esc(v.usuario)}</text>`;
    },
  });

  add({
    id: "zine_collage", name: "Mesa/Zine: crónica con 3 fotos 4:5", group: "Mesa / Zine", w: 1080, h: 1350,
    fields: [foto("foto1", "Foto grande"), enfoque("enfoque1"), foto("foto2", "Foto 2"), enfoque("enfoque2"), foto("foto3", "Foto 3"), enfoque("enfoque3"),
      zineBg, { key: "titulo", label: "Recorte del titular", type: "text", default: "ASÍ SE VIVIÓ LA MESA." }, f.usuario],
    render(v) {
      const bg = COLOR[v.fondo] || TEAL, ink = zInk(bg);
      const ts = cutoutSize(v.titulo, 100, 940);
      return `${D.background(1080, 1350, bg, bg === INK)}${D.header(104, 72, 1, ink)}
        ${zineCard(520, 452, -3, 780, 570, { foto: v.foto1, enfoque: v.enfoque1, pie: "" })}
        ${zineCard(300, 880, 4, 480, 400, { foto: v.foto2, enfoque: v.enfoque2, pie: "" })}
        ${zineCard(790, 900, -5, 460, 380, { foto: v.foto3, enfoque: v.enfoque3, pie: "" })}
        ${D.sparkle(1010, 170, 64, SUN)}${D.sparkle(1040, 260, 26, CREAM)}${D.d20(980, 640, 70, 14)}
        ${cutout(54, 1170, -2, v.titulo, ts, SUN, INK)}
        <text x="1016" y="1296" text-anchor="end" class="sans" font-weight="700" font-size="${D.fit(v.usuario, 28, 420, "sans", 700)}" fill="${ink}">${D.esc(v.usuario)}</text>`;
    },
  });

  // ============================================================ VIDEO EN LAS LÍNEAS EDITORIAL Y ZINE
  // Marcos con ventana transparente: montaje.py pone el clip en la ventana y el texto de cada segmento en titulo2.
  const FULL_V = "M0,0 H1080 V1920 H0 Z";
  add({
    id: "editorial_marco_v", name: "Editorial: marco para video 9:16 (transparente)", group: "Video", w: 1080, h: 1920, transparent: true,
    fields: [f.etiqueta("REEL · SÁBADO DE JUEGOS"), { key: "titulo1", label: "Titular línea 1", type: "text", default: "ASÍ SE VIVE" },
      { key: "titulo2", label: "Titular línea 2 (coral; en el montaje, el texto de cada segmento)", type: "text", default: "UNA PARTIDA." }, f.usuario],
    render(v) {
      const win = roundRect(48, 250, 984, 860, 8);   // ventana del clip: 984×860 en (48, 250)
      // En el montaje titulo2 cambia en cada segmento: si no cabe en una línea grande pasa a dos líneas
      // (antes de encogerse), y titulo1 usa el mismo tamaño para que el bloque no salte entre segmentos.
      const a = String(v.titulo1 || "").toUpperCase(), b = String(v.titulo2 || "").toUpperCase();
      let size = Math.min(D.fit(a, 100, 860), b ? D.fit(b, 100, 860) : 100), lines = b ? [b] : [];
      if (b && size < 84) {
        const t = fitLines(b, 72, 860, 2, 48);
        size = Math.min(t.size, D.fit(a, 72, 860)); lines = t.lines;
      }
      const y1 = Math.round(1186 + size * 0.74);
      const rows = lines.map((l, i) => `<text x="50" y="${Math.round(y1 + size * (0.96 + i * 0.92))}" class="cond" font-size="${size}" fill="${CORAL}">${D.esc(l)}</text>`).join("");
      return `<path fill-rule="evenodd" d="${FULL_V} ${win}" fill="${CREAM}"/>
        ${edLabel(54, 1160, v.etiqueta, 860)}
        <text x="50" y="${y1}" class="cond" font-size="${size}" fill="${INK}">${D.esc(a)}</text>
        ${rows}
        <rect x="54" y="1398" width="860" height="4" fill="${INK}"/>
        ${firma(54, 1466, 1, INK)}
        <text x="914" y="1463" text-anchor="end" class="sans" font-weight="700" font-size="${D.fit(v.usuario, 26, 400, "sans", 700)}" fill="${MUTED}">${D.esc(v.usuario)}</text>`;
    },
  });

  add({
    id: "zine_marco_v", name: "Mesa/Zine: marco para video 9:16 (transparente)", group: "Video", w: 1080, h: 1920, transparent: true,
    fields: [zineBg, { key: "titulo1", label: "Recorte 1", type: "text", default: "ASÍ SE VIVE" },
      { key: "titulo2", label: "Recorte 2 (en el montaje, el texto de cada segmento)", type: "text", default: "UNA PARTIDA." },
      { key: "pie", label: "Pie de la tarjeta", type: "text", default: "la mesa de los sábados" }, f.usuario],
    render(v) {
      const bg = COLOR[v.fondo] || TEAL, [alt, altInk] = zAlt(bg);
      const win = roundRect(100, 280, 880, 780, 4);   // ventana del clip: 880×780 en (100, 280)
      const card = roundRect(70, 250, 940, 900, 10);
      // En el montaje el recorte 2 es el texto de cada segmento: si no cabe grande pasa a dos recortes
      let s1 = cutoutSize(v.titulo1, 100, 800), s2 = cutoutSize(v.titulo2, 110, 800);
      let cuts = `${cutout(54, 1250, -2, v.titulo1, s1, SUN, INK)}${cutout(70, 1388, 1.5, v.titulo2, s2, alt, altInk)}`;
      if (v.titulo2 && s2 < 84) {
        let size = 80, lines;
        for (;;) { lines = D.wrapBalanced(String(v.titulo2).toUpperCase(), size, 800 - size * 0.62, "cond", 800); if (lines.length <= 2 || size <= 52) break; size -= 4; }
        lines = lines.slice(0, 2);
        size = Math.min(size, ...lines.map((l) => cutoutSize(l, size, 800)));
        s1 = Math.min(s1, 90);
        cuts = cutout(54, 1232, -2, v.titulo1, s1, SUN, INK) +
          lines.map((l, i) => cutout(70 + i * 24, 1338 + i * size * 1.24, i ? -1 : 1.5, l, size, alt, altInk)).join("");
      }
      return `<path fill-rule="evenodd" d="${FULL_V} ${win}" fill="${bg}"/><path fill-rule="evenodd" d="${FULL_V} ${win}" fill="url(#${bg === INK ? "dotsLight" : "dots"})"/>
        ${motif(170, 1700, 300, -10, bg === INK ? 0.08 : 0.1)}
        <path fill-rule="evenodd" d="${roundRect(86, 266, 940, 900, 10)} ${win}" fill="${INK}"/>
        <path fill-rule="evenodd" d="${card} ${win}" fill="${CREAM}" stroke="${INK}" stroke-width="7"/>
        ${tape(540, 250, 220, 2)}
        <g transform="translate(96,262) rotate(-10)"><circle cx="9" cy="9" r="64" fill="${INK}"/><circle r="64" fill="${CREAM}" stroke="${INK}" stroke-width="6"/>
          <use href="#bowl" x="-39" y="-40" width="78" height="80"/></g>
        ${v.pie ? `<text x="120" y="1114" class="sans" font-weight="600" font-style="italic" font-size="${D.fit(v.pie, 32, 480, "sans", 600)}" fill="${INK}">${D.esc(v.pie)}</text>` : ""}
        <text x="910" y="1114" text-anchor="end" class="sans" font-weight="700" font-size="${D.fit(v.usuario, 26, 300, "sans", 700)}" fill="${INK}">${D.esc(v.usuario)}</text>
        ${D.d20(1000, 320, 70, 14)}${D.sparkle(1010, 1240, 50, SUN)}
        ${cuts}`;
    },
  });

  const cierreFields = [{ key: "linea1", label: "Línea 1", type: "text", default: "¿TE GUSTÓ?" }, { key: "linea2", label: "Línea 2 (destacada)", type: "text", default: "VEN A JUGAR." },
    { key: "info", label: "Horario", type: "text", default: INFO }, { key: "lugar", label: "Lugar", type: "text", default: PLACE }, f.usuario];
  add({
    id: "editorial_cierre_v", name: "Editorial: tarjeta final de video 9:16", group: "Video", w: 1080, h: 1920, fields: cierreFields,
    render(v) {
      const t = twoTitle(v.linea1, v.linea2, 150, 790, 44);
      const y1 = Math.round(880 + t.size * 0.74), y2 = Math.round(y1 + t.size * 1.04);
      return `<rect width="1080" height="1920" fill="${CREAM}"/>
        <circle cx="${540 + 14}" cy="${560 + 14}" r="170" fill="${INK}"/><circle cx="540" cy="560" r="170" fill="${CREAM}" stroke="${INK}" stroke-width="10"/>
        <use href="#bowl" x="${540 - 106}" y="${560 - 110}" width="212" height="219"/>
        ${D.sparkle(800, 420, 70, SUN)}${D.sparkle(300, 700, 40, CORAL)}
        ${edLabel(540 - D.measure("GRACIAS POR VER", "sans", 26, 700, 5) / 2, 836, "GRACIAS POR VER", 800)}
        <text x="540" y="${y1}" text-anchor="middle" class="cond" font-size="${t.size}" fill="${INK}">${D.esc(t.a)}</text>
        <text x="540" y="${y2}" text-anchor="middle" class="cond" font-size="${t.size}" fill="${CORAL}">${D.esc(t.b)}</text>
        <rect x="140" y="${y2 + 60}" width="800" height="4" fill="${INK}"/>
        ${v.info ? `<text x="540" y="${y2 + 130}" text-anchor="middle" class="sans" font-weight="700" font-size="${D.fit(v.info, 34, 740, "sans", 700, 2)}" fill="${INK}" letter-spacing="2">${D.esc(v.info)}</text>` : ""}
        <text x="540" y="${y2 + 182}" text-anchor="middle" class="sans" font-weight="600" font-size="${D.fit(v.lugar, 30, 800, "sans", 600)}" fill="${MUTED}">${D.esc(v.lugar)}</text>
        <text x="540" y="${y2 + 270}" text-anchor="middle" class="cond" font-size="${D.fit(v.usuario, 64, 800)}" fill="${CORAL}">${D.esc(v.usuario)}</text>`;
    },
  });

  add({
    id: "zine_cierre_v", name: "Mesa/Zine: tarjeta final de video 9:16", group: "Video", w: 1080, h: 1920, fields: [zineBg, ...cierreFields],
    render(v) {
      const bg = COLOR[v.fondo] || TEAL, [alt, altInk] = zAlt(bg);
      const s1 = cutoutSize(v.linea1, 120, 800), s2 = cutoutSize(v.linea2, 132, 800);
      const cx = (text, s) => Math.round(540 - (D.measure(String(text).toUpperCase(), "cond", s, 800, 1) + s * 0.62) / 2);
      return `${D.background(1080, 1920, bg, bg === INK)}${motif(880, 1640, 360, 12, bg === INK ? 0.08 : 0.1)}
        <g transform="translate(540,560) rotate(-6)"><circle cx="16" cy="16" r="190" fill="${INK}"/><circle r="190" fill="${CREAM}" stroke="${INK}" stroke-width="10"/>
          <use href="#bowl" x="-118" y="-122" width="236" height="244"/></g>
        ${tape(540, 372, 230, 4)}
        ${D.d20(860, 420, 90, 14)}${D.d6(220, 760, 1.2, -16)}${D.sparkle(230, 400, 70, SUN)}${D.sparkle(900, 700, 40, CREAM)}
        ${cutout(cx(v.linea1, s1), 900, -2, v.linea1, s1, SUN, INK)}
        ${cutout(cx(v.linea2, s2), 1056, 1.5, v.linea2, s2, alt, altInk)}
        ${tag(540, 1204, 2, v.info, D.fit(v.info, 30, 760, "sans", 700, 2), CREAM, INK, "sans", "middle")}
        ${tag(540, 1290, -2, v.lugar, D.fit(v.lugar, 28, 760, "sans", 700, 2), bg === SUN ? CORAL : SUN, INK, "sans", "middle")}
        ${tag(540, 1388, 2, v.usuario, D.fit(v.usuario, 40, 700, "sans", 700, 2), CREAM, INK, "sans", "middle")}`;
    },
  });

  // ============================================================ ESTILO TIKTOK (video a pantalla completa)
  const centeredCut = (text, s) => Math.round(540 - (D.measure(String(text || "").toUpperCase(), "cond", s, 800, 1) + s * 0.62) / 2);
  // ---- Estilos de subtítulo: karaoke (por defecto) · caja · recorte · pop · editorial
  const SUB_OPTS = [["karaoke", "Karaoke (crema con contorno, palabra activa en sol)"], ["caja", "Caja (frase en caja sol, palabra activa en caja tinta)"],
    ["recorte", "Recorte zine (etiqueta inclinada, palabra activa en coral)"], ["pop", "Pop (una palabra gigante a la vez)"], ["editorial", "Editorial (panel crema, palabra activa en coral)"]];
  // Coloca las palabras de una línea centrada en x: devuelve [{w, x, ancho}]
  function layoutWords(line, size, cx, kind = "cond", weight = 800, spacing = 1) {
    const ws = line.split(" "), space = D.measure(" ", kind, size, weight, 0);
    const widths = ws.map((w) => D.measure(w, kind, size, weight, spacing));
    const total = widths.reduce((a, b) => a + b, 0) + space * (ws.length - 1);
    let x = cx - total / 2;
    return { total, words: ws.map((w, i) => { const o = { w, x, width: widths[i] }; x += widths[i] + space; return o; }) };
  }
  function subLines(text, max, maxW, min = 64) {
    let size = max, lines;
    for (;;) { lines = D.wrapBalanced(text, size, maxW, "cond", 800); if (lines.length <= 2 || size <= min) break; size -= 6; }
    return { lines: lines.slice(0, 2), size };
  }
  const SUB_STYLES = {
    caja(text, v) {
      const { lines, size } = subLines(text, 104, 740);
      const lh = size * 1.32, cy = Number(v.y) || 1180, hl = Number(v.destacar) || 0;
      const top = cy - (lines.length * lh) / 2;
      let wi = 0;
      return lines.map((line, li) => {
        const L = layoutWords(line, size, 540), y = top + li * lh, base = Math.round(y + size * 0.86);
        const pad = size * 0.28, bx = 540 - L.total / 2 - pad, bw = L.total + pad * 2, bh = size * 1.18;
        let out = `<rect x="${bx + 10}" y="${y + 10}" width="${bw}" height="${bh}" rx="${size * 0.14}" fill="${INK}"/>
          <rect x="${bx}" y="${y}" width="${bw}" height="${bh}" rx="${size * 0.14}" fill="${SUN}" stroke="${INK}" stroke-width="6"/>`;
        const txt = L.words.map((o) => {
          wi++;
          const on = wi === hl;
          if (on) out += `<rect x="${o.x - size * 0.12}" y="${y + size * 0.1}" width="${o.width + size * 0.24}" height="${size * 0.98}" rx="${size * 0.1}" fill="${INK}"/>`;
          return `<tspan x="${o.x}" fill="${on ? CREAM : INK}">${D.esc(o.w)}</tspan>`;
        }).join("");
        return out + `<text y="${base}" class="cond" font-size="${size}" letter-spacing="1">${txt}</text>`;
      }).join("");
    },
    recorte(text, v) {
      const { lines, size } = subLines(text, 108, 760);
      const lh = size * 1.36, cy = Number(v.y) || 1180, hl = Number(v.destacar) || 0;
      const top = cy - (lines.length * lh) / 2 + lh / 2;
      let wi = 0;
      return lines.map((line, li) => {
        const L = layoutWords(line, size, 0), rot = li % 2 ? 1.6 : -2.2;
        const w = L.total + size * 0.62, h = size * 1.14;
        const spans = L.words.map((o) => { wi++; return `<tspan x="${o.x}" fill="${wi === hl ? CORAL : INK}">${D.esc(o.w)}</tspan>`; }).join("");
        return `<g transform="translate(540,${Math.round(top + li * lh)}) rotate(${rot})">
          <rect x="${-w / 2 + 10}" y="${-h / 2 + 10}" width="${w}" height="${h}" rx="${size * 0.08}" fill="${INK}"/>
          <rect x="${-w / 2}" y="${-h / 2}" width="${w}" height="${h}" rx="${size * 0.08}" fill="${CREAM}" stroke="${INK}" stroke-width="6"/>
          <text y="${size * 0.36}" class="cond" font-size="${size}" letter-spacing="1">${spans}</text></g>`;
      }).join("");
    },
    pop(text, v) {
      const word = text.split(" ")[0];
      const size = Math.min(230, D.fit(word, 230, 820));
      const fill = [SUN, CORAL, TEAL, CREAM][(Number(v.color) || 0) % 4];
      const cy = Number(v.y) || 1180, rot = (Number(v.color) || 0) % 2 ? 3 : -3;
      return `<g transform="translate(540,${cy}) rotate(${rot})">
        <text x="12" y="${size * 0.36 + 12}" text-anchor="middle" class="cond" font-size="${size}" fill="${INK}" stroke="${INK}" stroke-width="20" stroke-linejoin="round">${D.esc(word)}</text>
        <text x="0" y="${size * 0.36}" text-anchor="middle" class="cond" font-size="${size}" fill="${fill}" stroke="${INK}" stroke-width="16" stroke-linejoin="round" paint-order="stroke">${D.esc(word)}</text></g>`;
    },
    editorial(text, v) {
      const { lines, size } = subLines(text, 92, 760, 56);
      const lh = size * 1.0, hl = Number(v.destacar) || 0;
      const widest = Math.max(...lines.map((l) => D.measure(l, "cond", size, 800, 1)));
      const ph = lines.length * lh + size * 0.62, py = (Number(v.y) || 1180) + 80 - ph;
      let wi = 0;
      const txt = lines.map((line, li) => {
        const L = layoutWords(line, size, 0);
        const spans = L.words.map((o) => { wi++; return `<tspan x="${108 + L.total / 2 + o.x}" fill="${wi === hl ? CORAL : INK}">${D.esc(o.w)}</tspan>`; }).join("");
        return `<text y="${Math.round(py + size * 0.3 + size * 0.74 + li * lh)}" class="cond" font-size="${size}" letter-spacing="1">${spans}</text>`;
      }).join("");
      return `<rect x="64" y="${py}" width="${widest + 88}" height="${ph}" rx="8" fill="${CREAM}"/>
        <rect x="64" y="${py}" width="12" height="${ph}" fill="${CORAL}"/>${txt}`;
    },
  };

  add({
    id: "subtitulo_tiktok", name: "Subtítulo estilo TikTok (transparente)", group: "Video", w: 1080, h: 1920, transparent: true,
    variants: [{ estilo: "caja" }, { estilo: "recorte" }, { estilo: "pop" }, { estilo: "editorial", y: 1300 }],
    fields: [{ key: "texto", label: "Texto (1 a 3 palabras)", type: "text", default: "VEN A JUGAR" },
      { key: "destacar", label: "Palabra destacada (1, 2, 3… · 0 = ninguna)", type: "number", default: 1 },
      { key: "estilo", label: "Estilo", type: "select", options: SUB_OPTS, default: "karaoke" },
      { key: "color", label: "Color (estilo pop: 0 sol · 1 coral · 2 turquesa · 3 crema)", type: "number", default: 0 },
      { key: "y", label: "Altura del centro del texto", type: "number", default: 1180 }],
    render(v) {
      const text = String(v.texto || "").toUpperCase().split(/\s+/).filter(Boolean).join(" ");
      if (!text) return "";
      if (v.estilo && v.estilo !== "karaoke") return SUB_STYLES[v.estilo] ? SUB_STYLES[v.estilo](text, v) : "";
      let size = 120, lines;
      for (;;) { lines = D.wrapBalanced(text, size, 780, "cond", 800); if (lines.length <= 2 || size <= 70) break; size -= 6; }
      lines = lines.slice(0, 2);
      const lh = size * 1.04, cy = Number(v.y) || 1180, hl = Number(v.destacar) || 0;
      const top = cy - (lines.length * lh) / 2 + size * 0.72;
      let wi = 0;
      return lines.map((line, li) => {
        const y = Math.round(top + li * lh);
        const ws = line.split(" ");
        const spans = ws.map((w, k) => { wi++; return `<tspan fill="${wi === hl ? SUN : CREAM}">${D.esc(w)}${k < ws.length - 1 ? " " : ""}</tspan>`; }).join("");
        return `<text x="550" y="${y + 10}" text-anchor="middle" class="cond" font-size="${size}" fill="${INK}" stroke="${INK}" stroke-width="16" stroke-linejoin="round">${D.esc(line)}</text>
          <text x="540" y="${y}" text-anchor="middle" class="cond" font-size="${size}" stroke="${INK}" stroke-width="14" stroke-linejoin="round" paint-order="stroke">${spans}</text>`;
      }).join("");
    },
  });
  add({
    id: "numero_tiktok", name: "Número de lista estilo TikTok (transparente)", group: "Video", w: 1080, h: 1920, transparent: true,
    fields: [{ key: "numero", label: "Número", type: "text", default: "3" }, { key: "titulo", label: "Título del elemento", type: "text", default: "CATAN" }],
    render(v) {
      const ns = D.fit(String(v.numero), 170, 200);
      const ts = cutoutSize(v.titulo, 92, 640);
      return `<g transform="translate(176,560) rotate(-8)"><circle cx="14" cy="14" r="120" fill="${INK}"/><circle r="120" fill="${SUN}" stroke="${INK}" stroke-width="9"/>
          <text x="0" y="${ns * 0.36}" text-anchor="middle" class="cond" font-size="${ns}" fill="${INK}">${D.esc(v.numero)}</text></g>
        ${cutout(300, 560, 2, v.titulo, ts, CREAM, INK)}`;
    },
  });

  add({
    id: "gancho_tiktok", name: "Gancho inicial estilo TikTok (transparente)", group: "Video", w: 1080, h: 1920, transparent: true,
    fields: [{ key: "linea1", label: "Recorte 1", type: "text", default: "¿PLAN PARA" }, { key: "linea2", label: "Recorte 2", type: "text", default: "EL SÁBADO?" }],
    render(v) {
      const s1 = cutoutSize(v.linea1, 130, 800), s2 = cutoutSize(v.linea2, 150, 800);
      return `${cutout(centeredCut(v.linea1, s1), 640, -3, v.linea1, s1, SUN, INK)}
        ${cutout(centeredCut(v.linea2, s2), 824, 2, v.linea2, s2, INK, CREAM)}
        ${D.sparkle(150, 520, 70, SUN)}${D.sparkle(930, 930, 50, CREAM)}`;
    },
  });
  add({
    id: "overlay_tiktok", name: "Marca discreta estilo TikTok (transparente)", group: "Video", w: 1080, h: 1920, transparent: true,
    fields: [f.usuario],
    render(v) {
      return `<g transform="rotate(-6 116 334)"><circle cx="125" cy="343" r="66" fill="${INK}"/><circle cx="116" cy="334" r="66" fill="${CREAM}" stroke="${INK}" stroke-width="6"/>
          <use href="#bowl" x="76" y="293" width="80" height="83"/></g>
        ${tag(192, 338, -3, v.usuario, D.fit(v.usuario, 36, 600, "sans", 700, 2), SUN, INK)}`;
    },
  });

  function introLogo(w, h, v) {
    const H = w < h;
    const cx = H ? 540 : 560, cy = H ? 760 : 540, R = H ? 270 : 280;
    const seal = `<circle cx="${cx + 18}" cy="${cy + 18}" r="${R}" fill="${INK}"/><circle cx="${cx}" cy="${cy}" r="${R}" fill="${CREAM}" stroke="${INK}" stroke-width="16"/>
      <use href="#bowl" x="${cx - R * 0.62}" y="${cy - R * 0.66}" width="${R * 1.24}" height="${R * 1.28}"/>`;
    const tx = H ? 540 : 940, a = H ? "middle" : "start", mw = H ? 800 : 860;
    const ns = D.fit("TAZÓN PARA DOS", H ? 170 : 160, mw);
    const ty = H ? 1250 : 500;
    const sub = String(v.sub || "").toUpperCase();
    let ss = 40;
    while (ss > 18 && D.measure(sub, "sans", ss, 700, ss * 0.2) > mw - 20) ss -= 1;   // el espaciado escala con el tamaño
    return `${seal}
      ${D.headline(tx, ty, "TAZÓN PARA DOS", ns, INK, null, 0, a)}
      <text x="${tx}" y="${ty + 70}" text-anchor="${a}" class="sans" font-weight="700" font-size="${ss}" fill="${INK}" letter-spacing="${ss * 0.2}">${D.esc(sub)}</text>
      ${v.info ? D.pillAuto(tx, ty + 120, 88, INK, CREAM, v.info, D.fit(v.info, 36, mw - 110, "sans", 700, 2), H ? { anchor: "middle" } : {}) : ""}`;
  }
  const introFields = [{ key: "sub", label: "Subtítulo", type: "text", default: "Espacio cultural · Engativá" }, { key: "info", label: "Información", type: "text", default: INFO }];
  add({ id: "intro_logo_v", name: "Logo para intro de video 9:16 (transparente)", group: "Video", w: 1080, h: 1920, transparent: true, fields: introFields, render: (v) => introLogo(1080, 1920, v) });
  add({ id: "intro_logo_h", name: "Logo para intro de video 16:9 (transparente)", group: "Video", w: 1920, h: 1080, transparent: true, fields: introFields, render: (v) => introLogo(1920, 1080, v) });

  // ============================================================ PARTIDAS (publicador de partidas de rol)
  // Usadas por el publicador (repo tazon-partidas): mismas claves de campo en post e historia.
  const partidaFields = [foto("foto", "Foto o ilustración (opcional)"), enfoque(), f.receta, f.invertir,
    { key: "juego", label: "Juego / sistema (píldora)", type: "text", default: "JUEGO DE ROL" },
    { key: "titulo", label: "Nombre de la partida", type: "text", default: "UNA NUEVA AVENTURA." },
    { key: "lema", label: "Lema del GM (opcional, una línea)", type: "text", default: "" },
    { key: "dia", label: "Día (número)", type: "text", default: "1" }, { key: "mes", label: "Mes (abreviado)", type: "text", default: "NOV" },
    { key: "fecha", label: "Fecha", type: "text", default: "Sábado 1 de noviembre" },
    { key: "hora", label: "Hora", type: "text", default: SCHEDULE || "[HORA]" },
    { key: "lugar", label: "Lugar (nombre del espacio)", type: "text", default: "Tazón para Dos · Espacio cultural" },
    { key: "direccion", label: "Dirección (apartado propio)", type: "text", default: PLACE },
    { key: "nivel", label: "Nivel (chip)", type: "text", default: "PARA PRINCIPIANTES" },
    { key: "cupos", label: "Cupos (chip)", type: "text", default: "5 CUPOS" },
    { key: "narra", label: "Quién narra (chip, opcional)", type: "text", default: "" },
    { key: "sello", label: "Sello (opcional: ¡ÚLTIMOS CUPOS!, NUEVA CAMPAÑA…)", type: "text", default: "" },
    { key: "cta", label: "Botón", type: "text", default: "ESCRÍBENOS PARA RESERVAR" }, f.usuario,
    { key: "tipo", label: "Tipo de mesa", type: "select", options: [["rol", "Mesa de rol"], ["mesa", "Juegos de mesa"]], default: "rol" },
    { key: "logo", label: "Logo Tazón (opcional)", type: "checkbox", default: false }];
  // Sello de estampa (estrella de 14 puntas) con un texto corto en 1–2 líneas, girado. El color evita el fondo y el bloque.
  function selloPartida(cx, cy, texto, r, s = 1) {
    const t = String(texto || "").trim().toUpperCase();
    if (!t) return "";
    const fill = [SUN, CORAL, TEAL, CREAM].find((c) => c !== r.bg && c !== r.block) || SUN;
    const pts = [];
    for (let i = 0; i < 28; i++) { const a = (Math.PI * i) / 14, rr = i % 2 ? 84 : 100; pts.push(`${(Math.cos(a) * rr).toFixed(1)},${(Math.sin(a) * rr).toFixed(1)}`); }
    // Reparte el texto en 1–3 líneas (las menos posibles) sin bajar de 30 px (× escala ≥ 22 px en la pieza)
    const palabras = t.split(/\s+/);
    const partir = (k) => {
      if (k === 1 || palabras.length < k) return [t];
      let mejor = null;
      const probar = (desde, quedan, acc) => {
        if (quedan === 1) { const l = [...acc, palabras.slice(desde).join(" ")], w = Math.max(...l.map((x) => D.measure(x, "cond", 40))); if (!mejor || w < mejor[0]) mejor = [w, l]; return; }
        for (let i = desde + 1; i <= palabras.length - quedan + 1; i++) probar(i, quedan - 1, [...acc, palabras.slice(desde, i).join(" ")]);
      };
      probar(0, k, []);
      return mejor[1];
    };
    let lineas, fs;
    for (const k of [1, 2, 3]) {
      lineas = partir(k);
      fs = Math.min(...lineas.map((l) => D.fit(l, k === 1 ? 46 : k === 2 ? 40 : 34, 136)));
      if (fs >= 30) break;
    }
    fs = Math.max(fs, 30);
    const y0 = fs * 0.36 - ((lineas.length - 1) * fs * 0.95) / 2;
    const textos = lineas.map((l, i) => `<text x="0" y="${(y0 + i * fs * 0.95).toFixed(1)}" text-anchor="middle" class="cond" font-size="${fs}" fill="${INK}">${D.esc(l)}</text>`).join("");
    return `<g transform="translate(${cx},${cy}) rotate(-12) scale(${s})">
      <polygon points="${pts.join(" ")}" fill="${INK}" transform="translate(8,8)"/>
      <polygon points="${pts.join(" ")}" fill="${fill}" stroke="${INK}" stroke-width="6" stroke-linejoin="round"/>${textos}</g>`;
  }
  // Hoja de calendario con mes y día, girada
  function hojaFecha(cx, cy, dia, mes, s = 1) {
    if (!dia) return "";
    return `<g transform="translate(${cx},${cy}) rotate(6) scale(${s})">
      <rect x="-96" y="-90" width="192" height="200" rx="22" fill="${INK}" transform="translate(10,10)"/>
      <rect x="-96" y="-90" width="192" height="200" rx="22" fill="${SUN}" stroke="${INK}" stroke-width="7"/>
      <rect x="-96" y="-90" width="192" height="56" rx="22" fill="${CORAL}" stroke="${INK}" stroke-width="7"/><rect x="-92" y="-50" width="184" height="14" fill="${CORAL}"/>
      <text x="0" y="-48" text-anchor="middle" class="sans" font-weight="700" font-size="${D.fit(String(mes).toUpperCase(), 30, 160, "sans", 700, 3)}" fill="${INK}" letter-spacing="3">${D.esc(String(mes).toUpperCase())}</text>
      <text x="0" y="88" text-anchor="middle" class="cond" font-size="${D.fit(dia, 120, 160)}" fill="${INK}">${D.esc(dia)}</text></g>`;
  }
  // Titular en 1–2 líneas; la última va destacada con sombra
  function titularPartida(v, r, x, yTop, size, maxW, min) {
    const t = fitLines(v.titulo, size, maxW, 2, min), lh = t.size * 0.98;
    const svg = t.lines.map((l, i) => {
      const last = i === t.lines.length - 1;
      return D.headline(x, Math.round(yTop + t.size * 0.82 + i * lh), l, t.size, last ? r.hl : r.ink, last ? r.hlShadow : null, Math.round(t.size / 16));
    }).join("");
    return { svg, bottom: yTop + t.lines.length * lh };
  }
  const chipsPartida = (v, block) => {
    const cc = chipColors(block);
    return [v.nivel, v.cupos, v.narra].map((x) => String(x || "").trim().toUpperCase()).filter(Boolean).map((a, i) => [a, cc[i % 3]]);
  };
  // Chips que caben en maxW: bajan de tamaño hasta 22 px y, si aún no caben, se quedan los primeros
  function chipsAjustados(x, y, items, h, size, maxW, min = 22) {
    const total = (its, fs) => its.reduce((acc, [l]) => acc + D.measure(l, "sans", fs, 700, 2) + 56 + 16, -16);
    let its = items, fs = size;
    while (fs > min && total(its, fs) > maxW) fs -= 1;
    while (its.length > 1 && total(its, fs) > maxW) its = its.slice(0, -1);
    if (its.length === 1 && total(its, fs) > maxW) return "";
    return D.chips(x, y, its, h, fs);
  }
  const pillJuego = (x, y, h, fill, ink, v, size, maxW) => {
    const t = String(v.juego || "").toUpperCase();
    return t ? D.pillAuto(x, y, h, fill, ink, t, D.fit(t, size, maxW - 70, "sans", 700, 2)) : "";
  };
  // Filas de la tarjeta de datos: fecha, hora y la dirección (la fila de ubicación); sin dirección, cae al lugar
  const filasPartida = (v) => [["calendario", v.fecha], ["reloj", v.hora], ["ubicacion", v.direccion || v.lugar]].filter((x) => String(x[1] || "").trim());
  // Lema del GM: una sola línea en cursiva bajo el titular (vacío = no se dibuja ni ocupa espacio). yTop = borde superior
  function lemaPartida(v, x, yTop, maxW, ink, size, min = 25) {
    const raw = String(v.lema || "").trim();
    if (!raw) return { svg: "", h: 0 };
    const t = fitClip(`«${raw}»`, size, min, maxW, "sans", 600);
    return { svg: `<text x="${x}" y="${Math.round(yTop + t.size * 0.82)}" class="sans" font-weight="600" font-style="italic" font-size="${t.size}" fill="${ink}">${D.esc(t.text)}</text>`, h: Math.round(t.size * 1.15) };
  }

  add({
    id: "partida_post", name: "Partida de rol 4:5", group: "Partidas", w: 1080, h: 1350, fields: partidaFields,
    variants: [...INV_VARIANTS, { foto: "" }],
    render(v) {
      const r = rec(v), conFoto = !!v.foto;
      const pillFill = r.ink === CREAM ? TEAL : INK, pillInk = r.ink === CREAM ? INK : CREAM;
      let top, cut, sello = "";
      if (conFoto) {
        // La foto cede alto si el titular ocupa dos líneas, para que los chips no choquen con el botón
        const alto = (fh) => {
          const t = titularPartida(v, r, 64, 200 + fh, 96, 952, 56);
          const lm = lemaPartida(v, 64, t.bottom + 10, 952, r.ink, 32);
          const c = Math.round(t.bottom + 40 + (lm.h ? lm.h + 10 : 0)), n = filasPartida(v).length;
          return { t, lm, c, fin: c + 80 + n * 32 * 2.6 + 32 * 0.8 + 34 + (chipsPartida(v, r.block).length ? 58 : 0) };
        };
        let fh = 380, L = alto(fh);
        if (L.fin > 1200) { fh = Math.max(220, fh - (L.fin - 1200)); L = alto(fh); }
        const tt = L.t;
        cut = L.c;
        top = `${D.photo(64, 170, 952, fh, v.foto, { focus: v.enfoque, shadow: true, shadowColor: r.shadow })}
          ${pillJuego(96, 200, 56, INK, CREAM, v, 22, 700)}
          ${hojaFecha(920, 250, v.dia, v.mes, 0.8)}${tt.svg}${L.lm.svg}`;
        sello = selloPartida(900, 170 + fh - 80, v.sello, r, 0.8);
      } else {
        const tt = titularPartida(v, r, 60, 270, 140, 690, 64);
        const lm = lemaPartida(v, 64, tt.bottom + 14, 690, r.ink, 36);
        cut = Math.max(640, Math.round(tt.bottom + 60 + (lm.h ? lm.h + 14 : 0)));
        top = `${pillJuego(64, 186, 50, pillFill, pillInk, v, 22, 680)}
          ${tt.svg}${lm.svg}${hojaFecha(905, 370, v.dia, v.mes)}${D.sparkle(800, 205, 40, r.ink)}${v.sello ? "" : D.sparkle(1010, 540, 44, CREAM)}`;
        sello = selloPartida(925, cut - 80, v.sello, r, 0.85);
      }
      const filas = filasPartida(v), size = conFoto ? 32 : 40;
      const cardY = cut + 80, card = D.infoCard(64, cardY, 952, filas, size);
      const chipY = cardY + card.height + 34;
      const block = `M0,${cut + 38} L1080,${cut - 22} L1080,1350 L0,1350 Z`;
      return `${D.background(1080, 1350, r.bg, r.light)}${D.corner(1080, ...r.corner, conFoto ? 150 : 180)}${D.header(110, conFoto ? 96 : 104, 1, r.ink)}
        ${top}
        <path d="M0,${cut} L1080,${cut - 60} L1080,${cut - 22} L0,${cut + 38} Z" fill="${CREAM}"/>
        <path d="${block}" fill="${r.block}"/><path d="${block}" fill="url(#dots)"/>
        ${card.svg}${chipsAjustados(64, chipY, chipsPartida(v, r.block), 58, 23, 952)}
        ${v.cta ? D.pillAuto(64, 1238, 64, INK, CREAM, v.cta, D.fit(v.cta, 24, 520, "sans", 700, 2)) : ""}
        <text x="1016" y="1282" text-anchor="end" class="sans" font-weight="700" font-size="${D.fit(v.usuario, 28, 330, "sans", 700)}" fill="${INK}">${D.esc(v.usuario)}</text>${sello}`;
    },
  });

  add({
    id: "partida_historia", name: "Partida de rol historia 9:16", group: "Partidas", w: 1080, h: 1920, fields: partidaFields,
    variants: [...INV_VARIANTS, { foto: "" }],
    render(v) {
      const r = rec(v), conFoto = !!v.foto;
      const pillFill = r.ink === CREAM ? TEAL : INK, pillInk = r.ink === CREAM ? INK : CREAM;
      let top, tt, cut;
      if (conFoto) {
        // Foto a sangre arriba (detrás de la interfaz de Instagram solo queda foto, nunca texto clave)
        tt = titularPartida(v, r, 70, 770, 112, 940, 60);
        const lm = lemaPartida(v, 72, tt.bottom + 10, 936, r.ink, 38);
        cut = Math.round(tt.bottom + 40 + (lm.h ? lm.h + 10 : 0));
        top = `${D.photo(0, 0, 1080, 660, v.foto, { focus: v.enfoque, stroke: false, path: "M0,0 H1080 V600 L0,660 Z", guide: [540, 420] })}
          <path d="M0,660 L1080,600" stroke="${INK}" stroke-width="6"/>${headerChip(64, 250)}
          ${hojaFecha(900, 560, v.dia, v.mes, 0.8)}
          ${pillJuego(72, 690, 56, pillFill, pillInk, v, 22, 720)}${tt.svg}${lm.svg}`;
      } else {
        tt = titularPartida(v, r, 70, 500, 160, 720, 64);
        const lm = lemaPartida(v, 72, tt.bottom + 14, 720, r.ink, 40);
        cut = Math.max(900, Math.round(tt.bottom + 70 + (lm.h ? lm.h + 14 : 0)));
        top = `${D.header(132, 300, 1.22, r.ink)}
          ${pillJuego(76, 400, 60, pillFill, pillInk, v, 24, 760)}
          ${tt.svg}${lm.svg}${hojaFecha(920, 610, v.dia, v.mes, 0.95)}${v.sello ? "" : D.sparkle(990, 430, 70, r.accent)}`;
      }
      const filas = filasPartida(v), size = conFoto ? 34 : 42;
      const cardY = cut + 80, card = D.infoCard(76, cardY, 928, filas, size);
      const chips = chipsPartida(v, r.block), chipY = cardY + card.height + 36;
      const ctaY = chipY + (chips.length ? 60 : 0) + 44;
      const block = `M0,${cut + 40} L1080,${cut - 20} L1080,1920 L0,1920 Z`;
      const usuarioY = ctaY + (v.cta ? 92 : 0);
      return `${D.background(1080, 1920, r.bg, r.light)}${D.corner(1080, ...r.corner, conFoto ? 200 : 260)}
        ${top}
        <path d="M0,${cut} L1080,${cut - 60} L1080,${cut - 20} L0,${cut + 40} Z" fill="${CREAM}"/>
        <path d="${block}" fill="${r.block}"/><path d="${block}" fill="url(#dots)"/>
        ${card.svg}${chipsAjustados(76, chipY, chips, 60, 24, 928)}
        ${v.cta ? D.pillAuto(540, ctaY, 66, INK, CREAM, v.cta, D.fit(v.cta, 26, 880, "sans", 700, 2), { anchor: "middle" }) : ""}
        ${usuarioY + 58 <= 1650 ? D.pillAuto(540, usuarioY, 58, CREAM, INK, v.usuario, 26, { anchor: "middle", stroke: INK }) : ""}
        ${conFoto ? selloPartida(170, 545, v.sello, r, 0.95) : selloPartida(925, cut - 70, v.sello, r, 0.95)}`;
    },
  });

  // ============================================================ PARTIDAS · FAMILIAS NUEVAS (boleto, afiche, ficha)
  // Para redes: campos iguales a los de partida_post/partida_historia (el publicador no cambia).
  const tx = (x, y, s, size, fill, o = {}) => `<text x="${x}" y="${y}" class="${o.cond ? "cond" : "sans"}" font-weight="${o.cond ? 800 : 700}" font-size="${size}" fill="${fill}" text-anchor="${o.anchor || "start"}" letter-spacing="${o.ls || 0}">${D.esc(s)}</text>`;
  const dirTexto = (v) => v.direccion || v.lugar || PLACE;
  const tipoTxt = (v) => (v.tipo === "mesa" ? "JUEGOS DE MESA" : "MESA DE ROL");
  // Logo opcional: solo el sello (mascota en círculo), para no repetir el nombre de la marca dentro de la pieza
  const logoSello = (x, y, s) => `<circle cx="${x}" cy="${y}" r="${46 * s}" fill="${CREAM}" stroke="${INK}" stroke-width="${4 * s}"/><use href="#bowl" x="${x - 29 * s}" y="${y - 31 * s}" width="${58 * s}" height="${60 * s}"/>`;

  // Boleto de entrada: tarjeta crema con perforación; el talón lleva la fecha y la dirección va debajo de la línea
  add({
    id: "partida_boleto_post", name: "Partida · boleto de entrada 4:5", group: "Partidas", w: 1080, h: 1350, fields: partidaFields,
    variants: [...INV_VARIANTS, { foto: "" }],
    render(v) {
      const r = rec(v), conFoto = !!v.foto;
      const TX = 70, TW = 940, TY = 170, TB = 1215, CUT = 860;
      const ticket = `<path d="M${TX},${TY} H${TX + TW} V${CUT - 34} A34,34 0 0 0 ${TX + TW},${CUT + 34} V${TB} H${TX} V${CUT + 34} A34,34 0 0 0 ${TX},${CUT - 34} Z" fill="${CREAM}" stroke="${INK}" stroke-width="8" stroke-linejoin="round"/>`;
      const lbl = `${tipoTxt(v)} · ${v.nivel}`.toUpperCase();
      const t = fitLines(v.titulo, 112, 820, 1, 60);
      const area = conFoto ? D.photo(130, 270, 820, 430, v.foto, { focus: v.enfoque, rx: 18, strokeWidth: 6 }) : D.d20(540, 480, 150);
      const dir = D.wrap(dirTexto(v), 34, 540, "sans", 700).slice(0, 2);
      return `${D.background(1080, 1350, r.bg, r.light)}${ticket}
        <line x1="${TX + 40}" y1="${CUT}" x2="${TX + TW - 40}" y2="${CUT}" stroke="${INK}" stroke-width="4" stroke-dasharray="14 12"/>
        ${tx(130, 236, lbl, D.fit(lbl, 30, 600, "sans", 700, 3), INK, { ls: 3 })}
        ${area}
        ${D.headline(130, 790, t.lines[0], t.size, INK, r.accent, 8)}
        ${tx(130, 940, v.fecha, D.fit(v.fecha, 40, 540, "sans", 700), INK)}
        ${tx(130, 1000, v.hora, D.fit(v.hora, 40, 540, "sans", 700), INK)}
        ${dir.map((l, i) => tx(130, 1060 + i * 40, l, 34, INK)).join("")}
        <line x1="710" y1="${CUT + 50}" x2="710" y2="${TB - 50}" stroke="${INK}" stroke-width="4" stroke-dasharray="10 10"/>
        ${tx(845, 960, v.mes, D.fit(v.mes, 44, 220, "sans", 700, 6), INK, { anchor: "middle", ls: 6 })}
        ${tx(845, 1130, v.dia, D.fit(v.dia, 220, 240, "cond", 800), INK, { cond: true, anchor: "middle" })}
        ${D.pillAuto(70, 1245, 64, INK, CREAM, v.cta, D.fit(v.cta, 26, 560, "sans", 700, 2))}
        ${tx(1010, 1285, v.usuario, D.fit(v.usuario, 28, 330), INK, { anchor: "end" })}
        ${selloPartida(985, 212, v.sello, r, 0.5)}
        ${v.logo ? logoSello(985, 90, 0.75) : ""}`;
    },
  });

  add({
    id: "partida_boleto_historia", name: "Partida · boleto de entrada 9:16", group: "Partidas", w: 1080, h: 1920, fields: partidaFields,
    variants: [...INV_VARIANTS, { foto: "" }],
    render(v) {
      const r = rec(v), conFoto = !!v.foto;
      const TX = 90, TW = 900, TY = 300, TB = 1600, CUT = 1150;
      const ticket = `<path d="M${TX},${TY} H${TX + TW} V${CUT - 34} A34,34 0 0 0 ${TX + TW},${CUT + 34} V${TB} H${TX} V${CUT + 34} A34,34 0 0 0 ${TX},${CUT - 34} Z" fill="${CREAM}" stroke="${INK}" stroke-width="8" stroke-linejoin="round"/>`;
      const lbl = `${tipoTxt(v)} · ${v.nivel}`.toUpperCase();
      const t = fitLines(v.titulo, 110, 820, 1, 60);
      const area = conFoto ? D.photo(130, 400, 820, 560, v.foto, { focus: v.enfoque, rx: 18, strokeWidth: 6 }) : D.d20(540, 680, 190);
      const dir = D.wrap(dirTexto(v), 34, 540, "sans", 700).slice(0, 2);
      return `${D.background(1080, 1920, r.bg, r.light)}${ticket}
        <line x1="${TX + 40}" y1="${CUT}" x2="${TX + TW - 40}" y2="${CUT}" stroke="${INK}" stroke-width="4" stroke-dasharray="14 12"/>
        ${tx(130, 360, lbl, D.fit(lbl, 30, 600, "sans", 700, 3), INK, { ls: 3 })}
        ${area}
        ${D.headline(130, 1060, t.lines[0], t.size, INK, r.accent, 8)}
        ${tx(130, 1230, v.fecha, D.fit(v.fecha, 40, 540, "sans", 700), INK)}
        ${tx(130, 1292, v.hora, D.fit(v.hora, 40, 540, "sans", 700), INK)}
        ${dir.map((l, i) => tx(130, 1354 + i * 40, l, 34, INK)).join("")}
        <line x1="710" y1="${CUT + 50}" x2="710" y2="${TB - 50}" stroke="${INK}" stroke-width="4" stroke-dasharray="10 10"/>
        ${tx(845, 1215, v.mes, D.fit(v.mes, 44, 220, "sans", 700, 6), INK, { anchor: "middle", ls: 6 })}
        ${tx(845, 1400, v.dia, D.fit(v.dia, 230, 220, "cond", 800), INK, { cond: true, anchor: "middle" })}
        ${D.pillAuto(130, 1490, 64, INK, CREAM, v.cta, D.fit(v.cta, 26, 540, "sans", 700, 2))}
        ${selloPartida(975, 340, v.sello, r, 0.5)}
        ${v.logo ? logoSello(845, 1500, 0.75) : ""}`;
    },
  });

  // Afiche editorial: foto en arco, titular grande y datos en filas tipográficas (sin tarjetas)
  add({
    id: "partida_afiche_post", name: "Partida · afiche editorial 4:5", group: "Partidas", w: 1080, h: 1350, fields: partidaFields,
    variants: [...INV_VARIANTS, { foto: "" }],
    render(v) {
      const r = rec(v), conFoto = !!v.foto;
      const arco = "M560,860 V360 Q560,200 720,200 H840 Q1000,200 1000,360 V860 Z";
      const t = fitLines(v.titulo, 96, 440, 2, 56), lh = t.size * 0.98;
      const filas = [["FECHA", v.fecha], ["HORA", v.hora], ["DIRECCIÓN", dirTexto(v)]];
      const datos = filas.map(([k, val], i) => `${tx(60, 930 + i * 96, k, 24, INK, { ls: 4 })}
        ${tx(60, 966 + i * 96, val, D.fit(val, 38, 960, "sans", 700), INK)}
        <line x1="60" y1="${944 + i * 96 + 30}" x2="1020" y2="${944 + i * 96 + 30}" stroke="${INK}" stroke-width="3" opacity="0.3"/>`).join("");
      return `${D.background(1080, 1350, r.bg, r.light)}${v.logo ? D.header(110, 110, 1, INK) : ""}
        ${D.photo(560, 200, 440, 660, conFoto ? v.foto : "", { path: arco, focus: v.enfoque, strokeWidth: 8 })}
        ${conFoto ? "" : D.d20(780, 520, 130)}
        ${tx(60, 300, v.mes, 46, INK, { ls: 8 })}
        ${D.headline(56, 540, v.dia, D.fit(v.dia, 300, 420, "cond", 800), INK, r.accent, 14)}
        ${t.lines.map((l, i) => D.headline(60, 650 + i * lh, l, t.size, INK, i === t.lines.length - 1 ? r.accent : null, 8)).join("")}
        ${datos}
        ${tx(60, 1230, `${v.nivel} · ${v.cupos}`, D.fit(`${v.nivel} · ${v.cupos}`, 30, 960, "sans", 700, 3), INK, { ls: 3 })}
        ${D.pillAuto(60, 1268, 56, INK, CREAM, v.cta, D.fit(v.cta, 26, 560, "sans", 700, 2))}
        ${tx(1020, 1302, v.usuario, D.fit(v.usuario, 28, 330), INK, { anchor: "end" })}
        ${selloPartida(470, 250, v.sello, r, 0.6)}`;
    },
  });

  add({
    id: "partida_afiche_historia", name: "Partida · afiche editorial 9:16", group: "Partidas", w: 1080, h: 1920, fields: partidaFields,
    variants: [...INV_VARIANTS, { foto: "" }],
    render(v) {
      const r = rec(v), conFoto = !!v.foto;
      const arco = "M90,1000 V560 Q90,380 270,380 H810 Q990,380 990,560 V1000 Z";
      const t = fitLines(v.titulo, 130, 900, 2, 64), lh = t.size * 0.98;
      const filas = [["FECHA", v.fecha], ["HORA", v.hora], ["DIRECCIÓN", dirTexto(v)]];
      const datos = filas.map(([k, val], i) => `${tx(90, 1430 + i * 84, k, 24, INK, { ls: 4 })}
        ${tx(90, 1466 + i * 84, val, D.fit(val, 38, 900, "sans", 700), INK)}`).join("");
      return `${D.background(1080, 1920, r.bg, r.light)}${v.logo ? D.header(120, 300, 1.2, INK) : ""}
        ${D.photo(90, 380, 900, 620, conFoto ? v.foto : "", { path: arco, focus: v.enfoque, strokeWidth: 8 })}
        ${conFoto ? "" : D.d20(540, 690, 170)}
        ${t.lines.map((l, i) => D.headline(90, 1120 + i * lh, l, t.size, INK, i === t.lines.length - 1 ? r.accent : null, 10)).join("")}
        ${datos}
        ${selloPartida(880, 440, v.sello, r, 0.7)}`;
    },
  });

  // Ficha de personaje: marco crema con banda de título, foto, celdas de datos y píldoras
  add({
    id: "partida_ficha_post", name: "Partida · ficha de personaje 4:5", group: "Partidas", w: 1080, h: 1350, fields: partidaFields,
    variants: [...INV_VARIANTS, { foto: "" }],
    render(v) {
      const r = rec(v), conFoto = !!v.foto;
      const t = fitLines(v.titulo, 96, 380, 3, 52), lh = t.size * 0.98;
      const celda = (x, y, w, k, val) => `<rect x="${x}" y="${y}" width="${w}" height="${k === "DIRECCIÓN" ? 120 : 120}" rx="18" fill="none" stroke="${INK}" stroke-width="5"/>
        ${tx(x + 24, y + 40, k, 22, INK, { ls: 3 })}${tx(x + 24, y + 92, val, D.fit(val, 36, w - 48, "sans", 700), INK)}`;
      return `${D.background(1080, 1350, r.bg, r.light)}
        <rect x="60" y="170" width="960" height="1100" rx="28" fill="${CREAM}" stroke="${INK}" stroke-width="8"/>
        <rect x="60" y="170" width="960" height="96" rx="28" fill="${INK}"/><rect x="60" y="220" width="960" height="46" fill="${INK}"/>
        ${tx(100, 236, `FICHA · ${tipoTxt(v)}`.toUpperCase(), D.fit(`FICHA · ${tipoTxt(v)}`.toUpperCase(), 46, 780, "cond", 800), CREAM, { cond: true })}
        ${v.logo ? logoSello(990, 218, 0.7) : ""}
        ${conFoto ? D.photo(100, 300, 470, 430, v.foto, { focus: v.enfoque, rx: 18, strokeWidth: 6 }) : D.d20(335, 515, 150)}
        ${t.lines.map((l, i) => D.headline(610, 380 + i * lh, l, t.size, INK, i === t.lines.length - 1 ? r.accent : null, 8)).join("")}
        ${celda(100, 760, 435, "FECHA", v.fecha)}${celda(565, 760, 435, "HORA", v.hora)}
        ${celda(100, 900, 900, "DIRECCIÓN", dirTexto(v))}
        ${chipsAjustados(100, 1046, chipsPartida(v, r.block), 56, 24, 900)}
        ${D.pillAuto(100, 1150, 64, INK, CREAM, v.cta, D.fit(v.cta, 26, 520, "sans", 700, 2))}
        ${tx(1000, 1310, v.usuario, D.fit(v.usuario, 28, 330), INK, { anchor: "end" })}
        ${selloPartida(540, 690, v.sello, r, 0.5)}`;

    },
  });

  add({
    id: "partida_ficha_historia", name: "Partida · ficha de personaje 9:16", group: "Partidas", w: 1080, h: 1920, fields: partidaFields,
    variants: [...INV_VARIANTS, { foto: "" }],
    render(v) {
      const r = rec(v), conFoto = !!v.foto;
      const t = fitLines(v.titulo, 120, 820, 2, 60), lh = t.size * 0.98;
      const celda = (x, y, w, h, k, val) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="18" fill="none" stroke="${INK}" stroke-width="5"/>
        ${tx(x + 24, y + 40, k, 22, INK, { ls: 3 })}${tx(x + 24, y + 92, val, D.fit(val, 36, w - 48, "sans", 700), INK)}`;
      return `${D.background(1080, 1920, r.bg, r.light)}
        <rect x="80" y="300" width="920" height="1340" rx="28" fill="${CREAM}" stroke="${INK}" stroke-width="8"/>
        <rect x="80" y="300" width="920" height="100" rx="28" fill="${INK}"/><rect x="80" y="350" width="920" height="50" fill="${INK}"/>
        ${tx(120, 370, "FICHA DE PARTIDA", 50, CREAM, { cond: true })}
        ${D.pillAuto(960, 325, 56, SUN, INK, tipoTxt(v), 24, { anchor: "end" })}
        ${conFoto ? D.photo(130, 440, 820, 480, v.foto, { focus: v.enfoque, rx: 18, strokeWidth: 6 }) : D.d20(540, 680, 190)}
        ${t.lines.map((l, i) => D.headline(130, 1048 + i * lh, l, t.size, INK, i === t.lines.length - 1 ? r.accent : null, 8)).join("")}
        ${celda(130, 1190, 390, 120, "FECHA", v.fecha)}${celda(560, 1190, 390, 120, "HORA", v.hora)}
        ${celda(130, 1330, 820, 120, "DIRECCIÓN", dirTexto(v))}
        ${D.pillAuto(130, 1500, 60, INK, CREAM, v.cta, D.fit(v.cta, 26, 700, "sans", 700, 2))}
        ${selloPartida(880, 470, v.sello, r, 0.6)}`;
    },
  });


  // ============================================================ LUDOTECA FAMILIAR (4:5 y 9:16)
  // Juegos editables (nombre + descripción), fecha, hora, lugar, contacto y foto opcional.
  const ludotecaFields = [
    foto("foto", "Foto (opcional)"), enfoque(), f.receta, f.invertir,
    { key: "fondo", label: "Foto como", type: "select", options: [["completo", "Fondo completo (detrás del texto)"], ["marco", "Marco dentro de la pieza"]], default: "completo" },
    { key: "invita", label: "Invitación", type: "text", default: "Tazón para Dos te invita" },
    { key: "titulo", label: "Título", type: "text", default: "LUDOTECA FAMILIAR" },
    { key: "subtitulo", label: "Subtítulo", type: "text", default: "Juegos para todas las edades" },
    { key: "j1", label: "Juego 1", type: "text", default: "Catán" }, { key: "d1", label: "Descripción juego 1", type: "text", default: "Comercia, construye y conquista la isla." },
    { key: "j2", label: "Juego 2", type: "text", default: "Kingdomino" }, { key: "d2", label: "Descripción juego 2", type: "text", default: "Coloca losetas y construye tu reino." },
    { key: "j3", label: "Juego 3", type: "text", default: "Dixit" }, { key: "d3", label: "Descripción juego 3", type: "text", default: "Imagina y adivina con cartas ilustradas." },
    { key: "j4", label: "Juego 4", type: "text", default: "Unstable Unicorns" }, { key: "d4", label: "Descripción juego 4", type: "text", default: "Cartas de unicornios con mucha estrategia." },
    { key: "fecha", label: "Fecha", type: "text", default: "Sábado 14 de noviembre" },
    { key: "hora", label: "Horario", type: "text", default: "11:00 a. m. – 9:00 p. m." },
    { key: "lugar", label: "Lugar", type: "text", default: "Centro Cultural Tag Tabú · Transversal 76 B No. 81 F – 08, Engativá" },
    { key: "contacto", label: "Contacto e inscripciones", type: "text", default: "310 7722348 · 3176963104" },
  ];
  function ludotecaRender(v, h) {
    const r0 = rec(v), W = 1080, banda = 140, top = h - banda;
    const conFoto = !!v.foto;
    const aFondo = conFoto && v.fondo !== "marco";
    const r = aFondo ? { bg: "#1C1629", light: false, ink: "#F7F2E8", hl: "#FFE600" } : r0;
    const ink = r.ink, acc = r.hl;
    const juegos = [[v.j1, v.d1], [v.j2, v.d2], [v.j3, v.d3], [v.j4, v.d4]].filter(([n]) => String(n || "").trim());
    let svg = `${D.background(W, h, r.bg, r.light)}`;
    if (aFondo) {
      svg += `<image href="${D.esc(v.foto)}" x="0" y="0" width="${W}" height="${h}" preserveAspectRatio="${({centro:"xMidYMid",arriba:"xMidYMin",abajo:"xMidYMax",izquierda:"xMinYMid",derecha:"xMaxYMid"}[v.enfoque] || "xMidYMid")} slice" opacity="0.3"/>`;
      svg += `<rect x="0" y="0" width="${W}" height="${h}" fill="url(#dots)" opacity="0.6"/>`;
    }
    svg += tx(70, 90, String(v.invita || "").toUpperCase(), D.fit(String(v.invita || ""), 26, 940, "sans", 700, 3), ink, { ls: 3 });
    const tt = D.fit(String(v.titulo || "").toUpperCase(), h > 1500 ? 170 : 150, 940, "cond", 800);
    svg += D.headline(70, h > 1500 ? 330 : 260, String(v.titulo || "").toUpperCase(), tt, last(acc, ink), null, 0);
    svg += tx(70, h > 1500 ? 390 : 320, String(v.subtitulo || ""), D.fit(String(v.subtitulo || ""), 44, 940, "cond", 800), ink, { cond: true });
    let y = h > 1500 ? 440 : 380;
    if (conFoto && !aFondo) {
      const ph = h > 1500 ? 520 : 240;
      svg += D.photo(70, y, 940, ph, v.foto, { focus: v.enfoque, rx: 18, strokeWidth: 6 });
      y += ph + 30;
    }
    const rowH = h > 1500 ? 150 : 112;
    juegos.forEach(([n, d], i) => {
      const yy = y + i * rowH;
      svg += `<line x1="70" y1="${yy}" x2="1010" y2="${yy}" stroke="${ink}" stroke-width="3"/>`;
      svg += tx(70, yy + rowH * 0.7, String(i + 1).padStart(2, "0"), 74, acc, { cond: true });
      svg += tx(190, yy + 52, String(n).toUpperCase(), D.fit(String(n), 50, 820, "cond", 800), ink, { cond: true });
      if (d) svg += tx(190, yy + 84, String(d), D.fit(String(d), 26, 820), ink);
    });
    y += juegos.length * rowH + 30;
    const info = [v.fecha, v.hora, v.lugar].filter(x => String(x || "").trim());
    info.forEach((l, i) => { svg += tx(70, y + i * 38, String(l).toUpperCase(), D.fit(String(l).toUpperCase(), 26, 940, "sans", 700), ink); });
    // Banda inferior con los logos
    svg += `<rect x="0" y="${top}" width="${W}" height="${banda}" fill="#FFFDF8"/><line x1="0" y1="${top}" x2="${W}" y2="${top}" stroke="${ink === "#28203B" ? "#28203B" : "#28203B"}" stroke-width="4"/>`;
    svg += tx(50, top + 80, "ORGANIZAN:", 15, "#28203B", { ls: 2 });
    svg += `<image href="../assets/logo/mascota.svg" x="190" y="${top + 22}" width="92" height="96"/>`;
    svg += tx(298, top + 80, "Tazón para Dos", 18, "#28203B");
    svg += `<line x1="450" y1="${top + 20}" x2="450" y2="${top + banda - 20}" stroke="#55C4BF" stroke-width="3"/>`;
    svg += `<image href="../assets/logo/tagtabu-logotipo.png" x="478" y="${top + 22}" width="170" height="96" preserveAspectRatio="xMidYMid meet"/>`;
    svg += `<line x1="668" y1="${top + 20}" x2="668" y2="${top + banda - 20}" stroke="#55C4BF" stroke-width="3"/>`;
    svg += tx(690, top + 60, "INFO E INSCRIPCIONES:", 15, "#28203B", { ls: 2 });
    svg += tx(690, top + 96, String(v.contacto || ""), D.fit(String(v.contacto || ""), 24, 340, "sans", 600), "#28203B");
    return svg;
  }
  const last = (a) => a;
  add({
    id: "ludoteca_post", name: "Ludoteca familiar 4:5", group: "Partidas", w: 1080, h: 1350, fields: ludotecaFields,
    variants: [...INV_VARIANTS, { foto: "" }],
    render(v) { return ludotecaRender(v, 1350); },
  });
  add({
    id: "ludoteca_historia", name: "Ludoteca familiar 9:16", group: "Partidas", w: 1080, h: 1920, fields: ludotecaFields,
    variants: [...INV_VARIANTS, { foto: "" }],
    render(v) { return ludotecaRender(v, 1920); },
  });


  // ============================================================ MESAS DE ROL (4:5 y 9:16)
  // Hasta 3 mesas por pieza: tipo (campaña / one shot), horario, players que buscas, máster, color y QR de su grupo.
  const mesasRolFields = [
    foto("foto", "Foto (opcional)"), enfoque(), f.invertir,
    { key: "fondo", label: "Foto como", type: "select", options: [["completo", "Fondo completo (detrás del texto)"], ["marco", "Sin foto de fondo"]], default: "completo" },
    { key: "invita", label: "Invitación", type: "text", default: "Tazón para Dos te invita" },
    { key: "titulo", label: "Título", type: "text", default: "Sábado" },
    { key: "subtitulo", label: "Subtítulo", type: "text", default: "Mesas de rol en Tag Tabú" },
    { key: "info", label: "Fecha y horario general", type: "text", default: "Sábado 14 de noviembre · 11:00 a. m. – 9:00 p. m." },
    { key: "lugar", label: "Lugar", type: "text", default: "Centro Cultural Tag Tabú · Transversal 76 B No. 81 F – 08, Engativá" },
    { key: "contacto", label: "Contacto e inscripciones", type: "text", default: "310 7722348 · 3176963104" },
    { key: "qrOn", label: "Mostrar QR general (abajo)", type: "checkbox", default: false },
    { key: "qrUrl", label: "URL del QR general", type: "text", default: "" },
    { key: "qrTexto", label: "Texto bajo el QR general", type: "text", default: "Reserva tu cupo" },
    { key: "n1", label: "Mesa 1: nombre", type: "text", default: "Dungeons & Dragons" },
    { key: "t1", label: "Mesa 1: tipo (Campaña / One Shot)", type: "text", default: "Campaña" },
    { key: "i1", label: "Mesa 1: hora de inicio", type: "text", default: "18:00" },
    { key: "h1", label: "Mesa 1: horario", type: "text", default: "" },
    { key: "b1", label: "Mesa 1: players que buscas", type: "text", default: "" },
    { key: "d1", label: "Mesa 1: descripción", type: "text", default: "Una campaña de fantasía clásica: exploración, combate y decisiones que cambian la historia." },
    { key: "p1", label: "Mesa 1: nivel", type: "text", default: "NIVEL 3" },
    { key: "m1", label: "Mesa 1: máster", type: "text", default: "[MÁSTER]" },
    { key: "c1", label: "Mesa 1: color", type: "select", options: [["#FFE600","Sol"],["#E07D84","Coral"],["#7FA68C","Musgo"],["#55C4BF","Turquesa"],["#F7F2E8","Crema"]], default: "#FFE600" },
    { key: "url1", label: "Mesa 1: URL del QR (se genera sola)", type: "text", default: "" },
    { key: "n2", label: "Mesa 2: nombre", type: "text", default: "Vampiro: La Mascarada" },
    { key: "t2", label: "Mesa 2: tipo (Campaña / One Shot)", type: "text", default: "Campaña" },
    { key: "i2", label: "Mesa 2: hora de inicio", type: "text", default: "18:00" },
    { key: "h2", label: "Mesa 2: horario", type: "text", default: "" },
    { key: "b2", label: "Mesa 2: players que buscas", type: "text", default: "" },
    { key: "d2", label: "Mesa 2: descripción", type: "text", default: "Intriga y política en una ciudad que vive de noche. Cada decisión tiene un precio." },
    { key: "p2", label: "Mesa 2: nivel", type: "text", default: "GENERACIÓN 13" },
    { key: "m2", label: "Mesa 2: máster", type: "text", default: "[MÁSTER]" },
    { key: "c2", label: "Mesa 2: color", type: "select", options: [["#FFE600","Sol"],["#E07D84","Coral"],["#7FA68C","Musgo"],["#55C4BF","Turquesa"],["#F7F2E8","Crema"]], default: "#E07D84" },
    { key: "url2", label: "Mesa 2: URL del QR (se genera sola)", type: "text", default: "" },
    { key: "n3", label: "Mesa 3: nombre", type: "text", default: "Hombre Lobo" },
    { key: "t3", label: "Mesa 3: tipo (Campaña / One Shot)", type: "text", default: "One Shot" },
    { key: "i3", label: "Mesa 3: hora de inicio", type: "text", default: "19:00" },
    { key: "h3", label: "Mesa 3: horario", type: "text", default: "" },
    { key: "b3", label: "Mesa 3: players que buscas", type: "text", default: "" },
    { key: "d3", label: "Mesa 3: descripción", type: "text", default: "Un pueblo que vive con miedo a la luna. Sospecha, traición y una noche muy larga." },
    { key: "p3", label: "Mesa 3: nivel", type: "text", default: "RANGO 1" },
    { key: "m3", label: "Mesa 3: máster", type: "text", default: "[MÁSTER]" },
    { key: "c3", label: "Mesa 3: color", type: "select", options: [["#FFE600","Sol"],["#E07D84","Coral"],["#7FA68C","Musgo"],["#55C4BF","Turquesa"],["#F7F2E8","Crema"]], default: "#7FA68C" },
    { key: "url3", label: "Mesa 3: URL del QR (se genera sola)", type: "text", default: "" },
  ];
  function mesasRolRender(v, h) {
    const W = 1080, banda = 140, top = h - banda;
    const conFoto = !!v.foto;
    const aFondo = conFoto && v.fondo !== "marco";
    const bg = "#1C1629", ink = "#F7F2E8", acc = "#FFE600";
    const esc = D.esc;
    let svg = `${D.background(W, h, bg, false)}`;
    if (aFondo) {
      svg += `<image href="${esc(v.foto)}" x="0" y="0" width="${W}" height="${h}" preserveAspectRatio="xMidYMid slice" opacity="0.3"/>`;
      svg += `<rect x="0" y="0" width="${W}" height="${h}" fill="url(#dots)" opacity="0.6"/>`;
    }
    svg += tx(70, 90, String(v.invita || "").toUpperCase(), D.fit(String(v.invita || ""), 26, 940, "sans", 700, 3), ink, { ls: 3 });
    svg += D.headline(70, h > 1500 ? 330 : 260, String(v.titulo || "").toUpperCase(), D.fit(String(v.titulo || ""), h > 1500 ? 170 : 150, 940, "cond", 800), acc, null, 0);
    svg += tx(70, h > 1500 ? 390 : 320, String(v.subtitulo || ""), D.fit(String(v.subtitulo || ""), 52, 940, "cond", 800), ink, { cond: true });
    const mesas = [1, 2, 3].map(i => ({
      nombre: v["n" + i], tipo: v["t" + i], inicio: v["i" + i], hora: v["h" + i], buscamos: v["b" + i], desc: v["d" + i],
      nivel: v["p" + i], master: v["m" + i], color: v["c" + i] || acc, qr: v["qr" + i]
    })).filter(m => String(m.nombre || "").trim());
    let y = h > 1500 ? 470 : 380;
    const rowH = h > 1500 ? 300 : 250;
    mesas.forEach((m, i) => {
      const yy = y + i * rowH;
      svg += `<line x1="70" y1="${yy}" x2="1010" y2="${yy}" stroke="${m.color}" stroke-width="4"/>`;
      svg += tx(70, yy + rowH * 0.62, String(i + 1).padStart(2, "0"), 90, m.color, { cond: true });
      const meta = [m.tipo, m.inicio ? "Inicia " + m.inicio : ""].filter(x => String(x || "").trim()).join(" · ");
      const nombreTxt = String(m.nombre).toUpperCase();
      const nSize = D.fit(nombreTxt, 52, 600, "cond", 800);
      svg += tx(190, yy + 52, nombreTxt, nSize, m.color, { cond: true });

      const lineas = D.wrap(String(m.desc || ""), 22, 680, "sans", 600).slice(0, 2);
      lineas.forEach((ln, j) => { svg += tx(190, yy + 84 + j * 27, ln, 22, ink); });
      const py = yy + 84 + lineas.length * 27 + 14;
      const pills = [meta, m.nivel, `Máster: ${m.master}`, String(m.buscamos || "").trim() ? `${m.buscamos} players` : ""].filter(x => String(x || "").trim());
      let px = 190, pyy = py;
      pills.forEach(p => {
        const pTxt = p.toUpperCase();
        const pSize = D.fit(pTxt, 20, 250, "sans", 700, 1);
        const pw = D.measure(pTxt, "sans", pSize, 700, 1) + 36;
        if (px + pw > 870) { px = 190; pyy += 44; }
        svg += `<rect x="${px}" y="${pyy}" width="${pw}" height="36" rx="18" fill="none" stroke="${m.color}" stroke-width="3"/>`;
        svg += tx(px + 18, pyy + 25, pTxt, pSize, ink);
        px += pw + 10;
      });
      if (m.qr) svg += `<image href="${esc(m.qr)}" x="890" y="${yy + 14}" width="120" height="120" preserveAspectRatio="xMidYMid meet"/>`;
      else svg += `<rect x="890" y="${yy + 14}" width="120" height="120" fill="none" stroke="${m.color}" stroke-width="3" stroke-dasharray="8 6"/>`;
    });
    const yInfo = y + mesas.length * rowH + 30;
    [v.info, v.lugar].filter(x => String(x || "").trim()).forEach((l, i) => {
      svg += tx(70, yInfo + i * 38, String(l).toUpperCase(), D.fit(String(l).toUpperCase(), 26, 940, "sans", 700), ink);
    });
    if (v.qrOn && v.qrImg) {
      svg += `<image href="${esc(v.qrImg)}" x="${W - 130}" y="${top - 170}" width="110" height="110"/>`;
      svg += tx(W - 130, top - 18, String(v.qrTexto || ""), 14, ink);
    }
    svg += `<rect x="0" y="${top}" width="${W}" height="${banda}" fill="#FFFDF8"/><line x1="0" y1="${top}" x2="${W}" y2="${top}" stroke="#28203B" stroke-width="4"/>`;
    svg += tx(50, top + 80, "ORGANIZAN:", 15, "#28203B", { ls: 2 });
    svg += `<image href="../assets/logo/mascota.svg" x="190" y="${top + 22}" width="92" height="96"/>`;
    svg += tx(298, top + 80, "Tazón para Dos", 18, "#28203B");
    svg += `<line x1="450" y1="${top + 20}" x2="450" y2="${top + banda - 20}" stroke="#55C4BF" stroke-width="3"/>`;
    svg += `<image href="../assets/logo/tagtabu-logotipo.png" x="478" y="${top + 22}" width="170" height="96" preserveAspectRatio="xMidYMid meet"/>`;
    svg += `<line x1="668" y1="${top + 20}" x2="668" y2="${top + banda - 20}" stroke="#55C4BF" stroke-width="3"/>`;
    svg += tx(690, top + 60, "INFO E INSCRIPCIONES:", 15, "#28203B", { ls: 2 });
    svg += tx(690, top + 96, String(v.contacto || ""), D.fit(String(v.contacto || ""), 24, 340, "sans", 600), "#28203B");
    return svg;
  }
  add({
    id: "mesas_rol_post", name: "Mesas de rol 4:5", group: "Partidas", w: 1080, h: 1350, fields: mesasRolFields,
    variants: [{ foto: "" }],
    render(v) { return mesasRolRender(v, 1350); },
  });
  add({
    id: "mesas_rol_historia", name: "Mesas de rol 9:16", group: "Partidas", w: 1080, h: 1920, fields: mesasRolFields,
    variants: [{ foto: "" }],
    render(v) { return mesasRolRender(v, 1920); },
  });

  // ============================================================ ENLACE 1.91:1 (Facebook y Telegram con enlace, 1200×630)
  // Texto a la izquierda (x 70–670), foto o ilustración en el bloque de la derecha (diagonal x 760 → 700).
  // Facebook puede tapar o recortar la franja inferior con el título del enlace: debajo de y ≈ 556 solo van
  // adornos y el @usuario, nunca datos clave. Los textos no bajan de 25 px (≈ 22 px a 1080 de ancho).
  const EW = 1200, EH = 630, EM = 70, E_COL = 600, E_SAFE = 556;
  const E_BLOCK = `M760,0 H${EW} V${EH} H700 Z`;
  // Recorta con «…» lo que no quepa ni a min px (solo pasa con textos muy largos)
  function fitClip(text, size, min, maxW, kind = "sans", weight = 700, spacing = 0) {
    let t = String(text || "").trim();
    let s = D.fit(t, size, maxW, kind, weight, spacing);
    if (s >= min) return { text: t, size: s };
    s = min;
    const words = t.split(/\s+/);
    while (words.length > 1 && D.measure(words.join(" ") + "…", kind, s, weight, spacing) > maxW) words.pop();
    let out = words.join(" ");
    // Una sola palabra larga (p. ej. una URL): se corta por letras
    while (out.length > 1 && D.measure(out + "…", kind, s, weight, spacing) > maxW) out = out.slice(0, -1);
    return { text: out + (out === t ? "" : "…"), size: s };
  }
  // Fondo, bloque derecho (foto o color con puntos), franja crema, triángulo de esquina y encabezado
  function enlaceBase(r, v, conFoto) {
    const c1 = r.block === SUN ? CORAL : SUN, c2 = r.block === CORAL ? TEAL : CORAL;
    const derecha = conFoto
      ? D.photo(0, 0, EW, EH, v.foto, { focus: v.enfoque, stroke: false, path: E_BLOCK, guide: [975, 330], guideSize: 110 })
      : `<path d="${E_BLOCK}" fill="${r.block}"/><path d="${E_BLOCK}" fill="url(#dots)"/>`;
    return `${D.background(EW, EH, r.bg, r.light)}${derecha}
      <path d="M732,0 H760 L700,${EH} H672 Z" fill="${stripeOf(r)}"/><path d="M760,0 L700,${EH}" stroke="${INK}" stroke-width="6"/>
      ${D.corner(EW, c1, c2, 150)}${D.header(118, 82, 1.15, r.ink)}`;
  }
  // Fila con icono + texto (fecha, lugar…). y = línea base del texto
  function filaEnlace(ic, y, text, ink, size = 32) {
    const t = fitClip(text, size, 25, E_COL - 52);
    return `${D.icon(ic, EM + 18, y - t.size * 0.36, 38, ink)}<text x="${EM + 52}" y="${y}" class="sans" font-weight="700" font-size="${t.size}" fill="${ink}">${D.esc(t.text)}</text>`;
  }
  // URL sin protocolo ni «www.», abajo a la izquierda (franja que Facebook puede tapar: no es dato clave)
  const enlaceCorto = (url, ink) => {
    const t = fitClip(String(url || "").trim().replace(/^https?:\/\//, "").replace(/^www\./, "").replace(/\/$/, ""), 25, 25, 560, "sans", 700);
    return t.text ? `<text x="${EM}" y="604" class="sans" font-weight="700" font-size="${t.size}" fill="${ink}">${D.esc(t.text)}</text>` : "";
  };
  const usuarioEnlace = (v) => {
    const t = fitClip(v.usuario, 25, 25, 380, "sans", 700, 2);
    return t.text ? D.pillAuto(EW - 64, EH - 66, 46, CREAM, INK, t.text, t.size, { anchor: "end", stroke: INK }) : "";
  };
  // Pila del lado izquierdo: titular (baja de tamaño hasta que todo quepa encima de E_SAFE), chips y filas
  // lema(yTop) → { svg, h }: línea opcional bajo el titular (lema del GM)
  function pilaEnlace(top, titular, chips, filas, ink, lema = () => ({ svg: "", h: 0 })) {
    const pitch = 46, cuenta = (tb, conChips) => tb + lema(tb + 8).h + 18 + (conChips && chips.length ? 50 + 26 : 6) + 32 + (filas.length - 1) * pitch;
    let size = titular.max, t, conChips = true;
    for (;;) {
      t = titular.draw(top, size);
      if (cuenta(t.bottom, conChips) <= E_SAFE || size <= titular.min) break;
      size -= 4;
    }
    if (cuenta(t.bottom, conChips) > E_SAFE) conChips = false;
    const lm = lema(t.bottom + 8);
    let y = t.bottom + lm.h + 18, svg = t.svg + lm.svg;
    if (conChips && chips.length) { svg += chipsAjustados(EM, y, chips, 50, 26, E_COL, 25); y += 50 + 26; } else y += 6;
    filas.forEach(([ic, txt], i) => { svg += filaEnlace(ic, Math.round(y + 32 + i * pitch), txt, ink); });
    return svg;
  }

  add({
    id: "partida_enlace", name: "Partida de rol · enlace 1.91:1", group: "Partidas", w: 1200, h: 630,
    // enlace: la URL del post (la pasan la web y publicador.js); se muestra corta abajo, sin ser dato clave
    fields: [...partidaFields, { key: "enlace", label: "Enlace (URL de la publicación, opcional)", type: "text", default: "" }],
    variants: [...INV_VARIANTS, { sello: "", lema: "" }],
    render(v) {
      const r = rec(v), conFoto = !!v.foto;
      const pillFill = r.ink === CREAM ? TEAL : INK, pillInk = r.ink === CREAM ? INK : CREAM;
      const pill = pillJuego(EM, 150, 50, pillFill, pillInk, v, 26, E_COL);
      const filas = [["calendario", [v.fecha, v.hora].filter((x) => String(x || "").trim()).join(" · ")], ["ubicacion", v.direccion || v.lugar]]
        .filter((x) => String(x[1] || "").trim());
      const titular = { max: 92, min: 52, draw: (top, s) => titularPartida(v, r, EM, top, s, E_COL, Math.min(s, 52)) };
      const derecha = conFoto ? "" : D.illustration(v.tipo === "mesa" ? "mesa" : "rol", 960, 360, 0.6);
      return `${enlaceBase(r, v, conFoto)}${derecha}${pill}
        ${pilaEnlace(pill ? 222 : 160, titular, chipsPartida(v, r.bg), filas, r.ink, (y) => lemaPartida(v, EM, y, E_COL, r.ink, 28))}
        ${enlaceCorto(v.enlace, r.ink)}${hojaFecha(852, 150, v.dia, v.mes, 0.84)}${selloPartida(1090, 455, v.sello, r, 0.84)}${usuarioEnlace(v)}`;
    },
  });

  add({
    id: "podcast_enlace", name: "Podcast · enlace 1.91:1", group: "Podcast", w: 1200, h: 630, fields: podFields,
    variants: [{ etiqueta: "" }],
    render(v) {
      const r = RECIPES.podcast;
      const tag = v.etiqueta ? D.pillAuto(EM, 150, 50, TEAL, INK, String(v.etiqueta), D.fit(String(v.etiqueta), 26, E_COL - 60, "sans", 700, 2)) : "";
      const y1 = tag ? 298 : 250, s1 = D.fit(v.linea1, 96, E_COL), s2 = D.fit(v.linea2, 108, E_COL - 10);
      const y2 = y1 + Math.round(s2 * 0.98);
      const p = D.paragraph(EM, y2 + 50, v.texto, 26, E_COL, CREAM, { maxLines: 2, lineHeight: 33 });
      const cta = fitClip(v.cta, 25, 25, E_COL - 70, "sans", 700, 2);
      const ctaY = Math.min(E_SAFE - 52, y2 + 50 + p.height);
      return `${enlaceBase(r, v, false)}
        <ellipse cx="955" cy="486" rx="160" ry="16" fill="${INK}" opacity="0.22"/>
        ${D.mic(955, 300, 0.74, CREAM)}${D.d20(800, 470, 54, 12, false)}${D.sparkle(1120, 250, 40, CREAM)}${D.sparkle(820, 170, 50, SUN)}
        ${D.waveform(790, 1150, 545, 34, INK)}${tag}
        ${D.headline(EM, y1, v.linea1, s1, CREAM)}${D.headline(EM, y2, v.linea2, s2, SUN, TEAL, 7)}
        ${p.svg}${cta.text ? D.pillAuto(EM, ctaY, 52, SUN, INK, cta.text, cta.size) : ""}${usuarioEnlace(v)}`;
    },
  });

  add({
    id: "evento_enlace", name: "Evento semanal · enlace 1.91:1", group: "Eventos", w: 1200, h: 630, fields: eventoFields,
    variants: [{ receta: "podcast" }, { receta: "mesa", dado: false }],
    render(v) {
      const r = RECIPES[v.receta] || RECIPES.general;
      const tag = v.etiqueta ? D.pillAuto(EM, 150, 50, r.ink === CREAM ? TEAL : INK, r.ink === CREAM ? INK : CREAM, String(v.etiqueta), D.fit(String(v.etiqueta), 26, E_COL - 60, "sans", 700, 2)) : "";
      const cc = chipColors(r.bg);   // los chips van sobre el fondo, no sobre el bloque
      const chips = splitList(v.actividades).map((a, i) => [a.toUpperCase(), cc[i % 3]]);
      const filas = [["calendario", [v.dia, v.horario].filter((x) => String(x || "").trim()).join(" · ")], ["ubicacion", v.lugar]]
        .filter((x) => String(x[1] || "").trim());
      // Titular en dos renglones fijos (línea 1 en tinta, línea 2 destacada), como en evento_vertical
      const titular = { max: 100, min: 56, draw: (top, s) => {
        const a = D.fit(v.linea1, Math.round(s * 0.84), E_COL), b = D.fit(v.linea2, s, E_COL - 10);
        const y1 = Math.round(top + a * 0.8), y2 = Math.round(y1 + b * 0.98);
        return { svg: D.headline(EM, y1, v.linea1, a, r.ink) + D.headline(EM, y2, v.linea2, b, r.hl, r.hlShadow, 7), bottom: y2 + 8 };
      } };
      const frase = fitClip(v.frase, 25, 25, 560);
      return `${enlaceBase(r, v, false)}${D.illustration(v.dado ? "mixto" : "mesa", 955, 340, 0.5)}${tag}
        ${pilaEnlace(tag ? 222 : 160, titular, chips, filas, r.ink)}
        ${frase.text ? `<text x="${EM}" y="604" class="sans" font-weight="700" font-size="${frase.size}" fill="${r.ink}">${D.esc(frase.text)}</text>` : ""}${usuarioEnlace(v)}`;
    },
  });

  // ============================================================ ENCUESTAS
  // Pieza de la pregunta (post 4:5, historia 9:16 con zona libre para el sticker, enlace 1.91:1) y de resultados (barras).
  // Los votos se guardan con tools/encuestas.py (salida/encuestas/), que genera estas piezas con render_editor.py.
  // Sin fotos de personas: solo pregunta, opciones y marca.
  const ENC_DEF = ["Fantasía clásica", "Terror cósmico", "Ciencia ficción", ""];
  const ENC_VOTOS = [18, 11, 7, 0];
  const MARCADOR_OPTS = [["letras", "Letras (A, B, C, D)"], ["numeros", "Números (1, 2, 3, 4)"], ["emoji", "Emoji (campo «Emojis»)"], ["ninguno", "Sin marca"]];
  const encFields = (conVotos, extra = []) => [f.receta, f.etiqueta(conVotos ? "RESULTADOS" : "ENCUESTA"),
    { key: "pregunta", label: "Pregunta (corta, termina en ? o .)", type: "textarea", default: "¿Qué género jugamos en la próxima campaña?" },
    ...[1, 2, 3, 4].flatMap((i) => {
      const o = { key: `opcion${i}`, label: `Opción ${i}${i > 2 ? " (opcional: vacía = no se dibuja)" : ""}`, type: "text", default: ENC_DEF[i - 1] };
      return conVotos ? [o, { key: `votos${i}`, label: `Votos de la opción ${i}`, type: "number", default: ENC_VOTOS[i - 1] }] : [o];
    }),
    { key: "marcador", label: "Marca de cada opción", type: "select", options: MARCADOR_OPTS, default: "letras" },
    { key: "emojis", label: "Emojis (uno por opción, separados por coma)", type: "text", default: "🐉, 🐙, 🚀, 🎲" },
    ...extra, f.usuario];
  // Opciones no vacías, en orden; la marca (A, B…) sigue la posición entre las que se dibujan
  function encOpciones(v) {
    const emojis = splitList(v.emojis).map((e) => e.split(/\s+/)[0]);
    return [1, 2, 3, 4].map((i) => ({ t: String(v[`opcion${i}`] ?? "").trim(), votos: Math.max(0, Math.round(Number(v[`votos${i}`]) || 0)) }))
      .filter((o) => o.t)
      .map((o, k) => ({ ...o, marca: v.marcador === "ninguno" ? "" : v.marcador === "numeros" ? String(k + 1)
        : v.marcador === "emoji" ? (emojis[k] || "ABCD"[k]) : "ABCD"[k] }));
  }
  // Porcentajes enteros que suman 100 (mayor residuo)
  function encPorcentajes(votos) {
    const total = votos.reduce((a, b) => a + b, 0);
    if (!total) return votos.map(() => 0);
    const exactos = votos.map((x) => (x * 100) / total), base = exactos.map(Math.floor);
    let falta = 100 - base.reduce((a, b) => a + b, 0);
    exactos.map((x, i) => [x - base[i], i]).sort((a, b) => b[0] - a[0]).forEach(([, i]) => { if (falta > 0) { base[i]++; falta--; } });
    return base;
  }
  // Pregunta como titular: líneas equilibradas, baja de tamaño hasta caber en maxLines y en el alto disponible.
  // La última línea va destacada; crema sobre turquesa/coral solo si es titular grande (≥ 100 px), si no va en tinta.
  function encPregunta(v, r, x, top, maxW, alto, max, min, maxLines = 3, centrar = false) {
    const txt = String(v.pregunta || "").toUpperCase();
    let s = max, lines;
    for (;;) {
      lines = D.wrapBalanced(txt, s, maxW, "cond", 800);
      if ((lines.length <= maxLines && lines.length * s * 1.08 <= alto) || s <= min) break;
      s -= 4;
    }
    lines = lines.slice(0, maxLines);
    if (centrar) top += Math.max(0, Math.round((alto - (s * 0.92 + (lines.length - 1) * s * 1.08)) / 2));
    // Sobre sol el crema no contrasta: la línea destacada va en tinta con sombra coral
    const sobreSol = r.bg === SUN && r.hl === CREAM;
    const hl = sobreSol ? INK : r.hl === CREAM && r.bg !== INK && s < 100 ? r.ink : r.hl;
    const sombra = sobreSol ? CORAL : hl !== r.ink ? r.hlShadow : null;
    const svg = lines.map((l, i) => {
      const y = Math.round(top + s * 0.8 + i * s * 1.08), ult = i === lines.length - 1;
      return D.headline(x, y, l, s, ult ? hl : r.ink, ult ? sombra : null, Math.max(6, Math.round(s * 0.07)));
    }).join("");
    return { svg, bottom: Math.round(top + s * 0.8 + (lines.length - 1) * s * 1.08 + s * 0.12), size: s };
  }
  const ENC_BADGE = [[SUN, INK], [TEAL, INK], [CORAL, INK], [INK, CREAM]];
  function encBadge(cx, cy, rad, marca, k) {
    if (!marca) return "";
    const [fill, ink] = ENC_BADGE[k % 4];
    const fs = Math.max(26, Math.round(rad * (/^[A-Z0-9]$/.test(marca) ? 1.25 : 1.1)));
    return `<circle cx="${cx}" cy="${cy}" r="${rad}" fill="${fill}" stroke="${INK}" stroke-width="4"/>
      <text x="${cx}" y="${Math.round(cy + fs * 0.36)}" text-anchor="middle" class="cond" font-size="${fs}" fill="${ink}">${D.esc(marca)}</text>`;
  }
  // Texto de una opción en una o dos líneas centradas en cy; recorta con «…» solo con textos muy largos
  function encTextoOpcion(x, cy, txt, maxW, h, size, fill = INK) {
    let s = D.fit(txt, size, maxW, "sans", 700);
    let lines = [txt];
    if (s < Math.max(28, size * 0.8)) {
      s = Math.min(size, Math.floor((h - 12) / 2.3));
      lines = D.wrap(txt, s, maxW, "sans", 700);
      if (lines.length > 2) lines = [lines[0], fitClip(lines.slice(1).join(" "), s, s, maxW).text];
      if (lines.some((l) => D.measure(l, "sans", s, 700) > maxW)) lines = [fitClip(txt, s, s, maxW).text];
    }
    const lh = s * 1.18, y0 = cy - ((lines.length - 1) * lh) / 2 + s * 0.36;
    return `<text class="sans" font-weight="700" font-size="${s}" fill="${fill}">${lines.map((l, i) => `<tspan x="${x}" y="${Math.round(y0 + i * lh)}">${D.esc(l)}</tspan>`).join("")}</text>`;
  }
  // Tarjetas de opción (crema con sombra de tinta) repartidas en el alto disponible
  function encTarjetas(ops, x, top, w, alto, maxH = 124) {
    const n = Math.max(1, ops.length), gap = n > 3 ? 20 : 26;
    const ch = Math.min(maxH, Math.floor((alto - gap * (n - 1)) / n)), total = n * ch + (n - 1) * gap;
    let y = Math.round(top + (alto - total) / 2), out = "";
    ops.forEach((o, k) => {
      const rad = Math.round(ch * 0.33);
      const tx = o.marca ? x + 28 + rad * 2 + 24 : x + 40;
      out += `<rect x="${x + 8}" y="${y + 8}" width="${w}" height="${ch}" rx="26" fill="${INK}"/>
        <rect x="${x}" y="${y}" width="${w}" height="${ch}" rx="26" fill="${CREAM}" stroke="${INK}" stroke-width="5"/>
        ${encBadge(x + 28 + rad, y + ch / 2, rad, o.marca, k)}
        ${encTextoOpcion(tx, y + ch / 2, o.t, x + w - 36 - tx, ch, n > 3 ? 36 : 40)}`;
      y += ch + gap;
    });
    return out;
  }
  const ENC_VARIANTS = [{ opcion3: "", opcion4: "" }, { opcion4: "Otra cosa, la propones tú en los comentarios" }, { marcador: "emoji", receta: "podcast" }, { marcador: "ninguno", receta: "convocatoria" }];

  add({
    id: "encuesta_post", name: "Encuesta 4:5 (pregunta y opciones)", group: "Encuestas", w: 1080, h: 1350,
    fields: encFields(false, [{ key: "pie", label: "Pie (dónde se vota)", type: "text", default: "VOTA EN LAS HISTORIAS Y EN EL CANAL." }]),
    variants: ENC_VARIANTS,
    render(v) {
      const r = RECIPES[v.receta] || RECIPES.general, ops = encOpciones(v);
      const tag = v.etiqueta ? D.pillAuto(64, 186, 50, r.ink === CREAM ? TEAL : INK, r.ink === CREAM ? INK : CREAM, v.etiqueta, 20) : "";
      const q = encPregunta(v, r, 64, tag ? 262 : 222, 952, tag ? 300 : 340, 128, 60, 3, true);
      const pie = fitClip(v.pie, 28, 24, 952, "sans", 700, 3);
      return `${D.background(1080, 1350, r.bg, r.light)}${D.corner(1080, ...r.corner)}${D.header(110, 104, 1, r.ink)}${tag}${q.svg}
        <path d="M0,640 L1080,580 L1080,618 L0,678 Z" fill="${CREAM}"/>
        <path d="M0,678 L1080,618 L1080,1160 L0,1205 Z" fill="${r.block}"/><path d="M0,678 L1080,618 L1080,1160 L0,1205 Z" fill="url(#dots)"/>
        ${D.sparkle(1040, 652, 42, SUN)}${D.sparkle(34, 1168, 30, CREAM)}
        ${encTarjetas(ops, 64, 690, 944, 452)}
        <path d="M0,1205 L1080,1160 L1080,1350 L0,1350 Z" fill="${INK}"/><path d="M0,1205 L1080,1160 L1080,1172 L0,1217 Z" fill="${SUN}"/>
        ${pie.text ? `<text x="540" y="1270" text-anchor="middle" class="sans" font-weight="700" font-size="${pie.size}" fill="${CREAM}" letter-spacing="3">${D.esc(pie.text)}</text>` : ""}
        <text x="540" y="1316" text-anchor="middle" class="sans" font-weight="700" font-size="28" fill="${SUN}">${D.esc(v.usuario)}</text>`;
    },
  });

  add({
    id: "encuesta_historia", name: "Encuesta historia 9:16 (zona para el sticker)", group: "Encuestas", w: 1080, h: 1920, safe: "story",
    fields: encFields(false, [{ key: "mostrar_opciones", label: "Mostrar las opciones abajo (además del sticker)", type: "checkbox", default: true },
      { key: "pie", label: "Frase de cierre (si no se muestran las opciones)", type: "text", default: "TOCA TU RESPUESTA." }]),
    variants: [...ENC_VARIANTS, { mostrar_opciones: false }],
    render(v) {
      const r = RECIPES[v.receta] || RECIPES.general, ops = v.mostrar_opciones ? encOpciones(v) : [];
      const tag = v.etiqueta ? D.pillAuto(76, 400, 60, r.ink === CREAM ? TEAL : INK, r.ink === CREAM ? INK : CREAM, v.etiqueta, 24) : "";
      const q = encPregunta(v, r, 72, tag ? 498 : 430, 930, tag ? 330 : 398, 150, 60, 4, true);
      // Zona libre (sin texto) para pegar el sticker de encuesta de Instagram / WhatsApp
      const zona = `<g data-guia="1"><rect x="120" y="948" width="840" height="392" rx="44" fill="${CREAM}" fill-opacity="0.3" stroke="${INK}" stroke-width="5" stroke-dasharray="22 16"/></g>`;
      let abajo = "";
      if (ops.length) {
        const cw = 452, ch = 72, filas = Math.ceil(ops.length / 2);
        abajo = ops.map((o, k) => {
          const fila = Math.floor(k / 2), sola = k === ops.length - 1 && ops.length % 2 === 1;
          const x = sola ? 540 - cw / 2 : 76 + (k % 2) * (cw + 24), y = 1440 + fila * (ch + 16) + (filas === 1 ? 44 : 0);
          const t = fitClip((o.marca ? o.marca + " · " : "") + o.t, 32, 24, cw - 48, "sans", 700);
          return `<rect x="${x}" y="${y}" width="${cw}" height="${ch}" rx="${ch / 2}" fill="${CREAM}" stroke="${INK}" stroke-width="4"/>
            <text x="${x + cw / 2}" y="${Math.round(y + ch / 2 + t.size * 0.36)}" text-anchor="middle" class="sans" font-weight="700" font-size="${t.size}" fill="${INK}">${D.esc(t.text)}</text>`;
        }).join("");
      } else if (String(v.pie || "").trim()) {
        abajo = `<text x="540" y="1530" text-anchor="middle" class="cond" font-size="${D.fit(v.pie, 84, 920)}" fill="${SUN}">${D.esc(v.pie)}</text>`;
      }
      return `${D.background(1080, 1920, r.bg, r.light)}${D.corner(1080, ...r.corner, 260)}${D.header(132, 300, 1.22, r.ink)}${tag}${q.svg}
        <path d="M0,900 L1080,840 L1080,880 L0,940 Z" fill="${CREAM}"/>
        <path d="M0,940 L1080,880 L1080,1360 L0,1420 Z" fill="${r.block}"/><path d="M0,940 L1080,880 L1080,1360 L0,1420 Z" fill="url(#dots)"/>
        ${zona}${D.sparkle(64, 1010, 56, SUN)}${D.sparkle(1022, 1300, 44, CREAM)}${D.sparkle(1010, 960, 30, INK)}
        <path d="M0,1420 L1080,1360 L1080,1920 L0,1920 Z" fill="${INK}"/><path d="M0,1420 L1080,1360 L1080,1372 L0,1432 Z" fill="${SUN}"/>
        ${abajo}${D.pillAuto(540, 1614, 52, SUN, INK, v.usuario, 26, { anchor: "middle" })}`;
    },
  });

  add({
    id: "encuesta_resultado", name: "Resultado de encuesta 4:5 (barras)", group: "Encuestas", w: 1080, h: 1350,
    fields: encFields(true, [{ key: "redes", label: "Redes donde se votó", type: "text", default: "IG · TG · WA" },
      { key: "fecha", label: "Fecha (cierre)", type: "text", default: "30 de noviembre" }]),
    variants: [{ opcion3: "", opcion4: "" }, { opcion4: "Otra cosa", votos4: 4, marcador: "numeros" }, { votos1: 0, votos2: 0, votos3: 0, votos4: 0 },
      { votos1: 9, votos2: 9, votos3: 2, receta: "podcast" }, { receta: "mesa", marcador: "emoji" }, { receta: "convocatoria" }],
    render(v) {
      const r = RECIPES[v.receta] || RECIPES.general, ops = encOpciones(v);
      const votos = ops.map((o) => o.votos), pct = encPorcentajes(votos), total = votos.reduce((a, b) => a + b, 0), max = Math.max(0, ...votos);
      const tag = v.etiqueta ? D.pillAuto(64, 186, 50, r.ink === CREAM ? TEAL : INK, r.ink === CREAM ? INK : CREAM, v.etiqueta, 20) : "";
      const q = encPregunta(v, r, 64, tag ? 258 : 218, 952, tag ? 236 : 276, 104, 56, 3, true);
      const win = r.bg === SUN ? CORAL : SUN, otro = r.bg === SUN ? TEAL : r.bg;
      const n = Math.max(1, ops.length), gap = 18, alto = 478;
      const rowH = Math.min(128, Math.floor((alto - gap * (n - 1)) / n)), totalH = n * rowH + (n - 1) * gap;
      let y = Math.round(600 + (alto - totalH) / 2), barras = "";
      ops.forEach((o, k) => {
        const gana = total > 0 && o.votos === max, bh = Math.max(30, Math.min(52, rowH - 62)), by = y + rowH - bh;
        const der = `${o.votos} ${o.votos === 1 ? "voto" : "votos"} · ${pct[k]} %`;
        const derW = D.measure(der, "sans", 30, 700) + 24;
        const lab = fitClip((o.marca ? o.marca + " · " : "") + o.t, gana ? 34 : 30, 24, 952 - derW, "sans", 700);
        const fw = pct[k] > 0 ? Math.max(bh, Math.round(944 * pct[k] / 100)) : 0;
        barras += `<text x="64" y="${by - 16}" class="sans" font-weight="${gana ? 800 : 700}" font-size="${lab.size}" fill="${INK}">${D.esc(lab.text)}</text>
          <text x="1016" y="${by - 16}" text-anchor="end" class="sans" font-weight="700" font-size="30" fill="${INK}">${D.esc(der)}</text>
          ${gana ? `<rect x="72" y="${by + 8}" width="944" height="${bh}" rx="${bh / 2}" fill="${INK}"/>` : ""}
          <rect x="64" y="${by}" width="952" height="${bh}" rx="${bh / 2}" fill="${CREAM}" stroke="${INK}" stroke-width="4"/>
          ${fw ? `<rect x="68" y="${by + 4}" width="${fw - 8}" height="${bh - 8}" rx="${(bh - 8) / 2}" fill="${gana ? win : otro}"/>` : ""}
          ${gana ? D.sparkle(Math.min(1000, 64 + fw + 4), by + 2, 40, INK) : ""}`;
        y += rowH + gap;
      });
      const totalTxt = total > 0 ? `${total} ${total === 1 ? "VOTO" : "VOTOS"} EN TOTAL.` : "SIN VOTOS TODAVÍA.";
      const pieTxt = [String(v.redes || "").trim() && `Redes: ${String(v.redes).trim()}`, String(v.fecha || "").trim()].filter(Boolean).join(" · ");
      const pieT = fitClip(pieTxt, 26, 22, 560, "sans", 700);
      const usr = fitClip(v.usuario, 26, 22, 360, "sans", 700);
      return `${D.background(1080, 1350, r.bg, r.light)}${D.corner(1080, ...r.corner)}${D.header(110, 104, 1, r.ink)}${tag}${q.svg}
        <path d="M0,540 L1080,480 L1080,518 L0,578 Z" fill="${CREAM}"/>
        <path d="M0,578 L1080,518 L1080,1100 L0,1150 Z" fill="${r.block}"/><path d="M0,578 L1080,518 L1080,1100 L0,1150 Z" fill="url(#dots)"/>
        ${D.sparkle(1036, 556, 36, SUN)}${barras}
        <path d="M0,1150 L1080,1100 L1080,1350 L0,1350 Z" fill="${INK}"/><path d="M0,1150 L1080,1100 L1080,1112 L0,1162 Z" fill="${SUN}"/>
        <text x="64" y="1250" class="cond" font-size="${D.fit(totalTxt, 72, 952)}" fill="${total > 0 ? CREAM : SUN}">${D.esc(totalTxt)}</text>
        ${pieT.text ? `<text x="64" y="1302" class="sans" font-weight="700" font-size="${pieT.size}" fill="${CREAM}">${D.esc(pieT.text)}</text>` : ""}
        ${usr.text ? `<text x="1016" y="1302" text-anchor="end" class="sans" font-weight="700" font-size="${usr.size}" fill="${SUN}">${D.esc(usr.text)}</text>` : ""}`;
    },
  });

  add({
    id: "encuesta_enlace", name: "Encuesta · enlace 1.91:1", group: "Encuestas", w: 1200, h: 630,
    fields: encFields(false),
    variants: ENC_VARIANTS,
    render(v) {
      const r = RECIPES[v.receta] || RECIPES.general, ops = encOpciones(v);
      const tag = v.etiqueta ? D.pillAuto(EM, 150, 50, r.ink === CREAM ? TEAL : INK, r.ink === CREAM ? INK : CREAM, String(v.etiqueta), D.fit(String(v.etiqueta), 26, E_COL - 60, "sans", 700, 2)) : "";
      const top = tag ? 222 : 160, pitch = ops.length > 3 ? 44 : 50;
      // La pregunta baja de tamaño hasta que pregunta + opciones quepan encima de E_SAFE
      let s = 84, q;
      for (;;) {
        q = encPregunta(v, r, EM, top, E_COL, 999, s, s, 3);
        if (q.bottom + 22 + ops.length * pitch <= E_SAFE || s <= 44) break;
        s -= 4;
      }
      const filas = ops.map((o, k) => {
        const cy = q.bottom + 22 + k * pitch + pitch / 2, rad = 21;
        const tx = o.marca ? EM + rad * 2 + 18 : EM;
        const t = fitClip(o.t, 30, 24, E_COL - (tx - EM));
        return `${encBadge(EM + rad, cy, rad, o.marca, k)}<text x="${tx}" y="${Math.round(cy + t.size * 0.36)}" class="sans" font-weight="700" font-size="${t.size}" fill="${r.ink}">${D.esc(t.text)}</text>`;
      }).join("");
      return `${enlaceBase(r, v, false)}
        <ellipse cx="955" cy="500" rx="150" ry="16" fill="${INK}" opacity="0.22"/>
        ${D.d20(955, 330, 120, -8)}${D.d6(1080, 450, 0.6)}${D.sparkle(840, 190, 46, r.block === SUN ? CREAM : SUN)}${D.sparkle(1110, 230, 32, CREAM)}
        ${tag}${q.svg}${filas}${usuarioEnlace(v)}`;
    },
  });

  window.TPDTemplates = templates;
})();
