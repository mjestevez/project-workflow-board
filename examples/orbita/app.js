(() => {
  const duration = 25 * 60 * 1000;
  const time = document.querySelector('[data-testid="temporizador.sesion.tiempo"]');
  const primary = document.querySelector('[data-testid="temporizador.controles.principal"]');
  const reset = document.querySelector('[data-testid="temporizador.controles.reiniciar"]');
  const status = document.querySelector('#status');
  const progress = document.querySelector('.orbit-progress');
  const moon = document.querySelector('.moon-position');
  let state = 'ready';
  let remaining = duration;
  let deadline = 0;
  let interval = null;

  function stopUpdates() { if (interval !== null) clearInterval(interval); interval = null; }
  function updateRemaining() { if (state === 'running') remaining = Math.max(0, deadline - performance.now()); }
  function render() {
    const seconds = Math.ceil(remaining / 1000);
    const minutes = Math.floor(seconds / 60);
    const remainder = seconds % 60;
    time.textContent = `${String(minutes).padStart(2, '0')}:${String(remainder).padStart(2, '0')}`;
    time.setAttribute('aria-label', `Tiempo restante: ${minutes} minutos y ${remainder} segundos`);
    const ratio = remaining / duration;
    progress.style.strokeDashoffset = String(100 * (1 - ratio));
    moon.style.transform = `rotate(${360 * (1 - ratio)}deg)`;
    primary.hidden = state === 'complete';
    primary.textContent = { ready: 'Iniciar', running: 'Pausar', paused: 'Continuar', complete: '' }[state];
    status.textContent = { ready: 'Listo para empezar', running: 'Sesión en marcha', paused: 'Sesión pausada', complete: 'Sesión completada' }[state];
    status.classList.toggle('complete', state === 'complete');
    if (state === 'complete') status.dataset.testid = 'temporizador.sesion.completada';
    else delete status.dataset.testid;
  }
  function tick() {
    updateRemaining();
    if (remaining <= 0) { remaining = 0; state = 'complete'; stopUpdates(); }
    render();
  }
  primary.addEventListener('click', () => {
    if (state === 'running') {
      updateRemaining();
      if (remaining <= 0) { remaining = 0; state = 'complete'; }
      else state = 'paused';
      stopUpdates();
    } else if (state === 'ready' || state === 'paused') {
      state = 'running'; deadline = performance.now() + remaining;
      stopUpdates(); interval = setInterval(tick, 200);
    }
    render();
  });
  reset.addEventListener('click', () => { stopUpdates(); remaining = duration; state = 'ready'; render(); });
  render();
})();
