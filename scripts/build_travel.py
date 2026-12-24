"""Build the Zimbabwe travel desk on the trimmed deployment, after navigation."""
from pathlib import Path
from html import escape
import json

BASE = 'https://mutapatimes.com'
FALLS = '/img/flights/london-to-victoria-falls.jpg'
CITY = '/img/harare-palms.jpg'
GUIDE = '/articles/2026-06-02-where-to-stay-in-'
HOTELS = '/articles/2026-06-02-best-places-to-stay-in-zimbabwe.html'
pages = {}


def page(key, title, intro, body, picture=''):
    pages[key] = (title, intro, body, picture)


def link(path, title):
    return f'<a href="{path}">{title}</a>'


def links(*items):
    return '<div class="choices">' + ''.join(link(*i) for i in items) + '</div>'


def stay(place):
    return (GUIDE + place + '.html', 'Where to stay in ' + place.replace('-', ' ').title())


def trip(key):
    return '/travel/' + (key + '/' if key else '')


def destinations():
    return links(*[(trip('destinations/' + key), label) for key, label in [
        ('victoria-falls', 'Victoria Falls'), ('hwange', 'Hwange National Park'),
        ('harare', 'Harare'), ('great-zimbabwe', 'Great Zimbabwe')]])


page('', 'Visit Zimbabwe',
     'How much of Zimbabwe can you see in a week? Start with the journey between the places you want to visit. A night near a Hwange waterhole and a morning among the stone walls of Great Zimbabwe belong to two quite different routes.',
     '''
<h2>Where would you like to wake up?</h2>
<p>Victoria Falls and Hwange fit together on a short trip. Harare and Masvingo make a good pairing for anyone interested in Zimbabwean art and history. A week gives you time to linger on either route.</p>
''' + destinations() + '''
<h2>Before you book</h2>
''' + links((trip('when-to-visit'), 'Choose a month'), (trip('itineraries'), 'Plan 3, 5, 7 or 10 days'),
            (trip('holiday-cost-calculator'), 'Calculate your holiday budget'), (trip('travel-requirements'), 'Passports, payments and arrival'),
            ('/flights/', 'Compare flight routes'), ('/airports/', 'Find your airport')) + '''
<h2>Where to stay</h2>
<p>Two hotels sold as “Victoria Falls” can be in different countries. Our accommodation guides start with the neighbourhood, the nearest sights and the journeys you will make each day.</p>
''' + links((HOTELS, 'All Zimbabwe hotel guides'), *[stay(k) for k in ('victoria-falls','harare','bulawayo','masvingo','mutare','gweru')],
('/articles/2026-12-08-hyatt-regency-harare-the-meikles-hotel-review.html','Review of the Meikles in Harare')), FALLS)

page('destinations/victoria-falls', 'Victoria Falls, Zimbabwe or Zambia?',
     'Your hotel address determines which border you have to cross. Check it against the airport code before you compare the room rates.',
     '''
<h2>Victoria Falls or Livingstone?</h2>
<p>Victoria Falls town and Victoria Falls Airport (VFA) are in Zimbabwe. Livingstone and Harry Mwanga Nkumbula International Airport (LVI) are in Zambia. A traveller landing at VFA and sleeping in Livingstone needs a cross-border transfer. A return flight from VFA adds another crossing.</p>
<p>We would choose the Zimbabwean bank for a first visit that continues to Hwange. Livingstone makes sense for a trip that continues through Zambia. Anyone visiting both banks should check entry and re-entry conditions for each passport before paying for excursions.</p>
<h2>How many nights?</h2>
<p>Two nights give you a full day at the falls. Reserve the morning for the rainforest path and leave the afternoon open. A third night earns its keep if you want a river outing, a second visit in different light or time on the other bank.</p>
<h2>What does the transfer cost?</h2>
<p>The <a href="https://www.victoriafalls-guide.net/victoria-falls-prices.html">2026 Victoria Falls Guide tariff</a> lists US$28 per person from VFA to town with a two-person minimum. That comes to US$56 for two, one way. Ask for a fresh quote for a solo journey, a riverside lodge outside town or travel in 2027.</p>
<p><a href="https://www.google.com/maps/search/?api=1&amp;query=Victoria+Falls+Zimbabwe">View the town on a map</a></p>
''' + links(stay('victoria-falls'),('/airports/victoria-falls/','Victoria Falls Airport'),('/flights/london-to-victoria-falls/','Flights from London'),(trip('destinations/hwange'),'Continue to Hwange')), FALLS)

