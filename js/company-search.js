(function () {
  const form = document.querySelector('.desk-filter');
  const input = form.querySelector('input');
  const select = form.querySelector('select');
  const rows = document.querySelectorAll('.desk-table tbody tr');
  function apply() {
    let count = 0;
    const term = input.value.trim().toLowerCase();
    for (const row of rows) {
      row.hidden = (select.value && row.dataset.market !== select.value) ||
        !row.cells[0].textContent.toLowerCase().includes(term);
      if (!row.hidden) count++;
    }
    document.getElementById('desk-count').textContent = count === 1 ? '1 company' : count + ' companies';
  }
  form.addEventListener('submit', event => { event.preventDefault(); apply(); });
  form.addEventListener('input', apply);
  form.addEventListener('change', apply);
})();
