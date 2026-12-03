import os
from .common import parse_rss
SPEC=dict(id='bizinfo',name='기업마당',org='기업마당',secret='BIZINFO_API_KEY',selectors=[])
def collect(client):
    url='https://www.bizinfo.go.kr/uss/rss/bizinfoApi.do'
    rows=parse_rss(client.get(url,dict(crtfcKey=os.environ['BIZINFO_API_KEY'],dataType='rss',searchCnt='100',searchLclasId='02')),url)
    return rows,dict(raw_count=len(rows),note='기술 분야 최신 100건; 사라진 공고도 유지. 실인증 검증 필요')
