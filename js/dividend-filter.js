(() => {
  const filter = document.getElementById('notice-filter');
  const months = [...document.querySelectorAll('details.market-notices')];
  const expanded = months.map(m => m.open);
  function update() {
    const term = filter.value.trim().toLowerCase();
    let count = 0;
    months.forEach((month,i) => {
      const notices = [...month.querySelectorAll('p')];
      for (const notice of notices) {
        notice.hidden = !notice.textContent.toLowerCase().includes(term);
        if (!notice.hidden) count++;
      }
      month.hidden = !notices.some(n => !n.hidden);
      month.open = term ? !month.hidden : expanded[i];
    });
    document.getElementById('notice-count').textContent = term ? count+' matching '+(count===1?'notice':'notices') : '';
  }
  filter.addEventListener('input', update);
})();
