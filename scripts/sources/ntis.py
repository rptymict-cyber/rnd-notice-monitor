import os
from urllib.parse import urlsplit
from .common import parse_rss
from net import FetchError
SPEC=dict(id='ntis',name='NTIS 국가R&D통합공고',org='NTIS',secret='NTIS_RSS_URL',selectors=[])
def collect(client):
    url=os.environ['NTIS_RSS_URL'];host=urlsplit(url).hostname or ''
    if urlsplit(url).scheme!='https' or not (host=='ntis.go.kr' or host.endswith('.ntis.go.kr')):raise FetchError('공식 NTIS HTTPS RSS 주소 필요')
    public_base=urlsplit(url)._replace(query='',fragment='').geturl()
    rows=parse_rss(client.get(url),public_base)
    return rows,dict(raw_count=len(rows),note='발급 RSS 연결; 비R&D 제목 필터 적용')
