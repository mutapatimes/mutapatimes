/*
 * Editorial sponsor renderer — two formats:
 *
 *   1. Strip   — hairline "Sponsored briefing by X" line near the top
 *                of the page. Used on editorial surfaces (news, articles,
 *                economy, jobs, markets, city pages) so we never drop a
 *                rectangular banner into article body content.
 *
 *   2. Card    — a "Presented by X" card with the affiliate's actual
 *                creative (image or iframe), an editorial eyebrow, the
 *                creative, and a one-line caption. Used on chic luxury
 *                surfaces (/flights/, /airports/, /diaspora/*) where a
 *                visual makes sense.
 *
 * Each sponsor in /data/sponsors.json may declare:
 *   - placements         → which page keys get the STRIP
 *   - card_placements    → which page keys get the CARD
 *   - creative_url       → Impact /display-ad/... image
 *   - creative_iframe_src→ Impact /gen-ad-code/... iframe (for rich media)
 *   - creative_width/height
 *   - creative_eyebrow   → defaults to "Presented by {NAME}"
 *   - creative_caption   → defaults to strip_copy
 *   - impression_pixel   → Impact /i/... pixel, fired as hidden 0×0
 *   - weight             → relative share when several sponsors match
 *
 *   3. Rail    — one sticky 2:5 poster in the right margin on wide screens,
 *                closable (rail_placements, rail). Our own campaigns only.
 *
 * Page key is read from <body data-sponsor-page> or derived from the URL.
 * One sponsor per page per pageview, weighted-random when several match.
 */
