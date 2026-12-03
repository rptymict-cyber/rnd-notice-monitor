import re
from urllib.parse import urljoin,urlsplit
from bs4 import BeautifulSoup
from domain import published
from net import FetchError

def parse_rss(text,base):
    soup=BeautifulSoup(text,'xml')
    if not soup.find(['rss','feed','RDF']):raise FetchError('RSS/XML 형식 확인 필요')
    rows=[]
    for node in soup.find_all(['item','entry']):
        def val(*keys):
            return next((node.find(k).get_text(' ',strip=True) for k in keys if node.find(k)),'')
        link=node.find('link'); link=(link.get('href') or link.get_text(strip=True)) if link else ''
        if not link or link.startswith('#'):continue
        rows.append(dict(title=val('title'),link=urljoin(base,link),org=val('author') if 'bizinfo.go.kr' in base else '',post_id=val('seq'),published=val('pubDate','published','updated'),body=BeautifulSoup(val('description','content','summary'),'lxml').get_text('\n',strip=True),application_range=val('reqstDt','reqstBeginEndDe')))
    return rows

def parse_html(text,url,link_re):
    rows=[];seen=set()
    for a in BeautifulSoup(text,'lxml').select('a[href]'):
        href=a['href'].strip()
        if not re.search(link_re,href) or href.startswith(('javascript:','#','mailto:')):continue
        link=urljoin(url,href)
        if urlsplit(link).hostname!=urlsplit(url).hostname or link in seen:continue
        seen.add(link)
        title=a.get('title') or a.get_text(' ',strip=True)
        title=re.sub(r'^\s*[·ㆍ]\s*','',re.sub(r'\s+',' ',title)).strip()
        title=re.sub(r'\s+20\d{2}[-.]\d{2}[-.]\d{2}$','',title)
        if len(title)<8:continue
        ctx=a.find_parent(['li','tr']) or a.parent
        rows.append(dict(title=title,link=link,published=published(ctx.get_text(' ',strip=True)) or ''))
    return rows

def public(client,spec):
    rows=parse_html(client.get(spec['url']),spec['url'],spec['link_re'])
    return rows,dict(raw_count=len(rows),note=spec.get('note','공개 HTML 시범 연결'))
