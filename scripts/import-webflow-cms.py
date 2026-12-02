"""Import the Willow Creek Animal Hospital Webflow CMS export (client-docs/webflow/*.json)
into the Skeleton content collections. Usage: python import_cms.py <repo>"""
import json, os, re, sys, urllib.request, urllib.parse, hashlib
from concurrent.futures import ThreadPoolExecutor

REPO = sys.argv[1]
WF = os.path.join(REPO, 'client-docs', 'webflow')
SRC = os.path.join(REPO, 'src')
downloads = []  # (url, dest)


def items(label):
    return json.load(open(os.path.join(WF, label + '.json'), encoding='utf-8'))['result']['items']


def q(s):
    return json.dumps(s, ensure_ascii=False)


def img(field, folder, name):
    """Queue an image download, return the path relative to src/content/<x>/."""
    if not field or not isinstance(field, dict) or not field.get('url'):
        return None
    url = field['url']
    ext = os.path.splitext(urllib.parse.urlparse(url).path)[1].lower() or '.jpg'
    if ext == '.jpeg':
        ext = '.jpg'
    dest = os.path.join(SRC, 'assets', folder, name + ext)
    downloads.append((url, dest))
    return f'../../assets/{folder}/{name}{ext}'


CDN_RE = re.compile(r'https://(?:cdn\.prod\.website-files\.com|uploads-ssl\.webflow\.com)/[^\s"\'<>]+')  # names can contain "(1)"


def rich(html):
    """Rich text with its inline Webflow-CDN images/files downloaded into
    public/images/cms/ and the links pointed at the local copies."""
    if not html:
        return html

    def local(m):
        url = m.group(0)
        name = urllib.parse.unquote(url.split('/')[-1])
        name = re.sub(r'[^A-Za-z0-9._-]+', '-', name).strip('-').lower()
        downloads.append((url, os.path.join(REPO, 'public', 'images', 'cms', name)))
        return f'/images/cms/{name}'
    # Webflow publishes a link with no URL as href="#" (styled as a link).
    html = re.sub(r'<a(?![^>]*\bhref=)([^>]*)>', r'<a href="#"\1>', html)
    return CDN_RE.sub(local, html)


def live_rich_text(path, selector):
    """The rich text as the live (published) page shows it — for items whose
    CMS record holds unpublished edits."""
    from bs4 import BeautifulSoup
    s = BeautifulSoup(open(path, encoding='utf-8').read(), 'html.parser')
    el = s.select_one(selector)
    return el.decode_contents() if el else None


def eastern_date(iso):
    """YYYY-MM-DD of a UTC timestamp in US Eastern time (the site's time zone).
    DST: second Sunday of March 2:00 to first Sunday of November 2:00."""
    import datetime as dt
    t = dt.datetime.fromisoformat(iso.replace('Z', '+00:00'))
    y = t.year
    def nth_sunday(month, n):
        d = dt.datetime(y, month, 1, tzinfo=dt.timezone.utc)
        d += dt.timedelta(days=(6 - d.weekday()) % 7)
        return d + dt.timedelta(weeks=n - 1)
    dst_start = nth_sunday(3, 2) + dt.timedelta(hours=7)   # 2:00 EST = 07:00 UTC
    dst_end = nth_sunday(11, 1) + dt.timedelta(hours=6)    # 2:00 EDT = 06:00 UTC
    offset = -4 if dst_start <= t < dst_end else -5
    return (t + dt.timedelta(hours=offset)).date().isoformat()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'w', encoding='utf-8', newline='\n').write(text)


def clear(d):
    if os.path.isdir(d):
        for f in os.listdir(d):
            p = os.path.join(d, f)
            if os.path.isfile(p):
                os.remove(p)


# ---------- service categories ----------
cats = {it['id']: it['fieldData']['slug'] for it in items('svccat')}
clear(os.path.join(SRC, 'content', 'service-categories'))
for it in items('svccat'):
    f = it['fieldData']
    write(os.path.join(SRC, 'content', 'service-categories', f['slug'] + '.md'), f"---\nname: {q(f['name'])}\n---\n")

