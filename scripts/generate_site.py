"""Generate crawlable catalog pages from index.json."""

import json
import re
from html import escape
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape as xml_escape

ROOT = Path(__file__).resolve().parent.parent
SITE = 'https://lmcapacho.github.io/open-hardware-software/'


def esc(value):
    return escape(str(value), quote=True)


def image_url(value):
    return '../' + value if value.startswith('assets/') else value


def head(title, description, canonical, image=''):
    social_image = f'<meta property="og:image" content="{esc(image)}">' if image else ''
    return f'''<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(description)}">
<link rel="canonical" href="{esc(canonical)}"><meta property="og:type" content="website">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(canonical)}">{social_image}'''


def card(tool):
    slug = tool['slug']
    platforms = ', '.join(tool['platforms'])
    search = ' '.join([tool['name'], tool['description'], *tool['tags']])
    return f'''<article class="tool-card" data-name="{esc(tool['name'])}" data-search="{esc(search)}" data-category="{esc(tool['category'])}" data-platforms="{esc('|'.join(tool['platforms']))}" data-date="{esc(tool['release_date'])}">
<div class="card-top"><span class="category-label">{esc(tool['category'])}</span><img src="{esc(tool['logo_url'])}" alt="" width="48" height="48" loading="lazy" onerror="this.hidden=true"></div>
<h3><a href="tools/{quote(slug, safe='-')}.html">{esc(tool['name'])}</a></h3><p>{esc(tool['description'])}</p>
<div class="card-meta"><span>{esc(platforms)}</span><span>{esc(tool['license'])}</span></div>
<a class="card-link" href="tools/{quote(slug, safe='-')}.html">Explore tool <span aria-hidden="true">↗</span></a></article>'''


