(() => {
  const slug = location.pathname.match(/^\/articles\/([\w-]+)\.html$/)?.[1];
  if (!slug || navigator.webdriver || navigator.doNotTrack === '1' || navigator.globalPrivacyControl) return;
  const key = 'mt-read:' + slug;
  try { if (sessionStorage.getItem(key)) return; } catch { return; }
  let remaining = 15000, start, timer, interacted = false;
  const listeners = new AbortController();
  function count() {
    if (document.hidden || !interacted || remaining > 0) return;
    listeners.abort();
    try {
      if (sessionStorage.getItem(key)) return;
      sessionStorage.setItem(key, '1');
    } catch { return; }
    fetch('https://mosimarket.com/api/v1/mutapa/most-read', {
      method:'POST', body:slug, credentials:'omit', referrerPolicy:'no-referrer', keepalive:true
    }).catch(() => {});
  }
  function visibility() {
    clearTimeout(timer);
    if (document.hidden) {
      if (start != null) remaining -= performance.now() - start;
      start = null;
    } else {
      start = performance.now();
      timer = setTimeout(() => { remaining = 0; count(); }, Math.max(0, remaining));
    }
  }
  const options = {passive:true, signal:listeners.signal};
  for (const name of ['wheel','touchmove','pointerdown','keydown']) {
    addEventListener(name, e => {
      if (e.isTrusted && !document.hidden) { interacted = true; count(); }
    }, options);
  }
  document.addEventListener('visibilitychange', visibility, options);
  visibility();
})();
