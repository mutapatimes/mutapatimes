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
    zone.textContent = enabled ? 'Show Zimbabwe time' : 'Show my local time';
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
        d.hidden=!d.querySelector('summary').textContent.toLowerCase().includes($('mtsearch').value.trim().toLowerCase());
        if(!d.hidden)count++;
      });
      $('mtcount').textContent=count+' players with coverage';
    };
    $('mtsearch').oninput();
  }
})();
