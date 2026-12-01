/* CacciaPrezzi · Cosmo — l'interfaccia.
   Le ricerche sono pianeti in orbita intorno al nucleo. Il nucleo racconta tutto in diretta (Server-Sent Events):
   i siti si accendono come satelliti, il podio si costruisce, i record fanno piovere coriandoli. */
'use strict';
(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const meta = (n) => (document.querySelector(`meta[name="${n}"]`) || {}).content || '';
  const TOKEN = meta('cp-token');
  const euro = new Intl.NumberFormat('it-IT', { style: 'currency', currency: 'EUR', useGrouping: 'always' });
  const pct = new Intl.NumberFormat('it-IT', { maximumFractionDigits: 1 });
  const ora = new Intl.DateTimeFormat('it-IT', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
  const giorno = new Intl.DateTimeFormat('it-IT', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
  const soldi = (n) => (n === null || n === undefined ? '—' : euro.format(n));
  const urlSicuro = (u) => { try { const x = new URL(u); return x.protocol === 'https:' || x.protocol === 'http:' ? x.href : null; } catch { return null; } };
  const ridottoSistema = window.matchMedia('(prefers-reduced-motion: reduce)');
  const fermo = () => ridottoSistema.matches || document.documentElement.classList.contains('fermo');
  // ---------------------------------------------------------------- aspetto (tema, palette, stelle, velocità…): arriva dalle impostazioni
  let ASP = { tema: 'notte', palette: 'cosmo', colore: '#4ef0ff', stelle: 'normali', velocita: 'normale', movimento: true, etichette: true, testo: 100 };
  const COL = { ciano: '#4ef0ff', bg: '#05060f', stella: '255 255 255', orbita: 'rgba(140,160,255,0.13)', chiaro: false };
  const VELOCITA = { ferme: 0, lenta: 0.5, normale: 1, veloce: 2 }, STELLE = { poche: 0.4, normali: 1, tante: 1.9 };
  function mescola(a, b, t) { const x = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)); const [r1, g1, b1] = x(a), [r2, g2, b2] = x(b);
    return '#' + [r1 + (r2 - r1) * t, g1 + (g2 - g1) * t, b1 + (b2 - b1) * t].map((v) => Math.round(v).toString(16).padStart(2, '0')).join(''); }
  function applicaAspetto(a) {
    ASP = { ...ASP, ...(a || {}) };
    const r = document.documentElement;
    const chiaroAuto = window.matchMedia('(prefers-color-scheme: light)').matches;
    const tema = ASP.tema === 'auto' ? (chiaroAuto ? 'alba' : 'notte') : ASP.tema;
    r.dataset.tema = tema; r.dataset.palette = ASP.palette; r.dataset.etichette = ASP.etichette ? 'si' : 'no';
    if (ASP.palette === 'libero' && /^#[0-9a-f]{6}$/i.test(ASP.colore)) {
      r.style.setProperty('--ciano', ASP.colore); r.style.setProperty('--viola', mescola(ASP.colore, '#6b4bff', 0.5)); r.style.setProperty('--rosa', mescola(ASP.colore, '#ffffff', 0.45));
    } else { for (const k of ['--ciano', '--viola', '--rosa']) r.style.removeProperty(k); }
    r.style.fontSize = (Number(ASP.testo) || 100) + '%';
    r.classList.toggle('fermo', ASP.movimento === false);
    const cs = getComputedStyle(r);
    COL.ciano = cs.getPropertyValue('--ciano').trim() || '#4ef0ff'; COL.bg = cs.getPropertyValue('--notte').trim() || '#05060f';
    COL.stella = cs.getPropertyValue('--stella').trim() || '255 255 255'; COL.chiaro = tema === 'alba';
    COL.orbita = tema === 'alba' ? 'rgba(60,80,170,0.22)' : 'rgba(140,160,255,0.13)';
    document.querySelector('meta[name="theme-color"]').content = COL.bg;
    if (typeof ridimensiona === 'function' && W) ridimensiona();
  }


  // ---------------------------------------------------------------- DOM senza innerHTML (i testi dei siti non possono eseguire codice)
  function h(tag, attrs, ...figli) {
    const svg = ['svg', 'path', 'line', 'circle', 'defs', 'linearGradient', 'stop', 'text', 'polyline'].includes(tag);
    const el = svg ? document.createElementNS('http://www.w3.org/2000/svg', tag) : document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2), v);
      else if (k === 'vars') for (const [n, x] of Object.entries(v)) el.style.setProperty(n, x);
      else el.setAttribute(k, v === true ? '' : String(v));
    }
    for (const f of figli.flat(Infinity)) if (f !== null && f !== undefined && f !== false) el.append(f instanceof Node ? f : document.createTextNode(String(f)));
    return el;
  }
  const riempi = (el, ...figli) => { el.replaceChildren(); el.append(...figli.flat(Infinity).filter((x) => x !== null && x !== undefined && x !== false)); };

  async function api(url, { metodo = 'GET', corpo } = {}) {
    const r = await fetch(url, { method: metodo, credentials: 'same-origin', headers: { 'X-CP-Token': TOKEN, 'Content-Type': 'application/json' },
      body: corpo === undefined ? undefined : JSON.stringify(corpo) });
    let d = {};
    try { d = await r.json(); } catch { /* vuoto */ }
    if (!r.ok) throw new Error(d.errore || `Errore ${r.status}`);
    return d;
  }
  function avviso(testo, tipo = '', ms = 5000) {
    const a = h('div', { class: 'avviso ' + tipo, role: 'status' }, testo);
    $('#avvisi').append(a);
    setTimeout(() => a.remove(), ms);
  }

  // ---------------------------------------------------------------- stato
  let U = { pianeti: [] };
  let etichette = {};
  let sitiElenco = [];
  let missione = null;          // { id, dati, sat: Map, firma }
  const radio = [];

  // ================================================================ IL CIELO (canvas: stelle, nebulose, orbite, stelle cadenti)
  const cv = $('#cielo'), cx = cv.getContext('2d');
  let W = 0, H = 0, DPR = 1, stelle = [], nebula = null, cadenti = [];
  function centro() {
    if (W >= 760) return { x: W / 2, y: H * 0.47 };
    const sopra = 128 + (parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--st')) || 0), sotto = 112;     // barra in alto + numeri / barra a schede
    return { x: W / 2, y: sopra + (H - sopra - sotto) / 2 };
  }
  function ridimensiona() {
    DPR = Math.min(2, window.devicePixelRatio || 1);
    W = window.innerWidth; H = window.innerHeight;
    cv.width = W * DPR; cv.height = H * DPR; cx.setTransform(DPR, 0, 0, DPR, 0, 0);
    const n = Math.round(W * H / 2600 * (STELLE[ASP.stelle] ?? 1));
    stelle = Array.from({ length: n }, () => ({ x: Math.random() * W, y: Math.random() * H, r: Math.random() ** 3 * 1.8 + 0.25, f: Math.random() * 6.28,
      v: Math.random() * 0.6 + 0.2, z: Math.random(), c: Math.random() < 0.12 ? (Math.random() < 0.5 ? '#9fd8ff' : '#ffd9a8') : '#ffffff' }));
    nebula = document.createElement('canvas'); nebula.width = W; nebula.height = H;
    const n2 = nebula.getContext('2d');
    for (const [x, y, r, c] of [[0.15, 0.2, 0.55, 'rgba(110,60,255,0.20)'], [0.85, 0.15, 0.5, 'rgba(0,200,255,0.13)'], [0.7, 0.9, 0.6, 'rgba(255,60,200,0.12)'],
      [0.3, 0.85, 0.4, 'rgba(60,120,255,0.10)']]) {
      const g = n2.createRadialGradient(x * W, y * H, 0, x * W, y * H, r * Math.max(W, H));
      g.addColorStop(0, c); g.addColorStop(1, 'rgba(0,0,0,0)'); n2.fillStyle = g; n2.fillRect(0, 0, W, H);
    }
    disponiPianeti();
  }
  function orbite() {
    const c = centro(), n = Math.max(1, U.pianeti.length);
    const piccolo = W < 760;
    // sul telefono le orbite si allungano in verticale: lo schermo è alto e stretto
    const rmin = piccolo ? 78 : 145;
    const rmax = Math.max(rmin + 10, Math.min(W / 2 - (piccolo ? 46 : 90), piccolo ? 9999 : (H * 0.34) / 0.48));
    let schiaccia = 0.48;
    if (piccolo) {      // sul telefono lo schermo è alto e stretto: le orbite si allungano in verticale ma restano tra la barra in alto e la barra a schede
      const sopra = c.y - (128 + (parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--st')) || 0) + 30), sotto = (H - 112 - 50) - c.y;
      schiaccia = Math.min(1.9, Math.max(0.6, Math.min(sopra, sotto) / rmax));
    }
    return U.pianeti.map((p, i) => ({ rx: n === 1 ? (rmin + rmax) / 2 : rmin + (rmax - rmin) * i / (n - 1), schiaccia, c }));
  }
  let t0 = performance.now(), tempo = 0;
  function cornice(t) {
    const dt = t - t0; t0 = t;
    if (!fermo()) tempo += dt;
    cx.clearRect(0, 0, W, H);
    cx.fillStyle = COL.bg; cx.fillRect(0, 0, W, H);
    if (nebula) cx.drawImage(nebula, 0, 0);
    for (const s of stelle) {
      const tw = fermo() ? 0.8 : 0.55 + 0.45 * Math.sin(s.f + tempo * 0.0016 * s.v);
      const x = (s.x + tempo * 0.004 * s.z) % W;
      cx.globalAlpha = tw * (COL.chiaro ? 0.55 : 1); cx.fillStyle = s.c === '#ffffff' ? `rgb(${COL.stella})` : (COL.chiaro ? '#3a4ea8' : s.c); cx.beginPath(); cx.arc(x, s.y, s.r, 0, 6.283); cx.fill();
    }
    cx.globalAlpha = 1;
    // alone del sole (sul canvas: un'ombra CSS così grande verrebbe tagliata a rettangolo)
    const cc = centro(), rs = W < 760 ? 48 : 75, battito = fermo() ? 1 : 1 + 0.06 * Math.sin(tempo * 0.0013);
    const alone = cx.createRadialGradient(cc.x, cc.y, rs * 0.8, cc.x, cc.y, rs * 4.2 * battito);
    alone.addColorStop(0, 'rgba(255,170,60,0.55)'); alone.addColorStop(0.35, 'rgba(255,110,30,0.18)'); alone.addColorStop(1, 'rgba(255,80,0,0)');
    cx.fillStyle = alone; cx.beginPath(); cx.arc(cc.x, cc.y, rs * 4.2 * battito, 0, 6.283); cx.fill();
    // orbite
    const orb = orbite();
    orb.forEach((o, i) => {
      const p = U.pianeti[i];
      cx.strokeStyle = p && p.in_corso ? COL.ciano : COL.orbita; cx.globalAlpha = p && p.in_corso ? 0.65 : 1;
      cx.lineWidth = p && p.in_corso ? 1.6 : 1; cx.setLineDash(p && p.stato !== 'attiva' ? [3, 6] : []);
      cx.beginPath(); cx.ellipse(o.c.x, o.c.y, o.rx, o.rx * o.schiaccia, 0, 0, 6.283); cx.stroke(); cx.globalAlpha = 1;
    });
    cx.setLineDash([]);
    // stelle cadenti
    if (!fermo() && Math.random() < 0.004) cadenti.push({ x: Math.random() * W, y: Math.random() * H * 0.5, vx: 6 + Math.random() * 5, vy: 2 + Math.random() * 2, vita: 1 });
    cadenti = cadenti.filter((c) => c.vita > 0);
    for (const c of cadenti) {
      const g = cx.createLinearGradient(c.x, c.y, c.x - c.vx * 14, c.y - c.vy * 14);
      g.addColorStop(0, `rgba(255,255,255,${c.vita})`); g.addColorStop(1, 'rgba(255,255,255,0)');
      cx.strokeStyle = g; cx.lineWidth = 1.6; cx.beginPath(); cx.moveTo(c.x, c.y); cx.lineTo(c.x - c.vx * 14, c.y - c.vy * 14); cx.stroke();
      c.x += c.vx; c.y += c.vy; c.vita -= 0.02;
    }
    disponiPianeti(orb);
    requestAnimationFrame(cornice);
  }

  // ================================================================ PIANETI (bottoni veri: si cliccano, si raggiungono con Tab)
  function tinta(testo) { let x = 0; for (const ch of testo) x = (x * 31 + ch.charCodeAt(0)) >>> 0; return x % 360; }
  function disponiPianeti(orb = orbite()) {
    const box = $('#pianeti');
    if (!box) return;
    U.pianeti.forEach((p, i) => {
      const el = box.querySelector(`[data-id="${p.id}"]`);
      if (!el) return;
      const o = orb[i];
      const vel = 0.00009 * (VELOCITA[ASP.velocita] ?? 1) / Math.sqrt(1 + i * 0.7);
      const a = (p.id * 2.39996) + tempo * vel;
      const x = o.c.x + Math.cos(a) * o.rx, y = o.c.y + Math.sin(a) * o.rx * o.schiaccia;
      const prof = (Math.sin(a) + 1) / 2;               // 0 = dietro il sole, 1 = davanti
      const d = el.offsetWidth || 40;
      el.style.transform = `translate3d(${x - d / 2}px, ${y - d / 2}px, 0) scale(${0.72 + prof * 0.38})`;
      el.style.zIndex = prof > 0.5 ? 6 : 2;
      el.style.opacity = p.stato === 'attiva' ? 0.55 + prof * 0.45 : '';
    });
  }
  function disegnaPianeti() {
    const box = $('#pianeti');
    const visti = new Set();
    for (const p of U.pianeti) {
      visti.add(String(p.id));
      let el = box.querySelector(`[data-id="${p.id}"]`);
      const t = tinta(p.query);
      const dim = Math.max(W < 760 ? 46 : 30, 30 + Math.min(34, (p.partecipanti || 0) * 2.4));       // sul telefono almeno 46 punti: si tocca con il dito
      const migliore = p.podio[0];
      const etichetta = h('span', { class: 'etichetta' }, h('b', {}, p.query), h('span', { class: p.sotto ? 'sotto' : '' }, migliore ? soldi(migliore.totale) : (p.in_corso ? 'in volo…' : '—')));
      if (!el) {
        el = h('button', { class: 'pianeta', 'data-id': p.id, onclick: () => apriMissione(p.id) }, h('span', { class: 'globo' }), etichetta);
        box.append(el);
      } else riempi(el, h('span', { class: 'globo' }), etichetta);
      el.setAttribute('aria-label', `${p.query}: ${migliore ? 'miglior prezzo ' + soldi(migliore.totale) + ' su ' + migliore.negozio : 'ancora nessun prezzo'}`);
      el.className = 'pianeta' + (p.sotto ? ' anello' : '') + (p.in_corso ? ' lavora' : '') + (p.stato !== 'attiva' ? ' spento' : '');
      el.style.setProperty('--d', dim + 'px');
      el.style.setProperty('--c1', `hsl(${t} 95% 62%)`);
      el.style.setProperty('--c2', `hsl(${(t + 50) % 360} 75% 28%)`);
    }
    for (const el of [...box.children]) if (!visti.has(el.dataset.id)) el.remove();
    $('#vuoto').hidden = U.pianeti.length > 0;
  }
  function disegnaHUD() {
    const attive = U.pianeti.filter((p) => p.stato === 'attiva');
    const conPrezzo = U.pianeti.filter((p) => p.podio.length);
    const risparmi = conPrezzo.map((p) => p.risparmio_pct).filter((x) => x !== null);
    const sotto = U.pianeti.filter((p) => p.sotto).length;
    const numero = (v, t) => h('div', { class: 'hud-numero' }, h('b', {}, v), h('small', {}, t));
    riempi($('#hud-numeri'), numero(attive.length, 'in orbita'), numero(conPrezzo.reduce((s, p) => s + (p.partecipanti || 0), 0), 'negozi in gara'),
      numero(risparmi.length ? `−${pct.format(risparmi.reduce((a, b) => a + b, 0) / risparmi.length)}%` : '—', 'risparmio medio'),
      numero(sotto, 'sotto il massimo'));
    const lavora = U.in_corso !== null && U.in_corso !== undefined;
    $('#sole').classList.toggle('lavora', lavora);
    $('#sole-stato').textContent = lavora ? 'in volo' : 'in ascolto';
    $('#versione').textContent = U.versione || '';
  }
  let caricaTimer = null, inAttesa = [];
  function carica(subito = false) {
    clearTimeout(caricaTimer);
    return new Promise((ok) => {
      inAttesa.push(ok);
      caricaTimer = setTimeout(async () => {
        try {
          U = await api('/api/universo');
          applicaAspetto(U.impostazioni.valori.aspetto);
          disegnaPianeti(); disegnaHUD();
        } catch (e) { if (/codice/i.test(e.message)) location.reload(); }
        const r = inAttesa; inAttesa = []; r.forEach((f) => f());
      }, subito ? 0 : 250);
    });
  }

  // ================================================================ MISSIONE (dettaglio di un pianeta)
  function contaSu(el, fine) {
    if (fermo()) { el.textContent = soldi(fine); return; }
    const t0 = performance.now(), dur = 1000;
    const passo = (t) => { const k = Math.min(1, (t - t0) / dur); el.textContent = soldi(fine * (1 - Math.pow(1 - k, 3))); if (k < 1 && el.isConnected) requestAnimationFrame(passo); };
    requestAnimationFrame(passo);
  }
  const MEDAGLIE = { 1: ['oro', '1°'], 2: ['argento', '2°'], 3: ['bronzo', '3°'] };
  function mov(v) {
    if (v.mov === null || v.mov === undefined) return null;
    if (v.mov === 'nuovo') return h('span', { class: 'mov nuovo' }, 'NUOVO');
    if (v.mov > 0) return h('span', { class: 'mov su', title: `Salito di ${v.mov}` }, `▲ ${v.mov}`);
    if (v.mov < 0) return h('span', { class: 'mov giu', title: `Sceso di ${-v.mov}` }, `▼ ${-v.mov}`);
    return h('span', { class: 'mov' }, '＝');
  }
  const link = (v, figli, classe = '') => { const u = urlSicuro(v.url); return u ? h('a', { href: u, target: '_blank', rel: 'noopener noreferrer', class: classe, title: v.titolo }, figli) : h('span', { class: classe }, figli); };
  function colonna(v, i) {
    if (!v) return h('div', { class: 'colonna vuota' });
    const [m, o] = MEDAGLIE[v.pos];
    const pz = h('span', { class: 'pz', 'data-conta': v.totale }, soldi(v.totale));
    return h('div', { class: `colonna p${v.pos}`, vars: { '--i': i } },
      h('div', { class: 'testa' }, v.pos === 1 ? h('span', { class: 'corona', 'aria-hidden': 'true' }, '👑') : null, h('span', { class: `medaglia ${m}` }, o),
        link(v, [h('span', { class: 'negozio' }, v.negozio), pz]), mov(v), v.frase ? h('span', { class: 'frase', title: v.frase }, '✓ descrizione') : null),
      h('div', { class: 'gradino' }, v.pos));
  }
  function grafico(serie, massimo) {
    if (!serie || serie.length < 2) return h('p', { class: 'chip' }, 'L’andamento compare dal secondo controllo.');
    const L = 600, A = 150, m = 18;
    const valori = serie.map((s) => s.minimo).concat(massimo ? [massimo] : []);
    const lo = Math.min(...valori) * 0.98, hi = Math.max(...valori) * 1.02;
    const X = (i) => m + i * (L - 2 * m) / (serie.length - 1), Y = (v) => A - m - (v - lo) / (hi - lo || 1) * (A - 2 * m);
    const punti = serie.map((s, i) => `${X(i).toFixed(1)},${Y(s.minimo).toFixed(1)}`).join(' ');
    return h('div', { class: 'grafico' }, h('svg', { viewBox: `0 0 ${L} ${A}`, role: 'img', 'aria-label': `Prezzo migliore da ${soldi(serie[0].minimo)} a ${soldi(serie[serie.length - 1].minimo)}` },
      h('defs', {}, h('linearGradient', { id: 'grad-linea', x1: 0, x2: 1 }, h('stop', { offset: 0, 'stop-color': '#9b6bff' }), h('stop', { offset: 1, 'stop-color': '#4ef0ff' })),
        h('linearGradient', { id: 'grad-area', x1: 0, x2: 0, y1: 0, y2: 1 }, h('stop', { offset: 0, 'stop-color': '#4ef0ff', 'stop-opacity': 0.28 }), h('stop', { offset: 1, 'stop-color': '#4ef0ff', 'stop-opacity': 0 }))),
      h('path', { class: 'area', d: `M${X(0)},${A - m} L${punti.split(' ').join(' L')} L${X(serie.length - 1)},${A - m} Z` }),
      massimo ? h('line', { class: 'soglia', x1: m, x2: L - m, y1: Y(massimo), y2: Y(massimo) }) : null,
      h('polyline', { class: 'linea', points: punti }),
      serie.map((s, i) => h('circle', { class: 'punto', cx: X(i), cy: Y(s.minimo), r: i === serie.length - 1 ? 5 : 2.5 })),
      h('text', { x: m, y: 12 }, soldi(hi)), h('text', { x: m, y: A - 4 }, soldi(lo))));
  }
  function satelliti(lista) {
    const migliore = Math.min(...lista.filter((s) => s.migliore !== null && s.migliore !== undefined).map((s) => s.migliore));
    return h('div', { class: 'satelliti', id: 'satelliti' }, lista.map((s) => {
      const stato = { ok: 'ok', vuoto: 'neutro', blocco: 'blocco', errore: 'errore', pausa: 'pausa', corso: 'corso', attesa: 'attesa', da_confermare: 'corso' }[s.esito] || 'neutro';
      const testo = { ok: s.migliore !== null && s.migliore !== undefined ? '' : 'nessun annuncio esatto', vuoto: 'nessun annuncio esatto', blocco: 'verifica anti-robot: in pausa', errore: 'non raggiungibile',
        pausa: 'in pausa', corso: 'in contatto…', attesa: 'in coda', da_confermare: 'leggo le descrizioni' }[s.esito] || s.esito;
      return h('div', { class: `sat ${stato}${s.migliore !== null && s.migliore === migliore ? ' vincente' : ''}`, 'data-sito': s.sito, title: s.nota || '' },
        h('b', {}, s.etichetta || etichette[s.sito] || s.sito), h('span', {}, s.migliore !== null && s.migliore !== undefined ? soldi(s.migliore) : '·'), h('small', {}, testo));
    }));
  }
  function disegnaMissione(d) {
    const c = d.classifica, p = U.pianeti.find((x) => x.id === d.id) || {};
    const anima = !missione || missione.firma !== c.firma;
    const v1 = c.voci[0];
    const sez = $('#missione');
    const fb = 'https://www.facebook.com/marketplace/search/?query=' + encodeURIComponent(d.query);
    let conferma = false;
    riempi(sez,
      h('div', { class: 'mis-testa' },
        h('div', {}, h('h2', { id: 'mis-titolo' }, d.query),
          h('div', { class: 'chips' }, h('span', { class: 'chip ' + (d.stato === 'attiva' ? 'ok' : '') }, d.stato === 'attiva' ? 'in orbita' : d.stato === 'ferma' ? 'ferma' : 'conclusa'),
            h('span', { class: 'chip' }, `ogni ${d.ogni_ore} h`), h('span', { class: 'chip' }, `fino al ${giorno.format(new Date(d.scadenza))}`),
            d.prezzo_max ? h('span', { class: 'chip oro' }, `avviso sotto ${soldi(d.prezzo_max)}`) : null,
            d.filtri.condizione && d.filtri.condizione !== 'tutte' ? h('span', { class: 'chip' }, d.filtri.condizione) : null,
            d.filtri.area && d.filtri.area !== 'mondo' ? h('span', { class: 'chip' }, d.filtri.area === 'it' ? 'solo Italia' : 'solo UE') : null)),
        h('button', { class: 'btn tondo', 'aria-label': 'Chiudi', onclick: chiudiMissione }, '✕')),
      h('div', { class: 'azioni' },
        h('button', { class: 'btn lancio piccolo', onclick: async () => { await api(`/api/ricerca/${d.id}/controlla`, { metodo: 'POST', corpo: {} }); avviso('Controllo in partenza: guarda i satelliti accendersi.'); } }, '⟳ Controlla ora'),
        d.stato === 'attiva' ? h('button', { class: 'btn piccolo', onclick: async () => { await api(`/api/ricerca/${d.id}/ferma`, { metodo: 'POST', corpo: {} }); apriMissione(d.id); } }, '⏸ Ferma')
          : h('button', { class: 'btn piccolo', onclick: async () => { await api(`/api/ricerca/${d.id}/riprendi`, { metodo: 'POST', corpo: {} }); apriMissione(d.id); } }, '▶ Riprendi'),
        h('a', { class: 'btn piccolo', href: fb, target: '_blank', rel: 'noopener noreferrer', title: 'Si apre nel tuo browser, con il tuo account' }, 'Facebook Marketplace ↗'),
        h('button', { class: 'btn piccolo pericolo', onclick: async (e) => {
          if (!conferma) { conferma = true; e.currentTarget.textContent = 'Sicuro? Clicca ancora'; setTimeout(() => { conferma = false; if (e.target.isConnected) e.target.textContent = '✕ Elimina'; }, 4000); return; }
          await api(`/api/ricerca/${d.id}/elimina`, { metodo: 'POST', corpo: {} }); chiudiMissione(); carica(true); avviso('Pianeta eliminato.');
        } }, '✕ Elimina')),
      v1 ? h('div', { class: 'prezzone' }, h('span', { class: 'cifra', 'data-conta': v1.totale }, soldi(v1.totale)),
        h('span', { class: 'dove' }, 'su ', link(v1, v1.negozio), v1.spedizione ? ` · spedizione ${soldi(v1.spedizione)} inclusa` : ''),
        h('div', { class: 'chips' }, c.risparmio_pct > 0 ? h('span', { class: 'chip ciano' }, `−${pct.format(c.risparmio_pct)}% sul prezzo tipico (${soldi(c.mediana)})`) : null,
          c.nuovo_record ? h('span', { class: 'chip oro' }, '🏆 nuovo record') : null, h('span', { class: 'chip' }, `record ${soldi(c.record)}`),
          c.variazione_pct !== null ? h('span', { class: 'chip ' + (c.variazione_pct < 0 ? 'ok' : 'ko') }, `${c.variazione_pct > 0 ? '+' : ''}${pct.format(c.variazione_pct)}% dal primo controllo`) : null))
        : h('p', { class: 'chip' }, p.in_corso ? 'Il nucleo sta interrogando i siti: i prezzi arrivano qui sotto, in diretta.' : 'Ancora nessun prezzo valido.'),
      c.voci.length ? h('div', { class: 'blocco' + (anima ? ' anima' : '') }, h('h3', {}, `🏁 La gara · ${c.partecipanti} negozi · controllo n. ${c.controlli}`),
        h('div', { class: 'podio' }, colonna(c.voci[1], 1), colonna(c.voci[0], 0), colonna(c.voci[2], 2)),
        c.voci.length > 3 ? h('ol', { class: 'rotte' }, c.voci.slice(3).map((v, k) => h('li', { class: 'rotta-gara', vars: { '--i': k, '--q': v.quota } },
          h('span', { class: 'pos' }, v.pos),
          h('div', {}, h('div', { class: 'riga' }, link(v, v.negozio), mov(v), v.frase ? h('span', { class: 'frase', title: v.frase }, '✓ descrizione') : null, h('span', { class: 'dist' }, `+${soldi(v.distacco)}`)),
            h('div', { class: 'pista', 'aria-hidden': 'true' }, h('i', { class: 'scia' }), h('span', { class: 'razzo' }, '🚀'), h('i', { class: 'traguardo' }))),
          link(v, soldi(v.totale), 'prezzo')))) : null) : null,
      h('div', { class: 'blocco' }, h('h3', {}, '🛰 Satelliti · i siti di questo pianeta'), satelliti(d.esiti.map((e) => ({ ...e, esito: e.esito === 'ok' && (e.migliore === null || e.migliore === undefined) ? 'vuoto' : e.esito }))),
        d.esiti.length ? null : h('p', { class: 'chip' }, 'Al primo controllo i siti si accendono qui uno per uno.')),
      h('div', { class: 'blocco' }, h('h3', {}, '📈 Andamento del prezzo migliore'), grafico(c.serie, d.prezzo_max)),
      d.scartate.length ? h('details', { class: 'blocco scartate' }, h('summary', {}, `Scartati perché non sono il prodotto cercato (${d.scartate.length})`),
        h('ul', {}, d.scartate.map((s) => h('li', {}, h('b', {}, s.negozio), ' · ', link(s, s.titolo), ' · ', soldi(s.totale), h('small', {}, s.motivo))))) : null);
    if (window.CP && window.CP.arricchisciMissione) window.CP.arricchisciMissione(d, sez);
    for (const el of sez.querySelectorAll('[data-conta]')) if (anima) contaSu(el, Number(el.dataset.conta));
    if (anima && c.nuovo_record && missione && missione.firma) coriandoli();
    missione = { id: d.id, dati: d, firma: c.firma };
  }
  async function apriMissione(id) {
    try {
      const d = await api(`/api/ricerca/${id}`);
      if (!missione || missione.id !== id) missione = null;
      $('#missione').hidden = false;
      disegnaMissione(d);
      if (location.hash !== `#/pianeta/${id}`) history.replaceState(null, '', `#/pianeta/${id}`);
      $('#missione').focus({ preventScroll: true });
    } catch (e) { avviso(e.message, 'ko'); }
  }
  function chiudiMissione() {
    $('#missione').hidden = true; missione = null;
    if (location.hash.startsWith('#/pianeta/')) history.replaceState(null, '', '#/');
  }

  // ================================================================ IL FLUSSO IN DIRETTA (SSE)
  function radioRiga(testo, tipo = '') {
    const li = h('li', { class: tipo }, h('time', {}, ora.format(new Date())), testo);
    const ol = $('#radio');
    ol.prepend(li);
    while (ol.children.length > 60) ol.lastChild.remove();
  }
  function aggiornaSat(sito, esito, migliore, nota) {
    if (!missione) return;
    const box = $('#satelliti');
    if (!box) return;
    const lista = [...box.children].map((el) => ({ sito: el.dataset.sito, etichetta: el.querySelector('b').textContent,
      esito: el.dataset.esito || (el.classList.contains('ok') ? 'ok' : 'attesa'), migliore: el.dataset.migliore ? Number(el.dataset.migliore) : null }));
    const s = lista.find((x) => x.sito === sito);
    if (s) { s.esito = esito; s.migliore = migliore ?? null; s.nota = nota; }
    const nuovo = satelliti(lista);
    [...nuovo.children].forEach((el, i) => { el.dataset.esito = lista[i].esito; if (lista[i].migliore !== null) el.dataset.migliore = lista[i].migliore; });
    box.replaceWith(nuovo);
  }
  function gestisci(e) {
    const d = e.dati || {}, nome = etichette[d.sito] || d.sito, p = U.pianeti.find((x) => x.id === e.ricerca_id), q = p ? p.query : d.query || '';
    const aperta = missione && missione.id === e.ricerca_id;
    switch (e.tipo) {
      case 'giro_inizio':
        radioRiga(h('span', {}, '▶ Decollo: ', h('b', {}, d.query), ` su ${d.siti.length} siti`), 'att'); carica(true);
        if (aperta) { const box = $('#satelliti'); if (box) box.replaceWith(satelliti(d.siti.map((s) => ({ sito: s.nome, etichetta: s.etichetta, esito: 'attesa', migliore: null })))); }
        break;
      case 'sito_parte': if (aperta) aggiornaSat(d.sito, 'corso'); break;
      case 'sito_fine':
        if (d.stato === 'ok') radioRiga(h('span', {}, `${nome} → `, h('b', {}, soldi(d.migliore))), 'ok');
        else if (d.stato === 'blocco') radioRiga(h('span', {}, `${nome}: `, h('b', {}, 'verifica anti-robot'), ', lo riprovo più tardi'), 'ko');
        else if (d.stato === 'da_confermare') radioRiga(h('span', {}, `${nome}: `, h('b', {}, 'leggo le descrizioni')), 'att');
        else if (d.stato === 'errore') radioRiga(h('span', {}, `${nome}: `, h('b', {}, 'non raggiungibile')), 'ko');
        if (aperta) aggiornaSat(d.sito, d.stato === 'ok' ? 'ok' : d.stato, d.migliore, d.nota);
        break;
      case 'sostituti': radioRiga(h('span', {}, '🔁 Orchestratore: ', h('b', {}, d.mancanti.join(', ')), ' in pausa → cerco anche su ', h('b', {}, d.sostituti.join(', '))), 'att'); break;
      case 'giro_inizio_sostituti':
        if (aperta) { const box = $('#satelliti'); if (box) { const nuovi = satelliti(d.siti.map((s) => ({ sito: s.nome, etichetta: s.etichetta + ' (sostituto)', esito: 'attesa', migliore: null }))); box.append(...nuovi.children); } }
        break;
      case 'verifica': if (d.ok) radioRiga(h('span', {}, `✓ ${etichette[d.sito] || d.sito}: prezzo riletto sul sito del negozio`), 'ok'); break;
      case 'migrazione': radioRiga(h('span', {}, '⇪ Importate dalla versione 1.x: ', h('b', {}, `${d.ricerche} ricerche`)), 'ok'); carica(true); break;
      case 'pulizia': radioRiga(h('span', {}, `🗄 Pulizia automatica: ${d.ricerche} ricerche vecchie eliminate`), 'att'); carica(true); break;
      case 'modificata': carica(); break;
      case 'descrizioni': radioRiga(h('span', {}, '🔎 Secondo passaggio: leggo ', h('b', {}, d.totale), ' descrizioni'), 'att'); break;
      case 'descrizione': if (d.ok) radioRiga(h('span', {}, `✓ ${nome}: `, h('b', {}, soldi(d.totale)), ' confermato dalla descrizione'), 'ok'); break;
      case 'giro_fine':
        radioRiga(h('span', {}, '🏁 Arrivo ', q, ': ', h('b', {}, d.migliore !== null ? soldi(d.migliore) : 'nessun prezzo valido'), d.record ? ' · NUOVO RECORD' : ''), d.record ? 'oro' : 'ok');
        carica(true); if (aperta) apriMissione(e.ricerca_id);
        if (d.record) coriandoli();
        break;
      case 'allarme':
        avviso(h('div', {}, h('b', {}, `🚨 ${d.query}: ${soldi(d.migliore)}`), h('div', {}, `${d.motivo} · su `, link(d, d.negozio))), 'oro', 12000);
        coriandoli(); break;
      case 'errore': radioRiga(h('span', {}, '⚠ ', h('b', {}, d.messaggio)), 'ko'); break;
      case 'nuova': case 'elimina': case 'ferma': case 'riprendi': case 'conclusa': case 'riposo': carica(); break;
      default: break;
    }
  }
  function ascolta() {
    let dopo = U.ultimo_evento || 0;
    const fonte = new EventSource(`/api/flusso?dopo=${dopo}`);
    fonte.addEventListener('cp', (m) => { const e = JSON.parse(m.data); dopo = e.id; gestisci(e); for (const f of window.CP.eventiExtra) { try { f(e); } catch { /* una schermata che sbaglia non ferma le altre */ } } });
    fonte.onopen = () => $('#led').classList.add('vivo');
    fonte.onerror = () => { $('#led').classList.remove('vivo'); };
  }

  // ================================================================ effetti
  function coriandoli() {
    if (fermo()) return;
    const box = h('div', { class: 'coriandoli', 'aria-hidden': 'true' }, Array.from({ length: 70 }, (_, k) => h('i', { vars: { '--x': `${Math.random() * 100}%`, '--h': Math.round(Math.random() * 360),
      '--r': `${Math.round(Math.random() * 360)}deg`, '--d': `${(k % 14) * 0.08}s` } })));
    document.body.append(box); setTimeout(() => box.remove(), 4200);
  }
  function razzo(da) {
    if (fermo()) return;
    const r = da.getBoundingClientRect(), c = centro();
    const el = h('div', { class: 'lancio-razzo', 'aria-hidden': 'true' }, '🚀');
    document.body.append(el);
    el.animate([{ transform: `translate(${r.left + r.width / 2}px, ${r.top}px) rotate(-45deg) scale(1)`, opacity: 1 },
      { transform: `translate(${c.x}px, ${c.y - 120}px) rotate(-45deg) scale(1.4)`, opacity: 1, offset: 0.7 },
      { transform: `translate(${c.x + 60}px, ${c.y - 180}px) rotate(-45deg) scale(.2)`, opacity: 0 }], { duration: 1400, easing: 'cubic-bezier(.3,.1,.3,1)' }).onfinish = () => el.remove();
  }

  // ================================================================ finestre
  function finestra(titolo, ...corpo) {
    const dlg = $('#finestra');
    riempi($('#finestra-corpo'), h('div', { class: 'fin-testa' }, h('h2', { id: 'fin-titolo' }, titolo), h('button', { class: 'btn tondo', 'aria-label': 'Chiudi', onclick: () => dlg.close() }, '✕')),
      h('div', { class: 'fin-corpo' }, corpo));
    if (!dlg.open) dlg.showModal();
  }
  // ================================================================ console di lancio
  let sceltaSiti = null;               // null = tutti i siti (tranne gli sperimentali)
  function riassuntoSiti() {
    const el = $('#f-siti-riassunto');
    const tot = sitiElenco.filter((s) => !s.sperimentale).length;
    el.textContent = sceltaSiti === null ? `Tutti i siti (${tot})` : `${sceltaSiti.length} siti scelti su ${sitiElenco.length}`;
  }
  function riempiConsole() {
    const r = (U.impostazioni && U.impostazioni.valori && U.impostazioni.valori.ricerca) || {};
    if (r.esatta === undefined) return;
    $('#f-cond').value = r.condizione || 'tutte'; $('#f-area').value = r.area || 'mondo'; $('#f-extra').value = r.extra_ue || 'con_stima';
    $('#f-giorni').value = String(r.giorni || 7); $('#f-ogni').value = String(r.ogni_ore || 6);
    $('#f-esatta').checked = r.esatta !== false; $('#f-descr').checked = r.descrizione !== false; $('#f-disp').checked = !!r.solo_disponibili;
    $('#f-fid').value = r.fiducia_min || '';
  }
  function preparaConsole() {
    riempiConsole(); riassuntoSiti();
    $('#apri-rotta').addEventListener('click', (e) => { const r = $('#rotta'); r.hidden = !r.hidden; e.currentTarget.setAttribute('aria-expanded', String(!r.hidden)); });
    $('#f-siti-apri').addEventListener('click', async () => { const s = await window.CP.scegliSiti(sceltaSiti); if (s !== undefined) { sceltaSiti = s; riassuntoSiti(); } });
    $('#console').addEventListener('submit', async (e) => {
      e.preventDefault();
      const btn = $('#lancia');
      const corpo = { prodotto: $('#prodotto').value.trim(), giorni: Number($('#f-giorni').value), ogni_ore: Number($('#f-ogni').value),
        prezzo_min: $('#f-min').value.trim() || null, prezzo_max: $('#f-max').value.trim() || null,
        filtri: { condizione: $('#f-cond').value, area: $('#f-area').value, extra_ue: $('#f-extra').value, esatta: $('#f-esatta').checked, descrizione: $('#f-descr').checked,
          solo_disponibili: $('#f-disp').checked, escludi: $('#f-escludi').value, includi: $('#f-includi').value,
          spedizione_max: $('#f-sped').value.trim() || null, fiducia_min: $('#f-fid').value.trim() || 0 } };
      let fonti = sceltaSiti || sitiElenco.filter((s) => !s.sperimentale).map((s) => s.nome);
      if ($('#f-facebook').checked && !fonti.includes('facebook_marketplace')) fonti = fonti.concat(['facebook_marketplace']);
      if (sitiElenco.length) corpo.fonti = fonti;
      btn.disabled = true;
      try {
        const r = await api('/api/ricerche', { metodo: 'POST', corpo });
        razzo(btn);
        $('#prodotto').value = '';
        avviso('🚀 In orbita! Il nucleo parte subito: i satelliti si accendono in diretta.');
        await new Promise((ok) => setTimeout(ok, 700));
        carica(true);
        apriMissione(r.id);
      } catch (err) { avviso(err.message, 'ko'); } finally { btn.disabled = false; }
    });
  }

  // ================================================================ avvio
  async function avvio() {
    ridimensiona();
    window.addEventListener('resize', ridimensiona);
    requestAnimationFrame(cornice);
    if (meta('cp-accesso')) {
      $('#accesso').hidden = false;
      $('#form-accesso').addEventListener('submit', async (e) => {
        e.preventDefault();
        try { await api('/api/accedi', { metodo: 'POST', corpo: { codice: $('#codice').value } }); location.reload(); }
        catch (err) { $('#acc-errore').textContent = err.message; }
      });
      return;
    }
    $('#cabina').hidden = false; $('#cromo').hidden = false;
    preparaConsole();
    $('#sole').addEventListener('click', () => {
      const prossimi = U.pianeti.filter((p) => p.stato === 'attiva' && p.prossimo).sort((a, b) => a.prossimo.localeCompare(b.prossimo));
      finestra('☀ Il nucleo', h('p', {}, U.in_corso ? 'Sta controllando adesso: segui la radio di bordo.' : 'In ascolto. Controlla da solo ogni ricerca alla sua ora, giorno e notte, finché resta acceso.'),
        prossimi.length ? h('ul', { class: 'elenco-pianeti' }, prossimi.slice(0, 8).map((p) => h('li', {}, h('button', { onclick: () => { $('#finestra').close(); apriMissione(p.id); } },
          h('span', { class: 'puntino', vars: { '--c1': `hsl(${tinta(p.query)} 95% 62%)`, '--c2': '#111' } }), h('span', {}, p.query), h('b', {}, p.in_corso ? 'ora' : giorno.format(new Date(p.prossimo))))))) : null,
        h('p', { class: 'chip' }, `Versione ${U.versione || ''}`));
    });
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !$('#missione').hidden && !$('#finestra').open) chiudiMissione(); });
    try { const s = await api('/api/siti'); sitiElenco = s.siti; for (const x of s.siti) etichette[x.nome] = x.etichetta; } catch { /* più tardi */ }
    try { U = await api('/api/universo'); applicaAspetto(U.impostazioni.valori.aspetto); riempiConsole(); } catch (e) { avviso(e.message, 'ko'); }
    disegnaPianeti(); disegnaHUD();
    radioRiga(h('span', {}, 'Collegato al nucleo. ', h('b', {}, `${U.pianeti.length} pianeti`), ' in orbita.'), 'ok');
    ascolta();
    setInterval(() => carica(), 60000);
  }
  function stelleFiducia(f) {
    const n = f === null || f === undefined ? 0 : Math.round(f / 20);
    return h('span', { class: 'stelle', role: 'img', 'aria-label': f === null || f === undefined ? 'Fiducia non calcolata' : `Fiducia ${f} su 100` }, '★★★★★'.slice(0, n), h('span', { class: 'vuote' }, '★★★★★'.slice(n)));
  }
  function prezzoGrande(v) {
    const [intero, cent] = v.toFixed(2).split('.');
    return h('div', { class: 'prezzo-grande' }, h('sup', {}, '€'), h('span', { class: 'intero' }, Number(intero).toLocaleString('it-IT')), h('sup', { class: 'cent' }, cent));
  }
  function tra(iso) {
    if (!iso) return null;
    const m = Math.round((new Date(iso) - Date.now()) / 60000);
    if (m <= 0) return 'a momenti';
    return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${m % 60 ? (m % 60) + ' min' : ''}`.trim();
  }
  window.CP = { $, h, riempi, api, avviso, soldi, pct, giorno, ora, urlSicuro, tinta, link, apriMissione, chiudiMissione, carica, finestra, coriandoli, contaSu, fermo,
    applicaAspetto, mov, MEDAGLIE, stelle: stelleFiducia, prezzoGrande, tra,
    get U() { return U; }, set U(v) { U = v; }, get siti() { return sitiElenco; }, set siti(v) { sitiElenco = v; riassuntoSiti(); }, get etichette() { return etichette; }, get missione() { return missione; },
    get sceltaSiti() { return sceltaSiti; }, set sceltaSiti(v) { sceltaSiti = v; riassuntoSiti(); }, riempiConsole, gestisciEvento: null, eventiExtra: [] };
  avvio();
})();