page('destinations/hwange','Planning a safari in Hwange National Park',
     'Ask for the name of the gate and the name of the camp. A quote for a transfer to “Hwange” can leave you well short of your bed.',
     '''
<h2>Which part of Hwange?</h2>
<p>Find Main Camp, Sinamatella and Robins on the <a href="https://www.zimparks.org.zw/wp-content/uploads/2024/07/Hwange-GMP.pdf">ZimParks park maps</a>. These are separate bases. Ask the lodge to mark the meeting point, the final stretch to camp and any change of vehicle. The park plan is useful for geography. The camp should confirm current road conditions.</p>
<h2>Two nights or three?</h2>
<p>A late arrival followed by an early departure leaves a two-night booking with one full day. A third night buys another dawn and another afternoon. We would spend it at the same camp on a first safari, especially if changing camps would take most of a morning.</p>
<h2>Compare like for like</h2>
<p>Ask each lodge for the total for your party, including conservation and park fees, meals, transfers and drives. Check whether the vehicle is shared and whether a child can join every drive. A room-only quote needs a separate allowance for a guide and vehicle.</p>
<p>Dry months favour time around waterholes. The green season appeals to birders and visitors who want to photograph the landscape. Read the <a href="https://www.expertafrica.com/zimbabwe/hwange-national-park">monthly Hwange field notes</a> before choosing dates.</p>
''' + links((trip('itineraries'),'Five days with Victoria Falls'),(trip('holiday-cost-calculator'),'Compare safari costs'),('/airports/victoria-falls/','Arriving at VFA')))

page('destinations/harare','A day in Harare',
     'Spend the morning in the city centre and give the afternoon to one studio or gallery. A generous lunch break is worth more than a third appointment across town.',
     '''
<h2>Start at Harare Gardens</h2>
<p>The <a href="https://www.nationalgallery.co.zw/venues/national-gallery-of-zimbabwe">National Gallery of Zimbabwe</a> stands beside Harare Gardens at 20 Julius Nyerere Way. Check the exhibition programme for your date. Choose one artist whose work you would like to see elsewhere and ask the gallery where to look next.</p>
<h2>Lunch and a second stop</h2>
<p>Keep lunch near the gallery if you have an afternoon flight. With a full day, arrange a studio visit in advance and book lunch near the studio. Ask the artist before taking photographs. Anyone buying sculpture should request a written quote for packing, documentation and delivery.</p>
<h2>Where to sleep</h2>
<p>A central hotel suits a day around the gallery and the city centre. A guesthouse near your hosts may save two journeys a day on a family visit. Mark both addresses on a map before choosing.</p>
''' + links(stay('harare'),('/airports/harare/','Harare Airport'),('/flights/','Routes into Harare'),(trip('destinations/great-zimbabwe'),'South to Great Zimbabwe')), CITY)

page('destinations/great-zimbabwe','Visiting Great Zimbabwe from Masvingo',
     'Great Zimbabwe deserves a morning of its own. Sleep near Masvingo the evening before so that a long drive does not eat into the visit.',
     '''
<h2>Three parts of a city</h2>
<p><a href="https://whc.unesco.org/en/list/364">UNESCO</a> dates the construction of this Shona city to between 1100 and 1450. The site lies about 30 km from Masvingo. Its Hill Complex, Great Enclosure and Valley Ruins occupy different parts of a landscape that covers almost 800 hectares.</p>
<p>Start with the hill if the climb suits you. From above, look for the relationship between the enclosures and the valley. Down at the Great Enclosure, follow the curve of the outer wall and look at how the builders varied the courses of stone.</p>
<h2>Arranging a visit</h2>
<p>Ask a local guide to explain what excavations revealed about trade and daily life. Visitors who want to avoid climbing should check the approach to the lower enclosures with the site team. Confirm admission, guide charges and opening hours before leaving Masvingo.</p>
<p>Arrange the return journey when you book the outward ride. A driver who waits and a driver who returns at a set time may quote quite different prices.</p>
''' + links(stay('masvingo'),('https://www.google.com/maps/search/?api=1&amp;query=Great+Zimbabwe+National+Monument','Map of the monument'),(trip('itineraries'),'A week from Harare')))

