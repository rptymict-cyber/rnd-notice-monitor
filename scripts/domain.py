"""Conservative parsing and identity rules. No inferred application dates."""
import datetime as dt
import hashlib
import re
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from bs4 import BeautifulSoup

KST = dt.timezone(dt.timedelta(hours=9))
EXCLUDE = re.compile(r'채용|개방형\s*직위|공무원|임용|입찰|합격자|개인정보|청렴|행정예고|입법예고|일부개정|전부개정|제·개정|규정|관리규칙|운영지침|검정방법|환경영향|주민설명회|면허|자격시험|임시보호권|용역|견적|공무직|기간제|처분')
RND = re.compile(r'연구개발|협력\s*연구|공동\s*연구|R\s*&\s*D|\bRND\b|기술개발|과제|신기술|기술사업화|실증|스마트농업|스마트팜|농업로봇|농기계|농업기계|피지컬\s*AI|지원사업|신규지원', re.I)

def now_iso():
    return dt.datetime.now(KST).replace(microsecond=0).isoformat()

def classify(title):
    if EXCLUDE.search(title) or not RND.search(title):
        return None
    for pattern, stage in [(r'설명회','설명회'), (r'수요\s*조사','수요조사'), (r'선정\s*결과|선정평가\s*결과|최종\s*선정','선정결과'), (r'협약','협약안내'), (r'공모\s*예고|사전\s*공고|사전\s*예고|공고\s*예정','공모예고')]:
        if re.search(pattern, title):
            return stage
    return '정식공고' if re.search(r'공고|공모|모집', title) else None

def flags_of(title):
    return [label for pattern,label in [(r'연장','연장'),(r'정정|변경','정정'),(r'재공고|재공모','재공고')] if re.search(pattern,title)]

def kind_of(title):
    return '실증·기업지원' if re.search(r'실증|참여기업|입주기업|인증|기업\s*지원|상용화',title) and not re.search(r'연구개발|R&D|과제',title,re.I) else 'R&D 과제'

DATE_RE = re.compile(r'(20\d{2})\s*[.\-/년]\s*(\d{1,2})\s*[.\-/월]\s*(\d{1,2})(?:\s*일)?')

def dates(text):
    found=[]
    for m in DATE_RE.finditer(text):
        try: found.append((dt.date(*map(int,m.groups())).isoformat(),m.start(),m.end()))
        except ValueError: pass
    return found

def published(text):
    d=dates(text or '')
    return d[0][0] if d else None

def extract_schedule(text, stage='정식공고'):
    """Only explicit local ranges or start/end labels; never publication dates."""
    start=end=None; tm=''
    key=r'일\s*시|개최\s*일|행사\s*일' if stage=='설명회' else r'접수\s*기간|신청\s*기간|공모\s*기간|모집\s*기간|제출\s*기간|응모\s*기간|조사\s*기간|접수\s*마감|신청\s*마감|접수\s*시작|신청\s*시작'
    for m in re.finditer(key,text):
        span=text[m.end():m.end()+150]
        # Stop at other metadata labels instead of borrowing their dates.
        span=re.split(r'등록일|게시일|작성일|발표일|선정결과|문의처|담당자',span)[0]
        ds=dates(span)
        if not ds: continue
        if stage=='설명회':
            end=ds[0][0]; tail=span[ds[0][2]:]
        elif '시작' in m.group():
            start=ds[0][0]; continue
        elif '마감' in m.group():
            end=ds[0][0]; tail=span[ds[0][2]:]
        elif len(ds)>=2 and re.fullmatch(r'[\s.일()월화수목금토요일0-9:시분까지부터~∼〜–—-]*',span[ds[0][2]:ds[1][1]]) and re.search(r'~|∼|〜|부터|–|—|\s-\s',span[ds[0][2]:ds[1][1]]):
            start,end=ds[0][0],ds[1][0]; tail=span[ds[1][2]:]
        else:
            continue
        match=re.match(r'[\s.일()월화수목금토요일]*?(\d{1,2})\s*[:시]\s*(\d{2})?',tail)
        if match and int(match[1])<24 and int(match[2] or 0)<60:
            tm=f'{int(match[1]):02d}:{int(match[2] or 0):02d}'
    if start and end and start>end: return None,None,''
    return start,end,tm

def api_range(text):
    # Structured API field explicitly denotes an application range.
    s=re.sub(r'\b(20\d{2})(\d{2})(\d{2})\b',r'\1-\2-\3',text or '')
    return extract_schedule('접수기간 '+s)

def number_of(text):
    m=re.search(r'제\s*(20\d{2})\s*[-–]\s*(\d{1,5})\s*호',text or '')
    return f'{m[1]}-{int(m[2])}' if m else None

def canonical(url):
    p=urlsplit(url or '')
    if p.scheme not in ('http','https') or p.username or p.password: return ''
    if re.search(r'\.(?:pdf|hwpx?|docx?|xlsx?|zip|png|jpe?g|gif|webp)$',p.path,re.I): return ''
    if re.search(r'download|atchfile|fileDown|getImageFile',p.path,re.I): return ''
    query=[(k,v) for k,v in parse_qsl(p.query,keep_blank_values=True) if not k.lower().startswith(('utm_','servicekey','crt fckey'.replace(' ',''),'token','apikey','access_token','authorization')) and k.lower() not in ('pageindex','pageno','row','key','auth')]
    return urlunsplit(('https',p.netloc.lower(),p.path,urlencode(sorted(query)),''))

