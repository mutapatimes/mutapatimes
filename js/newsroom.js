(() => {
  const byId = id => document.getElementById(id);
  const button = byId('fresh-news');
  if (!button) return;
  const storageKey = 'mt-edition-visit';
  const options = {credentials:'omit', referrerPolicy:'no-referrer', cache:'no-cache'};
  const snapshotUrl = 'https://raw.githubusercontent.com/mutapatimes/mutapatimes/main/data/newsroom.json';
  const hour = 3600000;
  const visible = a => !_spotlightUrls[a.url] && (a.isCmsArticle || (!a.isLocal && !isLocalZimSource(a.source)));
  const key = a => a.title.toLowerCase().replace(/[^a-z0-9]/g,'').slice(0,60);
  let lastCheck = 0, pending = [], snapshot, previous;
  try { previous = JSON.parse(localStorage.getItem(storageKey)); } catch {}

  const zone = 'Africa/Harare';
  const format = options => new Intl.DateTimeFormat('en-GB',{timeZone:zone,...options});
  const date = format({weekday:'long',day:'numeric',month:'long',year:'numeric'});
  const clock = format({hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
  const shortDate = format({day:'numeric',month:'short'});
  const isoDay = new Intl.DateTimeFormat('sv-SE',{timeZone:zone});
  let latest = 0;
  function masthead() {
    const now = new Date();
    const day = byId('paper-date');
    if (!day) return;
    day.dateTime = isoDay.format(now);
    day.textContent = date.format(now);
    const time = byId('paper-clock');
    time.dateTime = now.toISOString();
    time.textContent = clock.format(now)+' CAT';
    if (!latest) return;
    const update = byId('paper-update');
    const stamp = update.querySelector('time');
    stamp.dateTime = new Date(latest).toISOString();
    stamp.textContent = (isoDay.format(latest) === day.dateTime ? '' : shortDate.format(latest)+', ')+clock.format(latest);
    stamp.title = 'Newest story published '+date.format(latest)+' at '+clock.format(latest)+' CAT';
    update.hidden = false;
  }
  function updateEdition() {
    latest = _allMainArticles.reduce((max,a) => {
      const t = Date.parse(a.publishedAt);
      return t > max && t <= Date.now() && (visible(a) || _spotlightUrls[a.url]) ? t : max;
    },0);
    masthead();
  }
  function tick() {
    masthead();
    setTimeout(tick,60000-Date.now()%60000);
  }
  tick();
  document.addEventListener('visibilitychange',masthead);
  document.addEventListener('mt:feed-ready',updateEdition);

  async function get(url) {
    const res = await fetch(url, {...options, signal:AbortSignal.timeout(10000)});
    if (!res.ok) throw Error(res.status);
    return res.json();
  }
  function node(tag, text) {
    const el = document.createElement(tag);
    if (text) el.textContent = text;
    return el;
  }
  function link(text, url) {
    const el = node('a', text);
    if (/^(\/[^/]|https:\/\/(news\.google\.com|thediplomat\.co\.zw)\/)/.test(url)) el.href = url;
    return el;
  }
  function section(id, heading, rows, note) {
    const el = byId(id);
    el.hidden = !rows.length;
    const list = node('ol');
    list.append(...rows);
    el.replaceChildren(node('h3', heading));
    if (note) el.append(node('small', note));
    el.append(list);
  }
  function renderDesk(data) {
    const groups = data.trends.map(g => g.filter(a => allowedWireHeadline(a) &&
      Date.now()-Date.parse(a.publishedAt) < 72*hour)).filter(g => g.length > 1);
    section('coverage','Trending across publications',groups.map(group => {
      const li = node('li'), details = node('details');
      details.append(node('summary',group.length+' publishers'));
      group.forEach(a => details.append(link(a.source,a.url)));
      li.append(link(group[0].title,group[0].url),details);
      return li;
    }), 'Past 72 hours');
    const events = data.events.concat(_allMainArticles.filter(isOriginalStory).slice(0,2)
      .map(a => ({label:a.title,url:a.url,at:a.publishedAt})));
    section('activity','Around the newsroom',events.filter(e => Date.now()-Date.parse(e.at)<168*hour)
      .sort((a,b) => Date.parse(b.at)-Date.parse(a.at)).slice(0,6).map(e => {
        const li = node('li');
        const time = node('time',new Date(e.at).toLocaleString('en-GB',{
          day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',timeZone:'Africa/Harare'
        }));
        time.dateTime = e.at;
        li.append(time,link(e.label,e.url));
        return li;
      }), 'Harare time');
  }
  function visit(data) {
    const now = Date.now();
    if (previous && now-previous.at >= hour/2 && now-previous.at <= 168*hour) {
      const count = k => data[k].filter(id => !previous[k].includes(id)).length;
      const stories = _allMainArticles.filter(a => visible(a) && Date.parse(a.publishedAt)>previous.at).length;
      const bar = byId('since-visit');
      for (const [n,single,plural,url] of [[stories,'story','stories','#main-stories'],
        [count('jobs'),'job','jobs','/jobs'],[count('homes'),'property','properties','/property']]) {
        if (n) bar.append(link(n+' new '+(n===1 ? single : plural),url));
      }
      if (bar.childElementCount) {
        bar.prepend(node('strong','Since your last visit'));
        bar.hidden = false;
      }
    }
    try { localStorage.setItem(storageKey,JSON.stringify({at:now,jobs:data.jobs,homes:data.homes})); } catch {}
  }
  function merge() {
    _allMainArticles.push(...pending);
    pending = [];
    sortArticles(_allMainArticles);
    updateEdition();
    button.hidden = true;
  }
  button.onclick = () => {
    _activeSort = byId('sort-select').value = 'newest';
    merge();
    document.querySelector('.category-chip[data-category="all"]').click();
    document.querySelector('.feed-label').scrollIntoView({block:'start'});
  };
  async function refresh() {
    if (document.hidden || Date.now()-lastCheck < 180000) return;
    lastCheck = Date.now();
    get('https://mosimarket.com/api/v1/mutapa/most-read?include=countries').then(result => {
      const rows = Array.isArray(result) ? result : result.popular;
      section('popular','Most read',rows.map(a => {
        const li = node('li');
        li.append(link(a.title,a.url));
        return li;
      }),'Past seven days');
      const panel = byId('geography');
      if (!panel || !Intl.DisplayNames) return;
      const regions = new Intl.DisplayNames('en', {type:'region', fallback:'none'});
      const names = (result.countries || []).filter(code => /^[A-Z]{2}$/.test(code))
        .map(code => regions.of(code)).filter(Boolean);
      panel.hidden = names.length < 2;
      if (!panel.hidden) {
        const list = new Intl.ListFormat('en').format(names);
        panel.replaceChildren(node('h3','Where we’re read'),
          node('small','Past seven days'), node('p',list),
          node('small','Based on approximate locations of engaged reads.'));
      }
    }).catch(() => {});
    const [data,cms] = await Promise.all([
      get(snapshotUrl).catch(() => get('/data/newsroom.json')).catch(() => snapshot),
      snapshot ? get('/data/home-articles.json').catch(() => []) : []
    ]);
    if (!data) return;
    const known = new Set(_allMainArticles.flatMap(a => [a.url,key(a)]));
    const candidates = cms.concat(data.stories).filter(a => {
      if (!recentMainStory(a) || !allowedWireHeadline(a) || known.has(a.url) || known.has(key(a))) return false;
      known.add(key(a));
      known.add(a.url);
      return true;
    });
    const accepted = new Set(candidates);
    pending = deduplicateByTopic(_allMainArticles.concat(candidates),.4).filter(a => accepted.has(a));
    if (!snapshot) {
      if (pending.length && scrollY < 20) {
        merge();
        renderMainStories(_allMainArticles);
      }
      visit(data);
    }
    snapshot = data;
    const n = pending.filter(visible).length;
    button.textContent = n+' new '+(n===1?'story':'stories');
    button.hidden = !n;
    renderDesk(data);
  }
  document.addEventListener('mt:feed-ready', () => {
    refresh();
    setInterval(refresh,180000);
    document.addEventListener('visibilitychange',refresh);
  },{once:true});
})();
