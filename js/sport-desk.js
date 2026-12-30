(() => {
  const $ = id => document.getElementById(id);
  const zone = $('mtzone');
  const times = Array.from(document.querySelectorAll('.mtdesk time'));
  if (zone && !times.length) zone.hidden = true;
  const local = new Intl.DateTimeFormat('en-GB', {
    weekday:'short',day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit',timeZoneName:'short'
  });
  function showLocal(enabled) {
    if (!zone) return;
    times.forEach(t => {
      t.dataset.cat ||= t.textContent;
      t.textContent = enabled ? local.format(new Date(t.dateTime)) : t.dataset.cat;
    });
    zone.textContent = enabled ? 'Zimbabwe time' : 'Local time';
    zone.setAttribute('aria-pressed',String(enabled));
  }
  try {showLocal(localStorage.getItem('mtsport-time')==='local');} catch {}
  zone?.addEventListener('click',()=>{
    const enabled = zone.getAttribute('aria-pressed') !== 'true';
    showLocal(enabled);
    try {localStorage.setItem('mtsport-time',enabled?'local':'cat');} catch {}
  });
  const filters = document.querySelectorAll('.mtfilters button');
  filters.forEach(button=>button.onclick=()=>{
    filters.forEach(b=>b.setAttribute('aria-pressed',String(b===button)));
    document.querySelectorAll('#mtschedule [data-tour]').forEach(d=>d.hidden=!!button.dataset.filter && d.dataset.tour!==button.dataset.filter);
    document.querySelectorAll('#mtplayers section[data-sport]').forEach(d=>d.hidden=!!button.dataset.filter && d.dataset.sport!==button.dataset.filter);
    if($('mtsearch')) $('mtsearch').oninput();
  });
  const sim = document.querySelector('.mtsim');
  if(sim) {
    sim.onchange=()=>{
      const pts = Array.from(sim.querySelectorAll('select')).reduce((n,s)=>n+Number(s.value),7);
      sim.querySelector('output').textContent='Zimbabwe finish on '+pts+' points. '+(pts>10?'Guaranteed top two on points.':pts===10?'Equatorial Guinea can only draw level.':'Equatorial Guinea could still finish above Zimbabwe.');
    };
    sim.onchange();
  }
  if($('mtsearch')) {
    $('mtsearch').oninput=()=>{
      let count=0;
      document.querySelectorAll('.mtplayer').forEach(d=>{
        d.hidden=!(d.querySelector('summary')||d).textContent.toLowerCase().includes($('mtsearch').value.trim().toLowerCase());
        if(!d.hidden && !d.closest('section[hidden]'))count++;
      });
      document.querySelectorAll('#mtplayers section').forEach(sec=>sec.classList.toggle('mtempty',!sec.querySelector('.mtplayer:not([hidden])')));
      $('mtcount').textContent=count+(count===1?' player':' players');
    };
    $('mtsearch').oninput();
  }
})();

(() => {
  const byId = id => document.getElementById('caf'+id);
  if (!byId('items')) return;
  const normal = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
  const entries = Array.from(byId('items').querySelectorAll('a'), a =>
    ({a, year:a.dataset.year, title:normal(a.textContent)}));
  function show(limit=24) {
    const terms=normal(byId('term').value.trim()).split(/\s+/);
    const year=byId('year').value;
    let total=0;
    for(const item of entries) {
      const match=(!year || item.year===year) && terms.every(t=>item.title.includes(t));
      if(match) total++;
      item.a.hidden=!match || total>limit;
    }
    byId('count').textContent=total ? Math.min(limit,total)+' of '+total : '0 releases';
    byId('more').hidden=total<=limit;
    byId('more').onclick=()=>show(limit+24);
  }
  byId('reset').onclick=()=>{byId('term').value=byId('year').value='';show();};
  byId('term').oninput=byId('year').onchange=()=>show();
  byId('controls').hidden=false;
  show();
})();

(() => {
  const pick = document.getElementById('mtround');
  if (!pick) return;
  pick.addEventListener('change', () => {
    document.querySelectorAll('[data-round]').forEach(el => { el.hidden = el.dataset.round !== pick.value; });
  });
})();
