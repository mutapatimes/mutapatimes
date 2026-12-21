/*
 * /markets page hydration — renders regional indices, commodities and notices
 * from JSON datasets on load. Daily-close data only.
 */
(function () {
  'use strict';
  var mtUrl = window.mtUrl || function (p) { return p; };

  function el(tag, attrs, children) {
    var n = document.createElement(tag);
    if (attrs) for (var k in attrs) {
      if (k === 'class') n.className = attrs[k];
      else if (k === 'text') n.textContent = attrs[k];
      else if (k === 'html') n.innerHTML = attrs[k];
      else n.setAttribute(k, attrs[k]);
    }
    if (children) children.forEach(function (c) { if (c) n.appendChild(c); });
    return n;
  }

  function changeClass(s) {
    var clean = String(s || '').replace(/\s+/g, '').replace(/^\+/, '');
    var n = parseFloat(clean);
    if (isNaN(n) || n === 0) return 'markets-flat';
    return n > 0 ? 'markets-up' : 'markets-down';
  }
  function formatChange(s) {
    var t = String(s || '').trim();
    if (!t || t === '-') return '·';
    var n = parseFloat(t.replace(/\s+/g, '').replace(/^\+/, ''));
    if (isNaN(n)) return t;
    var sign = n > 0 ? '+' : '';
    return sign + n.toFixed(2) + '%';
  }

  // ── Pan-African indices ──────────────────────────────────────
  function renderIndices(data) {
    var wrap = document.getElementById('marketsIndices');
    if (!wrap) return;
    wrap.innerHTML = '';
    (data.indices || []).forEach(function (idx) {
      var card = el('article', { class: 'markets-card' });
      card.appendChild(el('p', { class: 'markets-card-country', text: idx.country }));
      card.appendChild(el('h3', { class: 'markets-card-label', text: idx.label }));
      card.appendChild(el('p', { class: 'markets-card-value', text: idx.value }));
      var rowParts = [];
      if (idx.day_change) {
        rowParts.push(
          '<span class="markets-chip ' + changeClass(idx.day_change) + '">1D ' + formatChange(idx.day_change) + '</span>'
        );
      }
      if (idx.ytd) {
        rowParts.push(
          '<span class="markets-chip ' + changeClass(idx.ytd) + '">YTD ' + formatChange(idx.ytd) + '</span>'
        );
      }
      card.appendChild(el('p', { class: 'markets-card-changes', html: rowParts.join(' ') }));
      card.appendChild(el('p', { class: 'markets-card-ccy', text: idx.ccy }));
      wrap.appendChild(card);
    });
    if (!wrap.children.length) {
      wrap.appendChild(el('p', { class: 'loading-msg', text: 'Market data unavailable.' }));
    }
  }

  // ── Commodities ─────────────────────────────────────────────
  function renderCommodities(data) {
    var wrap = document.getElementById('marketsCommodities');
    if (!wrap) return;
    wrap.innerHTML = '';
    (data.commodities || []).forEach(function (c) {
      var card = el('article', { class: 'markets-card markets-card--commodity' });
      card.appendChild(el('p', { class: 'markets-card-country', text: c.tag || '' }));
      card.appendChild(el('h3', { class: 'markets-card-label', text: c.label }));
      card.appendChild(el('p', { class: 'markets-card-value', text: c.value }));
      var rowParts = [];
      if (c.day_change) {
        rowParts.push(
          '<span class="markets-chip ' + changeClass(c.day_change) + '">1D ' + formatChange(c.day_change) + '</span>'
        );
      }
      if (c.ytd) {
        rowParts.push(
          '<span class="markets-chip ' + changeClass(c.ytd) + '">YTD ' + formatChange(c.ytd) + '</span>'
        );
      }
      card.appendChild(el('p', { class: 'markets-card-changes', html: rowParts.join(' ') }));
      card.appendChild(el('p', { class: 'markets-card-ccy', text: c.unit || '' }));
      if (c.zim_note) {
        card.appendChild(el('p', { class: 'markets-card-zimnote', text: c.zim_note }));
      }
      wrap.appendChild(card);
    });
    if (!wrap.children.length) {
      wrap.appendChild(el('p', { class: 'loading-msg', text: 'Commodity data unavailable.' }));
    }
  }

  function renderVfexNotices(data) {
    var wrap = document.getElementById('marketsVfexNotices');
    if (!wrap) return;
    var notices = (data.notices || []).slice(0, 3);
    if (!notices.length) { wrap.textContent = 'No notices available.'; return; }
    wrap.innerHTML = '';
    notices.forEach(function (n) {
      var row = el('a', { class: 'markets-vfex-notice', href: n.url || '#', target: '_blank', rel: 'noopener' });
      row.appendChild(el('span', { class: 'markets-vfex-notice-date', text: n.date || '' }));
      row.appendChild(el('span', { class: 'markets-vfex-notice-title', text: n.title || '' }));
      wrap.appendChild(row);
    });
  }
  fetch(mtUrl('/data/markets-indices.json'), { cache: 'no-store' })
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (d) { if (d) renderIndices(d); })
    .catch(function () {});

  fetch(mtUrl('/data/commodities.json'), { cache: 'no-store' })
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (d) { if (d) renderCommodities(d); })
    .catch(function () {});

  fetch(mtUrl('/data/vfex-market-activity.json'), { cache: 'no-store' })
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (d) {
      if (!d) return;
      renderVfexNotices(d);
    })
    .catch(function () {});
})();