(function () {
  'use strict';
  if (document.querySelector('.article-partner-line')) return;
  // Travel pages carry one travel brand, placed by harare-hotels.js or partners.js.
  if (document.querySelector('[data-hotels-city]') ||
      /^\/(flights|airports|diaspora|victoria-falls-news)/.test(location.pathname)) return;
  var mtUrl = window.mtUrl || function (p) { return p; };

  function detectPage() {
    var bodyKey = document.body.getAttribute('data-sponsor-page');
    if (bodyKey) return bodyKey;
    var path = (location.pathname || '/').replace(/\/$/, '');
    if (path === '' || path === '/index.html') return 'news';
    var seg = path.split('/').filter(Boolean)[0] || 'news';
    return seg.replace(/-news$/, '-cities').replace(/\.html$/, '');
  }

  function pickWeighted(matches) {
    if (matches.length === 1) return matches[0];
    var total = 0, i;
    for (i = 0; i < matches.length; i++) {
      total += Math.max(0, Number(matches[i].weight) || 1);
    }
    var r = Math.random() * total;
    for (i = 0; i < matches.length; i++) {
      r -= Math.max(0, Number(matches[i].weight) || 1);
      if (r <= 0) return matches[i];
    }
    return matches[matches.length - 1];
  }

  function firePixel(parent, src) {
    if (!src) return;
    var px = new Image(0, 0);
    px.alt = '';
    px.referrerPolicy = 'no-referrer-when-downgrade';
    px.style.position = 'absolute';
    px.style.visibility = 'hidden';
    px.style.width = '0';
    px.style.height = '0';
    px.src = src;
    parent.appendChild(px);
  }

  // ─── STRIP (editorial surfaces) ────────────────────────────────────

  function buildStrip(s) {
    var strip = document.createElement('aside');
    strip.className = 'sponsor-strip';
    strip.setAttribute('role', 'complementary');
    strip.setAttribute('aria-label', 'Sponsored briefing');

    var inner = document.createElement('div');
    inner.className = 'sponsor-strip-inner';

    var eyebrow = document.createElement('span');
    eyebrow.className = 'sponsor-strip-eyebrow';
    eyebrow.textContent = 'Sponsored';
    inner.appendChild(eyebrow);

    var a = document.createElement('a');
    a.className = 'sponsor-strip-link';
    a.href = s.url;
    a.target = '_blank';
    a.rel = 'noopener sponsored';
    a.textContent = s.strip_copy;
    inner.appendChild(a);

    strip.appendChild(inner);
    strip.pixelUrl = s.impression_pixel;
    return strip;
  }

  function dismissible(ad, sponsor) {
    var button = document.createElement('button');
    button.type = 'button';
    button.className = 'sponsor-dismiss';
    button.setAttribute('aria-label', 'Close advertisement from ' + sponsor.name);
    button.textContent = '×';
    button.addEventListener('click', function () {
      try { localStorage.setItem('mt-hide-sponsored-until', String(Date.now() + 86400000)); } catch (e) {}
      if (ad.feedObserver) ad.feedObserver.disconnect();
      ad.remove();
    });
    ad.appendChild(button);
    return ad;
  }

  function placeStrip(strip) {
    var feed = document.getElementById('main-stories');
    if (feed) {
      // Filtering and sorting rebuild the list. Keep the same ad and impression.
      function position() {
        var fourth = feed.querySelectorAll('.main-article')[7];
        if (!fourth) { strip.remove(); return; }
        if (fourth.nextElementSibling !== strip) fourth.after(strip);
        if (strip.pixelUrl) {
          firePixel(strip, strip.pixelUrl);
          strip.pixelUrl = null;
        }
      }
      strip.feedObserver = new MutationObserver(position);
      strip.feedObserver.observe(feed, {childList:true});
      position();
      return;
    }
    firePixel(strip, strip.pixelUrl);
    var host = document.getElementById('sponsorSlot');
    if (host) { host.appendChild(strip); return; }
    var paper = document.querySelector('.paper');
    var main = document.querySelector('main');
    var anchor = paper || main || document.body.firstElementChild;
    if (anchor && anchor.parentNode) {
      anchor.parentNode.insertBefore(strip, anchor.nextSibling);
    }
  }

  // ─── CARD (chic luxury surfaces) ───────────────────────────────────

  function buildCard(s) {
    var card = document.createElement('aside');
    card.className = 'sponsor-card';
    card.setAttribute('role', 'complementary');
    card.setAttribute('aria-label', 'Presented by ' + (s.name || 'sponsor'));

    var eyebrow = document.createElement('p');
    eyebrow.className = 'sponsor-card-eyebrow';
    eyebrow.textContent = (s.creative_eyebrow
                           || ('Presented by ' + (s.name || 'sponsor')));
    card.appendChild(eyebrow);

    var a = document.createElement('a');
    a.className = 'sponsor-card-link';
    a.href = s.url;
    a.target = '_blank';
    a.rel = 'noopener sponsored';

    var media = document.createElement('div');
    media.className = 'sponsor-card-media';
    // Constrain very large creatives by aspect ratio so they don't
    // wreck the layout; CSS clamps the width.
    if (s.creative_width && s.creative_height) {
      media.style.aspectRatio = s.creative_width + ' / ' + s.creative_height;
    }

    if (s.creative_iframe_src) {
      var iframe = document.createElement('iframe');
      iframe.src = s.creative_iframe_src;
      iframe.scrolling = 'no';
      iframe.frameBorder = '0';
      iframe.setAttribute('marginheight', '0');
      iframe.setAttribute('marginwidth', '0');
      iframe.setAttribute('loading', 'lazy');
      iframe.setAttribute('referrerpolicy', 'no-referrer-when-downgrade');
      iframe.style.width = '100%';
      iframe.style.height = '100%';
      iframe.style.border = '0';
      iframe.title = (s.name || 'Sponsor') + ' creative';
      media.appendChild(iframe);
    } else if (s.creative_url) {
      var img = document.createElement('img');
      img.src = (/^\/\//.test(s.creative_url) ? 'https:' + s.creative_url
                                              : s.creative_url);
      img.alt = '';
      img.loading = 'lazy';
      img.referrerPolicy = 'no-referrer-when-downgrade';
      img.style.maxWidth = '100%';
      img.style.height = 'auto';
      img.style.display = 'block';
      img.style.margin = '0 auto';
      if (s.creative_width)  img.width  = s.creative_width;
      if (s.creative_height) img.height = s.creative_height;
      media.appendChild(img);
      cycleFrames(media, s.creative_frames);
    } else {
      // No creative provided — degrade to strip-style text inside card.
      var fallback = document.createElement('p');
      fallback.className = 'sponsor-card-fallback';
      fallback.textContent = s.strip_copy || ('Visit ' + (s.name || 'sponsor'));
      media.appendChild(fallback);
    }

    a.appendChild(media);
    card.appendChild(a);

    var caption = document.createElement('p');
    caption.className = 'sponsor-card-caption';
    caption.textContent = s.creative_caption || '';
    if (caption.textContent) card.appendChild(caption);

    firePixel(card, s.impression_pixel);
    return card;
  }

  function placeCard(card) {
    // Prefer an explicit host the page author placed. Otherwise drop
    // the card after the hero (or the first <section>) inside <main>.
    var host = document.getElementById('sponsorCardSlot');
    if (host) { host.appendChild(card); return; }
    var main = document.querySelector('main');
    if (!main) { document.body.appendChild(card); return; }
    var hero = main.querySelector('header, .fl-hero, .dp-hero');
    if (hero && hero.parentNode === main) {
      hero.insertAdjacentElement('afterend', card);
      return;
    }
    var firstSection = main.querySelector('section');
    if (firstSection) {
      firstSection.insertAdjacentElement('afterend', card);
      return;
    }
    main.appendChild(card);
  }

  // ─── RAIL (sticky tall poster, right margin, wide screens only) ────
  // Our own campaigns only. One poster (2:5) pinned in the right margin,
  // shown when the margin has room and no hero or footer is on screen.
  // The reader can close it; it stays closed for a day.

  var RAIL_W = 600, RAIL_H = 1500;

  // Extra frames (rail_frames, creative_frames) fade in over the first image
  // in turn, like a slideshow; with reduced motion only the first one shows.
  function cycleFrames(host, frames, radius) {
    if (!frames || !frames.length) return;
    if (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    host.style.position = 'relative';
    var layers = frames.map(function (src) {
      var im = document.createElement('img');
      im.src = src;
      im.alt = '';
      im.loading = 'lazy';
      im.setAttribute('aria-hidden', 'true');
      im.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:0;' +
        'transition:opacity .6s ease;pointer-events:none;' + (radius ? 'border-radius:' + radius + ';' : '');
      host.appendChild(im);
      return im;
    });
    var i = 0;
    setInterval(function () {
      if (document.hidden) return;
      i = (i + 1) % (layers.length + 1);
      layers.forEach(function (im, n) { im.style.opacity = n + 1 === i ? '1' : '0'; });
    }, 3500);
  }

  function railKey(s) { return 'mt-rail-closed:' + (s.name || '') + ':' + (s.rail || ''); }

  function railClosed(s) {
    try {
      var t = +localStorage.getItem(railKey(s));
      return t && Date.now() - t < 864e5;
    } catch (e) { return false; }
  }

  function buildRail(s, src) {
    var rail = document.createElement('aside');
    rail.className = 'sponsor-rail sponsor-rail-right';
    rail.setAttribute('role', 'complementary');
    rail.setAttribute('aria-label', 'Sponsored: ' + (s.name || 'sponsor'));
    rail.style.cssText = 'position:fixed;top:50%;z-index:40;transform:translateY(-50%);display:none;' +
      'text-align:center;font:12px/1.4 Inter,system-ui,sans-serif;color:#6b6b6b;';
    var box = document.createElement('div');
    box.style.position = 'relative';
    var a = document.createElement('a');
    a.href = s.url + (s.url.indexOf('?') === -1 ? '?' : '&') + 'slot=rail';
    a.target = '_blank';
    a.rel = 'noopener sponsored';
    a.style.display = 'block';
    var img = document.createElement('img');
    img.src = src;
    img.alt = s.creative_caption || s.strip_copy || (s.name || '');
    img.loading = 'lazy';
    img.width = RAIL_W;
    img.height = RAIL_H;
    img.style.cssText = 'display:block;width:100%;height:auto;border-radius:6px;box-shadow:0 8px 24px rgba(0,0,0,.18);';
    a.appendChild(img);
    box.appendChild(a);
    cycleFrames(a, s.rail_frames, '6px');
    var close = document.createElement('button');
    close.type = 'button';
    close.setAttribute('aria-label', 'Close');
    close.innerHTML = '<svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M2 2l10 10M12 2L2 12" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>';
    close.style.cssText = 'position:absolute;top:6px;right:6px;width:32px;height:32px;display:flex;align-items:center;justify-content:center;' +
      'border:0;border-radius:50%;background:rgba(0,0,0,.55);color:#fff;cursor:pointer;padding:0;';
    box.appendChild(close);
    rail.appendChild(box);
    var label = document.createElement('p');
    label.textContent = 'Sponsored';
    label.style.margin = '6px 0 0';
    rail.appendChild(label);
    rail._close = close;
    return rail;
  }

  function placeRail(s, page) {
    var src = s.rail || s.rail_right || s.rail_left;
    if (!src || railClosed(s)) return;
    var rail = buildRail(s, src);
    document.body.appendChild(rail);
    var anchorSel = page === 'articles' ? '.article-full' : 'main';
    var ticking = false;

    function update() {
      ticking = false;
      var anchor = document.querySelector(anchorSel);
      if (!anchor || !rail.parentNode) return;
      var box = anchor.getBoundingClientRect();
      var margin = window.innerWidth - box.right;
      var width = Math.min(260, margin - 48, (window.innerHeight - 136) * RAIL_W / RAIL_H);
      var hero = document.querySelector('.article-longform-header, .article-hero');
      var foot = document.querySelector('footer');
      var heroShowing = hero && hero.getBoundingClientRect().bottom > 120;
      var footShowing = foot && foot.getBoundingClientRect().top < window.innerHeight;
      var show = width >= 150 && !heroShowing && !footShowing;
      rail.style.display = show ? 'block' : 'none';
      if (!show) return;
      rail.style.width = width + 'px';
      rail.style.right = (margin - width) / 2 + 'px';
    }
    function queue() { if (!ticking) { ticking = true; requestAnimationFrame(update); } }
    rail._close.addEventListener('click', function () {
      try { localStorage.setItem(railKey(s), String(Date.now())); } catch (e) {}
      rail.remove();
      window.removeEventListener('scroll', queue);
      window.removeEventListener('resize', queue);
    });
    window.addEventListener('scroll', queue, { passive: true });
    window.addEventListener('resize', queue);
    update();
    setTimeout(update, 800);
  }

  // ─── Boot ──────────────────────────────────────────────────────────

  fetch(mtUrl('/data/sponsors.json'), { cache: 'no-store' })
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (d) {
      if (!d || !Array.isArray(d.sponsors) || !d.sponsors.length) return;
      var page = detectPage();
      var now = Date.now();
      d.sponsors = d.sponsors.filter(function (s) {
        try {
          if (+localStorage.getItem('mt-hide-sponsored-until') > now) return false;
        } catch (e) {}
        return (!s.end_date || Date.parse(s.end_date) > now)
            && (!s.start_date || Date.parse(s.start_date) <= now);
      });

      var stripMatches = d.sponsors.filter(function (s) {
        return (s.placements || []).indexOf(page) !== -1;
      });
      var cardMatches = d.sponsors.filter(function (s) {
        return (s.card_placements || []).indexOf(page) !== -1
            && (s.creative_url || s.creative_iframe_src);
      });

      // Use one placement per page. A text campaign takes precedence over
      // its poster and media variants, including on wide article pages.
      var chosen;
      if (stripMatches.length) {
        chosen = pickWeighted(stripMatches);
        placeStrip(dismissible(buildStrip(chosen), chosen));
      } else if (cardMatches.length) {
        chosen = pickWeighted(cardMatches);
        placeCard(dismissible(buildCard(chosen), chosen));
      } else {
        var rails = d.sponsors.filter(function (s) {
          return (s.rail_placements || []).indexOf(page) !== -1 && (s.rail || s.rail_right || s.rail_left);
        });
        if (rails.length) placeRail(pickWeighted(rails), page);
      }
    })
    .catch(function () {});
})();
