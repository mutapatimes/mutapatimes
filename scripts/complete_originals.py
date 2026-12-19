"""Fill gaps in the deployment archive using already published Originals."""
from datetime import datetime, timezone
import json
from pathlib import Path
import re


def missing(known):
    for source in sorted(Path('content/articles').glob('*.md')):
        if source.stem in known or not re.fullmatch(r'[\w-]+',source.stem):
            continue
        html = Path('articles',source.stem+'.html')
        if not html.is_file():
            continue
        with source.open() as stream:
            header = stream.read(8192).split('\n---',1)[0]
        if not re.search(r'^source_type: original$',header,re.M) or not re.search(r'^draft: false$',header,re.M):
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


if __name__=='__main__':
    path = Path('content/articles/index.json')
    rows = json.loads(path.read_text())
    extra = list(missing({row['slug'] for row in rows}))
    if extra:
        rows.extend(extra)
        rows.sort(key=lambda row:row.get('date') or '',reverse=True)
        path.write_text(json.dumps(rows,ensure_ascii=False,separators=(',',':')))
    print('Added published Originals:',[r['slug'] for r in extra])
