(function () {
  const school = document.getElementById('school-compare');
  const panel = school || document.getElementById('company-compare');
  if (!panel) return;
  const params = new URLSearchParams(location.search);
  if (school && params.get('city')) {
    const place = document.querySelector('#sdSearch');
    place.value = params.get('city');
    place.dispatchEvent(new Event('input'));
  }
  const selected = params.get('compare');
  if (selected) panel.open = true;
  const controls = panel.querySelector('.service-controls');
  const results = panel.querySelector('.service-comparison');
  const fields = school ? {city:'Town',section:'Section',grades:'Grades',intake:'Intake',boarding:'Boarding',curriculum:'Curriculum'} :
    {market:'Exchange',sector:'Industry',date:'Close date',price:'Price',change:'Daily change',volume:'Shares traded'};
  function node(parent,tag,label) {
    const child = document.createElement(tag);
    if (label != null) child.textContent = label;
    parent.appendChild(child);
    return child;
  }
  fetch('/data/'+(school?'school':'company')+'-comparison.json').then(r=>r.json()).then(data=>{
    const entries = Object.entries(data).sort((a,b)=>a[1].name.localeCompare(b[1].name));
    const selects = [0,1].map(i=>{
      const select = node(controls,'select');
      const label = (school?'School ':'Company ')+(i+1);
      select.setAttribute('aria-label',label);
      select.add(new Option(label,''));
      for(const [key,item] of entries) {
        const option = new Option(item.name,key);
        option.selected = !i && (school ? item.url.endsWith('/'+selected+'.html') : key===selected);
        select.add(option);
      }
      select.addEventListener('change',show);
      return select;
    });
    function show() {
      results.replaceChildren();
      const chosen = selects.filter(s=>s.value).map(s=>data[s.value]);
      if (!chosen.length) return;
      if (chosen[0]===chosen[1]) {
        results.textContent='Choose two different entries.';
        return;
      }
      const table = node(results,'table');
      const top = node(table,'tr');
      node(top,'th',school?'School':'Company');
      for(const item of chosen) node(node(top,'th'),'a',item.name).href=item.url;
      for(const [key,label] of Object.entries(fields)) {
        if (chosen.every(item=>!item[key] && item[key]!==0)) continue;
        const row=node(table,'tr');
        node(row,'th',label).scope='row';
        for(const item of chosen) node(row,'td',item[key]===0?'0':item[key]||'—');
      }
      node(results,'small','— means the source did not supply this field.');
    }
    show();
  }).catch(()=>{results.textContent='Comparison data is currently unavailable.'});
})();
