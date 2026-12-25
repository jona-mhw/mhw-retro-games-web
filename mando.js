// los controles físicos: DualSense de PS5 y cualquier gamepad estándar.
//
// dos capas, igual que en DOWNFOX (de ahí vienen los reportes):
// - Gamepad API: funciona sola al apretar un botón. da lectura y vibración.
// - WebHID, con un clic la primera vez: gatillos adaptativos y luz.
//
// entrada: cada botón aprieta la tecla que ese juego usa (JUEGOS), con la misma
// press/release de los botones táctiles. los juegos no se enteran del mando.
// el stick va analógico donde se nota: mueve la nave, dobla el auto, apunta.
//
// salida: los juegos ya dicen qué pasó con un nombre de sonido, así que la
// háptica cuelga de ahí (TACTO): lo que suena grave golpea grueso, lo que suena
// agudo roza fino, y lo que se repite mucho casi no vibra, para no cansar.
// nada queda prendido: los golpes vencen solos y el fondo dura 150 ms.
(() => {
  const CLAVE = "mhw-arcade:mando";
  const lim = (v, a, b) => Math.max(a, Math.min(b, v));
  const BOT = ["cruz", "circulo", "cuadrado", "triangulo", "l1", "r1", "l2", "r2", "create", "options",
               "l3", "r3", "arriba", "abajo", "izq", "der"];
  const CRUCETA = { arriba: "up", abajo: "down", izq: "left", der: "right" };

  // --- los gatillos: tres sensaciones -------------------------------------
  const LIBRE = [5, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
  const g11 = (...a) => [...a.map(v => lim(Math.round(v), 0, 255)), ...LIBRE.slice(a.length).fill(0)];
  const duro = (desde, f) => g11(1, desde, f);             // resiste parejo
  // cede de golpe, como un arma, justo donde el juego lo cuenta (ENTRA)
  const ENTRA = 0.35;
  const clic = f => g11(2, 40, ENTRA * 255, f);
  const tiembla = (hz, f, desde = 20) => g11(6, hz, f, desde);

  // --- cada juego: botones, stick, luz y gatillos --------------------------
  // `sigue`: lo que ya venías apretando sigue valiendo al partir (acelerar).
  const JUEGOS = {
    asteroides: { luz: [40, 200, 255], stick: "x", sigue: "r2 l2 cruz", bot: { r2: "up", l2: "down", cruz: "space", r1: "x", cuadrado: "x", circulo: "x", triangulo: "c" },
      r2: m => m.r2 > 0.35 ? tiembla(30, 70) : duro(25, 60), l2: () => duro(15, 140) },
    autos: { luz: [255, 160, 30], stick: "x", sigue: "r2 l2 cruz cuadrado", bot: { r2: "up", cruz: "up", l2: "down", cuadrado: "down", circulo: "down" },
      r2: () => mot.derrape ? tiembla(18, 90) : duro(20, 95 - 65 * mot.rev), l2: () => mot.derrape ? tiembla(24, 150) : duro(12, 60 + 110 * mot.rev) },
    bloques: { luz: [130, 80, 255], stick: "baja", bot: { arriba: "space", cruz: "up", circulo: "up", r2: "space", l1: "c", r1: "c", triangulo: "c", cuadrado: "z", l2: "z" },
      r2: () => clic(200), l2: () => clic(110) },
    cruzar: { luz: [90, 230, 90], stick: "4", bot: { cruz: "up" } },
    culebra: { luz: [60, 220, 70], stick: "4", bot: { triangulo: "up", cruz: "down", cuadrado: "left", circulo: "right" } },
    esquiva: { luz: [255, 60, 120], stick: "nada", deriva: [4.4, 0], sigue: "r2 cruz", bot: { r2: "space", cruz: "space", r1: "space" },
      r2: m => m.r2 > 0.35 ? tiembla(13, 110) : duro(30, 45) },
    gancho: { luz: [60, 130, 255], stick: "nada", sigue: "r2 l2 cruz", bot: { r2: "space", l2: "space", cruz: "space", r1: "space", l1: "space" },
      r2: () => cuerda(), l2: () => cuerda() },
    neon: { luz: [255, 40, 200], stick: "nada", deriva: [3.4, 3.4], sigue: "l2 l1", bot: { r2: "x", r1: "x", cruz: "x", cuadrado: "x", l2: "z", l1: "z" },
      r2: () => clic(220), l2: () => duro(20, 70) },
    pong: { luz: [255, 220, 60], stick: "nada", deriva: [7.4, 0], bot: { r2: "space", cruz: "space", r1: "space" },
      r2: () => clic(220) },
    powder: { luz: [255, 110, 30], stick: "nada", cursor: true, cruceta: false, bot: { options: "space", circulo: "esc", triangulo: "h", cuadrado: "x", l1: "z", r1: "tab" },
      r2: m => m.r2 > 0.3 ? tiembla(42, 45) : duro(20, 45), l2: m => m.l2 > 0.3 ? tiembla(26, 70) : duro(10, 90) },
    rebote: { luz: [40, 230, 170], stick: "nada", bot: { r2: "space", cruz: "space" },
      r2: () => clic(235) },
  };
  // fuera de la partida todos los juegos se manejan igual
  const NAV = { stick: "4", bot: { cruz: "enter", circulo: "esc", options: "enter" } };
  const INICIALES = { stick: "4", bot: { ...NAV.bot, circulo: "left" } };     // ○ corrige la letra, no bota el récord
  const LUZ_MENU = [30, 200, 190];

  // --- lo que se siente: [fino, grueso, ms], uno o varios seguidos ---------
  const TACTO = {
    mover: [0.14, 0, 45], elegir: [0.3, 0.2, 70], cuenta: [0, 0.32, 70], ya: [0.45, 0.6, 150], pausa: [0.2, 0, 60],
    fin: [[0, 0.6, 130], [0, 0.35, 130], [0, 0.18, 160]], record: [[0.4, 0, 80], [0, 0, 50], [0.5, 0, 80], [0, 0, 50], [0.7, 0.7, 260]],
    golpe: [0.4, 0.42, 65], pared: [0.24, 0, 45], toc: [0.32, 0, 45],
    dano: [[0.9, 1, 170], [0.4, 0.5, 150]], rompe: [0.36, 0.22, 60],
    boom: [[0.5, 0.85, 130], [0.2, 0.4, 150]], megaboom: [[1, 1, 230], [0.5, 0.7, 200], [0.2, 0.3, 240]],
    laser: [0.42, 0.1, 100], smash: [[0.3, 0, 45], [0.8, 1, 130]], salto: [0.2, 0.08, 50], vuelo: [0.3, 0, 110],
    gancho: [0.5, 0.45, 60], cae: [0.12, 0.5, 65], agua: [[0.3, 0.5, 140], [0.35, 0, 200]],
    moneda: [[0.28, 0, 45], [0, 0, 35], [0.4, 0, 55]], come: [0.26, 0.16, 60], nota: [0.22, 0, 45], roce: [0.42, 0, 55],
    poder: [[0.2, 0, 50], [0.35, 0, 50], [0.55, 0.2, 80]], linea: [[0.4, 0.3, 80], [0.25, 0, 90]],
    grande: [[0.45, 0.65, 120], [0.35, 0.2, 130]], vida: [[0.4, 0.1, 70], [0, 0, 45], [0.5, 0.25, 110]], fase: [[0.2, 0.2, 90], [0.4, 0.4, 130]],
    alerta: [[0, 0.5, 80], [0, 0, 80], [0, 0.5, 80], [0, 0, 80], [0, 0.5, 80]], tren: [[0.2, 0.45, 320], [0.3, 0.6, 420]],
    pierde: [0, 0.3, 130], vacio: [0.18, 0, 45], rayo: [[1, 0.8, 110], [0.35, 0.3, 200]], silbido: [0.1, 0, 60],
    chispa: [0.12, 0, 45], grano: [0.1, 0, 45], raspa: [0.14, 0, 45], burbuja: [0.08, 0, 45],
  };
  const DESTELLO = { dano: [255, 0, 0], megaboom: [255, 255, 255], record: [255, 190, 0], vida: [255, 190, 0], rayo: [200, 220, 255], agua: [0, 40, 255] };

  // --- estado ---------------------------------------------------------------
  let hid = null, bt = false, crudo = null, tHid = 0, bateria = null, pad = null, esDS = false;
  let activo = false, est = null, escena = "nav", nivel = localStorage.getItem(CLAVE) || "fuerte";
  let pulsos = [], fondo = { f: 0, g: 0, hasta: 0 }, soga = { f: 0, hasta: 0 }, destello = { c: null, hasta: 0 };
  const mot = { rev: 0, derrape: false, sirena: 0, hasta: 0 };
  const ap = {}, comido = new Set();       // fuente -> tecla apretada; lo que espera a soltarse
  const cuenta = { toques: 0, envios: 0 };
  const cursor = { x: 0, y: 0, b: 0, el: null };
  const K = { fuerte: 1, suave: 0.5, nada: 0 };
  const idJuego = () => new URLSearchParams(location.search).get("game");
  const jugando = () => escena === "play";
  const ficha = () => jugando() ? JUEGOS[idJuego()] || { stick: "4", bot: { cruz: "space" } } : escena === "initials" ? INICIALES : NAV;
  const cuerda = () => performance.now() < soga.hasta ? duro(8, 55 + 185 * soga.f) : clic(90);

  // --- WebHID ---------------------------------------------------------------
  const TAB = new Uint32Array(256).map((_, i) => { let c = i; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; return c; });
  const crc32 = b => { let c = 0xFFFFFFFF; for (const x of b) c = TAB[(c ^ x) & 255] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; };
  const FILTRO = [{ vendorId: 0x054c, productId: 0x0ce6 }, { vendorId: 0x054c, productId: 0x0df2 }];   // DualSense y Edge

  async function abrir(d) {
    if (!d.opened) await d.open();
    const sal = d.collections.flatMap(c => c.outputReports || []).map(r => r.reportId);
    bt = sal.includes(0x31) && !sal.includes(0x02);
    if (bt) try { await d.receiveFeatureReport(0x05); } catch (e) {}      // pasa el bluetooth a reporte completo
    d.addEventListener("inputreport", e => {
      if (e.reportId === 1 && e.data.byteLength >= 40) leerHID(e.data, 0);
      else if (e.reportId === 0x31) leerHID(e.data, 1);
    });
    navigator.hid.addEventListener("disconnect", e => { if (e.device === d) { hid = null; crudo = null; pintar(); } });
    hid = d; esDS = true; clave = "";
    if (bt) { const c = new Uint8Array(47); c[38] = 2; c[41] = 2; await d.sendReport(...envolver(c)).catch(() => {}); }   // suelta la animación inicial de la luz
    pintar();
  }
  function leerHID(v, o) {
    const e = i => (v.getUint8(o + i) - 127.5) / 127.5, b0 = v.getUint8(o + 7), b1 = v.getUint8(o + 8), h = b0 & 15;
    const B = (b, m) => b & m ? 1 : 0;
    tHid = performance.now();
    if (v.byteLength > o + 52) { const n = (v.getUint8(o + 52) & 15) * 10 + 5; if (n !== bateria) { bateria = n; pintar(); } }
    crudo = { ejes: [e(0), e(1), e(2), e(3)], l2: v.getUint8(o + 4) / 255, r2: v.getUint8(o + 5) / 255,
      b: { cuadrado: B(b0, 16), cruz: B(b0, 32), circulo: B(b0, 64), triangulo: B(b0, 128), l1: B(b1, 1), r1: B(b1, 2),
           create: B(b1, 16), options: B(b1, 32), l3: B(b1, 64), r3: B(b1, 128),
           arriba: +(h === 7 || h <= 1), der: +(h >= 1 && h <= 3), abajo: +(h >= 3 && h <= 5), izq: +(h >= 5 && h <= 7) } };
  }
  function armar(fino, grueso, l2, r2, rgb) {
    const c = new Uint8Array(47);
    c[0] = 0x0F; c[1] = 0x14; c[2] = fino * 255; c[3] = grueso * 255;
    c.set(r2, 10); c.set(l2, 21); c[38] = 0x04; c[43] = 0x04; c.set(rgb, 44);
    return envolver(c);
  }
  let seq = 0;
  function envolver(c) {
    if (!bt) return [0x02, c];
    const d = new Uint8Array(77);
    d[0] = (seq++ & 15) << 4; d[1] = 0x10; d.set(c, 2);
    new DataView(d.buffer).setUint32(73, crc32([0xA2, 0x31, ...d.subarray(0, 73)]), true);
    return [0x31, d];
  }
  let clave = "", enviando = false, pend = null;
  function emitir(...a) {
    if (!hid) return;
    const k = a.map(x => Array.isArray(x) ? x.join() : x).join("|");
    if (k === clave) { pend = null; return; }
    if (enviando) { pend = a; return; }
    clave = k; enviando = true; cuenta.envios += 1;
    hid.sendReport(...armar(...a)).catch(() => { clave = ""; }).finally(() => {
      enviando = false; const p = pend; pend = null; if (p) emitir(...p);
    });
  }

  // --- lectura --------------------------------------------------------------
  const curva = v => { const a = Math.abs(v), z = 0.11; return a < z ? 0 : Math.sign(v) * Math.min(1, (a - z) / (0.95 - z)) ** 1.35; };
  function leer() {
    let c = hid && crudo && performance.now() - tHid < 400 ? crudo : null;
    const antes = pad;
    pad = null;
    for (const p of navigator.getGamepads ? navigator.getGamepads() : []) {
      if (!p || !p.connected || p.buttons.length < 12) continue;
      pad = p;
      if (/dualsense|054c/i.test(p.id)) esDS = true;
      if (!c) {
        const b = {};
        BOT.forEach((n, i) => { b[n] = p.buttons[i] && p.buttons[i].pressed ? 1 : 0; });
        c = { ejes: [0, 1, 2, 3].map(i => p.axes[i] || 0), l2: p.buttons[6].value, r2: p.buttons[7].value, b };
      }
      break;
    }
    if (!!antes !== !!pad) pintar();
    if (!c) return null;
    const x = curva(c.ejes[0]), y = curva(c.ejes[1]);
    // el gatillo entra a un tercio y suelta más atrás: así no tartamudea
    const b = { ...c.b, l2: c.l2 > (est && est.b.l2 ? 0.2 : ENTRA), r2: c.r2 > (est && est.b.r2 ? 0.2 : ENTRA) };
    return { x, y, l2: c.l2, r2: c.r2, b };
  }

  // --- mando -> teclas --------------------------------------------------------
  function pon(src, tecla, on) {
    if (!on) comido.delete(src);
    if (on && !ap[src] && !comido.has(src)) { ap[src] = tecla; press(tecla); }
    else if (!on && ap[src]) { const t = ap[src]; delete ap[src]; release(t); }
  }
  // index.html suelta las teclas; lo que siga apretado no cuenta de nuevo hasta
  // soltarlo (si no, la ✕ que eligió el juego también pasaba su título)
  function soltar() { for (const s in ap) { delete ap[s]; comido.add(s); } if (cursor.b) comido.add("cursor"); botonMouse(0); }
  function teclas(m) {
    const f = ficha();
    for (const n of BOT) {
      let t = f.bot[n] || (f.cruceta === false ? null : CRUCETA[n]);
      if (n === "options" && jugando() && !t) t = "esc";              // pausa
      if (t || ap[n]) pon(n, t, !!m.b[n]);
    }
    if (m.b.create && !comido.has("create")) { comido.add("create"); mhwSonModo(); }
    if (!m.b.create) comido.delete("create");
    // el stick como flechas: manda el eje más inclinado, con margen para no parpadear
    const on = s => ap[s] ? 0.32 : 0.5, ax = Math.abs(m.x), ay = Math.abs(m.y), s = f.stick;
    const vx = s !== "nada" && (s === "x" || ax >= ay), vy = s !== "nada" && s !== "x" && ay > ax;
    pon("s-izq", "left", vx && m.x < -on("s-izq")); pon("s-der", "right", vx && m.x > on("s-der"));
    pon("s-arr", "up", vy && s !== "baja" && m.y < -on("s-arr")); pon("s-aba", "down", vy && m.y > on("s-aba"));
  }

  // powder se pinta con el mouse: el stick mueve un cursor, R2 pinta y L2 borra
  function lienzo() { return document.querySelector("#pyxel-screen canvas"); }
  function evMouse(tipo, boton) {
    const c = lienzo();
    if (c) c.dispatchEvent(new MouseEvent(tipo, { clientX: cursor.x, clientY: cursor.y, button: boton, buttons: tipo === "mousedown" ? (boton ? 2 : 1) : 0, bubbles: true, cancelable: true, view: window }));
  }
  function botonMouse(b) {                                              // 0 nada, 1 pintar, 2 borrar
    if (b === cursor.b) return;
    if (cursor.b) evMouse("mouseup", cursor.b === 2 ? 2 : 0);
    cursor.b = b;
    if (b) evMouse("mousedown", b === 2 ? 2 : 0);
  }
  function moverCursor(m, dt) {
    const on = jugando() && activo && ficha().cursor, c = lienzo();
    if (cursor.el) cursor.el.hidden = !on;
    if (!on || !c) { botonMouse(0); return; }
    const r = c.getBoundingClientRect();
    if (!cursor.el) { cursor.el = document.createElement("div"); cursor.el.id = "mira"; document.body.appendChild(cursor.el); }
    if (!cursor.x) { cursor.x = r.left + r.width / 2; cursor.y = r.top + r.height * 0.4; }
    const v = Math.min(r.width, r.height) * 0.95 * dt, dx = m.x + (m.b.der || 0) * 0.35 - (m.b.izq || 0) * 0.35, dy = m.y + (m.b.abajo || 0) * 0.35 - (m.b.arriba || 0) * 0.35;
    if (dx || dy) {
      cursor.x = lim(cursor.x + dx * v, r.left + 1, r.right - 2); cursor.y = lim(cursor.y + dy * v, r.top + 1, r.bottom - 2);
      evMouse("mousemove", 0);
    }
    cursor.el.style.transform = `translate(${cursor.x}px, ${cursor.y}px)`;
    if (!m.b.r2 && !m.b.cruz && !m.b.l2) comido.delete("cursor");
    botonMouse(comido.has("cursor") ? 0 : m.b.r2 || m.b.cruz ? 1 : m.b.l2 ? 2 : 0);
  }

  // --- salida -----------------------------------------------------------------
  function toque(nombre) {
    const h = TACTO[nombre];
    if (!h || !activo) return;
    cuenta.toques += 1;
    let t = performance.now();
    if (pulsos.length > 24) pulsos.splice(0, 12);
    for (const [f, g, ms] of Array.isArray(h[0]) ? h : [h]) { if (f || g) pulsos.push({ a: t, z: t + ms, f, g }); t += ms; }
    if (DESTELLO[nombre]) destello = { c: DESTELLO[nombre], hasta: performance.now() + 260 };
  }
  let ultSal = 0, ultVib = 0, callado = true;
  function sentir(t) {
    if (t - ultSal < 30) return;
    ultSal = t;
    let f = 0, g = 0;
    pulsos = pulsos.filter(p => p.z > t);
    for (const p of pulsos) if (t >= p.a) {                 // pega entero y se apaga en el último tercio
      const k = Math.min(1, (p.z - t) / (p.z - p.a) * 3);
      f = Math.max(f, p.f * k); g = Math.max(g, p.g * k);
    }
    const juega = jugando();
    if (juega && t < fondo.hasta) { f = Math.max(f, fondo.f); g = Math.max(g, fondo.g); }
    if (juega && t < mot.hasta) {                             // el auto: ronroneo, y la goma al derrapar
      f = Math.max(f, 0.05 + mot.rev * 0.1 + (mot.derrape ? 0.32 + Math.random() * 0.2 : 0));
      g = Math.max(g, mot.derrape ? 0.12 : 0);
    } else { mot.rev = 0; mot.derrape = false; mot.sirena = 0; }
    const k = K[nivel];
    // en pasos de 1/40: lo que redondea a cero es cero de verdad y no queda un hilo
    f = Math.round(lim(f * k, 0, 1) * 40) / 40; g = Math.round(lim(g * k, 0, 1) * 40) / 40;
    callado = !f && !g;
    if (hid) {
      const j = JUEGOS[idJuego()], m = est || { l2: 0, r2: 0 };
      const gat = n => juega && k && j && j[n] ? j[n](m) : LIBRE;
      let luz = t < destello.hasta ? destello.c : j ? j.luz : LUZ_MENU;
      if (juega && mot.sirena && t >= destello.hasta) luz = (t / 260 | 0) % 2 ? [255, 0, 0] : [0, 30, 255];
      emitir(f, g, gat("l2"), gat("r2"), escena === "pause" ? luz.map(v => v >> 2) : luz);
    } else if (pad && pad.vibrationActuator && !callado && t - ultVib > 45) {
      ultVib = t;
      try { const p = pad.vibrationActuator.playEffect("dual-rumble", { duration: 90, strongMagnitude: g, weakMagnitude: f }); if (p && p.catch) p.catch(() => {}); } catch (e) {}
    }
  }
  function callar() {
    pulsos = []; fondo.hasta = soga.hasta = mot.hasta = 0;
    if (hid) emitir(0, 0, LIBRE, LIBRE, LUZ_MENU);
    try { const p = pad && pad.vibrationActuator && pad.vibrationActuator.reset && pad.vibrationActuator.reset(); if (p && p.catch) p.catch(() => {}); } catch (e) {}
  }

  // --- el botón de la barra: activa los gatillos o cambia la fuerza ----------
  const DICE = { fuerte: "vibración fuerte", suave: "vibración suave", nada: "sin vibración" };
  const puedeHID = () => !!navigator.hid && esDS && !hid;
  function pintar() {
    const b = document.getElementById("mnd");
    if (!b) return;
    b.hidden = !pad && !hid;
    const s = puedeHID() ? "activar gatillos" : "mando: " + { fuerte: "fuerte", suave: "suave", nada: "sin vibrar" }[nivel] + (hid && bateria !== null && bateria <= 15 ? " · batería " + bateria + "%" : "");
    if (b.textContent !== s) b.textContent = s;
    b.title = puedeHID() ? "elige el DualSense en la ventana que se abre: suma gatillos adaptativos y luz" : DICE[nivel];
    b.classList.toggle("on", puedeHID());
  }
  let avisado = false;
  function avisar(s, ms = 4200) {
    let d = document.getElementById("aviso-mando");
    if (!d) { d = document.createElement("div"); d.id = "aviso-mando"; document.body.appendChild(d); }
    d.textContent = s; d.classList.add("ver");
    clearTimeout(avisar.t); avisar.t = setTimeout(() => d.classList.remove("ver"), ms);
  }
  async function boton() {
    if (puedeHID()) {
      try {
        const [d] = await navigator.hid.requestDevice({ filters: FILTRO });
        if (d) { await abrir(d); activo = true; toque("ya"); avisar("DualSense listo: gatillos, luz y vibración"); }
      } catch (e) { avisar("no se pudo activar: " + e.message); }
    } else {
      nivel = { fuerte: "suave", suave: "nada", nada: "fuerte" }[nivel];
      try { localStorage.setItem(CLAVE, nivel); } catch (e) {}
      activo = true; toque("ya");
    }
    pintar();
  }

  // --- el ciclo ---------------------------------------------------------------
  let ult = 0, conFoco = true;
  function paso(t) {
    requestAnimationFrame(paso);
    const dt = Math.min(0.05, (t - ult) / 1000); ult = t;
    // sin foco no se toca el mando: puede estar usándolo otro juego
    const foco = document.hasFocus() && !document.hidden;
    if (foco !== conFoco) { conFoco = foco; if (!foco) callar(); else clave = ""; }
    if (!foco) return;
    const habia = est;
    est = leer();
    if (!est) {                                             // se desconectó o se quedó sin batería
      if (habia && activo) {
        activo = false; releaseAll(); callar(); pintar();
        if (jugando()) { sendKey("esc", true); setTimeout(() => sendKey("esc", false), 60); avisar("se desconectó el mando · partida en pausa"); }
      }
      return;
    }
    const toca = Math.abs(est.x) > 0.3 || Math.abs(est.y) > 0.3 || Object.values(est.b).some(Boolean);
    if (toca && !activo) {
      activo = true;
      if (!avisado && mhwSonEstado().ctx !== "running" && mhwSonEstado().modo !== "nada") { avisado = true; avisar("mando listo · haz un clic para encender el sonido"); }
      pintar();
    }
    if (activo) { teclas(est); moverCursor(est, dt); sentir(t); }
  }
  for (const t of ["keydown", "pointerdown"]) window.addEventListener(t, e => {
    if (e.isTrusted && activo && !(e.target.closest && e.target.closest("#mnd"))) { activo = false; releaseAll(); callar(); if (cursor.el) cursor.el.hidden = true; }
  }, { capture: true, passive: true });
  window.addEventListener("pagehide", callar);
  document.addEventListener("visibilitychange", () => { if (document.hidden) callar(); });

  window.mhwMando = {
    toque, callar, soltar,
    // cambió la pantalla: lo que venías apretando no cuenta hasta soltarlo
    escena(s) {
      const f0 = escena; escena = s;
      const sigue = s === "play" ? (ficha().sigue || "") + (ficha().stick === "x" ? " s-izq s-der" : "") : "";
      comido.clear();
      if (s !== "play" && f0 === "play") fondo.hasta = soga.hasta = mot.hasta = 0;
      if (!est) return;
      const ya = { ...est.b, "s-izq": est.x < -0.3, "s-der": est.x > 0.3, "s-arr": est.y < -0.3, "s-aba": est.y > 0.3, cursor: est.b.r2 || est.b.cruz || est.b.l2 };
      for (const n in ya) if (ya[n] && !sigue.split(" ").includes(n)) comido.add(n);
    },
    motor(rev, derrape, sirena) { if (rev < 0) mot.hasta = 0; else { mot.rev = lim(rev, 0, 1); mot.derrape = derrape; mot.sirena = sirena; mot.hasta = performance.now() + 150; } },
    fondo(f, g) { fondo = { f, g, hasta: performance.now() + 150 }; },
    cuerda(f) { soga = { f: lim(f, 0, 1), hasta: performance.now() + 150 }; },
    // cuánto mueve el stick este cuadro, en píxeles del juego
    deriva() {
      const d = activo && est && jugando() && ficha().deriva;
      if (!d) return [0, 0];
      const k = est.b.l2 || est.b.l1 ? (idJuego() === "neon" ? 0.4 : 1) : 1;
      return [est.x * d[0] * k, est.y * d[1] * k];
    },
    palanca() { return activo && est ? est.x.toFixed(3) + "," + est.y.toFixed(3) + "," + est.r2.toFixed(3) : ""; },
    get activo() { return activo; },
    estado: () => ({ activo, hid: !!hid, bt, pad: !!pad, escena, nivel, bateria, callado, apretadas: Object.values(ap), ...cuenta }),
    abrir, armar, JUEGOS, TACTO,                            // para las pruebas
  };
  document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("mnd").addEventListener("click", e => { boton(); e.currentTarget.blur(); });
    pintar();
    requestAnimationFrame(paso);
    // si ya diste permiso antes, el DualSense se abre solo
    if (navigator.hid) navigator.hid.getDevices().then(l => { const d = l.find(x => x.vendorId === 0x054c && FILTRO.some(f => f.productId === x.productId)); if (d) return abrir(d); }).catch(() => {});
  });
})();
