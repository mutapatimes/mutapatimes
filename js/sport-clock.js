/* Match states from the kick-off time: countdown, live, finished. */
(() => {
  const items = Array.from(document.querySelectorAll('[data-start]'));
  const counts = Array.from(document.querySelectorAll('[data-until]'));
  const clocks = Array.from(document.querySelectorAll('[data-count]'));
  if (!items.length && !counts.length && !clocks.length) return;
  const today = () => new Date(new Date().toLocaleString('en-US', { timeZone: 'Africa/Harare' }));
  const span = ms => {
    const m = Math.max(1, Math.round(ms / 60000)), h = Math.floor(m / 60), d = Math.floor(h / 24);
    if (d >= 2) return d + ' days';
    if (h >= 1) return h + 'h ' + String(m % 60).padStart(2, '0') + 'm';
    return m + 'm';
  };
  function tick() {
    const now = Date.now();
    const t = today(); t.setHours(0, 0, 0, 0);
    for (const el of counts) {
      const [y, m, d] = el.dataset.until.split('-').map(Number);
      const n = Math.round((new Date(y, m - 1, d) - t) / 864e5);
      const b = el.querySelector('b');
      if (b && n >= 0) b.textContent = n;
      const s = el.querySelector('b + small');
      if (s) s.textContent = n === 1 ? 'day' : 'days';
    }
    for (const el of clocks) {
      const left = Date.parse(el.dataset.count) - now;
      el.hidden = left <= 0;
      if (left <= 0) continue;
      const m = Math.floor(left / 6e4), parts = [Math.floor(m / 1440), Math.floor(m / 60) % 24, m % 60];
      el.querySelectorAll('b').forEach((b, i) => { b.textContent = parts[i]; });
      el.querySelectorAll('small').forEach((s, i) => { s.textContent = ['day', 'hour', 'minute'][i] + (parts[i] === 1 ? '' : 's'); });
    }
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
