"""Mutapa Times social week, Monday 28 December 2026 to Sunday 3 January 2027.

Renders every card into img/social/2026-w53/ and writes
data/social/metricool-2026-w53.csv for Metricool's Planner > Import CSV.

    python3 scripts/social/week_2026_53.py            # cards + CSV
    python3 scripts/social/week_2026_53.py --reels    # also render the two MP4s
"""
import csv, os, sys
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ink import *
from formats import W, H, M, base, footer, quote, MT
from overlay import photo_overlay, photo_quote, paper_engraved, big_figure
import frame
import frame as frame_mod
from frame import red_figure, red_text, red_cover

OUT = os.path.join(MT, 'img/social/2026-w53')
CSV_OUT = os.path.join(MT, 'data/social/metricool-2026-w53.csv')
PUBLIC = 'https://mutapatimes.com/img/social/2026-w53/'
SITE = 'https://mutapatimes.com/articles/'
UP = MT + 'img/uploads/'
IMG = lambda p: Image.open(MT + p.lstrip('/'))
BWI = lambda p: IMG(p).convert('L').convert('RGB')

FILMS_URL = SITE + '2026-12-22-holiday-films-zimbabwean-household-prime-video.html'
MWANA_URL = SITE + '2026-12-24-mwana-group-withdraws-zeex-listing.html'
GEN_URL = SITE + '2026-12-17-zimbabwes-new-generation-of-financial-educators.html'


# ---------------------------------------------------------------- formats
def film_card(poster, n, title, meta, line, avail):
    im = base(); d = ImageDraw.Draw(im)
    d.text((M, 64), 'Holiday films with a Zimbabwean link', font=font('serif', 32), fill=WINE)
    d.text((W - M, 72), f'{n} of 10', font=font('sans', 22, 500), fill=GREY, anchor='ra')
    d.line((M, 120, W - M, 120), fill=INK, width=2)
    p = Image.open(UP + 'holiday-films-prime/' + poster).convert('RGB')
    ph = 700; pw = int(p.width * ph / p.height)
    p = p.resize((pw, ph), Image.LANCZOS)
    im.paste(p, (M, 152))
    d.rectangle((M - 1, 151, M + pw, 152 + ph), outline=RULE)
    tx = M + pw + 44; tw = W - M - tx
    y = 160
    f = fit_block(d, title, 'serif', 700, tw, 300, 62, 36)
    y = text_block(d, (tx, y), title, f, tw, leading=1.06) + 16
    y = text_block(d, (tx, y), meta, font('sans', 22, 500), tw, fill=GREY, leading=1.35)
    d.text((M, 152 + ph + 8), 'Poster: IMDb', font=font('sans', 16), fill=GREY)
    y = 152 + ph + 64
    y = text_block(d, (M, y), line, fit_block(d, line, 'serif', 400, W - 2 * M, 200, 44, 30), W - 2 * M, leading=1.25) + 12
    d.text((M, y), avail, font=font('sans', 22, 500), fill=GREY)
    footer(d, W, H)
    return im


def type_card(title, dek, date, label):
    im = base(w=W, h=H, bg=NEWS, g=7); d = ImageDraw.Draw(im)
    d.text((M, 80), date, font=font('sans', 24, 500), fill=INK)
    d.text((W - M, 76), label, font=font('serif', 30), fill=WINE, anchor='ra')
    d.line((M, 130, W - M, 130), fill=INK, width=3); d.line((M, 138, W - M, 138), fill=INK, width=1)
    f = fit_block(d, title, 'serif', 900, W - 2 * M, 640, 112)
    y = text_block(d, (M, 200), title, f, W - 2 * M, leading=1.02) + 34
    y += 10
    text_block(d, (M, y), dek, font('serif', 36, 400), W - 2 * M, leading=1.3, max_lines=5)
    footer(d, W, H)
    return im


