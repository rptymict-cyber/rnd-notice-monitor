"""Public IRIS RDA listings: a second discovery path for agricultural calls."""
import re
from bs4 import BeautifulSoup
from net import FetchError
SPEC=dict(id='iris',name='IRIS 농진청 사업공고',org='농촌진흥청',selectors=[])
BASE='https://www.iris.go.kr/contents/'
MAX_PAGES=5

def parse_list(text):
    soup=BeautifulSoup(text,'lxml');rows=[]
    total_node=soup.select_one('.total_page')
    if not total_node:raise FetchError('IRIS 목록 건수 영역 미확인')
    total=int(re.sub(r'\D','',total_node.get_text()) or '0')
    for a in soup.select('a[onclick]'):
        match=re.search(r"f_bsnsAncmBtinSituListForm_view\('(\d+)','(ancmPre|ancmIng|ancmEnd)'\)",a['onclick'])
        if not match:continue
        row=a.find_parent('li');context=row.get_text(' ',strip=True) if row else ''
        if '농촌진흥청' not in context:continue
        title=a.get_text(' ',strip=True)
        if not title:continue
        published=re.search(r'공고일자\s*:\s*(\d{4}-\d{2}-\d{2})',context)
        rows.append(dict(title=title,link=BASE+'retrieveBsnsAncmView.do?ancmId='+match[1],org='농촌진흥청',published=published[1] if published else ''))
    if total and not rows:raise FetchError('IRIS 공고 건수는 있으나 게시물 파싱 0건')
    return rows,total

def parse_detail(text):
    soup=BeautifulSoup(text,'lxml');fields={}
    for strong in soup.select('li.write > strong'):
        value=strong.find_next_sibling('span')
        if value:fields[strong.get_text(strip=True)]=value.get_text(' ',strip=True)
    if fields.get('소관부처')!='농촌진흥청' or not fields.get('공고명'):
        raise FetchError('IRIS 농진청 공고 상세 구조 확인 필요')
    node=soup.select_one('.tb_contents .se-contents') or soup.select_one('.tb_contents')
    body=node.get_text('\n',strip=True) if node else ''
    return dict(title=fields['공고명'],org='농촌진흥청',published=fields.get('공고일자',''),
                application_range=fields.get('접수기간',''),body=body)

def collect(client):
    rows={};checks=[];errors=[];details=0
    for state in ['ancmIng','ancmPre']:
        discovered=set();reported=0;pages=0
        for page in range(1,MAX_PAGES+1):
            url=BASE+f'retrieveBsnsAncmBtinSituListView.do?ancmPrg={state}&sorgnIdArr=10009&pageIndex={page}'
            try:current,reported=parse_list(client.get(url))
            except FetchError as e:errors.append(f'{state}: {e}');break
            pages+=1;fresh=[r for r in current if r['link'] not in discovered]
            if current and not fresh:errors.append('IRIS 페이지 반복: 범위 확인 필요');break
            for row in fresh:discovered.add(row['link']);rows.setdefault(row['link'],row)
            if len(discovered)>=reported:break
        checks.append(dict(state=state,pages=pages,reported=reported,discovered=len(discovered)))
        if pages and len(discovered)<reported:errors.append(f'{state} 목록 {reported}건 중 {len(discovered)}건만 확인')
    if not any(c['pages'] for c in checks):raise FetchError('IRIS 농진청 접수중·예정 목록 모두 확인 실패')
    for row in list(rows.values())[:10]:
        try:row.update(parse_detail(client.get(row['link'])));details+=1
        except FetchError as e:errors.append(f'상세 확인 실패: {e}')
    if len(rows)>10:errors.append('IRIS 상세 최근 10건까지만 확인; 나머지 일정 확인 필요')
    note='농진청 접수중·접수예정 공식 목록 교차 수집 · '+', '.join(f"{c['state']} {c['discovered']}/{c['reported']}건"for c in checks)+f' · 상세 {details}건 확인'
    return list(rows.values()),dict(raw_count=len(rows),coverage='iris_rda_open_and_upcoming',coverage_checks=checks,partial_failure=bool(errors),note=note+(' · '+'; '.join(errors) if errors else ''))
