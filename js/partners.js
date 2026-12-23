/*
 * Partner ads (CJ). Reads /data/ads.json (built by scripts/build_cj_ads.py
 * from the CJ export) and places a small number of labelled units:
 *
 *   Articles   header leaderboard (desktop), gallery card after paragraph 4,
 *              parallax interlude in long reads, sticky margin rail on wide
 *              screens, and a closing unit before "More to read" (a Booking.com
 *              search widget on travel stories).
 *   Home       parallax billboard after the lead, sidebar half-page,
 *              leaderboard before the footer.
 *   Travel     /flights, /airports, /diaspora, Victoria Falls: Booking.com
 *              widget and a panorama band.
 *
 * Each unit says "Partner" and "Presented by {Brand}". Units never carry
 * editorial labels. One brand per page; brand chosen first (weighted by page
 * context), then a creative within it. Travel and family brands stay off
 * sensitive stories. Clicks carry ?sid={slot}-{page} for CJ reporting and
 * fire GA4 partner_view / partner_click events.
 */
(function () {
  'use strict';
  if (document.querySelector('.article-partner-line')) return;
  if (window.__mtPartners) return;
  window.__mtPartners = true;

  var W = window, D = document;
  var path = location.pathname.replace(/index\.html$/, '');
  var reduce = W.matchMedia && W.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var vw = function () { return W.innerWidth || D.documentElement.clientWidth || 0; };

  var article = D.querySelector('article.article-full .article-body');
  var isHome = /^\/(za\/|uk\/|us\/)?$/.test(path) && D.getElementById('main-stories');
  var travelFront = /^\/(flights|airports|diaspora|victoria-falls-news)/.test(path);
  if (!article && !isHome && !travelFront) return;

  var pageKey = article ? 'article' : isHome ? 'home' : path.split('/')[1].replace(/\.html$/, '');

  // ── Context ────────────────────────────────────────────────────────
  var title = (D.querySelector('h1') || {}).textContent || D.title || '';
  var lede = '';
  if (article) {
    var ps = article.querySelectorAll('p');
    for (var i = 0; i < ps.length && i < 6; i++) lede += ' ' + ps[i].textContent;
  }
  var text = (title + ' ' + lede + ' ' + path).toLowerCase();

  var ctx = {
    travel: travelFront || /travel|tourism|touris|flight|airline|airport|hotel|resort|safari|lodge|holiday|victoria falls|kariba|hwange|nyanga|diaspora|visa|passport|london|paris|dubai/.test(text),
    tech: /tech|digital|internet|cyber|hack|data|software|app\b|online|mobile money|ecocash|starlink|telecom|econet|netone|ai\b/.test(text),
    business: /bank|market|zse|vfex|economy|business|invest|shares|company|profit|inflation|currency|zig|fx|rbz|budget|tax/.test(text),
    home: /home|house|property|housing|appliance/.test(text),
    family: /school|child|children|parent|family|student/.test(text)
  };
  var sensitive = /\b(killed|kills|death|deaths|dead|died|dies|murder|crash|accident|flood|cholera|outbreak|disaster|funeral|rape|abuse|shooting|suicide|war|attack|tragedy|drown)/.test((title + ' ' + lede).toLowerCase());

  var DESTS = ['Victoria Falls', 'Harare', 'Bulawayo', 'Hwange', 'Kariba', 'Mutare', 'Nyanga',
               'Cape Town', 'Johannesburg', 'London', 'Paris', 'Dubai', 'New York', 'Manchester'];
  function destination() {
    var hay = title + ' ' + lede + ' ' + path.replace(/[-/]/g, ' ');
    for (var i = 0; i < DESTS.length; i++) {
      if (new RegExp(DESTS[i].replace(' ', '[ -]'), 'i').test(hay)) return DESTS[i];
    }
    return travelFront ? 'Victoria Falls' : null;
  }

  // ── Inventory ──────────────────────────────────────────────────────
  var DATA = null, used = {}, solo = null;

  function brandAllowed(key) {
    if (used[key]) return false;
    var p = DATA.partners[key];
    if (!p) return false;
    if (sensitive && p.ctx && (p.ctx.indexOf('travel') > -1 || p.ctx.indexOf('family') > -1)) return false;
    return true;
  }
  // Same as brandAllowed, but a brand may appear twice.
  function brandAllowed2(key) {
    var p = DATA.partners[key];
    return !(sensitive && p.ctx && (p.ctx.indexOf('travel') > -1 || p.ctx.indexOf('family') > -1));
  }
  function brandWeight(key) {
    var p = DATA.partners[key], w = 1;
    (p.ctx || []).forEach(function (c) { if (ctx[c]) w = 4; });
    return w * (p.boost || 1);
  }
  function pickWeighted(list, wf) {
    var total = 0, i;
    for (i = 0; i < list.length; i++) total += wf(list[i]);
    var r = Math.random() * total;
    for (i = 0; i < list.length; i++) { r -= wf(list[i]); if (r <= 0) return list[i]; }
    return list[list.length - 1];
  }
  // slots: ordered preference, e.g. ['halfpage','skyscraper']
  var usedUnit = {};
  function pick(slots, opts) {
    opts = opts || {};
    for (var s = 0; s < slots.length; s++) {
      var pool = DATA.units.filter(function (u) {
        if (u.slot !== slots[s] || usedUnit[u.id]) return false;
        if (opts.brand) return u.p === opts.brand;
        // Single-brand page: every slot shows the same partner, never the same creative twice.
        if (solo) return u.p === solo;
        return (opts.repeat ? (DATA.partners[u.p] && brandAllowed2(u.p)) : brandAllowed(u.p)) &&
          (!opts.brands || opts.brands.indexOf(u.p) > -1);
      });
      if (!pool.length) continue;
      var brands = {};
      pool.forEach(function (u) { (brands[u.p] = brands[u.p] || []).push(u); });
      var key = pickWeighted(Object.keys(brands), brandWeight);
      var unit = pickWeighted(brands[key], function (u) { return u.wt || 1; });
      used[key] = true;
      usedUnit[unit.id] = true;
      return unit;
    }
    return null;
  }

  // ── Tracking ───────────────────────────────────────────────────────
  function ga(name, u, slot) {
    if (typeof W.gtag !== 'function') return;
    W.gtag('event', name, {
      partner: DATA.partners[u.p].name, link_id: u.id, slot: slot, page_type: pageKey
    });
  }
  var viewObs = 'IntersectionObserver' in W ? new IntersectionObserver(function (entries) {
    entries.forEach(function (e) {
      var el = e.target;
      if (e.isIntersecting) {
        el.__t = setTimeout(function () {
          viewObs.unobserve(el);
          ga('partner_view', el.__unit, el.__slot);
        }, 1000);
      } else if (el.__t) { clearTimeout(el.__t); }
    });
  }, { threshold: 0.5 }) : null;

  function withSid(href, slot) {
    return href + (href.indexOf('?') === -1 ? '?' : '&') + 'sid=' + encodeURIComponent(slot + '-' + pageKey);
  }

  // ── Building blocks ────────────────────────────────────────────────
  function el(tag, cls, html) {
    var n = D.createElement(tag);
    if (cls) n.className = cls;
    if (html != null) n.innerHTML = html;
    return n;
  }
  function label() { return el('p', 'mtp-label', '<span>Partner</span>'); }
  function byline(u) {
    var p = el('p', 'mtp-by');
    p.innerHTML = 'Presented by <span></span>';
    p.lastChild.textContent = DATA.partners[u.p].name;
    return p;
  }

  // A creative at a capped display width, with its box reserved up front.
  // Removes an ad whose image fails, including a load that ends with no
  // pixels (a blocked or empty image fires no error in some browsers).
  function guard(img, node) {
    var gone = false;
    var drop = function () { if (!gone) { gone = true; node.remove(); } };
    img.addEventListener('error', drop);
    img.addEventListener('load', function () { if (!img.naturalWidth) drop(); else gone = true; });
    (function check(n) {
      setTimeout(function () {
        if (gone || !node.isConnected) return;
        if (img.complete && !img.naturalWidth) drop();
        else if (!img.complete || n < 3) check(n + 1);
      }, 4000);
    })(0);
  }

  function creative(u, slot, maxW) {
    var a = el('a', 'mtp-link');
    a.href = withSid(u.href, slot);
    a.target = '_blank';
    a.rel = 'sponsored noopener';
    var dispW = Math.min(maxW, u.w);
    a.style.maxWidth = dispW + 'px';
    a.style.aspectRatio = u.w + ' / ' + u.h;
    var img = new Image();
    img.src = u.img;
    img.alt = DATA.partners[u.p].name;
    img.width = u.w; img.height = u.h;
    img.loading = 'lazy';
    img.decoding = 'async';
    a.appendChild(img);
    a.addEventListener('click', function () { ga('partner_click', u, slot); });
    return a;
  }

  // Wrap: label, creative, byline. Removes itself if the image is blocked.
  function unitBlock(u, slot, cls, maxW) {
    var box = el('aside', 'mtp ' + cls);
    box.setAttribute('aria-label', 'Partner: ' + DATA.partners[u.p].name);
    var link = creative(u, slot, maxW);
    box.appendChild(label());
    box.appendChild(link);
    box.appendChild(byline(u));
    guard(link.firstChild, box);
    box.__unit = u; box.__slot = slot;
    if (viewObs) viewObs.observe(box);
    return box;
  }

  function insertAfter(node, ref) { ref.parentNode.insertBefore(node, ref.nextSibling); }

  // Full-bleed parallax band: our photograph moves, the creative is still.
  var bands = [];
  function interlude(u, slot, maxW) {
    var pc = DATA.partners[u.p].ctx || [];
    var travel = pc.indexOf('travel') > -1;
    var sec = el('section', 'mtp-interlude');
    var frame = el('div', 'mtp-interlude-frame');
    var bg = new Image();
    bg.className = 'mtp-interlude-bg';
    bg.alt = '';
    bg.loading = 'lazy';
    bg.src = travel ? '/img/flights/london-to-victoria-falls.jpg' : '/img/harare-palms.jpg';
    frame.appendChild(bg);
    var print = el('div', 'mtp-print');
    var inner = unitBlock(u, slot, 'mtp--print', maxW);
    print.appendChild(inner);
    frame.appendChild(print);
    sec.appendChild(frame);
    // Blocked creative: drop the whole band.
    guard(inner.querySelector('img'), sec);
    bands.push({ frame: frame, bg: bg });
    return sec;
  }
  function runParallax() {
    if (reduce || !bands.length) return;
    var ticking = false;
    function update() {
      var vh = W.innerHeight;
      bands.forEach(function (b) {
        var r = b.frame.getBoundingClientRect();
        if (r.bottom < 0 || r.top > vh) return;
        var p = Math.max(0, Math.min(1, (vh - r.top) / (vh + r.height)));
        b.bg.style.transform = 'translate3d(0,' + ((p - 0.5) * 120).toFixed(1) + 'px,0) scale(1.08)';
      });
      ticking = false;
    }
    W.addEventListener('scroll', function () {
      if (!ticking) { ticking = true; W.requestAnimationFrame(update); }
    }, { passive: true });
    W.addEventListener('resize', update, { passive: true });
    update();
  }

  // Booking.com search widget, pre-filled where the page names a place.
  var sdkPromise = null;
  function bookingSdk() {
    if (sdkPromise) return sdkPromise;
    sdkPromise = new Promise(function (res, rej) {
      if (W.Booking && W.Booking.AffiliateWidget) return res();
      var s = D.createElement('script');
      s.src = 'https://www.booking.com/affiliate/prelanding_sdk';
      s.async = true;
      s.onload = function () { res(); };
      s.onerror = rej;
      D.head.appendChild(s);
    });
    return sdkPromise;
  }
  function ymd(d) { return d.toISOString().slice(0, 10); }
  function widgetBlock(kind, dest, slot) {
    if (used.booking || (solo && solo !== 'booking')) return null;
    var w = null;
    DATA.widgets.forEach(function (x) { if (x.kind === kind) w = x; });
    if (!w || !w.wid) return null;
    used.booking = true;
    var box = el('aside', 'mtp mtp--widget');
    box.setAttribute('aria-label', 'Partner: Booking.com');
    var head = el('div', 'mtp-widget-head');
    var h = el('h2', 'mtp-widget-title');
    h.textContent = dest ? 'Stays in ' + dest : (kind === 'flights' ? 'Flights' : 'Stays');
    head.appendChild(label());
    head.appendChild(h);
    box.appendChild(head);
    var id = 'bookingAffiliateWidget_' + w.wid;
    var holder = el('div', 'mtp-widget-body');
    holder.id = id;
    holder.innerHTML = '&nbsp;';
    box.appendChild(holder);
    box.appendChild(byline(w));
    if (w.px) { var px = new Image(1, 1); px.alt = ''; px.className = 'mtp-px'; px.src = w.px; box.appendChild(px); }
    var start = new Date(); start.setDate(start.getDate() + 21 + ((5 - start.getDay() + 7) % 7));
    var end = new Date(start); end.setDate(end.getDate() + 3);
    box.__unit = w; box.__slot = slot;
    if (viewObs) viewObs.observe(box);
    holder.addEventListener('pointerdown', function () { ga('partner_click', w, slot); }, { once: true });
    bookingSdk().then(function () {
      var settings = {
        destinationurloverride: w.href + '?sid=' + encodeURIComponent(slot + '-' + pageKey),
        languagecode: 'en-gb',
        selected_currency: 'USD',
        clickLabel: 'mutapatimes-' + slot
      };
      if (dest && kind === 'multi') {
        settings.ss = dest;
        settings.start = ymd(start);
        settings.end = ymd(end);
      }
      new W.Booking.AffiliateWidget({
        iframeSettings: { selector: id, responsive: true },
        widgetSettings: settings
      });
    }).catch(function (e) { if (W.console) console.warn("mtp booking", e); box.remove(); });
    return box;
  }

  // ── Page layouts ───────────────────────────────────────────────────
  // True when another partner unit sits within three blocks of n.
  function nearAd(n) {
    var a = n, b = n;
    for (var i = 0; i < 3; i++) {
      a = a && a.previousElementSibling; b = b && b.nextElementSibling;
      if ((a && /\bmtp/.test(a.className)) || (b && /\bmtp/.test(b.className))) return true;
    }
    return false;
  }

  function layoutArticle() {
    var paras = [].slice.call(article.children).filter(function (n) {
      return n.tagName === 'P' && n.textContent.trim().length > 60;
    });
    var wide = vw() >= 1024, mobile = vw() < 640;
    var art = D.querySelector('article.article-full');
    // NordVPN lifestyle photo card, with the same copy as the home feed; reserved before other slots.
    var life = pick(['lifestyle']);

    // 1. Header band (desktop)
    if (wide && !D.querySelector('[data-ad-header="off"]')) {
      var hu = pick(['leaderboard']);
      if (hu) art.parentNode.insertBefore(unitBlock(hu, 'header', 'mtp--band', 728), art);
    }

    // 2. Gallery card after paragraph 4
    if (paras.length >= 6) {
      if (life) { insertAfter(articleStory(life, 'inbody'), paras[3]); life = null; }
      else {
        var cu = mobile ? pick(['mrec', 'card', 'mobile']) : pick(['mrec', 'card']);
        if (cu) insertAfter(unitBlock(cu, 'inbody', 'mtp--card', 336), paras[3]);
      }
    }

    // 3. Parallax interlude in long reads (~60% through)
    if (paras.length >= 10) {
      var at = paras[Math.floor(paras.length * 0.6)];
      var iu = mobile ? pick(['card', 'mrec', 'panorama']) : pick(['panorama', 'billboard', 'card']);
      if (iu && at) insertAfter(interlude(iu, 'interlude', mobile ? 340 : 760), at);
    }

    // 3b. Single-brand pages: one more banner late in a long read
    if (solo && paras.length >= 16) {
      var late = paras[Math.floor(paras.length * 0.85)];
      var lu = mobile ? pick(['mobile', 'card', 'mrec']) : pick(['billboard', 'panorama', 'leaderboard']);
      if (lu && late && !nearAd(late)) insertAfter(unitBlock(lu, 'late', 'mtp--card mtp--wide', mobile ? 340 : 728), late);
    }

    // 4. Closing unit before "More to read"
    var anchor = D.querySelector('.more-to-read') || D.querySelector('.article-share');
    if (anchor) {
      var dest = destination();
      var closing = (ctx.travel && !sensitive) ? widgetBlock('multi', dest, 'end') : null;
      if (!closing) {
        if (life) { closing = articleStory(life, 'end'); life = null; }
        else {
          var eu = pick(mobile ? ['mrec', 'card', 'mobile'] : ['mrec', 'card']);
          if (eu) closing = unitBlock(eu, 'end', 'mtp--card', 336);
        }
      }
      if (closing) anchor.parentNode.insertBefore(closing, anchor);
    }

    // 5. Sticky margin rail (wide screens; the house rail keeps priority)
    setTimeout(function () { rail(art); }, 1500);
  }

  function articleStory(u, slot) {
    var box = storyBlock(u, slot);
    box.className += ' mtp--instory';
    return box;
  }

  function rail(art) {
    if (vw() < 1400 || D.querySelector('.sponsor-rail')) return;
    var gap = vw() - art.getBoundingClientRect().right;
    var u = gap >= 360 ? pick(['halfpage', 'skyscraper']) : gap >= 210 ? pick(['skyscraper']) : null;
    if (!u) return;
    var maxW = u.slot === 'halfpage' ? 300 : 160;
    var box = unitBlock(u, 'rail', 'mtp--rail', maxW);
    box.style.width = Math.min(maxW, u.w) + 'px';
    D.body.appendChild(box);
    var startY = art.getBoundingClientRect().top + W.scrollY + 300;
    var stopEl = D.querySelector('.essential-subscribe, .rr-rail, footer');
    function tick() {
      var y = W.scrollY;
      var stopTop = stopEl ? stopEl.getBoundingClientRect().top : Infinity;
      box.classList.toggle('is-on', y > startY && stopTop > W.innerHeight * 0.9);
    }
    W.addEventListener('scroll', tick, { passive: true });
    tick();
  }

  // ── Reader location (for partner copy) ─────────────────────────────
  // City and country, cached for a day. ipapi.co first (the site already
  // uses it), then Cloudflare's own trace for the country alone.
  var GEO_KEY = 'mutapa_partner_geo';
  var COUNTRY = { GB: 'the UK', US: 'the US', IE: 'Ireland', ZA: 'South Africa', SE: 'Sweden',
    DE: 'Germany', AU: 'Australia', CA: 'Canada', NZ: 'New Zealand', NL: 'the Netherlands',
    AE: 'the UAE', BW: 'Botswana', ZM: 'Zambia', NA: 'Namibia', MZ: 'Mozambique' };
  var geoReady = (function () {
    try {
      var c = JSON.parse(localStorage.getItem(GEO_KEY) || 'null');
      if (c && c.cc && Date.now() - c.t < 864e5) return Promise.resolve(c);
    } catch (e) {}
    function save(g) {
      if (g && g.cc) { g.t = Date.now(); try { localStorage.setItem(GEO_KEY, JSON.stringify(g)); } catch (e) {} }
      return g;
    }
    function trace() {
      return fetch('/cdn-cgi/trace').then(function (r) { return r.text(); }).then(function (t) {
        var m = /\bloc=([A-Z]{2})/.exec(t);
        return m ? { cc: m[1], city: '' } : null;
      });
    }
    return fetch('https://ipapi.co/json/', { credentials: 'omit' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (!d || d.error || !d.country_code) return trace();
        var city = String(d.city || '').replace(/^City of /, '').replace(/\s*\(.*$/, '');
        return { cc: d.country_code, city: city.length <= 24 ? city : '' };
      })
      .catch(trace)
      .then(save)
      .catch(function () { return null; });
  })();
  function countryName(cc) {
    if (COUNTRY[cc]) return COUNTRY[cc];
    try { return new Intl.DisplayNames(['en'], { type: 'region' }).of(cc); } catch (e) { return ''; }
  }
  // Copy variant for the reader: geo.zw / geo.abroad templates with {place}.
  function geoCopy(u, g, site) {
    if (!u.geo || !g || !g.cc) return null;
    var zw = g.cc === 'ZW';
    var v = u.geo[zw ? 'zw' : 'abroad'];
    var place = g.city || (zw ? 'Harare' : countryName(g.cc));
    if (!v || !place) return null;
    var fill = function (t) { return t && fillSite(t, site).replace(/\{place\}/g, place); };
    return { key: zw ? 'zw' : 'abroad', headline: fill(v.headline || u.headline), line: fill(v.line || u.line) };
  }
  // {site} templates, e.g. Domboshava near Harare, the Matobo Hills near Bulawayo.
  function fillSite(t, site) { return site ? t.replace(/\{site\}/g, site) : t; }
  var NEAR_FIRST = /^(harare|chitungwiza|epworth|ruwa|norton|domboshava)$/i;
  var NEAR_SECOND = /^(bulawayo|matobo|esigodini)$/i;
  function siteIndex(u, g, fallback) {
    if (!u.sites || !g || g.cc !== 'ZW' || !g.city) return fallback;
    if (NEAR_FIRST.test(g.city)) return 0;
    if (NEAR_SECOND.test(g.city) && u.sites.length > 1) return 1;
    return fallback;
  }
  function siteSlug(site) {
    return String(site || '').replace(/^(at|in) (the )?/i, '').toLowerCase().replace(/[^a-z]+/g, '-').replace(/-$/, '');
  }

  // Muted, looping partner video: plays only in view; poster only for
  // reduced motion or Save-Data. GA4 partner_video at 25/50/100% of the first play.
  function storyVideo(u, slot, box) {
    var v = D.createElement('video');
    v.muted = true; v.loop = true; v.playsInline = true;
    v.setAttribute('muted', ''); v.setAttribute('playsinline', '');
    v.preload = 'none';
    v.poster = u.poster || '';
    v.width = u.w; v.height = u.h;
    v.setAttribute('aria-label', u.title || DATA.partners[u.p].name + ' video');
    var reduce = W.matchMedia && W.matchMedia('(prefers-reduced-motion: reduce)').matches;
    var saveData = navigator.connection && navigator.connection.saveData;
    var auto = !(reduce || saveData || !('IntersectionObserver' in W));
    var loaded = false, sent = {}, userPaused = !auto, inView = false;
    function track(params) {
      if (typeof W.gtag !== 'function') return;
      var p = { partner: DATA.partners[u.p].name, link_id: u.id, slot: slot, page_type: pageKey };
      for (var k in params) p[k] = params[k];
      W.gtag('event', 'partner_video', p);
    }
    function start() {
      if (!loaded) { v.src = u.video; loaded = true; }
      var p = v.play();
      if (p && p.catch) p.catch(function () {});
    }
    v.addEventListener('timeupdate', function () {
      if (!v.duration) return;
      var pc = v.currentTime / v.duration;
      [25, 50, 100].forEach(function (m) {
        if (!sent[m] && pc >= (m === 100 ? 0.97 : m / 100)) { sent[m] = true; track({ percent: m }); }
      });
    });

    // Controls sit over the video, outside the sponsored link.
    var bar = el('div', 'mtp-video-controls');
    var playBtn = el('button', 'mtp-video-btn');
    var soundBtn = el('button', 'mtp-video-btn');
    playBtn.type = soundBtn.type = 'button';
    function label() {
      playBtn.textContent = v.paused ? 'Play' : 'Pause';
      playBtn.setAttribute('aria-label', (v.paused ? 'Play' : 'Pause') + ' video');
      soundBtn.textContent = v.muted ? 'Sound on' : 'Sound off';
      soundBtn.setAttribute('aria-pressed', v.muted ? 'false' : 'true');
    }
    v.addEventListener('play', label);
    v.addEventListener('pause', label);
    playBtn.addEventListener('click', function () {
      if (v.paused) { userPaused = false; start(); track({ action: 'play' }); }
      else { userPaused = true; v.pause(); track({ action: 'pause' }); }
    });
    soundBtn.addEventListener('click', function () {
      v.muted = !v.muted;
      if (!v.muted) { v.volume = 0.8; userPaused = false; start(); track({ action: 'sound_on' }); }
      label();
    });
    bar.appendChild(playBtn);
    bar.appendChild(soundBtn);
    box.appendChild(bar);
    label();

    if (auto) {
      new IntersectionObserver(function (es) {
        es.forEach(function (e) {
          inView = e.intersectionRatio >= 0.5;
          if (inView && !userPaused) start();
          else if (!inView && !v.paused) v.pause();
        });
      }, { threshold: [0, 0.5] }).observe(v);
    }
    return v;
  }

  // Partner story card: looks like a feed story, labelled as partner content.
  function storyBlock(u, slot) {
    var box = el('aside', 'mtp mtp--story');
    box.setAttribute('aria-label', 'Partner content: ' + DATA.partners[u.p].name);
    var a = el('a', 'mtp-story-link');
    a.href = withSid(u.href, slot);
    a.target = '_blank';
    a.rel = 'sponsored noopener';
    a.addEventListener('click', function () { ga('partner_click', u, slot); });
    var fig = el('div', 'mtp-story-img');
    if (u.video) {
      fig.className += ' mtp-story-img--video';
      fig.appendChild(storyVideo(u, slot, box));
    } else {
      var img = new Image();
      img.src = u.img; img.alt = ''; img.loading = 'lazy'; img.decoding = 'async';
      img.width = u.w; img.height = u.h;
      if (u.focus) img.style.objectPosition = u.focus;
      guard(img, box);
      fig.appendChild(img);
    }
    var text = el('div', 'mtp-story-text');
    var meta = el('p', 'mtp-story-meta');
    meta.appendChild(el('span', 'mtp-story-marker', 'Partner content'));
    meta.appendChild(D.createTextNode(' Presented by ' + DATA.partners[u.p].name));
    text.appendChild(meta);
    var si = u.sites ? Math.floor(Math.random() * u.sites.length) : -1;
    var site = si > -1 ? u.sites[si] : '';
    var h = el('h3', 'mtp-story-title');
    h.textContent = fillSite(u.headline || u.line, site);
    text.appendChild(h);
    if (u.headline && u.line) {
      var d = el('p', 'mtp-story-desc');
      d.textContent = u.line + ' ';
      d.appendChild(el('span', 'mtp-story-cta', 'Get ' + DATA.partners[u.p].name));
      text.appendChild(d);
    }
    a.appendChild(fig);
    a.appendChild(text);
    box.appendChild(a);
    // Swap in copy for the reader's city once the location is known.
    if (site) a.href = withSid(u.href, slot + '-' + siteSlug(site));
    geoReady.then(function (g) {
      if (si > -1) { si = siteIndex(u, g, si); site = u.sites[si]; h.textContent = fillSite(u.headline, site); }
      var c = geoCopy(u, g, site);
      if (!c) return;
      if (c.headline) h.textContent = c.headline;
      var d = text.querySelector('.mtp-story-desc');
      if (c.line && d) d.firstChild.nodeValue = c.line + ' ';
      a.href = withSid(u.href, slot + '-' + c.key + (site ? '-' + siteSlug(site) : ''));
    });
    box.__unit = u; box.__slot = slot;
    if (viewObs) viewObs.observe(box);
    return box;
  }

  function feedBlock(u, slot) {
    if (u.line) return storyBlock(u, slot);
    var box = el('aside', 'mtp mtp--feed');
    box.setAttribute('aria-label', 'Partner: ' + DATA.partners[u.p].name);
    var head = el('div', 'mtp-feed-head');
    head.appendChild(el('span', 'mtp-feed-label', 'Partner'));
    head.appendChild(byline(u));
    var link = creative(u, slot, 4000);
    box.appendChild(head);
    box.appendChild(link);
    guard(link.firstChild, box);
    box.__unit = u; box.__slot = slot;
    if (viewObs) viewObs.observe(box);
    return box;
  }

  function layoutHome() {
    var wide = vw() >= 900;
    var lead = D.querySelector('.home-feature-lead');
    if (lead) {
      var bu = wide ? pick(['billboard', 'panorama']) : pick(['card', 'mrec']);
      if (bu) insertAfter(interlude(bu, 'billboard', wide ? 970 : 340), lead);
    }

    // Latest news: three full-width banners, at least four stories apart.
    var feed = D.getElementById('main-stories');
    if (feed) {
      var RANKS = [4, 9, 14];
      // A different format in each position, so a single brand never repeats a shape.
      // Position 1 prefers a partner video, then a photograph; position 3 a photograph.
      var wideSlots = [['video', 'lifestyle', 'billboard', 'panorama', 'leaderboard'], ['panorama', 'billboard', 'leaderboard'],
                       ['lifestyle', 'leaderboard', 'panorama', 'billboard'], ['panorama', 'billboard', 'leaderboard']];
      var narrowSlots = [['video', 'lifestyle', 'panorama', 'card', 'mobile'], ['mobile', 'panorama', 'card'],
                         ['lifestyle', 'card', 'panorama', 'mobile'], ['panorama', 'mobile', 'card']];
      var feedAds = RANKS.map(function (r, i) {
        var slots = (wide ? wideSlots : narrowSlots)[i];
        var u = pick(slots) || pick(slots, { repeat: true });
        return u ? feedBlock(u, 'feed' + (i + 1)) : null;
      });
      var place = function () {
        var stories = feed.querySelectorAll('.main-article');
        RANKS.forEach(function (rank, i) {
          var ad = feedAds[i];
          if (!ad) return;
          var story = stories[rank - 1];
          if (!story) { if (ad.isConnected) ad.remove(); return; }
          if (story.nextElementSibling !== ad) story.after(ad);
        });
      };
      new MutationObserver(place).observe(feed, { childList: true });
      place();
    }

    // Sidebar: skyscraper under the newsletter signup.
    var side = D.querySelector('.sidebar');
    if (side && wide) {
      var su = pick(['tower', 'skyscraper', 'halfpage']) || pick(['skyscraper', 'halfpage'], { repeat: true });
      if (su) {
        var nl = side.querySelector('.sidebar-newsletter');
        var maxW = su.slot === 'skyscraper' ? 160 : 300;
        var box = unitBlock(su, 'skyscraper', 'mtp--sky', maxW);
        box.style.width = Math.min(maxW, su.w) + 'px';
        if (nl) insertAfter(box, nl); else side.appendChild(box);
      }
    }

    var foot = D.querySelector('section.essential-subscribe, footer');
    if (foot) {
      var fu = wide ? pick(['leaderboard']) : pick(['mobile', 'card']);
      if (fu) foot.parentNode.insertBefore(unitBlock(fu, 'prefooter', 'mtp--band', 728), foot);
    }
  }

  function layoutTravel() {
    var anchor = D.querySelector('section.essential-subscribe, footer');
    if (!anchor) return;
    var kind = /^\/(flights|airports)/.test(path) ? 'flights' : 'multi';
    var dest = kind === 'multi' ? destination() : null;
    var w = widgetBlock(kind, dest, 'travel');
    if (w) anchor.parentNode.insertBefore(w, anchor);
    var pu = vw() >= 900 ? pick(['panorama', 'billboard'], { brands: ['booking', 'expedia', 'pariscityvision', 'hotels'] })
                         : pick(['card', 'mrec'], { brands: ['booking', 'expedia', 'pariscityvision', 'hotels'] });
    if (pu) anchor.parentNode.insertBefore(interlude(pu, 'travel-band', vw() >= 900 ? 970 : 340), anchor);
  }

  // ── Go ─────────────────────────────────────────────────────────────
  fetch('/data/ads.json', { credentials: 'omit' })
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (data) {
      if (!data || !data.units) return;
      var today = new Date().toISOString().slice(0, 10);
      data.units = data.units.filter(function (u) {
        if (isHome && path === '/' && (u.id === '15640646' || u.id === '15640647')) return false;
        return !u.until || u.until >= today;
      });
      DATA = data;
      var forced = D.querySelector('[data-partner]');
      solo = (forced && forced.getAttribute('data-partner')) || (data.pages && data.pages[pageKey]) || null;
      if (solo && !data.units.some(function (u) { return u.p === solo; })) solo = null;
      // Hand-placed slots in the copy: <figure class="mtp-slot" data-brand="nordpass" data-slots="mrec,card">
      [].forEach.call(D.querySelectorAll('.mtp-slot[data-brand]'), function (slot, i) {
        var u = pick((slot.getAttribute('data-slots') || 'mrec,card').split(','),
                     { brand: slot.getAttribute('data-brand') });
        if (u) slot.appendChild(unitBlock(u, 'placed' + (i + 1), 'mtp--card', 336));
        else slot.remove();
      });
      if (article) layoutArticle();
      else if (isHome) layoutHome();
      else layoutTravel();
      runParallax();
    })
    .catch(function () {});
})();
