#!/usr/bin/env python3
"""Render a single PRIVATE PREVIEW article to a random, noindex URL.

For sharing a draft with a subject for approval before publishing. Reuses
build_static_pages' longform renderer (markdown_to_html + page chrome) so the
preview looks exactly like a real long read, but:
  - robots = noindex, nofollow
  - lives at a random /preview/<token>.html path (unguessable)
  - is NOT added to content/articles/index.json or the sitemap

To publish for real later: move the body into content/articles/<slug>.md,
set draft:false, drop the preview.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_static_pages as B  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# (source md, random output path). The token is fixed so the shared link is
# stable, but random enough to be unguessable.
PREVIEWS = [
    ("content/previews/dr-rumbi.md", "preview/dr-rumbi-4c1f9a7e30d2.html"),
    ("content/previews/digital-frontline.md", "preview/digital-frontline-a341229cb9d8.html"),
    ("content/previews/digital-frontline-personal.md", "preview/digital-frontline-personal-31444389ee0b.html"),
    ("content/previews/coreen-madanha.md", "preview/coreen-madanha-b83e5d1f7a29.html"),
]


def render(src_rel, out_rel):
    raw = open(os.path.join(ROOT, src_rel), encoding="utf-8").read()
    meta, body = B.parse_frontmatter(raw)
    author_map = B._load_author_map()
    title = meta.get("title", "Untitled")
    summary = meta.get("summary", "")
    author = meta.get("author", "")
    category = meta.get("category", "")
    image = meta.get("image", "")
    image_mobile = meta.get("image_mobile", "").strip()
    date_str = meta.get("date", "")
    read_minutes = meta.get("read_minutes", "")
    hero_credit = meta.get("hero_image_credit", "")
    date_display = B.format_date(date_str)
    body_html = B.markdown_to_html(body)
    canonical = f"{B.BASE_URL}/{out_rel}"
    og_image = meta.get("og_image", "").strip() or image or f"{B.BASE_URL}/img/brand/og-share.png"
    depth = 1  # /preview/x.html is one level deep, like /articles/x.html

    editorial = (meta.get("template") or "").strip() == "editorial"
    p = []
    p.append(B.page_head(f"{title} | The Mutapa Times (preview)", summary, canonical,
                         "article", og_image, depth=depth, robots="noindex, nofollow", pfx=""))
    if str(meta.get("site_header", "")).lower() == "true":
        # Opt in to the deploy-time site header and article styling (build_navigation).
        p[-1] = p[-1].replace("</head>", '<meta name="mt-preview" content="article">\n</head>', 1) if "</head>" in p[-1] else p[-1] + '\n<meta name="mt-preview" content="article">'

    if editorial:
        # Editorial template: scroll-driven lead, statement, pinned steps, full-screen video.
        p.append('  <link rel="stylesheet" href="/css/editorial.css?v=6">\n'
                 '  <script defer src="/js/editorial.js?v=4"></script>')
    p.append(B.page_nav("articles", depth=depth,
                        body_class="longform-page editorial-page" if editorial else "longform-page",
                        pfx="", region="zw"))
    # ad_partner locks every partner slot on the page to one CJ brand.
    ad_partner = (meta.get("ad_partner") or "").strip()
    data_partner = f' data-partner="{B.esc(ad_partner)}"' if ad_partner else ""
    if (meta.get("ad_header") or "").strip().lower() in ("off", "false", "no"):
        data_partner += ' data-ad-header="off"'
    p.append(f'\n  <main>\n    <article class="article-full article-longform"{data_partner}>')

    if image:
        if image_mobile:
            hero_media = (f'<picture>'
                          f'<source media="(max-width: 640px)" srcset="{B.esc(image_mobile)}">'
                          f'<img src="{B.esc(image)}" alt="{B.esc(title)}" class="article-longform-hero-img">'
                          f'</picture>')
        else:
            hero_media = f'<img src="{B.esc(image)}" alt="{B.esc(title)}" class="article-longform-hero-img">'
        p.append(f'''
      <header class="article-longform-header">
        <div class="article-longform-hero">
          {hero_media}
          <div class="article-longform-hero-overlay"></div>
          <div class="article-longform-hero-inner">
            <h1 class="article-longform-title">{B.esc(title)}</h1>
            <p class="article-longform-deck">{B.esc(summary)}</p>
            <div class="article-longform-meta">''')
        tag = "Long Read" + ("  ·  " + category if category else "")
        p.append(f'              <span class="article-longform-tag">{B.esc(tag)}</span>')
        if author:
            p.append(f'              <span class="article-longform-author">{B._byline_html(author, author_map, depth=depth)}</span>')
        if date_display:
            p.append(f'              <time datetime="{B.esc(date_str)}">{date_display}</time>')
        if read_minutes:
            p.append(f'              <span class="article-longform-read">{B.esc(read_minutes)} min read</span>')
        p.append('            </div>')
        if hero_credit:
            p.append(f'            <p class="article-longform-credit">{B.esc(hero_credit)}</p>')
        p.append('          </div>\n        </div>\n      </header>')

    # Partner line, e.g. partners: "NordVPN|https://…, NordLayer|https://…"
    partners = [x.strip() for x in (meta.get("partners") or "").split(",") if x.strip()]
    if partners:
        links = []
        for item in partners:
            name, _, url = item.partition("|")
            name, url = name.strip(), url.strip()
            links.append(f'<a href="{B.esc(url)}" target="_blank" rel="noopener sponsored">{B.esc(name)}</a>'
                         if url else B.esc(name))
        joined = links[0] if len(links) == 1 else ", ".join(links[:-1]) + " and " + links[-1]
        label = (meta.get("partner_label") or "Partner content. Presented by").strip()
        p.append(f'      <p class="article-partner-line">{B.esc(label)} {joined}</p>')

    p.append(f'      <div class="article-body article-body-longform">{body_html}</div>')
    p.append(f'      {B.article_share_buttons(title, canonical)}')
    p.append('      <div class="article-back"><a href="../articles.html">&larr; All articles</a></div>')
    p.append('\n    </article>\n  </main>\n')
    p.append(B.page_footer(depth=depth, extra_scripts="", pfx="", region="zw"))

    html = "\n".join(p)
    # Version the shared assets (nav.js, main.css …) so a cached copy of an
    # older nav.js never loads stale partner code on a preview.
    import stamp_assets as S
    vers = {ref: S.short_hash(path) for path, ref in S.ASSETS.items() if S.short_hash(path)}
    for rx, repl in S.build_patterns(vers):
        html = rx.sub(lambda m, r=repl: m.group(1) + r, html)

    out_path = os.path.join(ROOT, out_rel)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Wrote /{out_rel}  ->  {canonical}")


def main():
    for src_rel, out_rel in PREVIEWS:
        render(src_rel, out_rel)


if __name__ == "__main__":
    main()
