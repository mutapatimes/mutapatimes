/* Match states from the kick-off time: countdown, live, finished. */
(() => {
  const items = Array.from(document.querySelectorAll('[data-start]'));
  if (!items.length) return;
  const span = ms => {
    const m = Math.max(1, Math.round(ms / 60000)), h = Math.floor(m / 60), d = Math.floor(h / 24);
    if (d >= 2) return d + ' days';
    if (h >= 1) return h + 'h ' + String(m % 60).padStart(2, '0') + 'm';
    return m + 'm';
  };
  function tick() {
    const now = Date.now();
    for (const el of items) {
      const start = Date.parse(el.dataset.start), end = Date.parse(el.dataset.end);
      const out = el.querySelector('.mtstate');
      const strip = el.classList.contains('mtsport-strip');
      let text = '', live = false;
      if (now < start) text = start - now < 7 * 864e5 ? 'Starts in ' + span(start - now) : '';
      else if (now < end) { text = 'Live'; live = true; }
      else if (!('done' in el.dataset)) text = 'Finished';
      if (strip) {
        const hours = Number(el.dataset.window || 36) * 36e5;
        el.hidden = now < start - hours || now > end + 18 * 36e5;
        if ('done' in el.dataset) continue;
      }
      if (out) {
        out.textContent = text;
        out.classList.toggle('live', live);
      }
      el.classList.toggle('is-live', live);
    }
  }
  tick();
  setInterval(tick, 30000);
})();