page('itineraries','Zimbabwe itineraries for 3, 5, 7 or 10 days',
     'Count the full days between flights. A five-day holiday with a late arrival and an early flight home gives you three.',
     '''
<h2>3 days • Victoria Falls</h2>
<p><b>Day 1</b> Arrive at VFA and settle into town. <b>Day 2</b> Walk the rainforest viewpoints in the morning. Keep the afternoon for the river or a slow lunch. <b>Day 3</b> Allow for the airport transfer. Book an extra activity only if the flight leaves late enough.</p>
<h2>5 days • Victoria Falls and Hwange</h2>
<p><b>Days 1–2</b> Follow the falls plan. <b>Day 3</b> Take a prearranged transfer to the camp. Ask whether you will arrive before the afternoon drive. <b>Day 4</b> Spend a full day in Hwange. <b>Day 5</b> Return to VFA only if the operator confirms the connection. An early flight calls for a final night in town.</p>
<h2>7 days • Harare and Great Zimbabwe</h2>
<p><b>Days 1–2</b> Stay in Harare and visit the National Gallery. <b>Day 3</b> Travel to Masvingo. <b>Day 4</b> Give the monument a long morning with a guide. <b>Day 5</b> Take a leisurely journey back to Harare. <b>Day 6</b> Leave room for a studio appointment or family lunch. <b>Day 7</b> Depart from Harare.</p>
<h2>10 days • A western circuit</h2>
<p><b>Days 1–3</b> Fly into Bulawayo. Give the city a day and arrange a separate excursion to Matobo. <b>Days 4–6</b> Transfer to Hwange for three nights. <b>Days 7–9</b> Continue to Victoria Falls, with two free days for the falls and the Zambezi. <b>Day 10</b> Fly out of VFA. Price the two different airports and both ground transfers before committing to the route.</p>
<button onclick="window.print()">Print or save as PDF</button>
''' + destinations() + links(stay('bulawayo'),('/airports/bulawayo/','Bulawayo Airport')))

months = [
('January','Wet and green. Leave room to move a drive if rain interrupts it.','The river generally begins its climb.'),
('February','Ask the camp which roads it expects to use after rain.','Rising water can bring heavier spray.'),
('March','Allow a flexible transfer day as the rains ease.','Pack protection for camera gear as the plume grows.'),
('April','A greener landscape often lingers into the transition.','A strong choice for volume. Mist may hide the gorge.'),
('May','Cooler mornings and drying tracks favour longer outings.','Expect spray and allow time for a second look.'),
('June','Pack warm layers for a dawn drive in an open vehicle.','Water can still be high as the dry season settles in.'),
('July','Cold dawns. Plan an afternoon at a waterhole too.','Falling water can open longer views.'),
('August','Waterholes become useful places to wait.','A good compromise for a safari and a view into the gorge.'),
('September','Set aside the cooler early hours for drives.','Exposed rock and separate channels become more visible.'),
('October','Heat builds. Leave the middle of the day free.','Low flows can leave parts of the eastern reach dry.'),
('November','The first storms may change where animals gather.','Local rain does not immediately refill the falls.'),
('December','Allow for showers and ask about seasonal birding.','Flows may still be low while rain moves downriver.')]
page('when-to-visit','When to visit Zimbabwe, month by month',
     'April is our pick for the force of Victoria Falls. August suits a first trip combining the falls and Hwange. The river responds to rain far upstream, so a wet afternoon in town tells you little about tomorrow’s view.',
     '<p>Choose a month to compare the two stops. These are seasonal patterns. Water levels and the onset of rain vary each year.</p><div class="months">' +
     ''.join(f'<a href="#{m}">{m[:3]}</a>' for m,_,_ in months) + '</div>' +
     ''.join(f'<section id="{m}"><h2>{m}</h2><p><b>Hwange</b> · {a}</p><p><b>Victoria Falls</b> · {b}</p></section>' for m,a,b in months) +
     '<p>Seasonal references from <a href="https://www.expertafrica.com/zimbabwe/hwange-national-park">Expert Africa</a> and <a href="https://www.victoriafalls-guide.net/victoria-falls-low-season.html">Victoria Falls Guide</a>.</p>')

