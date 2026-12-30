/*
 * City page hydration — runs on /<city>-news pages.
 *
 *  1. Fetch current weather + today's high/low from Open-Meteo
 *     (free, no API key) and paint the header weather card.
 *  2. Re-fetch /content/articles/index.json client-side and refresh
 *     the article list with anything newer than what the static
 *     build embedded — so visitors arriving between fetch-news cron
 *     runs still see fresh headlines.
 *  3. Wire the "Cities" nav dropdown toggle on tap.
 *
 * Vanilla JS only — no framework. Defensive null-checks throughout.
 */
(function () {
  'use strict';
  var mtUrl = window.mtUrl || function (p) { return p; };

  function el(tag, attrs, children) {
    var n = document.createElement(tag);
    if (attrs) {
      for (var k in attrs) {
        if (k === 'class') n.className = attrs[k];
        else if (k === 'text') n.textContent = attrs[k];
        else n.setAttribute(k, attrs[k]);
      }
    }
    if (children) {
      children.forEach(function (c) { if (c) n.appendChild(c); });
    }
    return n;
  }

  // ── Weather (Open-Meteo, free, no auth) ─────────────────────────
  var WX_CODE = {
    0: ['Clear sky', '☀'],
    1: ['Mainly clear', '🌤'],
    2: ['Partly cloudy', '⛅'],
    3: ['Overcast', '☁'],
    45: ['Fog', '🌫'], 48: ['Fog', '🌫'],
    51: ['Light drizzle', '🌦'], 53: ['Drizzle', '🌦'], 55: ['Heavy drizzle', '🌧'],
    61: ['Light rain', '🌧'], 63: ['Rain', '🌧'], 65: ['Heavy rain', '⛈'],
    71: ['Light snow', '🌨'], 73: ['Snow', '🌨'], 75: ['Heavy snow', '🌨'],
    80: ['Rain showers', '🌧'], 81: ['Heavy rain showers', '⛈'],
    82: ['Violent rain showers', '⛈'],
    95: ['Thunderstorm', '⛈'], 96: ['Storm with hail', '⛈'], 99: ['Storm with hail', '⛈'],
  };

  function paintWeather(data) {
    var cur = data.current || data.current_weather;
    var d = data.daily || {};
    if (!cur) return;
    function put(id, text) {
      var n = document.getElementById(id);
      if (!n || !text) return;
      n.textContent = text;
      n.parentNode.hidden = false;
    }
    var code = cur.weather_code != null ? cur.weather_code : cur.weathercode;
    var info = WX_CODE[code];
    var t = Math.round(cur.temperature_2m != null ? cur.temperature_2m : cur.temperature) + '°';
    put('cityWxNow', info ? t + ' · ' + info[0] : t);
    if (d.temperature_2m_max && d.temperature_2m_min) {
      put('cityWxRange', Math.round(d.temperature_2m_max[0]) + '° / ' + Math.round(d.temperature_2m_min[0]) + '°');
    }
    if (d.precipitation_probability_max && d.precipitation_probability_max[0] != null) {
      put('cityWxRain', d.precipitation_probability_max[0] + '%');
    }
    if (cur.wind_speed_10m != null) put('cityWxWind', Math.round(cur.wind_speed_10m) + ' km/h');
  }

  // ── Jobs and homes in this city (right-hand column) ─────────────
  function esc(s) { var d = document.createElement('div'); d.textContent = s == null ? '' : s; return d.innerHTML; }
  function loadLocal() {
    var main = document.querySelector('.city-page');
    var jobsBox = document.getElementById('cityJobs');
    var homesBox = document.getElementById('cityHomes');
    if (!main || (!jobsBox && !homesBox)) return;
    var name = main.getAttribute('data-city-name');
    var slug = main.getAttribute('data-city-slug');
    if (jobsBox) {
      fetch('/data/jobs.json', { cache: 'no-cache' })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (d) {
          var rows = ((d && d.jobs) || []).filter(function (j) {
            return j.title && j.url && String(j.location || '').toLowerCase().indexOf(name.toLowerCase()) > -1;
          }).sort(function (a, b) { return String(b.first_seen || '').localeCompare(String(a.first_seen || '')); });
          var seen = {};
          rows = rows.filter(function (j) {
            var k = j.title.toLowerCase().replace(/\W+/g, '');
            if (seen[k]) return false;
            seen[k] = 1;
            return true;
          }).slice(0, 5);
          if (!rows.length) return;
          jobsBox.innerHTML = '<h2>Jobs in ' + esc(name) + '</h2><ul class="city-side-list city-jobs">' +
            rows.map(function (j) {
              var meta = [j.company, j.type].filter(Boolean).join(' · ');
              return '<li><a href="' + esc(j.url) + '" target="_blank" rel="noopener">' + esc(j.title) +
                (meta ? '<small>' + esc(meta) + '</small>' : '') + '</a></li>';
            }).join('') + '</ul><p class="city-side-more"><a href="/jobs">All jobs</a></p>';
          jobsBox.hidden = false;
        }).catch(function () {});
    }
    if (homesBox) {
      fetch('/data/property-cities.json', { cache: 'no-cache' })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (d) {
          var rows = ((d && d.cities && d.cities[slug]) || []).slice(0, 4);
          if (!rows.length) return;
          homesBox.innerHTML = '<h2>Homes for sale</h2><ul class="city-homes">' +
            rows.map(function (h) {
              var place = String(h.location || '').split(',')[0].trim() || name;
              var price = String(h.price || '').replace(/^USD\s*/, 'US$');
              var meta = [price, h.beds ? h.beds + (h.beds === '1' ? ' bed' : ' beds') : ''].filter(Boolean).join(' · ');
              return '<li><a href="' + esc(h.url) + '" target="_blank" rel="noopener">' +
                '<img src="' + esc(h.image) + '" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()">' +
                '<span><b>' + esc(place) + '</b><small>' + esc(meta) + '</small></span></a></li>';
            }).join('') + '</ul><p class="city-side-more"><a href="/property">All property</a></p>';
          homesBox.hidden = false;
        }).catch(function () {});
    }
  }

  function loadWeather() {
    var main = document.querySelector('.city-page');
    if (!main) return;
    var name = main.getAttribute('data-city-name');
    var lat = main.getAttribute('data-city-lat');
    var lon = main.getAttribute('data-city-lon');
    if (!lat || !lon) return;
    var url = 'https://api.open-meteo.com/v1/forecast'
            + '?latitude=' + lat
            + '&longitude=' + lon
            + '&current=temperature_2m,weather_code,wind_speed_10m'
            + '&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code'
            + '&timezone=Africa%2FHarare&forecast_days=1';
    fetch(url, { cache: 'no-cache' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (d && d.current) paintWeather(d);
      })
      .catch(function () {});
  }

  // ── Article list refresh ────────────────────────────────────────
  function articleMatchesCity(article, slug) {
    var hay = ((article.title || '') + ' ' + (article.summary || '')).toLowerCase();
    var matchers = {
      'johannesburg': [/\b(johannesburg|joburg|jo'burg|sandton|soweto)\b/i],
      'cape-town': [/\b(cape town|western cape)\b/i],
      'durban': [/\b(durban|ethekwini|kzn)\b|\bkwazulu/i],
      'pretoria': [/\b(pretoria|tshwane)\b/i],
      'gqeberha': [/\b(gqeberha|port elizabeth|nelson mandela bay)\b/i],
      'harare':         [/\bharare\b/i],
      'bulawayo':       [/\bbulawayo\b/i],
      'mutare':         [/\bmutare\b/i, /\bmanicaland\b/i],
      'gweru':          [/\bgweru\b/i, /\bmidlands\b/i],
      'masvingo':       [/\bmasvingo\b/i, /\bgreat zimbabwe\b/i],
      'victoria-falls': [/\bvictoria falls\b/i, /\bvic[\s-]?falls\b/i, /\bhwange\b/i, /\bmosi[\s-]?oa[\s-]?tunya\b/i, /\bvfex\b/i],
    };
    var rules = matchers[slug] || [];
    for (var i = 0; i < rules.length; i++) {
      if (rules[i].test(hay)) return true;
    }
    return false;
  }

  function renderArticle(a, idx) {
    var card = el('article', { class: 'city-article' });
    if (/^(https:\/\/|\/img\/)/.test(a.image || '')) {
      var img = el('img', { class: 'archive-photo', alt: '', loading: 'lazy', referrerpolicy: 'no-referrer', src: a.image });
      img.onerror = function () { img.remove(); };
      card.appendChild(img);
    }
    var body = el('div', { class: 'city-article-body' });
    if (a.category) body.appendChild(el('span', { class: 'city-article-cat', text: a.category }));
    var h3 = el('h3', { class: 'city-article-title' });
    h3.appendChild(el('a', { href: a.outbound && /^https?:\/\//.test(a.source_url) ? a.source_url : mtUrl('/articles/' + a.slug + '.html'), text: a.title }));
    body.appendChild(h3);
    var summary = (a.summary || '').trim();
    if (a.title && summary.toLowerCase().startsWith(a.title.trim().toLowerCase())) {
      summary = summary.slice(a.title.trim().length).replace(/^[\s–—-]+/, '');
    }
    if (summary && summary !== a.author) {
      body.appendChild(el('p', { class: 'city-article-summary', text: summary.slice(0, 240) }));
    }
    if (a.date) {
      var d = new Date(a.date);
      if (!isNaN(d.getTime())) {
        var months = ['January','February','March','April','May','June',
                      'July','August','September','October','November','December'];
        var meta = el('p', { class: 'city-article-meta' });
        meta.appendChild(el('time', { datetime: a.date, text: months[d.getMonth()] + ' ' + d.getDate() + ', ' + d.getFullYear() }));
        body.appendChild(meta);
      }
    }
    card.appendChild(body);
    return card;
  }

  // Cache of all city-filtered articles so chips + search can re-render
  // without re-fetching the JSON on every keystroke / click.
  var _cityArticlesCache = null;
  var _activeCategory = 'all';
  var _activeSearch = '';

  function renderArticlesList(picks) {
    var container = document.getElementById('cityArticles');
    if (!container) return;
    container.querySelectorAll('.city-article:not(.city-article--pinned), .loading-msg').forEach(function (row) { row.remove(); });
    var pinned = container.querySelector('.city-article--pinned');
    var stays = container.querySelector('.city-feed-stays');
    var filtered = _activeCategory !== 'all' || !!_activeSearch.trim();
    if (pinned) pinned.hidden = filtered;
    if (stays) stays.hidden = filtered || picks.length < 10;
    if (!picks.length) {
      var msg = el('p', { class: 'loading-msg', text: 'No articles match this filter yet.' });
      container.appendChild(msg);
      return;
    }
    picks.forEach(function (a, i) {
      container.appendChild(renderArticle(a, i));
      if (stays && i === 9) container.appendChild(stays);
    });
  }

  function applyFilters() {
    var q = _activeSearch.trim().toLowerCase();
    if (!_cityArticlesCache) {
      // The static headlines are searchable while the full archive loads.
      document.querySelectorAll('#cityArticles .city-article').forEach(function (row) {
        var category = row.querySelector('.city-article-cat');
        var matches = _activeCategory === 'all' || (category && category.textContent.trim().toLowerCase() === _activeCategory.toLowerCase());
        row.hidden = !matches || (q && !row.textContent.toLowerCase().includes(q));
      });
      return;
    }
    var picks = _cityArticlesCache.filter(function (a) {
      if (_activeCategory !== 'all' &&
          (a.category || '').toLowerCase() !== _activeCategory.toLowerCase()) {
        return false;
      }
      if (q) {
        var hay = ((a.title || '') + ' ' + (a.summary || '')).toLowerCase();
        if (hay.indexOf(q) === -1) return false;
      }
      return true;
    }).slice(0, 60);
    renderArticlesList(picks);
  }

  function wireChips() {
    var chips = document.querySelectorAll('#cityFilterChips .articles-chip');
    if (!chips.length) return;
    chips.forEach(function (btn) {
      btn.addEventListener('click', function () {
        chips.forEach(function (b) { b.classList.remove('active'); });
        btn.classList.add('active');
        _activeCategory = btn.getAttribute('data-cat') || 'all';
        applyFilters();
      });
    });
  }

  function wireSearch() {
    var input = document.getElementById('citySearch');
    if (!input) return;
    var t;
    input.addEventListener('input', function () {
      clearTimeout(t);
      t = setTimeout(function () {
        _activeSearch = input.value || '';
        applyFilters();
      }, 120);
    });
  }

  function refreshArticles() {
    var main = document.querySelector('.city-page');
    var container = document.getElementById('cityArticles');
    if (!main || !container) return;
    var slug = main.getAttribute('data-city-slug');
    fetch('/' + (window.MT_CONTENT_DIR || 'content') + '/articles/index.json', { cache: 'no-cache' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) {
        if (!Array.isArray(data) || !data.length) return;
        // Newest first
        data.sort(function (a, b) {
          return (b.date || '').localeCompare(a.date || '');
        });
        var picks = [];
        for (var i = 0; i < data.length; i++) {
          var a = data[i];
          if (a && a.slug && !a.draft && articleMatchesCity(a, slug)) picks.push(a);
        }
        if (!picks.length) return;  // keep the static render
        _cityArticlesCache = picks;
        applyFilters();             // honours whatever chip + search are active
      })
      .catch(function () {});
  }

  // ── Cities nav dropdown toggle ─────────────────────────────────
  function wireDropdown() {
    var toggles = document.querySelectorAll('.cities-nav-toggle');
    toggles.forEach(function (t) {
      t.addEventListener('click', function (e) {
        e.preventDefault();
        var wrap = t.closest('.nav-cities-item');
        if (!wrap) return;
        var open = wrap.classList.toggle('is-open');
        t.setAttribute('aria-expanded', open ? 'true' : 'false');
      });
    });
    document.addEventListener('click', function (e) {
      document.querySelectorAll('.nav-cities-item.is-open').forEach(function (wrap) {
        if (!wrap.contains(e.target)) {
          wrap.classList.remove('is-open');
          var t = wrap.querySelector('.cities-nav-toggle');
          if (t) t.setAttribute('aria-expanded', 'false');
        }
      });
    });
  }

  function init() {
    loadWeather();
    loadLocal();
    wireChips();
    wireSearch();
    refreshArticles();
    wireDropdown();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
