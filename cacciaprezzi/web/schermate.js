/* CacciaPrezzi · Cosmo — le schermate (Vetrina, Ricerche, Statistiche, Medagliere, Siti, Verifiche, Archivio, Impostazioni, Guida)
   e gli strumenti della missione (offerte con controlli di fiducia, analisi, modifica, esportazioni). */
'use strict';
(() => {
  const CP = window.CP;
  if (!CP) return;
  const { $, h, riempi, api, avviso, soldi, pct, giorno, urlSicuro, tinta, link, MEDAGLIE } = CP;
  const U = () => CP.U;
  const telefono = () => window.matchMedia('(max-width: 700px)').matches;
  let corrente = null, rinfresca = null;

  // ---------------------------------------------------------------- piccoli mattoni
  const kpi = (titolo, valore, nota, cls = '') => h('div', { class: 'kpi ' + cls }, h('small', {}, titolo), h('b', {}, valore), nota ? h('span', {}, nota) : null);
  const pannello = (titolo, ...c) => h('section', { class: 'pannello vetro' }, titolo ? h('h2', {}, titolo) : null, ...c);
  function barre(righe, { valore, etichetta, formato }) {
    if (!righe || !righe.length) return h('p', { class: 'chip' }, 'Ancora nessun dato.');
    const max = Math.max(...righe.map(valore), 1);
    return h('div', { class: 'barre' }, righe.map((r) => h('div', { class: 'barra-riga' }, h('span', {}, etichetta(r)), h('div', { class: 'tr' }, h('i', { vars: { '--w': valore(r) / max } })), h('b', {}, formato(valore(r))))));
  }
  function conferma(btn, testo, azione) {
    let pronto = false;
    const originale = btn.textContent;
    btn.addEventListener('click', async () => {
      if (!pronto) { pronto = true; btn.textContent = testo; setTimeout(() => { pronto = false; btn.textContent = originale; }, 4000); return; }
      pronto = false; btn.textContent = originale; await azione();
    });
    return btn;
  }
  const attivo = async (btn, f) => { btn.disabled = true; try { await f(); } catch (e) { avviso(e.message, 'ko'); } finally { btn.disabled = false; } };
  const statoChip = (s) => h('span', { class: 'chip ' + (s === 'attiva' ? 'ok' : '') }, { attiva: 'in orbita', ferma: 'ferma', conclusa: 'conclusa' }[s] || s);

  // ================================================================ ROUTER
  const NOMI = { vetrina: 'Vetrina', ricerche: 'Ricerche', statistiche: 'Statistiche', medagliere: 'Medagliere', siti: 'Siti', verifiche: 'Verifiche', archivio: 'Archivio', impostazioni: 'Impostazioni', guida: 'Guida' };
  function evidenzia(nome) {
    for (const a of document.querySelectorAll('#dock a')) { if (a.dataset.v === nome) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); }
    $('#dock').classList.remove('aperto'); $('#apri-menu').setAttribute('aria-expanded', 'false');
  }
  function chiudiSchermata() { $('#schermata').hidden = true; corrente = null; rinfresca = null; document.documentElement.classList.remove('in-schermata'); }
  async function rotta() {
    const parti = location.hash.replace(/^#\/?/, '').split('/');
    const nome = parti[0] || 'universo';
    if (nome === 'pianeta') { chiudiSchermata(); evidenzia('universo'); CP.apriMissione(Number(parti[1])); return; }
    if (!SCHERMATE[nome]) { chiudiSchermata(); CP.chiudiMissione(); evidenzia('universo'); return; }
    CP.chiudiMissione();
    evidenzia(nome);
    corrente = nome;
    const sch = $('#schermata');
    sch.hidden = false; document.documentElement.classList.add('in-schermata');
    document.title = `${NOMI[nome]} · CacciaPrezzi`;
    const disegna = async () => {
      let r;
      try { r = await SCHERMATE[nome](parti[1]); } catch (e) { r = { titolo: NOMI[nome], corpo: [h('div', { class: 'pannello vetro' }, h('b', {}, 'Questa schermata non risponde'), h('p', {}, e.message))] }; }
      if (corrente !== nome) return;
      $('#sch-titolo').textContent = r.titolo; $('#sch-sotto').textContent = r.sotto || '';
      riempi($('#sch-azioni'), r.azioni || [], h('a', { class: 'btn vetro', href: '#/' }, '🌌 Universo'));
      riempi($('#sch-corpo'), r.corpo);
      rinfresca = r.rinfresca || null;
    };
    await disegna();
    sch.scrollTop = 0; sch.focus({ preventScroll: true });
    window.__ridisegna = disegna;
  }
  const ridisegna = () => { if (corrente && window.__ridisegna) window.__ridisegna(); };

  // ================================================================ VETRINA
  function schedaVetrina(p, grande = false) {
    const v = p.podio[0];
    return h('article', { class: 'vscheda' + (p.sotto ? ' sotto' : '') + (grande ? ' grande' : '') },
      p.risparmio_pct > 0 ? h('span', { class: 'nastro' }, `−${Math.round(p.risparmio_pct)}%`) : null,
      h('button', { class: 'vs-titolo', type: 'button', onclick: () => { location.hash = `#/pianeta/${p.id}`; } }, p.query),
      v ? [h('div', {}, CP.prezzoGrande(v.totale), p.mediana && p.mediana > v.totale ? h('span', { class: 'vs-tipico' }, h('s', {}, soldi(p.mediana)), ' prezzo tipico') : null),
        h('div', { class: 'chips' }, CP.stelle(v.fiducia), h('span', { class: 'chip' }, `su ${v.negozio}`), p.sotto ? h('span', { class: 'chip ok' }, 'sotto il tuo massimo') : null,
          p.variazione_pct !== null && p.variazione_pct <= -2 ? h('span', { class: 'chip flash-chip' }, `▼ ${pct.format(-p.variazione_pct)}%`) : null),
        h('ol', { class: 'vs-podio' }, p.podio.map((x) => h('li', {}, h('span', { class: `medaglia mini ${MEDAGLIE[x.pos][0]}` }, MEDAGLIE[x.pos][1]), link(x, x.negozio), link(x, soldi(x.totale))))),
        h('div', { class: 'vs-azioni' }, v.url ? h('a', { class: 'btn acquisto', href: urlSicuro(v.url) || '#', target: '_blank', rel: 'noopener noreferrer' }, 'Vedi l’offerta ↗') : null,
          h('button', { class: 'btn piccolo', onclick: () => { location.hash = `#/pianeta/${p.id}`; } }, 'Classifica completa'))]
        : h('p', { class: 'vs-tipico' }, p.in_corso ? 'I siti stanno rispondendo…' : 'Ancora nessuna gara.'),
      h('div', { class: 'vs-piede' }, h('span', {}, p.stato === 'attiva' ? (p.in_corso ? 'Controllo in corso' : `Prossimo controllo tra ${CP.tra(p.prossimo) || '—'}`) : 'Ricerca ' + (p.stato === 'ferma' ? 'ferma' : 'conclusa')),
        p.filtri.length ? h('span', {}, p.filtri.join(' · ')) : null));
  }
  async function vetrina() {
    await CP.carica(true);
    const ps = U().pianeti;
    const eroe = [...ps].filter((p) => p.risparmio_pct > 0 && p.podio.length).sort((a, b) => b.risparmio_pct - a.risparmio_pct)[0];
    const calo = ps.filter((p) => p.podio.length && p.variazione_pct !== null && p.variazione_pct <= -2 && p !== eroe);
    return { titolo: '🛍 La vetrina', sotto: 'Le tue ricerche come in un negozio: il miglior prezzo, il podio dei negozi e quanto risparmi sul prezzo tipico.',
      corpo: ps.length ? [eroe ? h('section', { class: 'eroe' }, h('div', {}, h('span', { class: 'flash' }, '⚡ Offerta del momento'), h('h2', {}, 'Il maggior risparmio sul prezzo tipico'),
        h('p', {}, `${eroe.query}: oggi il migliore costa il ${Math.round(eroe.risparmio_pct)}% in meno degli altri negozi.`)), schedaVetrina(eroe, true)) : null,
        calo.length ? [h('h2', { class: 'titolo-fascia' }, '🔥 Prezzi in discesa'), h('div', { class: 'fascia' }, calo.map((p) => schedaVetrina(p)))] : null,
        h('h2', { class: 'titolo-fascia' }, 'Tutte le tue gare'), h('div', { class: 'vetrina-griglia' }, ps.filter((p) => p !== eroe).map((p) => schedaVetrina(p)))]
        : [pannello(null, h('b', {}, 'La vetrina è vuota'), h('p', {}, 'Lancia la prima ricerca dall’universo: ogni ricerca diventa una scheda con il suo podio.'))] };
  }

  // ================================================================ RICERCHE
  let filtroRic = { q: '', stato: 'tutte', ordine: 'recenti' };
  async function ricerche() {
    await CP.carica(true);
    const tutte = U().pianeti;
    const lista = () => {
      let l = tutte.filter((p) => p.query.toLowerCase().includes(filtroRic.q.toLowerCase()));
      if (filtroRic.stato === 'attiva') l = l.filter((p) => p.stato === 'attiva');
      if (filtroRic.stato === 'finite') l = l.filter((p) => p.stato !== 'attiva');
      if (filtroRic.stato === 'soglia') l = l.filter((p) => p.sotto);
      const o = { recenti: (a, b) => b.id - a.id, prezzo: (a, b) => (a.podio[0]?.totale ?? 1e12) - (b.podio[0]?.totale ?? 1e12), risparmio: (a, b) => (b.risparmio_pct || 0) - (a.risparmio_pct || 0),
        scadenza: (a, b) => a.scadenza.localeCompare(b.scadenza), nome: (a, b) => a.query.localeCompare(b.query) }[filtroRic.ordine];
      return l.sort(o);
    };
    const tabella = h('div', { class: 'tab-box' });
    const azioniRiga = (p) => h('div', { class: 'corsia-azioni' },
      h('button', { class: 'btn piccolo', title: 'Controlla ora', onclick: async () => { await api(`/api/ricerca/${p.id}/controlla`, { metodo: 'POST', corpo: {} }); avviso('Controllo in partenza.'); } }, '⟳ Controlla'),
      p.stato === 'attiva' ? h('button', { class: 'btn piccolo', onclick: async () => { await api(`/api/ricerca/${p.id}/ferma`, { metodo: 'POST', corpo: {} }); ridisegna(); } }, '⏸ Ferma')
        : h('button', { class: 'btn piccolo', onclick: async () => { await api(`/api/ricerca/${p.id}/riprendi`, { metodo: 'POST', corpo: {} }); ridisegna(); } }, '▶ Riprendi'),
      h('button', { class: 'btn piccolo', onclick: async () => { await api(`/api/ricerca/${p.id}/duplica`, { metodo: 'POST', corpo: {} }); avviso('Duplicata: parte subito.'); setTimeout(ridisegna, 600); } }, '⧉ Duplica'),
      h('a', { class: 'btn piccolo', href: `/api/ricerca/${p.id}/excel` }, '⇩ Excel'),
      conferma(h('button', { class: 'btn piccolo pericolo' }, '✕ Elimina'), 'Sicuro?', async () => { await api(`/api/ricerca/${p.id}/elimina`, { metodo: 'POST', corpo: {} }); CP.carica(true); setTimeout(ridisegna, 300); }));
    const disegna = () => {
      const l = lista();
      tabella.className = telefono() ? '' : 'tab-box';
      if (telefono()) { riempi(tabella, l.length ? h('div', { class: 'carte' }, l.map((p) => { const v = p.podio[0]; return h('article', { class: 'carta' },
        h('div', { class: 'carta-testa' }, h('a', { href: `#/pianeta/${p.id}` }, p.query), v ? h('span', { class: 'prezzo-c' }, soldi(v.totale)) : null),
        h('div', { class: 'chips' }, statoChip(p.stato), p.sotto ? h('span', { class: 'chip oro' }, 'sotto il massimo') : null, p.risparmio_pct > 0 ? h('span', { class: 'chip ciano' }, `−${pct.format(p.risparmio_pct)}%`) : null, ...p.filtri.slice(0, 3).map((f) => h('span', { class: 'chip' }, f))),
        h('small', {}, [v ? `su ${v.negozio}` : 'ancora nessun prezzo', p.record ? `record ${soldi(p.record)}` : null, `${p.siti} siti`, `${p.controlli} controlli`, p.stato === 'attiva' ? (p.in_corso ? 'in volo' : `prossimo ${giorno.format(new Date(p.prossimo))}`) : null].filter(Boolean).join(' · ')),
        azioniRiga(p)); })) : h('p', { class: 'pannello' }, 'Nessuna ricerca corrisponde.')); return; }
      riempi(tabella, l.length ? h('table', { class: 'tab' }, h('thead', {}, h('tr', {}, ['Ricerca', 'Stato', 'Miglior prezzo', 'Record', 'Risparmio', 'Siti', 'Controlli', 'Prossimo', ''].map((t, i) => h('th', { class: i >= 2 && i <= 6 ? 'num' : '' }, t)))),
        h('tbody', {}, l.map((p) => { const v = p.podio[0]; return h('tr', {},
          h('td', {}, h('a', { href: `#/pianeta/${p.id}` }, p.query), p.filtri.length ? h('div', { class: 'chips' }, p.filtri.slice(0, 4).map((f) => h('span', { class: 'chip' }, f))) : null, p.nota ? h('div', { class: 'chips' }, h('span', { class: 'chip' }, p.nota)) : null),
          h('td', {}, statoChip(p.stato), p.sotto ? h('span', { class: 'chip oro' }, 'sotto il massimo') : null),
          h('td', { class: 'num' }, v ? h('span', {}, h('b', {}, soldi(v.totale)), h('br'), link(v, v.negozio)) : '—'), h('td', { class: 'num' }, p.record ? soldi(p.record) : '—'),
          h('td', { class: 'num' }, p.risparmio_pct > 0 ? `−${pct.format(p.risparmio_pct)}%` : '—'), h('td', { class: 'num' }, p.siti), h('td', { class: 'num' }, p.controlli),
          h('td', { class: 'num' }, p.stato === 'attiva' ? (p.in_corso ? 'in volo' : giorno.format(new Date(p.prossimo))) : '—'),
          h('td', {}, h('div', { class: 'corsia-azioni' },
            h('button', { class: 'btn piccolo', title: 'Controlla ora', onclick: async () => { await api(`/api/ricerca/${p.id}/controlla`, { metodo: 'POST', corpo: {} }); avviso('Controllo in partenza.'); } }, '⟳'),
            p.stato === 'attiva' ? h('button', { class: 'btn piccolo', title: 'Ferma', onclick: async () => { await api(`/api/ricerca/${p.id}/ferma`, { metodo: 'POST', corpo: {} }); ridisegna(); } }, '⏸')
              : h('button', { class: 'btn piccolo', title: 'Riprendi', onclick: async () => { await api(`/api/ricerca/${p.id}/riprendi`, { metodo: 'POST', corpo: {} }); ridisegna(); } }, '▶'),
            h('button', { class: 'btn piccolo', title: 'Duplica', onclick: async () => { await api(`/api/ricerca/${p.id}/duplica`, { metodo: 'POST', corpo: {} }); avviso('Duplicata: parte subito.'); setTimeout(ridisegna, 600); } }, '⧉'),
            h('a', { class: 'btn piccolo', title: 'Esporta in Excel', href: `/api/ricerca/${p.id}/excel` }, '⇩'),
            conferma(h('button', { class: 'btn piccolo pericolo', title: 'Elimina' }, '✕'), 'Sicuro?', async () => { await api(`/api/ricerca/${p.id}/elimina`, { metodo: 'POST', corpo: {} }); CP.carica(true); setTimeout(ridisegna, 300); })))); })))
        : h('p', { class: 'pannello' }, 'Nessuna ricerca corrisponde.'));
    };
    const cerca = h('input', { type: 'search', placeholder: 'Cerca tra le ricerche…', 'aria-label': 'Cerca tra le ricerche', value: filtroRic.q, oninput: (e) => { filtroRic.q = e.target.value; disegna(); } });
    const seg = h('div', { class: 'segmenti', role: 'group', 'aria-label': 'Stato' }, [['tutte', 'Tutte'], ['attiva', 'In orbita'], ['finite', 'Finite'], ['soglia', 'Sotto il massimo']].map(([v, t]) =>
      h('button', { type: 'button', 'aria-pressed': String(filtroRic.stato === v), onclick: (e) => { filtroRic.stato = v; for (const b of seg.children) b.setAttribute('aria-pressed', String(b === e.currentTarget)); disegna(); } }, t)));
    const ord = h('select', { 'aria-label': 'Ordina', onchange: (e) => { filtroRic.ordine = e.target.value; disegna(); } },
      [['recenti', 'Più recenti'], ['prezzo', 'Prezzo più basso'], ['risparmio', 'Più risparmio'], ['scadenza', 'In scadenza'], ['nome', 'Nome']].map(([v, t]) => h('option', { value: v, selected: filtroRic.ordine === v }, t)));
    disegna();
    return { titolo: '🪐 Le tue ricerche', sotto: `${tutte.length} ricerche · ${tutte.filter((p) => p.stato === 'attiva').length} in orbita`,
      azioni: [h('a', { class: 'btn vetro', href: '#/archivio' }, '🗄 Pulisci le vecchie…')], corpo: [h('div', { class: 'barra-strumenti' }, cerca, seg, ord), tabella] };
  }

  // ================================================================ STATISTICHE
  let statSel = null;
  function grafico(serie) {
    if (!serie || serie.length < 2) return h('p', { class: 'chip' }, 'L’andamento compare dal secondo controllo.');
    const L = 700, A = 170, m = 22, lo = Math.min(...serie.map((s) => s.minimo)) * 0.98, hi = Math.max(...serie.map((s) => s.mediana)) * 1.02;
    const X = (i) => m + i * (L - 2 * m) / (serie.length - 1), Y = (v) => A - m - (v - lo) / (hi - lo || 1) * (A - 2 * m);
    const pts = (k) => serie.map((s, i) => `${X(i).toFixed(1)},${Y(s[k]).toFixed(1)}`).join(' ');
    return h('div', { class: 'grafico' }, h('svg', { viewBox: `0 0 ${L} ${A}`, role: 'img', 'aria-label': 'Andamento del prezzo migliore e del prezzo tipico' },
      h('defs', {}, h('linearGradient', { id: 'gl2', x1: 0, x2: 1 }, h('stop', { offset: 0, 'stop-color': '#9b6bff' }), h('stop', { offset: 1, 'stop-color': '#4ef0ff' }))),
      h('polyline', { class: 'soglia', points: pts('mediana'), fill: 'none', 'stroke-dasharray': '5 5' }), h('polyline', { class: 'linea', points: pts('minimo') }),
      serie.map((s, i) => h('circle', { class: 'punto', cx: X(i), cy: Y(s.minimo), r: i === serie.length - 1 ? 5 : 2.5 })),
      h('text', { x: m, y: 14 }, soldi(hi)), h('text', { x: m, y: A - 6 }, soldi(lo))));
  }
  function istogramma(classi) {
    if (!classi || !classi.length) return h('p', { class: 'chip' }, 'Nessun dato.');
    const max = Math.max(...classi.map((c) => c.n), 1);
    return h('div', { class: 'istogramma' }, classi.map((c) => h('div', { title: `${soldi(c.da)} – ${soldi(c.a)}: ${c.n} offerte` }, h('i', { vars: { '--h': c.n / max } }), h('span', {}, Math.round(c.da)))));
  }
  const tabellaGruppi = (righe) => righe && righe.length ? h('div', { class: 'tab-box' }, h('table', { class: 'tab stretta' }, h('thead', {}, h('tr', {}, ['', 'Offerte', 'Minimo', 'Mediana'].map((t, i) => h('th', { class: i ? 'num' : '' }, t)))),
    h('tbody', {}, righe.map((r) => h('tr', {}, h('td', {}, r.nome), h('td', { class: 'num' }, r.n), h('td', { class: 'num' }, soldi(r.minimo)), h('td', { class: 'num' }, soldi(r.mediana))))))) : h('p', { class: 'chip' }, 'Nessun dato.');
  async function statisticheRicerca(id) {
    const s = await api(`/api/ricerca/${id}/statistiche`);
    if (!s.query) return [h('p', { class: 'chip' }, 'Nessun dato per questa ricerca.')];
    return [h('div', { class: 'griglia-kpi' }, kpi('Prezzo migliore', soldi(s.attuale), s.record ? `record ${soldi(s.record)}` : ''), kpi('Prezzo tipico', soldi(s.mediana), `${s.offerte_ultimo} offerte valide`),
      kpi('Risparmio', s.risparmio_pct !== null ? `−${pct.format(s.risparmio_pct)}%` : '—', s.risparmio ? `${soldi(s.risparmio)} sul tipico` : '', 'ok'), kpi('Volatilità', s.volatilita !== null ? `${pct.format(s.volatilita)}%` : '—', `${s.controlli} controlli`)),
      h('div', { class: 'consiglio ' + s.consiglio.tipo }, h('span', {}, { compra: '🟢', aspetta: '🟠', neutro: '⚪', attesa: '⏳' }[s.consiglio.tipo]), h('div', {}, h('b', {}, { compra: 'Conviene comprare', aspetta: 'Conviene aspettare', neutro: 'Nessun segnale forte', attesa: 'Poco da dire per ora' }[s.consiglio.tipo]), h('div', {}, s.consiglio.testo))),
      s.tendenza ? pannello('Tendenza', h('p', {}, `${s.tendenza.euro_giorno > 0 ? '+' : ''}${s.tendenza.euro_giorno} € al giorno (${s.tendenza.pct_settimana > 0 ? '+' : ''}${s.tendenza.pct_settimana}% a settimana). Previsione indicativa a 7 giorni: `, h('b', {}, soldi(s.tendenza.previsione_7g)),
        `, affidabilità ${Math.round(s.tendenza.affidabilita * 100)}%. È solo il prolungamento della retta dei prezzi: non una promessa.`)) : null,
      pannello('Andamento: prezzo migliore (linea) e prezzo tipico (tratteggio)', grafico(s.serie)), pannello('Come sono distribuiti i prezzi', istogramma(s.distribuzione)),
      h('div', { class: 'guida-griglia' }, pannello('Negozi più convenienti', barre(s.per_negozio, { valore: (x) => 1 / x.prezzo, etichetta: (x) => x.nome, formato: () => '' }).childElementCount ? h('div', { class: 'barre' }, s.per_negozio.map((x) => h('div', { class: 'barra-riga' }, h('span', {}, x.nome), h('div', { class: 'tr' }, h('i', { vars: { '--w': s.per_negozio[0].prezzo / x.prezzo } })), h('b', {}, soldi(x.prezzo))))) : h('p', {}, '—')),
        pannello('Per paese', tabellaGruppi(s.per_paese)), pannello('Per condizione', tabellaGruppi(s.per_condizione)), pannello('Per tipo di sito', tabellaGruppi(s.per_tipo)), pannello('Unione Europea o no', tabellaGruppi(s.ue)),
        s.fasce ? pannello('A che ora costa meno', h('div', { class: 'barre' }, s.fasce.map((f) => h('div', { class: 'barra-riga' }, h('span', {}, f.nome), h('div', { class: 'tr' }, h('i', { vars: { '--w': s.fasce[0].media / f.media } })), h('b', {}, soldi(f.media)))))) : null)];
  }
  async function statistiche() {
    const g = await api('/api/statistiche');
    const con = g.ricerche.filter((r) => r.attuale !== null);
    const dettaglio = h('div', { class: 'sch-corpo' });
    const sel = h('select', { 'aria-label': 'Ricerca da analizzare', onchange: async (e) => { statSel = Number(e.target.value) || null; await mostra(); } },
      h('option', { value: '' }, 'Scegli una ricerca per l’analisi dettagliata…'), g.ricerche.map((r) => h('option', { value: r.id, selected: r.id === statSel }, r.query)));
    const mostra = async () => { riempi(dettaglio, statSel ? await statisticheRicerca(statSel) : h('p', { class: 'chip' }, 'Scegli una ricerca per vedere tendenza, previsione, distribuzione e consiglio.')); };
    await mostra();
    return { titolo: '📊 Statistiche e trend di mercato', sotto: 'Tutte le tue ricerche insieme, poi il dettaglio di ognuna.',
      corpo: [h('div', { class: 'griglia-kpi' }, kpi('Ricerche con prezzi', `${g.con_prezzo}/${g.totale}`, `${g.offerte_analizzate} offerte valide analizzate`),
        kpi('Risparmio medio', g.risparmio_medio !== null ? `−${pct.format(g.risparmio_medio)}%` : '—', 'Migliore rispetto al prezzo tipico', 'ok'),
        kpi('Andamento medio', g.variazione_media !== null ? `${g.variazione_media > 0 ? '+' : ''}${pct.format(g.variazione_media)}%` : '—', 'Dal primo all’ultimo controllo'),
        kpi('In calo / stabili / in salita', `${g.in_calo} / ${g.stabili} / ${g.in_salita}`, 'Ricerche con almeno 2 controlli')),
      h('div', { class: 'guida-griglia' }, pannello('Negozi più spesso convenienti', barre(g.negozi_migliori, { valore: (x) => x.volte, etichetta: (x) => x.nome, formato: (v) => `${v} volte` })),
        pannello('Paesi più spesso convenienti', barre(g.paesi_migliori, { valore: (x) => x.volte, etichetta: (x) => x.nome, formato: (v) => `${v} volte` })),
        pannello('Tipo di sito più conveniente', barre(g.tipi_migliori, { valore: (x) => x.volte, etichetta: (x) => x.nome, formato: (v) => `${v} volte` })),
        pannello('Variazione di prezzo per ricerca', barre(con.filter((r) => r.controlli >= 2), { valore: (x) => Math.abs(x.variazione_pct) + 0.01, etichetta: (x) => x.query, formato: (v) => '' }).childElementCount ? h('div', { class: 'barre' }, con.filter((r) => r.controlli >= 2).map((r) => h('div', { class: 'barra-riga' }, h('span', {}, r.query), h('div', { class: 'tr' }, h('i', { vars: { '--w': Math.min(1, Math.abs(r.variazione_pct) / 30) } })), h('b', {}, `${r.variazione_pct > 0 ? '+' : ''}${pct.format(r.variazione_pct)}%`)))) : h('p', { class: 'chip' }, 'Servono almeno 2 controlli.'))),
      h('div', { class: 'barra-strumenti' }, sel), dettaglio] };
  }

  // ================================================================ MEDAGLIERE
  async function medagliere() {
    const m = await api('/api/medagliere');
    if (!m.righe.length) return { titolo: '✦ Medagliere dei negozi', sotto: 'Oro, argento e bronzo di ogni gara.', corpo: [pannello(null, h('b', {}, 'Nessuna medaglia ancora'), h('p', {}, 'Servono almeno due negozi con il prodotto esatto nello stesso controllo.'))] };
    const max = Math.max(...m.righe.map((r) => r.totale), 1);
    return { titolo: '✦ Medagliere dei negozi', sotto: `Ogni controllo di ogni ricerca è una gara: ${m.gare} gare finora.`,
      corpo: [h('div', { class: 'eroe' }, h('div', {}, h('span', { class: 'flash' }, '👑 Il negozio da battere'), h('h2', {}, m.righe[0].negozio), h('p', {}, `${m.righe[0].oro} ori su ${m.gare} gare`)), h('div', {}, h('span', { class: 'corona' }, ''))),
        h('div', { class: 'tab-box' }, h('table', { class: 'tab stretta' }, h('thead', {}, h('tr', {}, h('th', {}, '#'), h('th', {}, 'Negozio'), h('th', { class: 'num' }, '🥇'), h('th', { class: 'num' }, '🥈'), h('th', { class: 'num' }, '🥉'), h('th', {}, 'Podi'))),
          h('tbody', {}, m.righe.map((r, i) => h('tr', {}, h('td', {}, i + 1), h('td', {}, h('b', {}, r.negozio)), h('td', { class: 'num' }, r.oro), h('td', { class: 'num' }, r.argento), h('td', { class: 'num' }, r.bronzo),
            h('td', {}, h('span', { class: 'costellazione', vars: { '--w': r.totale / max } }, h('i', { class: 'o', vars: { '--f': r.oro } }), h('i', { class: 'a', vars: { '--f': r.argento } }), h('i', { class: 'b', vars: { '--f': r.bronzo } }))))))))] };
  }

  // ================================================================ SITI (mercati)
  let filtroSiti = { q: '', tipo: 'tutti', stato: 'tutti' };
  let progressoProva = null;
  async function sitiSchermata() {
    const d = await api('/api/siti');
    CP.siti = d.siti;
    progressoProva = d.prova;
    const corpo = h('div', {});
    const barra = h('div', { class: 'pannello vetro', id: 'barra-prova' });
    const disegnaProva = () => {
      const p = progressoProva;
      riempi(barra, p && p.in_corso ? [h('b', {}, `Prova in corso: ${p.fatti} di ${p.totale} siti`), h('div', { class: 'avanzamento' }, h('i', { vars: { '--p': p.totale ? p.fatti / p.totale : 0 } })),
        h('span', { class: 'chip' }, `${p.ok} funzionano · ${p.blocchi} chiedono verifiche · ${p.vuoti} senza risultati`)]
        : p ? h('span', {}, `Ultima prova: ${p.ok} siti funzionano, ${p.blocchi} hanno chiesto una verifica, ${p.vuoti} non hanno restituito annunci.`) : h('span', {}, 'Nessuna prova ancora: «Prova i siti» fa una ricerca di esempio su ognuno e dice quali funzionano sul tuo computer.'));
    };
    const filtra = (s) => s.etichetta.toLowerCase().includes(filtroSiti.q.toLowerCase()) || s.paese_nome.toLowerCase().includes(filtroSiti.q.toLowerCase()) || s.dominio.includes(filtroSiti.q.toLowerCase());
    const disegna = () => {
      let l = CP.siti.filter(filtra);
      if (filtroSiti.tipo !== 'tutti') l = l.filter((s) => s.tipo === filtroSiti.tipo);
      if (filtroSiti.stato === 'funzionano') l = l.filter((s) => s.stato === 'ok');
      if (filtroSiti.stato === 'pausa') l = l.filter((s) => s.pausa || s.stato === 'blocco');
      if (filtroSiti.stato === 'nuovi') l = l.filter((s) => s.stato === 'nuovo');
      const gruppi = {};
      for (const s of l) (gruppi[s.paese_nome] = gruppi[s.paese_nome] || []).push(s);
      riempi(corpo, Object.keys(gruppi).length ? Object.entries(gruppi).sort(([a], [b]) => (a === 'Italia' ? -1 : b === 'Italia' ? 1 : a.localeCompare(b))).map(([paese, lista]) => h('div', { class: 'gruppo-paese' }, h('h3', {}, `${paese} · ${lista.length}`),
        h('div', { class: 'griglia-siti' }, lista.map((s) => h('div', { class: 'scheda-sito', title: s.nota || s.dominio },
          h('span', { class: 'stato-dot ' + (s.pausa ? 'pausa' : s.stato) }), h('div', {}, h('b', {}, s.etichetta), h('small', {}, [s.tipo, s.valuta !== 'EUR' ? s.valuta : null, !s.ue ? 'extra-UE' : null, s.sperimentale ? 'sperimentale' : null, s.pausa ? `in pausa fino alle ${s.pausa.slice(11, 16)}` : null].filter(Boolean).join(' · '))),
          s.personale ? conferma(h('button', { class: 'btn piccolo pericolo', title: 'Togli il tuo sito' }, '✕'), 'Sicuro?', async () => { await api(`/api/siti/${s.nome}/elimina`, { metodo: 'POST', corpo: {} }); ridisegna(); })
            : (s.pausa || s.stato === 'blocco') ? h('button', { class: 'btn piccolo', title: 'Riprova subito', onclick: async () => { await api(`/api/siti/${s.nome}/riprova`, { metodo: 'POST', corpo: {} }); ridisegna(); } }, '⟳') : null))))) : h('p', { class: 'pannello' }, 'Nessun sito corrisponde.'));
    };
    const cerca = h('input', { type: 'search', placeholder: 'Cerca un sito o un paese…', 'aria-label': 'Cerca un sito', value: filtroSiti.q, oninput: (e) => { filtroSiti.q = e.target.value; disegna(); } });
    const segmenti = (chiave, voci) => { const s = h('div', { class: 'segmenti', role: 'group' }, voci.map(([v, t]) => h('button', { type: 'button', 'aria-pressed': String(filtroSiti[chiave] === v),
      onclick: (e) => { filtroSiti[chiave] = v; for (const b of s.children) b.setAttribute('aria-pressed', String(b === e.currentTarget)); disegna(); } }, t))); return s; };
    disegnaProva(); disegna();
    rinfresca = null;
    CP.eventiExtra.length = 0;
    CP.eventiExtra.push((e) => {
      if (corrente !== 'siti') return;
      if (e.tipo === 'prova_sito') { progressoProva = { ...(progressoProva || {}), in_corso: true, fatti: e.dati.fatti, totale: e.dati.totale, ok: (progressoProva?.ok || 0) + (e.dati.esito === 'ok' ? 1 : 0),
        blocchi: (progressoProva?.blocchi || 0) + (e.dati.esito === 'blocco' ? 1 : 0), vuoti: (progressoProva?.vuoti || 0) + (['vuoto', 'errore'].includes(e.dati.esito) ? 1 : 0) }; disegnaProva(); }
      if (e.tipo === 'prova_fine') { progressoProva = { ...e.dati, in_corso: false }; ridisegna(); }
    });
    return { titolo: '🛰 I siti', sotto: `${d.siti.length} siti in ${new Set(d.siti.map((s) => s.paese)).size} paesi: negozi, marketplace, comparatori, usato.`,
      azioni: [h('button', { class: 'btn lancio', onclick: (e) => attivo(e.currentTarget, async () => { await api('/api/siti/prova', { metodo: 'POST', corpo: {} }); progressoProva = { in_corso: true, fatti: 0, totale: CP.siti.length, ok: 0, blocchi: 0, vuoti: 0 }; disegnaProva(); }) }, '🧪 Prova i siti'),
        h('button', { class: 'btn vetro', onclick: dialogoNuovoSito }, '＋ Aggiungi un sito'), h('button', { class: 'btn vetro', onclick: dialogoImporta }, '⇪ Importa un catalogo')],
      corpo: [barra, h('div', { class: 'barra-strumenti' }, cerca, segmenti('tipo', [['tutti', 'Tutti'], ['negozio', 'Negozi'], ['marketplace', 'Marketplace'], ['comparatore', 'Comparatori'], ['usato', 'Usato']]),
        segmenti('stato', [['tutti', 'Qualsiasi stato'], ['funzionano', 'Funzionano'], ['pausa', 'In pausa'], ['nuovi', 'Da provare']])), corpo] };
  }
  function dialogoNuovoSito() {
    const nome = h('input', { class: 'campo-testo', placeholder: 'Nome (es. Il mio negozio)', maxlength: 60, 'aria-label': 'Nome del sito' });
    const ind = h('input', { class: 'campo-testo', placeholder: 'https://www.negozio.it/cerca?q={q}', 'aria-label': 'Indirizzo di ricerca' });
    CP.finestra('＋ Aggiungi un sito', h('p', {}, 'Cerca una parola sul sito, copia l’indirizzo della pagina dei risultati e al posto della parola scrivi ', h('kbd', {}, '{q}'), '. Esempio: ', h('kbd', {}, 'https://www.negozio.it/cerca?q={q}')),
      h('div', { class: 'barra-strumenti' }, nome, ind), h('div', { class: 'azioni' }, h('button', { class: 'btn lancio', onclick: async (e) => attivo(e.currentTarget, async () => {
        await api('/api/siti/personale', { metodo: 'POST', corpo: { etichetta: nome.value, nome: nome.value, modello: ind.value } }); $('#finestra').close(); avviso('Sito aggiunto: lo trovi tra «I tuoi siti». Usa «Prova i siti» per verificarlo.'); ridisegna(); }) }, 'Aggiungi')));
  }
  function dialogoImporta() {
    const file = h('input', { type: 'file', accept: '.json,application/json', 'aria-label': 'File del catalogo' });
    CP.finestra('⇪ Importa un catalogo', h('p', {}, 'Un file JSON con un elenco di siti (stesso formato del catalogo): estende l’elenco senza aggiornare il programma. Una voce con lo stesso nome sostituisce quella esistente.'), file,
      h('div', { class: 'azioni' }, h('button', { class: 'btn lancio', onclick: (e) => attivo(e.currentTarget, async () => {
        const f = file.files[0]; if (!f) throw new Error('Scegli un file.');
        const r = await api('/api/siti/importa', { metodo: 'POST', corpo: { nome: f.name, testo: await f.text() } });
        $('#finestra').close(); avviso(`Catalogo importato: ${r.aggiunti} siti${r.scarti.length ? `, ${r.scarti.length} scartati` : ''}.`); ridisegna(); }) }, 'Importa')));
  }

  // ================================================================ VERIFICHE
  async function verifiche() {
    const d = await api('/api/siti');
    const pausa = d.siti.filter((s) => s.pausa || s.stato === 'blocco');
    const imp = (await api('/api/impostazioni')).valori.orchestratore;
    return { titolo: '🛡 Verifiche anti-robot', sotto: 'I siti che hanno chiesto di dimostrare che non sei un robot. Se ne occupa l’orchestratore: non devi fare niente.',
      azioni: [h('button', { class: 'btn lancio', onclick: (e) => attivo(e.currentTarget, async () => { await api('/api/siti/riprova', { metodo: 'POST', corpo: {} }); avviso('Pause azzerate: al prossimo controllo riprovo tutti i siti.'); ridisegna(); }) }, '⟳ Riprova subito tutti')],
      corpo: [h('div', { class: 'griglia-kpi' }, kpi('In pausa adesso', pausa.length, pausa.length ? 'li riprovo da solo' : 'tutto regolare', pausa.length ? '' : 'ok'),
        kpi('Orchestratore', imp.attivo ? 'attivo' : 'spento', imp.attivo ? `${imp.sostituti} sostituti per controllo` : 'nessun sostituto'), kpi('Riprova dopo', `${imp.attesa_ore} h`, 'si allunga se continua a bloccare, fino a 48 h')),
      pannello('Cosa fa l’orchestratore', h('ol', { class: 'passi' }, h('li', {}, 'Un sito che chiede una verifica viene messo da parte: insistere peggiorerebbe la reputazione del tuo indirizzo di casa.'),
        h('li', {}, 'Nello stesso controllo interroga siti sostitutivi dello stesso paese che funzionano, così il prezzo migliore lo trovi comunque.'),
        h('li', {}, 'Riprova il sito da solo dopo qualche ora (2, 4, 12, 24, 48: mai sospeso per sempre). Appena risponde, torna in gara.')),
        h('p', { class: 'avviso-riquadro' }, 'Cosa NON fa, di proposito: non risolve né aggira i CAPTCHA. I servizi che li «risolvono» usano persone pagate a cottimo o violano le condizioni dei siti, e farebbero finire il tuo indirizzo tra i sospetti.')),
      pannello(`Siti in pausa (${pausa.length})`, pausa.length ? h('div', { class: 'tab-box' }, h('table', { class: 'tab' }, h('thead', {}, h('tr', {}, ['Sito', 'Motivo', 'Blocchi', 'Riprova', ''].map((t) => h('th', {}, t)))),
        h('tbody', {}, pausa.map((s) => h('tr', {}, h('td', {}, h('b', {}, s.etichetta), h('br'), h('small', {}, s.paese_nome)), h('td', {}, s.nota || '—'), h('td', {}, s.blocchi),
          h('td', {}, s.pausa ? giorno.format(new Date(s.pausa)) : 'al prossimo controllo'), h('td', {}, h('button', { class: 'btn piccolo', onclick: async () => { await api(`/api/siti/${s.nome}/riprova`, { metodo: 'POST', corpo: {} }); ridisegna(); } }, 'Riprova adesso'))))))) : h('p', { class: 'avviso-riquadro ok' }, 'Nessun sito in pausa. Se un sito chiederà una verifica, lo vedrai qui.'))] };
  }

  // ================================================================ ARCHIVIO
  let giorniPulizia = 30;
  async function archivio() {
    const imp = await api('/api/impostazioni');
    const dg = imp.diagnosi;
    const anteprima = h('div', {});
    const mostraAnteprima = async () => {
      const a = await api(`/api/archivio/anteprima?giorni=${giorniPulizia}`);
      riempi(anteprima, a.quante ? [h('p', {}, h('b', {}, `${a.quante} ricerche`), ` ferme o concluse da più di ${giorniPulizia} giorni. Le ricerche in orbita non si cancellano mai.`),
        h('ul', { class: 'passi' }, a.ricerche.slice(0, 12).map((r) => h('li', {}, r.query, ' ', statoChip(r.stato)))), a.quante > 12 ? h('p', { class: 'chip' }, `…e altre ${a.quante - 12}`) : null,
        conferma(h('button', { class: 'btn pericolo' }, `Elimina ${a.quante} ricerche`), 'Sicuro? Clicca ancora', async () => { const r = await api('/api/archivio/pulisci', { metodo: 'POST', corpo: { giorni: giorniPulizia } }); avviso(`Eliminate ${r.eliminate} ricerche.`); CP.carica(true); ridisegna(); })]
        : h('p', { class: 'avviso-riquadro ok' }, 'Niente da pulire con questo limite.'));
    };
    const sel = h('select', { 'aria-label': 'Più vecchie di', onchange: (e) => { giorniPulizia = Number(e.target.value); mostraAnteprima(); } }, [[7, '7 giorni'], [30, '30 giorni'], [90, '90 giorni'], [180, '6 mesi'], [365, '1 anno']].map(([v, t]) => h('option', { value: v, selected: v === giorniPulizia }, t)));
    mostraAnteprima();
    const MB = (b) => b > 1e6 ? `${(b / 1e6).toFixed(1)} MB` : `${Math.round(b / 1e3)} kB`;
    return { titolo: '🗄 Archivio', sotto: 'Quanto occupa, come pulirlo, come esportarlo e come portare qui i dati della versione vecchia.',
      corpo: [h('div', { class: 'griglia-kpi' }, kpi('Ricerche', dg.conteggi.ricerche), kpi('Offerte registrate', dg.conteggi.offerte.toLocaleString('it-IT')), kpi('Dimensione', MB(dg.conteggi.byte), `${dg.conteggi.flusso} righe di cronaca`),
        kpi('Spazio libero', dg.disco_libero ? `${(dg.disco_libero / 1e9).toFixed(0)} GB` : '—')),
      pannello('Cancella le ricerche vecchie', h('div', { class: 'barra-strumenti' }, h('span', {}, 'Ferme o concluse da più di'), sel), anteprima,
        h('p', { class: 'nota' }, 'Per farlo da solo: Impostazioni → Archivio → «Cancella le ricerche concluse dopo».')),
      pannello('Esporta', U().pianeti.length ? h('div', { class: 'tab-box' }, h('table', { class: 'tab' }, h('thead', {}, h('tr', {}, h('th', {}, 'Ricerca'), h('th', {}, ''))),
        h('tbody', {}, U().pianeti.map((p) => h('tr', {}, h('td', {}, p.query), h('td', {}, h('div', { class: 'corsia-azioni' }, h('a', { class: 'btn piccolo', href: `/api/ricerca/${p.id}/excel` }, '⇩ Excel'), h('a', { class: 'btn piccolo', href: `/api/ricerca/${p.id}/csv` }, '⇩ CSV'))))))))
        : h('p', {}, 'Nessuna ricerca da esportare.')),
      pannello('Dati della versione 1.x', dg.vecchio_db ? [h('p', {}, 'Trovato il vecchio archivio: ', h('code', {}, dg.vecchio_db), '. Le ricerche e lo storico dei prezzi vengono portati qui in automatico al primo avvio; puoi rifarlo quando vuoi senza duplicare niente.'),
        imp.locale ? h('button', { class: 'btn', onclick: (e) => attivo(e.currentTarget, async () => { const r = await api('/api/migrazione/importa', { metodo: 'POST', corpo: {} }); avviso(r.nuove ? `Importate ${r.nuove} ricerche (${r.offerte} offerte).` : 'Era già tutto importato.'); CP.carica(true); ridisegna(); }) }, '⇪ Importa di nuovo') : null]
        : h('p', {}, 'Nessun archivio della versione 1.x nella cartella dei dati. Se l’hai altrove, copia il file ', h('code', {}, 'prezzi.db'), ' in ', h('code', {}, dg.cartella), ' e riavvia.')),
      pannello('Dove sono i tuoi dati', h('dl', { class: 'dati-tab' }, h('dt', {}, 'Cartella'), h('dd', {}, dg.cartella)))] };
  }

  // ================================================================ IMPOSTAZIONI (disegnate dalla descrizione delle opzioni)
  const EXTRA = [{ id: 'aggiornamenti', titolo: 'Aggiornamenti', icona: '⬆' }, { id: 'sistema', titolo: 'Sistema e diagnosi', icona: '🩺' }];
  async function impostazioni(sezioneId) {
    const d = await api('/api/impostazioni');
    const valori = d.valori;
    const sezioni = [...d.schema.map((s) => ({ id: s.id, titolo: s.titolo, icona: s.icona, schema: s })), ...EXTRA];
    const tel = telefono();
    const sez = sezioni.find((s) => s.id === sezioneId) || (tel ? null : sezioni[0]);
    const salva = async (sezione, chiave, valore, ridisegnaDopo = true) => {
      try {
        const r = await api('/api/impostazioni', { metodo: 'POST', corpo: { modifiche: { [sezione]: { [chiave]: valore } } } });
        Object.assign(valori, r.valori); U().impostazioni = r;
        if (sezione === 'aspetto') CP.applicaAspetto(r.valori.aspetto);
        if (sezione === 'ricerca') CP.riempiConsole();
        avviso('Salvato ✓', '', 1800);
        if (ridisegnaDopo) ridisegna();
      } catch (e) { avviso(e.message, 'ko'); ridisegna(); }
    };
    const campo = (s, c) => {
      const v = valori[s.id][c.chiave];
      let ctrl;
      if (s.id === 'aspetto' && c.chiave === 'palette') {
        const col = { cosmo: ['#4ef0ff', '#9b6bff', '#ff4fd8'], aurora: ['#5dffa8', '#19c7a0', '#b6ff5d'], nova: ['#ffb15a', '#ff5a3d', '#ffd25a'], ghiaccio: ['#8fd3ff', '#5b8cff', '#c6e9ff'],
          magenta: ['#ff7ad9', '#b05bff', '#ff4f8b'], oro: ['#ffd25a', '#ff9f1c', '#fff0a8'], libero: [valori.aspetto.colore, valori.aspetto.colore, '#ffffff'] };
        return h('div', { class: 'riga-imp' }, h('div', {}, h('b', {}, c.titolo), h('p', {}, c.aiuto)), h('div', { class: 'palette', role: 'group', 'aria-label': c.titolo }, c.opzioni.map(([val, et]) =>
          h('button', { type: 'button', 'aria-pressed': String(v === val), onclick: () => salva(s.id, c.chiave, val, true) }, h('span', { class: 'anteprima', vars: { '--a': col[val][0], '--b': col[val][1], '--c': col[val][2] } }), et.split(' (')[0]))));
      }
      if (c.tipo === 'si_no') ctrl = h('input', { type: 'checkbox', class: 'interruttore', role: 'switch', 'aria-label': c.titolo, checked: v, onchange: (e) => salva(s.id, c.chiave, e.target.checked) });
      else if (c.tipo === 'scelta') ctrl = h('select', { 'aria-label': c.titolo, onchange: (e) => salva(s.id, c.chiave, c.opzioni[Number(e.target.value)][0]) }, c.opzioni.map(([val, et], i) => h('option', { value: i, selected: val === v }, et)));
      else if (c.tipo === 'numero') {
        const num = h('input', { type: 'number', min: c.minimo, max: c.massimo, step: c.passo || 1, value: v, 'aria-label': c.titolo });
        const rg = h('input', { type: 'range', min: c.minimo, max: c.massimo, step: c.passo || 1, value: v, 'aria-label': c.titolo + ' (cursore)', oninput: (e) => { num.value = e.target.value; }, onchange: (e) => salva(s.id, c.chiave, Number(e.target.value)) });
        num.addEventListener('change', () => { rg.value = num.value; salva(s.id, c.chiave, Number(num.value)); });
        ctrl = h('span', { class: 'ctrl' }, rg, num);
      } else if (c.tipo === 'colore') ctrl = h('input', { type: 'color', value: v, 'aria-label': c.titolo, onchange: (e) => salva(s.id, c.chiave, e.target.value, true) });
      else ctrl = h('input', { type: 'text', value: v, 'aria-label': c.titolo, maxlength: 5, inputmode: 'numeric', onchange: (e) => salva(s.id, c.chiave, e.target.value.trim(), true) });
      const diverso = JSON.stringify(v) !== JSON.stringify(c.predefinito);
      return h('div', { class: 'riga-imp' }, h('div', {}, h('b', {}, c.titolo), c.aiuto ? h('p', {}, c.aiuto) : null),
        h('div', { class: 'ctrl' }, ctrl, diverso ? h('button', { class: 'ripristina-campo', type: 'button', title: 'Torna al valore di partenza', 'aria-label': 'Ripristina ' + c.titolo, onclick: () => salva(s.id, c.chiave, c.predefinito, true) }, '↺') : null));
    };
    let corpoSez;
    if (!sez) corpoSez = [];
    else if (sez.schema) {
      corpoSez = [h('h2', {}, `${sez.icona} ${sez.titolo}`), sez.schema.descrizione ? h('p', { class: 'nota' }, sez.schema.descrizione) : null, sez.schema.campi.map((c) => campo(sez.schema, c))];
      if (sez.id === 'rete') corpoSez.push(pannelloRete(d));
      if (sez.id === 'archivio') corpoSez.push(h('p', { class: 'nota' }, 'Per pulire subito: ', h('a', { href: '#/archivio' }, 'schermata Archivio'), '.'));
      if (sez.id === 'orchestratore') corpoSez.push(h('p', { class: 'nota' }, 'Vedi i siti in pausa nella schermata ', h('a', { href: '#/verifiche' }, 'Verifiche'), '.'));
    } else if (sez.id === 'aggiornamenti') corpoSez = pannelloAggiornamenti(d);
    else corpoSez = pannelloSistema(d);
    const menu = h('nav', { class: 'imp-menu vetro', 'aria-label': 'Sezioni delle impostazioni' }, sezioni.map((s) => h('button', { type: 'button', 'aria-current': String(!!sez && s.id === sez.id),
      onclick: () => { location.hash = `#/impostazioni/${s.id}`; } }, h('span', {}, s.icona), s.titolo)));
    return { titolo: '⚙ Impostazioni', sotto: 'Ogni modifica si salva da sola. Il pulsante ↺ accanto a un valore lo riporta a quello di partenza.',
      azioni: [conferma(h('button', { class: 'btn pericolo' }, '↺ Ripristina tutto'), 'Sicuro? Clicca ancora', async () => { const r = await api('/api/impostazioni', { metodo: 'POST', corpo: { ripristina: true } }); Object.assign(valori, r.valori); U().impostazioni = r; CP.applicaAspetto(r.valori.aspetto); avviso('Impostazioni ripristinate.'); ridisegna(); })],
      corpo: [h('div', { class: 'imp' }, tel ? (sez ? [h('div', { class: 'imp-corpo vetro' }, h('a', { class: 'imp-indietro', href: '#/impostazioni' }, '‹ Impostazioni'), corpoSez)] : [menu]) : [menu, h('div', { class: 'imp-corpo vetro' }, corpoSez)])] };
  }
  function pannelloRete(d) {
    const codice = h('input', { type: 'password', placeholder: 'Nuovo codice (almeno 6 caratteri)', autocomplete: 'new-password', 'aria-label': 'Codice di accesso' });
    const ind = `${location.protocol}//${location.hostname}:47615`;
    return h('div', { class: 'blocco-rete' },
      h('div', { class: 'riga-imp' }, h('div', {}, h('b', {}, 'Codice di accesso'), h('p', {}, d.codice_impostato ? 'Impostato. Per cambiarlo scrivine uno nuovo.' : 'Non ancora impostato: senza codice l’accesso dalla rete resta spento.')),
        d.locale ? h('div', { class: 'ctrl' }, codice, h('button', { class: 'btn lancio piccolo', onclick: (e) => attivo(e.currentTarget, async () => { await api('/api/rete/codice', { metodo: 'POST', corpo: { codice: codice.value, attiva: true } }); codice.value = ''; avviso('Codice impostato e accesso dalla rete attivo: riavvia il nucleo per applicarlo.'); ridisegna(); }) }, 'Imposta e attiva'))
          : h('span', { class: 'chip' }, 'Si imposta dal computer che ospita CacciaPrezzi')),
      h('p', { class: 'avviso-riquadro' }, 'Dopo aver attivato l’accesso e riavviato il nucleo: dal telefono (con Tailscale acceso, oppure sul Wi-Fi di casa) apri l’indirizzo del computer sulla porta 47615, ad esempio ', h('kbd', {}, `http://nome-del-mac:47615`),
        '. Su iPhone: Condividi → «Aggiungi alla schermata Home»; su Android: menu ⋮ → «Installa app». Su un NAS (Tailscale + HTTPS) l’indirizzo è quello del tuo dispositivo Tailscale.'));
  }
  function pannelloAggiornamenti(d) {
    const dg = d.diagnosi;
    const file = h('input', { type: 'file', accept: '.zip,application/zip', 'aria-label': 'File zip del programma' });
    const esito = h('div', {});
    const manda = async (esame, consenti = false) => {
      const f = file.files[0]; if (!f) throw new Error('Scegli prima un file zip.');
      const r = await fetch('/api/aggiorna', { method: 'POST', credentials: 'same-origin', body: await f.arrayBuffer(), headers: { 'X-CP-Token': CP.$('meta[name="cp-token"]').content, 'X-Solo-Esame': esame ? '1' : '0', 'X-Consenti-Precedente': consenti ? '1' : '0', 'Content-Type': 'application/zip' } });
      const j = await r.json(); if (!r.ok) throw new Error(j.errore || 'Errore'); return j;
    };
    return [h('h2', {}, '⬆ Aggiornamenti'), h('p', { class: 'nota' }, `Versione installata: ${dg.versione}. Quando ricevi un nuovo zip del programma, lo installi da qui: controllo che sia davvero CacciaPrezzi, salvo una copia della versione attuale e riavvio. Le tue ricerche restano.`),
      !d.locale ? h('p', { class: 'avviso-riquadro' }, 'Gli aggiornamenti si installano solo dal computer che ospita CacciaPrezzi, non dal telefono.') : [
        h('div', { class: 'riga-imp' }, h('div', {}, h('b', {}, 'Installa un aggiornamento'), h('p', {}, 'Un aggiornamento esegue codice nuovo sul tuo computer: installa solo zip di cui conosci la provenienza.')), h('div', { class: 'ctrl' }, file,
          h('button', { class: 'btn piccolo', onclick: (e) => attivo(e.currentTarget, async () => { const r = await manda(true); riempi(esito, h('div', { class: r.piu_recente ? 'avviso-riquadro ok' : 'avviso-riquadro' },
            `Lo zip contiene la versione ${r.versione} (hai la ${r.attuale}), ${r.file.length} file. ${r.piu_recente ? 'È più recente: puoi installarla.' : r.uguale ? 'È la stessa versione.' : 'È più vecchia di quella installata.'}`,
            h('div', { class: 'azioni' }, h('button', { class: 'btn lancio piccolo', onclick: (e2) => attivo(e2.currentTarget, async () => { await manda(false, !r.piu_recente); avviso('Aggiornato: il nucleo si riavvia…', '', 8000); setTimeout(() => location.reload(), 5000); }) }, 'Installa e riavvia')))); }) }, 'Esamina'))),
        esito],
      h('div', { class: 'riga-imp' }, h('div', {}, h('b', {}, 'Copie di sicurezza'), h('p', {}, dg.copie.length ? `${dg.copie.length} copie: ${dg.copie.slice(-3).join(', ')}` : 'Nessuna ancora: se ne crea una a ogni aggiornamento.')),
        d.locale && dg.copie.length ? conferma(h('button', { class: 'btn piccolo' }, '↩ Torna alla versione precedente'), 'Sicuro? Clicca ancora', async () => { await api('/api/ripristina-versione', { metodo: 'POST', corpo: {} }); avviso('Ripristinata: il nucleo si riavvia…', '', 8000); setTimeout(() => location.reload(), 5000); }) : null)];
  }
  function pannelloSistema(d) {
    const dg = d.diagnosi;
    const righe = [['Versione', dg.versione], ['Sistema', dg.sistema], ['Python', dg.python], ['Browser', dg.chrome || 'non trovato: userò Chromium (playwright install chromium)'], ['Cartella dati', dg.cartella], ['Porta', dg.porta],
      ['Modalità', dg.in_modalita_server ? 'server (NAS)' : 'locale'], ['Ricerche / offerte', `${dg.conteggi.ricerche} / ${dg.conteggi.offerte}`], ['Spazio libero', dg.disco_libero ? `${(dg.disco_libero / 1e9).toFixed(0)} GB` : '—']];
    return [h('h2', {}, '🩺 Sistema e diagnosi'), h('p', { class: 'nota' }, 'Se qualcosa non funziona, copia la diagnosi e mandamela: ha tutto quello che serve e nessun dato personale.'),
      h('dl', { class: 'dati-tab' }, righe.map(([k, v]) => [h('dt', {}, k), h('dd', {}, String(v))])),
      h('div', { class: 'azioni' }, h('button', { class: 'btn', onclick: async () => { await navigator.clipboard.writeText(righe.map(([k, v]) => `${k}: ${v}`).join('\n')); avviso('Diagnosi copiata.'); } }, '⧉ Copia la diagnosi'),
        h('a', { class: 'btn vetro', href: '#/guida' }, '❓ Guida'))];
  }

  // ================================================================ GUIDA
  async function guida() {
    const c = (t, ...x) => pannello(null, h('h3', {}, t), ...x);
    return { titolo: '❓ Guida', sotto: 'Come leggere l’universo e come usare al meglio CacciaPrezzi.', corpo: [h('div', { class: 'guida-griglia' },
      c('🌌 L’universo', h('p', {}, 'Ogni ricerca è un pianeta in orbita intorno al nucleo (il sole). Sotto il pianeta c’è il miglior prezzo. Più è grande, più negozi sono in gara. L’anello d’oro vuol dire «sotto il tuo prezzo massimo». I pianeti spenti sono ricerche ferme o concluse. Clicca un pianeta per aprire la missione.')),
      c('🚀 Lanciare una ricerca', h('p', {}, 'Scrivi il prodotto nella console in basso e premi Lancia. «Rotta» apre tutti i filtri: prezzo minimo, avviso sotto un prezzo, spedizione, condizione, zona, negozi extra-UE, parole obbligatorie e da escludere, fiducia minima, solo disponibili, durata e frequenza, e i siti da interrogare.')),
      c('🎯 La ricerca esatta', h('p', {}, 'Il titolo dell’annuncio deve contenere il prodotto («Mac Studio M2 Pro»). Se non scrive la specifica («64 GB»), il nucleo apre l’annuncio e legge la descrizione: la conferma solo se c’è davvero, e ti mostra la frase. «64 GB» non viene mai trovato dentro «164 GB».')),
      c('⭐ La fiducia', h('p', {}, 'Ogni offerta ha un punteggio da 0 a 100. Cliccalo per vedere i controlli: corrispondenza, prezzo riletto sul sito del negozio, prezzo rispetto agli altri e allo storico, spedizione, valuta, extra-UE, disponibilità. Nessun controllo cancella un’offerta in silenzio: gli annunci scartati restano visibili con il motivo.')),
      c('🏁 Podio e classifica', h('p', {}, 'Per ogni negozio gareggia la sua offerta migliore (prezzo + spedizione, in euro). Vince chi costa meno. Le frecce ▲▼ mostrano come si è mosso dal controllo precedente. Un nuovo record fa piovere coriandoli.')),
      c('🛡 Le verifiche anti-robot', h('p', {}, 'Se un sito chiede di dimostrare che non sei un robot, il nucleo lo mette da parte, interroga altri siti dello stesso paese e lo riprova più tardi. Non risolve né aggira i CAPTCHA, di proposito.')),
      c('📱 Dal telefono', h('p', {}, 'Impostazioni → Telefono e rete: imposta un codice e attiva l’accesso. Poi apri l’indirizzo del computer (porta 47615) con Tailscale o sul Wi-Fi di casa, e aggiungilo alla schermata Home: diventa un’app.')),
      c('⌨ Scorciatoie', h('ul', {}, h('li', {}, h('kbd', {}, 'Esc'), ' chiude la missione o la finestra aperta'), h('li', {}, h('kbd', {}, 'Tab'), ' passa da un pianeta all’altro'), h('li', {}, h('kbd', {}, '/'), ' porta il cursore sulla console di lancio'))))] };
  }

  // ================================================================ SCELTA DEI SITI (per la console e per modificare una ricerca)
  window.CP.scegliSiti = (corrente0, titolo = 'Su quali siti cerco?') => new Promise((risolvi) => {
    const tutti = CP.siti;
    const base = tutti.filter((s) => !s.sperimentale).map((s) => s.nome);
    const sel = new Set(corrente0 === null || corrente0 === undefined ? base : corrente0);
    const q = h('input', { type: 'search', placeholder: 'Cerca un sito o un paese…', 'aria-label': 'Cerca un sito' });
    const lista = h('div', {});
    const cont = h('span', { class: 'chip' });
    const disegna = () => {
      const l = tutti.filter((s) => (s.etichetta + s.paese_nome).toLowerCase().includes(q.value.toLowerCase()));
      const gruppi = {};
      for (const s of l) (gruppi[s.paese_nome] = gruppi[s.paese_nome] || []).push(s);
      riempi(lista, Object.entries(gruppi).sort(([a], [b]) => (a === 'Italia' ? -1 : b === 'Italia' ? 1 : a.localeCompare(b))).map(([p, ss]) => h('div', { class: 'gruppo-paese' }, h('h3', {}, p),
        h('div', { class: 'sito-scelta-lista' }, ss.map((s) => h('label', {}, h('input', { type: 'checkbox', checked: sel.has(s.nome), onchange: (e) => { if (e.target.checked) sel.add(s.nome); else sel.delete(s.nome); cont.textContent = `${sel.size} scelti`; } }),
          s.etichetta, s.sperimentale ? h('small', { class: 'chip' }, 'sperimentale') : null, s.stato === 'ok' ? h('span', { class: 'stato-dot ok' }) : s.pausa ? h('span', { class: 'stato-dot pausa' }) : null))))));
      cont.textContent = `${sel.size} scelti`;
    };
    const preset = (nome, f) => h('button', { type: 'button', class: 'btn piccolo vetro', onclick: () => { sel.clear(); tutti.filter(f).forEach((s) => sel.add(s.nome)); disegna(); } }, nome);
    q.addEventListener('input', disegna);
    let deciso = false;
    const dlg = $('#finestra');
    CP.finestra(titolo, h('div', { class: 'barra-strumenti' }, q), h('div', { class: 'azioni' }, preset('Tutti', (s) => !s.sperimentale), preset('Principali', (s) => ['google', 'trovaprezzi', 'idealo', 'amazon', 'ebay'].includes(s.nome)),
      preset('Italia', (s) => s.paese === 'it' && !s.sperimentale), preset('Unione Europea', (s) => s.ue && !s.sperimentale), preset('Usato', (s) => s.tipo === 'usato'), preset('Marketplace', (s) => s.tipo === 'marketplace'),
      preset('Comparatori', (s) => s.tipo === 'comparatore'), preset('Quelli che funzionano', (s) => s.stato === 'ok'), preset('Nessuno', () => false), cont), lista,
      h('div', { class: 'azioni' }, h('button', { class: 'btn lancio', onclick: () => { if (!sel.size) { avviso('Scegli almeno un sito.', 'ko'); return; } deciso = true;
        const scelti = [...sel]; dlg.close(); risolvi(scelti.length === base.length && base.every((n) => sel.has(n)) && scelti.every((n) => base.includes(n)) ? null : scelti); } }, 'Usa questa scelta')));
    disegna();
    dlg.addEventListener('close', () => { if (!deciso) risolvi(undefined); }, { once: true });
  });

  // ================================================================ MISSIONE: offerte, analisi, modifica, esportazioni
  const aperti = new Set();
  const fid = (f) => (f >= 75 ? 'alta' : f >= 50 ? 'media' : 'bassa');
  function tabellaOfferte(d) {
    const o = d.offerte || [];
    if (!o.length) return null;
    if (telefono()) {
      return h('div', { class: 'blocco' }, h('h3', {}, `📋 Tutte le offerte valide (${o.length})`), h('div', { class: 'carte' }, o.map((x, i) => {
        const chiave = x.url + x.fonte;
        return h('article', { class: 'carta' },
          h('div', { class: 'carta-testa' }, h('span', {}, h('b', { class: 'nome' }, `${i + 1}. `), link(x, x.negozio)), h('span', { class: 'prezzo-c' }, soldi(x.totale))),
          h('span', { class: 'titolo-c' }, x.titolo.slice(0, 90)),
          h('div', { class: 'chips' }, x.condizione && x.condizione !== 'nuovo' ? h('span', { class: 'chip' }, x.condizione) : null, x.extra_ue ? h('span', { class: 'chip' }, 'extra-UE') : null, x.verificata ? h('span', { class: 'chip ok' }, 'prezzo verificato') : null,
            x.frase ? h('span', { class: 'chip ok' }, 'descrizione ✓') : null, x.spedizione === 0 ? h('span', { class: 'chip' }, 'spedizione gratis') : x.spedizione ? h('span', { class: 'chip' }, `+${soldi(x.spedizione)} spedizione`) : null,
            x.importazione ? h('span', { class: 'chip' }, `+${soldi(x.importazione)} IVA/dazi`) : null),
          x.fiducia === null || x.fiducia === undefined ? null : h('div', { class: 'carta-azioni' }, h('button', { class: `fiducia ${fid(x.fiducia)}`, type: 'button', 'aria-expanded': String(aperti.has(chiave)),
            onclick: () => { if (aperti.has(chiave)) aperti.delete(chiave); else aperti.add(chiave); CP.apriMissione(d.id); } }, x.fiducia), h('small', {}, 'fiducia: tocca per i controlli')),
          aperti.has(chiave) ? h('ul', { class: 'controlli-lista' }, (x.controlli || []).map((c) => h('li', {}, h('b', { class: c.esito }, c.esito === 'ok' ? '✓' : c.esito === 'ko' ? '✕' : '!'), h('div', {}, h('b', {}, c.nome), h('span', {}, c.dettaglio))))) : null);
      })));
    }
    const righe = [];
    o.forEach((x, i) => {
      const chiave = x.url + x.fonte;
      righe.push(h('tr', {}, h('td', { class: 'num' }, i + 1), h('td', {}, link(x, x.negozio), h('br'), h('small', {}, x.etichetta)), h('td', { title: x.titolo }, x.titolo.slice(0, 70) + (x.titolo.length > 70 ? '…' : ''),
        h('div', { class: 'chips' }, x.condizione && x.condizione !== 'nuovo' ? h('span', { class: 'chip' }, x.condizione) : null, x.extra_ue ? h('span', { class: 'chip' }, 'extra-UE') : null, x.verificata ? h('span', { class: 'chip ok' }, 'prezzo verificato') : null,
          x.frase ? h('span', { class: 'chip ok', title: x.frase }, 'descrizione ✓') : null)),
        h('td', { class: 'num' }, soldi(x.prezzo), x.prezzo_orig ? h('div', {}, h('small', {}, `${x.prezzo_orig} ${x.valuta}`)) : null), h('td', { class: 'num' }, x.spedizione === null || x.spedizione === undefined ? '—' : x.spedizione === 0 ? 'gratis' : soldi(x.spedizione)),
        h('td', { class: 'num' }, h('b', {}, soldi(x.totale)), x.importazione ? h('div', {}, h('small', {}, `+${soldi(x.importazione)} IVA/dazi`)) : null),
        h('td', { class: 'num' }, x.fiducia === null || x.fiducia === undefined ? '—' : h('button', { class: `fiducia ${fid(x.fiducia)}`, type: 'button', 'aria-expanded': String(aperti.has(chiave)), title: 'Mostra i controlli fatti su questa offerta',
          onclick: () => { if (aperti.has(chiave)) aperti.delete(chiave); else aperti.add(chiave); CP.apriMissione(d.id); } }, x.fiducia))));
      if (aperti.has(chiave)) righe.push(h('tr', {}, h('td', { colspan: 7 }, h('ul', { class: 'controlli-lista' }, (x.controlli || []).map((c) => h('li', {}, h('b', { class: c.esito }, c.esito === 'ok' ? '✓' : c.esito === 'ko' ? '✕' : '!'), h('div', {}, h('b', {}, c.nome), h('span', {}, c.dettaglio))))))));
    });
    return h('div', { class: 'blocco' }, h('h3', {}, `📋 Tutte le offerte valide dell’ultimo controllo (${o.length})`), h('div', { class: 'tab-box' }, h('table', { class: 'tab' },
      h('thead', {}, h('tr', {}, ['#', 'Negozio', 'Prodotto', 'Prezzo', 'Spedizione', 'Totale', 'Fiducia'].map((t, i) => h('th', { class: i > 2 ? 'num' : '' }, t)))), h('tbody', {}, righe))));
  }
  async function bloccoAnalisi(d, box) {
    let s; try { s = await api(`/api/ricerca/${d.id}/statistiche`); } catch { return; }
    if (!s.query || !box.isConnected) return;
    riempi(box, h('h3', {}, '🧠 Analisi'), h('div', { class: 'consiglio ' + s.consiglio.tipo }, h('span', {}, { compra: '🟢', aspetta: '🟠', neutro: '⚪', attesa: '⏳' }[s.consiglio.tipo]),
      h('div', {}, h('b', {}, { compra: 'Conviene comprare', aspetta: 'Conviene aspettare', neutro: 'Nessun segnale forte', attesa: 'Poco da dire per ora' }[s.consiglio.tipo]), h('div', {}, s.consiglio.testo))),
      s.tendenza ? h('p', { class: 'nota' }, `Tendenza: ${s.tendenza.pct_settimana > 0 ? '+' : ''}${s.tendenza.pct_settimana}% a settimana · previsione indicativa a 7 giorni ${soldi(s.tendenza.previsione_7g)}.`) : null,
      grafico(s.serie), h('h3', {}, 'Come sono distribuiti i prezzi'), istogramma(s.distribuzione),
      h('p', { class: 'nota' }, s.volatilita !== null ? `Volatilità ${pct.format(s.volatilita)}% · ` : '', s.mediana ? `prezzo tipico ${soldi(s.mediana)}` : '', s.fasce ? ` · di solito costa meno: ${s.fasce[0].nome}` : ''));
  }
  function dialogoFiltri(d) {
    const f = d.filtri;
    const sel = (opz, v) => h('select', {}, opz.map(([val, t]) => h('option', { value: val, selected: val === v }, t)));
    const cond = sel([['tutte', 'Tutte'], ['nuovo', 'Nuovo'], ['usato', 'Usato'], ['ricondizionato', 'Ricondizionato']], f.condizione), area = sel([['mondo', 'Tutto il mondo'], ['ue', 'Unione Europea'], ['it', 'Solo Italia']], f.area);
    const extra = sel([['con_stima', 'Con stima IVA e dazi'], ['includi', 'Senza stima'], ['escludi', 'Escludi']], f.extra_ue);
    const inp = (v, ph, tipo = 'text') => h('input', { type: tipo, class: 'campo-testo', value: v ?? '', placeholder: ph });
    const pmin = inp(f.prezzo_min, '€'), sped = inp(f.spedizione_max, '€ (0 = gratis)'), fidu = inp(f.fiducia_min || '', '0-100', 'number'), inc = inp((f.includi || []).join(', '), 'parole obbligatorie'), esc = inp((f.escludi || []).join(', '), 'parole da escludere');
    const ck = (v, t) => { const i = h('input', { type: 'checkbox', checked: v }); return [i, h('label', { class: 'spunta' }, i, t)]; };
    const [iE, lE] = ck(f.esatta, ' Ricerca esatta: il prodotto nel titolo'), [iD, lD] = ck(f.descrizione, ' Specifiche anche nella descrizione'), [iS, lS] = ck(f.solo_disponibili, ' Solo disponibili');
    const campo = (t, el) => h('label', { class: 'campo' }, h('small', {}, t), el);
    CP.finestra('Filtri di questa ricerca', h('div', { class: 'rotta' }, campo('Prezzo minimo', pmin), campo('Spedizione al massimo', sped), campo('Fiducia minima', fidu), campo('Condizione', cond), campo('Zona', area), campo('Negozi extra-UE', extra),
      h('div', { class: 'largo' }, campo('Parole obbligatorie', inc)), h('div', { class: 'largo' }, campo('Escludi parole', esc)), lE, lD, lS),
      h('div', { class: 'azioni' }, h('button', { class: 'btn lancio', onclick: (e) => attivo(e.currentTarget, async () => {
        await api(`/api/ricerca/${d.id}/modifica`, { metodo: 'POST', corpo: { filtri: { prezzo_min: pmin.value, spedizione_max: sped.value, fiducia_min: fidu.value || 0, condizione: cond.value, area: area.value, extra_ue: extra.value,
          includi: inc.value, escludi: esc.value, esatta: iE.checked, descrizione: iD.checked, solo_disponibili: iS.checked } } });
        $('#finestra').close(); avviso('Filtri aggiornati: valgono dal prossimo controllo.'); CP.apriMissione(d.id); }) }, 'Salva i filtri')));
  }
  function dialogoModifica(d) {
    const pm = h('input', { class: 'campo-testo', value: d.prezzo_max ?? '', placeholder: '€ (vuoto = nessun avviso)', inputmode: 'decimal', 'aria-label': 'Avvisami sotto' });
    const og = h('select', { 'aria-label': 'Frequenza' }, [1, 3, 6, 12, 24].map((v) => h('option', { value: v, selected: v === d.ogni_ore }, v === 1 ? 'Ogni ora' : `Ogni ${v} ore`)));
    const es = h('select', { 'aria-label': 'Allunga la durata' }, [[0, 'Non cambiare la durata'], [7, 'Allunga di 7 giorni'], [14, 'Allunga di 14 giorni'], [30, 'Allunga di 30 giorni'], [60, 'Allunga di 60 giorni']].map(([v, t]) => h('option', { value: v }, t)));
    CP.finestra('Modifica la ricerca', h('div', { class: 'rotta' }, h('label', { class: 'campo' }, h('small', {}, 'Avvisami sotto'), pm), h('label', { class: 'campo' }, h('small', {}, 'Controlla'), og), h('label', { class: 'campo' }, h('small', {}, 'Durata'), es)),
      h('p', { class: 'nota' }, `Scade il ${giorno.format(new Date(d.scadenza))} · ${d.fonti.length} siti · ${d.filtri_testo.length ? d.filtri_testo.join(', ') : 'nessun filtro particolare'}`),
      h('div', { class: 'azioni' }, h('button', { class: 'btn lancio', onclick: (e) => attivo(e.currentTarget, async () => {
        const corpo = { prezzo_max: pm.value.trim() || null, ogni_ore: Number(og.value) }; if (Number(es.value)) corpo.estendi_giorni = Number(es.value);
        await api(`/api/ricerca/${d.id}/modifica`, { metodo: 'POST', corpo }); $('#finestra').close(); avviso('Ricerca aggiornata.'); CP.carica(true); CP.apriMissione(d.id); }) }, 'Salva'),
        h('button', { class: 'btn vetro', onclick: async () => { $('#finestra').close(); const s = await CP.scegliSiti(d.fonti, 'Su quali siti cerca questa ricerca?'); if (s === undefined) return;
          await api(`/api/ricerca/${d.id}/modifica`, { metodo: 'POST', corpo: { fonti: s === null ? CP.siti.filter((x) => !x.sperimentale).map((x) => x.nome) : s } }); avviso('Siti aggiornati.'); CP.apriMissione(d.id); } }, 'Cambia i siti…'),
        h('button', { class: 'btn vetro', onclick: () => { $('#finestra').close(); dialogoFiltri(d); } }, 'Cambia i filtri…')));
  }
  CP.arricchisciMissione = (d, sez) => {
    const azioni = sez.querySelector('.azioni');
    if (azioni) azioni.append(h('button', { class: 'btn piccolo', onclick: () => dialogoModifica(d) }, '✎ Modifica'), h('a', { class: 'btn piccolo', href: `/api/ricerca/${d.id}/excel`, title: 'Esporta in Excel' }, '⇩ Excel'),
      h('a', { class: 'btn piccolo', href: `/api/ricerca/${d.id}/csv` }, '⇩ CSV'), h('button', { class: 'btn piccolo', onclick: async () => { const r = await api(`/api/ricerca/${d.id}/duplica`, { metodo: 'POST', corpo: {} }); avviso('Duplicata: parte subito.'); CP.carica(true); CP.apriMissione(r.id); } }, '⧉ Duplica'));
    const chips = sez.querySelector('.chips');
    if (chips && d.filtri_testo.length) chips.append(...d.filtri_testo.map((t) => h('span', { class: 'chip' }, t)));
    const t = tabellaOfferte(d); if (t) sez.append(t);
    const analisi = h('div', { class: 'blocco' }); sez.append(analisi); bloccoAnalisi(d, analisi);
  };

  // ================================================================ avvio
  const SCHERMATE = { vetrina, ricerche, statistiche, medagliere, siti: sitiSchermata, verifiche, archivio, impostazioni, guida };
  if (!document.querySelector('meta[name="cp-accesso"]').content) {
    window.addEventListener('popstate', rotta);
    window.addEventListener('hashchange', rotta);
    $('#apri-menu').addEventListener('click', (e) => { const aperto = $('#dock').classList.toggle('aperto'); e.currentTarget.setAttribute('aria-expanded', String(aperto)); });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && corrente && !$('#finestra').open) location.hash = '#/';
      if (e.key === '/' && !['INPUT', 'SELECT', 'TEXTAREA'].includes(document.activeElement.tagName)) { e.preventDefault(); if (location.hash && location.hash !== '#/') location.hash = '#/'; $('#prodotto').focus(); }
    });
    CP.eventiExtra.push((e) => { if (corrente === 'verifiche' && ['sito_fine', 'sostituti'].includes(e.tipo)) ridisegna(); if (corrente === 'vetrina' && e.tipo === 'giro_fine') ridisegna(); });
    setTimeout(rotta, 0);
    setInterval(async () => { try { const d = await api('/api/siti'); const n = d.siti.filter((s) => s.pausa).length; const b = $('#conta-verifiche'); b.hidden = !n; b.textContent = n; } catch { /* riprova */ } }, 30000);
  }
})();