page('travel-requirements','Before you travel to Zimbabwe',
     'Check the passport each person will use, your airport code and every border crossing on the proposed route. A day trip can change the paperwork for the journey home.',
     '''
<h2>Passports and visas</h2>
<p>Use the <a href="https://www.evisa.gov.zw/faq.html">Zimbabwe eVisa service</a> to confirm eligibility, documents, fees and permitted entries for each traveller. A visit to Zambia or Botswana followed by a flight home from Zimbabwe means returning to Zimbabwe. Confirm that the permission you obtain covers that return.</p>
<p>British passport holders can cross-check <a href="https://www.gov.uk/foreign-travel-advice/zimbabwe/entry-requirements">UK entry guidance</a>. Other travellers should consult their own foreign ministry and Zimbabwean consulate. Check transit countries separately.</p>
<h2>Health, insurance and safety</h2>
<p>Read the <a href="https://www.gov.uk/foreign-travel-advice/zimbabwe">current travel advisories</a> and discuss your route with a travel clinic before departure. Ask your insurer about medical evacuation from the specific camp and cover for any river or adventure activities.</p>
<h2>Payments and the first night</h2>
<p>Get written confirmation of the currency, payment methods and balance due at each stop. Ask if the driver accepts the same payment method as the hotel. Save the meeting point and a local phone number offline. Agree on a plan for a delayed flight.</p>
''' + links(('/airports/','Airport guides'),('/flights/','Flight routes')))

fields = [('people','Travellers',2),('nights','Nights',4),('rooms','Rooms',1),('flight','Return fare per person',0),
          ('room','Room rate per night',0),('food','Meals per person per day',0),
          ('safari','Safari package per person, entire stay',0),('included','Nights covered by the safari package',0),
          ('activities','Activities and fees per person, whole trip',0),('extra','Transfers and other costs for the group',0)]