# ---------- blog categories ----------
clear(os.path.join(SRC, 'content', 'blog-categories'))
for it in items('blogcat'):
    f = it['fieldData']
    write(os.path.join(SRC, 'content', 'blog-categories', f['slug'] + '.md'), f"---\nname: {q(f['name'])}\n---\n")

# ---------- services ----------
clear(os.path.join(SRC, 'content', 'services'))
svc_order = {it['id']: n for n, it in enumerate(sorted(items('services'), key=lambda i: i['createdOn'], reverse=True))}
for it in items('services'):
    if it.get('isDraft') or it.get('isArchived'):
        continue
    f = it['fieldData']
    s = f['slug']
    L = ['---', f'name: {q(f["name"])}']
    if f.get('custom-name'):
        L.append(f'customName: {q(f["custom-name"])}')
    for key, fld, nm in (('serviceIcon', 'service-icon', 'icon'), ('pageHeaderImage', 'page-header-image', 'header')):
        p = img(f.get(fld), f'services/{s}', nm)
        if p:
            L.append(f'{key}: {q(p)}')
    blocks = []
    for n in range(1, 5):
        body = f.get(f'content-block-{n}')
        if not body:
            continue
        b = [f'  - body: {q(rich(body))}']
        p = img(f.get(f'content-image-{n}'), f'services/{s}', f'content-{n}')
        if p:
            b.append(f'    image: {q(p)}')
        alt = f.get(f'image-placeholder-{n}')
        if alt:
            b.append(f'    imageAlt: {q(alt)}')
        blocks.append('\n'.join(b))
    if blocks:
        L.append('contentBlocks:')
        L += blocks
    sc = [cats[c] for c in (f.get('service-category') or []) if c in cats]
    L.append('serviceCategory: [' + ', '.join(q(c) for c in sc) + ']')
    if f.get('featured'):
        L.append('featured: true')
    if f.get('featured-service-heading'):
        L.append(f'featuredHeading: {q(f["featured-service-heading"])}')
    if f.get('featured-service-text'):
        L.append(f'featuredText: {q(f["featured-service-text"])}')
    L.append(f'showOnSidebarMenu: {"true" if f.get("show-on-sidebar-menu") else "false"}')
    if f.get('meta-title'):
        L.append(f'metaTitle: {q(f["meta-title"])}')
    if f.get('meta-description'):
        L.append(f'metaDescription: {q(f["meta-description"])}')
    faqs = [(f.get(f'faq-q{n}'), f.get(f'faq-a{n}')) for n in range(1, 6)]
    faqs = [(a, b) for a, b in faqs if a and b]
    if faqs:
        L.append('faqs:')
        for a, b in faqs:
            L.append(f'  - question: {q(a)}\n    answer: {q(rich(b))}')
    L.append(f'order: {svc_order[it["id"]]}  # live menus/footer list newest-first (Webflow created date)')
    if f.get('schema'):
        m = re.search(r'<script[^>]*>([\s\S]*?)</script>', f['schema'])
        L.append(f'manualSchema: {q((m.group(1) if m else f["schema"]).strip())}')
    L.append('---\n')
    write(os.path.join(SRC, 'content', 'services', s + '.md'), '\n'.join(L))

