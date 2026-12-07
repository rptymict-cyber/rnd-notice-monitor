#!/usr/bin/env python3
"""Official RSS/API first; preserve all records on partial failures."""
import json
import os
import re
import datetime
from pathlib import Path
from domain import now_iso,make_item,merge,body_text,safe_excerpt,number_of,post_id,canonical,classify
from net import Client,FetchError
from sources import ADAPTERS
from relevance import annotate
ROOT=Path(__file__).resolve().parent.parent
DATA_FILE=ROOT/'data'/'notices.json'
SCHEDULE_KST=['08:07','12:07','18:07']

def check_no_secrets(db):
    from urllib.parse import urlsplit,parse_qsl
    private=[os.environ.get(k,'') for k in ('NTIS_RSS_URL','BIZINFO_API_KEY','DATA_GO_KR_KEY')]
    private.extend(v for _,v in parse_qsl(urlsplit(os.environ.get('NTIS_RSS_URL','')).query) if len(v)>=8)
    serialized=json.dumps(db,ensure_ascii=False)
    if any(value and value in serialized for value in private):raise ValueError('비밀값 포함 의심: 저장·배포 중단')

def validate(db):
    assert isinstance(db.get('items'),list)
    ids=set()
    for item in db['items']:
        assert item['id'] not in ids,'duplicate id'
        ids.add(item['id'])
        assert item.get('title') and item.get('org')
        assert canonical(item.get('link')) or item.get('excluded_reason'),'invalid official link'
        for key in ('start','date'):
            if item.get(key):datetime.date.fromisoformat(item[key])
        assert not (item.get('start') and item.get('date') and item['start']>item['date'])
        time_pattern=r'(?:[01]\d|2[0-3]):[0-5]\d'
        if item.get('stage') in ('설명회','행사'):time_pattern+=r'(?:~(?:[01]\d|2[0-3]):[0-5]\d)?'
        assert item.get('time','')=='' or re.fullmatch(time_pattern,item['time'])
    assert all(s['status'] in ('ok','empty','fail','disabled') for s in db['sources'])
    return True

def normalize_existing(db,limit):
    for item in db['items']:
        if not canonical(item.get('link')):item['excluded_reason']='공식 원문 링크 미확보: 원본 기록 보존, 게시 보류'
        elif item.get('manual'):
            from urllib.parse import urlsplit
            host=urlsplit(item['link']).hostname or ''
            if not host.endswith(('.go.kr','.or.kr','.ac.kr')):item['excluded_reason']='공식 기관 원문 링크 미확보: 뉴스 등 원본 기록 보존, 게시 보류'
        item.setdefault('notice_number',number_of(item['title']))
        item.setdefault('post_id',post_id(item.get('link','')))
        if not item.get('manual'):
            if not item.get('excerpt_verified'):
                item['summary']=''
            else:item['summary']=safe_excerpt(item.get('summary',''),limit)
            if not classify(item['title']):item['excluded_reason']='공고 분류 재검증: R&D·기업지원 모집 대상 아님'
        if item.get('stage')=='정식공고' and (not item.get('start') or not item.get('date')):item['note']='일정 확인 필요'

def run(db,client=None,adapters=ADAPTERS,excerpt_max=None):
    client=client or Client();stamp=now_iso()
    limit=max(0,int(os.environ.get('EXCERPT_MAX','100'))) if excerpt_max is None else excerpt_max
    detail_budget=max(0,int(os.environ.get('DETAIL_LIMIT','12')))
    statuses=[]
    normalize_existing(db,limit)
    for adapter in adapters:
        spec=adapter.SPEC;before=len(client.events)
        status=dict(id=spec['id'],name=spec['name'],status='disabled',count=0,raw_count=0,checked_at=stamp,note='',http_code=None,requests=[])
        if spec.get('secret') and not os.environ.get(spec['secret']):
            status['note']=f"연결 대기: GitHub Secret {spec['secret']} 미등록"
        else:
            try:
                rows,meta=adapter.collect(client);status.update(meta)
                count=0;detail_errors=0;detail_empty=0;stored_ids=set()
                for row in rows:
                    item=make_item(row,spec,limit)
                    if not item:continue
                    count+=1
                    item['excerpt_verified']=True
                    if spec.get('selectors') and detail_budget>0:
                        detail_budget-=1
                        try:
                            text=body_text(client.get(item['link']),spec['selectors'])
                            row['body']=text;item=make_item(row,spec,limit);item['excerpt_verified']=True
                            if not text:
                                item['detail_note']='본문 영역 파싱 확인 필요';detail_empty+=1
                        except FetchError:
                            detail_errors+=1;item['detail_note']='상세 접근 실패: 공식 원문에서 일정 확인'
                    stored=merge(db['items'],item)
                    stored_ids.add(stored['id'])
                status.update(status='ok' if count else 'empty',count=count)
                if status.get('coverage'):
                    missing=len(stored_ids-{x['id'] for x in db['items']})
                    status.update(stored_candidates=len(stored_ids),missing_candidates=missing)
                    status['note']+=f' · 목록 분류 후 저장 {len(stored_ids)}건 / 저장 누락 {missing}건'
                    if missing:status['partial_failure']=True
                if not count:status['note']=(status.get('note','')+' · 접속 성공·분류 0건: 목록·분류 확인 필요').strip(' ·')
                if detail_errors:status['note']+=f' · 상세 접근 실패 {detail_errors}건';status['partial_failure']=True
                if detail_empty:status['note']+=f' · 본문 파싱 확인 필요 {detail_empty}건';status['partial_failure']=True
            except FetchError as e:status.update(status='fail',note=str(e))
            except Exception:status.update(status='fail',note='출처 파싱 오류: 어댑터 확인 필요')
        events=client.events[before:];status['requests']=events
        codes=[e['http_code'] for e in events if e['kind']=='content']
        status['http_code']=codes[-1] if codes else None
        status['checked_at']=now_iso()
        statuses.append(status)
        print(json.dumps(status,ensure_ascii=False),flush=True)
    db['sources']=statuses;db['last_attempt_at']=now_iso();db['schedule_kst']=SCHEDULE_KST;db['excerpt_max']=limit
    if any(s['status']=='ok' for s in statuses):db['updated_at']=now_iso()
    db['items'].sort(key=lambda x:x.get('first_seen_at') or '',reverse=True)
    annotate(db['items'])
    validate(db)
    check_no_secrets(db)
    return db

def main():
    db=json.loads(DATA_FILE.read_text(encoding='utf-8')) if DATA_FILE.exists() else dict(updated_at=None,items=[])
    run(db)
    temp=DATA_FILE.with_suffix('.tmp')
    temp.write_text(json.dumps(db,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');temp.replace(DATA_FILE)
    print(f"저장 완료: {len(db['items'])}건; 실패한 출처의 기존 데이터 보존",flush=True)
if __name__=='__main__':main()