def detail(tool):
    slug = quote(tool['slug'], safe='-')
    name = esc(tool['name'])
    url = SITE + 'tools/' + slug + '.html'
    img = image_url(tool['screenshot_url'])
    og_image = SITE + tool['screenshot_url'] if tool['screenshot_url'].startswith('assets/') else tool['screenshot_url']
    features = ''.join(f'<li>{esc(feature)}</li>' for feature in tool['features'])
    tags = ''.join(f'<span class="pill">{esc(tag)}</span>' for tag in tool['tags'])
    links = ''.join(f'<a class="detail-link" href="{esc(tool[field])}" target="_blank" rel="noopener noreferrer">{label} <span aria-hidden="true">↗</span></a>' for field, label in [('website', 'Official website'), ('download_url', 'Download'), ('documentation_url', 'Documentation'), ('repository_url', 'Source code')])
    return f'''<!doctype html><html lang="en"><head>{head(tool['name'] + ' | Open Hardware & Software Tools', tool['description'], url, og_image)}<link rel="stylesheet" href="../assets/site.css"><script src="../js/detail.js" defer></script></head>
<body><header class="site-header"><a class="brand" href="../index.html"><span class="brand-mark">OH<span>+</span></span><span>OPEN HARDWARE<br><b>SOFTWARE TOOLS</b></span></a><a class="header-link" href="../index.html#catalog">Browse catalog <span aria-hidden="true">↗</span></a></header>
<main class="detail-layout"><a class="back-link" href="../index.html#catalog">← Back to catalog</a>
<div class="detail-showcase"><section class="detail-hero"><div class="detail-intro"><p class="eyebrow">{esc(tool['category'])} <span> / </span> OPEN-SOURCE TOOL</p><div class="identity-row"><h1>{name}</h1><div class="logo-frame"><img class="detail-logo" src="{esc(tool['logo_url'])}" alt="{name} logo" onerror="this.parentElement.hidden=true"></div></div><p class="detail-description">{esc(tool['description'])}</p><div class="detail-actions"><a class="detail-primary" href="{esc(tool['download_url'])}" target="_blank" rel="noopener noreferrer">Get {name} <span aria-hidden="true">↗</span></a><a class="detail-secondary" href="{esc(tool['website'])}" target="_blank" rel="noopener noreferrer">Official website <span aria-hidden="true">↗</span></a></div><div class="pills" aria-label="Topics">{tags}</div></div></section>
<section class="detail-panel image-panel"><div class="panel-heading"><div><p class="panel-kicker">PROJECT PREVIEW</p><h2>{name} in view</h2></div><span class="image-hint">View full size ↗</span></div><a class="image-frame" href="{esc(img)}" target="_blank" rel="noopener noreferrer" aria-label="View {name} project image full size"><img class="screenshot" src="{esc(img)}" alt="{name} project image" onerror="this.closest('section').hidden=true"><span class="image-expand" aria-hidden="true">⤢</span></a></section></div>
<div class="detail-grid"><section class="detail-panel features-panel"><div class="panel-heading"><div><p class="panel-kicker">WHAT IT DOES</p><h2>Key features</h2></div><span aria-hidden="true">01 /</span></div><ul>{features}</ul></section><aside><section class="detail-panel facts"><p class="panel-kicker">THE ESSENTIALS</p><h2>At a glance</h2><dl><dt>Version</dt><dd>{esc(tool['version'])}</dd><dt>Released</dt><dd>{esc(tool['release_date'])}</dd><dt>Platforms</dt><dd>{esc(', '.join(tool['platforms']))}</dd><dt>License</dt><dd><a href="{esc(tool['license_url'])}">{esc(tool['license'])}</a></dd><dt>Languages</dt><dd>{esc(', '.join(tool['language']))}</dd><dt>Status</dt><dd>{esc(tool['status'])}</dd></dl></section><section class="detail-panel links-panel"><p class="panel-kicker">GO FURTHER</p><h2>Official links</h2><div class="detail-links">{links}</div></section></aside></div></main><dialog class="image-dialog" aria-label="{name} project image"><div class="dialog-bar"><span>{name} / PROJECT PREVIEW</span><button class="dialog-close" type="button" aria-label="Close image preview">Close <span aria-hidden="true">×</span></button></div><div class="dialog-image-wrap"><img alt="{name} project image, enlarged"></div></dialog><footer class="site-footer"><span>OPEN TOOLS. OPEN POSSIBILITIES.</span><a href="https://github.com/lmcapacho/open-hardware-software">Contribute on GitHub ↗</a></footer></body></html>'''


def main():
    tools = json.loads((ROOT / 'index.json').read_text(encoding='utf-8'))
    slugs = [tool['slug'] for tool in tools]
    if len(slugs) != len(set(slugs)) or any(not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', slug) for slug in slugs):
        raise ValueError('Tool slugs must be unique lowercase URL-safe identifiers.')
    tools.sort(key=lambda tool: tool['name'].casefold())
    pages = ROOT / 'docs' / 'tools'
    pages.mkdir(parents=True, exist_ok=True)
    for tool in tools:
        (pages / (tool['slug'] + '.html')).write_text(detail(tool), encoding='utf-8')
    index = ROOT / 'docs' / 'index.html'
    content = index.read_text(encoding='utf-8')
    content, count = re.subn(r'(?<=<!-- CATALOG:START -->).*?(?=<!-- CATALOG:END -->)', lambda _: '\n' + '\n'.join(card(tool) for tool in tools) + '\n', content, flags=re.DOTALL)
    if count != 1:
        raise ValueError('Expected exactly one catalog marker pair.')
    index.write_text(content, encoding='utf-8')
    urls = [SITE] + [SITE + 'tools/' + quote(tool['slug'], safe='-') + '.html' for tool in tools]
    sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + ''.join(f'  <url><loc>{xml_escape(url)}</loc></url>\n' for url in urls) + '</urlset>\n'
    (ROOT / 'docs' / 'sitemap.xml').write_text(sitemap, encoding='utf-8')
    print(f'Generated {len(tools)} tool pages, catalog cards, and sitemap.')


if __name__ == '__main__':
    main()