page('holiday-cost-calculator','How much will a Zimbabwe holiday cost?',
     'Enter your quotes in US dollars. Compare the cost for the whole party and per traveller in five currencies. All figures stay in your browser.',
     '''<h2>A worked example</h2>
<p>Two people sharing a room at a hypothetical US$100 a night for four nights spend US$400. Add a US$56 airport pickup for the pair and the subtotal is US$228 each before flights, food or activities.</p>
<p>Use zero for anything already paid or included. Package nights remove both room and meal costs for those nights. Meals count the arrival and departure days. Adjust the group extras for any partial days.</p>
<form id="budget"><div class="inputs">''' +
     ''.join(f'<label>{name}<input name="{key}" required type="number" min="{int(key in ("people","rooms"))}" step="{1 if key in ("people","rooms","included","nights") else "0.01"}" value="{value}"></label>' for key,name,value in fields) +
     '''<label>Show totals in<select name="currency">''' + ''.join(f'<option>{c}</option>' for c in ('USD','GBP','EUR','ZAR','AUD')) + '''</select></label></div>
<output aria-live="polite"></output>
<button type="button" id="example">Try the example</button> <button type="reset">Reset</button> <button type="button" onclick="window.print()">Print</button></form>
<noscript>Enable JavaScript for automatic totals.</noscript>
<p>Indicative conversions from <a href="https://www.exchangerate-api.com/">ExchangeRate-API</a> as of RATE_DATE. Card fees and exchange spreads vary. Use zero to exclude an item.</p>
<script>
const rates=RATE_DATA, form=document.querySelector('#budget');
function calculate(){
 const result=form.querySelector('output'), values=new FormData(form);
 const v=k=>Number(values.get(k)), p=v('people'), n=v('nights')-v('included'), c=values.get('currency');
 if(n<0||!form.checkValidity()){result.textContent='Check the amounts and make sure package nights fit within your stay.';return}
 const money=x=>new Intl.NumberFormat('en-GB',{style:'currency',currency:c,currencyDisplay:'code'}).format(x*rates[c]);
 const beds=n*v('rooms')*v('room'), meals=(n+1)*v('food')*p;
 const total=beds+meals+p*(v('flight')+v('safari')+v('activities'))+v('extra');
 result.textContent=total?money(total)+' for the group · '+money(total/p)+' each':'Enter your first quote to see a total.';
}
form.oninput=calculate;
form.onreset=()=>setTimeout(calculate,0);
form.onsubmit=e=>e.preventDefault();
document.getElementById('example').onclick=()=>{form.reset();form.elements.room.value=100;form.elements.extra.value=56;calculate()};
calculate();
</script>''')

STYLE = """
*{box-sizing:border-box}
body{margin:0;background:#faf8f2;color:#182d29;font:1.23rem/1.56 Georgia,serif}
header,main,footer{width:min(1100px,90%);margin:auto}
header,nav,footer{display:flex;align-items:center;flex-wrap:wrap;gap:12px 24px}
header{justify-content:space-between;padding:22px 0;border-bottom:2px solid}
header>a{font:bold 1.65rem Georgia;letter-spacing:-.05em}
nav,footer,button,label{font:600 .94rem/1.4 system-ui,sans-serif}
a{color:inherit;text-underline-offset:4px;text-decoration-thickness:1px}
header a,.choices a,.months a{text-decoration:none}
a:hover,a:focus-visible{color:#9a381b;text-decoration:underline}
h1,h2{font-weight:400;text-wrap:balance;line-height:1.03;letter-spacing:-.04em}
h1{font-size:clamp(2.8rem,6.4vw,5.9rem);margin:42px 0 22px}
h2{font-size:clamp(1.9rem,4vw,2.7rem);margin:48px 0 14px}
.lead{font-size:clamp(1.26rem,2.4vw,1.65rem);max-width:820px}
img{display:block;width:100%;aspect-ratio:2.3;object-fit:cover;margin:32px 0}
article{max-width:760px;margin:auto}
.home article{max-width:none}
p{max-width:740px}
.choices,.inputs,.months{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:28px}
.choices a,.months a{border-top:1px solid #afbaac;padding:15px 0;display:flex;justify-content:space-between;gap:10px}
.choices a:after{content:'↗';color:#a14320}
.months{grid-template-columns:repeat(6,1fr);gap:5px}
section:target{border-left:4px solid #a14320;padding-left:20px}
footer{margin-top:60px;padding:25px 0 55px;border-top:1px solid}
label{margin:10px 0;display:flex;flex-direction:column;justify-content:space-between}
input,select,button{color:inherit;background:white;padding:12px;border:1px solid #98a39a;font-size:1rem;border-radius:0}
input,select{width:100%;margin-top:6px}
button{cursor:pointer;margin:5px 0}
button:hover,output{background:#183a31;color:white}
output{display:block;padding:20px;margin:16px 0;font-size:1.4rem}
@media(max-width:630px){.inputs,.choices{grid-template-columns:1fr}nav{gap:9px 14px}img{aspect-ratio:1.4}body{font-size:1.13rem}.months{grid-template-columns:repeat(4,1fr)}}
@media print{button,nav,footer,.months,.choices{display:none}h2{break-after:avoid}output{color:black}body{font-size:12pt}.inputs{grid-template-columns:1fr 1fr}}
"""


