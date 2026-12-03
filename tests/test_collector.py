import contextlib,copy,io,json,os,sys,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from domain import *
from sources.common import parse_rss,parse_html
from collect import run,validate,check_no_secrets
from net import Client,FetchError
F=Path(__file__).parent/'fixtures'
SPEC=dict(id='sample',name='샘플기관',org='샘플기관',selectors=[])

def item(**kw):
    row=dict(title='농업로봇 기술개발 신규과제 공고',link='https://www.mafra.go.kr/bbs/home/791/123/artclView.do',body='접수기간 2026.12.03 ~ 2026.12.20 18:00')
    row.update(kw);return make_item(row,SPEC)

class Parsing(unittest.TestCase):
    def test_msit_documented_fields(self):
        from sources.msit import parse
        rows=parse('<response><header><resultCode>00</resultCode></header><body><items><item><subject>농업 연구개발 과제 공고</subject><viewUrl>https://www.msit.go.kr/bbs/view.do?nttSeqNo=123</viewUrl><pressDt>2026-12-03</pressDt><managerTel>010-1234-5678</managerTel></item></items></body></response>')
        self.assertEqual(rows[0]['published'],'2026-12-03')
        self.assertNotIn('managerTel',rows[0])
    def test_rss_html_and_privacy(self):
        rows=parse_rss((F/'sample.xml').read_text(encoding='utf-8'),'https://www.mafra.go.kr')
        self.assertEqual(len(rows),2)
        self.assertIsNone(make_item(rows[1],SPEC))
        it=make_item(rows[0],SPEC);self.assertEqual((it['start'],it['date'],it['time']),('2026-12-03','2026-12-20','18:00'))
        self.assertNotIn('@',it['summary']);self.assertNotIn('010-',it['summary'])
        html=(F/'sample.html').read_text(encoding='utf-8')
        self.assertEqual(len(parse_html(html,'https://www.koat.or.kr/',r'/board/')),1)
        body=body_text(html,['.article-body']);self.assertNotIn('2020',body);self.assertNotIn('첨부',body)
        self.assertNotIn('문의',safe_excerpt(body));self.assertEqual(safe_excerpt(body,0),'')
    def test_no_date_guess(self):
        self.assertEqual(extract_schedule('등록일 2026.12.01 접수기간 추후 공지 발표일 2027.01.01'),(None,None,''))
        self.assertEqual(extract_schedule('접수기간 2026.12.01'),(None,None,''))
        self.assertEqual(extract_schedule('접수기간 2026.12.03 ~ 12.20'),(None,None,''))
        self.assertEqual(extract_schedule('접수마감 2026.12.20 18:00'),(None,'2026-12-20','18:00'))
        self.assertEqual(api_range('20261203 ~ 20261220'),('2026-12-03','2026-12-20',''))
    def test_exclude_rules(self):
        for title in ['기술평가규정 일부개정 사전예고','농업기계 검정방법 제·개정 사전예고 공고','채용 설명회','홍보 설명회','농촌진흥청 개방형 직위(밭농업기계과장) 공개모집 안내','농식품 소비정보 분석사업 보조사업자 선정 공모']:
            self.assertIsNone(classify(title))
    def test_attachment_is_not_notice(self):
        self.assertEqual(canonical('https://www.mafra.go.kr/a.pdf'),'')
        self.assertEqual(canonical('https://www.mafra.go.kr/a?token=SECRET&utm_source=x'),'https://www.mafra.go.kr/a')
    def test_private_feed_without_link_never_becomes_public_notice(self):
        self.assertEqual(parse_rss('<rss><channel><item><title>농업 연구개발 과제 공고</title></item></channel></rss>','https://www.ntis.go.kr/rss?token=PRIVATE'),[])
    def test_secret_guard_rejects_private_feed_query_value(self):
        with patch.dict(os.environ,{'NTIS_RSS_URL':'https://www.ntis.go.kr/rss?rssId=PRIVATE12345'}):
            with self.assertRaises(ValueError):check_no_secrets({'link':'https://www.ntis.go.kr/a?rssId=PRIVATE12345'})

