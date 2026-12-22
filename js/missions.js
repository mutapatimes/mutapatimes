(function () {
  'use strict';
  const select = document.getElementById('mission-filter');
  if (select) {
    const query = new URL(location.href);
    select.value = query.searchParams.get('mission') || '';
    if (!select.value) select.value = '';
    function filter() {
      document.querySelectorAll('.desk-stories, .desk-index').forEach(group => {
        const rows = Array.from(group.querySelectorAll('article'));
        rows.forEach(row => {
          const link = row.querySelector('.mission-link');
          row.hidden = !!select.value && (!link || link.hash !== '#' + select.value);
        });
        group.hidden = rows.every(row => row.hidden);
      });
    }
    select.parentElement.hidden = false;
    select.addEventListener('change', () => {
      if (select.value) query.searchParams.set('mission', select.value);
      else query.searchParams.delete('mission');
      history.replaceState(null, '', query);
      filter();
    });
    filter();
    return;
  }

  const query = document.getElementById('mission-query');
  const news = document.getElementById('mission-news');
  const rows = Array.from(document.querySelectorAll('.mission-list article'));
  const normalize = s => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').trim();
  function update() {
    const term = normalize(query.value);
    let shown = 0;
    rows.forEach(row => {
      const text = [row.id, row.dataset.alias, row.querySelector('h2').textContent, row.querySelector('p').textContent].join(' ');
      const match = term.length < 3 ? normalize(text).split(/\W+/).some(word => word.startsWith(term)) : normalize(text).includes(term);
      row.hidden = !match || (news.checked && !Number(row.dataset.news));
      if (!row.hidden) shown++;
    });
    document.getElementById('mission-count').textContent = shown ? shown + ' of ' + rows.length + ' missions' : 'No matches. Try another name or clear filters.';
  }
  function reset() {
    query.value = '';
    news.checked = false;
    update();
  }
  document.querySelector('.mission-tools').hidden = false;
  query.addEventListener('input', update);
  news.addEventListener('change', update);
  document.getElementById('mission-reset').addEventListener('click', reset);
  window.addEventListener('hashchange', () => {
    const target = document.getElementById(location.hash.slice(1));
    if (target && target.hidden && rows.includes(target)) { reset(); target.scrollIntoView(); }
  });
  update();
})();
