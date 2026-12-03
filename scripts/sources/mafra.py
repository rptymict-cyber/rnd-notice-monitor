from .common import parse_rss,parse_html
from net import FetchError
SPEC=dict(id='mafra',name='농림축산식품부',org='농림축산식품부',selectors=['.view_contents','.artclViewContent'])
def collect(client):
    rows=[];raw=0;notes=[]
    for board in (791,792):
        url=f'https://www.mafra.go.kr/bbs/home/{board}/rssList.do?row=50'
        try:
            current=parse_rss(client.get(url),url)
            if not current:raise FetchError('RSS 0건')
        except FetchError:
            url=f'https://www.mafra.go.kr/bbs/home/{board}/artclList.do'
            try:current=parse_html(client.get(url),url,r'artclView\.do')
            except FetchError:notes.append(f'{board} RSS·HTML 연결 확인 필요');continue
            notes.append(f'{board} HTML 대체 사용')
        raw+=len(current)
        if board==792:
            from domain import classify
            current=[r for r in current if classify(r['title']) in ('공모예고','수요조사','설명회')]
        rows.extend(current)
    if not raw:raise FetchError('농식품부 RSS·HTML 모두 수집 실패')
    return rows,dict(raw_count=raw,note='; '.join(notes),partial_failure=bool(notes))
