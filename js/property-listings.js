/**
 * Live property listings — renders data/property-selection.json
 * (scraped from property.co.zw every 6h by GitHub Actions).
 */
(function () {
  var DATA_URL = 'data/property-selection.json';
  var grid = document.getElementById('listingsGrid');
  var meta = document.getElementById('listingsMeta');
  if (!grid) return;

  function escapeHtml(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function relativeAge(iso) {
    if (!iso) return '';
    var then = new Date(iso).getTime();
    if (isNaN(then)) return '';
    var diffMin = Math.round((Date.now() - then) / 60000);
    if (diffMin < 1) return 'updated just now';
    if (diffMin < 60) return 'updated ' + diffMin + ' min ago';
    var diffHr = Math.round(diffMin / 60);
    if (diffHr < 24) return 'updated ' + diffHr + ' hr ago';
    var diffDay = Math.round(diffHr / 24);
    return 'updated ' + diffDay + ' day' + (diffDay === 1 ? '' : 's') + ' ago';
  }

  function renderCard(l) {
    var amenities = '';
    if (l.beds) amenities += '<span>' + escapeHtml(l.beds) + ' bed</span>';
    if (l.baths) amenities += '<span>' + escapeHtml(l.baths) + ' bath</span>';

    var img = l.image
      ? '<div class="prop-listing-image" style="background-image:url(\'' +
        escapeHtml(l.image) + '\')"></div>'
      : '<div class="prop-listing-image"></div>';

    return (
      '<a class="prop-listing-card" href="' + escapeHtml(l.url) +
      '" target="_blank" rel="noopener">' +
        img +
        '<div class="prop-listing-body">' +
          (l.price ? '<p class="prop-listing-price">' + escapeHtml(l.price) + '</p>' : '') +
          '<p class="prop-listing-title">' + escapeHtml(l.title) + '</p>' +
          (l.location ? '<p class="prop-listing-location">' + escapeHtml(l.location) + '</p>' : '') +
          (amenities ? '<div class="prop-listing-amenities">' + amenities + '</div>' : '') +
        '</div>' +
      '</a>'
    );
  }

  function render(data) {
    var query = new URLSearchParams(location.search);
    var tabs = document.querySelectorAll('.listing-tabs button');
    var current = query.get('listing') === 'rent' ? 'rentals' : 'listings';
    var filter = document.createElement('div');
    filter.className = 'service-controls';
    filter.innerHTML = '<input type="search" aria-label="Suburb or city" placeholder="Suburb or city">' +
      '<select aria-label="Minimum bedrooms"><option value="0">Any bedrooms</option><option value="1">1+ bedrooms</option><option value="2">2+ bedrooms</option><option value="3">3+ bedrooms</option><option value="4">4+ bedrooms</option></select>' +
      '<button type="button">Clear filters</button>';
    grid.before(filter);
    var area = filter.querySelector('input'), beds = filter.querySelector('select');
    area.value = query.get('area') || '';
    if (/^[1-4]$/.test(query.get('beds'))) beds.value = query.get('beds');
    function select() {
      var heading = document.querySelector('.prop-listings-header .prop-section-title');
      if (heading) heading.textContent = current === 'rentals' ? 'Monthly rentals' : 'For sale above US$300,000';
      var term = area.value.trim().toLowerCase();
      var rows = (data[current] || []).filter(function (row) {
        return (row.location || '').toLowerCase().includes(term) &&
          (!Number(beds.value) || Number(row.beds) >= Number(beds.value));
      });
      tabs.forEach(function (tab) {
        tab.setAttribute('aria-pressed', String(tab.dataset.list === current));
      });
      grid.innerHTML = rows.length ? rows.map(renderCard).join('') :
        '<p class="prop-listings-error">No listings match these filters.</p>';
      var date = current === 'rentals' ? data.rentals_fetched_at : data.fetched_at;
      if (meta) meta.textContent = rows.length + ' listings · Highest price first' + (date ? ' · ' + relativeAge(date) : '');
    }
    function update() {
      query.set('listing', current === 'rentals' ? 'rent' : 'sale');
      if (area.value) query.set('area', area.value); else query.delete('area');
      if (+beds.value) query.set('beds', beds.value); else query.delete('beds');
      history.replaceState(history.state, '', '?' + query + location.hash);
      select();
    }
    tabs.forEach(function (tab) {
      tab.addEventListener('click', function () { current = tab.dataset.list; update(); });
    });
    area.addEventListener('input', update);
    beds.addEventListener('change', update);
    filter.querySelector('button').onclick = function () { area.value = ''; beds.value = '0'; update(); };
    select();
  }

  fetch(DATA_URL, { cache: 'no-cache' })
    .then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    })
    .then(render)
    .catch(function (err) {
      grid.innerHTML = '<p class="prop-listings-error">Listings unavailable. <a href="https://www.property.co.zw/houses-for-sale" target="_blank" rel="noopener">View on property.co.zw</a></p>';
      if (window.console) console.warn('Property listings fetch failed:', err);
    });
})();
