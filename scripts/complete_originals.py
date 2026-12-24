"""Fill gaps in the deployment archive using already published Originals."""
from datetime import datetime, timezone
import json
from pathlib import Path
import re


def embassy_briefs():
    """Build reviewed local summaries separately from temporary wire reposts."""
    from build_static_pages import build_articles, parse_frontmatter
    sources = {
        'france': ('france-zimbabwe', 'https://zw.diplomatie.gouv.fr/en/'),
        'swiss': ('switzerland-zimbabwe', 'https://www.schweiz-simbabwe.eda.admin.ch/en/'),
    }
    paths = sorted(path for key in sources
                   for path in Path('content/embassy' if key == 'swiss' else 'content/wires').glob(f'????-??-??-{key}-zw-*.md'))
    records = []
    selected = []
    for path in paths:
        meta, _ = parse_frontmatter(path.read_text())
        if meta.get('draft') == 'true':
            continue
        collection, origin = sources[path.stem.split('-')[3]]
        if not (meta['source_url'].startswith(origin)
                and ((collection == 'switzerland-zimbabwe' and not meta.get('image'))
                     or (meta['image'].startswith(f'/img/{collection}/')
                and Path(meta['image'][1:]).is_file()))
                and meta['source_type'] == 'wire'):
            raise ValueError(f'Invalid embassy brief {path}')
        row = {k:meta[k] for k in ('title','date','category','author','summary','source_type','image','source_url')}
        selected.append(str(path))
        records.append(dict(row,slug=path.stem,collection=collection))
    if records:
        build_articles(md_files=selected)
    return records


def missing(known):
    for source in sorted(Path('content/articles').glob('*.md')):
        if source.stem in known or not re.fullmatch(r'[\w-]+',source.stem):
            continue
        html = Path('articles',source.stem+'.html')
        if not html.is_file():
            continue
        with source.open() as stream:
            header = stream.read(8192).split('\n---',1)[0]
        if not re.search(r'^source_type: original$',header,re.M) or re.search(r'^draft: true$',header,re.M):
            continue
        page = html.read_text()
        if 'name="robots" content="index, follow' not in page or 'noindex' in page.partition('</head>')[0]:
            continue
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>',page,re.S):
            try:
                item = json.loads(block)
                if not isinstance(item,dict) or item.get('@type')!='NewsArticle':
                    continue
                date = datetime.fromisoformat(item['datePublished'].replace('Z','+00:00'))
                if not date.tzinfo or date>datetime.now(timezone.utc):
                    continue
                yield dict(slug=source.stem, title=item['headline'], date=date.isoformat(),
                           category=item.get('articleSection',''), author=item['author']['name'],
                           summary=item.get('description',''), source_type='original',
                           image=(item.get('image') or {}).get('url',''), longform='class="longform-page"' in page)
                break
            except (KeyError,TypeError,ValueError,AttributeError):
                continue


def editorial_fields(row, header, featured):
    """Use explicit editorial metadata before conservative format defaults."""
    def field(key):
        match = re.search(r'^'+key+r':[ \t]*(.*)$',header,re.M)
        return match[1].strip().strip('"').strip("'") if match else ''
    for key in ('series', 'author', 'entities'):
        if field(key):
            row[key] = field(key).strip()
    label = field('hero_eyebrow').lower()
    kind = field('article_type') or field('format')
    if not kind:
        if 'in conversation' in label or 'interview' in label:
            kind = 'Interview'
        elif 'analysis' in label:
            kind = 'Analysis'
        elif 'explainer' in label:
            kind = 'Explainer'
        elif row.get('category')=='Opinion':
            kind = 'Opinion'
        elif row['title'].lower().endswith(' review'):
            kind = 'Review'
        elif 'where to stay' in label or 'city-by-city guide' in row['title'].lower():
            kind = 'Guide'
        elif field('longform')=='true' or row.get('longform'):
            kind = 'Feature'
        else:
            kind = 'Reporting'
    if field('advertisement').lower()=='true':
        kind = 'Advertisement'
        row['advertisement'] = True
    row['format'] = kind.capitalize()
    row['longform'] = field('longform')=='true' or bool(row.get('longform'))
    if field('read_minutes').isdigit():
        row['read_minutes'] = int(field('read_minutes'))
    if row['slug']==featured['slug'] and featured.get('partner'):
        row['partner'] = featured['partner']


def normalize(prefix, rows, featured):
    records = {}
    now = datetime.now(timezone.utc)
    for row in rows:
        slug = row.get('slug','')
        if row.get('draft') or not row.get('title') or not re.fullmatch(r'[\w.-]+',slug):
            continue
        path = Path(prefix,'articles',slug+'.html')
        external = row.get('outbound') and row.get('source_type') == 'wire'
        if external:
            if not re.fullmatch(r'https?://[^\s<>"]+', row.get('source_url','')):
                continue
        elif not path.is_file():
            continue
        try:
            published = datetime.fromisoformat(row['date'].replace('Z','+00:00'))
        except (KeyError, ValueError, AttributeError):
            continue
        if not published.tzinfo:
            published = published.replace(tzinfo=timezone.utc)
        if published>now:
            continue
        original = row.get('source_type')=='original'
        if slug in records and not original:
            continue
        if original:
            source = Path('content',prefix,'articles',slug+'.md')
            header = source.read_text().split('\n---',1)[0] if source.exists() else ''
            if re.search(r'^draft: true$',header,re.M):
                continue
            editorial_fields(row,header,featured)
        row.update(id=(prefix or 'zw')+':'+slug, url=row['source_url'] if external else '/'+path.as_posix())
        records[slug] = row
    return sorted(records.values(),key=lambda row:row['date'],reverse=True)


if __name__=='__main__':
    featured = json.loads(Path('data/feature-story.json').read_text())
    for prefix in ('','za'):
        path = Path('content',prefix,'articles/index.json')
        rows = json.loads(path.read_text())
        if not prefix:
            briefs = embassy_briefs()
            slugs = {r['slug'] for r in briefs}
            rows = [r for r in rows if r.get('slug') not in slugs] + briefs
            rows.extend(missing({row['slug'] for row in rows}))
        records = normalize(prefix,rows,featured)
        if not records:
            raise ValueError(f'Empty published archive {path}')
        path.write_text(json.dumps(records,ensure_ascii=False,separators=(',',':')))
        print(path,len(records),'published articles')
