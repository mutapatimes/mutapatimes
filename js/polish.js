/* Site-wide polish: loading line, photo fade-in, curly quotes. */
(function () {
  var calm = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Loading line on same-site navigation
  var bar = document.createElement('div');
  bar.className = 'pl-bar';
  bar.setAttribute('aria-hidden', 'true');
  document.body.appendChild(bar);
  var timer = null;
  function reset() { clearTimeout(timer); bar.className = 'pl-bar'; }
  document.addEventListener('click', function (e) {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var a = e.target.closest && e.target.closest('a[href]');
    if (!a || a.target === '_blank' || a.hasAttribute('download')) return;
    var url;
    try { url = new URL(a.href, location.href); } catch (_) { return; }
    if (url.origin !== location.origin || (url.pathname === location.pathname && url.hash)) return;
    clearTimeout(timer);
    timer = setTimeout(function () { bar.className = 'pl-bar is-on'; }, 120);
  });
  window.addEventListener('pageshow', reset);
  window.addEventListener('pagehide', function () {
    if (bar.className.indexOf('is-on') > -1) bar.className = 'pl-bar is-done';
  });

  // Photos fade in once loaded
  if (!calm) {
    var imgs = document.querySelectorAll('main img, article img, .paper img, .front-lead img');
    for (var i = 0; i < imgs.length; i++) {
      var img = imgs[i];
      if (img.complete || (img.width && img.width < 120)) continue;
      img.classList.add('pl-img');
      var done = (function (el) { return function () { el.classList.add('is-in'); }; })(img);
      img.addEventListener('load', done, { once: true });
      img.addEventListener('error', done, { once: true });
    }
  }

  // Curly quotes in headlines and article text
  var OPEN = /[\s(\[\u2014\u2013-]/;
  function curl(s, prev) {
    var out = '';
    for (var k = 0; k < s.length; k++) {
      var ch = s[k], before = k ? s[k - 1] : prev;
      var opens = OPEN.test(before);
      if (ch === '"') out += opens ? '\u201C' : '\u201D';
      else if (ch === "'") out += (opens && !/^\d\d?s\b/.test(s.slice(k + 1))) ? '\u2018' : '\u2019';
      else out += ch;
    }
    return out;
  }
  var scope = document.querySelectorAll('h1, h2, h3, h4, .article-body p, .article-body li, .article-body blockquote, figcaption, .summary, .dek');
  for (var j = 0; j < scope.length; j++) {
    var el = scope[j];
    if (el.closest('code, pre, script, style, textarea, [contenteditable]')) continue;
    var walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, null);
    var n, prev = ' ';
    while ((n = walk.nextNode())) {
      var v = n.nodeValue;
      if ((v.indexOf('"') > -1 || v.indexOf("'") > -1) && !n.parentNode.closest('code, pre')) {
        n.nodeValue = curl(v, prev);
      }
      if (v.length) prev = v[v.length - 1];
    }
  }

  // Carousel arrows
  var cars = document.querySelectorAll('.ed-carousel .ed-media');
  for (var c = 0; c < cars.length; c++) (function (track) {
    var nav = document.createElement('div');
    nav.className = 'ed-carousel-nav';
    nav.innerHTML = '<button type="button" aria-label="Previous">\u2190</button><button type="button" aria-label="Next">\u2192</button>';
    track.parentNode.insertBefore(nav, track.nextSibling);
    var prev = nav.children[0], next = nav.children[1];
    function step(d) { track.scrollBy({ left: d * track.clientWidth * 0.8, behavior: calm ? 'auto' : 'smooth' }); }
    function sync() {
      prev.disabled = track.scrollLeft < 4;
      next.disabled = track.scrollLeft + track.clientWidth > track.scrollWidth - 4;
    }
    prev.onclick = function () { step(-1); };
    next.onclick = function () { step(1); };
    track.addEventListener('scroll', sync, { passive: true });
    window.addEventListener('load', sync);
    var ims = track.querySelectorAll('img');
    for (var q = 0; q < ims.length; q++) ims[q].addEventListener('load', sync);
    sync();
  })(cars[c]);
})();
