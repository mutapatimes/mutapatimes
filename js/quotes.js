(() => {
  const table = document.querySelector('.vfex-table');
  const search = document.querySelector('#quote-search');
  if (!table || !search) return;
  const body = table.tBodies[0], rows = [...body.rows];
  const status = document.querySelector('#quote-status');
  search.addEventListener('input', () => {
    const term = search.value.trim().toLowerCase();
    let count = 0;
    for (const row of rows) {
      row.hidden = ![row.cells[0],row.cells[1]].some(c => c.textContent.toLowerCase().includes(term));
      if (!row.hidden) count++;
    }
    status.hidden = !term;
    status.textContent = count ? count+' of '+rows.length+' companies' : 'No matches. Try another name or symbol.';
  });
  const headers = [...table.tHead.rows[0].cells];
  headers.forEach((th, i) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = th.textContent;
    th.replaceChildren(button);
    button.onclick = () => {
      const asc = th.hasAttribute('aria-sort') ? th.getAttribute('aria-sort')==='descending' : i<2;
      headers.forEach(cell => cell.removeAttribute('aria-sort'));
      th.setAttribute('aria-sort',asc?'ascending':'descending');
      rows.sort((a,b) => {
        const x=a.cells[i].textContent.trim(), y=b.cells[i].textContent.trim();
        const sign=asc?1:-1;
        if (i<2) return sign*x.localeCompare(y);
        const number=s => parseFloat(s.replace(/US\$|,|\+/g,'').replace('−','-'));
        const m=number(x), n=number(y);
        if (isNaN(m)||isNaN(n)) return Number(isNaN(m))-Number(isNaN(n));
        return sign*(m-n);
      });
      body.append(...rows);
    };
  });
})();