# ---------- doctors ----------
clear(os.path.join(SRC, 'content', 'doctors'))
for it in items('doctors'):
    f = it['fieldData']
    s = f['slug']
    L = ['---', f'name: {q(f["name"])}']
    if f.get('short-name'):
        L.append(f'shortName: {q(f["short-name"])}')
    for key, fld, nm in (('mainImage', 'main-image', 'main'), ('secondaryImage', 'secondary-image', 'secondary')):
        p = img(f.get(fld), f'doctors/{s}', nm)
        if p:
            L.append(f'{key}: {q(p)}')
    for key, fld in (('bioShort', 'bio-short'), ('bio', 'bio'), ('imageAltText', 'image-alt-text')):
        if f.get(fld):
            L.append(f'{key}: {q(f[fld] if key == "imageAltText" else rich(f[fld]))}')
    L.append(f'showOnHome: {"true" if f.get("show-on-home") else "false"}')
    L.append('---\n')
    write(os.path.join(SRC, 'content', 'doctors', s + '.md'), '\n'.join(L))

clear(os.path.join(SRC, 'content', 'staff'))  # the live Staff Members collection is empty

# ---------- social links (published items with a link only) ----------
clear(os.path.join(SRC, 'content', 'social-links'))
ICON = {'facebook': 'facebook', 'instagram': 'instagram', 'google': 'google', 'tiktok': 'tiktok', 'linkedin': 'linkedin', 'x': 'x', 'twitter': 'x'}
for it in items('social'):
    f = it['fieldData']
    if it.get('isDraft') or not f.get('link'):
        continue
    key = ICON.get(f['slug'], ICON.get(f['name'].lower()))
    write(os.path.join(SRC, 'content', 'social-links', f['slug'] + '.json'),
          json.dumps({'icon': key, 'link': f['link']}, indent=2) + '\n')

# ---------- blog ----------
clear(os.path.join(SRC, 'content', 'blog'))
clear(os.path.join(SRC, 'assets', 'blog'))
for it in items('blogs'):
    f = it['fieldData']
    s = f['slug']
    date = eastern_date(it['createdOn'])  # the date Webflow shows: site time zone, not UTC
    L = ['---', f'name: {q(f["name"])}', f'pubDate: {date}']
    if not it.get('lastPublished'):  # Webflow 'isDraft' also flags live items with unpublished edits
        L.append('draft: true')
    if f.get('title-tag'):
        L.append(f'titleTag: {q(f["title-tag"])}')
    if f.get('meta-description'):
        L.append(f'metaDescription: {q(f["meta-description"])}')
    if f.get('post-summary'):
        L.append(f'postSummary: {q(f["post-summary"])}')
    th = f.get('post-thumbnail')
    if th and th.get('url'):
        ext = os.path.splitext(urllib.parse.urlparse(th['url']).path)[1].lower() or '.jpg'
        ext = '.jpg' if ext == '.jpeg' else ext
        downloads.append((th['url'], os.path.join(SRC, 'assets', 'blog', s + ext)))
        L.append(f'postThumbnail: {q("../../assets/blog/" + s + ext)}')
        L.append(f'thumbnailAlt: {q(th.get("alt") or f["name"])}')
    L.append('category: []')
    L.append('---')
    body = f.get('post-body') or ''
    live_page = os.path.join(REPO, 'client-docs', 'live', 'pages', f'blog__{s}.html')
    if it.get('isDraft') and it.get('lastPublished') and os.path.exists(live_page):
        body = live_rich_text(live_page, '.content-rt') or body  # unpublished edits: keep what's live
    write(os.path.join(SRC, 'content', 'blog', s + '.md'), '\n'.join(L) + '\n' + rich(body) + '\n')


def fetch(job):
    url, dest = job
    if os.path.exists(dest):
        return
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    safe = url.replace(' ', '%20')  # already percent-encoded by Webflow (some names twice) — don't re-quote
    req = urllib.request.Request(safe, headers={'User-Agent': 'Mozilla/5.0'})
    for attempt in range(3):
        try:
            data = urllib.request.urlopen(req, timeout=60).read()
            break
        except Exception as e:
            if attempt == 2:
                failed.append(f'{url} ({e})')
                return
    open(dest, 'wb').write(data)


failed = []


with ThreadPoolExecutor(12) as ex:
    list(ex.map(fetch, downloads))
print('downloaded', len(downloads), 'failed:', failed)
