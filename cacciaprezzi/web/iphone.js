/* CacciaPrezzi · Cosmo — comportamento per iPhone: barra a schede, fogli dal basso (Nuova ricerca, Altro), gesto «tira giù per chiudere».
   Non fa niente su schermi larghi: lì resta il menu laterale. */
'use strict';
(() => {
  const CP = window.CP;
  if (!CP || document.querySelector('meta[name="cp-accesso"]').content) return;
  const { $ } = CP;
  const telefono = window.matchMedia('(max-width: 700px)');
  if (navigator.standalone || window.matchMedia('(display-mode: standalone)').matches) document.documentElement.classList.add('standalone');
  if (new URLSearchParams(location.search).get('sim') === 'iphone') document.documentElement.dataset.sim = 'iphone';   // per le anteprime: simula notch e barra di Home

  // ---------------------------------------------------------------- scheda attiva
  function schedaAttiva() {
    const nome = location.hash.replace(/^#\/?/, '').split('/')[0] || 'universo';
    const t = nome === 'pianeta' ? 'universo' : ['universo', 'vetrina', 'ricerche'].includes(nome) ? nome : 'altro';
    for (const el of document.querySelectorAll('#tabbar [data-t]')) { if (el.dataset.t === t && t !== 'altro') el.setAttribute('aria-current', 'page'); else el.removeAttribute('aria-current'); }
  }
  window.addEventListener('popstate', schedaAttiva); window.addEventListener('hashchange', schedaAttiva); schedaAttiva();

  // ---------------------------------------------------------------- fogli dal basso
  const velo = $('#velo');
  const aperti = new Set();
  function apri(foglio) {
    if (!telefono.matches) return;
    foglio.hidden = false;
    requestAnimationFrame(() => foglio.classList.add('aperto'));
    aperti.add(foglio); velo.hidden = false;
  }
  function chiudi(foglio) {
    foglio.classList.remove('aperto'); foglio.style.transform = ''; foglio.style.transition = '';
    aperti.delete(foglio);
    if (!aperti.size) velo.hidden = true;
    if (foglio.id === 'altro') { setTimeout(() => { if (!foglio.classList.contains('aperto')) foglio.hidden = true; }, 400); $('#tab-altro').setAttribute('aria-expanded', 'false'); }
  }
  const chiudiTutti = () => [...aperti].forEach(chiudi);
  velo.addEventListener('click', chiudiTutti);
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') chiudiTutti(); });

  $('#tab-nuova').addEventListener('click', () => {
    if (aperti.has($('#console'))) return;
    chiudiTutti();
    $('#rotta').hidden = false;                       // sul telefono tutti i filtri sono già visibili nel foglio
    apri($('#console'));
    $('#prodotto').focus({ preventScroll: true });    // dentro al tocco: così iOS apre subito la tastiera
  });
  $('#chiudi-console').addEventListener('click', () => chiudi($('#console')));
  $('#tab-altro').addEventListener('click', (e) => {
    if (aperti.has($('#altro'))) { chiudi($('#altro')); return; }
    chiudiTutti(); apri($('#altro')); e.currentTarget.setAttribute('aria-expanded', 'true');
  });
  $('#chiudi-altro').addEventListener('click', () => chiudi($('#altro')));
  $('#altro').addEventListener('click', (e) => { if (e.target.closest('a')) chiudi($('#altro')); });
  // quando la missione si apre (dopo un lancio o un tocco su un pianeta) i fogli si chiudono
  new MutationObserver(() => { if (!$('#missione').hidden) chiudiTutti(); }).observe($('#missione'), { attributes: true, attributeFilter: ['hidden'] });
  new MutationObserver(() => { if (!$('#schermata').hidden) chiudiTutti(); }).observe($('#schermata'), { attributes: true, attributeFilter: ['hidden'] });

  // ---------------------------------------------------------------- «tira giù per chiudere»
  function tiraGiu(contenitore, maniglia, chiudiFn) {
    let y0 = null, dy = 0;
    contenitore.addEventListener('touchstart', (e) => {
      const m = e.target.closest(maniglia);
      if (!m || !telefono.matches) { y0 = null; return; }
      y0 = e.touches[0].clientY; dy = 0; contenitore.style.transition = 'none';
    }, { passive: true });
    contenitore.addEventListener('touchmove', (e) => {
      if (y0 === null) return;
      dy = Math.max(0, e.touches[0].clientY - y0);
      contenitore.style.transform = `translateY(${dy}px)`;
    }, { passive: true });
    const fine = () => {
      if (y0 === null) return;
      const sopra = dy > 110;
      y0 = null; contenitore.style.transition = '';
      if (sopra) { contenitore.style.transform = 'translateY(105%)'; setTimeout(() => { contenitore.style.transform = ''; chiudiFn(); }, 220); }
      else contenitore.style.transform = '';
    };
    contenitore.addEventListener('touchend', fine); contenitore.addEventListener('touchcancel', fine);
  }
  tiraGiu($('#console'), '.sheet-testa', () => chiudi($('#console')));
  tiraGiu($('#altro'), '.sheet-testa', () => chiudi($('#altro')));
  tiraGiu($('#missione'), '.mis-testa', () => CP.chiudiMissione());
  tiraGiu($('#finestra'), '.fin-testa', () => $('#finestra').close());

  // ---------------------------------------------------------------- piccoli accorgimenti iOS
  document.addEventListener('gesturestart', (e) => e.preventDefault());                       // niente zoom a pizzico: l'app ha già il suo ingrandimento (Impostazioni → Aspetto)
  // il numero di siti in pausa compare anche sulla scheda «Altro»
  setInterval(() => { const n = $('#conta-verifiche'); const t = $('#conta-verifiche-t'); if (n && t) { t.hidden = n.hidden; t.textContent = n.textContent; } }, 2000);
  telefono.addEventListener('change', () => { chiudiTutti(); $('#console').style.transform = ''; });
})();
