// el sonido del cabinet: todo sintetizado con WebAudio, sin un solo archivo.
//
// los juegos sólo mandan nombres (pixelkit/sonido.py): mhwSon("golpe", tono) y
// mhwMusica("neon", intensidad). acá viven los timbres y las canciones. corre
// fuera del hilo de python, así que un cuadro lento no hace crujir el audio.
//
// - los efectos salen de FX: una receta corta de osciladores y ruido.
// - la música es un secuenciador de 16 pasos por compás con bajo, melodía,
//   acordes y batería. la intensidad (0 a 3) suma capas y apura el tempo.
// - en el celular el audio nace dormido: el primer toque lo despierta.
(() => {
  const CLAVE = "mhw-arcade:sonido";
  let ctx = null, salida = null, busFx = null, busMus = null, ruido = null, eco = null;
  let modo = localStorage.getItem(CLAVE) || "todo";       // todo | efectos | nada
  const ultimo = {};
  const cuenta = { fx: 0, notas: 0 };                      // para las pruebas

  function armar() {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return false;
    ctx = new AC({ latencyHint: "interactive" });
    salida = ctx.createDynamicsCompressor();
    salida.threshold.value = -14; salida.ratio.value = 5;
    // un poco de aire al final: los golpes encimados pasaban de 1 y crujían
    const tope = ctx.createGain(); tope.gain.value = 0.7;
    salida.connect(tope); tope.connect(ctx.destination);
    busFx = ctx.createGain(); busFx.connect(salida);
    busMus = ctx.createGain(); busMus.connect(salida);
    eco = ctx.createDelay(1); eco.delayTime.value = 0.23;
    const vuelta = ctx.createGain(); vuelta.gain.value = 0.28;
    eco.connect(vuelta); vuelta.connect(eco); eco.connect(busMus);
    const n = ctx.sampleRate;
    ruido = ctx.createBuffer(1, n, n);
    const d = ruido.getChannelData(0);
    for (let i = 0; i < n; i++) d[i] = Math.random() * 2 - 1;
    niveles();
    return true;
  }
  function niveles() {
    if (!ctx) return;
    busFx.gain.value = modo === "nada" ? 0 : 0.75;
    busMus.gain.setTargetAtTime(modo === "todo" ? (mus.baja ? 0.16 : 0.42) : 0, ctx.currentTime, 0.05);
  }
  function despertar() {
    if (!ctx && !armar()) return;
    if (ctx.state !== "running" && !document.hidden) ctx.resume().catch(() => {});
  }
  for (const t of ["pointerup", "touchend", "keydown", "click"])
    window.addEventListener(t, despertar, { capture: true, passive: true });
  document.addEventListener("visibilitychange", () => {
    if (!ctx) return;
    if (document.hidden) ctx.suspend(); else ctx.resume().catch(() => {});
  });

  // --- las dos voces: un oscilador y un soplo de ruido ---------------------
  function osc(bus, t, tipo, f0, f1, dur, vol, ataque = 0.003) {
    const o = ctx.createOscillator(), g = ctx.createGain();
    o.type = tipo;
    o.frequency.setValueAtTime(Math.max(20, f0), t);
    if (f1 !== f0) o.frequency.exponentialRampToValueAtTime(Math.max(20, f1), t + dur);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.linearRampToValueAtTime(vol, t + ataque);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    o.connect(g); g.connect(bus);
    o.start(t); o.stop(t + dur + 0.02);
    return g;
  }
  function soplo(bus, t, filtro, f0, f1, dur, vol, q = 1) {
    const s = ctx.createBufferSource(), b = ctx.createBiquadFilter(), g = ctx.createGain();
    s.buffer = ruido; s.loop = true;
    b.type = filtro; b.Q.value = q;
    b.frequency.setValueAtTime(f0, t);
    b.frequency.exponentialRampToValueAtTime(Math.max(30, f1), t + dur);
    g.gain.setValueAtTime(vol, t);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    s.connect(b); b.connect(g); g.connect(bus);
    s.start(t, Math.random() * 0.5); s.stop(t + dur + 0.02);
  }

  // --- los efectos ----------------------------------------------------------
  // k es el tono: 1 normal; una racha lo sube y el mismo sonido "trepa".
  const arp = (t, k, notas, paso, tipo, vol, dur = 0.12) =>
    notas.forEach((n, i) => osc(busFx, t + i * paso, tipo, n * k, n * k, dur, vol));
  const FX = {
    // interfaz
    mover: (t, k) => osc(busFx, t, "square", 520 * k, 520 * k, 0.04, 0.07),
    elegir: (t, k) => arp(t, k, [523, 784], 0.06, "square", 0.12),
    cuenta: (t, k) => osc(busFx, t, "square", 440 * k, 440 * k, 0.13, 0.16),
    ya: t => { arp(t, 1, [659, 880, 1319], 0.05, "square", 0.16, 0.22); },
    pausa: t => arp(t, 1, [523, 349], 0.07, "triangle", 0.2),
    fin: t => arp(t, 1, [523, 466, 392, 262], 0.13, "triangle", 0.28, 0.3),
    record: t => arp(t, 1, [523, 659, 784, 1047, 784, 1047, 1319], 0.09, "square", 0.16, 0.24),
    // golpes y roturas
    golpe: (t, k) => { osc(busFx, t, "triangle", 260 * k, 90, 0.09, 0.5); soplo(busFx, t, "bandpass", 1800, 700, 0.05, 0.25); },
    pared: (t, k) => osc(busFx, t, "triangle", 420 * k, 300, 0.05, 0.2),
    toc: (t, k) => osc(busFx, t, "square", 700 * k, 500 * k, 0.04, 0.1),
    dano: t => { osc(busFx, t, "sawtooth", 320, 45, 0.4, 0.4); soplo(busFx, t, "lowpass", 2600, 200, 0.35, 0.6); },
    rompe: (t, k) => { soplo(busFx, t, "bandpass", 2400 * k, 500, 0.13, 0.5); osc(busFx, t, "square", 330 * k, 110, 0.08, 0.14); },
    boom: (t, k) => { soplo(busFx, t, "lowpass", 1800 * k, 70, 0.55, 0.9); osc(busFx, t, "sine", 150 * k, 32, 0.45, 0.8); },
    megaboom: t => { FX.boom(t, 0.7); soplo(busFx, t + 0.12, "lowpass", 3000, 60, 1.0, 0.7); osc(busFx, t + 0.1, "sine", 110, 26, 0.9, 0.8); },
    raspa: (t, k) => soplo(busFx, t, "highpass", 3800 * k, 5200, 0.05, 0.16),
    // tiros y movimiento
    tiro: (t, k) => osc(busFx, t, "square", 900 * k, 260 * k, 0.08, 0.09),
    laser: (t, k) => osc(busFx, t, "sawtooth", 1500 * k, 180, 0.28, 0.2),
    smash: t => { soplo(busFx, t, "bandpass", 500, 4200, 0.22, 0.6); osc(busFx, t, "sawtooth", 180, 900, 0.18, 0.28); osc(busFx, t, "sine", 170, 50, 0.22, 0.7); },
    salto: (t, k) => osc(busFx, t, "square", 300 * k, 560 * k, 0.07, 0.11),
    vuelo: (t, k) => soplo(busFx, t, "bandpass", 500 * k, 1900 * k, 0.22, 0.24, 2),
    gancho: (t, k) => { osc(busFx, t, "triangle", 1100 * k, 420 * k, 0.09, 0.26); soplo(busFx, t, "highpass", 4000, 2500, 0.04, 0.2); },
    cae: (t, k) => { osc(busFx, t, "sine", 190 * k, 55, 0.11, 0.6); soplo(busFx, t, "lowpass", 900, 200, 0.07, 0.3); },
    agua: t => { soplo(busFx, t, "bandpass", 900, 260, 0.3, 0.6); osc(busFx, t + 0.05, "sine", 300, 720, 0.12, 0.2); },
    // premios
    moneda: (t, k) => { osc(busFx, t, "square", 988 * k, 988 * k, 0.05, 0.12); osc(busFx, t + 0.05, "square", 1319 * k, 1319 * k, 0.16, 0.12); },
    come: (t, k) => osc(busFx, t, "square", 240 * k, 620 * k, 0.08, 0.2),
    nota: (t, k) => { osc(busFx, t, "triangle", 392 * k, 392 * k, 0.14, 0.3); osc(busFx, t, "square", 784 * k, 784 * k, 0.06, 0.05); },
    roce: (t, k) => { soplo(busFx, t, "bandpass", 2200, 5000, 0.09, 0.18, 3); osc(busFx, t, "sine", 1400 * k, 1900 * k, 0.07, 0.1); },
    poder: (t, k) => arp(t, k, [392, 523, 659, 784], 0.045, "square", 0.13, 0.14),
    linea: (t, k) => { arp(t, k, [523, 659, 784], 0.035, "square", 0.14, 0.2); soplo(busFx, t, "highpass", 1200, 7000, 0.25, 0.22); },
    grande: t => { arp(t, 1, [523, 659, 784, 1047, 1319], 0.05, "sawtooth", 0.11, 0.35); FX.cae(t, 0.8); },
    vida: t => arp(t, 1, [659, 784, 1319, 1047, 1175, 1568], 0.06, "square", 0.12, 0.12),
    fase: t => arp(t, 1, [330, 392, 494, 659], 0.08, "sawtooth", 0.13, 0.25),
    // avisos
    alerta: t => { for (let i = 0; i < 3; i++) osc(busFx, t + i * 0.16, "square", 740, 560, 0.12, 0.16); },
    tren: t => { for (const f of [311, 370, 466]) { osc(busFx, t, "sawtooth", f, f, 0.32, 0.1, 0.02); osc(busFx, t + 0.4, "sawtooth", f, f, 0.5, 0.1, 0.02); } },
    pierde: (t, k) => osc(busFx, t, "triangle", 330 * k, 165 * k, 0.22, 0.25),
    vacio: t => osc(busFx, t, "square", 130, 100, 0.06, 0.12),
    // powder
    chispa: (t, k) => soplo(busFx, t, "bandpass", 2600 * k, 1500, 0.03, 0.14, 2),
    burbuja: (t, k) => osc(busFx, t, "sine", 380 * k, 640 * k, 0.05, 0.07),
    grano: (t, k) => soplo(busFx, t, "highpass", 5200 * k, 3600, 0.03, 0.05),
    silbido: (t, k) => osc(busFx, t, "sine", 500 * k, 1700 * k, 0.55, 0.08, 0.05),
    rayo: t => { soplo(busFx, t, "highpass", 1500, 300, 0.4, 0.7); osc(busFx, t, "sawtooth", 90, 40, 0.35, 0.35); },
  };
  // los que se repiten mucho tienen una espera mínima, en ms
  const ESPERA = { tiro: 70, raspa: 45, roce: 60, chispa: 45, burbuja: 60, grano: 45, toc: 30, pared: 30, rompe: 25, silbido: 90, boom: 60 };

  const VIBRA = { dano: 60, boom: 25, megaboom: [40, 30, 80], smash: 30, grande: 35, cae: 10, golpe: 8, rayo: 30 };

  window.mhwSon = (nombre, tono = 1) => {
    if (window.mhwMando) mhwMando.toque(nombre);        // se siente aunque el sonido esté apagado
    if (VIBRA[nombre] && navigator.vibrate && modo !== "nada") navigator.vibrate(VIBRA[nombre]);
    if (!ctx || ctx.state !== "running" || modo === "nada" || !FX[nombre]) return;
    const ms = performance.now();
    if (ms - (ultimo[nombre] || -1e9) < (ESPERA[nombre] || 16)) return;
    ultimo[nombre] = ms;
    cuenta.fx += 1;
    FX[nombre](ctx.currentTime + 0.001, tono);
  };

  // --- el motor de un auto (y la sirena): un sonido continuo con perilla ----
  let motor = null;
  window.mhwMotor = (rev, derrape, sirena) => {        // rev 0..1; < 0 lo apaga
    if (window.mhwMando) mhwMando.motor(rev, derrape, sirena);
    // apagar vale siempre: al volver de otra app el audio aún está despertando
    if (!ctx || (rev >= 0 && ctx.state !== "running")) return;
    if (rev < 0) {
      if (motor) { motor.g.gain.setTargetAtTime(0, ctx.currentTime, 0.05); motor.gd.gain.setTargetAtTime(0, ctx.currentTime, 0.05); motor.gs.gain.setTargetAtTime(0, ctx.currentTime, 0.05); }
      return;
    }
    if (!motor) {
      const m = motor = {};
      m.o = ctx.createOscillator(); m.o.type = "sawtooth";
      m.o2 = ctx.createOscillator(); m.o2.type = "square";
      m.f = ctx.createBiquadFilter(); m.f.type = "lowpass";
      m.g = ctx.createGain(); m.g.gain.value = 0;
      m.o.connect(m.f); m.o2.connect(m.f); m.f.connect(m.g); m.g.connect(busFx);
      m.r = ctx.createBufferSource(); m.r.buffer = ruido; m.r.loop = true;
      m.fr = ctx.createBiquadFilter(); m.fr.type = "bandpass"; m.fr.frequency.value = 1700; m.fr.Q.value = 6;
      m.gd = ctx.createGain(); m.gd.gain.value = 0;
      m.r.connect(m.fr); m.fr.connect(m.gd); m.gd.connect(busFx);
      m.s = ctx.createOscillator(); m.s.type = "triangle"; m.s.frequency.value = 760;
      m.lfo = ctx.createOscillator(); m.lfo.frequency.value = 0.7;
      m.la = ctx.createGain(); m.la.gain.value = 240;
      m.lfo.connect(m.la); m.la.connect(m.s.frequency);
      m.gs = ctx.createGain(); m.gs.gain.value = 0;
      m.s.connect(m.gs); m.gs.connect(busFx);
      for (const x of [m.o, m.o2, m.r, m.s, m.lfo]) x.start();
    }
    const t = ctx.currentTime, f = 42 + rev * 105;
    motor.o.frequency.setTargetAtTime(f, t, 0.05);
    motor.o2.frequency.setTargetAtTime(f * 0.502, t, 0.05);
    motor.f.frequency.setTargetAtTime(260 + rev * 900, t, 0.05);
    motor.g.gain.setTargetAtTime(0.07 + rev * 0.08, t, 0.06);
    motor.gd.gain.setTargetAtTime(derrape ? 0.5 : 0, t, 0.04);
    motor.gs.gain.setTargetAtTime(0.028 * sirena, t, 0.2);
    motor.lfo.frequency.setTargetAtTime(0.5 + sirena * 0.35, t, 0.2);
  };

  // --- la música ------------------------------------------------------------
  // cada canción: tempo, los acordes (semitonos desde la tónica) y patrones de
  // 16 pasos. la melodía va en grados de la escala: así combina con cualquier
  // acorde. "." es silencio.
  const MENOR = [0, 2, 3, 5, 7, 8, 10], FRIGIA = [0, 1, 3, 5, 7, 8, 10],
        MAYOR = [0, 2, 4, 5, 7, 9, 11], DORICA = [0, 2, 3, 5, 7, 9, 10], PENTA = [0, 3, 5, 7, 10, 12, 15];
  const CANCIONES = {
    menu: { bpm: 96, raiz: 45, esc: MENOR, ac: [0, 5, 3, 4], bajo: "0...0...0...0.0.", mel: ["4...2...0.......", "5...4...2.......", "4...2...6...4...", "7.......4......."], bat: "k...s...k...s...", voz: "triangle", bv: "sawtooth", ch: 1 },
    neon: { bpm: 124, raiz: 42, esc: MENOR, ac: [0, 5, 2, 6], bajo: "0.00.00.0.00.07.", mel: ["7...4.7.8...7.4.", "7...5.4.2.......", "4...2.4.7...8.9.", "8...7...6...4..."], bat: "k.h.s.h.k.hks.h.", voz: "sawtooth", bv: "sawtooth", ch: 1 },
    asteroides: { bpm: 104, raiz: 40, esc: FRIGIA, ac: [0, 0, 1, 0], bajo: "0..0..0.0..0..1.", mel: ["0.......4.......", "5...4...1.......", "7.......5.......", "4.1.0..........."], bat: "k.....h.s...k.h.", voz: "triangle", bv: "square", ch: 1 },
    autos: { bpm: 112, raiz: 43, esc: DORICA, ac: [0, 0, 3, 4], bajo: "0..7..0.0.7.0.2.", mel: ["..4.4..2..0.....", "..4.4..5..4.2...", "7..5..4..2..0...", "................"], bat: "k.h.s.hkk.h.s.hh", voz: "square", bv: "sawtooth", ch: 0 },
    bloques: { bpm: 126, raiz: 45, esc: MENOR, ac: [0, 4, 5, 3], bajo: "0.7.0.7.0.7.0.7.", mel: ["4.2.3.4.7...5.4.", "2.2.4.6.5.4.3...", "5...7.9.8.7.5.4.", "4.5.3...2...0..."], bat: "k.h.s.h.k.h.s.h.", voz: "square", bv: "triangle", ch: 0 },
    cruzar: { bpm: 132, raiz: 48, esc: MAYOR, ac: [0, 3, 4, 0], bajo: "0...7...0...7...", mel: ["0.2.4...4.5.4.2.", "3.5.7...5.4.3...", "4.6.8...7.6.4...", "4.2.0..........."], bat: "k..hs..hk.k.s..h", voz: "square", bv: "triangle", ch: 0 },
    culebra: { bpm: 108, raiz: 41, esc: FRIGIA, ac: [0, 1, 0, 6], bajo: "0..0..0...0.1...", mel: ["0.1.2.1.0...4...", "5.4.2.1.........", "0.1.2.4.5...4...", "2.1.0..........."], bat: "k..hk.s.k..hk.s.", voz: "square", bv: "triangle", ch: 0 },
    esquiva: { bpm: 136, raiz: 40, esc: MENOR, ac: [0, 0, 5, 6], bajo: "0.0.0.0.0.0.0.7.", mel: ["7.....4.....2...", "0.....2.....4...", "9.....7.....5...", "6...4...6......."], bat: "k.hhs.h.k.hhs.hh", voz: "sawtooth", bv: "sawtooth", ch: 1 },
    pong: { bpm: 118, raiz: 45, esc: DORICA, ac: [0, 3, 0, 4], bajo: "0...0.0...0.0...", mel: ["4..4..7.........", "5..5..3.........", "4..4..9...7.....", "6..4..2........."], bat: "k...s.h.k.k.s.h.", voz: "square", bv: "square", ch: 0 },
    powder: { bpm: 72, raiz: 48, esc: PENTA, ac: [0, 0, 2, 2], bajo: "0...............", mel: ["0.......3.......", "..4.........2...", "5.......3.......", "....1..........."], bat: "................", voz: "sine", bv: "sine", ch: 1 },
    gancho: { bpm: 128, raiz: 43, esc: MENOR, ac: [0, 2, 5, 6], bajo: "0..0..0.0..0.07.", mel: ["0.2.4.7.4.2.4...", "2.4.6.9.6.4.....", "4.5.7.9.7.5.7...", "8.7.6.4.6......."], bat: "k..hs..hk.khs..h", voz: "triangle", bv: "sawtooth", ch: 1 },
    rebote: { bpm: 100, raiz: 38, esc: DORICA, ac: [0, 0, 3, 4], bajo: "0..0.7..0..0.5.7", mel: ["....4.5.4.......", "....7...4.2.....", "....5.7.9.......", "8...7...4......."], bat: "k..hs.h.k.hks.h.", voz: "square", bv: "triangle", ch: 0 },
  };
  const mus = { id: null, paso: 0, prox: 0, nivel: 0, baja: false, timer: 0 };
  const hz = m => 440 * Math.pow(2, (m - 69) / 12);
  const grado = (e, g) => e[((g % 7) + 7) % 7] + 12 * Math.floor(g / 7);

  function sonarPaso(c, n, t, dur) {
    const p = n % 16, comp = Math.floor(n / 16), ac = c.ac[comp % c.ac.length], niv = mus.nivel;
    const b = c.bajo[p];
    if (b !== ".") {
      osc(busMus, t, c.bv, hz(c.raiz + grado(c.esc, ac + (b === "7" ? 7 : +b))), hz(c.raiz + grado(c.esc, ac + (b === "7" ? 7 : +b))), dur * 1.7, c.bv === "sawtooth" ? 0.2 : 0.34);
      cuenta.notas += 1;
    }
    // la melodía descansa una vuelta de cada tres, y vuelve
    const m = c.mel[comp % c.mel.length][p], vuelta = Math.floor(comp / c.mel.length);
    if (m !== "." && (vuelta % 3 !== 2 || niv >= 2)) {
      const f = hz(c.raiz + 24 + grado(c.esc, +m));
      const g = osc(busMus, t, c.voz, f, f, dur * 2.4, c.voz === "sine" ? 0.2 : 0.12, 0.008);
      g.connect(eco);
      if (niv >= 3) osc(busMus, t, "square", f * 2, f * 2, dur, 0.035);
    }
    if (c.ch && p === 0) for (const g of [0, 2, 4])
      osc(busMus, t, "triangle", hz(c.raiz + 12 + grado(c.esc, ac + g)), hz(c.raiz + 12 + grado(c.esc, ac + g)), dur * 15, 0.06, 0.15);
    // batería: suma capas con la intensidad
    const d = c.bat[p];
    if (d === "k" || (niv >= 2 && p % 4 === 0 && d !== "s")) osc(busMus, t, "sine", 145, 42, 0.13, 0.62);
    if (d === "s") { soplo(busMus, t, "bandpass", 1900, 900, 0.12, 0.42); osc(busMus, t, "triangle", 210, 130, 0.07, 0.2); }
    if (d === "h" || (niv >= 1 && p % 2 === 0)) soplo(busMus, t, "highpass", 7500, 7500, 0.035, niv >= 2 ? 0.17 : 0.1);
    if (niv >= 3 && p % 2 === 1) soplo(busMus, t, "highpass", 8800, 8800, 0.02, 0.08);
  }
  function latir() {
    const c = CANCIONES[mus.id];
    if (!c || !ctx || ctx.state !== "running" || modo !== "todo") { mus.prox = 0; return; }
    if (mus.prox < ctx.currentTime) mus.prox = ctx.currentTime + 0.05;
    while (mus.prox < ctx.currentTime + 0.18) {
      const dur = 60 / (c.bpm * (1 + 0.06 * mus.nivel)) / 4;
      sonarPaso(c, mus.paso, mus.prox, dur);
      mus.prox += dur; mus.paso += 1;
    }
  }
  window.mhwMusica = (id, nivel = 0, baja = false) => {
    if (id !== mus.id) { mus.id = id || null; mus.paso = 0; mus.prox = 0; }
    mus.nivel = nivel;
    if (baja !== mus.baja) { mus.baja = baja; niveles(); }
    if (!mus.timer) mus.timer = setInterval(latir, 45);
  };

  // --- el botón de la barra: todo -> sólo efectos -> nada -------------------
  const CARA = { todo: "♫", efectos: "♪", nada: "✕" };
  const DICE = { todo: "sonido y música", efectos: "sólo efectos", nada: "sin sonido" };
  function pintar() {
    const b = document.getElementById("snd");
    if (!b) return;
    b.textContent = CARA[modo];
    b.setAttribute("aria-label", DICE[modo]);
    b.title = DICE[modo];
    b.classList.toggle("off", modo === "nada");
  }
  window.mhwSonModo = (m) => {
    modo = m || { todo: "efectos", efectos: "nada", nada: "todo" }[modo];
    try { localStorage.setItem(CLAVE, modo); } catch (e) {}
    if (modo === "nada") window.mhwMotor(-1);
    niveles(); pintar(); despertar();
    return DICE[modo];
  };
  window.mhwSonEstado = () => ({ ctx: ctx ? ctx.state : "sin armar", modo, musica: mus.id, nivel: mus.nivel, baja: mus.baja, ...cuenta });
  document.addEventListener("DOMContentLoaded", pintar);
  pintar();
})();
