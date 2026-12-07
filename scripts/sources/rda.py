"""Read the official notice board, not the homepage's limited carousel."""
import re
from .common import parse_html
from net import FetchError
from domain import classify,post_id
from bs4 import BeautifulSoup
SPEC=dict(id='rda',name='농촌진흥청',org='농촌진흥청',selectors=['#contents.g-description-area','.g-description-area'])
URL='https://www.rda.go.kr/board/board.do'
MAX_PAGES=5

def parse_list(text,url):
    return parse_html(text,url,r'dataNo=\d+.*mode=(?:updateCnt|view)|mode=(?:updateCnt|view).*dataNo=\d+')

def collect(client):
    rows=[];seen=set();pages=0;errors=[];complete=False
    for page in range(1,MAX_PAGES+1):
        url=f'{URL}?mode=list&prgId=nei_ancmttEntry&currPage={page}'
        try:
            text=client.get(url);current=parse_list(text,url)
            if not current:raise FetchError('공지 목록 게시물 0건: 구조 확인 필요')
        except FetchError as e:errors.append(str(e));break
        pages+=1
        fresh=[r for r in current if post_id(r['link']) not in seen]
        if not fresh:errors.append('페이지 이동 결과 반복: 수집 범위 확인 필요');break
        seen.update(post_id(r['link']) for r in fresh);rows.extend(fresh)
        soup=BeautifulSoup(text,'lxml')
        if not any(re.search(r'currPage='+str(page+1)+r'(?:&|$)',a['href']) for a in soup.select('a[href]')):
            complete=True;break
    if not pages:raise FetchError(errors[0] if errors else '공지 목록 확인 실패')
    fetch_failures=len(errors)
    if not complete and not errors:errors.append(f'최근 {MAX_PAGES}쪽까지만 확인; 더 오래된 공고 범위 미확인')
    candidates=sum(bool(classify(r['title'])) for r in rows)
    return rows,dict(raw_count=len(rows),coverage='official_notice_list',pages_checked=pages,
        listed_candidates=candidates,partial_failure=bool(errors),fetch_failures=fetch_failures,
        note=f'공식 공지사항 최근 {pages}쪽 · 게시물 {len(rows)}건 중 분류 대상 {candidates}건 확인; 전체 기간 무누락 의미 아님'+(' · '+'; '.join(errors) if errors else ''))