def post_id(url):
    p=urlsplit(url or ''); q=dict(parse_qsl(p.query))
    for key in ('pblancId','dataNo','bbsNo','nttId','articleNo','nttSn','seq','bbsId','ancmId'):
        if q.get(key) and key!='bbsId': return p.hostname+p.path+':'+key+'='+q[key]
    m=re.search(r'/bbs/([^/]+)/(\d+)/(\d+)/artclView|/board/([^/]+)/(\d+)/view',p.path)
    return (p.hostname+m.group()) if m else None

def normal_title(title):
    title=re.sub(r'\[?(?:정정|변경|연장|재공고|재공모)\]?','',title)
    return re.sub(r'[^\w가-힣]','',title).lower()

def safe_excerpt(text,limit=100):
    if limit<=0: return ''
    lines=[]
    for line in text.splitlines():
        line=re.sub(r'\s+',' ',line).strip()
        if len(line)<12 or re.search(r'문의|담당|연락|전화|팩스|이메일|첨부|다운로드|\b\d{2,4}[-) ]\d{3,4}[- ]\d{4}\b|[\w.+-]+@[\w.-]+|https?://|\.(?:hwp|pdf|zip|png|jpg)',line,re.I): continue
        lines.append(line)
    # Original contiguous excerpt from one content line, never AI summarization.
    return (lines[0][:limit] if lines else '')

def body_text(html,selectors):
    soup=BeautifulSoup(html,'lxml')
    node=next((soup.select_one(s) for s in selectors if soup.select_one(s)),None)
    if node is None: return ''
    for tag in node.select('script,style,nav,header,footer,a,img,table.attach,.file,.attach'):
        tag.decompose()
    return node.get_text('\n',strip=True)

def make_item(row,src,limit=100):
    title=row['title']; stage=classify(title); link=canonical(row.get('link',''))
    if not stage or not link: return None
    org=row.get('org') or src['org']; stamp=now_iso()
    start,end,tm=api_range(row.get('application_range','')) if row.get('application_range') else extract_schedule(row.get('body',''),stage)
    return dict(id='n-'+hashlib.sha256((org+link).encode()).hexdigest()[:16],title=title,org=org,stage=stage,source=src['name'],source_id=src['id'],post_id=row.get('post_id') or post_id(link),link=link,notice_number=number_of(title+' '+row.get('body','')[:1000]),kind=kind_of(title),flags=flags_of(title),tags=[],start=start,date=end,time=tm,place='',note='일정 확인 필요' if stage=='정식공고' and (not start or not end) else '',facts=[],todo=['신청 요건과 일정은 공식 원문에서 확인하세요.'],summary=safe_excerpt(row.get('body',''),limit),published_at=published(row.get('published','')),first_seen_at=stamp,last_seen_at=stamp,manual=False)

def merge(items,new):
    """Strong identity in priority order; fuzzy matches are advisory only."""
    candidates=[]
    for test in [lambda x: new.get('post_id') and x.get('post_id')==new['post_id'] and x['org']==new['org'],lambda x: canonical(x.get('link'))==new['link'],lambda x: new.get('notice_number') and x.get('notice_number')==new['notice_number'] and x['org']==new['org']]:
        candidates=[x for x in items if test(x)]
        if candidates: break
    same_kind=[x for x in candidates if ('재공고' in x.get('flags',[]))==('재공고' in new['flags'])]
    existing=(same_kind or candidates)[0] if candidates else None
    if existing and '재공고' in new['flags'] and ('재공고' not in existing.get('flags',[]) or canonical(existing.get('link'))!=new['link']):
        new['related_to']=existing['id']
        if new['id']==existing['id']:new['id']+='-r-'+hashlib.sha1(new['title'].encode()).hexdigest()[:6]
        existing=None
    if existing:
        if existing.get('manual'):
            existing['last_seen_at']=new['last_seen_at']
            existing.setdefault('provenance',[])
            if new['source_id'] not in existing['provenance']: existing['provenance'].append(new['source_id'])
            return existing
        old=existing.get('date')
        history=existing.get('deadline_history',[])
        if old and new.get('date') and (old!=new['date'] or existing.get('time','')!=new['time']):
            history.append({'before':old,'before_time':existing.get('time',''),'after':new['date'],'after_time':new['time'],'observed_at':new['last_seen_at']})
        stable={k:existing[k] for k in ('id','first_seen_at','related_to','possible_duplicates','provenance') if k in existing}
        # A failed/empty detail parse must not erase a verified prior schedule.
        if not new.get('date') and old:
            new.update({k:existing.get(k) for k in ('start','date','time')})
        if not new.get('summary'): new['summary']=existing.get('summary','')
        new['flags']=list(dict.fromkeys(existing.get('flags',[])+new['flags']))
        existing.update(new); existing.update(stable)
        existing.pop('excluded_reason',None)
        if history: existing['deadline_history']=history
        return existing
    possible=[x['id'] for x in items if x['org']==new['org'] and normal_title(x['title'])==normal_title(new['title']) and x.get('start')==new.get('start') and x.get('date')==new.get('date') and (new.get('date') or new.get('start'))]
    if possible:new['possible_duplicates']=possible
    if '재공고' in new['flags'] and 'related_to' not in new:
        matches=[x for x in items if x['org']==new['org'] and normal_title(x['title'])==normal_title(new['title'])]
        if len(matches)==1:new['related_to']=matches[0]['id']
    items.append(new)
    return new