class Merging(unittest.TestCase):
    def test_priority_and_deadline_history(self):
        items=[item()];old=items[0]['id']
        newer=item(title='농업로봇 기술개발 신규과제 연장 공고',body='접수기간 2026.12.03 ~ 2026.12.24 17:00')
        merge(items,newer);self.assertEqual(len(items),1);self.assertEqual(items[0]['id'],old)
        self.assertEqual(items[0]['deadline_history'][0]['before'],'2026-12-20')
        self.assertEqual(items[0]['deadline_history'][0]['after_time'],'17:00')
        merge(items,item(body='추후 안내'));self.assertEqual(items[0]['date'],'2026-12-24');self.assertIn('연장',items[0]['flags'])
    def test_number_merge_and_reannouncement(self):
        items=[item(title='농업로봇 기술개발 공고 제2026-123호')]
        merge(items,item(title='농업로봇 기술개발 정정 공고 제2026-123호',link='https://www.mafra.go.kr/bbs/home/791/125/artclView.do'))
        self.assertEqual(len(items),1)
        merge(items,item(title='농업로봇 기술개발 재공고 제2026-123호',link='https://www.mafra.go.kr/bbs/home/791/126/artclView.do'))
        self.assertEqual(len(items),2);self.assertEqual(items[1]['related_to'],items[0]['id'])
    def test_title_never_merges(self):
        items=[item()]
        merge(items,item(link='https://www.mafra.go.kr/bbs/home/791/125/artclView.do'))
        self.assertEqual(len(items),2);self.assertIn(items[0]['id'],items[1]['possible_duplicates'])
    def test_same_url_reannouncement_stays_separate_across_runs(self):
        items=[item()]
        merge(items,item(title='농업로봇 기술개발 신규과제 재공고'))
        self.assertEqual(len(items),2);self.assertNotEqual(items[0]['id'],items[1]['id'])
        merge(items,item(title='농업로봇 기술개발 신규과제 재공고'))
        self.assertEqual(len(items),2)
    def test_manual_preserved(self):
        items=[item()];items[0]['manual']=True;items[0]['summary']='사용자 확인 원문'
        merge(items,item());self.assertEqual(items[0]['summary'],'사용자 확인 원문')

class Resilience(unittest.TestCase):
    def test_original_event_time_range_is_valid(self):
        event=item();event.update(stage='설명회',time='10:00~12:00')
        self.assertTrue(validate(dict(items=[event],sources=[])))
    def test_missing_original_link_is_preserved_but_not_published(self):
        seed=item();seed.update(manual=True,link='')
        db=dict(updated_at=None,items=[seed])
        with contextlib.redirect_stdout(io.StringIO()):run(db,adapters=[])
        self.assertEqual(len(db['items']),1);self.assertIn('공식 원문 링크 미확보',db['items'][0]['excluded_reason'])
    def test_fail_and_disabled_keep_records_and_collection_time(self):
        def fail(client):raise FetchError('robots.txt 접근 금지')
        failed=SimpleNamespace(SPEC=SPEC,collect=fail)
        disabled=SimpleNamespace(SPEC={**SPEC,'id':'key','secret':'TEST_MISSING_KEY'},collect=lambda c: (_ for _ in ()).throw(AssertionError()))
        original=item();original['manual']=True
        db=dict(updated_at='2026-12-01T00:00:00+09:00',items=[original])
        with patch.dict(os.environ,{},clear=True),contextlib.redirect_stdout(io.StringIO()):run(db,adapters=[failed,disabled])
        self.assertEqual(len(db['items']),1);self.assertEqual(db['updated_at'],'2026-12-01T00:00:00+09:00')
        self.assertEqual([s['status'] for s in db['sources']],['fail','disabled','disabled'])
    def test_partial_success_preserves_old(self):
        adapter=SimpleNamespace(SPEC=SPEC,collect=lambda c:([dict(title='농기계 실증 모집 공고',link='https://www.koat.or.kr/board/notice/999/view.do')],dict(raw_count=1)))
        db=dict(updated_at=None,items=[item()])
        with contextlib.redirect_stdout(io.StringIO()):run(db,adapters=[adapter])
        self.assertEqual(len(db['items']),2);self.assertTrue(db['updated_at']);self.assertTrue(validate(db))
    def test_robots_deny_no_content_request(self):
        client=Client();calls=[]
        def request(url,**kw):
            calls.append(url)
            return SimpleNamespace(status_code=200,text='User-agent: *\nDisallow: /',is_redirect=False)
        client.request=request
        with self.assertRaises(FetchError):client.get('https://www.ipet.re.kr/')
        self.assertEqual(calls,['https://www.ipet.re.kr/robots.txt'])
    def test_robots_unknown_fails_closed(self):
        client=Client();client.request=lambda *a,**k:SimpleNamespace(status_code=503,text='',is_redirect=False)
        with self.assertRaises(FetchError):client.get('https://www.ipet.re.kr/')
    def test_data_gateway_missing_robots_scoped_to_documented_api(self):
        client=Client()
        client.request=lambda *a,**k:SimpleNamespace(status_code=400,text='<errMsg>NO_OPENAPI_SERVICE_ERROR</errMsg>',is_redirect=False)
        self.assertGreaterEqual(client.policy('https://apis.data.go.kr/1721000/msitannouncementinfo/businessAnnouncMentList'),2)
        with self.assertRaises(FetchError):client.policy('https://apis.data.go.kr/other/path')
        other=Client();other.request=client.request
        with self.assertRaises(FetchError):other.policy('https://www.ipet.re.kr/')

if __name__=='__main__':unittest.main()
