'use strict';
(() => {
const $ = s => document.querySelector(s), page=document.body.dataset.page;
const html=(s,v)=>{if($(s)) $(s).innerHTML=v};
const txt=(s,v)=>{if($(s)) $(s).textContent=v};
const esc=s=>String(s??'').replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
const url=u=>/^https?:\/\/[^/]|^\/(?![\/\\])/.test(u)?esc(u):'#';
const format=(v,n=2)=>Number(v).toLocaleString('zh-CN',{minimumFractionDigits:n,maximumFractionDigits:n});
const dt=(x,options={},timeZone='Africa/Harare')=>new Date(x).toLocaleString('zh-CN',{timeZone,...options});
const hour=(v,z)=>dt(v,{hour:'2-digit',minute:'2-digit',hour12:false},z);
const stamp=x=>dt(x,{year:'numeric',month:'2-digit',day:'2-digit'})+' '+hour(x);
function clocks(){
 const now=Date.now();
 txt('#date',dt(now,{year:'numeric',month:'long',day:'numeric'}));
 txt('#clock','哈拉雷 '+hour(now)+'　 北京 '+hour(now,'Asia/Shanghai'));
}
clocks();setInterval(clocks,15000);
async function data(name){
 const r=await fetch('/'+name+'.json',{cache:'no-cache',signal:AbortSignal.timeout(18000)});
 if(!r.ok) throw Error(name);
 return r.json();
}
const labels={USD:'美元',CNY:'人民币',ZWG:'津巴布韦金元',ZAR:'南非兰特',GBP:'英镑',EUR:'欧元',BWP:'博茨瓦纳普拉',AUD:'澳元',CAD:'加元',MZN:'莫桑比克梅蒂卡尔',ZMW:'赞比亚克瓦查',AED:'阿联酋迪拉姆'};
const options=(pairs,sel)=>pairs.map(([k,v])=>'<option value="'+esc(k)+'"'+(k===sel?' selected':'')+'>'+esc(v)+'</option>').join('');
const select=(id,name,pairs,sel)=>'<select id="'+id+'" aria-label="'+name+'">'+options(pairs,sel)+'</select>';
let rates,fxDate;
const valid=c=>Number.isFinite(rates?.[c])&&rates[c]>0;
const currencies=()=>Object.keys(labels).filter(valid);
const currencyOptions=()=>currencies().map(c=>[c,c+' '+labels[c]]);
const stale=(date,h)=>Date.now()-Date.parse(date)>h*3600000;
function converter(){
 if(!$('#convert'))return;
 const prior=id=>$('#'+id)?.value;
 const a=prior('amount')??'100',from=prior('from')||'USD',to=prior('to')||'CNY';
 const list=currencyOptions();
 html('#convert','<div class="money"><label>金额<input id="amount" type="number" min="0" step="any" inputmode="decimal" value="'+esc(a)+'"></label>'+
 '<div class="pair">'+select('from','原币种',list,from)+'<button id="swap" aria-label="互换币种">⇄</button>'+select('to','目标币种',list,to)+'</div>'+
 '<output id="sum" aria-live="polite"></output><div id="unit"></div></div><small><a href="https://www.exchangerate-api.com/" rel="noopener">ExchangeRate-API</a> · '+stamp(fxDate)+(stale(fxDate,48)?' · 数据可能过期':'')+'</small>');
 function calc(){
  const n=$('#amount').valueAsNumber,x=$('#from').value,y=$('#to').value,k=rates[y]/rates[x];
  txt('#sum',n>=0&&Number.isFinite(n*k)?format(n*k)+' '+y:'请输入有效的非负金额');
  txt('#unit','1 '+x+' ≈ '+format(k,6)+' '+y);
  if(page==='fx')html('#table','<h2>1 '+x+' 可兑换</h2><table><thead><tr><th>币种</th><th>参考汇率</th></tr></thead><tbody>'+currencies().filter(c=>c!==x).map(c=>'<tr><td>'+labels[c]+' · '+c+'</td><td>'+format(rates[c]/rates[x],6)+'</td></tr>').join('')+'</tbody></table>');
 }
 $('#amount').oninput=$('#from').onchange=$('#to').onchange=calc;
 $('#swap').onclick=()=>{const c=$('#from').value;$('#from').value=$('#to').value;$('#to').value=c;calc()};
 calc();
}
async function fx(){
 try{
  const f=await data('data/fx-rates');
  if(f.base!=='USD'||!['CNY','USD','ZWG','ZAR'].every(c=>Number.isFinite(f.rates[c])&&f.rates[c]>0)||!Number.isFinite(Date.parse(f.as_of)))throw Error();
  rates=f.rates;fxDate=f.as_of;
  html('#quotes',['CNY','ZWG','ZAR'].map(c=>'<a href="/zh/fx/">USD / '+c+' <b>'+format(rates[c],4)+'</b></a>').join('')+'<small>汇率 '+dt(fxDate,{month:'numeric',day:'numeric'})+(stale(fxDate,48)?' · 待更新':'')+'</small>');
  converter();
 }catch{
  if(!rates){txt('#quotes','汇率暂不可用');txt('#convert','无法读取汇率，请稍后重试。')}
 }
}
async function weather(){
 try{
  const w=await data('data/weather'),h=w.cities.find(c=>c.city==='Harare');
  txt('#weather','哈拉雷 '+h.current_temp+'°C　'+dt(w.fetched_at,{month:'numeric',day:'numeric'})+' '+hour(w.fetched_at)+' 记录');
 }catch{txt('#weather','哈拉雷天气暂不可用')}
}
weather();
const category={Education:'教育',Culture:'文化',SPOTLIGHT:'要闻',BUSINESS:'商业',ENTERTAINMENT:'文娱',SPORTS:'体育',HEALTH:'健康',TECHNOLOGY:'科技',SCIENCE:'科学',Business:'商业',Economy:'财经',Sport:'体育',Sports:'体育',Entertainment:'文娱',Health:'健康',Tech:'科技',Science:'科学',Technology:'科技',Politics:'时政',Travel:'旅行',Policy:'政策'};
let rows=[],tab=['china','business'].includes(page)?'全部':'最新',limit=15;
const search=$('form[role=search]'),query=search.elements.q;
query.value=new URLSearchParams(location.search).get('q')||'';
function stories(){
 const q=query.value.trim().toLowerCase();
 const list=rows.filter(r=>{
  if(page==='business'&&(!r.biz||tab!=='全部'&&r.biz!==tab))return false;
  if(tab==='商业财经'&&!r.biz)return false;
  if(page==='china'&&!r.tags.length)return false;
  if(tab==='最新'&&!q&&r.region!=='ZW')return false;
  if(tab==='中国相关'&&!r.tags.length)return false;
  if(tab==='津巴布韦版'&&r.region!=='ZW'||tab==='南非版'&&r.region!=='ZA')return false;
  if(['台湾','香港','澳门','中资企业'].includes(tab)&&!r.tags.includes(tab))return false;
  return !q||[r.t,r.zh,r.s,r.biz,r.region==='ZW'?'津巴布韦':'南非',...r.tags,category[r.c],r.c].join(' ').toLowerCase().includes(q);
 });
 html('#stories',list.slice(0,limit).map(r=>'<article><a href="'+url(r.u)+'"><h3 lang="'+(r.zh?'zh-Hans':'en')+'">'+esc(r.zh||r.t)+'</h3>'+
 '<div class="by"><em>'+esc((page==='business'||tab==='商业财经'?r.biz:'')||r.tags.join(' · ')||category[r.c]||r.c||'新闻')+'</em> '+esc(r.s)+'　'+(r.region==='ZA'?'南非版':'津巴布韦版')+'　'+(r.u.startsWith('http')?'外部来源 ↗':'原文 →')+'</div></a><time datetime="'+new Date(r.d*1000).toISOString()+'">'+stamp(r.d*1000)+'</time></article>').join('')||'<p>未找到报道。请尝试英文关键词或更换分类。</p>');
 $('#more').hidden=list.length<=limit;
 txt('#more','加载更多 · 还剩 '+Math.max(0,list.length-limit)+' 篇');
 txt('#feedStatus',list.length+' 篇　·　'+(list.length?'最新发布 '+stamp(list[0].d*1000)+'　·　':'')+'每 5 分钟检查更新');
}
function tabs(){
 const names=page==='business'?['全部','企业动态','金融市场','矿业能源','经济贸易']:page==='china'?['全部','津巴布韦版','南非版','台湾','香港','澳门','中资企业']:['最新','商业财经','中国相关','台湾','香港','中资企业'];
 html('#tabs',names.map((n,i)=>'<button data-index="'+i+'" aria-pressed="'+(tab===n)+'">'+n+'</button>').join(''));
 $('#tabs').onclick=e=>{
  const button=e.target.closest('button[data-index]');
  if(!button)return;
  tab=names[button.dataset.index];limit=15;
  $('#tabs').querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',b===button));
  stories();
 };
}
let loading=false;
async function refresh(manual=false){
 if(loading)return;
 loading=true;
 $('#refresh').disabled=true;
 try{
  const next=await data('zh/news');
  if(!next.items?.length)throw Error();
  const changed=JSON.stringify(rows)!==JSON.stringify(next.items);
  rows=next.items;
  if(changed||manual){
   stories();
   if(manual)$('#feedStatus').prepend(changed?'已更新　':'已是最新收录　');
   const lead=$('.lead a')?.getAttribute('href');
   html('#heads',rows.filter(r=>r.biz&&r.u!==lead).slice(0,5).map(r=>'<p><a href="'+url(r.u)+'">'+esc(r.zh||r.t)+'</a></p>').join(''));
  }
 }catch{txt('#feedStatus','暂时无法连接，已保留上次读取的报道。请重试。')}
 finally{loading=false;$('#refresh').disabled=false}
}
if($('#feed')){
 if(page==='business')query.placeholder='搜索津巴布韦商业新闻';
 if(page==='china')query.placeholder='搜索中国相关报道';
 tabs();
 $('#refresh').onclick=()=>refresh(true);
 $('#more').onclick=()=>{limit+=15;stories()};
 search.onsubmit=e=>{
  e.preventDefault();limit=15;stories();
  history.replaceState(null,'',location.pathname+'?q='+encodeURIComponent(query.value)+'#feed');
  $('#feed').scrollIntoView();
 };
 query.addEventListener('search',()=>{if(!query.value){limit=15;stories()}});
 refresh();
 setInterval(()=>{if(!document.hidden)refresh()},300000);
 document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh()});
}
const minerals={Lithium:'锂',Gold:'黄金',Asbestos:'石棉',Coal:'煤',Diamond:'钻石',General:'综合',Iron:'铁',Nickel:'镍','Platinum group':'铂族金属'};
const types={Boarding:'寄宿',Day:'走读','Weekly boarding · Day':'周寄宿或走读',Senior:'中学',Primary:'小学',Girls:'女校',Boys:'男校',Harare:'哈拉雷',Bulawayo:'布拉瓦约'};
const usd=r=>Number(String(r.price).replace(/^USD\s*|,/g,''))||0;
function price(v,c){return v?c+' '+format(v*(c==='USD'?1:rates[c]),0):'—'}
function listing(r,c='USD',rent=false){
 return '<a class="house" href="'+url(r.url)+'" rel="noopener" target="_blank"><div class="photo">'+(r.image?'<img src="'+url(r.image)+'" alt="" loading="lazy" referrerpolicy="no-referrer">':'')+'</div><div class="details"><b>'+(rent?'月租 ':'售价 ')+esc(usd(r)?price(usd(r),c):r.price||'面议')+'</b>'+
 '<h3>'+esc(r.location||r.title)+'</h3><span>'+[r.beds?r.beds+' 卧':'',r.baths?r.baths+' 卫':''].filter(Boolean).map(esc).join(' · ')+'　查看房源 ↗</span><p lang="en">'+esc(r.title)+'</p></div></a>';
}
document.addEventListener('error',e=>{if(e.target.matches?.('.photo img'))e.target.parentElement.textContent='暂无图片'},true);
const input='<input id="find" type="search" aria-label="搜索目录" placeholder="输入名称、城市或关键词">';
function historyTable(){
 if(!window.PROPERTY_DATA)return txt('#market','历史数据暂不可用');
 const p=window.PROPERTY_DATA;
 const names=['全国',...p.regions,...p.categories];
 html('#market',select('region','历史价格地区或类别',names.map(n=>[n,n]))+'<div id="trend"></div><p>来源：Property.co.zw。历史价格按所选币种的参考汇率折算，缺失值显示为 —。</p><a href="/property.html">完整英文市场报告与图表 →</a>');
 $('#region').onchange=()=>{
  const k=$('#region').value,c=$('#currency').value;
  html('#trend','<table><thead><tr><th>年份</th><th>售价</th><th>月租</th><th>售价同比</th></tr></thead><tbody>'+p.years.map(y=>{
   const r=(k==='全国'?p.market[y]:p.regionData[y]?.[k]||p.categoryData[y]?.[k])||{};
   return '<tr><td>'+y+'</td><td>'+price(r.sale,c)+'</td><td>'+price(r.rent,c)+'</td><td>'+(r.sale&&r.salePct!=null?(r.saleDir<0?'−':r.saleDir>0?'+':'')+Math.abs(r.salePct)+'%':'—')+'</td></tr>';
  }).join('')+'</tbody></table>');
 };
 $('#region').onchange();
}
async function houses(){
 try{
  const source=await data('data/property-listings'),homes=source.listings;
  if(!homes.length)throw Error();
  if(page!=='property')return html('#picks',homes.slice(0,3).map(r=>listing(r)).join(''));
  let rent=new URLSearchParams(location.search).get('type')==='rent';
  const rentals=source.rentals||[];
  function choose(value){
   rent=value;
   const link=new URL(location.href);
   link.searchParams.set('type',rent?'rent':'sale');
   history.replaceState(null,'',link);
   render();
  }
  $('#sale').onclick=()=>choose(false);
  $('#rent').onclick=()=>choose(true);
  html('#filters',input+select('currency','价格币种',rates?currencyOptions():[['USD','USD 美元']],'USD')+
   select('beds','卧室数量',[['0','不限卧室'],['2','至少 2 卧'],['3','至少 3 卧'],['4','至少 4 卧'],['5','至少 5 卧']])+
   select('sort','排序',[['0','最新收录'],['1','价格从低到高'],['-1','价格从高到低']]));
  historyTable();
  function render(){
   const q=$('#find').value.trim().toLowerCase().replace('哈拉雷','harare').replace('布拉瓦约','bulawayo');
   $('#sale').setAttribute('aria-pressed',String(!rent));
   $('#rent').setAttribute('aria-pressed',String(rent));
   const when=rent?source.rentals_fetched_at:source.fetched_at;
   txt('#source','Property.co.zw'+(when?' · '+stamp(when)+(stale(when,24)?' · 待更新':''):''));
   const list=(rent?rentals:homes).filter(r=>(r.title+' '+r.location).toLowerCase().includes(q)&&(!+$('#beds').value||+r.beds>=+$('#beds').value));
   const order=Number($('#sort').value);
   if(order)list.sort((a,b)=>!usd(a)-!usd(b)||(usd(a)-usd(b))*order);
   txt('#count',list.length+(rent?' 套出租房源':' 套在售房源')+' · 点击查看原始报价及联系方式，价格与房源状态以发布方为准。');
   html('#results',list.map(r=>listing(r,$('#currency').value,rent)).join('')||(rent&&!rentals.length?'暂无出租房源。<a href="https://www.property.co.zw/houses-for-rent">查看原始租房列表 →</a>':'没有符合条件的房源。'));
   $('#region')?.onchange();
  }
  $('#filters').oninput=render;render();
 }catch{html(page==='property'?'#count':'#picks','暂无房源。<a href="/property.html">英文房产页 →</a>')}
}
async function directory(){
 const school=page==='schools';
 try{
  const d=await data(school?'data/ats-schools':'data/mines');
  const list=school?d.schools:d.mines;
  const fields=school?{province:'省市',section:'学段',boarding:'住宿',gender:'学校类型'}:{commodity:'矿种'};
  const label=k=>minerals[k]||types[k]||k;
  html('#filters',input+Object.entries(fields).map(([key,name])=>select(key,name,[['','全部'+name],...Array.from(new Set(list.map(r=>r[key]).filter(Boolean))).sort().map(k=>[k,label(k)])])).join('')+'<button id="reset">重置</button>');
  txt('#source',(school?'ATS · '+d.fetched:'矿山索引 · '+d.fetched_at)+' 整理');
  function render(){
   const q=$('#find').value.trim().toLowerCase();
   const matched=list.filter(r=>Object.keys(fields).every(k=>!$('#'+k).value||$('#'+k).value===r[k])&&[r.name,r.city,r.province,r.commodity,r.wp?.location_label,r.wp?.operator_label,...Object.keys(fields).map(k=>label(r[k]))].join(' ').toLowerCase().includes(q));
   txt('#count',matched.length+' / '+list.length+(school?' 所学校 · 未注明的学段及住宿信息请向学校核实。':' 处矿山 · 含历史矿区，名录不代表当前运营状态。'));
   html('#results',matched.map(r=>{
    const meta=school?[r.city,label(r.province),label(r.section),label(r.boarding),label(r.gender)]:[r.wp?.location_label,r.wp?.operator_label];
    return '<a class="entry" href="/'+(school?'schools':'mining')+'/'+encodeURIComponent(r.slug)+'.html"><em>'+esc(school?'ATS · '+(label(r.section)||'独立学校'):label(r.commodity))+'</em><h3>'+esc(r.name)+'</h3><p>'+meta.filter(Boolean).map(esc).join(' · ')+'</p><small>英文详情 ↗</small></a>';
   }).join('')||'没有匹配项，请调整筛选条件。');
  }
  $('#filters').oninput=render;
  $('#reset').onclick=()=>{$('#filters').querySelectorAll('input,select').forEach(el=>el.value='');render()};
  render();
 }catch{html('#count','无法读取名录。<a href="/'+page+'/">查看英文版 →</a>')}
}
const ready=fx();
setInterval(()=>{if(!document.hidden){weather();if(page!=='property'&&!$('#convert :focus'))fx()}},1800000);
if(page==='property'||$('#picks'))ready.then(houses);
if(['schools','mining'].includes(page))directory();
})();