def cover_card(big, line, date):
    im = base(); d = ImageDraw.Draw(im)
    wordmark(d, (W // 2, 70), 92, anchor='ma')
    d.line((M, 190, W - M, 190), fill=INK, width=3); d.line((M, 198, W - M, 198), fill=INK, width=1)
    d.text((W // 2, 222), date, font=font('sans', 24, 500), fill=INK, anchor='ma')
    d.text((W // 2, 420), big, font=font('serif', 340, 900), fill=INK, anchor='ma')
    d.text((W // 2, 840), line, font=font('serif', 64), fill=WINE, anchor='ma')
    footer(d, W, H)
    return im


def big_figure_at(fig, line1, line2, date, label):
    im = big_figure(fig, line1, line2, date)
    d = ImageDraw.Draw(im)
    d.text((W - M, 76), label, font=font('serif', 30), fill=WINE, anchor='ra')
    return im


# Text-only cards are red, with the frame.
big_figure_at = red_figure
type_card = lambda title, dek, date, label: red_text(title, dek, label, date=date)
cover_card = red_cover

# Section illustration in the bottom of each frame.
ICONS = {'venice': 'diaspora', 'ruka': 'diaspora', 'airzim': 'flights', 'crypto': 'fx', 'rumbi': 'diaspora',
         'walesbonner': 'diaspora', 'vfex': 'fx', 'byd': 'jobs', 'catala': 'sport', 'zimplats': 'fx', 'pensions': 'fx',
         'hyatt': 'travel', 'generation': 'schools', 'mwana': 'property', 'gen': 'schools', 'recap': 'briefing'}


# ---------------------------------------------------------------- content
FILMS = [
    ('king-solomon-s-mines.jpg', "King Solomon's Mines", '1985 · J. Lee Thompson · Richard Chamberlain, Sharon Stone',
     'An adventure filmed in Zimbabwe, from the years when the Ministry of Information courted Hollywood.', 'On Prime Video in the UK'),
    ('rise-the-siya-kolisi-story.jpg', 'Rise: The Siya Kolisi Story', '2023 · Documentary',
     'Harare-born prop Tendai \u201cBeast\u201d Mtawarira started the 2019 World Cup final with Kolisi.', 'On Prime Video in the UK'),
    ('blood-diamond.jpg', 'Blood Diamond', '2006 · Edward Zwick · Leonardo DiCaprio, Djimon Hounsou',
     'DiCaprio plays a Rhodesian smuggler in Sierra Leone\u2019s civil war, a role that earned him an Oscar nomination.', 'On Prime Video in the UK'),
    ('zambezia.jpg', 'Zambezia', '2012 · Wayne Thornley · Animated',
     'A young falcon in a city of birds above Victoria Falls. The best pick for children under ten.', 'To rent on Prime Video in the UK'),
    ('cry-freedom.jpg', 'Cry Freedom', '1987 · Richard Attenborough · Denzel Washington, Kevin Kline',
     'Attenborough filmed it in Zimbabwe because he could not film in apartheid South Africa.', 'To rent on Prime Video in the UK'),
    ('the-power-of-one.jpg', 'The Power of One', '1992 · John G. Avildsen · Stephen Dorff, Morgan Freeman',
     'A boxing drama filmed partly in Zimbabwe, with music by Hans Zimmer and Lebo M.', 'To rent on Prime Video in the UK'),
    ('black-panther.jpg', 'Black Panther', '2018 · Ryan Coogler · Chadwick Boseman, Michael B. Jordan',
     'Danai Gurira, who grew up in Harare, plays Okoye, general of Wakanda\u2019s army.', 'To rent on Prime Video in the UK'),
    ('pride.jpg', 'Pride', '2007 · Sunu Gonera · Terrence Howard, Bernie Mac',
     'The first feature from Zimbabwean director Sunu Gonera, about a Philadelphia swimming coach in the 1970s.', 'On Prime Video in the UK'),
    ('in-my-country.jpg', 'In My Country', '2004 · John Boorman · Juliette Binoche, Samuel L. Jackson',
     'Sunu Gonera has a credit on this drama about South Africa\u2019s Truth and Reconciliation Commission.', 'On Prime Video in the UK'),
    ('happiness-is-a-four-letter-word.jpg', 'Happiness Is a Four-Letter Word', '2016 · Thabang Moleya · Mmabatho Montsho, Khanyi Mbau',
     'Zimbabwean-born Tongayi Chirisa plays Thomas in this Johannesburg romantic comedy.', 'On Prime Video in the UK'),
]
FILM_CAPTIONS = [
    "King Solomon's Mines (1985) was filmed in Zimbabwe, with Richard Chamberlain and Sharon Stone. The first of ten holiday films with a Zimbabwean link.",
    "Rise follows Siya Kolisi to the 2019 Rugby World Cup. Harare-born Tendai \u201cBeast\u201d Mtawarira started that final, and the Sables are back at the World Cup next October.",
    "Leonardo DiCaprio plays a Rhodesian smuggler in Blood Diamond (2006), a role that earned him an Oscar nomination.",
    "Zambezia is set in a city of birds above Victoria Falls. Our pick for children under ten this holiday.",
    "Richard Attenborough filmed Cry Freedom in Zimbabwe because he could not film in apartheid South Africa. Denzel Washington plays Steve Biko.",
    "The Power of One (1992) was filmed partly in Zimbabwe, with Morgan Freeman and music by Hans Zimmer and Lebo M.",
    "Danai Gurira grew up in Harare. In Black Panther she plays Okoye, general of Wakanda\u2019s army.",
    "Pride (2007) is the first feature from Zimbabwean director Sunu Gonera, with Terrence Howard and Bernie Mac.",
    "In My Country (2004) stars Juliette Binoche and Samuel L. Jackson. Sunu Gonera has a credit on the film.",
    "Zimbabwean-born Tongayi Chirisa plays Thomas in Happiness Is a Four-Letter Word, a Johannesburg romantic comedy. The last of our ten holiday films.",
]

YEAR = {  # key: (render fn, caption, url)
    'venice': (lambda: photo_overlay(IMG('/img/uploads/venice-biennale-shumba-maasai.jpg'), 'Shumba Maasai in Venice', 'Most read in 2026', (0.5, 0.35),
                                     sub='A day-long procession through the city\u2019s campi at the 61st Biennale.'),
               'In May the artist Shumba Maasai led a day-long procession through Venice at the 61st Biennale, performed under the authority of a Murehwa chief. One of our stories of 2026.',
               SITE + '2026-05-13-shumba-maasai-venice-biennale-zimbabwean-cultural-interventions.html'),
    'ruka': (lambda: photo_overlay(IMG('/img/uploads/ruka-launch/media/community.jpg'), 'Henkel Ventures co-leads Ruka\u2019s US$4.5m round', 'Most read in 2026', (0.5, 0.4),
                                   'Courtesy of Ruka Hair', 'Ruka is the textured-hair company founded by Zimbabwean entrepreneur Varaidzo Tendai Moyo.'),
             'Ruka, founded by Zimbabwean entrepreneur Varaidzo Tendai Moyo, raised US$4.5m in a round co-led by Henkel Ventures. Lifetime funding is now about US$10m.',
             SITE + '2026-05-14-henkel-ventures-co-leads-rukas-4-5m-round.html'),
    'airzim': (lambda: photo_overlay(IMG('/img/flights/london-to-harare.jpg'), 'Air Zimbabwe\u2019s deal to reopen the Harare\u2013London route', 'Most read in 2026', (0.5, 0.5),
                                     sub='Our June exclusive on the Plus Ultra wet-lease behind the return.'),
               'In June we reported the Plus Ultra wet-lease that brings an Air Zimbabwe A330 back to London for the first time in over a decade.',
               SITE + '2026-06-07-air-zimbabwe-returns-to-london-plus-ultra-acmi.html'),
    'crypto': (lambda: big_figure_at('US$500', 'Crypto firms in Zimbabwe must register with the FIU each year', 'It is the country\u2019s first full framework for virtual assets, and a shift from the 2018 banking ban.', 'Saturday 13 June 2026', 'Most read in 2026'),
               'Crypto firms in Zimbabwe must now register each year with the Financial Intelligence Unit and pay a US$500 fee. We explained the new rules in June.',
               SITE + '2026-06-13-zimbabwe-crypto-regulation-fiu-registration.html'),
    'rumbi': (lambda: photo_overlay(BWI('/img/uploads/dr-rumbi/lead.jpg'), 'Meet Dr Rumbi', 'Most read in 2026', (0.5, 0.3),
                                    sub='The Zimbabwean-British doctor who founded the women\u2019s health venture Glacie Health.'),
              'An afternoon at the Wellcome Collection with Dr Rumbi Mutenga, the Zimbabwean-British doctor who founded Glacie Health. One of our favourite interviews of 2026.',
              SITE + '2026-07-31-meet-dr-rumbi-glacie-health.html'),
    'walesbonner': (lambda: photo_overlay(IMG('/img/articles/wales-bonner/grace-wales-bonner-liz-johnson-artur.jpg'), 'Grace Wales Bonner is African design\u2019s greatest advocate', 'Most read in 2026', (0.5, 0.25),
                                          'Photo: Liz Johnson Artur', 'In January she shows her first menswear collection for Herm\u00e8s.'),
                    'Grace Wales Bonner has worked with more African artists and makers than any designer of her generation. Her first Herm\u00e8s menswear collection shows in January.',
                    SITE + '2026-06-22-wales-bonner-africa-hermes-padenga.html'),
    'vfex': (lambda: big_figure_at('US$8bn', 'The Victoria Falls Stock Exchange passed US$8 billion in market value', 'A methodology change and Old Mutual\u2019s return account for most of the jump.', 'Saturday 15 August 2026', 'Most read in 2026'),
             'The VFEX passed US$8 billion in market value in August. Most of the jump came from a methodology change and Old Mutual\u2019s return, and little of it trades.',
             SITE + '2026-08-15-vfex-surpasses-us8-billion-dollar-market-expands.html'),
    'byd': (lambda: type_card('BYD and Tsapo plan to build buses, then electric cars, in Zimbabwe', 'The agreement comes with a skills-transfer programme and a planned national charging network.', 'Wednesday 19 August 2026', 'Most read in 2026'),
            'BYD and Tsapo Group signed a deal in August to assemble buses in Zimbabwe, with electric vehicles and a national charging network to follow.',
            SITE + '2026-08-19-byd-tsapo-zimbabwe-ev-assembly-deal.html'),
    'catala': (lambda: photo_overlay(IMG('/img/uploads/catala-warriors-jersey.jpg'), 'Spaniard Catal\u00e1 handed the Warriors, and a ten-year promise', 'Most read in 2026', (0.5, 0.45),
                                     'The Mutapa Times', 'ZIFA\u2019s Dream 2030 plan comes with a Spanish technical team and new youth coaches.'),
               'ZIFA handed the Warriors to Spain\u2019s Catal\u00e1 in August under its Dream 2030 plan. His senior record is thinner than the billing suggests.',
               SITE + '2026-08-20-spaniard-catala-warriors-ten-year-promise.html'),
    'zimplats': (lambda: big_figure_at('US$99m', 'Zimbabwe\u2019s settlement with Zimplats eased an export-payment bottleneck', 'It also raised a harder question about the weaknesses behind the delays.', 'Monday 7 September 2026', 'Most read in 2026'),
                 'Zimbabwe\u2019s US$99 million settlement with Zimplats eased an export-payment bottleneck. Our September analysis looked at what it exposed.',
                 SITE + '2026-09-07-zimbabwes-us-99m-zimplats-deal-solves-one-problem-but-exposes-a-bigger-one.html'),
    'pensions': (lambda: big_figure_at('82%', 'Pension funds bought 82% of the shares settled on the ZSE', 'Foreign holdings in custody fell by about three-quarters between July and September.', 'Wednesday 16 December 2026', 'Most read in 2026'),
                 'Pension funds bought 82% of the shares settled on the ZSE between July and September, while foreign holdings fell by about three-quarters, according to SECZim.',
                 SITE + '2026-12-16-pension-funds-buy-as-foreign-money-leaves-zse.html'),
    'hyatt': (lambda: photo_overlay(IMG('/img/articles/hyatt-meikles/pool.jpg'), 'Hyatt Regency Harare The Meikles review', 'Most read in 2026', (0.5, 0.5),
                                    'Hyatt Regency Harare The Meikles', 'The 1915 hotel on Africa Unity Square gets five stars.'),
              'The Meikles opened on Africa Unity Square in 1915. Our review of Hyatt Regency Harare The Meikles gave it five stars.',
              SITE + '2026-12-08-hyatt-regency-harare-the-meikles-hotel-review.html'),
    'generation': (lambda: type_card('Zimbabwe\u2019s new generation of financial educators', 'Daniel Nharaunda, Takunda Gwapedza and Rutendo Horonga teach young Zimbabweans how money works.', 'Thursday 17 December 2026', 'Most read in 2026'),
                   'Daniel Nharaunda, Takunda Gwapedza and Rutendo Horonga teach young Zimbabweans how money works, on their phones and in their own words.',
                   GEN_URL),
    'mwana': (lambda: photo_overlay(IMG('/img/uploads/mwana-zeex-withdrawal/building.jpg'), 'Mwana founder says \u2018all our plans and targets are still in play\u2019', 'Most read in 2026', (0.62, 0.5), 'Photo: Mwana Group'),
              'Our last exclusive of the year.', MWANA_URL),
}

MWANA = [
    (lambda: photo_overlay(IMG('/img/uploads/mwana-zeex-withdrawal/building.jpg'), 'Mwana founder says \u2018all our plans and targets are still in play\u2019', 'Exclusive', (0.62, 0.5), 'Photo: Mwana Group'),
     'Mwana Group withdrew its US$1 million ZEEX offer on 24 December. Founder Kudakwashe Mutenda told us the plans are unchanged, and the company will raise the money privately.'),
    (lambda: photo_quote(BWI('/img/uploads/mwana-zeex-withdrawal/mutenda.jpg'), 'All our plans and targets are still in play.', 'Kudakwashe Mutenda', 'Founder and managing director, Mwana Group', (0.5, 0.2)),
     'Kudakwashe Mutenda spoke to us hours after Mwana Group withdrew its ZEEX offer.'),
    (lambda: paper_engraved(IMG('/img/uploads/mwana-zeex-withdrawal/factory.jpg'), 'The only filter maker in Zimbabwe with its own brand', 'Mwana makes filters for trucks and farm machinery in Msasa, and already exports some to neighbouring countries.', (0.5, 0.5), 'Mwana Group'),
     'Mwana Group makes filters for trucks and farm machinery in Msasa, and sells to transport firms, manufacturers, farms and mines.'),
    (lambda: big_figure_at('US$1m', 'Mwana\u2019s ZEEX offer raised less than half its target', 'Subscriptions came in below US$500,000, and investors get their money back in full.', 'Thursday 24 December 2026', 'Mwana Group'),
     'Mwana Group set out to raise US$1 million on ZEEX. Subscriptions came in below US$500,000, so the offer was withdrawn and investors are being repaid in full.'),
    (lambda: photo_overlay(IMG('/img/uploads/mwana-zeex-withdrawal/filter-fitted.jpg'), 'New filter equipment arrives in January, and the first tractors early in 2027', 'Mwana Group', (0.5, 0.45), 'Photo: Mwana Group'),
     'What comes next for Mwana Group: new filter equipment in January, and the first tractors early in 2027.'),
]

GEN = [
    (lambda: photo_quote(IMG('/img/uploads/new-generation/daniel.jpg'), 'On a good day, Zimbabwe records only about 600 trades across its four capital markets.', 'Daniel Nharaunda', 'That +263 Accountant', (0.5, 0.2)),
     'Daniel Nharaunda launched That +263 Accountant in May. By his count it has more than 200,000 followers, built in seven months. On 15 January he hosts the Zimbabwe Opportunity Summit in Harare.'),
    (lambda: photo_overlay(IMG('/img/uploads/new-generation/takunda.jpg'), 'Takunda Gwapedza is 22, and explains money to his own generation', 'New generation', (0.5, 0.25),
                           sub='Money Simplified has 30,700 followers on TikTok. He goes live most nights at 21:00.'),
     'Takunda Gwapedza is 22 and studying for the ACCA in Bulawayo. On Money Simplified he starts with budgeting, credit and saving before he gets to shares.'),
    (lambda: photo_overlay(IMG('/img/uploads/new-generation/rutendo.jpg'), 'Rutendo Horonga brings the professional investor\u2019s view to household money', 'New generation', (0.5, 0.25),
                           sub='Letters in Finance, her LinkedIn newsletter, has close to 4,800 subscribers.'),
     'Rutendo Horonga covers inflation, currency moves and fuel prices as families feel them. She has worked on C-Trade and as an investment analyst in Mauritius.'),
]

HYATT_URL = SITE + '2026-12-08-hyatt-regency-harare-the-meikles-hotel-review.html'
HY = lambda f: IMG('/img/articles/hyatt-meikles/' + f)
HYATT = [
    (lambda: photo_overlay(HY('room-south.jpg'), 'South tower rooms look across Africa Unity Square', 'Hotel review', (0.55, 0.5),
                           'Photo: Hyatt Regency Harare The Meikles', 'Floors nine to twelve have reopened, with the lower floors to follow.'),
     'South tower rooms at Hyatt Regency Harare The Meikles look across Africa Unity Square. The hotel will have 286 rooms when the work is finished.'),
    (lambda: big_figure_at('1915', 'The Meikles has stood on Africa Unity Square since 1915', 'It reopened in May 2024 as the first Hyatt in Zimbabwe, after a US$30 million refurbishment.', 'Tuesday 8 December 2026', 'Hotel review'),
     'John, Thomas and Stewart Meikle opened The Meikles in 1915. It reopened in May 2024 as Hyatt Regency Harare The Meikles, the first Hyatt in Zimbabwe.'),
    (lambda: photo_overlay(HY('room-north.jpg'), 'North tower rooms look over the old town', 'Hotel review', (0.45, 0.5),
                           'Photo: Hyatt Regency Harare The Meikles', 'Warm walls and leather-topped mahogany desks.'),
     'North tower rooms at The Meikles have warm walls, mahogany desks and windows over the old town. The old Mirabel room next door is now The Kitchen, an all-day restaurant.'),
]

VEN = lambda a: (SITE + f'2026-05-14-{a}-pavilion-of-zimbabwe-venice-biennale.html')
VI = lambda d: IMG(f'/img/uploads/venice-2026/{d}/hero.jpg')
CR = 'Courtesy of the artist'
ART = [
    (lambda: photo_overlay(VI('raath'), 'Eva Raath turns memory into textile at Venice', 'Most read in 2026', (0.6, 0.3), CR,
                           'Medusa Menopause, 7.6 metres of painted paper, opens the southern wing.'),
     'Eva Raath’s Medusa Menopause, a 7.6-metre length of painted paper, was the first work in the southern wing of the Pavilion of Zimbabwe in Venice.', VEN('eva-raath')),
    (lambda: photo_overlay(VI('shumba'), 'Felix Shumba’s six-metre charcoal wall at Venice', 'Most read in 2026', (0.5, 0.25), CR,
                           'Born in Bulawayo in 1989, he works from a studio near Great Zimbabwe.'),
     'Felix Shumba’s charcoal wall runs six metres along the north-east wall of Santa Maria della Pietà, home of the Pavilion of Zimbabwe in Venice.', VEN('felix-shumba')),
    (lambda: photo_overlay(VI('dzingai'), 'Franklyn Dzingai builds his prints from family albums', 'Most read in 2026', (0.5, 0.25), CR,
                           'Faces from Zimbabwean studio portraits of the 1960s to the 1990s.'),
     'Franklyn Dzingai built his prints for the Pavilion of Zimbabwe from faces in his family album, which runs from the 1960s to the 1990s.', VEN('franklyn-dzingai')),
    (lambda: photo_overlay(VI('gomo'), 'Gideon Gomo takes Zimbabwean stone sculpture into bronze', 'Most read in 2026', (0.5, 0.2), CR,
                           'Born in Harare in 1983, he trained at the National Gallery of Zimbabwe.'),
     'Gideon Gomo built his practice on springstone, the stone of Zimbabwe’s sculpture tradition. The work he took to Venice is anchored in bronze.', VEN('gideon-gomo')),
    (lambda: photo_overlay(VI('mapondera'), 'Pardon Mapondera fills a room in Venice with jars', 'Most read in 2026', (0.5, 0.2), CR,
                           'Born in Harare in 2003, he builds his work from discarded plastic.'),
     'Pardon Mapondera, born in Harare in 2003, makes his work from what consumer society throws away. Gone, but not forgotten fills an inner room of the Pavilion of Zimbabwe.', VEN('pardon-mapondera')),
]

# Schedule (CAT). kind: card id; posts become CSV rows.
D = lambda m, d, hm: datetime(2026 if m == 12 else 2027, m, d, int(hm[:2]), int(hm[3:]))
SCHED = [
    (D(12, 27, '23:00'), 'reel:films'),
    (D(12, 28, '08:00'), 'mwana1'), (D(12, 28, '10:00'), 'film1'), (D(12, 28, '12:30'), 'year:venice'),
    (D(12, 28, '15:00'), 'gen1'), (D(12, 28, '17:30'), 'year:ruka'), (D(12, 28, '19:30'), 'reel:year'),
    (D(12, 29, '08:00'), 'mwana2'), (D(12, 29, '10:00'), 'film3'), (D(12, 29, '12:30'), 'year:airzim'),
    (D(12, 29, '15:00'), 'gen2'), (D(12, 29, '17:30'), 'year:rumbi'), (D(12, 29, '19:30'), 'film4'), (D(12, 29, '21:00'), 'art1'),
    (D(12, 30, '08:00'), 'mwana3'), (D(12, 30, '10:00'), 'film5'), (D(12, 30, '12:30'), 'year:crypto'),
    (D(12, 30, '15:00'), 'gen3'), (D(12, 30, '17:30'), 'year:walesbonner'), (D(12, 30, '21:00'), 'art2'),
    (D(12, 31, '08:00'), 'mwana4'), (D(12, 31, '10:00'), 'film6'), (D(12, 31, '12:30'), 'year:vfex'),
    (D(12, 31, '14:30'), 'year:hyatt'), (D(12, 31, '17:00'), 'film2'), (D(12, 31, '20:00'), 'year:generation'),
    (D(1, 1, '08:30'), 'art3'), (D(1, 1, '10:00'), 'mwana5'), (D(1, 1, '12:30'), 'film7'), (D(1, 1, '15:00'), 'year:catala'), (D(1, 1, '18:00'), 'year:byd'), (D(1, 1, '20:00'), 'hyatt1'),
    (D(1, 2, '08:30'), 'art4'), (D(1, 2, '10:00'), 'film8'), (D(1, 2, '12:30'), 'year:zimplats'), (D(1, 2, '15:00'), 'film9'), (D(1, 2, '18:00'), 'year:pensions'), (D(1, 2, '20:00'), 'hyatt2'),
    (D(1, 3, '10:00'), 'film10'), (D(1, 3, '12:30'), 'recap'), (D(1, 3, '15:00'), 'art5'), (D(1, 3, '17:00'), 'hyatt3'),
]

# Grid layout. The Instagram grid is laid out like a front page: every row of three mirrors itself,
# R red, F colour photo, P black-and-white portrait, N newspaper. A row is posted in the
# order left-edge type, centre, right-edge type. The grid is whole whenever the count of posts
# since the first one is a multiple of three, so each day posts whole rows.
# Rows with red alternate with rows without it, so no two neighbouring rows both have red.
ROWS = ['RPR', 'NFN', 'RNR', 'PFP', 'RPR', 'NFN', 'RNR', 'PFP', 'NRN', 'FPF', 'PRP', 'FNF', 'NRN', 'FPF']
KIND = {'R': ['reel:films', 'reel:year', 'year:crypto', 'year:vfex', 'year:generation', 'year:zimplats', 'mwana4', 'year:byd', 'year:pensions', 'hyatt2', 'recap'],
        'N': ['film1', 'film2', 'film3', 'mwana3'] + [f'film{i}' for i in range(4, 11)],
        'F': ['mwana1', 'year:venice', 'year:ruka', 'year:hyatt', 'mwana5', 'hyatt1', 'year:airzim', 'year:walesbonner', 'year:catala', 'hyatt3'],
        'P': ['gen1', 'mwana2', 'gen2', 'year:rumbi', 'art1', 'gen3', 'art2', 'art3', 'art4', 'art5']}
DAY = ['08:00', '10:00', '12:30', '15:00', '17:30', '19:30']
# Posting started on 29 Dec: one row of three that evening, 6 a day to 4 Jan, one row on 5 Jan.
SLOTS = [D(12, 29, t) for t in ['17:30', '19:30', '21:00']] + \
        [D(m, d, t) for m, d in [(12, 30), (12, 31), (1, 1), (1, 2), (1, 3), (1, 4)] for t in DAY] + \
        [D(1, 5, t) for t in DAY[:3]]


def curate(sched):
    keys = sorted(k for _, k in sched)
    q = {t: list(ks) for t, ks in KIND.items()}
    assert sorted(sum(q.values(), [])) == keys, set(keys) ^ set(sum(q.values(), []))
    pattern = ''.join(ROWS)
    assert len(pattern) == len(SLOTS) == len(keys)
    return [(when, q[t].pop(0)) for when, t in zip(SLOTS, pattern)]


SCHED = curate(SCHED)

TAGS = {'film': '#Zimbabwe #Film', 'year': '#Zimbabwe', 'mwana': '#Zimbabwe #ZEEX', 'gen': '#Zimbabwe #PersonalFinance', 'reel': '#Zimbabwe', 'hyatt': '#Zimbabwe #Harare', 'art': '#Zimbabwe #BiennaleArte2026', 'recap': '#Zimbabwe'}
RECAP = ['venice', 'ruka', 'rumbi', 'walesbonner', 'vfex', 'catala', 'pensions', 'hyatt', 'generation']


def render_all():
    os.makedirs(OUT, exist_ok=True)
    cards = {}
    for i, (poster, t, meta, line, avail) in enumerate(FILMS):
        cards[f'film{i+1}'] = (film_card(poster, i + 1, t, meta, line, avail), FILM_CAPTIONS[i], FILMS_URL, f'{t} poster with its Zimbabwean link')
    for k, (fn, cap, url) in YEAR.items():
        frame.ICON = ICONS[k]
        cards[f'year:{k}'] = (fn(), cap, url, 'The Mutapa Times, our stories of 2026')
    frame.ICON = 'property'
    for i, (fn, cap) in enumerate(MWANA):
        cards[f'mwana{i+1}'] = (fn(), cap, MWANA_URL, 'Mwana Group, The Mutapa Times')
    frame.ICON = 'schools'
    for i, (fn, cap) in enumerate(GEN):
        cards[f'gen{i+1}'] = (fn(), cap, GEN_URL, 'Zimbabwe\u2019s new generation of financial educators')
    frame.ICON = 'travel'
    for i, (fn, cap) in enumerate(HYATT):
        cards[f'hyatt{i+1}'] = (fn(), cap, HYATT_URL, 'Hyatt Regency Harare The Meikles')
    frame.ICON = 'diaspora'
    for i, (fn, cap, url) in enumerate(ART):
        cards[f'art{i+1}'] = (fn(), cap, url, 'Pavilion of Zimbabwe, Venice Biennale 2026')
    frame.ICON = 'briefing'
    cards['recap-cover'] = (cover_card('2026', 'Our most read stories', 'Sunday 3 January 2027'), '', SITE, 'Our most read stories of 2026')
    paths = {}
    for k, (im, cap, url, alt) in cards.items():
        fn = k.replace(':', '-') + '.jpg'
        im.convert('RGB').save(os.path.join(OUT, fn), quality=88, optimize=True, progressive=True)
        paths[k] = (fn, cap, url, alt)
    return paths


COLS = None


def row(text, when_cat, images, platforms, video=False, tiktok_title=''):
    global COLS
    if COLS is None:
        sys.path.insert(0, os.path.join(MT, 'scripts'))
        from build_metricool_csv import METRICOOL_COLUMNS
        COLS = METRICOOL_COLUMNS
    r = {c: '' for c in COLS}
    utc = when_cat - timedelta(hours=2)
    r.update({'Text': text, 'Date': utc.strftime('%Y-%m-%d'), 'Time': utc.strftime('%H:%M:%S'), 'Draft': 'false'})
    for p in ["Facebook", "Twitter/X", "LinkedIn", "GBP", "Instagram", "Pinterest", "TikTok", "Youtube", "Threads", "Bluesky"]:
        r[p] = 'true' if p in platforms else 'false'
    for i, (u, alt) in enumerate(images[:10], 1):
        r[f'Picture Url {i}'] = u; r[f'Alt text picture {i}'] = alt
    if 'Instagram' in platforms:
        r['Instagram Post Type'] = 'REEL' if video else ('CAROUSEL' if len(images) > 1 else 'POST')
        if video:
            r['Instagram Show Reel On Feed'] = 'true'
    if 'Facebook' in platforms:
        r['Facebook Post Type'] = 'REEL' if video else 'POST'
    if 'LinkedIn' in platforms:
        r['LinkedIn Type'] = 'POST'; r['LinkedIn Show link preview'] = 'false'
        if len(images) > 1:
            r['LinkedIn Images as Carousel'] = 'true'
    if 'Threads' in platforms:
        r['Threads Post Type'] = 'POST'
    if 'Twitter/X' in platforms:
        r['Twitter/X Type'] = 'POST'
    if 'TikTok' in platforms:
        r.update({'TikTok Title': tiktok_title[:89], 'TikTok Post Privacy': 'PUBLIC_TO_EVERYONE', 'TikTok disable comments': 'false',
                  'TikTok disable duet': 'false', 'TikTok disable stitch': 'false', 'TikTok Branded Content': 'false',
                  'TikTok Your Brand': 'false', 'TikTok Auto Add Music': 'true', 'TikTok Ai generated content': 'false',
                  'TikTok Photo Cover Index': '0'})
    return r


ALL = ['Instagram', 'Facebook', 'Threads', 'LinkedIn', 'Twitter/X']


def utm(url, source, key):
    return f'{url}?utm_source={source}&utm_medium=social&utm_campaign=2026-w53&utm_content={key.replace(":", "-")}'


def story_card(card):
    """9:16 Instagram Story: the feed card on red, with room for a link sticker below."""
    im = frame_mod.red_base(1080, 1920); d = ImageDraw.Draw(im)
    c = card.convert('RGB').resize((864, 1080), Image.LANCZOS)
    im.paste(c, (108, 220))
    d.text((540, 1660), 'mutapatimes.com', font=font('sans', 36, 500), fill=frame_mod.CREAM, anchor='ma')
    return im


def article_title(url):
    slug = url.rsplit('/', 1)[1].replace('.html', '')
    p = os.path.join(MT, 'content/articles', slug + '.md')
    if os.path.exists(p):
        for ln in open(p, encoding='utf-8'):
            if ln.startswith('title:'):
                return ln.split(':', 1)[1].strip().strip('"')
    return ''


LABEL = {'film': 'Holiday films', 'year': 'Most read in 2026', 'art': 'Most read in 2026', 'mwana': 'Exclusive',
         'gen': 'New generation', 'hyatt': 'Hotel review', 'reel': 'Video', 'recap': 'Most read in 2026'}


def write_csv(paths):
    rows, tiles, story_days = [], [], {}
    for when, key in SCHED:
        kind = key.split(':')[0].rstrip('0123456789')
        tag = TAGS[kind]
        ig_tail = f'Full story: link in bio.\n\n{tag}'
        if key.startswith('reel:'):
            name = key.split(':')[1]
            cap = {'films': ('Ten holiday films with a Zimbabwean link, from Cry Freedom to Black Panther.', FILMS_URL, 'Ten holiday films with a Zimbabwean link'),
                   'year': ('Our most read stories of 2026, from Venice to Msasa.', 'https://mutapatimes.com/originals.html', 'Our most read stories of 2026')}[name]
            media = [(PUBLIC + f'reel-{name}.mp4', cap[2])]
            rows.append(row(f'{cap[0]}\n\n{ig_tail}', when, media, ['Instagram'], video=True))
            rows.append(row(f'{cap[0]}\n\n{utm(cap[1], "social", key)}\n\n{tag}', when, media, ['Facebook', 'TikTok', 'LinkedIn'], video=True, tiktok_title=cap[2]))
            tiles.append((when, key, cap[2], utm(cap[1], 'instagram', key), PUBLIC + ('year-venice.jpg' if name == 'year' else 'film1.jpg')))
            continue
        if key == 'recap':
            imgs = [(PUBLIC + paths['recap-cover'][0], 'Our most read stories of 2026')] + [(PUBLIC + paths['year:' + k][0], paths['year:' + k][3]) for k in RECAP]
            line = 'Our most read stories of 2026, from Venice in May to Msasa in December. Thank you for reading.'
            u = 'https://mutapatimes.com/originals.html'
            rows.append(row(f'{line}\n\n{ig_tail}', when, imgs, ['Instagram']))
            rows.append(row(f'{line}\n\n{utm(u, "social", key)}\n\n{tag}', when, imgs, ['Facebook', 'LinkedIn', 'Threads']))
            rows.append(row(f'{line} {utm(u, "x", key)}', when, imgs[:4], ['Twitter/X']))
            tiles.append((when, key, 'Our most read stories of 2026', utm(u, 'instagram', key), PUBLIC + paths['recap-cover'][0]))
            continue
        fn, cap, url, alt = paths[key]
        if key.startswith(('year:', 'art')) or key == 'hyatt1':
            cap = 'One of our most read stories of 2026. ' + cap
        img = [(PUBLIC + fn, alt)]
        rows.append(row(f'{cap}\n\n{ig_tail}', when, img, ['Instagram']))
        rows.append(row(f'{cap}\n\n{utm(url, "social", key)}\n\n{tag}', when, img, [p for p in ALL if p != 'Instagram']))
        tiles.append((when, key, article_title(url), utm(url, 'instagram', key), PUBLIC + fn))
        # Two Stories a day, from the day's first two non-film posts. Stories have no caption; the link sticker is added in the Instagram app.
        day = when.date()
        if kind != 'film' and len(story_days.setdefault(day, [])) < 2:
            sfn = 'story-' + fn
            story_card(Image.open(os.path.join(OUT, fn))).convert('RGB').save(os.path.join(OUT, sfn), quality=88, optimize=True)
            story_days[day].append(key)
            r = row('', when + timedelta(minutes=45), [(PUBLIC + sfn, alt)], ['Instagram'])
            r['Instagram Post Type'] = 'STORY'
            rows.append(r)
    os.makedirs(os.path.dirname(CSV_OUT), exist_ok=True)
    with open(CSV_OUT, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=COLS, quoting=csv.QUOTE_ALL); w.writeheader(); w.writerows(rows)
    write_bio_grid(tiles)
    return rows


def write_bio_grid(tiles):
    """mutapatimes.com/links shows a post once its time has passed."""
    import json
    p = os.path.join(MT, 'data/bio-grid.json')
    old = json.load(open(p)).get('tiles', []) if os.path.exists(p) else []
    new = [{'kind': 'week', 'category': LABEL[k.split(':')[0].rstrip('0123456789')], 'title': t, 'link': l, 'image': i,
            'pubDate': (w - timedelta(hours=2)).strftime('%Y-%m-%dT%H:%M:%S+00:00')} for w, k, t, l, i in tiles]
    links = {t['link'] for t in new}
    keep = [t for t in old if t.get('kind') != 'week' and t['link'] not in links]
    allt = sorted(new + keep, key=lambda t: t.get('pubDate', ''), reverse=True)
    json.dump({'fetched_at': datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%S+00:00'), 'count': len(allt), 'tiles': allt},
              open(p, 'w'), ensure_ascii=False, indent=1)

if __name__ == '__main__':
    paths = render_all()
    rows = write_csv(paths)
    if '--reels' in sys.argv:
        import reel
        reel.build_all(OUT)
    print(len(paths), 'cards,', len(rows), 'CSV rows')