def build():
    fx = json.loads(Path('data/fx-rates.json').read_text())
    rates = {'USD':1, **{k:float(fx['rates'][k]) for k in ['GBP','EUR','ZAR','AUD']}}
    nav = [(trip(''),'Travel'),(trip('itineraries'),'Itineraries'),(trip('when-to-visit'),'Seasons'),
           (trip('holiday-cost-calculator'),'Budget'),(trip('travel-requirements'),'Entry'),('/flights/','Flights')]
    sitemap = Path('sitemap.xml')
    xml = sitemap.read_text()
    front = Path('index.html').read_text()
    analytics = ''
    if '<!-- Google tag (gtag.js) -->' in front:
        tag = front.split('<!-- Google tag (gtag.js) -->',1)[1].split('</script>',2)
        if len(tag)==3 and 'gtag(' in tag[1]:
            analytics = '</script>'.join(tag[:2]) + '</script>'
    for key,(title,intro,body,photo) in pages.items():
        url = BASE + trip(key)
        path = Path('travel',key,'index.html')
        path.parent.mkdir(parents=True, exist_ok=True)
        content = body.replace('RATE_DATE',escape(fx['as_of'])).replace('RATE_DATA',json.dumps(rates))
        image = f'<img src="{photo}" alt="{"Victoria Falls from above" if photo==FALLS else "Harare"}">' if photo else ''
        related = links(*[(u,t) for u,t in nav[:5] if u != trip(key)]) if key else ''
        html = f'''<!doctype html><html lang="en-ZW"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} | The Mutapa Times</title><meta name="description" content="{escape(intro)}">
<link rel="canonical" href="{url}"><meta property="og:image" content="{BASE+photo if photo else BASE+'/img/banner.png'}">
<meta property="og:title" content="{title}"><meta property="og:url" content="{url}">
<style>{STYLE}</style>{analytics}</head><body class="{'home' if not key else 'guide'}">
<header><a href="/">The Mutapa Times</a><nav>{''.join(link(*i) for i in nav)}</nav></header>
<main><h1>{title}</h1><p class="lead">{intro}</p>{image}<article>{content}</article>{related}</main>
<footer>{link('/','The Mutapa Times')} {link('/originals','Originals')} {link('/airports/','Airports')} {link(HOTELS,'Hotel guides')}</footer></body></html>'''
        path.write_text(html)
        if url+'<' not in xml:
            xml = xml.replace('</urlset>',f'<url><loc>{url}</loc></url>\n</urlset>')
    sitemap.write_text(xml)
    home = Path('index.html')
    home.write_text(home.read_text().replace('id="travel-heading">Travel</h3>', 'id="travel-heading"><a href="/travel/">Visit Zimbabwe →</a></h3>'))
    targets = [Path(HOTELS[1:]), *Path('articles').glob('2026-06-02-where-to-stay-in-*.html'),
               *Path('flights').rglob('index.html'), *Path('airports').rglob('index.html')]
    for file in targets:
        if not file.exists():
            continue
        raw = file.read_text()
        if 'data-trip-links' in raw:
            continue
        items = [('/travel/','Visit Zimbabwe')]
        for city in ('victoria-falls','harare','bulawayo','masvingo'):
            if city in str(file):
                if city != 'bulawayo':
                    items.append((trip('destinations/'+('great-zimbabwe' if city=='masvingo' else city)), 'Destination guide'))
                if file.parts[0] != 'articles':
                    items.append(stay(city))
                elif city != 'masvingo':
                    items.append(('/airports/'+city+'/','Airport guide'))
                break
        items.extend([(trip('itineraries'),'Itineraries'),(trip('holiday-cost-calculator'),'Holiday budget')])
        tag = '<aside data-trip-links style="margin:24px auto;padding:16px;border-top:1px solid #aaa;max-width:950px">'+' · '.join(link(*i) for i in items)+'</aside>'
        file.write_text(raw.replace('</main>',tag+'</main>',1))


if __name__ == '__main__':
    build()
